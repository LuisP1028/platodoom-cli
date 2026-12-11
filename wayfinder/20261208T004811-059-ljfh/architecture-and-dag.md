# System Architecture & Execution DAG (`platodoom rsi`)

**Run ID:** `20261208T004811-059-ljfh`
**Author:** `architecture-planner`
**Governing Specs:** `wayfinder/20261208T004811-059-ljfh/refined-specification.md`, `wayfinder/20261208T004811-059-ljfh/codebase-map.md`, `LANGUAGE.md`
**Sibling Reference:** `/Users/diesel/Desktop/myCastle/rsi/*.mjs` (`bin/rsi`)

---

## 1. Mandatory 3-Way Stage 3 File-Ownership Partition & Cross-Slice Boundaries

Every Stage 3 implementer owns a strictly disjoint file set. No implementer may edit files outside its assigned slice.

| Stage 3 Implementer | Owned Files (Exclusive Write Surface) | Core Architectural Responsibility |
|---|---|---|
| **`optimization-implementer`** | `platodoom/tools.py`, `platodoom/session.py`, `platodoom/catalog.py`, `scripts/omp_qwen_adapter.py`, `platodoom/config.py`, `platodoom/onboarding.py`, `tests/test_rsi_omp_and_caps_cleanup.py` | Remove unauthorized `24 KB`/`400`-line `tool_read_file` cap, `16`-step cap, `2048`-token fallback, hardcoded `300s` HTTP timeout, and stale `18,000`-token Qwen4 Turn-0 offload ceiling; extend `run_omp_turn()` with `--add-dir`, isolation flags, and opt-in `--max-time`; align default `tunnel_provider = "ngrok"`; add `"rsi"` section to `DEFAULT_USER_CONFIG_SCHEMA`. |
| **`storage-implementer`** | `platodoom/rsi/config.py`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/rsi/qwen_coalesce.py`, `platodoom/rsi/diff_gen.py`, `platodoom/rsi/extract.py`, `platodoom/rsi/report.py`, `tests/test_rsi_extract_state_report.py` | User-agnostic path/repo resolution & scorer/schema constants; atomic file I/O, YAML frontmatter, logger; thread-safe `watermark.json` state; Step 1 discovery (Antigravity + Sandcastle, zero `platodoom` sessions), lossless Qwen `.log` coalescing, read-only `diffs/*.patch`, `manifest.json`; `< 1.0 s` `status` / `trend` reporting byte-compatible with `myCastle/bin/rsi`. |
| **`architecture-implementer`** | `platodoom/cli.py`, `bin/platodoom.mjs`, `platodoom/rsi/__init__.py`, `platodoom/rsi/cli.py`, `platodoom/rsi/preflight.py`, `platodoom/rsi/omp_runner.py`, `platodoom/rsi/agy_runner.py`, `platodoom/rsi/score.py`, `platodoom/rsi/git_gh.py`, `platodoom/rsi/guardrails.py`, `platodoom/rsi/improve.py`, `tests/test_rsi_pipeline_and_cli.py` | Early `platodoom rsi` CLI dispatch & runtime bundle manifest; zero-LLM `preflight`; lazy single-VM text-only Colab Qwen4 endpoint lifecycle + lease management; `omp` & `agy` runners; Step 2 dual-lane scoring pool with 1-turn `--resume`/`--continue` validation retry & circuit breakers; Step 3 isolated worktrees, write-surface guardrails, `--dry-run` export, and Draft PR creation. |

### Locked Cross-Slice Boundary Contracts

1. **`scripts/omp_qwen_adapter.py:run_omp_turn(...)` (`optimization-implementer` → `architecture-implementer`):**
   - Must accept keyword parameters:
     - `add_dirs: Optional[Sequence[Path | str]] = None` → repeatable `--add-dir <abs_path>` (only existing resolved dirs).
     - `no_skills: bool = False` → `--no-skills`
     - `no_rules: bool = False` → `--no-rules`
     - `no_context_files: bool = False` → `--no-context-files`
     - `no_extensions: bool = False` → `--no-extensions`
     - `no_lsp: bool = False` → `--no-lsp` (emitted independently of `tools`, deduplicated if `tools` also omits `"lsp"`).
     - `max_time_sec: Optional[float] = None` → `--max-time <int_or_float_sec>` (omitted when `None`).
     - Existing parameters preserved: `prompt`, `cwd`, `endpoint_url`, `api_key`, `model_id`, `no_session=False`, `session_dir`, `continue_session`, `resume_session`, `tools`, `thinking`, `auto_approve`, `vision=False`, `enable_preflight_offload=False`, `enable_completion_closeout=False`, `verify_endpoint=False` (once acquired & probed by `ColabEndpointManager`), `live_model_record=...`, `context_window=...`, `gpu_tier=...`.
   - **Critical Return Key Contract:** `run_omp_turn()` returns `"session_id"` (NOT `"omp_session_id"`), alongside `"ok"`, `"exit_code"`, `"error"`, `"response"`, `"reasoning"`, `"tool_events"`, `"files_modified"`, `"steps"`, `"model_id"`, `"served_model_id"`, `"context_window"`, `"max_tokens"`. `omp_runner.py` reads `res.get("session_id")`.
   - `resolve_omp_runtime_env()` is imported by both `preflight.py` and `run_omp_turn()`.

2. **`platodoom/session.py`, `platodoom/catalog.py`, `platodoom/onboarding.py`, `platodoom/config.py` (`optimization-implementer` → `architecture-implementer`):**
   - `PlatodoomSession(..., active_model=..., gpu_tier=..., enable_vision=False, access_mode="workspace-write")` provides `try_attach_warm_endpoint()`, `ensure_endpoint(auto_provision=True, headless_launch=True)`, and `release_lease()` (keeps Colab VM warm).
   - `platodoom/catalog.py` provides `get_model_catalog()`, `resolve_model_profile()`, `resolve_model_context_profile()` (no `18,000`-token clamp when `eff_window == 1048576`).
   - `platodoom/onboarding.py:get_auth_status()` returns `colab_logged_in`, `colab_profile_path`, `hf_token_configured`, `ngrok_token_configured`, `tunnel_provider`.
   - `platodoom/config.py` exposes `"rsi": {"home": None, "mycastle_repo": None, "skills_repo": None}` inside `DEFAULT_USER_CONFIG_SCHEMA`.

3. **`bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` (`architecture-implementer` ↔ `storage-implementer`):**
   - `RUNTIME_BUNDLE_MANIFEST` in `bin/platodoom.mjs` MUST list all 16 files under `platodoom/rsi/`:
     `platodoom/rsi/__init__.py`, `platodoom/rsi/agy_runner.py`, `platodoom/rsi/cli.py`, `platodoom/rsi/config.py`, `platodoom/rsi/diff_gen.py`, `platodoom/rsi/extract.py`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/git_gh.py`, `platodoom/rsi/guardrails.py`, `platodoom/rsi/improve.py`, `platodoom/rsi/omp_runner.py`, `platodoom/rsi/preflight.py`, `platodoom/rsi/qwen_coalesce.py`, `platodoom/rsi/report.py`, `platodoom/rsi/score.py`, `platodoom/rsi/state.py`.
   - `computeSourceDigest()` fails closed (returns `null`) if any manifest entry is absent on disk; therefore all 16 module filenames above are locked.

4. **`platodoom/rsi/git_gh.py` (`architecture-implementer` → `storage-implementer`):**
   - `diff_gen.py`, `extract.py`, and `report.py` import git helper primitives from `platodoom/rsi/git_gh.py` (`get_harness_versions`, `export_branch_diff_to_patch`, `export_merge_commit_diff_to_patch`, `export_commit_list_diff_to_patch`) so git CLI execution is never duplicated across slices and the module graph remains strictly acyclic.

---

## 2. End-to-End System Architecture & Dataflow

```mermaid
flowchart TD
    CLI["bin/platodoom.mjs -> platodoom/cli.py (early 'rsi' dispatch)"] --> RsiCli["platodoom/rsi/cli.py (parse_rsi_args)"]

    RsiCli -->|"status / trend (<1s, 0 LLM)"| Report["report.py -> ~/.rsi/ (read-only)"]
    RsiCli -->|"preflight (0 LLM, 0 GPU)"| Preflight["preflight.py (auth, bins, repos, 10+1 prompts, Qwen4 GPU/precision)"]
    RsiCli -->|"run"| RunFlow["Pre-flight Gate"]

    RunFlow -->|"stage in {extract, all}"| Extract["Step 1: extract.py + qwen_coalesce.py + diff_gen.py + git_gh.py"]
    Extract -->|"writes atomically"| Manifest["~/.rsi/runs/<RUN_ID>/manifest.json + diffs/*.patch + qwen-logs/*.jsonl"]

    RunFlow -->|"stage in {score, all}"| ScorePrep["Step 2a: Verify traces, reuse cached scores, 0-LLM diff-gate auto-N/A"]
    Manifest --> ScorePrep

    ScorePrep -->|"pending_omp_tasks > 0"| EndpointAcquire["Lazy Single-GPU Gate: try_attach_warm_endpoint() or ensure_endpoint(enable_vision=False)"]
    EndpointAcquire -->|"reuse or boot <=1 warm Qwen4 VM"| ScorePool["Step 2b: Dual-Lane Worker Pool"]
    ScorePrep -->|"pending_omp_tasks == 0"| ScorePool

    ScorePool -->|"--fleet colab (all 10 or 1-chat) OR 8/10 in colab-agy"| OmpLane["omp_runner.py -> scripts/omp_qwen_adapter.py -> omp -p --mode json (1-turn --resume/--continue retry)"]
    ScorePool -->|"--fleet colab-agy (trust, skill-attr, or 1-chat)"| AgyLane["agy_runner.py -> agy -p --output-format stream-json (1-turn --resume retry + archive & clean)"]

    OmpLane -->|"--session-dir"| InternalArchive["~/.rsi/runs/<RUN_ID>/internal-transcripts/"]
    AgyLane -->|"archive + agy conversations clean"| InternalArchive
    AgyLane -->|"immediate registration"| Watermark["~/.rsi/state/watermark.json"]

    OmpLane --> ScoreFiles["~/.rsi/runs/<RUN_ID>/scores/<session>/<scorer>.{json,md} | .error.json"]
    AgyLane --> ScoreFiles
    ScoreFiles --> ScoreIdx["Step 2c: ~/.rsi/runs/<RUN_ID>/score-index.json + safe Watermark commit"]

    ScoreIdx -->|"stage in {improve, all} & unpaused"| ImproveGate["Step 3: Filter status == FAIL"]
    ImproveGate -->|"0 FAILs"| ZeroNotes["Write self-improvement-notes.md (0 LLM, 0 worktrees)"]
    ImproveGate -->|">=1 FAILs"| Worktrees["git_gh.py: Provision ~/.rsi/worktrees/<RUN_ID>/{agy-skills,myCastle} (rsi/<RUN_ID>)"]

    Worktrees -->|"--fleet colab (reuse warm endpoint)"| ImproveOmp["omp_runner.py (read,edit,write,bash,grep,glob,find; enable_preflight_offload=False)"]
    Worktrees -->|"--fleet colab-agy"| ImproveAgy["agy_runner.py (gemini-4-neon-xhigh)"]

    ImproveOmp --> Notes["~/.rsi/runs/<RUN_ID>/self-improvement-notes.md"]
    ImproveAgy --> Notes
    Notes --> Guardrails["guardrails.py: verify_worktree_edits()"]
    Guardrails -->|"violations > 0"| HardAbort["Hard Abort & Preserve Worktrees"]
    Guardrails -->|"0 violations & --dry-run"| DryRun["Write dry-run-prs/*.patch + *-pr.json & cleanup"]
    Guardrails -->|"0 violations & live"| DraftPR["git commit/push + gh pr create --draft (<=1 PR/repo) & cleanup"]

    EndpointAcquire -.->|"finally: release_lease() (VM stays warm)"| WarmPool["Warm Colab Endpoint Pool"]
```

### Key Architectural Invariants

1. **Lazy Single-VM Colab Provisioning:** A run boots or attaches **at most 1** text-only (`enable_vision=False`) Colab Qwen4 endpoint, and ONLY when an `omp` LLM call is genuinely pending (i.e., after Step 1, cache reuse, auto-N/A short-circuiting, or Step 3 zero-failure short-circuiting confirm at least 1 `omp` task exists). On exit (success, error, interrupt, or circuit break), `release_lease()` releases only this run's lease and **never** terminates the Colab VM.
2. **Self-Exclusion Symmetry:**
   - Every `omp` invocation uses `--session-dir ~/.rsi/runs/<RUN_ID>/internal-transcripts/<label>/` (with `no_session=False` so `--resume`/`--continue` works inside that private directory, completely isolated from `~/.omp` and `~/.gemini/antigravity-cli/`).
   - Every `agy` invocation registers its `conversation_id` immediately into `watermark.json:rsi_internal_ids` via `on_conversation_id`, archives `transcript.jsonl`/`transcript_full.jsonl` into `~/.rsi/runs/<RUN_ID>/internal-transcripts/<label>__<id>/`, and deletes the conversation via `agy conversations clean --yes <id>` + removes `brain/<id>/`.
3. **Zero Worktree Pollution:** All Step 3 `omp` calls pass `enable_preflight_offload=False`, `no_skills=True`, `no_rules=True`, `no_context_files=True`, `no_extensions=True`, `no_lsp=True`, guaranteeing zero `.sandcastle/tmp/` files or ambient rules leak into `~/.rsi/worktrees/<RUN_ID>/`.
4. **Byte-Compatible `~/.rsi/` Artifacts:** `manifest.json`, `scores/<session>/<scorer>.{json,md}`, `<scorer>.error.json`, `score-index.json`, `self-improvement-notes.md`, `dry-run-prs/`, and `watermark.json` match `myCastle/bin/rsi` schemas verbatim.

---

## 3. Discrete Modules, Responsibilities & Function I/O Contracts

### 3.1 `architecture-implementer` Owned Modules

#### A. `platodoom/cli.py` & `bin/platodoom.mjs`
- **`platodoom/cli.py:main(argv)`**:
  - Insert early subcommand dispatch at L746 (alongside `standby`, `films`, `web-api`, `batch`, `watchdog`) **before** `build_arg_parser()`:
    ```python
    if raw_argv and raw_argv[0].lower() == "rsi":
        from platodoom.rsi.cli import run_rsi_cli
        return run_rsi_cli(raw_argv[1:])
    ```
- **`bin/platodoom.mjs`**:
  - Add all 16 `platodoom/rsi/*.py` files to `RUNTIME_BUNDLE_MANIFEST` (L16–L73) in deterministic order.
  - Update default `auth.tunnel_provider` in `bootstrapLocalPlatodoomRuntime()` (L212) from `"cloudflare"` to `"ngrok"` (matching Cell 5: `ngrok` primary, Cloudflare fallback).

#### B. `platodoom/rsi/__init__.py`
- Re-exports `run_rsi_cli` from `platodoom.rsi.cli` for clean package imports.

#### C. `platodoom/rsi/cli.py`
- **Responsibility:** Parse `platodoom rsi` subcommands (`preflight`, `run`, `status`, `trend`), manage signal handlers (`SIGINT`/`SIGTERM`), optional `--timeout` deadline timer, logger lifecycle, lazy Colab Qwen4 endpoint acquisition & lease release, and stage orchestration (`extract` → `score` → `improve` + delta summary).
- **Data Structures:**
  - `RsiCliOptions` (dataclass):
    - `help: bool`
    - `subcommand: Literal["preflight", "run", "status", "trend"]`
    - `mode: Literal["seed", "weekly"] = "weekly"`
    - `since: Optional[str] = None`
    - `limit: Optional[int] = None` (default `75` if `mode == "seed"`, `None` if `mode == "weekly"`, `0` → unlimited/`None`)
    - `stage: Literal["extract", "score", "improve", "all"] = "all"`
    - `run_id: Optional[str] = None`
    - `fleet: Literal["colab", "colab-agy"] = "colab"`
    - `model: str = "qwen4-35b-official"`
    - `gpu: Optional[str] = None`
    - `single_chat: bool = False` (`True` iff `--single-chat` and not `--separate-scorers`)
    - `separate_scorers: bool = False`
    - `concurrency: Optional[int] = None` (`None` → resolved dynamically from GPU tier: `2` on `H100`/`G4`, `1` on `A100-80GB`)
    - `agy_concurrency: int = 1` (strictly default `1` for 8 GiB RAM host)
    - `dry_run: bool = False`
    - `no_watermark: bool = False`
    - `wait_for_quota: bool = False`
    - `force_rescore: bool = False`
    - `session_filter: Optional[str] = None`
    - `scorer_filter: Optional[str] = None`
    - `timeout_sec: Optional[float] = None` (strictly opt-in; default `None`)
    - `per_call_timeout_sec: Optional[float] = None` (strictly opt-in; default `None`)
    - `include_calibration: bool = False`
    - `last: Optional[int] = None`
    - `from_run_id: Optional[str] = None`
    - `to_run_id: Optional[str] = None`
- **Functions:**
  - `get_cli_help_text() -> str`
  - `parse_rsi_args(argv: Sequence[str]) -> RsiCliOptions` — validates subcommands, flags, duration strings (`parse_duration_sec`), `--scorer` membership in `SCORER_BY_NAME`, positive integer ranges (`--concurrency >= 1`, `--agy-concurrency >= 1`).
  - `resolve_latest_run_id_requiring_artifact(runs_dir: Path, artifact_filename: str) -> str` — mirrors `myCastle/rsi/cli.mjs` (`manifest.json` for `--stage score`, `score-index.json` for `--stage improve`), sorting by `mtime_ns` descending then `run_id` descending.
  - `run_rsi_cli(argv: Optional[Sequence[str]] = None) -> int` — dispatches `preflight`, `status`, `trend`, or `run`. For `run`, runs `run_preflight(...)`, executes stages in order, lazily provisions/attaches at most 1 warm Colab Qwen4 endpoint via `EndpointManager` only when `omp` is required, prints delta summary (`format_run_delta_summary`), and guarantees `release_lease()`, `flush_watermark_queue()`, and `logger.close()` in `finally`.

#### D. `platodoom/rsi/preflight.py`
- **Responsibility:** Fast, zero-LLM, zero-GPU-boot verification of hardware/model compatibility, Colab auth, local binaries, git repos + remotes, `gh auth status`, and `myCastle` prompt asset integrity (without mutating frontmatter).
- **Data Structures:**
  - `PreflightError(RuntimeError)` with `failures: List[str]`.
  - `PreflightReport` (TypedDict):
    - `ok: bool`
    - `fleet: str`
    - `model: str`
    - `gpu_tier: str`
    - `precision: str`
    - `omp_version: str`
    - `bun_version: str`
    - `agy_version: Optional[str]`
    - `colab_auth: Dict[str, Any]` (`colab_logged_in`, `tunnel_provider`, `hf_token_configured`, `ngrok_token_configured`)
    - `gh_user: Optional[str]`
    - `repos: Dict[str, Dict[str, Any]]` (`agySkills`, `myCastle`)
- **Functions:**
  - `validate_qwen4_hardware_compatibility(model_alias: str, gpu_tier: Optional[str]) -> Tuple[str, str, str]` — uses `platodoom.catalog.resolve_model_profile()` and `is_qwen4_model()`; defaults `gpu_tier` to `profile["preferred_gpu"]` (e.g. `H100` for `qwen4-35b-official`, `G4` for `qwen4-obliteratus-35b`); rejects non-Qwen4 or unsupported tiers (`T4`, `L4`, `A100` 40GB, TPU) and incompatible precision/tier combinations (e.g. `BF16`/`NVFP4` on 80 GB GPUs) with actionable valid tiers; returns `(canonical_alias, resolved_gpu_tier, precision)`.
  - `verify_prompt_assets(mycastle_repo: Path) -> List[str]` — validates all 10 `myCastle/scorers/*.md` + `myCastle/rsi/self-improvement-agent.md` exist, have valid YAML frontmatter with `name`, `description`, matching `mode` on scorers, and contain `<!-- RSI_INTERNAL_AGENT:` marker. **Does NOT reject `myCastle`'s existing `provider:` / `model:` frontmatter.**
  - `run_preflight(*, fleet: str = "colab", model: str = "qwen4-35b-official", gpu_tier: Optional[str] = None, full_remote_check: bool = True, require_colab: bool = True, require_agy: bool = False, paths: Optional[RsiPaths] = None, repos: Optional[RsiRepos] = None) -> PreflightReport` — executes independent checks concurrently via `ThreadPoolExecutor` and raises `PreflightError` aggregating all failures.

#### E. `platodoom/rsi/omp_runner.py`
- **Responsibility:** Own the single-VM Colab Qwen4 endpoint lifecycle (`EndpointManager`) and wrap `scripts/omp_qwen_adapter.py:run_omp_turn()` for both Step 2 scorers and Step 3 self-improvement agent, including GPU-tier KV-aware concurrency resolution, transport/tunnel-drop classification, and isolated `--session-dir` management.
- **Data Structures:**
  - `EndpointContext` (dataclass): `endpoint_url: str`, `api_key: str`, `model_id: str`, `served_model_id: str`, `gpu_tier: str`, `context_window: int`, `live_model_record: Optional[Dict[str, Any]]`, `session: PlatodoomSession`, `reused_warm: bool`, `lease_acquired: bool`.
  - `EndpointUnreachableError(RuntimeError)` — raised when endpoint `/models` or `/health` probe fails or mid-turn streaming encounters connection/tunnel drop (`502`/`503`/DNS/reset).
  - `OmpTurnResult` (dataclass): `ok: bool`, `session_id: Optional[str]`, `response: str`, `reasoning: Optional[str]`, `error: Optional[str]`, `tool_events: List[Dict[str, Any]]`, `files_modified: List[str]`, `steps: int`, `is_endpoint_drop: bool`.
- **Functions:**
  - `resolve_gpu_concurrency(gpu_tier: Optional[str], explicit_concurrency: Optional[int]) -> int` — returns `explicit_concurrency` if provided (`>= 1`); otherwise `2` for `H100`/`G4`, `1` for `A100-80GB` (conservative default `1` if unknown).
  - `class ColabEndpointManager`:
    - `__init__(model_alias: str, gpu_tier: Optional[str], workspace_dir: Path, logger: Any)`
    - `acquire(cancel_event: Optional[threading.Event] = None) -> EndpointContext` — thread-safe (`threading.Lock`) lazy singleton acquisition. Constructs `PlatodoomSession(..., active_model=model_alias, gpu_tier=gpu_tier, enable_vision=False, access_mode="workspace-write")` (never prompts `Vision? [y/N]`), calls `try_attach_warm_endpoint()` first, and only if `None` calls `ensure_endpoint(auto_provision=True, headless_launch=True)`. Performs a single `/models` probe (`probe_colab_qwen_endpoint`) at acquisition time to populate `served_model_id`, `context_window`, and `live_model_record` (eliminating ~750 redundant per-turn `/models` HTTP roundtrips). Reuses this single VM for all Step 2 and Step 3 `omp` calls.
    - `probe_alive(timeout_sec: float = 3.0) -> bool` — calls `curation.api_client.probe_colab_qwen_endpoint()` to distinguish a transient scorer failure from a dropped `ngrok`/Cloudflare tunnel.
    - `release() -> None` — calls `session.release_lease()` without terminating the warm Colab VM.
  - `run_omp_rsi_turn(*, endpoint: EndpointContext, prompt: str, cwd: Path, add_dirs: Sequence[Path], session_dir: Path, tools: Sequence[str], max_time_sec: Optional[float] = None, resume_session_id: Optional[str] = None, continue_session: bool = False, cancel_event: Optional[threading.Event] = None) -> OmpTurnResult` — delegates strictly to `scripts.omp_qwen_adapter.run_omp_turn(...)` with `no_session=False`, `session_dir=session_dir`, `no_skills=True`, `no_rules=True`, `no_context_files=True`, `no_extensions=True`, `no_lsp=True`, `auto_approve=True`, `vision=False`, `enable_preflight_offload=False`, `enable_completion_closeout=False`, `verify_endpoint=False`, `live_model_record=endpoint.live_model_record`, `context_window=endpoint.context_window`, `gpu_tier=endpoint.gpu_tier`. Re-probes `probe_colab_qwen_endpoint` ONLY when `res["ok"]` is False without tool output or with transport errors to detect endpoint/tunnel drops cleanly.

#### F. `platodoom/rsi/agy_runner.py`
- **Responsibility:** Execute local `agy -p ... --output-format stream-json` turns (for `--fleet colab-agy` Step 2 `trust`/`skill-attribution` or `--single-chat`, and Step 3 `gemini-4-neon-xhigh`), parse NDJSON streams, detect `429 RESOURCE_EXHAUSTED` quota errors with reset duration parsing, register `conversation_id` immediately into `rsi_internal_ids`, and archive + delete conversations via `agy conversations clean --yes <id>`.
- **Data Structures:**
  - `AgyExecutionError(RuntimeError)` with `conversation_id: Optional[str]`, `exit_code: Optional[int]`, `is_quota_exhausted: bool`, `quota_bucket: str`, `reset_text: Optional[str]`, `reset_wait_sec: Optional[float]`, `reset_at_iso: Optional[str]`.
  - `AgyTurnResult` (dataclass): `conversation_id: Optional[str]`, `status: str`, `response_text: str`, `structured_output: Any`, `duration_seconds: Optional[float]`, `usage: Optional[Dict[str, Any]]`.
- **Functions:**
  - `infer_quota_bucket(model: str, provider: str = "agy") -> str`
  - `parse_quota_reset_info(text: str) -> Tuple[Optional[str], Optional[float], Optional[str]]` — mirrors `parseQuotaResetInfo()` in `myCastle/rsi/agy-runner.mjs`.
  - `run_agy_stream_json(*, prompt: str, model: str, json_schema: Optional[Union[str, Dict[str, Any]]] = None, add_dirs: Sequence[Path] = (), cwd: Optional[Path] = None, timeout_sec: Optional[float] = None, resume_conversation_id: Optional[str] = None, cancel_event: Optional[threading.Event] = None, on_conversation_id: Optional[Callable[[str], None]] = None, paths: Optional[RsiPaths] = None) -> AgyTurnResult` — passes `--print-timeout 0s` unless `timeout_sec` is explicitly set, `--disable-slash-commands`, `--dangerously-skip-permissions`, and `--add-dir` for normalized existing directories. Terminates child cleanly (`SIGTERM` → 3s → `SIGKILL`) on `cancel_event` or `timeout_sec`.
  - `archive_and_clean_rsi_conversation(*, conversation_id: str, run_id: str, label: str = "rsi", logger: Any = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — serialized via module `threading.Lock` for `agy conversations clean --yes <id>`; copies `transcript.jsonl` + `transcript_full.jsonl` into `~/.rsi/runs/<RUN_ID>/internal-transcripts/<sanitized_label>__<id>/` before cleaning and removing `brain/<id>/`.

#### G. `platodoom/rsi/score.py`
- **Responsibility:** Step 2 Independent 10-Scorer orchestrator: trace verification, crash-resume cache check, 0-LLM diff-gated `not_applicable` short-circuit, verbatim `scorers/*.md` & combined `--single-chat` prompt rendering, dual-lane worker pool (`omp` lane + optional `agy` lane), deterministic schema + semantic evidence/attribution validation with max **1** same-session `--resume`/`--continue` retry, atomic `<scorer>.{json,md}` / `.error.json` persistence, `score-index.json` assembly, and safe `watermark.json` commit.
- **Data Structures:**
  - `ScorerTemplate` (dataclass): `spec: ScorerSpec`, `prompt_path: Path`, `template_body: str`, `json_schema_obj: Dict[str, Any]`, `json_schema: str`.
  - `ScorerOutputValidationError(ValueError)`.
  - `ValidatedVerdict` (TypedDict): `label: str`, `score: Optional[float]`, `status: Literal["PASS", "FAIL", "NOT_APPLICABLE"]`, `summary: str`, `implicated_files: List[str]`, `evidence: List[Dict[str, str]]`.
  - `ScoreIndex` (TypedDict matching `myCastle/rsi/score.mjs` L1787–1803): `run_id`, `mode`, `no_watermark`, `created_at`, `scored_at`, `session_count`, `quota_paused`, `endpoint_paused` (optional diagnostic if Colab tunnel drops), `harness_versions`, `scorer_summary`, `entries`.
- **Functions:**
  - `load_scorer_templates(paths: RsiPaths) -> Dict[str, ScorerTemplate]` — reads `myCastle/scorers/*.md`, validates frontmatter (`name`, `mode`) + `<!-- RSI_INTERNAL_AGENT: scorer -->` marker without rejecting `myCastle`'s `provider`/`model` metadata.
  - `render_scorer_prompt(tpl: ScorerTemplate, run_id: str, session: Dict[str, Any], paths: RsiPaths) -> str`
  - `render_combined_session_scorer_prompt(tasks_for_session: Sequence[Tuple[ScorerSpec, ScorerTemplate]], run_id: str, session: Dict[str, Any], paths: RsiPaths) -> str` — preserves exact `myCastle/rsi/score.mjs` L191–252 anti-halo structure (facts before label, hard checks first → style last, no overall grade).
  - `try_extract_json_object(raw: Any) -> Optional[Dict[str, Any]]` — parses direct JSON, ` ```json ` fenced JSON, or outermost `{...}` object in `omp` prose.
  - `validate_scorer_output(spec: ScorerSpec, raw: Any) -> ValidatedVerdict` — enforces `summary` non-empty, `evidence[]` shape (`description`, `turn_range`, `command`, `diff_ref`), `implicated_files[]` strings, valid `label` enum, non-empty `evidence[]` on `FAIL`, and non-empty `implicated_files[]` on `skill-attribution-scorer` `FAIL`.
  - `render_score_markdown(record: Dict[str, Any]) -> str` — exact markdown format matching `myCastle/rsi/score.mjs` L368–415.
  - `run_score_stage(opts: RsiCliOptions, manifest: Dict[str, Any], endpoint_mgr: Optional[ColabEndpointManager], logger: Any, cancel_event: threading.Event, deadline_epoch: Optional[float] = None) -> Dict[str, Any]`

#### H. `platodoom/rsi/git_gh.py`
- **Responsibility:** All subprocess `git` and `gh` operations (read-only patch exports for Step 1, repository verification + remote SHA/dirty checks for Preflight/Report, isolated worktree provisioning/diff inspection/commit/push/cleanup, and `gh pr list` / `gh pr create --draft` for Step 3).
- **Functions:**
  - `get_harness_versions(paths: Optional[RsiPaths] = None, repos: Optional[RsiRepos] = None) -> Dict[str, Any]` → `{"agy_skills_sha", "agy_skills_dirty", "mycastle_sha", "mycastle_dirty"}`
  - `verify_repo_and_remote(repo_path: Path, check_remote: bool) -> Dict[str, Any]` → `{"path", "sha", "dirty", "remote_url"}`
  - `check_gh_auth(gh_bin: str) -> Tuple[bool, str]`
  - `export_branch_diff_to_patch(repo_path: Path, branch_name: str, dest_patch_path: Path) -> bool`
  - `export_merge_commit_diff_to_patch(repo_path: Path, commit_sha: str, dest_patch_path: Path) -> bool`
  - `export_commit_list_diff_to_patch(repo_path: Path, commit_shas: Sequence[str], dest_patch_path: Path) -> bool`
  - `provision_isolated_worktree(repo_path: Path, worktree_path: Path, branch_name: str, offline: bool) -> str` — returns `base_sha`.
  - `inspect_worktree_diff(worktree_path: Path, base_sha: str) -> Dict[str, Any]` — returns `{"changed_files": [{"rel_path": str, "status": "A"|"M"|"D"|"R"}], "full_patch": str}` including untracked files (`git status --porcelain=v1 -uall`) formatted as unified patches.
  - `commit_and_push_worktree(worktree_path: Path, branch_name: str, commit_msg: str) -> str`
  - `cleanup_worktree(repo_path: Path, worktree_path: Path, branch_to_delete: Optional[str] = None) -> None`
  - `list_recent_rsi_prs(repo_slug: str, gh_bin: str) -> List[Dict[str, Any]]`
  - `create_batch_pr(*, repo_slug: str, head_branch: str, title: str, body_file_path: Path, is_draft: bool = True, gh_bin: str = "gh") -> str`

#### I. `platodoom/rsi/guardrails.py`
- **Responsibility:** Deterministic Step 3 write-surface validation before any git commit, push, or PR creation.
- **Data Structures:**
  - `GuardrailViolationError(RuntimeError)` with `violations: List[str]` and `preserved_worktrees: Dict[str, Path]`.
- **Functions:**
  - `verify_worktree_edits(*, repo_key: str, worktree_path: Path, base_sha: str) -> Dict[str, Any]` — calls `inspect_worktree_diff(worktree_path, base_sha)` and checks every changed/added/deleted/untracked `rel_path` with `config.is_allowed_worktree_rel_path(repo_key, rel_path)`. Returns `{"ok": bool, "changed_files": list, "full_patch": str, "violations": list}`.

#### J. `platodoom/rsi/improve.py`
- **Responsibility:** Step 3 Single-Pass Self-Improvement Agent & Draft PR orchestrator.
- **Functions:**
  - `run_improve_stage(opts: RsiCliOptions, score_index: Dict[str, Any], endpoint_mgr: Optional[ColabEndpointManager], logger: Any, cancel_event: threading.Event, deadline_epoch: Optional[float] = None) -> Dict[str, Any]`
    - Returns `{"notes_path": str, "pr_urls": List[str], "dry_run_files": List[str], "skipped_zero_failures": bool, "quota_paused": Optional[Dict[str, Any]]}`.
    - Routes Step 3 execution to `omp_runner.run_omp_rsi_turn()` when `opts.fleet == "colab"` (with `tools=["read","edit","write","bash","grep","glob","find"]`, `enable_preflight_offload=False`, `session_dir=run_dir/"internal-transcripts"/"self-improvement-agent"`) or to `agy_runner.run_agy_stream_json(model="gemini-4-neon-xhigh")` when `opts.fleet == "colab-agy"`.

---

### 3.2 Locked Cross-Slice Contracts (`storage-implementer` & `optimization-implementer`)

For `architecture-implementer` and `implementation-coordinator` alignment, `storage-implementer`'s modules must expose these exact Python symbols & return contracts:
- `platodoom/rsi/config.py`: `resolve_rsi_paths(env=None)`, `resolve_rsi_repos(paths, env=None)`, `SCORERS`, `SCORER_BY_NAME`, `SELF_IMPROVEMENT_SPEC`, `SINGLE_CHAT_SCORER_MODEL`, `RSI_INTERNAL_PROMPT_MARKER`, `build_scorer_schema_object(spec)`, `build_combined_scorer_schema_object(specs)`, `map_label_to_verdict(spec, label)`, `is_allowed_worktree_rel_path(repo_key, rel_path)`.
- `platodoom/rsi/fs_utils.py`: `ensure_dir_cached(path)`, `write_atomic(path, text)`, `read_json_safe(path)`, `file_exists(path)`, `parse_frontmatter(markdown)` → `{"valid": bool, "fields": dict, "body": str, "error": Optional[str]}`, `parse_duration_sec(raw, default=None)`, `generate_run_id()`, `create_run_logger(log_path)`, `to_sqlite_utc_now()`.
- `platodoom/rsi/state.py`: `load_watermark(paths)` → `{"raw": dict, "scored_set": set[str], "internal_set": set[str]}`, `register_rsi_internal_id(conversation_id, paths=None)`, `commit_scored_sessions(run_id, completed_session_ids, no_watermark, advance_last_run=True, paths=None)`, `flush_watermark_queue()`.
- `platodoom/rsi/extract.py`: `run_extract_stage(opts, logger, cancel_event)` → `RunManifest` dict (`run_id`, `mode`, `since`, `limit`, `created_at`, `no_watermark`, `harness_versions`, `sessions[]`).
- `platodoom/rsi/report.py`: `find_prior_watermarked_score_index(exclude_run_id, paths=None)`, `format_run_delta_summary(current_score_index, prior_score_index=None)`, `run_status_command(paths=None)`, `run_trend_command(last=None, from_run_id=None, to_run_id=None, include_calibration=False, paths=None)`.

---

## 4. Module Dependency Graph (Strictly Acyclic Layered DAG)

```mermaid
flowchart BT
    %% Layer 0: Foundation (storage-implementer)
    cfg["rsi/config.py"]
    fsu["rsi/fs_utils.py"]
    st["rsi/state.py"]
    st --> cfg
    st --> fsu

    %% Layer 1: Adapters & Primitives (optimization + architecture)
    platocfg["platodoom/config.py"]
    cat["platodoom/catalog.py"]
    onb["platodoom/onboarding.py"]
    sess["platodoom/session.py"]
    omp_adp["scripts/omp_qwen_adapter.py"]
    tools["platodoom/tools.py"]
    cfg --> platocfg

    gitgh["rsi/git_gh.py"]
    gitgh --> cfg
    gitgh --> fsu

    omprun["rsi/omp_runner.py"]
    omprun --> cfg
    omprun --> fsu
    omprun --> omp_adp
    omprun --> sess
    omprun --> cat

    agyrun["rsi/agy_runner.py"]
    agyrun --> cfg
    agyrun --> fsu

    %% Layer 2: Data & Guardrails
    qcoal["rsi/qwen_coalesce.py"]
    qcoal --> cfg
    qcoal --> fsu

    dgen["rsi/diff_gen.py"]
    dgen --> cfg
    dgen --> fsu
    dgen --> gitgh

    guard["rsi/guardrails.py"]
    guard --> cfg
    guard --> gitgh

    %% Layer 3: Pipeline Stages & Reporting
    pref["rsi/preflight.py"]
    pref --> cfg
    pref --> fsu
    pref --> gitgh
    pref --> cat
    pref --> onb
    pref --> omp_adp

    ext["rsi/extract.py"]
    ext --> cfg
    ext --> fsu
    ext --> st
    ext --> qcoal
    ext --> dgen
    ext --> gitgh

    scr["rsi/score.py"]
    scr --> cfg
    scr --> fsu
    scr --> st
    scr --> omprun
    scr --> agyrun

    imp["rsi/improve.py"]
    imp --> cfg
    imp --> fsu
    imp --> st
    imp --> omprun
    imp --> agyrun
    imp --> gitgh
    imp --> guard

    rep["rsi/report.py"]
    rep --> cfg
    rep --> fsu
    rep --> st
    rep --> gitgh

    %% Layer 4: CLI & Packaging
    rsicli["rsi/cli.py"]
    rsicli --> cfg
    rsicli --> fsu
    rsicli --> st
    rsicli --> pref
    rsicli --> ext
    rsicli --> scr
    rsicli --> imp
    rsicli --> rep
    rsicli --> omprun

    pcli["platodoom/cli.py"] --> rsicli
    mjs["bin/platodoom.mjs"] -.->|"bundles manifest"| pcli
```

---

## 5. Runtime Execution DAG: Sequential Gates vs. Parallel Lanes

### 5.1 `platodoom rsi preflight` (Zero LLM Calls, Zero GPU Boot)
- **Sequential Entry:** Parse CLI flags → resolve `RsiPaths` & `RsiRepos`.
- **Parallel Fan-Out (`ThreadPoolExecutor`):**
  1. Validate Qwen4 model/GPU tier/precision via `platodoom.catalog`.
  2. Check Colab auth (`platodoom.onboarding.get_auth_status`) — fails fast on mock profile.
  3. Check `omp` + `bun` binaries (`resolve_omp_runtime_env`).
  4. Check `agy --version` (ONLY when `--fleet colab-agy`).
  5. Check `myCastle` git checkout + remote.
  6. Check `agy-skills` git checkout + remote + `GEMINI.md`.
  7. Check `gh auth status` (when live PRs apply, i.e., not `--dry-run`).
  8. Validate all 10 `myCastle/scorers/*.md` + `myCastle/rsi/self-improvement-agent.md` frontmatter and `<!-- RSI_INTERNAL_AGENT:` marker.
- **Sequential Exit:** Aggregate all failures into `PreflightError` or print summary and exit `0`.

### 5.2 `platodoom rsi run` Sequential vs. Parallel Stages

1. **Stage Gate 0 — Preflight (Sequential):** Run `run_preflight()` tailored to `--fleet`, `--stage`, `--dry-run`, `--scorer`, `--single-chat` (e.g., `require_agy = (fleet == "colab-agy")` and only require `gh auth` when `stage in {"improve", "all"} and not dry_run`).
2. **Stage 1 — `extract` (Sequential Stage Gate):**
   - If `--stage all` and `--run-id` already has `manifest.json` (and not `--force-rescore`), reuse existing `manifest.json` immediately.
   - Otherwise run `run_extract_stage()` (read-only SQLite + transcript scan + Sandcastle `.log` discovery + lossless Qwen coalescing + read-only `diffs/*.patch` + atomic `manifest.json`).
3. **Stage 2 — `score` (3-Phase Hybrid Sequential + Parallel DAG):**
   - **Phase 2a (Sequential Preparation):**
     - Verify native trace file existence & non-zero size (`transcript_path` or `sandcastle_log_path`). Missing/0-byte trace → immediately persist `<scorer>.error.json` (`status: "ERROR"`) for all target scorers on that session.
     - Check `~/.rsi/runs/<RUN_ID>/scores/<session_id>/<scorer>.{json,md}`: unless `--force-rescore`, reuse valid completed verdicts immediately.
     - Evaluate `diff_gate == "any_diff"`: if `session["diff_path"] is None`, write `<scorer>.json` + `<scorer>.md` with `status: "NOT_APPLICABLE"`, `label: "not_applicable"`, `auto_skipped: True` (**0 LLM calls**).
     - Order remaining pending tasks via **Session-Grouped LPT** (largest session byte weight first; within each session, descending `priority_weight`) so consecutive scorers on the same session hit the same vLLM KV prefix cache on Colab.
   - **Lazy Single-GPU Gate (Sequential, Conditional):**
     - Determine if `pending_omp_count > 0` (`use_single_chat` with `fleet == "colab"`, or separate-scorers with `fleet == "colab"`, or remaining 8 scorers in `fleet == "colab-agy"`).
     - Only if `pending_omp_count > 0`: acquire `ColabEndpointManager.acquire()` (attaches warm compatible GPU or boots 1 text-only Qwen4 VM), resolve `colab_concurrency = resolve_gpu_concurrency(endpoint.gpu_tier, opts.concurrency)` (`2` on `H100`/`G4`, `1` on `A100-80GB`).
   - **Phase 2b (Parallel Dual-Lane Execution):**
     - **Colab `omp` Lane (`ThreadPoolExecutor(max_workers=colab_concurrency)`):**
       - Processes `omp_queue` (or `session_groups_queue` in `--fleet colab --single-chat`).
       - Turn 1: `run_omp_rsi_turn(..., tools=["read","grep","glob"], session_dir=run_dir/"internal-transcripts"/f"{sid}__{label}", enable_preflight_offload=False)`.
       - Parse + validate JSON (`validate_scorer_output` / `validate_group_payload`).
       - On validation failure (and not canceled, and `res.session_id` or `session_dir` exists): **at most 1 follow-up turn** in that exact same `omp` session (`resume_session_id=res.session_id` if available, else `continue_session=True`) naming only the failing validation rule(s).
       - Persist `<scorer>.json` + `<scorer>.md` (removing stale `.error.json`), or `<scorer>.error.json` on unrecoverable validation/execution error.
       - On `EndpointUnreachableError` (tunnel/VM drop): trip `omp_endpoint_dropped` breaker, do not write bogus `.error.json` for unrun tasks, exit lane cleanly.
     - **Local `agy` Lane (`ThreadPoolExecutor(max_workers=opts.agy_concurrency)`, default `1`):**
       - Active ONLY when `opts.fleet == "colab-agy"` (handles `trust-anti-reward-hacking-scorer`, `skill-attribution-scorer`, or `--single-chat` on `gemini-4-hydrogen-high`).
       - Registers `conversation_id` via `on_conversation_id` → `register_rsi_internal_id()`.
       - On semantic validation failure: **at most 1 same-conversation `--resume` turn**.
       - `finally`: always calls `archive_and_clean_rsi_conversation(...)`.
       - On `429 RESOURCE_EXHAUSTED`: if `--wait-for-quota`, requeue task and sleep abortably until reset + 15s buffer; else trip per-bucket `quota_state` circuit breaker.
     - Note: In `--fleet colab-agy --separate-scorers`, Lane A (`omp`) and Lane B (`agy`) execute **in parallel** concurrently, bounded independently by `colab_concurrency` and `agy_concurrency=1`.
   - **Phase 2c (Sequential Atomic Index & Safe Watermark Commit):**
     - Merge `entry_by_pair_key` with any prior `score-index.json` entries (when `--session` or `--scorer` filtered).
     - Compute `scorer_summary` and atomically write `score-index.json` (including `quota_paused` / `endpoint_paused` + exact `platodoom rsi run --run-id <RUN_ID> ...` resume command if paused).
     - If not `--scorer` and not `--no-watermark`: commit `scored_ids` strictly for sessions with 10/10 non-`ERROR` entries; advance `last_run_at`/`last_run_id` ONLY when `!quota_paused and !endpoint_paused and !cancel_event.is_set() and not opts.session_filter`.
4. **Stage 3 — `improve` (Sequential + Parallel Worktree Guardrail/PR Fan-Out):**
   - If `--stage all` and Step 2 paused (`quota_paused` or `endpoint_paused`), halt cleanly before Step 3 and print resume command.
   - Filter `score-index.json` entries to `status == "FAIL"`. If `0` FAILs → write zero-edit `self-improvement-notes.md` and exit cleanly (`0` LLM calls).
   - **Parallel Provisioning:** Fetch recent `rsi/*` PRs (unless `--dry-run`) + `provision_isolated_worktree` for `agy-skills` + `provision_isolated_worktree` for `myCastle` under `~/.rsi/worktrees/<RUN_ID>/` on branch `rsi/<RUN_ID>`.
   - **Lazy Single-GPU Gate (if `--stage improve` ran standalone under `--fleet colab`):** Acquire single warm Qwen4 endpoint via `ColabEndpointManager.acquire()`.
   - **Sequential Single-Pass Agent:**
     - Render `myCastle/rsi/self-improvement-agent.md` verbatim (7 template placeholders).
     - Execute `omp` (`tools=["read","edit","write","bash","grep","glob","find"]`, `enable_preflight_offload=False`) or `agy` (`gemini-4-neon-xhigh`, registering + archiving + cleaning `conversation_id`).
     - Write `self-improvement-notes.md` and print to stdout.
   - **Parallel Write-Surface Verification:** Run `verify_worktree_edits()` on both worktrees. Any violation → hard abort (`GuardrailViolationError`) and preserve `~/.rsi/worktrees/<RUN_ID>/`.
   - **Publication:**
     - `0` changed files → clean restraint pass + cleanup worktrees.
     - `--dry-run` → write `dry-run-prs/<repo>.patch` + `<repo>-pr.json` + cleanup worktrees.
     - Live → parallel per modified repo: `commit_and_push_worktree()` + `create_batch_pr(is_draft=True)` (max 1 Draft PR per modified repo) + cleanup worktrees (preserve on error).
5. **Post-Run Finalization (`finally`):**
   - Print `format_run_delta_summary(score_index, prior_score_index)` when `score_index` was produced.
   - Call `endpoint_mgr.release()` (`release_lease()` only — keeps warm Colab Qwen4 VM running).
   - Flush watermark queue and close run logger.

---

## 6. Verification Mapping to Acceptance Matrix

- **Unit & Integration Tests (`tests/test_rsi_pipeline_and_cli.py`):**
  - Early CLI dispatch (`platodoom rsi ...` does not collide with `build_arg_parser()`).
  - `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` includes every `platodoom/rsi/*.py` file and `computeSourceDigest()` passes.
  - `preflight` fails fast with non-zero exit on invalid Qwen4 GPU/precision, mock Colab auth, missing `myCastle`/`agy-skills`, or missing `omp`/`agy`/`gh`.
  - Step 2 validation + 1-turn `--resume`/`--continue` retry succeeds on second valid JSON and persists `status: "ERROR"` after 2 invalid attempts; `diff_path=None` short-circuits 3 diff-gated scorers with 0 LLM calls.
  - Step 3 write-surface guard blocks disallowed paths (including untracked `.sandcastle/tmp/` files) and preserves worktrees.
- **Live End-to-End Verification (Stage 4):**
  - `platodoom rsi preflight` exits `0` with `0` GPU boots.
  - `platodoom rsi run --mode seed --limit 3 --no-watermark --dry-run` boots/attaches at most `1` text-only Colab Qwen4 GPU (kept warm on exit), produces byte-compatible `~/.rsi/` artifacts, consumes `$0` external API / `0%` `agy` quota, and is readable in `< 1.0 s` by both `platodoom rsi status|trend` and `myCastle/bin/rsi status|trend`.
