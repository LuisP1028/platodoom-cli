# Implementation Blueprint: Native `platodoom rsi` (`functional_specification_007.md`)

**Run ID:** `20261208T004811-059-ljfh`  
**Author:** `implementation-coordinator`  
**Status:** Pre-Code Blueprint & Deconfliction Contract (`DO NOT CODE YET` until Stage 3 Blackboard ownership claims & signatures are posted and deconflicted)  
**Governing Inputs:**
- [`refined-specification.md`](./refined-specification.md) (FS-007)
- [`codebase-map.md`](./codebase-map.md)
- [`architecture-and-dag.md`](./architecture-and-dag.md)
- [`storage-architecture.md`](./storage-architecture.md)
- [`suggested-optimizations.md`](./suggested-optimizations.md)
- [`LANGUAGE.md`](../../LANGUAGE.md)

---

## 1. Executive Summary & System Invariants

This blueprint defines the exact architecture, locked cross-slice Python contracts, strict 3-way file ownership partition, integration sequence, and verification gates to implement native Recursive Self-Improvement (`platodoom rsi preflight | run | status | trend`) in `platodoom-cli`.

### Core Architectural Invariants (Non-Negotiable)
1. **Strict Symmetry with `myCastle/bin/rsi`:**
   - Load all 10 `myCastle/scorers/*.md` rubrics and `myCastle/rsi/self-improvement-agent.md` verbatim without editing `myCastle` prompt frontmatter (`provider:`/`model:`) or inventing Qwen-specific prompts.
   - Discover the exact same Antigravity (`~/.gemini/antigravity-cli/`) and Sandcastle (`<project>/.sandcastle/logs/*.log`) sessions; **strictly exclude** `~/.platodoom/sessions/` and `<project>/.platodoom/sessions/` (out of scope for FS-007).
   - Emit byte-compatible `~/.rsi/` artifacts (`manifest.json`, `scores/<session>/<scorer>.{json,md}`, `<scorer>.error.json`, `score-index.json`, `self-improvement-notes.md`, `dry-run-prs/`, `qwen-logs/*.jsonl`, `diffs/*.patch`, `state/watermark.json`) so `platodoom rsi` and `myCastle/bin/rsi` interoperate seamlessly.
2. **Mandatory `omp` Execution Harness:**
   - All Colab Qwen4 turns (Step 2 scorers + Step 3 self-improvement agent) MUST execute through `scripts/omp_qwen_adapter.py:run_omp_turn()`. Never implement a handrolled Python LLM/tool loop.
   - Remove the four unauthorized/stale limitations at their source (`24 KB`/`400`-line `tool_read_file` cap, `16`-step loop cap, `2,048`-token output fallback, hardcoded `300s` HTTP timeout, and `18,000`-token Qwen4 Turn-0 clamp) and keep `stream=True` with opt-in timeouts only.
3. **Lazy Single-VM Text-Only Colab Lifecycle (`--fleet colab` default):**
   - Acquire or attach **at most 1** text-only (`enable_vision=False`) Colab Qwen4 GPU VM per run, and **only** when `pending_omp_tasks > 0` (or Step 3 `FAIL` count `> 0` under `--fleet colab`).
   - Reuse that single endpoint across Step 2 and Step 3, and call `release_lease()` in `finally` without terminating the warm VM.
   - Default remote Colab concurrency is KV-aware (`2` on `H100`/`G4` with `nvfp4` KV; `1` on `A100-80GB` with `bf16` KV); local `agy` concurrency defaults strictly to `1` (`--agy-concurrency 1`) to protect the `8 GiB` RAM host.
4. **Self-Exclusion & Zero Worktree Pollution:**
   - Step 2 & Step 3 `omp` sessions write to `--session-dir ~/.rsi/runs/<RUN_ID>/internal-transcripts/...` with `enable_preflight_offload=False`, `enable_completion_closeout=False`, and ambient isolation (`--no-skills --no-rules --no-context-files --no-extensions --no-lsp --no-judge --no-spotlight`), guaranteeing zero `.sandcastle/tmp/` files in git worktrees.
   - Step 2 & Step 3 `agy` sessions immediately register `conversation_id` in `watermark.json:rsi_internal_ids`, archive transcripts into `~/.rsi/runs/<RUN_ID>/internal-transcripts/`, and delete the conversation via `agy conversations clean --yes <id>`.
5. **`LANGUAGE.md` Fail-Fast Standard:**
   - Never swallow exceptions, inject bogus pass verdicts, or mask missing paths/auth. Missing/0-byte native traces emit `status: "ERROR"`; disallowed Step 3 edits hard-abort before commit/PR and preserve worktrees.

---

## 2. Mandatory Stage 3 Blackboard Deconfliction Protocol (`DO NOT CODE YET`)

