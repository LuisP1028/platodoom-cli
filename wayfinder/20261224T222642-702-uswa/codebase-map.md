# Codebase & Runtime Dataflow Map — FS-032 Part 2 of 2 (Engine-Native `vLLM` & `llama.cpp` Memory and Context Sizing)

**Run ID:** `20261224T222642-702-uswa`  
**Branch:** `agent/codebase-mapper-20261224T222642-702-uswa` (based on `5cfab1b`, after FS-032 Part 1 merge)  
**Target Scope:** `functional_specification_032.md` §3, §6.2, §7, and Part 2 rows of §4 & §5 ONLY (per Blackboard Scope Override `seq=#1`).  
**Explicitly Deferred / Out of Scope:**
- FS-032 Part 1 (§2 / §6.1): Interactive startup Manual-vs-Background launch prompt and manual browser handoff UX in `platodoom/cli.py` and `platodoom/repl.py` (already merged in `5cfab1b`; no UX edits mapped here).
- Out-of-scope subsystems: `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`.

**Evaluation Vocabulary:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Current Project Shape, Entry Points & Runtime Packaging

### 1.1 Relevant Workspace Layout
| File | Lines | Role in FS-032 Part 2 Serving & Sizing Stack |
|---|---:|---|
| `platodoom/catalog.py` | 8,877 | Authoritative Single Source of Truth (SSOT) for 8 Colab hardware tiers (`GPU_TIER_SPECS`), 17 text/vision + 3 image models (`BUILTIN_MODEL_CATALOG`), pinned vLLM & llama.cpp runtime specs, local dual-engine router (`select_engine_and_artifact`), stack compatibility (`verify_stack_vram_compatibility`, `resolve_multi_model_agent_allocation`), and `export_colab_catalog_payload()` (`schema_version=2`). |
| `curation/colab_server.py` | 7,977 | Single-sourced Port-8000 Dual-Engine Colab Supervisor (`# === BEGIN_COLAB_SUPERVISOR_CORE ===` .. `# === END_COLAB_SUPERVISOR_CORE ===` + `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`, extracted verbatim into Cell 4 by `get_cell4_supervisor_source()`). Owns hardware detection, in-Colab router (`select_colab_engine_and_artifact`), on-demand vLLM/llama.cpp binary installers, `build_vllm_serve_args()`, `build_llama_server_args()`, subprocess spawners, live `/v1/models` & `/props` readback, `BatchedQwen35ServingEngine`, OpenAI HTTP proxy, and active `google.colab.runtime.unassign()`. |
| `scripts/provision_colab_serving.py` | 9,091 | Synthesizes 7-cell Colab notebooks (Cells 1–6 code generators + `render_checked_in_serve_notebook_bytes()`), runs headless Selenium and Manual notebook prep (`prepare_manual_colab_notebook()`), probes live endpoints, extracts live `/v1/models` metadata (`_extract_live_probe_model_metadata()`), registers endpoint JSON, manages warm discovery (`discover_warm_colab_endpoints()`), and handles in-place switches. |
| `notebooks/serve_sandcastle_vllm.ipynb` | 9,494 (652,490 B) | Checked-in canonical 7-cell Colab serving template (1 markdown + 6 code cells). **Currently 100% byte-identical** to `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`. |
| `platodoom/session.py` | 9,402 | Interactive/one-shot `PlatoSession` lifecycle, warm endpoint adoption, manual endpoint connection (`connect_manual_endpoint()`), live telemetry ingestion (`_ingest_live_telemetry()`), model/stack switching (`switch_model()`, `configure_stack()`, `configure_multi_model_agents()`), and `/status` rendering. |
| `curation/api_client.py` | 3,619 | Pooled HTTP client (`_open_http_request`), coarse multi-agent GPU router (`route_gpu_for_model_count()`, `route_gpu_for_multi_model_agents()`), endpoint registry persistence (`register_colab_qwen_endpoint()`), and live `/health` + `/v1/models` probers (`probe_colab_health()`, `_extract_primary_live_telemetry()`, `probe_colab_qwen_endpoint()`). |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | 532 / 537 | Self-bootstrapping hermetic runtime bundler (`.platodoom/runtime/`) and Node CLI launcher. Both maintain identical **177-file** `RUNTIME_BUNDLE_MANIFEST` arrays (currently in exact parity) containing all serving modules and `notebooks/serve_sandcastle_vllm.ipynb`. |
| `scripts/omp_qwen_adapter.py` | 6,851 | Bridges live Colab serving endpoints to `omp`; consumes live `/v1/models` `active_context_length`/`max_model_len` and handles `llama.cpp` `n_ctx` overflow diagnostics (`_LLAMACPP_N_CTX_RE`, L1833, L2043). |
| `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/standby.py`, `platodoom/swarm.py` | 1,723 / 3,672 / 923 / 1,362 | Upstream callers of `platodoom.catalog` compatibility/routing helpers (`verify_vram_compatibility`, `validate_model_gpu_compatibility`, `get_stack_presets_for_tier`) and display consumers of `GPU_TIER_SPECS` / `session` live telemetry. |

### 1.2 Active Entry Points & Pinned Upstream Engine Runtimes
- **CLI Entry:** `bin/platodoom.mjs` -> syncs `RUNTIME_BUNDLE_MANIFEST` into `<workspace>/.platodoom/runtime/` -> spawns `python3 -m platodoom.cli`.
- **Standard vLLM Runtime:** `/opt/vllm-venv/bin/vllm`, pinned to **`vllm==0.33.0`** (`platodoom/catalog.py:282-286`, `curation/colab_server.py:77-79`, `scripts/provision_colab_serving.py:398-400`).
- **Qwen4 Isolated vLLM Runtime:** `/opt/vllm-qwen4-venv/bin/vllm`, pinned to **`vllm-0.35.0rc1.dev448+g54d590dfe`** (commit `54d590dfea08569e5b366ac52fa78aea37015697`, `transformers>=5.25.0,<5.26.0`) (`platodoom/catalog.py:265-280`, `curation/colab_server.py:81-89`, `scripts/provision_colab_serving.py:401-404`).
- **`llama.cpp` Runtime:** `/opt/llama-cpp/bin/llama-server`, `min_release_tag="b5420"`, `qwen4_pr_ref="ggml-org/llama.cpp#33626"` (`platodoom/catalog.py:288-293`, `curation/colab_server.py:91-94`, `scripts/provision_colab_serving.py:405-408`).

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Pre-Boot Routing & Notebook Synthesis Flow (Both Manual & Background Launches)
1. **CLI / Session Config:** `platodoom/cli.py` parses `--model`, `--gpu`, `--engine`, `--gguf-repo`, `--gguf-file`, `--max-model-len`, `--vision`/`--no-vision`, `--stack`, `--models-agents` -> constructs `PlatoSession` (`platodoom/session.py:1726-2218`).
   - `PlatoSession.__init__` initializes `self.explicit_max_model_len` (only when operator supplied a positive integer) and pre-boot informational `self.max_model_len` via `_resolve_effective_max_model_len()` (`L724-746`), leaving `self.active_context_length = None` until live telemetry arrives.
