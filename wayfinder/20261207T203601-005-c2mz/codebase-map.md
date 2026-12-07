# Codebase & Dataflow Map — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Target Spec:** `functional_specification_006.md` (Qwen4 Colab GPU Model Support & Interactive Pre-Boot `Vision? [y/N]` Prompt)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a Python + Node/ESM CLI wrapper (`bin/platodoom.mjs` -> `src/index.mjs` -> `platodoom/cli.py`) that orchestrates local/Colab LLM & diffusion serving, session state, and agentic tool execution.

### Active Entry Points for Spec 006
- **CLI Entry Point:** `platodoom/cli.py` (`main`, `_cmd_models`, `_build_arg_parser`)
  - Parses `--model`, `--gpu`, `--stack`, `--vision`/`--no-vision` (missing on `platodoom` CLI today; currently only on `scripts/provision_colab_serving.py`), `--non-interactive`, `--json`, `--dry-run`, `--no-colab`, `--new-gpu`, `--prompt`/`-p`.
  - Resolves config via `platodoom/config.py`, instantiates `PlatoSession` (`platodoom/session.py`), optionally attaches to a warm endpoint (`try_attach_warm_endpoint`), and either executes a one-shot prompt (`session.run_turn`) or launches `run_interactive_repl(session)` (`platodoom/repl.py`).
- **Interactive Terminal REPL:** `platodoom/repl.py` (`run_interactive_repl`, `render_startup_model_table`, `PRIMARY_MENU_MODELS`)
  - Handles interactive user turns (triggering `session.ensure_endpoint(...)` on first turn or on startup when `auto_provision_on_start=True`) and slash commands including `/model [<alias>]`.
- **Session & Endpoint Lifecycle:** `platodoom/session.py` (`PlatoSession`)
  - Manages `active_model`, `gpu_tier`, `endpoint_url`, `bearer_token`, `ensure_endpoint`, `switch_model`, `handle_slash_command`, and `run_turn`.
- **Colab Provisioning & Notebook Synthesis:** `scripts/provision_colab_serving.py`
  - Synthesizes an in-memory Colab `.ipynb` from `notebooks/serve_sandcastle_vllm.ipynb` via `synthesize_colab_notebook_json(...)`, building:
    - Cell 1 (`_build_cell1_setup_code`): provisions `/opt/vllm-venv` (`vllm==0.33.0`) on CUDA or `TPU_SAFE_SERVING_PACKAGES` on TPU.
    - Cell 3 (`_build_cell3_dual_source_code`): downloads checkpoints via `huggingface_hub.snapshot_download` with `ignore_patterns`.
    - Cell 4 (`_build_cell4_unified_server_code`): embeds `curation/colab_server.py` (`get_cell4_supervisor_source`) as the port-8000 supervisor.
    - Cell 5/6: tunnel publication and readiness verification (`/v1/models`, `/v1/chat/completions`).
- **Colab Supervisor & vLLM Launcher:** `curation/colab_server.py`
  - Runs on Colab port `8000` (`ThreadingHTTPServer`), manages child `vllm serve` processes on `127.0.0.1:8001+`, inspects checkpoints, computes physical VRAM budgets (`compute_physical_vllm_memory_budget`), synthesizes `vllm serve` CLI flags (`build_vllm_serve_args`), and handles in-place hot-swaps (`switch_model`).
- **OpenAI/OMP Client Adapter:** `scripts/omp_qwen_adapter.py`
  - Resolves live `/v1/models` context windows (`max_model_len`, `context_length`, `contextWindow`), `vision` capability, and `resolve_omp_model_compat` / `resolve_model_context_profile` for `omp`.

---

## 2. End-to-End Dataflow & Storage

### Model Selection -> GPU Boot / Hot-Swap -> vLLM Serving Flow
1. **Catalog & Compatibility Resolution (`platodoom/catalog.py`):**
   - `get_model_catalog()` / `resolve_model_profile()` resolves alias -> `BUILTIN_MODEL_CATALOG[alias]` (with `precision_variants`, `default_precision_by_gpu`, `supported_hardware_tiers`, `model_type`, `architecture`, `max_model_len`, `max_model_len_a100`).
   - `route_gpu_for_model_alias()` and `verify_vram_compatibility()` / `validate_model_gpu_compatibility()` / `select_optimal_gpu_tier()` determine target GPU tier, precision, and repo ID.