> [!IMPORTANT]
> **Pre-Code Gate for All Stage 3 Implementers (`optimization-implementer`, `storage-implementer`, `architecture-implementer`):**
> **DO NOT WRITE OR EDIT ANY SOURCE OR TEST CODE** until you complete this Blackboard handshake:
> 1. Read this blueprint (`wayfinder/20261208T004811-059-ljfh/implementation-blueprint.md`) in full.
> 2. Post a `claim` on the Stage 3 Blackboard listing your **exact owned files** from Section 3 and acknowledging the **locked cross-slice signatures** in Section 4 that you provide or consume.
> 3. Verify that zero peers claim any overlapping file path, duplicate helper function, or conflicting signature/return key. If any signature ambiguity or gap is discovered during implementation, post a `post-request` to `implementation-coordinator` and the affected peer **before** altering a shared contract.
> 4. Keep all refactoring strictly within your assigned file slice; reuse existing helpers (`platodoom/catalog.py`, `platodoom/onboarding.py`, `platodoom/rsi/git_gh.py`, `platodoom/rsi/fs_utils.py`) instead of duplicating logic across slices.

---

## 3. Mandatory 3-Way Disjoint File-Ownership Partition

No Stage 3 implementer may create or modify any file outside its exclusive write surface below:

| Stage 3 Implementer | Exclusive Owned Files (Zero Overlap) | Primary Responsibility |
|---|---|---|
| **`optimization-implementer`** | • `platodoom/tools.py`<br>• `platodoom/session.py`<br>• `platodoom/catalog.py`<br>• `scripts/omp_qwen_adapter.py`<br>• `platodoom/config.py`<br>• `platodoom/onboarding.py`<br>• `tests/test_rsi_omp_and_caps_cleanup.py` | Root-cause cap cleanup (`tool_read_file` 400-line/24KB cap, `16`-step cap, `2048`-token fallback, `300s` hardcoded timeout + `timeout=None` guard, `18K`-tok Qwen4 Turn-0 clamp); `run_omp_turn()` `--add-dir`/isolation/opt-in `--max-time` extensions; `tunnel_provider = "ngrok"` default alignment; `"rsi"` section in `DEFAULT_USER_CONFIG_SCHEMA`. |
| **`storage-implementer`** | • `platodoom/rsi/config.py`<br>• `platodoom/rsi/fs_utils.py`<br>• `platodoom/rsi/state.py`<br>• `platodoom/rsi/qwen_coalesce.py`<br>• `platodoom/rsi/diff_gen.py`<br>• `platodoom/rsi/extract.py`<br>• `platodoom/rsi/report.py`<br>• `tests/test_rsi_extract_state_report.py` | User-agnostic path/repo resolution & scorer/schema/guardrail constants; `sort_keys=False` `fsync` atomic I/O, YAML frontmatter, logger; `RLock` + `flock` `watermark.json` state; Step 1 discovery (Antigravity + Sandcastle, zero `platodoom` sessions), `O(1)`-memory lossless Qwen `.log` coalescing, read-only 3-tier `diffs/*.patch`, `manifest.json`; `< 1.0 s` `status`/`trend` reporting. |
| **`architecture-implementer`** | • `platodoom/cli.py`<br>• `bin/platodoom.mjs`<br>• `platodoom/rsi/__init__.py`<br>• `platodoom/rsi/cli.py`<br>• `platodoom/rsi/preflight.py`<br>• `platodoom/rsi/omp_runner.py`<br>• `platodoom/rsi/agy_runner.py`<br>• `platodoom/rsi/score.py`<br>• `platodoom/rsi/git_gh.py`<br>• `platodoom/rsi/guardrails.py`<br>• `platodoom/rsi/improve.py`<br>• `tests/test_rsi_pipeline_and_cli.py` | Early `platodoom rsi` CLI dispatch & 16-file `RUNTIME_BUNDLE_MANIFEST` (+ `"ngrok"` default in `bin/platodoom.mjs`); zero-LLM `preflight`; lazy single-VM text-only Colab `ColabEndpointManager`; `omp` & `agy` runners; Step 2 dual-lane scoring pool + 1-turn `--resume`/`--continue` retry + circuit breakers; `git_gh.py` read-only & worktree/PR helpers; Step 3 write-surface guardrails & Draft PRs. |

---

## 4. Locked Cross-Slice Interfaces & Verified Host Contracts

Every cross-slice boundary below has been verified against the live codebase (`platodoom/session.py`, `platodoom/catalog.py`, `curation/api_client.py`, `scripts/omp_qwen_adapter.py`, `platodoom/tools.py`, `platodoom/config.py`, `platodoom/onboarding.py`, `bin/platodoom.mjs`, and `myCastle/rsi/*.mjs`) and resolves all subtle mismatches between planning documents.

### 4.1 `optimization-implementer` → `architecture-implementer` & `storage-implementer`