2. **Pre-Boot Routing & Notebook Synthesis:**
   - Manual path: `prepare_manual_colab_notebook()` (`scripts/provision_colab_serving.py:5254-5415`) -> `read_gpu_routing_profile()` (`L1708-1832`) -> `_build_headless_drive_notebook_bytes()` (`L3785-4097`) -> `_write_ephemeral_local_notebook()` (`0o600`) + optional bounded Drive upload.
   - Background path: `ensure_colab_serving_endpoint()` (`L7720-8736`) -> `spawn_directory_keepalive_daemon()` -> `run_headless_colab_session()` -> `_build_headless_drive_notebook_bytes()`.
   - Checked-in template sync: `render_checked_in_serve_notebook_bytes()` (`L4100-4118`) calls `_build_headless_drive_notebook_bytes(..., session_slug="default", model_alias="qwen3.8-27b", gpu_override="A100", enable_vision=False, bearer_token="", engine_preference="auto", include_local_secrets=False)`.
3. **Notebook 6-Code-Cell Execution Pipeline inside Colab:**
   - **Cell 1 (`_build_cell1_setup_code`, L2545-2668):** Writes `PLATODOOM_CATALOG_PAYLOAD` JSON (from `export_colab_catalog_payload()`, `schema_version=2`) to memory & `/tmp/platodoom_catalog.json`, sets env vars (`PLATODOOM_MODEL`, `PLATODOOM_GPU`, `PLATODOOM_ENGINE`, `PLATODOOM_MAX_MODEL_LEN`, etc.), defines `_colab_fail_and_unassign(stage, reason)`, installs lightweight host utils (`uv`, `huggingface_hub[hf_transfer]`, `hf_transfer`, `requests`, `pyngrok`).
   - **Cell 2 (`_build_cell2_hardware_code`, L3242-3717):** Measures actual `torch.cuda` GPU name, total/free VRAM (binary GiB), compute capability, `/proc/meminfo` host RAM, and `/content` free disk; runs an **inline duplicate** of the dual-engine router against `PLATODOOM_CATALOG_PAYLOAD`; provisions strictly the selected engine (`/opt/vllm-qwen4-venv` OR `/opt/vllm-venv` OR `/opt/llama-cpp`); prints `Detected GPU: ... (tier=..., sm=..., precision=..., ram=..., disk=..., engine=..., placement=...)`.
   - **Cell 3 (`_build_cell3_dual_source_code`, L2107-2542):** Single-format staging (`safetensors` excluding `*.gguf`/`gguf/*` for `vllm`, OR target `.gguf` shards + optional `mmproj` excluding `*.safetensors` for `llama.cpp`), probing canonical `/content/drive/MyDrive/platodoom_models` (both `<safe_repo_slug>` and `<model_alias_slug>`) before HF Hub / optional GCS, with `DISK_SAFETY_MARGIN_GIB = 15.0` LRU eviction.
   - **Cell 4 (`_build_cell4_unified_server_code`, L2992-2999 -> `curation/colab_server.py::get_cell4_supervisor_source`):** Runs `BatchedQwen35ServingEngine` + Port-8000 `ThreadingHTTPServer`. Boots child engine on `127.0.0.1:8001+` via `_default_spawn_vllm_process_slot()` or `_default_spawn_llama_server_process_slot()`, waits on child `/health` (zero wall-clock boot timers per FS-029), queries live child metadata (`_query_live_engine_metadata()`), executes loopback warmup chat (+ vision warmup if enabled), and exposes authenticated `/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/switch-model`, `/v1/internal/load-stack`, `/v1/internal/switch-status`, and `/v1/internal/shutdown`.
   - **Cell 5 (`_build_cell5_tunnel_code`, L2771-2989):** Exposes port 8000 over `ngrok` or `cloudflared` and emits `SANDCASTLE_COLAB_ENDPOINT_JSON`.
   - **Cell 6 (`_build_cell6_verification_code`, L3002-3239):** Verifies live `/health`, `/v1/models`, and `/v1/chat/completions` (plus vision probe if active) with DNS retry + gateway-timeout loopback fallback.

### 2.2 Live Telemetry Readback & Propagation Dataflow
```
Child Engine Process (127.0.0.1:8001)
  ├── vLLM: GET /v1/models -> data[0].max_model_len
  └── llama-server: GET /props -> default_generation_settings.n_ctx, total_slots, modalities.vision
                    GET /v1/models -> data[0].max_model_len / meta.n_ctx_train (fallback!)
                    Log file -> _detect_llama_server_memory_placement()
         │
         ▼
curation/colab_server.py::_query_live_engine_metadata() [L3849-3906]
  -> updates EngineProcessSlot.{max_model_len, active_context_length, max_num_seqs, memory_placement}
  -> bound into LoadedModelSlot via BatchedQwen35ServingEngine._bind_engine_process_slot() [L5820-5855]
  -> served on Port 8000:
       GET /health    -> {engine, checkpoint_id, accelerator_name, gpu_tier, compute_capability,
                          vram_total_gib, vram_free_gib, host_ram_total_gib, host_ram_available_gib,
                          active_context_length, max_model_len, memory_placement, vision, max_num_seqs, ...}
       GET /v1/models -> data[i]: {id, root, precision, max_model_len, context_length, active_context_length,
                                   max_output_tokens, reasoning, vision, engine, backend, checkpoint_id,
                                   memory_placement, gpu_tier, compute_capability, vram_total_gib, host_ram_total_gib, ...}
         │
         ▼
curation/api_client.py::probe_colab_qwen_endpoint() [L1529-2207] & probe_colab_health() [L1418-1494]
  -> _extract_primary_live_telemetry() [L1497-1526]
         │
         ├──► scripts/provision_colab_serving.py::_extract_live_probe_model_metadata() [L691-807]
         │      -> register_colab_qwen_endpoint() [L810-882] -> persists endpoint JSON
         ├──► platodoom/session.py::_ingest_live_telemetry() [L3300-3370]
         │      & _extract_probe_model_vision_and_context() [L753-824]
         │      -> updates PlatoSession.{active_engine, checkpoint_id, memory_placement, gpu_tier,
         │                               vram_total_gb, vram_free_gib, host_ram_total_gib,
         │                               host_ram_available_gib, active_context_length, max_model_len, warm_vision_enabled}
         └──► scripts/omp_qwen_adapter.py [L1234-1290]
                -> resolves omp contextWindow from live_model_record.{active_context_length, max_model_len}
```

### 2.3 Persistent & Ephemeral Storage Locations
- **Local Endpoint Registries:** `<project_root>/.sandcastle/colab_qwen_endpoint.json`, `~/.platodoom/sessions/<session_slug>/endpoint.json` (`0o600`), `~/.sandcastle/daemons/<dir_slug>/colab_qwen_endpoint.json`, `<platodoom_home>/standby/`.
- **Local GPU Routing Profile:** `<project_root>/.sandcastle/colab_gpu_routing.json`.
- **In-Colab SSOT Catalog Snapshot:** `/tmp/platodoom_catalog.json` + in-memory `PLATODOOM_CATALOG_PAYLOAD`.
- **In-Colab Engine Ready Sentinels:**
  - `/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json`
  - `/opt/vllm-venv/.platodoom_vllm_ready.json` (Cell 2 only; note `colab_server.py` checks `vllm` & `python` files directly)
  - `/opt/llama-cpp/.platodoom_llama_cpp_ready.json` (**Schema mismatch bug found** — see §4.2!)
- **In-Colab Model Cache & Logs:** `/content/models/<repo_slug>`, `/content/drive/MyDrive/platodoom_models/`, `/tmp/platodoom_vllm_slot_<port>.log`, `/tmp/platodoom_llama_slot_<port>.log`.

---

## 3. Exhaustive Audit of Residual Hardcoded / Hand-Rolled Memory, Context, Concurrency & Static GPU-Rejection Logic