2. **CLI / REPL Pre-Boot & Session Setup (`platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`):**
   - `PlatoSession` stores `active_model`, `gpu_tier`, `endpoint_url`, `max_model_len` (persisted under `~/.platodoom/sessions/`).
   - Currently, `PlatoSession` has **no** `enable_vision` attribute and **no** interactive `Vision? [y/N]:` prompt prior to `ensure_endpoint()` or `/model` reloads.
   - `cli.py` passes `no_colab`, `new_gpu`, `endpoint_url`, `gpu_tier`, `stack_preset` to `PlatoSession`, which forwards them to `ensure_colab_serving_endpoint(...)` in `scripts/provision_colab_serving.py`.
3. **Colab Provisioning (`scripts/provision_colab_serving.py`):**
   - `ensure_colab_serving_endpoint(..., enable_vision=...)` already accepts `enable_vision: Optional[bool]` and sets `SANDCASTLE_VLLM_ENABLE_VISION='1'|'0'` in Cell 1 & `env_bootstrap` when provided.
   - Cell 1 currently hardcodes `PLATODOOM_VLLM_BIN='/opt/vllm-venv/bin/vllm'` and installs `vllm==0.33.0` + `transformers>=4.49.0` for all CUDA models.
   - Cell 3 downloads the HF repo into `/content/models/<slug>` using `ignore_patterns=['*.gguf', '*.bin', 'original/*']` (when not GGUF).
4. **Colab Supervisor & `vllm serve` (`curation/colab_server.py`):**
   - `build_vllm_serve_args(...)` inspects `ckpt_path/config.json`, calls `inspect_local_checkpoint_footprint_gib(...)` on safetensors headers, calls `estimate_model_kv_and_state_footprint(...)` and `compute_physical_vllm_memory_budget(...)`, resolves `vllm_bin`, sets `--kv-cache-dtype`, `--language-model-only` vs `--limit-mm-per-prompt`, `--reasoning-parser`, `--tool-call-parser`, `--speculative-config`, and spawns `vllm serve`.
   - `switch_model(...)` on the supervisor evicts the running `vllm serve` process group (`_evict_loaded_model()`), verifies VRAM compatibility, stages the new checkpoint, and calls `_vllm_spawner` (`_default_spawn_vllm_process_slot`).
5. **Client Context & Streaming (`scripts/omp_qwen_adapter.py`, `platodoom/session.py`):**
   - Queries `/v1/models` to read live `max_model_len` and `vision` metadata, applies `resolve_omp_model_compat` and `resolve_model_context_profile`, and streams SSE `reasoning_delta` / `token_delta` / `tool_call` events.

---

## 3. Existing Modules & Functions to Reuse