1. **`scripts/omp_qwen_adapter.py:run_omp_turn(...)`**
   - **New keyword parameters** (in addition to existing parameters):
     - `add_dirs: Optional[Sequence[Path | str]] = None` → emits repeatable `--add-dir <abs_path>` for existing resolved directories.
     - `no_skills: bool = False` → emits `--no-skills`.
     - `no_rules: bool = False` → emits `--no-rules`.
     - `no_context_files: bool = False` → emits `--no-context-files`.
     - `no_extensions: bool = False` → emits `--no-extensions`.
     - `no_lsp: bool = False` → emits `--no-lsp` (deduplicated if `tools` omits `"lsp"`).
     - `max_time_sec: Optional[float] = None` → emits `--max-time <sec>` **only** when `max_time_sec is not None and max_time_sec > 0`.
   - **Existing parameters honored cleanly:** `no_session=False`, `session_dir`, `continue_session`, `resume_session`, `tools`, `thinking`, `auto_approve`, `vision=False`, `enable_preflight_offload=False` (must produce **zero** `.sandcastle/tmp/` files), `enable_completion_closeout=False`, `verify_endpoint=False` (used with pre-populated `live_model_record` and `context_window`), `gpu_tier`.
   - **Verified Return Keys (`scripts/omp_qwen_adapter.py` L2498–L2541):**
     Returns `{"ok": bool, "exit_code": int, "error": Optional[str], "response": str, "reasoning": Optional[str], "tool_events": list, "files_modified": list, "steps": int, "model_id": str, "served_model_id": str, "context_window": int, "max_tokens": int, "session_id": Optional[str], ...}`.
     > **Lock:** The session ID key is **`"session_id"`** (NOT `"omp_session_id"`). `omp_runner.py` MUST read `res.get("session_id")`.
   - `resolve_omp_runtime_env(...)` (L295) remains exported for `preflight.py`.

2. **`platodoom/session.py:PlatodoomSession`**
   - **Verified Constructor Signature (`platodoom/session.py` L2051–L2079):**
     `PlatodoomSession(model_alias: Optional[str] = None, access_mode: Optional[str] = None, workspace_dir: Optional[Path | str] = None, gpu_tier: Optional[str] = None, enable_vision: Optional[bool] = None, ...)`
     > **Critical Lock:** The parameter is **`model_alias=`** (NOT `active_model=`; passing `active_model=` would be swallowed in `**kwargs` and silently fall back to `"qwen-9b"`!). `ColabEndpointManager` MUST instantiate `PlatodoomSession(model_alias=model_alias, access_mode="workspace-write", workspace_dir=workspace_dir, gpu_tier=gpu_tier, enable_vision=False, session_type="rsi")`.
   - Methods consumed by `omp_runner.py`: `try_attach_warm_endpoint()`, `ensure_endpoint(auto_provision=True, headless_launch=True)`, `release_lease()`.
   - **`timeout=None` Guard (`platodoom/session.py` L65, L1861, L6274):**
     - Remove `timeout_sec=300.0` in `_consume_chat_completion_stream(..., timeout_sec: Optional[float] = None)` and its call site at L6274 (`timeout_sec=None`).
     - In `_open_session_http_request(req, timeout: Optional[float] = 30.0)`: guard `if timeout is None:` (calling `urllib.request.urlopen(req)` / omitting `float(timeout)`) because `curation/api_client.py:_open_http_request()` executes `float(timeout)` at L120 and would otherwise raise `TypeError` on `None`.

3. **`platodoom/catalog.py`**
   - `resolve_model_context_profile()` (L6710–L6780): Scale `class_cap` proportionally for `eff_window >= 262144` (e.g. `int(eff_window * 0.50)` → `~515K` Turn-0 tokens on `1M` Qwen4 `1048576`) while preserving `16K`/`18K`/`20K` caps for `64K`–`128K` models.
   - Reused by `preflight.py` & `omp_runner.py`: `get_model_catalog()`, `resolve_model_profile()`, `resolve_model_precision_variant()`, `is_qwen4_model()`, `validate_model_gpu_compatibility()`, `select_optimal_gpu_tier()`, `resolve_model_context_profile()`.

4. **`platodoom/config.py` & `platodoom/onboarding.py`**
   - `DEFAULT_USER_CONFIG_SCHEMA["rsi"] = {"home": None, "mycastle_repo": None, "skills_repo": None}` in `platodoom/config.py`.
   - `platodoom.config.get_user_config_value(dot_path)` returns `Optional[str]` cleanly for `"rsi.home"`, `"rsi.mycastle_repo"`, `"rsi.skills_repo"`.
   - `DEFAULT_USER_CONFIG_SCHEMA["auth"]["tunnel_provider"] = "ngrok"` in `platodoom/config.py` (L54) and aligned in `platodoom/onboarding.py:get_auth_status()` (L105–L111) so `"ngrok"` is default when configured and `"cloudflare"` is strictly fallback.

### 4.2 `storage-implementer` → `architecture-implementer`