Every residual hand-rolled calculation, hardcoded threshold, static GPU allow-list, placeholder context fallback, and retry multiplier found across the codebase is cataloged below.

### 3.1 `curation/colab_server.py`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L99`, `L3490-3511`, `L3538-3549`, `L3610`, `L3682`, `L3739`, `L3795`, `L3956`, `L3965`, `L4081-4103` | `_VLLM_ESTIMATED_MAX_LEN_RE`, `VLLMStartupError.reported_max_model_len`, `parse_vllm_reported_max_model_len()`, `_default_spawn_vllm_process_slot()` | 2-attempt crash-scrape-and-multiply retry loop: catches vLLM crash with `estimated maximum model length is <N>`, computes `retry_len = max(4096, (int(int(reported_max) * 0.85) // 1024) * 1024)`, and boots the entire model a second time. | **Direct violation of §3.1, §3.3(2), §4 (Single-Pass Engine Startup), §6.2(7-8).** Must be eliminated in favor of vLLM native `--max-model-len auto` / `-1` (verified via CLI capability probe) in a single boot pass. |
| `L859-863` | `select_colab_engine_and_artifact()` -> `_eval_vllm_variant()` | Static `allowed = var.get("allowed_gpus")` check rejecting detected `tier not in allowed`. | **Violation of §3.1 & §3.2(1):** Static GPU allow-list blocks neighboring capable GPUs (e.g., `qwen4-35b-official@BF16` blocked on `A100-80GB`/`H100`). |
| `L867-871` | `select_colab_engine_and_artifact()` -> `_eval_vllm_variant()` | Hand-rolled VRAM headroom subtraction: `gpu_w > (vram_total - 1.5)`. | **Residual hand-rolled VRAM headroom equation (§3.1).** |
| `L873-882`, `L2256-2292`, `L2954-2969` | `_eval_vllm_variant()`, `_check_host_ram_for_ple_offload()`, `build_vllm_serve_args()` | Hand-rolled PLE host-RAM subtraction gate: hardcoded `38.15 if BF16 else 19.07` + `required_avail_gib = eff_ple_gib + 4.0`, raising `RuntimeError` if `MemAvailable < ple + 4.0` unless `PLATODOOM_ALLOW_PLE_DISK_OFFLOAD=1`. | **Residual hand-rolled host-RAM headroom subtraction (§3.1, §3.3(3)).** |
| `L997-1006` | `select_colab_engine_and_artifact()` -> `_eval_gguf_artifact()` | Hand-rolled combined VRAM+RAM subtraction gate: `combined_cap = vram_total + eff_ram_avail - 6.0` (`if est_tot > combined_cap`). | **Direct violation of §3.1 & §3.4(1):** Manual combined `VRAM + RAM - 6.0` subtraction gate overrides what `llama-server --fit on` can natively fit! |
| `L1014-1018` | `select_colab_engine_and_artifact()` -> `_build_gguf_selection()` | Hand-rolled placement threshold `est_tot > (vram_total - 2.0)` to guess `gpu_resident` vs `hybrid_gpu_cpu_offload`. | **Residual hand-rolled VRAM threshold (§3.1, §3.4(7)).** Truthful placement comes from live `llama-server` startup telemetry (`_detect_llama_server_memory_placement()`). |
| `L2922-2927` | `build_vllm_serve_args()` | Hardcoded `if is_qwen4 and cc_int >= 89: kv_cache_dtype = "nvfp4"; indexer_kv_dtype = "fp8"`. | **Verify against §3.3(4) & §7(1):** Must confirm ISA-safe native KV dtype across `sm_80`, `sm_89`, `sm_90`, `sm_120` (note: L4 is `sm_89`, H100 `sm_90`, G4 `sm_120`; do not force incompatible KV dtypes). |
| `L2971-2976` | `build_vllm_serve_args()` | Hardcoded `gpu_util = 0.90` (multi-slot: `max(0.20, 0.90 / active_slot_count)`; explicit clamp `min(0.94, max(0.15, slot_vram_fraction))`). | Single-slot `0.90` is clean standard `--gpu-memory-utilization`; review whether multi-slot division stays coarse or needs adjustment. |
| `L2978-2984` | `build_vllm_serve_args()` | Hand-rolled Qwen4 concurrency cap with hardcoded VRAM thresholds: `q4_cap = 16 if (eff_total_vram < 70.0 or (resolved_precision == "BF16" and eff_total_vram < 88.0)) else 32`. | **Residual hardcoded VRAM-threshold concurrency cap (§3.1, Blackboard item 1).** |
| `L2986-2988`, `L3055` | `build_vllm_serve_args()` | Hardcoded VRAM threshold `tight_qwen4_bf16 = bool(is_qwen4 and resolved_precision == "BF16" and eff_total_vram < 88.0)` forcing `--enforce-eager` and disabling MTP. | **Residual hardcoded VRAM threshold (`< 88.0`).** |
| `L3009-3010` | `build_vllm_serve_args()` | Emits `--max-model-len` ONLY when caller supplied explicit `max_model_len`; omits it completely otherwise (causing vLLM to try full 1M/262K and crash-retry!). Also zero `--kv-offloading-size` emission on High-RAM Colab runtimes and zero vLLM CLI capability probe. | **Missing native vLLM delegation (§3.3(2), §3.3(3), §3.3(5)).** |
| `L3071-3115` | `build_vllm_serve_args()` | Hardcoded placeholder fallbacks in `resolved_flags`: `native_max_pos` fallback `(1048576 if is_qwen4 else 32768)` (`L3076`), `resolved_flags["max_model_len"]` falls back to `native_max_pos` (`L3099`), `max_num_seqs` falls back to `32` (`L3101`), `max_num_batched_tokens` falls back to `16384` (`L3102`). | **Placeholder context/concurrency fallbacks (§3.1, §3.3(7)).** |
| `L3141`, `L3199-3228`, `L4135`, `L6308-6330` | `build_llama_server_args()`, `_default_spawn_llama_server_process_slot()`, `_spawn_for_selection()` | Hardcoded `parallel_slots: int = 2` (clamped `1..4`) and `_spawn_for_selection()` never passes `parallel_slots=agent_count`! Missing `--kv-unified`, missing `--ctx-size 0`, missing `--fit-ctx <floor>`, missing `--cache-type-k q8_0 --cache-type-v q8_0`! | **Direct violation of §3.4(2)-(4) & §6.2(9):** Solo sessions split context across 2 idle slots without unified KV, omit `--ctx-size 0` + `--fit-ctx`, and omit native `q8_0` KV cache quantization. |
| `L2091`, `L4209-4210`, `L5534-5535`, `L5655`, `L5821`, `L6945` | `EngineProcessSlot`, `_default_spawn_llama_server_process_slot()`, `LoadedModelSlot`, `BatchedQwen35ServingEngine.__init__`, `_bind_engine_process_slot()`, `load_model_stack()` | Hardcoded **`32768`** placeholder fallback for `max_model_len` / `active_context_length` across 6 sites (plus `max_num_batched_tokens=16384`, `max_num_seqs=32`). | **Direct violation of §3.1 & §3.3(7)/§3.4(7):** Fabricated `32768` fallback can leak into `/health` and `/v1/models` if live readback returns empty. |
| `L3849-3906` | `_query_live_engine_metadata()` | Silently swallows HTTP/JSON exceptions (`except Exception: pass`); for `llama.cpp`, falls back to `/v1/models` `meta.n_ctx_train` (training context ceiling, NOT fitted active `n_ctx`!). | **Silent swallow + `{correctness}` hazard (§3.3(7), §3.4(7), `RULE[user_global]`).** |