| Module | Function / Symbol | Signature / Role | Reuse / Extension Strategy |
|---|---|---|---|
| `platodoom/catalog.py` | `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, `PRIMARY_MENU_MODELS`, `HARDWARE_STACK_PRESETS` | Authoritative model & tier preset registries | Add `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`; add to `PRIORITY_TEXT_MODELS` and `G4`/`H100`/`A100-80GB` `solo_options`; keep all existing defaults/presets untouched. |
| `platodoom/catalog.py` | `PRECISION_TIERS`, `normalize_precision_code`, `resolve_model_precision_variant` | Precision normalization & variant lookup | Add `NVFP4` precision support (for `qwen4-cyberfrost-35b` on `G4`) without breaking existing `_build_precision_variants` callers. |
| `platodoom/catalog.py` | `verify_vram_compatibility`, `validate_model_gpu_compatibility`, `select_optimal_gpu_tier` | Hardware & VRAM gating | Extend to enforce per-model/per-precision `supported_hardware_tiers` & CUDA-only/SM-arch gating (block `T4`, `L4`, `A100` 40GB, TPUs, and `BF16`/`NVFP4` on `H100`/`A100-80GB`). |
| `platodoom/catalog.py` | `_read_safetensors_header_tensor_bytes`, `inspect_local_checkpoint_footprint_gib` | Fast `<= 50 ms` local safetensors header inspector | Extend to detect `*ple_embedding.ngram_embedding*` tensors, exclude them from GPU-resident weights, and report `offloaded_ple_host_ram_gib` separately. |
| `platodoom/catalog.py` | `estimate_model_kv_and_state_footprint` | Hybrid GDN + attention KV footprint estimator | Extend for `qwen4_moe` (30 Gated DeltaNet + 10 QSA sparse attention layers, `nvfp4`/`fp8`/`bfloat16` KV cache + 4x-compressed indexer KV). |
| `platodoom/catalog.py` | `resolve_vllm_model_parser_spec`, `resolve_omp_model_compat`, `resolve_model_context_profile` | Parser & client compat resolution | Add `qwen4_moe` / Qwen4 branch (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`, `supports_enable_thinking=True`, `language_model_only=True`). |
| `platodoom/catalog.py` | `resolve_download_ignore_patterns`, `resolve_required_runtime_packages` | Download filter & Cell 1 package closure | Ensure `*.gguf` and `gguf/*` are strictly excluded for non-GGUF/Qwen4 repos; route Qwen4 away from `vllm==0.33.0`. |
| `scripts/provision_colab_serving.py` | `_build_cell1_setup_code`, `_build_cell3_dual_source_code`, `ensure_colab_serving_endpoint`, `switch_colab_model` | Colab notebook synthesis & remote provisioning | Isolate Qwen4 into `/opt/vllm-qwen4-venv` in Cell 1 while keeping `/opt/vllm-venv` (`vllm==0.33.0`) untouched for non-Qwen4; propagate `enable_vision`. |
| `curation/colab_server.py` | `_SUPERVISOR_MODEL_SPECS`, fallback helpers (L900–1305), `compute_physical_vllm_memory_budget`, `build_vllm_serve_args`, `switch_model` | Standalone Colab Cell 4 supervisor | Mirror Qwen4 catalog/PLE/KV/parser logic; synthesize `--trust-remote-code`, `--disable-flashinfer-autotune`, `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` (`H100`/`G4`) or `auto` (`A100-80GB`), checkpoint-aware MTP (`mtp.*` tensor check), and on-demand `/opt/vllm-qwen4-venv` provisioning during hot-swap. |
| `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` | `main`, `run_interactive_repl`, `PlatoSession.ensure_endpoint`, `PlatoSession.switch_model`, `PlatoSession.handle_slash_command` | CLI, REPL, and session orchestration | Add `--vision` / `--no-vision` CLI flags, `enable_vision` on `PlatoSession`, and interactive `Vision? [y/N]:` prompt + smart auto-skip rules before GPU boot or `/model` reload. |

---

## 4. Required Code Edits, Additions & Callers

### A. Qwen4 Catalog, Precision, Tier Gating & Memory Accounting
1. **`platodoom/catalog.py`:**
   - Add `"NVFP4"` to `PRECISION_TIERS` and `_PRECISION_CODE_ALIASES`.
   - Register `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b` in `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, repo alias map, and `HARDWARE_STACK_PRESETS` (`G4` `solo_options` for all 3; `H100` & `A100-80GB` `solo_options` for `qwen4-35b-official` and `qwen4-cyberfrost-35b`).
   - Update `verify_vram_compatibility` / `validate_model_gpu_compatibility` to reject incompatible tiers (`T4`, `L4`, `A100` 40GB, `v5e-1`, `v6e-1`) and tier-invalid precisions (`BF16` / `NVFP4` on `H100` / `A100-80GB`, any non-`G4` for `qwen4-obliteratus-35b`) with clear diagnostics.
   - Update `_read_safetensors_header_tensor_bytes` & `inspect_local_checkpoint_footprint_gib` to separate `*ple_embedding.ngram_embedding*` host-RAM offload from GPU-resident weights (`<= 50 ms`, zero network I/O).
   - Update `estimate_model_kv_and_state_footprint` for `qwen4_moe` (30 GDN + 10 QSA, `nvfp4` KV + indexer KV).
   - Update `resolve_vllm_model_parser_spec` for `qwen4_moe` (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`).
   - Update `resolve_download_ignore_patterns` (strictly exclude `*.gguf`, `gguf/*`, and safe non-serving aux folders while preserving `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`, configs, safetensors) and `resolve_required_runtime_packages`.
   - **Callers:** `platodoom/cli.py` (`_cmd_models`), `platodoom/session.py` (`DEFAULT_MODEL_CATALOG` / `classify_model_family` if mirrored), `scripts/omp_qwen_adapter.py` (`resolve_omp_model_compat`, `resolve_model_context_profile`), `curation/colab_server.py`.

2. **`platodoom/session.py` (mirror/classifier):**
   - Update `classify_model_family` (L359+) so `qwen4_moe` / `Qwen4MoeForConditionalGeneration` is classified cleanly without falling back to `16K`/`32K` or `qwen3_5`.