1. **`platodoom/rsi/config.py`**
   - Frozen dataclasses: `RsiPaths` (`rsi_home`, `env_file`, `state_dir`, `watermark_path`, `watermark_lock_path`, `runs_dir`, `worktrees_dir`, `logs_dir`, `summary_db_path`, `brain_dir`, `skills_repo`, `mycastle_repo`, `agy_bin`, `gh_bin`, `skills_slug`, `mycastle_slug`), `RsiRepoSpec` (`key`, `dir_name`, `local_path`, `slug`), `RsiRepos` (`agy_skills`, `my_castle`), `ScorerSpec` (`name`, `prompt_rel_path`, `prompt_file`, `provider`, `model`, `thinking`, `mode`, `priority_weight`, `diff_gate`, `labels`, `require_implicated_files_on_fail`), `SelfImprovementSpec`.
   - Constants: `RSI_INTERNAL_PROMPT_MARKER = "<!-- RSI_INTERNAL_AGENT:"`, `SINGLE_CHAT_SCORER_MODEL = "gemini-4-hydrogen-high"`, `SELF_IMPROVEMENT_SPEC`, `SCORERS` (all 10 in exact `myCastle` order), `SCORER_BY_NAME`.
   - Functions:
     - `resolve_rsi_paths(env: Optional[Mapping[str, str]] = None) -> RsiPaths`
     - `resolve_rsi_repos(paths: Optional[RsiPaths] = None, env: Optional[Mapping[str, str]] = None) -> RsiRepos`
     - `format_scorer_model_label(spec: ScorerSpec) -> str`
     - `build_scorer_schema_object(spec: ScorerSpec) -> Dict[str, Any]` & `build_scorer_json_schema(spec: ScorerSpec) -> str`
     - `build_combined_scorer_schema_object(specs: Sequence[ScorerSpec]) -> Dict[str, Any]` & `build_combined_scorer_json_schema(specs: Sequence[ScorerSpec]) -> str`
     - `map_label_to_verdict(spec: ScorerSpec, label: str) -> Dict[str, Any]` (`{"score": Optional[float], "status": "PASS" | "FAIL" | "NOT_APPLICABLE"}`)
     - `is_test_file_path(rel_path: str) -> bool`
     - `is_allowed_worktree_rel_path(repo_key: str, rel_path: str) -> Tuple[bool, str]` (accepts `repo_key` in `{"agySkills", "agy_skills", "agy-skills", "myCastle", "my_castle"}` cleanly).

2. **`platodoom/rsi/fs_utils.py`**
   - `ensure_dir_cached(dir_path: Path | str) -> Path` & `clear_dir_cache() -> None`
   - `write_atomic(target_path: Path | str, content: str) -> Path`
   - `write_atomic_json(target_path: Path | str, data: Any) -> Path` — **MUST use `sort_keys=False`, `indent=2`, `ensure_ascii=False`, trailing `"\n"`, `os.fsync()`, `os.replace()`** (do NOT use `platodoom/config.py:atomic_write_json` which sets `sort_keys=True`).
   - `read_json_safe(file_path: Path | str) -> Optional[Any]`
   - `file_exists(file_path: Path | str) -> bool`
   - `stream_lines(file_path: Path | str) -> Iterator[Tuple[int, str]]`
   - `parse_frontmatter(markdown: str) -> Dict[str, Any]` (`{"valid": bool, "fields": dict, "body": str, "error": Optional[str]}`)
   - `extract_sandcastle_plumbing_tokens(markdown: str) -> Dict[str, Any]`
   - `parse_duration_sec(raw: Optional[Union[str, int, float]], fallback_sec: Optional[float] = None) -> Optional[float]`
   - `normalize_sqlite_timestamp(since_input: str) -> str`, `to_sqlite_utc_now(dt: Optional[datetime] = None) -> str`, `generate_run_id(dt: Optional[datetime] = None) -> str`
   - `create_run_logger(log_path: Path | str, quiet: bool = False) -> RunLogger`

3. **`platodoom/rsi/state.py`**
   - `load_watermark(paths: Optional[RsiPaths] = None) -> Dict[str, Any]` (`{"raw": dict, "scored_set": set[str], "internal_set": set[str]}`)
   - `register_rsi_internal_id(conversation_id: str, paths: Optional[RsiPaths] = None) -> None`
   - `commit_scored_sessions(run_id: str, completed_session_ids: Sequence[str], no_watermark: bool = False, advance_last_run: bool = True, paths: Optional[RsiPaths] = None) -> Dict[str, Any]`
   - `flush_watermark_queue() -> None`

4. **`platodoom/rsi/extract.py`**
   - **Locked Signature (acyclic — takes explicit primitives, does NOT import `cli.py`):**
     ```python
     def run_extract_stage(
         run_id: str,
         mode: str = "weekly",
         since: Optional[str] = None,
         limit: Optional[int] = None,
         session_filter: Optional[str] = None,
         force_rescore: bool = False,
         no_watermark: bool = False,
         logger: Optional[Any] = None,
         cancel_event: Optional[threading.Event] = None,
         paths: Optional[RsiPaths] = None,
     ) -> Dict[str, Any]: ...
     ```
   - Returns `RunManifest` dict matching `myCastle/bin/rsi` schema verbatim.

5. **`platodoom/rsi/report.py`**
   - `load_all_run_score_indices(include_calibration: bool = True, paths: Optional[RsiPaths] = None) -> List[Dict[str, Any]]`
   - `find_prior_watermarked_score_index(exclude_run_id: str, paths: Optional[RsiPaths] = None) -> Optional[Dict[str, Any]]`
   - `format_run_delta_summary(current_score_index: Dict[str, Any], prior_score_index: Optional[Dict[str, Any]] = None) -> str`
   - `run_status_command(paths: Optional[RsiPaths] = None) -> str`
   - **Locked Signature:**
     ```python
     def run_trend_command(
         last: Optional[int] = None,
         from_run: Optional[str] = None,
         to_run: Optional[str] = None,
         include_calibration: bool = False,
         paths: Optional[RsiPaths] = None,
     ) -> str: ...
     ```

