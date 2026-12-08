# Cross-Domain Performance & Optimization Plan (`platodoom rsi` / FS-007)

**Run ID:** `20261208T004811-059-ljfh`
**Author:** `optimization-planner`
**Governing Inputs:** [`refined-specification.md`](./refined-specification.md), [`codebase-map.md`](./codebase-map.md), [`LANGUAGE.md`](../../LANGUAGE.md)

---

## 1. Executive Summary & 3-Way Stage 3 Ownership Alignment

This plan establishes a bottleneck-driven, cross-domain optimization baseline for `platodoom rsi` grounded directly in the measured host/GPU/corpus characteristics (`8 GiB` Mac RAM, `1,156+` Antigravity transcripts up to `6.21 MB`, Qwen4 `1M` context KV/GDN math, and `myCastle/bin/rsi` byte-compatibility) while preserving strict zero-overlap Stage 3 file ownership:

| Stage 3 Implementer | Owned Files | Primary Optimization Mandate |
|---|---|---|
| **`optimization-implementer`** | `platodoom/{tools,session,catalog,config,onboarding}.py`, `scripts/omp_qwen_adapter.py`, `tests/test_rsi_omp_and_caps_cleanup.py` | Remove unauthorized `24 KB` / `400`-line, `16`-step, `2,048`-tok, `300s`, and `18K`-tok caps at source; guard `timeout=None` in `_open_session_http_request()`; expose clean `omp` isolation flags & `enable_preflight_offload=False` + `enable_completion_closeout=False`; align `tunnel_provider` label to `"ngrok"`. |
| **`storage-implementer`** | `platodoom/rsi/{config,fs_utils,state,qwen_coalesce,diff_gen,extract,report}.py`, `tests/test_rsi_extract_state_report.py` | Achieve `< 1.0 s` `status`/`trend` via `score-index.json`-only reads; `mtime`-first pruning across `1,156+` transcripts; depth/inode-bounded Sandcastle discovery; `O(1)` memory streaming Qwen coalescing; amortized `score-index.json` atomic flushes. |
| **`architecture-implementer`** | `platodoom/cli.py`, `bin/platodoom.mjs`, `platodoom/rsi/{__init__,cli,preflight,omp_runner,agy_runner,score,git_gh,guardrails,improve}.py`, `tests/test_rsi_pipeline_and_cli.py` | GPU KV-aware Colab concurrency (`2` on `H100`/`G4`, `1` on `A100-80GB`); independent `--agy-concurrency 1` RAM protection; session-grouped LPT scheduling for vLLM prefix-cache & OS page-cache locality; single run-start endpoint verify (`verify_endpoint=False` per scorer); auto-N/A & 0-FAIL short-circuits. |

---

## 2. Algorithmic & Memory Efficiency

### 2.1 Remove Unauthorized Context & Read-Slice Choking (`optimization-implementer`)
- **`platodoom/tools.py` (`tool_read_file`, L199–L200, L218, L482, L531–L557):**
  - Remove `MAX_READ_FILE_LINES = 400` and `MAX_READ_FILE_BYTES = 24576` truncation inside `tool_read_file()`.
  - Preserve explicit `start_line`/`end_line` ranged slicing when provided by callers, fast `8192`-byte null-byte binary rejection, and `.env` secret redaction.
  - *Trade-off:* Eliminates forced multi-roundtrip pagination stalls when reading large logs/diffs while retaining explicit caller line-range control.
- **`platodoom/catalog.py` (`resolve_model_context_profile`, L6710–L6780):**
  - Currently `class_cap` hard-clamps `max_turn0_prompt_tokens` to `18,000` (`16,000` for `class_d_heavy_reasoning`, `20,000` for `class_b_non_reasoning`) for any `eff_window >= 65536`. On Qwen4 (`eff_window = 1,048,576`), `min(18000, int(net_working * 0.50), ...)` wastes `> 98%` of the context window and triggers unnecessary `prepare_preflight_prompt()` offloading.
  - **Fix:** Scale `class_cap` proportionally for `eff_window >= 262144` (e.g., `class_cap = int(eff_window * 0.50)` → `~515,000` Turn-0 tokens on `1M` Qwen4), while retaining conservative `16K`–`20K` Turn-0 caps for `64K`–`128K` models.