### 3.2 `platodoom/catalog.py`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L769-802` | `_compute_supported_hardware_tiers()` | Checks static `allowed_gpus`, hand-rolled `gpu_w <= vram - 1.5`, `ple_ram + 4.0 <= ram`, and `est_tot <= (vram + ram - 6.0)`. | **Residual hand-rolled memory subtraction & static GPU gates (§3.1, §3.2).** |
| `L1014`, `L1030`, `L1049`, `L1065`, `L1081`, `L1121`, `L1141`, `L4638-4639`, `L7611-7612` | `_VARIANTS_QWEN4_OFFICIAL`, `_VARIANTS_QWEN4_CYBERFROST`, `_VARIANTS_QWEN4_OBLITERATUS`, `resolve_model_precision_variant()`, `export_colab_catalog_payload()` | Static `allowed_gpus` allow-lists on every Qwen4 variant — notably `_VARIANTS_QWEN4_OFFICIAL["BF16"]["allowed_gpus"] = ["G4"]` (blocking `A100-80GB`/`H100` despite identical `65.26 GiB` weights to `OBLITERATUS`/`Cyber-Frost` BF16!) and `qwen4-35b-official` has `gguf_artifacts: []` and `supported_hardware_tiers: ["G4", "H100", "A100-80GB"]` (no A100-40GB path at all). | **Static GPU allow-list rejection (§3.1, §3.2, §6.2(10)).** |
| `L1174-2247` | `BUILTIN_MODEL_CATALOG` | Every non-Qwen4 text model carries hardcoded placeholder `max_model_len: 16384` (7 models) or `max_model_len: 32768` (7 models) alongside true `native_max_position_embeddings: 131072 / 262144`. | **Hardcoded placeholder context lengths (§3.1).** Can leak into `omp_qwen_adapter.py` / `session.py` fallbacks. |
| `L4698-4752` | `_match_gguf_artifact()` | Hand-rolled `combined_budget = float(vram_total_gib) + float(host_ram_avail_gib) - 6.0` (`L4734`) rejecting GGUF before `llama-server --fit on` runs. | **Direct violation of §3.1 & §3.4(1).** |
| `L4931-4958`, `L4991`, `L5047-5051` | `select_engine_and_artifact()` (`_check_vllm_variant`, `_build_gguf_success`, `_evaluate_llama_cpp`) | Static `allowed_gpus` check (`L4933-4937`); hand-rolled `gpu_w > (eff_vram - 1.5)` (`L4941`); `(ple_g + 4.0) > eff_ram` (`L4950`); `est_tot > (eff_vram - 2.0)` (`L4991`); static `supported_hardware_tiers` block inside `_evaluate_llama_cpp` (`L5048-5051`). | **Residual hand-rolled headroom equations & static GPU gates (§3.1, §3.2, §3.4(1)).** |
| `L5327-5342`, `L5575-5588` | `route_gpu_for_model_alias()`, `select_optimal_gpu_tier()` | Static `allowed_gpus` checks and hand-rolled `usable_vram_gib < req_w + 1.5` headroom math. | **Residual headroom subtraction & static allow-list.** |
| `L5380-5427` | `_check_hardware_tier_and_precision_eligibility()` | Static `supported_hardware_tiers` & `allowed_gpus` rejection gate (called by `verify_stack_vram_compatibility` & `resolve_multi_model_agent_allocation`). | **Static GPU rejection gate (§3.1, §3.2).** |
| `L6107`, `L6298`, `L6505` | `verify_stack_vram_compatibility()`, `resolve_multi_model_agent_allocation()` | Hand-rolled `total_weights_gb <= (avail_mem - 1.5)` + `_check_hardware_tier_and_precision_eligibility()`. | **Residual VRAM headroom subtraction & static gate.** |

### 3.3 `scripts/provision_colab_serving.py` & `notebooks/serve_sandcastle_vllm.ipynb`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L3288` | `_build_cell2_hardware_code()` -> `_c2_read_host_ram_gib()` | Fabricates `avail = tot * 0.85` fallback if `MemAvailable` is absent. | **Arbitrary `0.85` multiplier fallback (`RULE[user_global]`, §3.1).** |
| `L3358-3372` | `_build_cell2_hardware_code()` -> `_c2_vllm_fits()` | **Duplicated** static `allowed_gpus` rejection, `gw > (vram_gb - 1.5)`, and `(ple + 4.0) > host_ram_avail_gib`. | **Duplicated static GPU gate & hand-rolled VRAM/RAM subtraction (§3.1, §3.2).** |
| `L3376-3387` | `_build_cell2_hardware_code()` -> `_c2_gguf_fits()` | **Duplicated** `combined_avail = vram_gb + host_ram_avail_gib - 6.0` subtraction gate. | **Duplicated manual VRAM+RAM subtraction gate overriding `llama-server --fit on` (§3.1, §3.4(1)).** |
| `L3418-3419` | `_build_cell2_hardware_code()` (stack check) | Hand-rolled `_tot_w > (vram_gb - 1.5)` fatal unassign check. | **Residual headroom subtraction.** |
| `L3492`, `L3518` | `_build_cell2_hardware_code()` (GGUF selection) | Hand-rolled `MEMORY_PLACEMENT = 'gpu_resident' if (_g_tot > 0 and _g_tot <= (vram_gb - 2.0)) else 'hybrid_gpu_cpu_offload'`. | **Residual VRAM threshold guess.** |
| `L3612-3698` | `_build_cell2_hardware_code()` (inline `llama.cpp` installer) | **TWO BUGS:** (1) **Runaway multi-release download loop** (`for _rel in _rels` over 10 releases with NO `break` after first release publishing CUDA tarballs — unlike `colab_server.py:2618`, if prebuilt tarballs fail CUDA check, it downloads every tarball across all 10 releases!). Also omits `cu13` matching and `--version` verification. (2) **Sentinel schema mismatch:** writes `{'server_bin': ..., 'cuda_devices': ..., 'ts': ...}` WITHOUT `'cuda_verified': True`, whereas `colab_server.py:2464` checks `sdata.get('cuda_verified') is True`! | **Direct violation of §3.4(5) ("without looping through incompatible release archives indefinitely") + Cell 2/Cell 4 sentinel `{correctness}` bug.** |
| `L48`, `L852-856`, `L1858`, `L8735` | `register_colab_qwen_endpoint()`, `read_registered_endpoint()`, `ensure_colab_serving_endpoint()` | Hardcoded `MAX_MODEL_LEN = 16384`, `MAX_PARALLEL_AGENTS = 12`, `MAX_NUM_BATCHED_TOKENS = 16384` defaults written into endpoint registry JSON (can mask missing live context length!). | **Hardcoded placeholder context-length fallback (§3.1, §3.3(7)).** |
| `L1774`, `L3923` | `read_gpu_routing_profile()`, `_build_headless_drive_notebook_bytes()` | Defaults `max_seqs = 32` (`4 if is_tpu_tier else 32`), injected into Cell 1 `SANDCASTLE_MAX_PARALLEL_AGENTS` and `nb.metadata.colab.routed_max_num_seqs`. | Concurrency default propagated into notebook metadata. |
| `notebooks/serve_sandcastle_vllm.ipynb` | Cells 1, 2, 4 | Contains rendered copies of Cell 1 (`PLATODOOM_CATALOG_PAYLOAD` with `allowed_gpus`), Cell 2 (duplicated math + runaway llama.cpp loop), and Cell 4 (verbatim `colab_server.py` with `0.85x` retry loop + missing native vLLM/llama.cpp flags). | **Must be regenerated via `render_checked_in_serve_notebook_bytes()`** after editing `catalog.py`, `colab_server.py`, and `provision_colab_serving.py`. |