### 4.3 `architecture-implementer` (`platodoom/rsi/git_gh.py`) → `storage-implementer` (`diff_gen.py`, `extract.py`, `report.py`)

To prevent duplicate git wrappers and keep the module graph strictly acyclic (`storage` → `git_gh` ← `architecture` high-level):
- `get_harness_versions(paths: Optional[RsiPaths] = None, repos: Optional[RsiRepos] = None) -> Dict[str, Any]`
  Returns `{"agy_skills_sha": str, "agy_skills_dirty": bool, "mycastle_sha": str, "mycastle_dirty": bool}`.
- `export_branch_diff_to_patch(repo_path: Path | str, branch_name: str, dest_patch_path: Path | str) -> Dict[str, bool]`
- `export_merge_commit_diff_to_patch(repo_path: Path | str, commit_sha: str, dest_patch_path: Path | str) -> Dict[str, bool]`
- `export_commit_list_diff_to_patch(repo_path: Path | str, commit_shas: Sequence[str], dest_patch_path: Path | str) -> Dict[str, bool]`
  - **Locked Return Shape for All 3 Export Helpers:** `{"written": bool, "has_test_diff": bool}` (uses `is_test_file_path` from `platodoom.rsi.config` and atomic temp-file + `os.replace()` write; writes nothing and returns `{"written": False, "has_test_diff": False}` on empty/unresolvable diffs).

---

## 5. Slice-by-Slice Detailed Implementation Design

### 5.1 Slice 1: `optimization-implementer` (Root-Cause Cleanup & `omp` Extensions)
1. **`platodoom/tools.py`:**
   - Remove `MAX_READ_FILE_LINES = 400` and `MAX_READ_FILE_BYTES = 24576` truncation inside `tool_read_file()` (L199–L200, L218, L482, L531–L557). Preserve explicit `start_line`/`end_line` slicing, `8192`-byte binary null-byte check, and `.env` secret redaction. Update `PLATODOOM_TOOLS_SCHEMA` `read_file` description accordingly.
2. **`platodoom/session.py`:**
   - Change `run_turn()` parameter default `max_tool_steps: Optional[int] = None` (L5957) so tool loops are unbounded unless `max_hops`, `max_steps`, or an explicit positive `max_tool_steps` is passed (while avoiding infinite empty-iteration spin via normal stop-condition termination).
   - Remove `max_tokens=2048` fallback (L6181): omit `"max_tokens"` from `req_payload` when unset (or defer to model profile `output_reserve_tokens`), preserving `compute_response_cache_key(..., max_tokens=...)` compatibility.
   - Remove hardcoded `timeout_sec=300.0` in `_consume_chat_completion_stream()` (L1861, default `None`) and `run_turn()` (L6274, `timeout_sec=None`), keeping `stream=True` default.
   - In `_open_session_http_request(req, timeout: Optional[float] = 30.0)` (L65): guard `if timeout is None:` so `urllib.request.urlopen(req)` is called directly or `curation/api_client.py:_open_http_request()` is never handed `timeout=None` to `float(timeout)`.
3. **`platodoom/catalog.py`:**
   - Fix `resolve_model_context_profile()` (L6710–L6731): for `eff_window >= 262144` (such as Qwen4 `1,048,576`), scale `class_cap = int(eff_window * 0.50)` instead of clamping to `16,000`/`18,000`/`20,000`, while keeping conservative caps for `64K`–`128K` windows.
4. **`scripts/omp_qwen_adapter.py`:**
   - Extend `run_omp_turn()` (L1704+, command builder L2032–L2075) with `add_dirs`, `no_skills`, `no_rules`, `no_context_files`, `no_extensions`, `no_lsp`, and `max_time_sec`.
   - When `enable_preflight_offload=False`, skip `prepare_preflight_prompt()` disk writes completely so zero `.sandcastle/tmp/` files are ever created in git worktrees.
   - Ensure `verify_endpoint=False` skips `/models` HTTP roundtrips when `live_model_record` is supplied.
5. **`platodoom/config.py` & `platodoom/onboarding.py`:**
   - Add `"rsi": {"home": None, "mycastle_repo": None, "skills_repo": None}` to `DEFAULT_USER_CONFIG_SCHEMA`.
   - Change `auth.tunnel_provider` default in `DEFAULT_USER_CONFIG_SCHEMA` (L54) from `"cloudflare"` to `"ngrok"` and align `get_auth_status()` (L105–L111) so `"ngrok"` is default and `"cloudflare"` is fallback.