- **`platodoom/session.py` (`run_turn`, L5957, L6181):**
  - Replace `max_tool_steps: int = 16` with `max_tool_steps: Optional[int] = None` (unbounded unless `max_hops`, `max_steps`, or an explicit positive `max_tool_steps` is supplied).
  - Remove `max_tokens=2048` fallback (`L6181`); omit `max_tokens` when unset (or defer to model profile `output_reserve_tokens`) so deep reasoning/Step 3 edits are never truncated at 2048 tokens.

### 2.2 `O(1)` Memory Streaming Qwen Coalescing (`storage-implementer`)
- **`platodoom/rsi/qwen_coalesce.py`:**
  - Never load multi-megabyte `.log` files into `readlines()` or accumulate full transcripts in memory.
  - Stream raw `.log` line-by-line, coalescing consecutive `token_delta` / `reasoning_delta` events in a small bounded buffer flushed on step/tool/message boundaries directly into a same-filesystem temp file (`os.fsync` + `os.replace` to `qwen-logs/<session_id>.jsonl`).
  - Extract `step_count`, `tool_call_count`, `file_edit_count`, and `loaded_skills` in the same single streaming pass (`O(1)` memory, `O(N)` single disk read).

### 2.3 Early `mtime` Pruning in Step 1 Discovery (`storage-implementer`)
- **`platodoom/rsi/extract.py`:**
  - Across `1,156+` brain directories (`p95 = 733.4 KB`, `max = 6.21 MB` for `transcript.jsonl`; `max = 9.08 MB` for `transcript_full.jsonl`), call `os.stat()` on `transcript.jsonl` **before** opening or JSON-parsing any file.
  - Immediately skip files whose `mtime < since_epoch` or `mtime > now - 300.0` (active `< 5m` guard), or whose directory ID is already in `scored_ids` (unless `--force-rescore`) or `rsi_internal_ids`.
  - Never open `transcript_full.jsonl` during Step 1 discovery/eligibility checks; consult it lazily in `diff_gen.py` **only** when `transcript.jsonl` has `truncated_fields` on edit/write tool calls.
  - In Sandcastle log directory scanning, prune `PRUNED_DIR_NAMES` (`Library`, `.Trash`, `node_modules`, `.git`, `.cache`, `Applications`, `.rsi`, `.platodoom`, `dist`, `build`, `.venv`, `venv`) **before** descending, cap traversal depth `<= 3`, and deduplicate real directories via `(st_dev, st_ino)`. Explicitly skip `~/.platodoom/sessions/` and `<project>/.platodoom/sessions/`.

---

## 3. Data-Intensive Throughput, Concurrency & Host RAM Protection

### 3.1 GPU KV-Aware Colab Concurrency (`architecture-implementer`)
Grounded in `platodoom/catalog.py:estimate_model_kv_and_state_footprint()` (`L6235–L6280`) for `qwen4-35b-official` FP8 (`39.7 GiB` weights, `20.5 GB` host-RAM PLE, `~6.5 GiB` runtime):

| GPU Tier | KV Cache Dtype (`sm`) | Free VRAM After Weights | KV + GDN / 1M Seq | Safe Default `--concurrency` |
|---|---|---|---|---|
| **`G4` (96 GB)** | `nvfp4` | `~48.8 GiB` | `~6.00 GiB` | **`2`** |
| **`H100` (80 GB)** | `nvfp4` | `~33.0 GiB` | `~6.00 GiB` | **`2`** |
| **`A100-80GB` (80 GB)** | `bf16` (`sm_80 < sm_89`) | `~33.0 GiB` | **`~20.69 GiB`** | **`1`** |

- **`platodoom/rsi/score.py` & `cli.py`:** When `--concurrency` is omitted, resolve default dynamically from the live/target `gpu_tier` (`2` for `H100`/`G4`, `1` for `A100-80GB`), while honoring any explicit positive integer `--concurrency N`. This prevents catastrophic vLLM KV preemption thrashing on `A100-80GB` while doubling throughput on `H100`/`G4`.

### 3.2 Local `8 GiB` Mac RAM Protection (`architecture-implementer` & `optimization-implementer`)
- **Independent Local `agy` Semaphore (`--agy-concurrency 1`):**
  - Each `agy` subprocess spawns ~16 MCP servers on the `8 GiB` macOS host. In `--fleet colab-agy`, enforce a dedicated `agy` semaphore defaulting strictly to **`1`** (`--agy-concurrency 1`), decoupled from remote Colab `--concurrency`. Thus `2` remote Colab `omp` workers and `1` local `agy` worker can progress concurrently without local OOM thrashing.