### 3.4 `platodoom/session.py` & `curation/api_client.py` (Plus Secondary Consumers)
| File & Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `curation/api_client.py:306-308, 1040-1043` | `MAX_PARALLEL_AGENTS = 12`, `MAX_MODEL_LEN = 16384`, `MAX_NUM_BATCHED_TOKENS = 16384`, `register_colab_qwen_endpoint()` | Hardcodes `"max_model_len": 16384` as default in registered endpoint JSON before/without live `/v1/models` telemetry. | **Hardcoded placeholder context-length default (§3.1, §3.3(7)).** |
| `platodoom/session.py:724-746, 827, 2020-2024` | `_resolve_effective_max_model_len()`, `_compact_messages()`, `PlatoSession.__init__` | Falls back to catalog `max_model_len` or hardcoded `32768` before live telemetry arrives. | Keep strictly as pre-connection compaction ceiling only if needed, never reporting it as live `active_context_length`. |
| `platodoom/session.py:3808-3809, 3876` | `connect_manual_endpoint()` | Falls back to `self.active_context_length or self.max_model_len` when registering/returning manual endpoint metadata — can write guessed pre-boot `max_model_len` into registry if live probe omitted `active_context_length`. | **Must report live engine-measured `active_context_length` truthfully (§3.3(7), §3.4(7)).** |
| `platodoom/session.py:4864-4880, 5052-5070` | `configure_stack()`, `configure_multi_model_agents()` | After `post_probe = probe_colab_qwen_endpoint(...)`, neither method calls `self._ingest_live_telemetry(post_probe)` (nor passes `fetch_health=True`), so `active_context_length`, `active_engine`, and `memory_placement` are not refreshed after stack load! | **Missing live telemetry readback after stack load (§3.3(7), §3.4(7)).** |
| `platodoom/session.py:5624-5625` | `switch_model()` | Injects `req_body["precision"] = str(vram_check["selected_precision"])` computed locally from potentially stale/generic `self.vram_total_gb` even when the user did NOT pass an explicit `@PRECISION`, overriding the Colab supervisor's hardware-adaptive selection on neighboring GPUs! | **Cross-tier adaptation hazard (§3.2):** Only forward `precision` when user explicitly specified one (`@PRECISION`). |
| `scripts/omp_qwen_adapter.py:1258-1284` | Context resolution helper | Prefers `live_model_record` (`active_context_length` / `max_model_len`) first (good!), then falls back to `registry_record["max_model_len"]` (vulnerable to `api_client.py`'s `16384` default!), legacy `max_model_len_a100` (`<= 32768`), or `16384`. | Once server & registry always carry real live `active_context_length`, `omp_qwen_adapter` picks it up automatically via `live:active_context_length`. |

---

## 4. Detailed Engine Architecture Maps

### 4.1 `vLLM` (`vllm serve`) Mechanics Map (`curation/colab_server.py`)
- **Arg Builder:** `build_vllm_serve_args(...)` (`curation/colab_server.py:2803-3131`) returns `{"argv": List[str], "env": Dict[str, str], "resolved_flags": Dict[str, Any]}`.
  - Currently emits: `[resolved_bin, "serve", ckpt_str, "--host", host, "--port", port, "--served-model-name", clean_alias, "--dtype", ("float16" if cc_int < 80 else "auto"), "--kv-cache-dtype", kv_cache_dtype, "--gpu-memory-utilization", f"{gpu_util:.4f}", "--enable-prefix-caching", "--enable-chunked-prefill"]` + optional `--attention-config.indexer_kv_dtype`, `--max-model-len` (ONLY if explicit), `--max-num-seqs`, `--max-num-batched-tokens`, `--quantization`, `--quantization-config`, `--load-format fastsafetensors`, `--mamba-ssm-cache-dtype auto`, `--language-model-only` / `--limit-mm-per-prompt`, `--enforce-eager`, `--disable-flashinfer-autotune`, `--engram-config '{"disk_offload":true}'`, `--trust-remote-code`, tool/reasoning parsers, `--speculative-config`.
- **What Is Missing for FS-032 Part 2 (§3.3):**
  1. **Cached CLI Capability Detection (`vllm serve --help`):** Zero capability probing exists today! Needs an O(1)-cached helper (e.g., `_detect_vllm_serve_capabilities(resolved_bin)`) inspecting `vllm serve --help` (or Python CLI schema) for:
     - Native automatic context length (`--max-model-len auto` / `-1`)
     - Native CPU KV-cache offloading (`--kv-offloading-size`, `--kv-offloading-backend`)
     - Native CPU weight/embedding offloading if applicable
     - Must fail fast or surface capability gaps transparently per §3.3(5) without crashing blindly on `unrecognized arguments` and without reverting to hand-rolled math.
  2. **Single-Boot Native Auto-Context:** When caller omits `max_model_len`, emit `--max-model-len auto` (or `-1`, whichever the verified `vLLM` build supports) so `vLLM` profiles free post-load VRAM and sizes context in **strictly 1 startup pass**. When caller provides explicit `max_model_len`, forward verbatim.
  3. **Native High-RAM CPU KV-Cache Offloading:** On Colab High-RAM VMs (`83.5–180 GB` host RAM), when VRAM is tight and the verified `vLLM` binary supports `--kv-offloading-size`, enable native KV CPU offloading rather than artificial caps or rejections.
  4. **Removal of 2-Pass `0.85x` Crash-Scrape Retry Loop:** Delete `_VLLM_ESTIMATED_MAX_LEN_RE`, `parse_vllm_reported_max_model_len()`, `reported_max_model_len` scraping, and the `for attempt in (1, 2)` / `0.85x` retry logic in `_default_spawn_vllm_process_slot()`.
  5. **ISA-Safe Native KV Cache Dtype:** Verify `--kv-cache-dtype` behavior on `sm_80`, `sm_89`, `sm_90`, `sm_120` (avoid forcing `nvfp4` KV onto unsupported GPUs/kernels).
  6. **Strict Live `/v1/models` Readback:** Immediately after `/health` HTTP 200, query `GET /v1/models` (`_query_live_engine_metadata()`) and require/propagate the live `max_model_len` as the single source of truth (zero `32768` fallback fabrication).

### 4.2 `llama.cpp` (`llama-server`) Mechanics Map (`curation/colab_server.py` + `scripts/provision_colab_serving.py`)
- **Binary Provisioning (Currently Duplicated in 2 Places):**
  1. `curation/colab_server.py`: `_select_llama_cpp_cuda_release_assets()` (`L2549-2620`) + `_ensure_llama_cpp_installed()` (`L2623-2796`) + `_verify_llama_server_cuda_binary()` (`L2500-2518`) + `_is_llama_cpp_sentinel_ready()` (`L2456-2467`).
     - Properly breaks on the first GitHub release with Ubuntu x64 CUDA assets (`if selected: break` at `L2618`), pairs companion `cudart-*` archive, verifies `--version` and `--list-devices` (refusing silent CPU-only fallback), falls back to single-arch CUDA `cmake` build (`-DCMAKE_CUDA_ARCHITECTURES=<sm>`), and writes sentinel with `"cuda_verified": True`.
  2. `scripts/provision_colab_serving.py` Cell 2 (`L3584-3701`):
     - **Bug 1 (Runaway loop):** Iterates up to 10 releases without breaking after the first matching CUDA release (`if _installed: break` only stops on success), repeatedly downloading incompatible release archives.
     - **Bug 2 (Missing `cu13` + `--version`):** Matches only `cuda`/`cu12` (missing `cu13`) and omits `--version` check.
     - **Bug 3 (Sentinel mismatch):** Omits `"cuda_verified": True` in `/opt/llama-cpp/.platodoom_llama_cpp_ready.json`, disagreeing with `_is_llama_cpp_sentinel_ready()` in Cell 4!
- **Arg Builder (`build_llama_server_args()`, `curation/colab_server.py:3134-3251`):**
  - Currently emits:
    ```
    llama-server --model <gguf> --host <host> --port <port> --alias <alias>
      --fit on --fit-target 1024 --flash-attn on --jinja --reasoning-format auto
      --metrics --parallel <max(1, min(4, parallel_slots or 2))>
      [--ctx-size <explicit_max_model_len>] [--mmproj <mmproj_path>]
    ```
  - **What Is Missing / Broken for FS-032 Part 2 (§3.4 & §6.2(9)):**
    1. **Missing `--kv-unified`:** Without `--kv-unified`, `--parallel N` statically divides total context across `N` slots!
    2. **Hardcoded `--parallel 2` for solo sessions:** `parallel_slots` defaults to `2` (`L3141, L4135`) and `_spawn_for_selection()` (`L6308-6330`) never forwards `parallel_slots=agent_count`! Solo interactive sessions (`agent_count=1`) should pass `--parallel 1` (or align strictly to `agent_count` alongside `--kv-unified`), so 1 active user gets 100% of fitted context.
    3. **Missing `--ctx-size 0` & `--fit-ctx <floor>` when no explicit override:** Currently omits `--ctx-size` and `--fit-ctx` completely! Without `--ctx-size 0` + `--fit-ctx <generous_floor>` + `--fit-target <mib>`, `llama_params_fit` can shrink context down toward `llama.cpp`'s minimal `4096`-token floor instead of offloading layers/MoE tensors into Colab High-RAM (`83.5–180 GB`) to preserve a large coding/chat context window!
    4. **Missing native KV-cache quantization (`--cache-type-k q8_0 --cache-type-v q8_0`):** Missing today; needed with `--flash-attn on` for ~2× usable context per GiB of VRAM natively.
    5. **Explicit `--ctx-size` verbatim override:** Preserve verbatim `--ctx-size <explicit_max_model_len>` when operator passes `--max-model-len` (and omit/avoid conflicting `--fit-ctx` adjustment against explicit user override).
    6. **Hardcoded `32768` fallback in `_default_spawn_llama_server_process_slot()` (`L4209-4210`):** Remove `or 32768` placeholder; rely on live `/props` readback (`default_generation_settings.n_ctx` / `n_ctx`), falling back to `/v1/models` ONLY for active fitted context (NOT `meta.n_ctx_train` which is training max, not runtime fitted `n_ctx`!).

---

## 5. Existing Modules & Functions to Reuse (Do Not Duplicate)

| Module | Function / Class | Signature & Return Contract | Reuse Role in FS-032 Part 2 |
|---|---|---|---|
| `platodoom/catalog.py` | `GPU_TIER_SPECS`, `reconcile_physical_gpu_tier()`, `format_gpu_tier_label()` | `reconcile_physical_gpu_tier(raw_tier, *, vram_total_gib, compute_capability, accelerator_name) -> Tuple[str, float]` | Canonical binary GiB hardware tier reconciliation across `A100` (39.5 GiB), `A100-80GB` (79.25 GiB), `H100` (79.25 GiB), `G4` (95.0 GiB). |
| `platodoom/catalog.py` | `export_colab_catalog_payload(config=None)` | Returns `schema_version=2` JSON-serializable dict consumed by Cells 1–4. | Single declarative SSOT snapshot for runtime specs, model repos, GGUF artifacts, and parser specs (strip static `allowed_gpus` / placeholder `max_model_len` math). |
| `platodoom/catalog.py` | `select_engine_and_artifact(...)`, `verify_vram_compatibility(...)`, `validate_model_gpu_compatibility(...)` | Returns `{compatible, code, engine, memory_placement, alias, tier, selected_precision, selected_repo, variant, gguf_artifact, diagnostic, ...}`. | Reuse and simplify to pure factual artifact/format feasibility (zero VRAM/RAM subtraction equations or static `allowed_gpus` gates) while keeping return keys compatible for `cli.py`, `session.py`, `swarm.py`, `standby.py`, `provision_colab_serving.py`. |
| `curation/colab_server.py` | `_detect_colab_hardware()`, `classify_gpu_tier()`, `_read_host_ram_gib()`, `_read_disk_free_gib()` | Returns measured `{accelerator_type, accelerator_name, gpu_tier, compute_capability_tuple, compute_capability, vram_total_gib, vram_free_gib, host_ram_total_gib, host_ram_available_gib, disk_free_gib, is_tpu}`. | Authoritative live hardware measurement inside Colab. |
| `curation/colab_server.py` | `_select_llama_cpp_cuda_release_assets()`, `_verify_llama_server_cuda_binary()`, `_ensure_llama_cpp_installed()` | Returns verified CUDA `llama-server` path & writes sentinel with `cuda_verified=True`. | Reuse pattern (and mirror/fix identically in Cell 2 so Cell 2 stops looping across 10 releases and writes matching sentinel!). |
| `curation/colab_server.py` | `build_vllm_serve_args()`, `build_llama_server_args()`, `_query_live_engine_metadata()`, `_detect_llama_server_memory_placement()` | Synthesizes native engine CLI argv & queries live `/v1/models` + `/props` + log placement. | Extend in-place with native vLLM capability probe + `--max-model-len auto`/`-1` + `--kv-offloading-size`, and native llama-server `--ctx-size 0`, `--fit-ctx`, `--kv-unified`, `--cache-type-k`/`-v`, dynamic `--parallel`. |
| `curation/colab_server.py` | `extract_vllm_root_cause_diagnostic()`, `_wait_for_vllm_slot_health()`, `_terminate_slot_process_group()`, `_invoke_colab_runtime_unassign()` | Crash fail-fast (FS-029 zero boot timers), PGID cleanup + VRAM reclaim verification, active `runtime.unassign()`. | Preserve intact for fail-fast truthfulness (§3.5). |
| `curation/api_client.py` | `probe_colab_health()`, `_extract_primary_live_telemetry()`, `probe_colab_qwen_endpoint()` | Returns live `{online, models, model_details, health, engine, memory_placement, active_context_length, gpu_tier, vram_total_gib, host_ram_total_gib, vision, ...}`. | Reuse end-to-end live readback pipeline (eliminate `MAX_MODEL_LEN=16384` fallback pollution in `register_colab_qwen_endpoint`). |
| `scripts/provision_colab_serving.py` | `render_checked_in_serve_notebook_bytes()`, `_extract_live_probe_model_metadata()`, `parse_detected_colab_accelerator()`, `parse_fatal_unassign_sentinel()` | Deterministic single-source notebook generator & live metadata extractors. | Must run `render_checked_in_serve_notebook_bytes()` to regenerate `notebooks/serve_sandcastle_vllm.ipynb` after any Cell 1–4 or catalog edit. |
| `platodoom/session.py` | `PlatoSession._ingest_live_telemetry()`, `_extract_probe_model_vision_and_context()` | Updates all live hardware, engine, placement, and `active_context_length` fields atomically. | Reuse across `ensure_endpoint()`, `connect_manual_endpoint()`, `switch_model()`, `configure_stack()`, and `configure_multi_model_agents()`. |

---

## 6. Required Code Edits, Callers, Notebook/Bundle Sync & Test Suite Impact

### 6.1 Required Edits & Genuinely Missing Components
1. **`curation/colab_server.py` (Core Engine Delegation):**
   - **Add** cached `vllm serve` CLI capability detection helper (e.g., `_detect_vllm_serve_capabilities(vllm_bin)`) inspecting supported flags (`--max-model-len` `auto`/`-1`, `--kv-offloading-size`, etc.) before spawning so no binary crashes with `unrecognized arguments`.
   - **Edit `build_vllm_serve_args()`:**
     - Emit native automatic context length (`--max-model-len auto` or `-1` per probed capability) whenever `max_model_len` is not explicitly supplied; forward explicit `max_model_len` verbatim.
     - Emit native `--kv-offloading-size` on High-RAM runtimes when supported and GPU VRAM is constrained (without inventing custom KV-byte math).
     - Remove hardcoded Qwen4 VRAM-threshold concurrency cap (`eff_total_vram < 70.0 / < 88.0`), hardcoded `tight_qwen4_bf16` `< 88.0` threshold, hardcoded `32768` fallback, and `_check_host_ram_for_ple_offload()`'s hand-rolled `+ 4.0 GiB` subtraction gate (let `vLLM` / `--engram-config` handle memory natively).
     - Audit/align ISA-safe KV cache dtype selection (`--kv-cache-dtype`) across `sm_80`, `sm_89`, `sm_90`, `sm_120`.
   - **Edit `_default_spawn_vllm_process_slot()` & remove retry helpers:**
     - Remove `_VLLM_ESTIMATED_MAX_LEN_RE`, `parse_vllm_reported_max_model_len()`, `VLLMStartupError.reported_max_model_len`, and the 2-pass `0.85x` crash-scrape-retry loop (`for attempt in (1, 2)`). Strictly 1 single boot pass; fail fast verbatim on engine error.
   - **Edit `build_llama_server_args()`, `_default_spawn_llama_server_process_slot()`, `_spawn_for_selection()`:**
     - Emit `--fit on`, `--fit-target <mib>`, `--kv-unified`, `--flash-attn on`, `--cache-type-k q8_0`, `--cache-type-v q8_0`, `--jinja`, `--reasoning-format auto`, `--metrics`.
     - When `max_model_len` is NOT explicitly supplied: emit `--ctx-size 0` + context-preserving `--fit-ctx <floor>` (appropriate for large-context coding/chat on High-RAM Colab). When `max_model_len` IS explicitly supplied: forward `--ctx-size <explicit>` verbatim.
     - Align `--parallel` to actual `agent_count` (default `1` for solo interactive sessions, passed from `_spawn_for_selection()`), not hardcoded `2`.
     - Remove `32768` placeholder fallbacks across `EngineProcessSlot`, `_default_spawn_llama_server_process_slot`, `LoadedModelSlot`, `BatchedQwen35ServingEngine.__init__`, `_bind_engine_process_slot`, `load_model_stack`.
   - **Edit `_query_live_engine_metadata()`:**
     - Prefer `/props` (`default_generation_settings.n_ctx` / `n_ctx`) strictly over `/v1/models` `meta.n_ctx_train` (do NOT confuse training ceiling with active fitted `n_ctx`!). Do not fabricate `32768` if unavailable; report truthfully.
   - **Edit `select_colab_engine_and_artifact()`:**
     - Remove static `allowed_gpus` gate, hand-rolled `vram_total - 1.5`, `ple_ram + 4.0`, `vram_total + eff_ram_avail - 6.0`, and `vram_total - 2.0` placement math. Keep factual format/artifact selection (explicit engine honored strictly; `auto` picks `vllm` vs `llama.cpp` GGUF using simple factual artifact availability & physical GPU feasibility, letting the engine profile exact memory/offload/context).
2. **`platodoom/catalog.py` (Declarative SSOT Cleanup):**
   - Remove static `allowed_gpus` allow-lists (especially `qwen4-35b-official@BF16` G4-only lock) and static `supported_hardware_tiers` rejections that block capable neighboring GPUs (`A100`, `A100-80GB`, `H100`, `G4`) before `vLLM` or `llama.cpp` can run. (Verify whether `qwen4-35b-official` also benefits from `MXFP4_ONLINE` or declared GGUF artifact so it adapts on A100-40GB alongside Cyber-Frost and OBLITERATUS!)
   - Remove hand-rolled `- 1.5`, `+ 4.0`, `- 6.0`, `- 2.0` subtraction equations from `_compute_supported_hardware_tiers()`, `_match_gguf_artifact()`, `select_engine_and_artifact()`, `route_gpu_for_model_alias()`, `select_optimal_gpu_tier()`, `_check_hardware_tier_and_precision_eligibility()`, `verify_stack_vram_compatibility()`, and `resolve_multi_model_agent_allocation()`.
   - Remove or update hardcoded `16384`/`32768` `max_model_len` placeholders on text models in `BUILTIN_MODEL_CATALOG` so they don't contradict `native_max_position_embeddings` or leak as guessed context sizes.
   - Verify & align `VLLM_STANDARD_RUNTIME["vllm_spec"]` (`vllm==0.33.0`) and `QWEN4_VLLM_WHEEL_SPEC` (`54d590df`) per §3.3(5) & §7(1) if either lacks native `--max-model-len auto`/`-1` or `--kv-offloading-size`.
3. **`scripts/provision_colab_serving.py` (Cell 2 Deduplication & Registry Hygiene):**
   - **Cell 2 (`_build_cell2_hardware_code`):**
     - Remove `_c2_read_host_ram_gib()`'s fabricated `tot * 0.85` fallback.
     - Remove duplicated static `allowed_gpus` checks, `vram_gb - 1.5`, `ple + 4.0`, `vram_gb + host_ram_avail_gib - 6.0`, and `vram_gb - 2.0` math (keep Cell 2 router 100% aligned with `colab_server.py` and `catalog.py`).
     - Fix the runaway 10-release `llama.cpp` download loop (break after evaluating the latest release with matching CUDA assets, include `cu13` matching, verify `--version` + `--list-devices`, and write `'cuda_verified': True` to `/opt/llama-cpp/.platodoom_llama_cpp_ready.json` so Cell 2 and Cell 4 sentinels match!).
   - **Registry Defaults (`register_colab_qwen_endpoint`, `read_registered_endpoint`):** Stop stamping hardcoded `MAX_MODEL_LEN = 16384` as a fake active context length when live telemetry has not reported one.
4. **`curation/api_client.py`:**
   - Stop stamping hardcoded `MAX_MODEL_LEN = 16384` as default in `register_colab_qwen_endpoint()` (`L1042`) when live engine metadata is absent (preserve module constants only if external callers import them for compatibility — check `scripts/qwen_worktree_agent.py`!).
5. **`platodoom/session.py`:**
   - Ensure `switch_model()` (`L5625`) only sends `"precision"` in `POST /v1/internal/switch-model` when the user explicitly specified `@PRECISION` (so the remote Colab supervisor adapts freely to its leased GPU).
   - Call `self._ingest_live_telemetry(post_probe)` (with `fetch_health=True`) in `configure_stack()` and `configure_multi_model_agents()`.
   - In `connect_manual_endpoint()` (`L3808-3809, L3876`) and `_resolve_effective_max_model_len()`, never report guessed pre-boot `32768` as live `active_context_length`.
6. **Notebook Regeneration & Bundle Manifest Verification:**
   - Regenerate `notebooks/serve_sandcastle_vllm.ipynb` deterministically from `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`.
   - Keep zero new runtime files unless strictly necessary; if any new file is added, update BOTH `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` AND `bin/platodoom.mjs::RUNTIME_BUNDLE_MANIFEST` in lockstep (and update manifest length assertions in `tests/test_fs015_local_control_plane.py:130` and `tests/test_fs032_part1_manual_colab_launch.py:440`).

### 6.2 Upstream Callers & Downstream Consumers Touched
| Edited Symbol | All Verified Callers / Consumers |
|---|---|
| `platodoom.catalog.verify_vram_compatibility` | `platodoom/__init__.py:86`, `platodoom/catalog.py:5538`, `platodoom/cli.py:953,1182,1341`, `platodoom/session.py:54,635`, `platodoom/swarm.py:40,297`, `scripts/provision_colab_serving.py:7075,7150,7155,7540,7554` |
| `platodoom.catalog.validate_model_gpu_compatibility` | `platodoom/__init__.py:87`, `platodoom/catalog.py:5590`, `platodoom/standby.py:30,248,252,287` |
| `platodoom.catalog.select_engine_and_artifact` | `platodoom/__init__.py:83`, `platodoom/catalog.py:5350,5474,5955,6012,6228,6453,7712` |
| `platodoom.catalog.verify_stack_vram_compatibility` | `platodoom/__init__.py:89`, `platodoom/catalog.py:6669,6685,6819`, `scripts/provision_colab_serving.py:7075,7138` |
| `platodoom.catalog.export_colab_catalog_payload` | `curation/colab_server.py:185`, `scripts/provision_colab_serving.py:446`, `notebooks/serve_sandcastle_vllm.ipynb` Cell 1 |
| `curation.api_client.MAX_MODEL_LEN` | `curation/api_client.py:307,1042`, `scripts/provision_colab_serving.py:48,852,1858,8735`, `scripts/qwen_worktree_agent.py:28,158,671,673,675` |
| `curation.colab_server.build_vllm_serve_args` / `build_llama_server_args` | `curation/colab_server.py:3966,4159`, plus test suites below |
| `curation.colab_server._default_spawn_vllm_process_slot` / `_default_spawn_llama_server_process_slot` | `curation/colab_server.py:5619,5620,6506,6507,6882,6883`, plus FS-015 / FS-023 / FS-029 / Qwen4 tests |

### 6.3 Existing Test Suites Pinning Superseded Behavior (Must Update + Extend)
| Test File | Specific Tests Affected by FS-032 Part 2 |
|---|---|
| `tests/test_fs015_colab_dual_engine.py` | `test_zero_forbidden_math_and_shadow_symbols_across_slice_b_files` (extend forbidden symbols list for FS-032 Part 2!); `test_vllm_serve_args_allows_nvfp4_on_sm80_uses_lossless_kv_and_omits_forced_max_len` (currently asserts `assertNotIn("--max-model-len", argv)` and `max-num-seqs <= 32`!); `test_vllm_bounded_retry_on_estimated_max_model_len` & `test_vllm_no_retry_when_estimated_max_len_below_4096` (currently pin the 2-pass `0.85x` retry loop — MUST replace with single-pass native auto-context + capability-probe tests!); `test_llama_server_args_and_multishard_gguf_staging` & `test_llama_server_live_props_n_ctx_readback` (update for `--ctx-size 0`, `--fit-ctx`, `--kv-unified`, `--cache-type-k`/`-v`, solo `--parallel 1`); `test_slice_a_and_slice_b_routers_agree_on_live_ssot_catalog`; `test_checked_in_notebook_ssot_snapshot_matches_live_catalog_and_has_no_secrets`. |
| `tests/test_fs015_local_control_plane.py` | `test_zero_forbidden_serving_math_or_shadow_catalogs_in_slice_a`; `test_bundle_manifest_parity_between_python_and_mjs` (asserts 177 files); `test_dual_engine_router_rules_across_tiers`; `test_status_live_health_telemetry_and_model_slash_flags`. |
| `tests/test_qwen4_catalog_and_colab_serving.py` | `test_01_official_qwen4_catalog_entries_and_zero_default_regression` & `test_02_strict_80gb_plus_hardware_tier_and_precision_gating` (currently assert `allowed_gpus` on Qwen4 variants and `qwen4-35b-official@BF16` G4-only!); `test_06_qwen4_hybrid_kv_gdn_math_and_g4_bf16_1m_no_clamp` (calls `parse_vllm_reported_max_model_len`!); `test_08_qwen4_vllm_serve_args_synthesis_mtp_kv_vision_and_host_ram` (asserts `assertNotIn("--max-model-len", argv)`, `nvfp4` KV on H100, and host-RAM `RuntimeError` at `28.0 GiB`). |
| `tests/test_fs025_multimodal_vision.py` | `test_v10_all_8_vision_models_routing_and_obliteratus_mmproj_truth` (L1246-1340: verifies `build_llama_server_args`, `select_engine_and_artifact`, `select_colab_engine_and_artifact` Vision routing & `missing_mmproj` fail-fast). |
| `tests/test_fs029_native_engine_lifecycle_no_timers.py` | `test_canonical_function_signatures_have_no_wall_clock_kill_defaults` (inspects `_default_spawn_vllm_process_slot` & `_default_spawn_llama_server_process_slot` signatures); `test_checked_in_notebook_matches_single_source_renderer_and_has_zero_secrets`; `test_runtime_bundle_manifest_parity_and_isolated_materialization`. |
| `tests/test_fs032_part1_manual_colab_launch.py` | `test_runtime_bundle_manifest_stays_177_and_in_sync`; `test_checked_in_notebook_byte_identity_preserved`; Part 1 manual launch lifecycle regression guard. |
| `tests/test_qwen4_cli_session_vision.py` & `tests/test_colab_drive_notebook_sync.py` | Regression guards for session 1M context, `omp_qwen_adapter` context propagation, vision flags, and notebook sync. |

### 6.4 Mandatory Pre-Implementation Empirical Checks (FS-032 §7)
Before locking exact CLI flag strings in planning/implementation, downstream agents MUST empirically verify:
1. **Live upstream `vLLM` CLI flag support on BOTH pinned builds (`vllm==0.33.0` and Qwen4 wheel `54d590df`):**
   - Whether `--max-model-len auto` and/or `--max-model-len -1` is accepted natively by `vllm serve` on each build (and if not, identify the exact upstream `vLLM` version/wheel that adds it per §3.3(5)).
   - Exact flag names and units for native CPU KV-cache offloading (`--kv-offloading-size`, `--kv-offloading-backend`) on each build.
   - Safe KV-cache dtype behavior (`auto` vs `fp8` vs `nvfp4`) across Ampere (`sm_80`), Ada (`sm_89`), Hopper (`sm_90`), and Blackwell (`sm_120`).
2. **Live `llama-server` (`>= b5420` / Qwen4 `qwen4exp`) flag & `/props` behavior:**
   - Confirm `--fit on --fit-ctx <floor> --fit-target <mib> --ctx-size 0 --kv-unified --parallel <N> --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0` compatibility (including Qwen4 hybrid GDN/QSA layers).
   - Confirm exact `/props` response schema (`default_generation_settings.n_ctx` vs `n_ctx` vs `total_slots` under `--kv-unified`).