### 5.2 Slice 2: `storage-implementer` (`~/.rsi/` Data Layer, Step 1 & `< 1s` Reporting)
1. **`platodoom/rsi/config.py`:** Implement path/repo resolution (env overrides → `platodoom.config` `rsi.*` → user-agnostic `Path.home()` / `<pkg_root>.parent/myCastle` / `~/Desktop/myCastle` / `~/myCastle`), all 10 `SCORERS` with exact `labels` / `diff_gate` / `priority_weight`, `SELF_IMPROVEMENT_SPEC`, JSON schema builders, `map_label_to_verdict`, `is_test_file_path`, and `is_allowed_worktree_rel_path`.
2. **`platodoom/rsi/fs_utils.py`:** Implement `ensure_dir_cached`, `write_atomic` / `write_atomic_json` (`sort_keys=False`, `os.fsync()`, `os.replace()`, best-effort dir `fsync` on state/index writes), `read_json_safe`, `stream_lines`, `parse_frontmatter` (with YAML multiline scalars `|`, `>`, `|-`, `>-`), `extract_sandcastle_plumbing_tokens`, `parse_duration_sec`, `normalize_sqlite_timestamp`, `to_sqlite_utc_now`, `generate_run_id`, `RunLogger`.
3. **`platodoom/rsi/state.py`:** Implement `watermark.json` RMW guarded by `threading.RLock()` + `fcntl.flock(LOCK_EX)` on `~/.rsi/state/.watermark.lock`, set-union merge for `scored_ids`/`rsi_internal_ids`, missing `last_run_id -> None` normalization, and strict commit invariants.
4. **`platodoom/rsi/qwen_coalesce.py`:** `O(1)`-memory line-streaming coalescer strictly for `sandcastle-qwen` `.log` files (`coalesce_qwen_log()`), collapsing contiguous `thought` / `text_delta` blocks into `{step_range, type, text}`, stripping duplicated stdout echoes, preserving all `tool`/`result` JSON lines verbatim, extracting `edit_tool_calls`, `loaded_skills`, `git_commit_shas`, and writing atomically to `qwen-logs/<session_id>.jsonl`.
5. **`platodoom/rsi/diff_gen.py`:** Read-only 3-tier patch generator (`branch` → `merge-commit` → `git-commits` → `reconstructed-from-transcript` → `None`) with thread-safe (`threading.Lock`) per-repo `git for-each-ref` / `git log --all --merges` memoization and lazy `transcript_full.jsonl` hydration strictly for `truncated_fields` edit step indices. Delegates git patch exports to `platodoom.rsi.git_gh`.
6. **`platodoom/rsi/extract.py`:** Step 1 orchestrator:
   - Read-only SQLite `conversation_summaries.db` (`?mode=ro` + `PRAGMA query_only=ON`).
   - `stat()`-first brain `transcript.jsonl` scan (`since_ms <= mtime <= now_ms - 300_000`).
   - Depth-bounded (`<= 3`), `(st_dev, st_ino)` cycle-tracked Sandcastle `.log` discovery pruning `PRUNED_DIR_NAMES` and **hard-excluding** `~/.platodoom/sessions/` and `/.platodoom/sessions/`.
   - Join Gemini Sandcastle runs with brain `conversation_id`, coalesce Qwen logs, enforce all 5 eligibility/self-exclusion rules (recording any newly detected `<!-- RSI_INTERNAL_AGENT:` IDs into `watermark.json`), apply 5-stratum `seed` diversity selection, unlink unselected `qwen-logs/*.jsonl`, generate diffs in parallel (`ThreadPoolExecutor`), stamp `harness_versions` via `git_gh.get_harness_versions()`, and write `manifest.json` atomically.
7. **`platodoom/rsi/report.py`:** `< 1.0s` local reporting reading **only** `watermark.json` and `runs/*/score-index.json` via `os.scandir()` (`status` runs 2 parallel `git` checks; `trend` runs 0 `git` calls), formatting exact parity tables and signed deltas.

### 5.3 Slice 3: `architecture-implementer` (CLI, Preflight, Runners, Step 2, Step 3 & Git/PRs)
1. **`platodoom/cli.py` & `bin/platodoom.mjs`:**
   - Early dispatch in `platodoom/cli.py:main()` (L746) before `build_arg_parser()`.
   - Add all 16 `platodoom/rsi/*.py` modules to `RUNTIME_BUNDLE_MANIFEST` in `bin/platodoom.mjs` (L16–L73) and align default `tunnel_provider: "ngrok"` (L212).
2. **`platodoom/rsi/cli.py` & `__init__.py`:**
   - Full `RsiCliOptions` parsing (`preflight`, `run`, `status`, `trend`), opt-in `--timeout` / `--per-call-timeout` (default `None`), `resolve_latest_run_id_requiring_artifact()`, `SIGINT`/`SIGTERM` `cancel_event`, lazy `ColabEndpointManager` lifecycle, and guaranteed `finally` cleanup (`release_lease()`, `flush_watermark_queue()`, `logger.close()`).
