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