### B. Isolated Colab Environment & Native Qwen4 vLLM Serving
3. **`scripts/provision_colab_serving.py`:**
   - Update `_build_cell1_setup_code` (L2141+): keep `/opt/vllm-venv` (`vllm==0.33.0`, `transformers>=4.49.0`) **100% untouched** for non-Qwen4 models; when a Qwen4 model is selected, provision `/opt/vllm-qwen4-venv` (pinned Qwen4-capable vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`) and set `PLATODOOM_VLLM_BIN=/opt/vllm-qwen4-venv/bin/vllm`. Fail fast on Cell 1 install error with zero fallback to `0.33.0`.
   - Update `_build_cell3_dual_source_code` (L2076+): ensure `gguf/*.gguf` and `*.gguf` are always excluded for Qwen4 checkpoints.

4. **`curation/colab_server.py`:**
   - Sync `_SUPERVISOR_MODEL_SPECS` and fallback helpers (L900–1305) with `platodoom/catalog.py` (Qwen4 entries, PLE header inspection, `qwen4_moe` KV/GDN/QSA footprint, `qwen4` parsers, `gguf` ignore patterns).
   - Update `build_vllm_serve_args` (L3581+):
     - Select `/opt/vllm-qwen4-venv/bin/vllm` for Qwen4 vs `/opt/vllm-venv/bin/vllm` for non-Qwen4.
     - Recognize `nvfp4` as pre-quantized; handle `qwen4_moe` hybrid VLM (`--language-model-only` when vision off, `--limit-mm-per-prompt` + `preprocessor_config.json` + KV headroom check when vision on).
     - Set `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100`/`G4`, falling back to `--kv-cache-dtype auto` on `A100-80GB`.
     - Add `--trust-remote-code` and `--disable-flashinfer-autotune` for Qwen4.
     - Checkpoint-aware MTP: inspect local safetensors/index for `mtp.*` tensors; pass `--speculative-config '{"method":"mtp","num_speculative_tokens":3,...}'` ONLY when `mtp.*` tensors exist (omitting it cleanly for `qwen4-obliteratus-35b`).
     - Validate Colab host system RAM against PLE offload + OS headroom (`>= 28 GB` FP8/NVFP4, `>= 48 GB` BF16) and fail fast if insufficient.
   - Update `switch_model` / `_default_spawn_vllm_process_slot` so hot-swapping non-Qwen4 <-> Qwen4 on a warm 80 GB+ VM terminates the old `vllm serve` process group, provisions `/opt/vllm-qwen4-venv` on demand if missing, and launches the matching binary.

### C. Interactive Pre-Boot `Vision? [y/N]:` Terminal Prompt
5. **`platodoom/cli.py`:**
   - Add `--vision` / `--no-vision` flags to `_build_arg_parser()` (`default=None`).
   - Pass `enable_vision=args.enable_vision` into `PlatoSession`.
   - When `enable_vision is None`, interactive TTY, not `--non-interactive`/`--json`/`--dry-run`/`--no-colab`/`-p`, and not attaching to an already-warm GPU, prompt `Vision? [y/N]:` before GPU boot (only if selected model is vision-capable). Handle `Enter`/`n`/`no`, `y`/`yes`, invalid input re-prompt, and `Ctrl+C`/`EOF` clean exit with zero GPU launch or lease acquisition.

6. **`platodoom/repl.py` & `platodoom/session.py`:**
   - Add `PRIMARY_MENU_MODELS` sync (or import from `platodoom.catalog`) and `/model` interactive vision prompt in `repl.py` / `session.py` when switching to a vision-capable model will boot a new GPU or reload the active GPU.
   - Store `enable_vision: Optional[bool]` on `PlatoSession`, propagate it into `ensure_endpoint()` -> `ensure_colab_serving_endpoint(..., enable_vision=...)` and `switch_model(..., enable_vision=...)`, and display live warm-GPU vision state in session status (failing fast or explicitly reloading if `--vision` is requested on a text-only warm GPU).

### D. Verification & Tests
7. **`tests/`:**
   - Add targeted unit/contract tests covering Qwen4 catalog/tier gating, `NVFP4` normalization, PLE safetensors header inspection (`<= 50 ms`), `gguf/*.gguf` download filtering, Cell 1 venv isolation (`/opt/vllm-venv` vs `/opt/vllm-qwen4-venv`), `build_vllm_serve_args` (including `qwen4-obliteratus-35b` MTP omission and `A100-80GB` KV cache fallback), and interactive `Vision? [y/N]:` prompt + auto-skip rules.