- **Zero-Plugin `omp` Step 2 Isolation:**
  - `scripts/omp_qwen_adapter.py:run_omp_turn()` must expose and forward `add_dirs` (repeatable `--add-dir`), `no_skills`, `no_rules`, `no_context_files`, `no_extensions`, `no_lsp`, and `max_time_sec` (emitting `--max-time` only when explicitly positive).
  - Step 2 `omp` scorer invocations MUST pass `tools="read,grep,glob"`, `no_lsp=True`, `no_skills=True`, `no_rules=True`, `no_context_files=True`, `no_extensions=True`, `auto_approve=True`, `enable_preflight_offload=False`, and `enable_completion_closeout=False` — guaranteeing zero local LSP/MCP spawns, zero ambient rule pollution, and zero `.sandcastle/tmp/` files.
  - Step 3 `omp` invocation MUST also pass `enable_preflight_offload=False` and `enable_completion_closeout=False` (with `tools="read,edit,write,bash,grep,glob,find"`) so isolated worktrees (`~/.rsi/worktrees/<RUN_ID>/`) remain clean of `.sandcastle/tmp/` artifacts.

---

## 4. Work Elimination, Prefix Caching & I/O Amortization

### 4.1 vLLM Prefix Caching & Session-Grouped LPT Scheduling (`architecture-implementer`)
- `notebooks/serve_sandcastle_vllm.ipynb` (`L6315–L6316`) already boots Qwen4 with `--enable-prefix-caching --enable-chunked-prefill`.
- **Session-Grouped LPT Queue Ordering:** Sort Step 2 `pending_tasks` by `(session_weight_desc, session_id_asc, scorer_priority_desc)` where `session_weight = trace_bytes + step_count * 256` (mirroring `myCastle/rsi/score.mjs` `L745–L754`).
  - Keeps OS file cache warm on multi-MB `transcript.jsonl` / `transcript_full.jsonl` files across a session's scorers.
  - Ensures that `--single-chat` turns and any same-session `--continue` / `--resume` validation follow-up turn achieve **~100% KV prefix-cache hit** on the already-read trace and rubric prefix.
- **Deterministic Prompt & `models.yml` Stability:** Never inject timestamps, random UUIDs, or varying tool lists into `--append-system-prompt` or `models.yml` between retries so vLLM prefix-cache block hashes stay identical.

### 4.2 Eliminating Redundant Tunnel Probes & `models.yml` Lock Contention (`architecture-implementer`)
- **Single Stage-Start Verification:** `run_omp_turn(..., verify_endpoint=True)` probes `/v1/models` on every call (`L1779–L1803`). On a 75-session run (`<= 750` scorer calls), that wastes up to `750` synchronous HTTP roundtrips over the Colab tunnel!
- **Optimization:** Have `score.py` verify the single warm Qwen4 endpoint **once** at stage start (via `PlatodoomSession.try_attach_warm_endpoint()` / `ensure_endpoint(..., enable_vision=False)`), pre-sync `models.yml` once into the run's shared `agent_dir`, and pass `verify_endpoint=False` + `live_model_record=<cached>` to every per-scorer `run_omp_turn()` call. Re-probe `/models` or `/health` **only** when a call fails with a transport/stream error to trip the tunnel-drop circuit breaker.