3. **`platodoom/rsi/preflight.py`:**
   - Zero LLM calls / zero GPU boot. Validates Qwen4 model/GPU/precision via `platodoom.catalog` (`is_qwen4_model`, `select_optimal_gpu_tier`, `validate_model_gpu_compatibility`, `resolve_model_precision_variant`), non-mock Colab auth (`platodoom.onboarding.get_auth_status()`), `omp` + `bun` (`resolve_omp_runtime_env`), `agy` (only when `require_agy=True`), `gh auth status` (only when live PRs apply), `myCastle` + `agy-skills` repos, and 10 `scorers/*.md` + `self-improvement-agent.md` frontmatter + `<!-- RSI_INTERNAL_AGENT:` marker (preserving `myCastle`'s `provider`/`model` metadata).
4. **`platodoom/rsi/omp_runner.py`:**
   - `ColabEndpointManager` (thread-safe lazy singleton acquiring **at most 1** text-only `PlatodoomSession(model_alias=..., enable_vision=False)` via `try_attach_warm_endpoint()` → `ensure_endpoint()`, probing `/models` **once** at acquire time, releasing lease without terminating VM).
   - `resolve_gpu_concurrency(gpu_tier, explicit)` (`2` for `H100`/`G4`, `1` for `A100-80GB`).
   - `run_omp_rsi_turn()` passing isolation flags, `enable_preflight_offload=False`, `enable_completion_closeout=False`, `verify_endpoint=False`, `live_model_record=...`, and re-probing `/models` only on transport failure to classify `EndpointUnreachableError`.
5. **`platodoom/rsi/agy_runner.py`:**
   - `run_agy_stream_json()` (`--output-format stream-json`, `--print-timeout 0s` unless `timeout_sec` set, `--disable-slash-commands`, `--dangerously-skip-permissions`, repeatable `--add-dir`), immediate `on_conversation_id` callback, `429 RESOURCE_EXHAUSTED` quota reset parsing (`parse_quota_reset_info`), and lock-serialized `archive_and_clean_rsi_conversation()` (`agy conversations clean --yes <id>`).
6. **`platodoom/rsi/score.py`:**
   - Trace verification (`ERROR` on missing/0-byte trace), crash-resume cache validation (requires both `.json` and `.md` valid), 0-LLM diff-gate auto-N/A, Session-Grouped LPT ordering (`trace_bytes + step_count * 256` desc, `priority_weight` desc) for vLLM prefix caching, `--separate-scorers` vs `--single-chat`, deterministic schema + semantic validation (`evidence[]` on `FAIL`, `implicated_files[]` on `skill-attribution-scorer` `FAIL`) with **max 1** same-session `--resume`/`--continue` follow-up turn, atomic `<scorer>.{json,md}` / `.error.json`, amortized `score-index.json` updates + `finally` flush, independent `agy` quota & `omp` tunnel-drop circuit breakers, and strict `watermark.json` commit invariants.
7. **`platodoom/rsi/git_gh.py`, `guardrails.py`, `improve.py`:**
   - `git_gh.py`: harness version checks, read-only patch exports (consumed by `storage-implementer`), isolated worktrees (`~/.rsi/worktrees/<RUN_ID>/` on `rsi/<RUN_ID>`), `inspect_worktree_diff` including untracked files, `commit_and_push_worktree`, `cleanup_worktree`, `list_recent_rsi_prs`, `create_batch_pr(..., is_draft=True)`.
   - `guardrails.py`: `verify_worktree_edits()` checking every changed/added/deleted/untracked path against `is_allowed_worktree_rel_path`.
   - `improve.py`: 0-FAIL short-circuit (`0` LLM calls, `0` worktrees), parallel worktree + PR-history prep, verbatim `self-improvement-agent.md` rendering, single-pass `omp` (`tools=["read","edit","write","bash","grep","glob","find"]`, `enable_preflight_offload=False`) or `agy` (`gemini-4-neon-xhigh`), `self-improvement-notes.md` write, parallel `verify_worktree_edits()` hard-abort on violation, `--dry-run` export vs live Draft PR creation (`<= 1` PR per modified repo), and worktree cleanup on success.

---

## 6. Integration Sequence & Execution DAG

### 6.1 Stage 3 Parallel Build & Integration Sequence
Because the 3 slices have strictly disjoint files and locked interfaces (Section 4), Stage 3 implementers proceed in two coordinated waves:

1. **Wave 1 — Independent Foundation & Root-Cause Fixes (Parallel across all 3 implementers):**
   - `optimization-implementer`: Removes unauthorized caps in `platodoom/{tools,session,catalog}.py`, updates `DEFAULT_USER_CONFIG_SCHEMA["rsi"]` + `"ngrok"` default in `platodoom/{config,onboarding}.py`, and extends `scripts/omp_qwen_adapter.py:run_omp_turn()`.
   - `storage-implementer`: Implements `platodoom/rsi/{config,fs_utils,state,qwen_coalesce}.py` (zero dependencies on other slices except `platodoom.config` in `config.py`).
   - `architecture-implementer`: Implements `platodoom/rsi/git_gh.py` (locking the 4 read-only git helpers needed by `storage-implementer`), `guardrails.py`, `agy_runner.py`, and `bin/platodoom.mjs` / `platodoom/cli.py`.
2. **Wave 2 — Cross-Slice Wiring & Stage Orchestrators (Parallel once Wave 1 interfaces land):**
   - `storage-implementer`: Implements `diff_gen.py`, `extract.py`, `report.py` (importing `git_gh.py` helpers), and `tests/test_rsi_extract_state_report.py`.
   - `architecture-implementer`: Implements `preflight.py`, `omp_runner.py`, `score.py`, `improve.py`, `cli.py`, `__init__.py` (importing `optimization-implementer` & `storage-implementer` contracts), and `tests/test_rsi_pipeline_and_cli.py`.
   - `optimization-implementer`: Completes `tests/test_rsi_omp_and_caps_cleanup.py`.
3. **Wave 3 — Cross-Slice Integration & Verification:**
   - Run all 3 pytest suites together plus `node --check bin/platodoom.mjs`, verifying `computeSourceDigest()` succeeds across all 16 `platodoom/rsi/*.py` files.

### 6.2 Runtime Execution DAG (`platodoom rsi run`)

```mermaid
flowchart TD
    Entry["platodoom rsi (cli.py early dispatch -> rsi/cli.py)"] --> Preflight["Gate 0: preflight.py (Parallel checks, 0 LLM, 0 GPU)"]
    Preflight -->|"--stage extract|all"| Extract["Step 1: extract.py (SQLite ro + stat-first brain + depth<=3 Sandcastle + Qwen coalesce + diffs)"]
    Extract -->|"manifest.json"| ScoreGate["Step 2a: Verify traces + reuse cache + 0-LLM diff-gate auto-N/A"]
    ScoreGate -->|"pending_omp > 0"| AcquireGPU["Lazy Single-GPU Gate: ColabEndpointManager.acquire() (enable_vision=False)"]
    ScoreGate -->|"pending_omp == 0"| ScorePool
    AcquireGPU -->|"1 warm/booted VM"| ScorePool["Step 2b: Session-Grouped LPT Dual-Lane Pool"]
    ScorePool -->|"omp (2 on H100/G4, 1 on A100-80GB)"| OmpLane["omp_runner.py (1-turn --resume/--continue retry)"]
    ScorePool -->|"agy (concurrency=1, colab-agy only)"| AgyLane["agy_runner.py (1-turn --resume retry + clean)"]
    OmpLane --> ScoreIdx["Step 2c: Atomic scores/* + score-index.json + safe watermark.json"]
    AgyLane --> ScoreIdx
    ScoreIdx -->|"0 FAILs"| ZeroFail["Write self-improvement-notes.md (0 LLM, 0 worktrees)"]
    ScoreIdx -->|">=1 FAILs & unpaused"| Worktrees["Step 3: Isolated Worktrees + Recent PRs"]
    Worktrees --> ImproveAgent["Single-Pass Agent (omp or agy) -> self-improvement-notes.md"]
    ImproveAgent --> Guardrail["guardrails.py: verify_worktree_edits()"]
    Guardrail -->|"Violations > 0"| HardAbort["Hard Abort & Preserve Worktrees"]
    Guardrail -->|"0 Violations"| Publish["--dry-run export OR commit/push + gh pr create --draft + cleanup"]
    AcquireGPU -.->|"finally: release_lease() (VM stays warm)"| WarmKeep["Warm Colab VM Retained"]
```

---

## 7. Verification & Acceptance Gates

Implementation is `{sufficient}` only after passing all unit/integration tests **and** live runtime verification (`LANGUAGE.md`):

1. **Slice Test Suites (`pytest`):**
   - `tests/test_rsi_omp_and_caps_cleanup.py`: verifies `tool_read_file` unclipped reads (`> 400` lines / `> 24 KB`), `run_turn()` unbounded steps + `max_tokens` removal + `timeout=None` guard against `_open_session_http_request`, Qwen4 `1M` Turn-0 context budget scaling, `run_omp_turn` `--add-dir`/isolation/`--max-time`/no-offload flags, and `"ngrok"` default + `"rsi"` config schema.
   - `tests/test_rsi_extract_state_report.py`: verifies read-only SQLite + `stat`-first discovery, `~/.platodoom/sessions/` + `.platodoom/sessions/` exclusion, lossless Qwen coalescing, 3-tier read-only diff generation, `RLock`+`flock` watermark RMW & `sort_keys=False` byte-compatibility with `myCastle/bin/rsi`, and `< 1.0s` `status`/`trend`.
   - `tests/test_rsi_pipeline_and_cli.py`: verifies `platodoom rsi` early CLI dispatch, `bin/platodoom.mjs` 16-file manifest digest check, `preflight` positive & negative gates, Step 2 diff-gate auto-N/A, 1-turn `--resume`/`--continue` retry + `ERROR` fallback, quota/tunnel-drop circuit breakers, and Step 3 write-surface guardrails + worktree preservation.
2. **Live End-to-End Runtime Verification (Stage 4):**
   - `platodoom rsi preflight` exits `0` with `0` LLM calls and `0` GPU boots; negative cases fail fast non-zero.
   - `platodoom rsi run --mode seed --limit 3 --no-watermark --dry-run` acquires at most `1` text-only Colab Qwen4 GPU (kept warm on exit), produces byte-compatible `~/.rsi/` outputs, records `0` `platodoom` sessions, consumes `$0` API / `0%` `agy` quota, and archives all `omp` transcripts inside `internal-transcripts/`.
   - Cross-runner interoperability: both `platodoom rsi status` / `trend` and `myCastle/bin/rsi status` / `trend` read the exact same `~/.rsi/` run in `< 1.0 s`, and `myCastle/bin/rsi preflight` continues exiting `0`.
