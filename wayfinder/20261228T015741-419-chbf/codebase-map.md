# Codebase & Dataflow Map — FS-044 Part 2 of 6: Multi-Round Worktree Integrity, Physical Disk Directory/Shim Readiness & `afk-saved/<turn_id>` Completed-Work Preservation

> **Authoritative Scope:** `functional_specification_044.md` **Part 2 of 6 ONLY** (`§1` [ERR-02, ERR-03], `§3` [`§3.1`, `§3.2`], `§8` rows 3 & 6, `§9` rows 4–5 + row 1 work-preservation hook, `§10` #2 & #3).
> **Glossary Alignment (`LANGUAGE.md`):** Evaluates `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, and `{insufficient}` against live local POSIX/git/daemon runtime reality.
> **Strict Non-Overlap Boundary:** Parts 1, 3, 4, 5, and 6 are explicitly DEFERRED to their dedicated orchestrators.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Repository Layout (Part 2 Surface)

`platodoom-cli` is a Python + Node CLI repository whose native AFK Software Factory lives under `platodoom/afk/` and shares atomic filesystem / git utilities with `platodoom/rsi/`:

```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative evaluation glossary ({errors}, {correctness}, {functionality}, etc.)
├── functional_specification_044.md      # Target functional requirements (§3.1, §3.2, §8 rows 3 & 6, §9 rows 4-5, §10 #2 & #3)
├── platodoom/
│   ├── bundle.py                        # RUNTIME_BUNDLE_MANIFEST (explicit allowlist of all packaged platodoom/{afk,rsi}/*.py files)
│   ├── rsi/
│   │   ├── fs_utils.py                  # [IN SCOPE] ensure_dir_cached(), _ENSURED_DIRS, clear_dir_cache(), write_atomic(), write_atomic_json()
│   │   └── git_gh.py                    # [REUSE READ-ONLY] exec_cmd() subprocess runner used by all AFK git helpers
│   └── afk/
│       ├── __init__.py                  # [IN SCOPE] Public package facade & __all__ re-exports
│       ├── blackboard.py                # [IN SCOPE] BlackboardServer, bootstrap_shims(), CLI shim entrypoint
│       ├── sandcastle_engine.py         # [IN SCOPE] ensure_worktree(), teardown_worktree(), commit_leftovers(), _execute_stage_roles(), run_configured_pipeline()
│       ├── polish_loop.py               # [IN SCOPE] create_round_checkpoint(), cleanup_turn_checkpoints(), run_satisfaction_polish_loop()
│       ├── git_stacking.py              # [IN SCOPE] provision_turn_worktree(), cleanup_turn_worktree(), is_factory_scratch_path(), stack_verified_turn_and_update_pr()
│       ├── coordinator.py               # [IN SCOPE] execute_turn_for_signal(), run_afk_cycle(), run_single_spec_turn(), drain_afk_queue(), collect_afk_status_snapshot()
│       ├── state.py                     # [IN SCOPE] default_afk_state(), _normalize_afk_state(), _compact_afk_state(), update_afk_state(), record_task_attempt()
│       ├── local_watchers.py            # [IN SCOPE - HYGIENE] resolve_git_dirs(), _is_ignored_ref_relpath()
│       ├── paths.py                     # [REUSE READ-ONLY] AfkPaths, resolve_afk_paths(), ensure_afk_layout()
│       ├── git_gh.py                    # [REUSE READ-ONLY] git_resolve_ref_sha(), git_is_ancestor(), git_has_remote(), etc.
│       ├── quality_contract.py          # [REUSE READ-ONLY] ensure_repo_quality_contract() (computes quality_anchor_sha; may commit starter QUALITY.md)
│       ├── evaluation_cascade.py        # [REUSE READ-ONLY] run_stage_a_fast_gate(), run_stage_b_live_capture()
│       ├── tools/env_wiring.py          # [REUSE READ-ONLY] build_agent_child_env(prepend_paths=(shim_bin,))
│       ├── control_plane.py             # [STRICTLY DEFERRED] run_sandcastle_engine_turn() bridge into sandcastle_engine.run_configured_pipeline()
│       ├── appliance.py                 # [STRICTLY DEFERRED] Long-lived daemon consumer calling execute_turn_for_signal()
│       ├── outer_loop_hook.py           # [STRICTLY DEFERRED] Post-turn RSI hook consuming turn_result
│       ├── llm_runner.py                # [STRICTLY DEFERRED] PlatodoomRunnerError & stage agent dispatch
│       ├── satisfaction_judge.py        # [STRICTLY DEFERRED] Stage C judge
│       ├── telegram*.py, cli.py         # [STRICTLY DEFERRED]
└── tests/
    ├── test_rsi_extract_state_report.py # Calls fs_utils.clear_dir_cache() (L167)
    ├── test_fs026_part1_afk_foundation.py # Bundle manifest parity test (test_09) + state/watcher tests
    ├── test_fs026_part2_afk_factory_e2e.py # End-to-end run_single_spec_turn(), LoopbackColabServer, stacking tests
    └── test_fs044_part1_colab_active_serving.py # Part 1 test suite (naming convention reference for Part 2)
```

### 1.2 Active Turn Execution Entry Points

All autonomous AFK turns enter the same shared coordinator pipeline:

1. **`platodoom/afk/appliance.py:618`** (`run_appliance_foreground` daemon consumer loop, persistent multi-turn process) → calls `coordinator.execute_turn_for_signal(...)`.
2. **`platodoom/afk/coordinator.py:905, 962`** (`run_afk_cycle` via `platodoom afk run-once` / `drain`) → calls `execute_turn_for_signal(...)`.
3. **`platodoom/afk/coordinator.py:1046`** (`run_single_spec_turn` via `platodoom afk run-spec`) → calls `execute_turn_for_signal(...)`.

### 1.3 Strictly Deferred Files (DO NOT MODIFY IN PART 2)

Per Blackboard seq #1 Scope Override:
- `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/`
- `platodoom/{cli,repl,session,terminal_ui}.py`, `platodoom/films*.py`
- `platodoom/afk/appliance.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/llm_runner.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`
- `platodoom/rsi/{state,omp_runner,improve,afk,score}.py`
- `web/`, `server/`, `/Users/diesel/desktop/mycastle`

> **Packaging Constraint (`platodoom/bundle.py:29-185`):** `RUNTIME_BUNDLE_MANIFEST` explicitly lists every packaged file and is verified by `tests/test_fs026_part1_afk_foundation.py::test_09_cli_subprocess_smoke_and_bundle_manifest_parity`. Part 2 edits belong strictly inside existing listed modules (`fs_utils.py`, `blackboard.py`, `sandcastle_engine.py`, `polish_loop.py`, `git_stacking.py`, `coordinator.py`, `state.py`, `local_watchers.py`, `__init__.py`), avoiding unnecessary new runtime files.

---

## 2. End-to-End Dataflow, Root-Cause Crash Traces & Storage

### 2.1 Storage & Runtime Git Layout

| Artifact / Ref | Location | Owner Module | Current Lifecycle |
|---|---|---|---|
| Ephemeral turn worktree | `~/.platodoom/afk/worktrees/<repo_id>/<turn_id>` | `git_stacking.py` (`provision_turn_worktree`) | Created on branch `afk-turn/<turn_id>` from `refs/heads/<afk_branch>`. Unconditionally removed in `coordinator.py:784` (`finally:`). |
| Ephemeral turn branch | `refs/heads/afk-turn/<turn_id>` in `<repo.local_path>` | `git_stacking.py` | Created at turn start; unconditionally deleted by `cleanup_turn_worktree()` (`L365`) in `coordinator.py:784`. |
| Nested stage plan worktree & branch | `<turn_wt>/.sandcastle/worktrees/agent-plan-<round_run_id>` (`refs/heads/agent/plan-<round_run_id>`) | `sandcastle_engine.py` (`run_configured_pipeline`) | Created per round; merged into `<turn_wt>` ONLY after all stages complete (`L613`); unconditionally deleted in `finally:` (`L615`). |
| Nested stage role worktrees & branches | `<turn_wt>/.sandcastle/worktrees/agent-<role>-<round_run_id>` (`refs/heads/agent/<role>-<round_run_id>`) | `sandcastle_engine.py` (`_execute_stage_roles`) | Merged into `plan_wt` after parallel workers finish (`L494`); deleted in `finally:` (`L500`). |
| Harness shims | `<turn_wt>/.sandcastle/bin/blackboard`, `<turn_wt>/.sandcastle/bin/context-manifest` | `blackboard.py` (`bootstrap_shims`) | Prepended onto child agent `PATH` via `build_agent_child_env(..., prepend_paths=(shim_bin,))` (`sandcastle_engine.py:391`). |
| Git exclude file (BUGGY!) | Currently written to `<repo>/.git/worktrees/<turn_id>/info/exclude` instead of `<repo>/.git/info/exclude` | `blackboard.py:540-564` | **Broken for linked worktrees** (see §2.2 empirical verification below). |
| Per-round GC-safe checkpoints | `refs/afk-checkpoints/<turn_id>/round-<N>` | `polish_loop.py` (`create_round_checkpoint`) | Currently ONLY created at `L555` AFTER Stage A + B + C all complete. Unconditionally deleted by `cleanup_turn_checkpoints()` (`coordinator.py:779`). |
| Preserved failure work branches (**MISSING**) | `refs/heads/afk-saved/<turn_id>` (bounded `<= 5` per repo) | `git_stacking.py` (to add) | **Does not exist yet.** |
| Persistent AFK state | `~/.platodoom/afk/state/afk-state.json` (`0o600`, `RLock` + `flock`) | `state.py` | Stores `task_attempts`, `shipped_judge_turns_by_repo`, `active_turn`, etc. Currently has NO `preserved_branch` / `preserved_commit_sha` or `preserved_work_by_repo` fields. |
| Turn run directory | `~/.platodoom/afk/runs/<turn_id>/` | `coordinator.py` | Holds `rounds/round-<N>/{stage-a.json,stage-b.json,blackboards/,sandcastle-logs/}`, `visible-seeds/`, `triage-verdict.json`. |

### 2.2 Exact Root-Cause Trace for ERR-02 (Round-2 `[Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'`)

Tracing live execution across a persistent daemon / multi-round turn reveals **three compounding root-cause defects**:

```text
Round 1 (polish_loop.py:384-442):
  1. run_sandcastle_engine_turn(worktree_path=eff_wt)
     └─► control_plane.py:910 -> sandcastle_engine.run_configured_pipeline(repo_dir=eff_wt)
         └─► _execute_stage_roles(repo_dir=eff_wt) [L353-354]
             ├─► board.start()  (starts live HTTP server thread OUTSIDE try...finally!)
             └─► bootstrap_shims(eff_wt) [blackboard.py:479]
                 ├─► bin_dir = eff_wt / ".sandcastle" / "bin"
                 ├─► ensure_dir_cached(bin_dir) [fs_utils.py:31]
                 │     └─► mkdirs bin_dir AND adds Path(bin_dir) to global _ENSURED_DIRS set!
                 ├─► bb_shim.write_text(...) + chmod(0o755); cm_shim.write_text(...) + chmod(0o755)
                 └─► [DEFECT #2] Reads eff_wt/.git ("gitdir: .../.git/worktrees/<turn_id>")
                     and writes ".sandcastle/" to <wt_git_dir>/info/exclude — NOT <common_dir>/info/exclude!
                     (Empirically verified: git ignores <wt_git_dir>/info/exclude; `git status` still reports
                      `?? .sandcastle/` as untracked!)

Round 1 → Round 2 Transition (polish_loop.py:390-399):
  2. git reset --hard <reset_target> (cwd=eff_wt)  [return code unchecked]
  3. git clean -fd (cwd=eff_wt)                    [return code unchecked]
     └─► Because ".sandcastle/" was NOT in <common_dir>/info/exclude, `git clean -fd`
         DELETES eff_wt/.sandcastle/ (including .sandcastle/bin/ and .sandcastle/worktrees/) from disk!
         (Note: external deletion or `git clean -fdx` can also delete .sandcastle/bin/ at any time.)

Round 2 (polish_loop.py:442 -> sandcastle_engine.py:353-354):
  4. _execute_stage_roles(repo_dir=eff_wt):
     ├─► board.start() [L353] — starts new HTTP server thread OUTSIDE try...finally (line 488)!
     └─► bootstrap_shims(eff_wt) [L354 -> blackboard.py:483]:
         ├─► [DEFECT #1] ensure_dir_cached(bin_dir) [fs_utils.py:34-36]:
         │     `if target in _ENSURED_DIRS: return target`
         │     RETURNS IMMEDIATELY WITHOUT CHECKING `target.is_dir()` ON DISK!
         └─► bb_shim.write_text(...) [blackboard.py:487]:
               CRASHES with raw `FileNotFoundError: [Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'`!
         [DEFECT #3] Because L353-373 are outside `try...finally` (L488), `board.stop()` is NEVER called
                     (leaking the HTTP server thread + socket), AND no typed `HARNESS_BOOTSTRAP_ERROR` is raised!
```

**Empirical Verification Run During Discovery (`git` linked worktree behavior):**
- In a linked worktree (`git worktree add -b afk-turn/t1 wt main`):
  - `wt/.git` contains `gitdir: <repo>/.git/worktrees/wt`.
  - `git rev-parse --git-path info/exclude` resolves to `<repo>/.git/info/exclude` (`common_dir / "info" / "exclude"`).
  - Writing `.sandcastle/` to `<wt_git_dir>/info/exclude` leaves `git status --porcelain` returning `'?? .sandcastle/\n'`, so `git clean -fd` deletes `.sandcastle/`.
  - Writing `.sandcastle/` to `<common_dir>/info/exclude` makes `git status --porcelain` return `''`, so `git clean -fd` preserves `.sandcastle/` AND `git add -A` never stages `.sandcastle/`.
- **Note on Defense-in-Depth:** Even with `<common_dir>/info/exclude` fixed, `ensure_dir_cached()` MUST STILL verify `target.is_dir()` on physical disk (because any directory can be deleted externally, by `shutil.rmtree`, or by `git clean -fdx` across the lifetime of a daemon process), AND `polish_loop.py` + `sandcastle_engine.py` MUST still re-materialize and physically verify `0o755` shims before dispatching any agent!
- **Same stale-cache hazard in `sandcastle_engine.py:121` (`ensure_worktree`) and `fs_utils.py:77` (`write_atomic`):** Both call `ensure_dir_cached()` (`wt_dir.parent` = `<eff_wt>/.sandcastle/worktrees` and `target.parent`). Fixing `ensure_dir_cached()` at the root fixes all ~50 callers across `platodoom/rsi/` and `platodoom/afk/`.

### 2.3 Exact Root-Cause Trace for ERR-03 (Silent Destruction of Verified Implementation Commits)

Every turn creates an isolated worktree on `afk-turn/<turn_id>` (`base_sha`), then anchors `QUALITY.md` (`quality_anchor_sha`, which may create a starter `QUALITY.md` commit if missing — see `quality_contract.py:272-300`). After that, verified implementation commits can exist at **5 distinct late-stage failure boundaries**, ALL of which currently lose work:

| Failure Boundary | Where Verified Commit Lives Right Before Failure | Why Current Code Destroys It |
|---|---|---|
| **Case 1: Crash during Stage 4** (e.g., Colab drop or `HARNESS_BOOTSTRAP_ERROR` after Stage 3 implementers merged cleanly into `plan_wt`) | `plan_wt` HEAD on branch `agent/plan-<round_run_id>` inside `sandcastle_engine.run_configured_pipeline` (`L570-611`). | `merge_into(eff_repo_dir, plan_branch)` (`L613`) is skipped on exception; `finally:` (`L615`) calls `teardown_worktree(plan_branch, plan_wt, eff_repo_dir, delete_branch=True)`, destroying `plan_branch` before `polish_loop` or `coordinator` runs! |
| **Case 2: Crash during Stage B or Stage C** (e.g., `COLAB_UNAVAILABLE` during Playwright capture or Judge after Stage 3/4 merged into `eff_wt` and Stage A passed) | `eff_wt` HEAD (`stage_a["head_sha"]` on `afk-turn/<turn_id>`). No checkpoint ref exists yet (`create_round_checkpoint` is at `polish_loop.py:555`, AFTER Stage C!). | `coordinator.py` catches `PlatodoomRunnerError` (`L739`) or `Exception` (`L762`), sends Telegram BEFORE `finally:`, then `finally:` (`L779-785`) deletes checkpoints and `afk-turn/<turn_id>` worktree & branch. |
| **Case 3: Crash during Round `N >= 2`** (e.g., Round 2 `HARNESS_BOOTSTRAP_ERROR` or `COLAB_UNAVAILABLE` after Round 1 completed Stage 3/4/A/C) | Either `refs/afk-checkpoints/<turn_id>/round-1` (if Stage C ran) OR lost at `L397` `git reset --hard anchor_sha` (if Round 1 failed Stage A after Stage 3/4 committed, since `best_checkpoint` is `None`!). | On Round-2 exception, `run_satisfaction_polish_loop` never returns `best_checkpoint` to `coordinator.py`; `coordinator.py` `finally:` calls `cleanup_turn_checkpoints()` (`L779`) and `cleanup_turn_worktree()` (`L784`), wiping BOTH the checkpoint ref AND `afk-turn/<turn_id>`. |
| **Case 4: Exhausted polish rounds without shipping a PR** (`status == "blocked"`, e.g., Stage A failed or all Stage C verdicts were `INSUFFICIENT_EVIDENCE` so `best_checkpoint is None`, OR `best_effort_blocked` if not stacked) | `refs/afk-checkpoints/<turn_id>/round-*` (if pinned) or `eff_wt` HEAD (`afk-turn/<turn_id>`). | `coordinator.py:729-738` sets `status = "blocked"` (`stacked_result = None`), records task attempt without any preserved branch, sends NO preserved-branch notice, and `finally:` wipes all checkpoints and `afk-turn/<turn_id>`. *(Also note: at `coordinator.py:647`, `if best_ckpt is not None and not dry_run:` currently stacks `best_effort_blocked` as `shipped_best_effort` — see §4.6 design note!)* |
| **Case 5: Stacking / GitHub PR push failure** (`stack_verified_turn_and_update_pr` raises `AfkStackingInvariantError` or network error after `best_ckpt` succeeded) | `best_ckpt["commit_sha"]` and `refs/afk-checkpoints/<turn_id>/round-<N>`. | `stacked_result` remains `None`; exception jumps straight to `finally:`, which calls `cleanup_turn_checkpoints()` and `cleanup_turn_worktree()`, wiping the verified build. |

**Additional Notification-Ordering Bug in `coordinator.py`:**
- At `coordinator.py:739-760` (`except PlatodoomRunnerError:`), `_notify_telegram_optional(...)` (`L754`) fires **before** `finally:` (`L770`) runs, and `return turn_result` (`L760`) returns before `finally:` populates anything unless preservation runs **before** recording state / sending the Telegram alert (with an idempotent safety-net call in `finally:` before `cleanup_turn_checkpoints` / `cleanup_turn_worktree`).
- Similarly, `quality_anchor_sha` (NOT raw `worktree_info["base_sha"]`) MUST be used as the baseline commit when checking whether a turn actually produced verified project commits, because `ensure_repo_quality_contract()` (`quality_contract.py:272-300`) commits `STARTER_QUALITY_MD` onto `afk-turn/<turn_id>` when `QUALITY.md` was absent. A turn failing during triage/spec/orchestrator before Stage 3 MUST NOT falsely create an `afk-saved/<turn_id>` branch for a `QUALITY.md`-only or scratch-only commit.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol & Signature | Current Behavior / Return Structure | Reuse / Extension Role in Part 2 |
|---|---|---|---|
| `platodoom/rsi/fs_utils.py` | `ensure_dir_cached(dir_path: Union[Path, str]) -> Path` (L31-40) | Creates dir with `mkdir(parents=True, exist_ok=True)` and caches `Path(dir_path)` in `_ENSURED_DIRS` under `_DIR_CACHE_LOCK`. **Missing physical `target.is_dir()` check on cache hit.** | **Extend in place** so cache hit verifies `target.is_dir()` on physical disk (evicting/re-creating if absent). Keep `clear_dir_cache()` intact for `tests/test_rsi_extract_state_report.py:167`. |
| `platodoom/rsi/fs_utils.py` | `write_atomic(target_path, content, *, fsync_dir=False, mode=None) -> Path` (L65-103) | Calls `ensure_dir_cached(parent)`, writes `.tmp-<pid>-<uuid4>`, applies `fchmod`/`chmod`, `fsync`, `os.replace`. | **Reuse** inside `blackboard.bootstrap_shims()` with `mode=0o755` for atomic crash-safe shim writes; ensure parent-deletion recovery works seamlessly. |
| `platodoom/rsi/git_gh.py` | `exec_cmd(cmd, *, cwd=None, timeout_sec=...) -> Dict[str, Any]` | Returns `{"code": int, "stdout": str, "stderr": str}`. | **Reuse directly** for all git ref/branch/worktree operations. |
| `platodoom/afk/local_watchers.py` | `resolve_git_dirs(repo_local_path: Path \| str) -> Optional[Tuple[Path, Path]]` (L22-50) | Correctly resolves `(git_dir, common_dir)` for BOTH standard `.git/` directories AND linked worktree `.git` files by following `git_dir / "commondir"`. | **Reuse directly** in `blackboard.bootstrap_shims()` (for `<common_dir>/info/exclude`) and in `git_stacking.py` (for reading loose ref `st_mtime_ns` when pruning `afk-saved/*`). |
| `platodoom/afk/local_watchers.py` | `_is_ignored_ref_relpath(rel_posix: str, afk_branch: str) -> bool` (L53-64) | Ignores `afk-turn/`, `agent/`, and `afk_branch` refs from triggering watcher snap diffs. | **Extend** to also ignore `afk-saved/` refs (`"/afk-saved/" in f"/{rel_posix}" or rel_posix.startswith("afk-saved/")`). |
| `platodoom/afk/blackboard.py` | `bootstrap_shims(repo_dir: Path \| str) -> Dict[str, Path]` (L479-564) | Writes `.sandcastle/bin/blackboard` & `.sandcastle/bin/context-manifest`, returns `{"shim_bin_dir", "blackboard_shim", "context_manifest_shim"}`. | **Extend** to write `.sandcastle/` to `<common_dir>/info/exclude`, write shims atomically with `0o755`, verify physical existence + `0o755` permissions, and raise typed `HarnessBootstrapError` (`code="HARNESS_BOOTSTRAP_ERROR"`) on failure. Add companion `verify_harness_shims_ready(repo_dir)`. |
| `platodoom/afk/git_gh.py` | `git_resolve_ref_sha(repo_path: Path \| str, ref: str) -> Optional[str]` (L585-596) | Resolves `<ref>^{commit}` to 40-char SHA or `None`. | **Reuse** to resolve candidate commits, `anchor_sha`, `plan_wt` HEAD, and checkpoint refs. |
| `platodoom/afk/git_stacking.py` | `is_factory_scratch_path(rel_path, *, turn_run_ids=(), internal_spec_rel_paths=()) -> bool` (L53-81) | Classifies `.agents/`, `.playwright-mcp/`, `.sandcastle/`, `.platodoom/`, holdouts, and `handoff/<rid>`, `wayfinder/<rid>`, `assets/<rid>`. | **Reuse** to verify that a candidate preserved commit contains genuine non-scratch project changes beyond `quality_anchor_sha`! |
| `platodoom/afk/git_stacking.py` | `cleanup_turn_worktree(repo, worktree_path, turn_branch=None) -> None` (L345-366) | Unlinks convenience symlinks, removes worktree, prunes worktrees, deletes `afk-turn/*` or `afk/turn-*` branch only. | **Reuse** unconditionally AFTER work preservation (never touches `afk-saved/*`). Add sibling helpers `preserve_turn_work_branch(...)`, `prune_preserved_work_branches(...)`, and `resolve_latest_preservable_commit(...)` in `git_stacking.py`. |
| `platodoom/afk/polish_loop.py` | `create_round_checkpoint(...)` (L62-88), `cleanup_turn_checkpoints(repo_local_path, turn_id)` (L91-103) | Pins `refs/afk-checkpoints/<turn_id>/round-<N>` and removes all `refs/afk-checkpoints/<turn_id>/*`. | **Reuse & extend** with lightweight stage/pre-Stage-C checkpoint pinning (`refs/afk-checkpoints/<turn_id>/...`) so Stage 3/4/A commits survive Stage B/C crashes and Round `N >= 2` resets. |
| `platodoom/afk/state.py` | `update_afk_state(mutator, *, state_path=None, window_hours=None)` (L492-507), `record_task_attempt(...)` (L510-655) | Cross-process `RLock` + `flock` atomic `0o600` RMW on `afk-state.json`. | **Extend** `default_afk_state` / `_normalize_afk_state` / `_compact_afk_state` / `record_task_attempt` + add `record_preserved_work_branch(...)` to persist `preserved_branch` & `preserved_commit_sha` per repo (capped at `<= 5`) and on `task_attempts[task_key]`. |
| `platodoom/afk/quality_contract.py` | `ensure_repo_quality_contract(...) -> Dict[str, Any]` (L247-335) | Returns `quality_anchor_sha` (HEAD SHA after optional starter `QUALITY.md` commit). | **Reuse `quality_anchor_sha`** in `coordinator.py` and `polish_loop.py` as the exact non-empty-work baseline. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/rsi/fs_utils.py`
- **Edit `ensure_dir_cached(dir_path: Union[Path, str]) -> Path` (L31-40):**
  - Normalize `target = Path(dir_path)`.
  - Fast-path cache check MUST verify physical disk presence:
    ```python
    with _DIR_CACHE_LOCK:
        cached = target in _ENSURED_DIRS
    if cached:
        if target.is_dir():
            return target
        with _DIR_CACHE_LOCK:
            _ENSURED_DIRS.discard(target)
    target.mkdir(parents=True, exist_ok=True)
    with _DIR_CACHE_LOCK:
        _ENSURED_DIRS.add(target)
    return target
    ```
  - **Cost analysis:** Local `stat()` (`target.is_dir()`) is `~2–10 µs` (`0.00001 s`), well within the `<= 2.0 s` budget.
  - **Edit `write_atomic()` (L65-103):** Calls `ensure_dir_cached(parent)` (L77); optionally if `open(tmp_path, "w")` hits a race `FileNotFoundError` because `parent` vanished concurrently, re-verify `ensure_dir_cached(parent)` once before failing.
- **Upstream Callers (~50 sites across `platodoom/rsi/` and `platodoom/afk/`):** All automatically gain physical-disk resilience without signature changes; `clear_dir_cache()` stays intact for `tests/test_rsi_extract_state_report.py:167`.

### 4.2 `platodoom/afk/blackboard.py`
- **Add typed exception `HarnessBootstrapError(RuntimeError)`:**
  - Attributes: `code: str = "HARNESS_BOOTSTRAP_ERROR"`, `repo_dir: Optional[str] = None`, `missing_or_invalid: List[str] = []`.
  - Message format clearly identifies `HARNESS_BOOTSTRAP_ERROR`, the target directory, and the exact failed shim(s) / permission / OS error.
- **Add `REQUIRED_SHIM_NAMES: Tuple[str, ...] = ("blackboard", "context-manifest")` and `verify_harness_shims_ready(repo_dir: Path | str) -> Dict[str, Path]`:**
  - Resolves `root = Path(repo_dir).expanduser().resolve()` and `bin_dir = root / ".sandcastle" / "bin"`.
  - Verifies on physical disk:
    1. `bin_dir.is_dir()` is `True`.
    2. For each shim (`blackboard`, `context-manifest`): `shim.is_file()` is `True`, `stat.S_IMODE(shim.stat().st_mode) == 0o755` (or executable bits `(mode & 0o755) == 0o755` / exact `0o755` + `os.access(shim, os.X_OK)`), and file size `> 0`.
  - On ANY failure, raises `HarnessBootstrapError(..., code="HARNESS_BOOTSTRAP_ERROR")` immediately (never raw `FileNotFoundError` / `PermissionError`).
- **Edit `bootstrap_shims(repo_dir: Path | str) -> Dict[str, Path]` (L479-564):**
  1. Call physically-verified `ensure_dir_cached(bin_dir)` (wrapping `OSError` into `HarnessBootstrapError`).
  2. Write `blackboard` and `context-manifest` atomically via `write_atomic(..., mode=0o755)` + explicit `os.chmod(..., 0o755)` (wrapping `OSError` into `HarnessBootstrapError`).
  3. **Fix `.git/info/exclude` for linked worktrees:** Use `resolve_git_dirs(root)` from `platodoom.afk.local_watchers` to get `(git_dir, common_dir)`, and ensure `.sandcastle/` is written to `common_dir / "info" / "exclude"` (falling back to `git_dir / "info" / "exclude"` only if `common_dir == git_dir`) without touching tracked `.gitignore`.
  4. Immediately call `verify_harness_shims_ready(root)` before returning `{"shim_bin_dir": bin_dir, "blackboard_shim": bb_shim, "context_manifest_shim": cm_shim}` so `bootstrap_shims` itself is postcondition-verified.
- **Upstream Callers:** `sandcastle_engine._execute_stage_roles` (`L354`), `polish_loop.run_satisfaction_polish_loop` (Round `N >= 2` reset boundary), `platodoom/afk/__init__.py` (`L232`).

### 4.3 `platodoom/afk/sandcastle_engine.py`
- **Edit `_execute_stage_roles(...)` (L320-502):**
  1. **Fix `BlackboardServer` leak & pre-dispatch gate:** Run `shims = bootstrap_shims(repo_dir)` + `verify_harness_shims_ready(repo_dir)` BEFORE `board.start()` AND move `board.start()` + `ensure_worktree(...)` inside the `try: ... finally:` block (`L488-501`) so any `HarnessBootstrapError` or `ensure_worktree` error tears down both `board` and any partially-created stage worktrees cleanly.
  2. **Pre-dispatch verification immediately before spawning each stage agent subprocess:** Inside `_run_one` (just before `_invoke()` at `L421`), call `verify_harness_shims_ready(repo_dir)` (if a sibling/external event removed shims, re-materialize once via `bootstrap_shims(repo_dir)` or fail fast with `HarnessBootstrapError` — strictly `<= 2.0 s`, zero raw `FileNotFoundError`).
- **Edit `run_configured_pipeline(...)` (L504-655):**
  1. **DO NOT break `control_plane.run_sandcastle_engine_turn()` signature** (`control_plane.py` is strictly deferred!). Keep all existing required parameters identical; any new kwarg (`checkpoint_turn_id: Optional[str] = None`) MUST be optional with default `None`.
  2. Resolve `turn_id` automatically when `checkpoint_turn_id is None`: check `git rev-parse --abbrev-ref HEAD` on `eff_repo_dir` — if it starts with `"afk-turn/"`, extract `turn_id = branch[len("afk-turn/"):]`.
  3. Record `pipeline_base_sha = git_resolve_ref_sha(eff_repo_dir, base_branch)`.
  4. **Preserve Stage 3/4 commits before Stage 4 or later crashes:** Right after Stage 3 (`stage_num == 3`) and Stage 4 (`stage_num == 4`) merge into `plan_wt` (lines `L593-601`), if `turn_id` is present:
     - Resolve `plan_sha = git_resolve_ref_sha(plan_wt, "HEAD")`.
     - If `plan_sha` exists and `plan_sha != pipeline_base_sha` and has real non-scratch diff files vs `pipeline_base_sha`, pin `refs/afk-checkpoints/<turn_id>/stage-{stage_num}-{iter_run_id}` via `git update-ref` in `eff_repo_dir`!
     - Because `coordinator.py:779` runs `cleanup_turn_checkpoints(repo["local_path"], turn_id)` after preservation, these refs are GC-safe during the turn and cleanly removed afterward.
- **Upstream Callers:** `control_plane.run_sandcastle_engine_turn` (`control_plane.py:910`, unchanged!), `platodoom/afk/__init__.py` (`L307-315`).

### 4.4 `platodoom/afk/polish_loop.py`
- **Edit `run_satisfaction_polish_loop(...)` (L327-681):**
  1. **Round `N >= 2` Reset + Shim Re-Materialization & Verification Boundary (L390-400):**
     - Check return codes of `git reset --hard <reset_target>` and `git clean -fd`; raise `HarnessBootstrapError` if reset/clean fails.
     - Immediately after `git reset --hard` + `git clean -fd`, call `bootstrap_shims(eff_wt)` and `verify_harness_shims_ready(eff_wt)` (guaranteed `<= 2.0 s` physical disk + `0o755` verification BEFORE Round `N >= 2` dispatches any agent!).
     - Also ensure convenience symlinks (`node_modules`, `.venv`) are preserved (since `.gitignore` ignores them, `git clean -fd` leaves ignored paths intact; `.sandcastle/` is also excluded via `<common_dir>/info/exclude` AND re-materialized/verified unconditionally).
  2. **Pre-Stage-C & Pre-Reset Checkpoint Pinning (ERR-03 coverage):**
     - Right after `run_sandcastle_engine_turn(...)` completes (`L420`) and after `run_stage_a_fast_gate(...)` completes (`L443`):
       - Resolve `cur_sha = stage_a.get("head_sha") or git_resolve_ref_sha(eff_wt, "HEAD")`.
       - If `cur_sha` differs from `anchor_sha` and contains non-scratch project file changes:
         - When Stage A passes: pin `refs/afk-checkpoints/<turn_id>/round-{r_num}-stage-a` pointing to `cur_sha` BEFORE Stage B and Stage C execute (so a Colab drop during Stage B/C has a pinned verified ref!).
         - When Stage A fails (after Stage 3/4 already merged into `eff_wt`): pin `refs/afk-checkpoints/<turn_id>/round-{r_num}-impl` pointing to `cur_sha` BEFORE Round `r_num + 1` runs `git reset --hard anchor_sha` (so Round-1 Stage 3/4 work is not wiped by Round-2 reset!).
     - Record `latest_verified_commit_sha` in `polish_loop`'s return dict (`L664-681`) alongside `best_checkpoint` so `coordinator.py` has direct structured access even when `best_checkpoint is None`.
- **Add helper `list_turn_checkpoints(repo_local_path, turn_id)` (or inspect `refs/afk-checkpoints/<turn_id>/*` in `git_stacking.py`)** so `coordinator.py` can recover the highest-priority pinned checkpoint even if `run_satisfaction_polish_loop` aborted via exception!
- **Upstream Callers:** `coordinator.execute_turn_for_signal` (`coordinator.py:615`), `platodoom/afk/__init__.py` (`L295-300`).

### 4.5 `platodoom/afk/git_stacking.py`
- **Add Constants & Preservation Functions:**
  - `PRESERVED_BRANCH_PREFIX = "afk-saved/"`
  - `MAX_PRESERVED_BRANCHES_PER_REPO = 5` (per FS-044 §8 row 6 & §10 #3).
  - **`commit_has_project_changes(repo_path, base_sha, candidate_sha, *, turn_run_ids=()) -> bool`:**
    - Runs `git diff --name-only <base_sha>..<candidate_sha>` (filtering out empty or equal SHAs), returns `True` iff at least one changed file has `not is_factory_scratch_path(f, turn_run_ids=turn_run_ids)`.
  - **`resolve_latest_preservable_commit(*, repo_path, turn_id, worktree_path=None, anchor_sha=None, preferred_sha=None, turn_run_ids=()) -> Optional[Dict[str, str]]`:**
    - Inspects candidates in deterministic quality priority order:
      1. `preferred_sha` (e.g., `best_checkpoint["commit_sha"]` if available),
      2. Pinned `refs/afk-checkpoints/<turn_id>/*` refs ordered by priority: `round-<N>` (Stage C) > `round-<N>-stage-a` (Stage A passed) > `round-<N>-impl` / `stage-4-*` (Stage 4 merged) > `stage-3-*` (Stage 3 merged), with higher round `<N>` winning within the same tier,
      3. `worktree_path` `HEAD` (on `afk-turn/<turn_id>`) if worktree still exists.
    - Returns the first valid commit SHA that differs from `anchor_sha` and satisfies `commit_has_project_changes(...)` (or `None` if no verified implementation work exists).
  - **`prune_preserved_work_branches(repo_path, *, max_keep=MAX_PRESERVED_BRANCHES_PER_REPO, keep_branches=()) -> Dict[str, Any]`:**
    - Lists all `refs/heads/afk-saved/*` via `git for-each-ref --format=%(refname:short)\t%(objectname)\t%(committerdate:unix) refs/heads/afk-saved/`.
    - Uses nanosecond loose-ref `st_mtime_ns` (via `resolve_git_dirs(repo_path)[1] / "refs/heads" / branch`) falling back to `committerdate:unix * 1_000_000_000` so rapid back-to-back failures within the same second prune deterministically oldest-first!
    - Always keeps `keep_branches` (e.g. the newly created `afk-saved/<turn_id>`) and deletes oldest refs beyond `max_keep` (`<= 5`) via `git update-ref -d refs/heads/<branch>`.
    - Returns `{"kept_branches": [...], "pruned_branches": [...]}`.
  - **`preserve_turn_work_branch(*, repo, turn_id, commit_sha, max_keep=MAX_PRESERVED_BRANCHES_PER_REPO, logger=None) -> Dict[str, Any]`:**
    - Validates `commit_sha` resolves to a valid commit in `repo["local_path"]`.
    - Creates/updates `refs/heads/afk-saved/<turn_id>` atomically via `git update-ref refs/heads/afk-saved/<turn_id> <commit_sha>` (never touches `main`, `afk_branch`, or host checkout!).
    - Calls `prune_preserved_work_branches(repo_path, max_keep=max_keep, keep_branches=(branch_name,))`.
    - Returns `{"preserved_branch": f"afk-saved/{turn_id}", "preserved_commit_sha": resolved_sha, "kept_branches": [...], "pruned_branches": [...]}`.
- **Upstream Callers:** `coordinator.execute_turn_for_signal`, `platodoom/afk/__init__.py`.

### 4.6 `platodoom/afk/state.py`
- **Add constant `MAX_PRESERVED_WORK_BRANCHES_PER_REPO = 5`.**
- **Extend `default_afk_state()` (L358-391), `_normalize_afk_state()` (L398-445), and `_compact_afk_state()` (L448-482):**
  - Add `"preserved_work_by_repo": {}` (mapping `repo_id -> List[Dict[str, Any]]`, compacted to last `MAX_PRESERVED_WORK_BRANCHES_PER_REPO = 5` entries per repo).
- **Extend `record_task_attempt(...)` (L510-655):**
  - Add optional kwargs `preserved_branch: Optional[str] = None`, `preserved_commit_sha: Optional[str] = None` (default `None` for 100% backward compatibility with all existing callers!).
  - Persist `"preserved_branch"` and `"preserved_commit_sha"` on `draft["task_attempts"][clean_key]` when provided (preserving existing fields; clearing on `passed=True` if desired or keeping `None`).
- **Add `record_preserved_work_branch(repo_id, *, turn_id, signal_id=None, branch, commit_sha, reason=None, error_code=None, max_keep=MAX_PRESERVED_WORK_BRANCHES_PER_REPO, state_path=None) -> Dict[str, Any]`:**
  - Atomically appends/deduplicates `{turn_id, repo_id, signal_id, preserved_branch, preserved_commit_sha, reason, error_code, preserved_at}` under `draft["preserved_work_by_repo"][repo_id]`, trimmed to `[-max_keep:]`.
  - Also supports pruning stale entries when `pruned_branches` are deleted from git so `afk-state.json` stays 1:1 aligned with live `refs/heads/afk-saved/*` branches!
- **Upstream Callers / Consumers:** `coordinator.py` (`execute_turn_for_signal`, `collect_afk_status_snapshot`), `platodoom/afk/__init__.py`, and future Part 3 Telegram `/status` & outage alert formatters.

### 4.7 `platodoom/afk/coordinator.py`
- **Edit `execute_turn_for_signal(...)` (L219-825):**
  1. Initialize `turn_result["preserved_branch"] = None` and `turn_result["preserved_commit_sha"] = None` (L261-280), and track `anchor_sha: Optional[str] = None` (set from `quality_contract.get("quality_anchor_sha") or worktree_info.get("base_sha")`), `turn_run_ids: List[str] = []`, and `best_ckpt_sha: Optional[str] = None`.
  2. Define an idempotent local helper `_preserve_work_if_needed(*, reason: Optional[str] = None, error_code: Optional[str] = None) -> Optional[Dict[str, Any]]`:
     - No-op if `turn_result.get("preserved_branch")` is already set OR `turn_result.get("stacked_result") is not None` OR `turn_result.get("status") in ("shipped", "shipped_best_effort", "completed")` OR `worktree_info is None`.
     - Calls `resolve_latest_preservable_commit(repo_path=repo["local_path"], turn_id=turn_id, worktree_path=worktree_info["worktree_path"], anchor_sha=anchor_sha, preferred_sha=best_ckpt_sha, turn_run_ids=turn_run_ids)`.
     - If a verified commit SHA is found:
       - Calls `preserve_turn_work_branch(repo=repo, turn_id=turn_id, commit_sha=cand["commit_sha"], logger=logger)`.
       - Sets `turn_result["preserved_branch"]` and `turn_result["preserved_commit_sha"]`.
       - Calls `record_preserved_work_branch(repo_id, turn_id=turn_id, signal_id=sig_id, branch=..., commit_sha=..., reason=reason, error_code=error_code, state_path=eff_paths.afk_state_path)`.
       - Returns the preservation dict.
  3. **Call `_preserve_work_if_needed(...)` BEFORE state updates & Telegram notifications in ALL non-shipping paths:**
     - **Path A — Exhausted polish rounds (`blocked` at L729-738):**
       - Call `_preserve_work_if_needed(reason=turn_result["error"], error_code="POLISH_ROUNDS_EXHAUSTED")`.
       - Pass `preserved_branch` & `preserved_commit_sha` into `record_task_attempt(...)`.
       - Emit single Telegram failure notice including `Preserved branch: <branch> (<short_sha>)` when work was preserved (or failure summary).
     - **Design Note on `best_effort_blocked` (L647-666):** Currently `if best_ckpt is not None and not dry_run:` stacks even when `polish_res["status"] == "best_effort_blocked"` (`status = "shipped_best_effort"`). Notice that if `polish_res["status"] == "best_effort_blocked"` (i.e., polish rounds exhausted with remaining `BLOCK` defects) is NOT supposed to ship a blocked PR to `afk_branch` — OR if stacking itself raises an exception — Planner should explicitly decide whether `coordinator.py:647` should gate stacking on `polish_res["status"] == "passed"` (so exhausted `BLOCK` rounds go to `status = "blocked"` + `afk-saved/<turn_id>` per FS-044 §3.2) OR keep `shipped_best_effort` when `best_ckpt` is concrete and preserve on `blocked` / stacking failure / `dry_run`. *(Zero existing tests assert `shipped_best_effort`; `test_group4_and_5` only tests `status == "shipped"`.)*
     - **Path B — `except PlatodoomRunnerError as err:` (L739-761):**
       - Call `_preserve_work_if_needed(reason=str(err), error_code=err.code)` BEFORE `_notify_telegram_optional(...)` (`L754`) so the `"⏸ Queued ..."` Telegram alert explicitly includes `Saved work: <preserved_branch> (<short_sha>)` AND `turn_result` returned at `L760` already contains `preserved_branch` and `preserved_commit_sha`!
       - Also if `failover_policy != "queue"` (re-raise path at `L761`), still preserve + notify before re-raising.
     - **Path C — `except HarnessBootstrapError as err:` (NEW typed handler before generic `Exception`):**
       - Set `turn_result["status"] = "failed"`, `turn_result["error"] = str(err)`, `turn_result["error_code"] = err.code` (`"HARNESS_BOOTSTRAP_ERROR"`).
       - Call `_preserve_work_if_needed(reason=str(err), error_code=err.code)` BEFORE `record_task_attempt(...)` and single Telegram failure notification.
       - Re-raise `err` cleanly (fail fast).
     - **Path D — `except Exception as exc:` (L762-769):**
       - Call `_preserve_work_if_needed(reason=str(exc), error_code=getattr(exc, "code", None))` BEFORE `record_task_attempt(...)` (and before re-raising on interruption / transient infra error / failure).
       - If preserved work exists on an unhandled failure, emit single Telegram alert with branch + commit SHA.
     - **Path E — `finally:` safety net (L770-788):**
       - Call `_preserve_work_if_needed(reason=turn_result.get("error"), error_code=turn_result.get("error_code"))` **STRICTLY BEFORE** `cleanup_turn_checkpoints(repo["local_path"], turn_id)` (`L779`) and `cleanup_turn_worktree(...)` (`L784`)!
  4. **Surface in `collect_afk_status_snapshot()` (L1178-1244):**
     - Include `"preserved_work_by_repo": state.get("preserved_work_by_repo") or {}` in the returned status dict (zero network, `< 1 ms`) so `platodoom afk status --json` and downstream Part 3 callers can read saved recovery branches directly.

### 4.8 `platodoom/afk/local_watchers.py` & `platodoom/afk/__init__.py`
- **`local_watchers.py:53-64` (`_is_ignored_ref_relpath`):** Ignore `afk-saved/` alongside `afk-turn/` and `agent/` so creating/pruning `refs/heads/afk-saved/*` never triggers redundant `resolve_committed_scan_ref` subprocess polls in the background daemon.
- **`platodoom/afk/__init__.py`:** Re-export new public Part 2 helpers/exceptions (`HarnessBootstrapError`, `verify_harness_shims_ready`, `PRESERVED_BRANCH_PREFIX`, `MAX_PRESERVED_BRANCHES_PER_REPO`, `preserve_turn_work_branch`, `prune_preserved_work_branches`, `resolve_latest_preservable_commit`, `record_preserved_work_branch`) and update `__all__`.

### 4.9 Downstream Consumers & Verification Targets
- **Part 3 (Deferred) Consumer Alignment:** Part 3 (`appliance.py`, `telegram*.py`, `outer_loop_hook.py`) will consume `turn_result["preserved_branch"]`, `turn_result["preserved_commit_sha"]`, `turn_result["error_code"] == "HARNESS_BOOTSTRAP_ERROR"`, and `afk-state.json["preserved_work_by_repo"]`. Using those exact canonical field names guarantees zero schema drift between Part 2 and Part 3.
- **Part 2 End-to-End Verification Suite (`tests/test_fs044_part2_worktree_shim_preservation.py`):** Must empirically verify against real git repos, real linked worktrees, real subprocesses, and real loopback Telegram/Colab servers:
  1. `ensure_dir_cached()` + `write_atomic()` recover transparently after external directory deletion within the same process (`0` `ENOENT`).
  2. Linked worktree `bootstrap_shims()` writes `.sandcastle/` to `<common_dir>/info/exclude` (verified clean `git status`), creates `0o755` executable `blackboard` & `context-manifest` shims, and `verify_harness_shims_ready()` fails fast with `HarnessBootstrapError(code="HARNESS_BOOTSTRAP_ERROR")` when a shim is missing, non-executable, or blocked by a file collision — without leaking `BlackboardServer` threads/ports.
  3. Live multi-round polish test forcing Round 1 → `git reset --hard` + `git clean -fd` (and explicit `.sandcastle/bin` deletion) → Round 2 completes in `<= 2.0 s` reset/re-verify budget with `0` `ENOENT` errors in a single persistent process.
  4. Late-stage failures after Stage 3/4 commits (Stage 4 crash, Stage C `COLAB_UNAVAILABLE` drop, Round-2 `HARNESS_BOOTSTRAP_ERROR`, exhausted polish rounds) preserve the verified commit on `afk-saved/<turn_id>` (verifiable via `git branch` and `git show`), report exact `preserved_branch` & `preserved_commit_sha` in `turn_result`, `afk-state.json`, and loopback Telegram message, never touch `main` or `afk_branch`, and do NOT create empty `afk-saved/*` branches when a turn fails before Stage 3.
  5. Repeated simulated late-stage failures (`7+` turns in rapid succession) enforce `<= 5` `afk-saved/*` branches per repo, deterministically retaining the 5 newest commits and pruning older refs.
  6. Regression check: `tests/test_rsi_extract_state_report.py`, `tests/test_fs026_part1_afk_foundation.py`, and `tests/test_fs026_part2_afk_factory_e2e.py` continue to pass (`RUNTIME_BUNDLE_MANIFEST` parity preserved).