### 4.3 Zero-LLM Short-Circuits (`architecture-implementer`)
- **Diff-Gated Auto-N/A:** Immediately write `not_applicable` (`score=None`, `auto_skipped=True`) with **`0` LLM calls** for `code-quality-scorer`, `unnecessary-test-removal-scorer`, and `redundant-tests-scorer` whenever `session.diff_path` is `None`.
- **Crash-Resume Reuse:** Reuse any valid existing `<scorer>.json` + `<scorer>.md` unless `--force-rescore` is set.
- **Zero-Failure Step 3 Bypass:** If `score-index.json` has `0` `FAIL` entries, write `self-improvement-notes.md` and exit cleanly with **`0` LLM calls** and **`0` git worktree allocations**.
- **Lazy Colab Endpoint Acquisition:** Acquire/boot the single warm text-only (`enable_vision=False`) Qwen4 endpoint **only** when `pending_omp_tasks > 0` (or Step 3 `FAIL` count `> 0` under `--fleet colab`), eliminating cold GPU boots entirely on fully cached/auto-N/A/zero-failure runs.
- **Cross-Slice Contract Alignment (`omp_qwen_adapter.py` & `fs_utils.py`):**
  - `scripts/omp_qwen_adapter.py:run_omp_turn()` returns `"session_id"` (not `"omp_session_id"`); `omp_runner.py` must read `res["session_id"]` for same-session `--resume` / `--continue` retries.
  - `platodoom/rsi/fs_utils.py:write_atomic_json()` must preserve insertion order (`sort_keys=False`, `indent=2`, `ensure_ascii=False`, trailing `\n`) with `os.fsync()` + `os.replace()` for byte-compatibility with `myCastle/bin/rsi` (rather than `platodoom/config.py`'s `sort_keys=True` helper).

### 4.4 `< 1.0 s` Local Reporting & Amortized Index Flushes (`storage-implementer`)
- **`platodoom rsi status` & `trend` (`platodoom/rsi/report.py`):**
  - Read **only** `~/.rsi/state/watermark.json` and `~/.rsi/runs/*/score-index.json` via `os.scandir()`. Never open `manifest.json` or per-scorer `scores/<sid>/*.json` files.
  - In `status`, invoke `git rev-parse HEAD` + `git status --porcelain` at most **once** per repo (`agy-skills`, `myCastle`) concurrently with reading `score-index.json`.
  - In `trend`, skip live `git` subprocesses completely—read `harness_versions` directly from each `score-index.json`. Target wall-clock budget: **`< 150 ms`** (well inside the `< 1.0 s` SLA).
- **Amortized `score-index.json` Writes During Step 2 (`storage-implementer` & `architecture-implementer`):**
  - Write each `<scorer>.json` + `<scorer>.md` (or `<scorer>.error.json`) atomically immediately upon completion for crash safety.
  - Batch full `score-index.json` atomic rewrites (e.g., after every completed session or `>= 2.0 s` dirty interval, plus guaranteed `finally` flush on normal completion, quota trip, tunnel drop, or `SIGINT`/`SIGTERM`) to avoid `O(K^2)` JSON re-serialization across 750 verdicts.

---

## 5. Serving & Delivery Topologies (Streaming SSE, Timeout Removal & Tunnel Alignment)

### 5.1 Streaming SSE Resilience & `timeout=None` Guard (`optimization-implementer`)
- **`platodoom/session.py` (`_consume_chat_completion_stream`, L1861, L6274; `_open_session_http_request`, L65):**
  - Keep `stream=True` as the unconditional default so long Qwen4 prefills emit continuous SSE chunks and survive Cloudflare Quick Tunnel's `100s` TTFB ceiling whenever the fallback triggers.
  - Change `_consume_chat_completion_stream(..., timeout_sec: Optional[float] = None)` and remove the hardcoded `timeout_sec=300.0` argument at `L6274` (timeouts are strictly opt-in via `--timeout` / `--per-call-timeout`).
  - **Critical Guard:** `curation/api_client.py:_open_http_request()` (`L120`) calls `float(timeout)` on non-streaming requests, which raises `TypeError` if `timeout is None`. Inside `platodoom/session.py:_open_session_http_request()`, guard `if timeout is None:` cleanly (using `urllib.request.urlopen(req, timeout=None)` or omitting `float(None)`) so `timeout_sec=None` never crashes.
- **Default Tunnel Provider Alignment (`platodoom/config.py` L54, `platodoom/onboarding.py` L105–L111, `bin/platodoom.mjs` L212):**
  - Align default `auth.tunnel_provider` label from `"cloudflare"` to `"ngrok"` (with Cloudflare Quick Tunnel strictly as automatic fallback, matching `scripts/provision_colab_serving.py` Cell 5).
  - Add `"rsi": {"home": None, "mycastle_repo": None, "skills_repo": None}` to `DEFAULT_USER_CONFIG_SCHEMA` in `platodoom/config.py`.
- **Single Warm Text-Only GPU Lifecycle (`architecture-implementer`):**
  - Boot or attach **at most 1** text-only (`enable_vision=False`) Colab Qwen4 endpoint per run, hold its lease via `platodoom/leases.py` across Step 2 and Step 3, and call `release_lease()` on exit **without** terminating the Colab VM so subsequent runs attach in `< 1.0 s`.
