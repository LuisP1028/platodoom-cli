# Codebase & Runtime Dataflow Map — FS-044 Part 1 of 6

**Run ID:** `20261228T011832-255-oku4`  
**Scanner Role:** `codebase-mapper` (discovery only — zero application code modified)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Python Verification Interpreter:** `/opt/anaconda3/bin/python3` (contains `pydantic` and project runtime dependencies; `/opt/homebrew/bin/python3` lacks `pydantic`).

---

## 0. Scope Boundary (FS-044 Part 1 of 6 Override)

### In-Scope Contracts (`functional_specification_044.md`)
- **`§1` (`ERR-01`, `ERR-05` vLLM) & `§1.3` (`P-01..P-03`):**
  - **P-01 (Hard Policy Gate):** ZERO browser DOM clickers, synthetic mouse/keystroke spoofing, CAPTCHA bypasses, or quota evasion. Active Colab execution MUST rely strictly on Google Colab's sanctioned foreground cell execution model.
  - **P-02:** Track genuine inference activity timestamps (`last_inference_activity_at`, `total_inference_requests`), zero premature 5–15 min kill timers (preserving FS-029), optional operator-configured idle ceiling, and immediate exit on dead local supervisor/backend.
  - **P-03:** Cell 6 MUST flush a deterministic machine-readable readiness sentinel immediately after verification (`<= 5.0 s`) BEFORE entering its foreground supervision loop so headless Selenium transitions to `Online` without waiting for Cell 6's execution spinner to finish.
- **`§2` (`§2.1` Foreground Serving-Monitor Loop Contract — Cell 6 & Manual Launch Handoff):**
  - Immediate readiness sentinel flush (`<= 5.0 s`), genuine `20–30 s` foreground supervision loop querying local loopback `GET http://127.0.0.1:8000/health` (`<= 10 ms`, zero GPU VRAM overhead), rate-limited bounded Jupyter DOM output lines, clean `<= 5.0 s` deterministic exit on `KeyboardInterrupt`/Stop Cell, remote `/v1/internal/shutdown` / `/unassign`, dead Port-8000 supervisor/backend, or explicit idle ceiling.
  - Concise Manual Launch terminal handoff guidance reminding Colab Pro+ operators to leave Cell 6 running (and optionally enable **Background execution** in Colab Runtime settings).
- **`§4.2 #1 & #3` (Terminal Cold-Boot Error Classification & Standard `vLLM` Auto-Context Alignment):**
  - Classify `"Too many sessions"` / `"Terminate an existing session to continue"`, incompatible `vLLM` runtime (`unsupported_vllm_auto_context`), and auth/login expiration as terminal non-retryable cold-boot faults.
  - Verify standard `vLLM` native auto-context capability (`--max-model-len auto` / `-1`) at runtime setup time (Cell 2 & `_ensure_target_vllm_venv_installed`) rather than staging weights in Cell 3 and crashing in Cell 4.
- **`§8` rows 1–2, `§9` rows 1–3, `§10` #1 & #5b:** Operational budgets and measurable live acceptance criteria.

### Explicitly Deferred (Out of Scope for Part 1)
Do NOT modify or expand scope into: `platodoom/afk/`, `platodoom/rsi/`, `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, or `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape, Entry Points & Runtime Configuration

### Core Files Connected to FS-044 Part 1
| File | Size / Lines | Primary Role in Part 1 |
|---|---|---|
| `curation/colab_server.py` | 375 KB / 8,397 L | Single source of truth for Colab Cell 4 Port-8000 Dual-Engine Supervisor (`vLLM` + `llama.cpp`), HTTP handlers (`/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/shutdown`), vLLM venv install & `--max-model-len auto`/`-1` capability probing, and runtime unassign helper. |
| `scripts/provision_colab_serving.py` | 450 KB / 9,211 L | Synthesizes Colab notebook Cells 1–6 (`_build_cell1..6`, `_build_headless_drive_notebook_bytes`, `render_checked_in_serve_notebook_bytes`), prepares Manual Launch notebooks (`prepare_manual_colab_notebook`), executes headless Selenium sessions (`run_headless_colab_session`), manages Keep-Alive Daemon lifecycle & endpoint registries. |
| `notebooks/serve_sandcastle_vllm.ipynb` | 679 KB / 7 cells | Checked-in canonical 7-cell notebook (1 markdown + 6 code cells). **Verified byte-identical** (`679,798 B == 679,798 B`) to `render_checked_in_serve_notebook_bytes()`. |
| `curation/api_client.py` | 153 KB / 3,634 L | Client-side HTTP probing (`probe_colab_health`, `probe_colab_qwen_endpoint`, `_extract_primary_live_telemetry`) that consumes `/health` and `/v1/models`. |
| `platodoom/catalog.py` | 379 KB / 8,854 L | SSOT runtime specs (`VLLM_STANDARD_RUNTIME` L284–289, `QWEN4_VLLM_WHEEL_SPEC` L269–272, `LLAMA_CPP_RUNTIME` L291–296) exported into Cell 1's `PLATODOOM_CATALOG_PAYLOAD`. |
| `platodoom/repl.py` | 169 KB / 3,854 L | Interactive Manual vs. Background launch selector (`prompt_colab_launch_mode` L1062) and Manual Launch terminal handoff UI (`run_manual_colab_launch_flow` L1215–1495, `format_repl_exit_notice` L842–862). |
| `platodoom/cli.py` | 76 KB / 1,819 L | CLI entry point invoking `should_prompt_colab_launch_mode`, `prompt_colab_launch_mode`, and `run_manual_colab_launch_flow` (L1468–1525). |
| `platodoom/session.py` | 446 KB / 9,525 L | `PlatoSession` endpoint lifecycle (`connect_manual_endpoint` L3670–3917, `ensure_endpoint` L4341–4440, `shutdown` L6314–6540, `/exit` handler L7617–7639). |
| `platodoom/terminal_ui.py` | 50 KB | Low-level TTY/PTY keyboard & line-editor primitives (`RawTerminalGuard`, `InteractiveLineEditor`). **Zero Manual Launch copy lives here** (no edit required). |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | 20 KB | Hermetic 183-file `RUNTIME_BUNDLE_MANIFEST` parity contract enforced by FS-029/FS-032 tests. All Part-1 files above are already in the manifest — keep edits inside existing files to avoid manifest drift. |

### Active Entry Points
1. **Interactive Manual Launch:** `platodoom/cli.py` (L1468–1510) / `platodoom/repl.py` (`run_repl` L2873–2930, `/connect` L3243–3251) / `PlatoSession.ensure_endpoint` (L4341–4360) -> `run_manual_colab_launch_flow()` -> `prepare_manual_colab_notebook()` -> user runs Colab Cells 1–6 -> pastes URL (or GCS auto-discovery) -> `PlatoSession.connect_manual_endpoint()`.
2. **Automated Headless Launch / Keep-Alive Daemon:** `scripts/provision_colab_serving.py` (`main()` `--ensure-serving` / `--keepalive-daemon` L8859–9211) -> `ensure_colab_serving_endpoint()` (L7840–8856) -> `spawn_directory_keepalive_daemon()` (L4868) + `wait_for_directory_daemon_endpoint()` (L5005) -> child process runs `run_headless_colab_session()` (L5596–6558).
3. **Colab In-Notebook Execution (6 Code Cells):**
   - **Cell 1** (`_build_cell1_setup_code` L2545): Injects `PLATODOOM_CATALOG_PAYLOAD` -> `/tmp/platodoom_catalog.json`, defines `_colab_fail_and_unassign(stage, reason)` emitting `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{...}`, installs lightweight host pkgs (`uv`, `huggingface_hub[hf_transfer]`, `hf_transfer`, `requests`, `pyngrok`).
   - **Cell 2** (`_build_cell2_hardware_code` L3242): Measures GPU VRAM/SM/host RAM/disk, runs zero-math Dual-Engine Router (`vllm` vs `llama.cpp` vs `tpu`/`diffusion`), installs active engine venv on demand (`/opt/vllm-venv`, `/opt/vllm-qwen4-venv`, or `/opt/llama-cpp`), prints `Detected GPU: ...`.
   - **Cell 3** (`_build_cell3_dual_source_code` L2107): Stages single-format weights from Drive / HuggingFace Hub / optional GCS.
   - **Cell 4** (`_build_cell4_unified_server_code` L2992 -> `curation.colab_server.get_cell4_supervisor_source` L8381): Starts `BatchedQwen35ServingEngine` + `ThreadingHTTPServer(("0.0.0.0", 8000))` in a daemon thread, spawns child `vllm serve` or `llama-server`, runs loopback warmup chat (+ vision probe if enabled), then returns.
   - **Cell 5** (`_build_cell5_tunnel_code` L2771): Opens `ngrok` or `cloudflared` HTTPS tunnel to `127.0.0.1:8000`, queries local `/health` + `/v1/models`, publishes redacted metadata to optional GCS, prints `SANDCASTLE_COLAB_ENDPOINT_JSON:{...}`, then returns.
   - **Cell 6** (`_build_cell6_verification_code` L3002): Probes `/health`, `/v1/models`, and `/v1/chat/completions` (+ vision probe if active), prints `"Headless readiness verified..."` / `"Interactive readiness verified..."`, and **currently returns immediately** (`ERR-01`).

---

## 2. End-to-End Runtime Dataflow & Storage

### Serving & Discovery Dataflow
1. **Notebook Synthesis:** `_build_headless_drive_notebook_bytes()` (`scripts/provision_colab_serving.py:3831`) reads `notebooks/serve_sandcastle_vllm.ipynb` template structure and regenerates all 6 code cells from Python builders (`_build_cell1..6`, with Cell 4 single-sourced between `# === BEGIN_COLAB_SUPERVISOR_CORE ===` and `# === END_COLAB_SUPERVISOR_CORE ===` + `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` in `curation/colab_server.py`).
2. **In-Colab Request & Telemetry Flow:**
   - Public HTTPS tunnel (`ngrok` or `cloudflared`) -> `127.0.0.1:8000` `ThreadingHTTPServer` (`_Handler` in `build_openai_request_handler`, `curation/colab_server.py:7669`).
   - `POST /v1/chat/completions` (L8022) & `POST /v1/completions` (L8056) -> `engine.handle_chat_completion()` (L7462) or `_handle_sse_streaming_chat_completion()` (L7595) -> updates `_total_requests_served`, `_inflight_requests`, `_last_activity_epoch` under `_metrics_lock` -> proxies to `127.0.0.1:<8001+>` child `vllm` / `llama-server`.
   - `GET /health` (L7774) -> calls `engine._reap_dead_slots()` (L6135) -> returns JSON telemetry (`status`, `loaded`, `model`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `total_requests_served`, `inflight_requests`, `last_activity_epoch`, `idle_seconds`, `crashed_slots`, `last_error_excerpt`).
   - `GET /v1/models` (L7724) -> calls `engine._reap_dead_slots()` -> returns OpenAI model list with `vision` and `input_modalities` (`["text", "image"]` or `["text"]`).
   - `POST /v1/internal/shutdown` (L7919) -> calls `engine.close()` (sets `_shutdown_requested = True`, `_shutdown_event.set()`, evicts child slots) -> replies HTTP 200 -> spawns `colab-shutdown-unassign` daemon thread sleeping `0.3s`, calling `shutdown_hook`, `srv_ref.shutdown()`, and `_invoke_colab_runtime_unassign()` (emits `PLATODOOM_COLAB_SHUTDOWN_JSON:{...}` and calls `google.colab.runtime.unassign()`).
3. **Headless Selenium Observation Flow (`run_headless_colab_session` L5596–6558):**
   - **Phase A (Provisioning loop, L5867–6155):** Every `2.5 s`, executes `COLAB_DOM_INSPECT_JS` (L248) -> reads `combinedOutput`, `activeIdx`, `completedCount`, `kernelState`, `cellErrors`, `dialogErrors`, `outageBanners`, `sessionLimitDialogs`.
     - Checks in order: (0) `parse_fatal_unassign_sentinel(combined_out)` -> (1) `dialog_errors` -> (2) `cell_errors` -> (3) `SANDCASTLE_COLAB_ENDPOINT_JSON` + `probe_colab_qwen_endpoint(..., verify_inference=verify_inference)` -> (4) GCS blob -> (5) local registry.
     - Breaks to Phase B immediately upon verified `online=True`.
   - **Phase B (Keep-alive loop, L6157–6490):** Every `15.0 s`, checks leases, executes **`COLAB_KEEPALIVE_PING_JS`** (currently spoofs `MouseEvent` — **P-01 violation!**) + `COLAB_DOM_INSPECT_JS`, probes live endpoint with `fetch_health=True`, renews `last_activity_ts` from leases / `inflight_requests` / `total_requests_served` / `last_activity_epoch`. On `>= 3` non-busy probe failures with live kernel, executes `COLAB_RERUN_CELL5_JS`. On `SIGTERM` or `idle_ttl_sec`, calls `_request_remote_colab_shutdown()` -> `POST /v1/internal/shutdown`.

### Persistence & Storage Schemas
| Path | Owner | Key Fields |
|---|---|---|
| `<project_root>/.sandcastle/colab_qwen_endpoint.json` & `~/.platodoom/sessions/<session_slug>/endpoint.json` | `register_colab_qwen_endpoint` / `update_registry_status` / `mark_endpoint_offline` (`scripts/provision_colab_serving.py:809,1879,1931`) | `status`, `endpoint_url`, `bearer_token`, `active_model`, `served_models`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `input_modalities`, `launch_mode`, `ownership_mode`, `daemon_pid`, `offline_reason`, `heartbeat_epoch`, `updated_at`. *(Missing structured `error_code` / `terminal_cold_boot` fields on offline failure.)* |
| `<project_root>/.sandcastle/colab_keepalive.{lock,pid}` & `~/.platodoom/sessions/<slug>/keepalive.{lock,pid}` | `try_acquire_directory_lock` / `write_directory_daemon_pid_record` (`scripts/provision_colab_serving.py:1079,1231`) | `pid`, `colab_url`, `endpoint_url`, `status`, `updated_at_epoch`. |
| `~/.platodoom/sessions/<slug>/serve_platodoom_<slug>.ipynb` (mode `0o600`) | `_write_ephemeral_local_notebook` (`scripts/provision_colab_serving.py:5216`) | Synthesized 7-cell `.ipynb` with embedded session bearer token for Manual Launch or browser upload. |
| `/tmp/platodoom_catalog.json` (in Colab) | Cell 1 (`scripts/provision_colab_serving.py:2624`) | Exported SSOT catalog snapshot (`models`, `gpu_tier_specs`, `vllm_standard_runtime`, `qwen4_runtime`, `llama_cpp_runtime`). |
| `/opt/vllm-venv/.platodoom_vllm_ready.json` (in Colab) | Cell 2 (L3603) & `_ensure_target_vllm_venv_installed` (`curation/colab_server.py:2687`) | Currently `{"vllm_spec": "...", "ts": ...}` — **lacks `supports_max_model_len_auto` / `max_model_len_auto_token` verification fields**. |
| `gs://<bucket>/endpoints/colab_qwen_endpoint_<slug>.json` (optional) | Cell 5 (L2976) & `publish_endpoint_to_gcs` (L1997) | Redacted endpoint metadata (`bearer_token` stripped). |

---

## 3. Existing Modules & Functions to Reuse / Extend

### `curation/colab_server.py`
- `_detect_vllm_serve_capabilities(vllm_bin: str, *, force_refresh: bool = False) -> Dict[str, Any]` (**L2233–2295**): O(1)-cached `vllm serve --help` parser returning `probed`, `supports_max_model_len_auto`, `max_model_len_auto_token` (`"auto"` or `"-1"`), `supports_kv_offloading_size`, `supports_kv_offloading_backend`, `supports_engram_config`, `supports_indexer_kv_dtype`, `probe_error`. **Reuse inside `_ensure_target_vllm_venv_installed` and align Cell 2's probe logic with it.**
- `_is_standard_vllm_venv_sentinel_ready(venv_dir: Path | str = DEFAULT_VLLM_VENV_DIR, *, vllm_spec: Optional[str] = None) -> bool` (**L2508–2525**): Reuse & extend to also verify sentinel's `supports_max_model_len_auto` (when explicit `PLATODOOM_MAX_MODEL_LEN` is not set).
- `_ensure_target_vllm_venv_installed(*, is_qwen4: bool) -> str` (**L2554–2696**): Reuse & extend standard-vLLM branch (L2663–2695) to probe `_detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)` after install, align/upgrade or fail fast with `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")` before weight staging/boot, and persist capability verification into `.platodoom_vllm_ready.json`.
- `build_vllm_serve_args(...) -> Dict[str, Any]` (**L3046–3440**): Already raises `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")` at L3238–3249 when probed binary lacks auto-context and no explicit `max_model_len` was given.
- `extract_vllm_root_cause_diagnostic(log_text: str, max_chars: int = 6000, *, is_timeout: bool = False) -> Dict[str, Any]` (**L3906–4091**): Reuse & extend to recognize `unsupported_vllm_auto_context` / `--max-model-len auto` rejection distinctly instead of collapsing it to `invalid_model_identifier`/`checkpoint_load_failed`.
- `BatchedQwen35ServingEngine` (**L5985–7520**):
  - Already has `self._shutdown_requested: bool`, `self._shutdown_event: threading.Event`, `self._metrics_lock`, `self._total_requests_served`, `self._inflight_requests`, `self._last_activity_epoch`.
  - `_record_request_served(self, count: int = 1)` (**L6115**), `_track_inflight_request(self)` (**L6122**), `_reap_dead_slots(self)` (**L6135**), `close(self)` (**L6299**).
- `_invoke_colab_runtime_unassign(reason: str = "shutdown", *, stage: Optional[str] = None, emit_fatal: bool = False) -> bool` (**L7533–7568**): Reuse directly from Cell 6 for clean idle-ceiling unassignment or fatal dead-backend teardown.
- `build_openai_request_handler(engine, bearer_token=None, sync_namespace=None, keepalive_interval_sec=10.0, require_auth=False, shutdown_hook=None)` (**L7643–8080**): Extend `GET /health` (L7774–7877) and `POST /v1/internal/shutdown` (L7919–7956).
- `get_cell4_supervisor_source(env_bootstrap: str = "") -> str` (**L8381–8397**): Single-source Cell 4 extractor (automatic propagation into notebook on re-render).

### `scripts/provision_colab_serving.py`
- `COLAB_DOM_INSPECT_JS` (**L248–330**) & `COLAB_KEEPALIVE_PING_JS` (**L332–338**): Shared JS snippets (note `platodoom/films_colab.py` also reads `COLAB_DOM_INSPECT_JS` — preserve all existing returned JS keys!).
- `_extract_live_probe_model_metadata(probe, target_model=None) -> Dict[str, Any]` (**L691–808**): Already extracts `vision` and `input_modalities` from `/v1/models`; reuse and allow `/health` fallback if `model_details` omits `input_modalities`.
- `_request_remote_colab_shutdown(endpoint_url, *, bearer_token=None, reason="owner_shutdown", unassign_runtime=True, timeout_sec=6.0) -> Dict[str, Any]` (**L1425–1482**): Existing authenticated caller for `POST /v1/internal/shutdown`.
- `mark_endpoint_offline(repo_dir=None, reason="stale_tunnel", include_global=False, colab_notebook_url=None, session_slug=None)` (**L1931–1951**): Extend with optional structured error metadata (`error_code`, `terminal_cold_boot`) while keeping existing signature backward-compatible.
- `_build_cell2_hardware_code(env_bootstrap, expected_tier, expected_mem_gb) -> str` (**L3242–3765**): Standard vLLM provisioning block at **L3583–3606**.
- `_build_cell6_verification_code(env_bootstrap, c6_warmup_marker=...) -> str` (**L3002–3240**): Extend with structured readiness sentinel + foreground serving-monitor loop.
- `_build_headless_drive_notebook_bytes(...) -> bytes` (**L3831–4143**) & `render_checked_in_serve_notebook_bytes(...) -> bytes` (**L4146–4164**): Must be run to regenerate `notebooks/serve_sandcastle_vllm.ipynb` after any Cell 1–6 or `colab_server.py` edit.
- `parse_fatal_unassign_sentinel(combined_output: str) -> Optional[Dict[str, Any]]` (**L5108–5121**): Pattern model for adding a companion `parse_readiness_sentinel(combined_output: str)` helper for Cell 6's `PLATODOOM_COLAB_READY_JSON:{...}`.
- `run_headless_colab_session(...) -> Optional[Dict[str, Any]]` (**L5596–6558**): Headless Selenium provisioning & keep-alive loop.

### `curation/api_client.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/session.py`
- `curation/api_client.py`: `probe_colab_health` (L1420–1495) and `_extract_primary_live_telemetry` (L1498–1542).
- `platodoom/repl.py`: `run_manual_colab_launch_flow` (L1215–1495), `format_repl_exit_notice` (L842–862), `COLAB_STAGE_LABELS` fallback (L2080–2086).
- `platodoom/cli.py`: Interactive & non-interactive Manual Launch handoff paths (L1468–1525).
- `platodoom/session.py`: `connect_manual_endpoint` (L3670–3917), `shutdown` (L6314–6540), `/exit` handler (L7617–7639).

---

## 4. Gap Analysis, Required Code Edits, Additions & Callers

### Gap 1 — Active Colab Serving Execution & Foreground Supervision Loop (`ERR-01`, `P-02`, `P-03`, `§2.1`)
1. **`curation/colab_server.py` (`BatchedQwen35ServingEngine` L6076–6135, `build_openai_request_handler` L7774–7956):**
   - **Gap:**
     - `BatchedQwen35ServingEngine` tracks `_last_activity_epoch` (which is also overwritten on non-inference `_bind_engine_process_slot` at L6263) and `_total_requests_served`, but does NOT expose canonical `last_inference_activity_at` (strictly updated on real inference requests), `total_inference_requests`, `idle_inference_seconds`, `input_modalities`, or `shutdown_requested` on `GET /health`.
     - After `POST /v1/internal/shutdown` calls `engine.close()` (L7928), `GET /health` during the `0.3s` window reports `503 {"status": "unloaded"}` rather than `"status": "shutting_down"` with `"shutdown_requested": True`, preventing Cell 6 from distinguishing clean remote `/unassign` from a crash.
   - **Required Edit:**
     - Track `self._total_inference_requests: int = 0`, `self._last_inference_activity_at: Optional[float] = None`, `self._server_started_at: float = time.time()`, and `self._shutdown_reason: Optional[str] = None` in `BatchedQwen35ServingEngine`. Update `_total_inference_requests` and `_last_inference_activity_at` inside `_record_request_served` and `_track_inflight_request` (strictly inference paths — NOT `_bind_engine_process_slot`). Keep legacy `total_requests_served`, `last_activity_epoch`, and `idle_seconds` intact for backward compatibility.
     - In `GET /health` (L7774–7877): include `input_modalities` (`["text", "image"]` if `vision` else `["text"]`), `last_inference_activity_at` (epoch float or ISO-8601 + epoch), `total_inference_requests`, `idle_inference_seconds`, `shutdown_requested` (`bool(getattr(engine, "_shutdown_requested", False))`), `shutdown_reason`, and `server_started_at`. When `engine._shutdown_requested` is True, return HTTP `503` with `status: "shutting_down"` and `shutdown_requested: True` so Cell 6 exits cleanly (`<= 5.0 s`) without logging a crash.
     - In `POST /v1/internal/shutdown` (L7926): record `engine._shutdown_reason = reason` before `engine.close()` so both Cell 6 in-kernel event wait (`_engine._shutdown_event.wait(step)`) and `/health` observe the exact reason immediately.
     - **Upstream/Downstream Callers:** Cell 5 (`_build_cell5_tunnel_code` L2877), Cell 6 (`_build_cell6_verification_code` L3132), `curation/api_client.py` (`probe_colab_health` L1420, `_extract_primary_live_telemetry` L1498), `scripts/provision_colab_serving.py` (`run_headless_colab_session` Phase B L6306–6320).

2. **`scripts/provision_colab_serving.py` (`_build_cell6_verification_code` L3002–3240, `COLAB_STAGE_LABELS` L376, `get_colab_stage_labels` L605):**
   - **Gap:** Cell 6 verifies `/health`, `/v1/models`, and `/v1/chat/completions`, prints `"Headless readiness verified..."` and immediately exits (returning the Colab kernel to idle -> VM terminated for inactivity). No structured readiness sentinel is emitted before monitoring.
   - **Required Edit:**
     - Immediately after `_probe_base_once()` passes (and BEFORE entering the monitor loop), flush a deterministic machine-readable readiness sentinel:
       `PLATODOOM_COLAB_READY_JSON:{...}` containing `ok: true`, `endpoint_url`, `public_url`, `model`, `models`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `input_modalities`, `memory_placement`, `verified_at` (plus preserve `"Headless readiness verified in ..."` / `"Interactive readiness verified: ..."` log lines). Must complete within `<= 5.0 s` of verification.
     - Immediately enter a genuine foreground serving-monitor loop unless explicitly disabled for single-shot non-persistent verification (`PLATODOOM_CELL6_SINGLE_SHOT=1` or `PLATODOOM_CELL6_KEEPALIVE_LOOP=0`; **CRITICAL COMPATIBILITY NOTE:** `tests/test_fs029_native_engine_lifecycle_no_timers.py:804` executes `_build_cell6_verification_code("")` outside Colab with `SANDCASTLE_HEADLESS_SERVING=1` and expects `exec()` to return! Decide cleanly in planning whether non-Colab default requires `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` or `test_fs029` sets `PLATODOOM_CELL6_SINGLE_SHOT=1` — note that inside Colab `'google.colab' in sys.modules or os.environ.get('COLAB_GPU') or os.environ.get('COLAB_TPU_ADDR')` is always True, AND explicit `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` enables live loopback testing in unit/integration tests!).
     - Loop contract:
       - Poll interval `20–30 s` (default `25.0 s`, overridable via `PLATODOOM_CELL6_MONITOR_INTERVAL_SEC` for deterministic fast tests), implemented via interruptible `<= 1.0 s` slices waiting on `_engine._shutdown_event` (when in-kernel) so Stop Cell (`KeyboardInterrupt`) or remote `/v1/internal/shutdown` exits in **`<= 1.0 s`** (well within `<= 5.0 s` budget!).
       - Each tick queries local loopback `GET http://127.0.0.1:8000/health` (`<= 10 ms`, timeout `<= 5.0 s`, zero GPU compute overhead), checks backend liveness, checks public tunnel liveness (`cf_proc.poll()` / `pyngrok` tunnel status if present), and reads `total_inference_requests`, `inflight_requests`, and `last_inference_activity_at` (falling back to `last_activity_epoch`).
       - Rate-limited single-line status heartbeat every `60–120 s` (default `90 s`, overridable via env) or on state transitions, keeping Jupyter DOM output strictly bounded (e.g., overwrite/refresh single compact status line or cap emitted lines so tab RAM stays flat over `8+` hours).
       - **4 Clean Deterministic Exit Conditions (`<= 5.0 s`):**
         1. `KeyboardInterrupt` (Colab Stop Cell) -> catch cleanly, print single-line clean shutdown message, zero traceback.
         2. Remote `/v1/internal/shutdown` / `/unassign` (`_engine._shutdown_requested` / `_shutdown_event.is_set()` or `/health` `shutdown_requested=True` / `status="shutting_down"`) -> print clean shutdown message and exit cleanly.
         3. Permanent backend/supervisor failure (`>= 3` consecutive loopback `/health` failures or `/health` `status == "crashed"` with `last_error_excerpt`) -> print exact root-cause diagnostic tail, emit fatal unassign / exit cleanly rather than hanging as a zombie cell burning compute units.
         4. Optional operator-configured idle ceiling (`PLATODOOM_CELL6_MAX_IDLE_SEC`, default `0` = disabled per FS-029!) exceeded with strictly `inflight_requests == 0` and `(now - last_inference_ts) >= max_idle_sec` -> log clean idle-timeout reason and invoke `_invoke_colab_runtime_unassign(reason=...)` / `_colab_fail_and_unassign`.
     - **FS-029 Static Guard Compatibility (`tests/test_fs029_native_engine_lifecycle_no_timers.py:83`):** NEVER introduce forbidden variable/identifier names (`PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, `health_timeout_sec`, `_warmup_timeout`, `chat_timeout`, `switch_timeout_sec`, `stall_timeout_sec`, `eff_health_timeout`, `timeout_sec: float = 420.0`) anywhere in `colab_server.py`, `provision_colab_serving.py`, or `serve_sandcastle_vllm.ipynb`!

### Gap 2 — Policy Compliance (`P-01`) & Headless Selenium Readiness / Keep-Alive (`P-03`, `§2.1 #5`)
- **File:** `scripts/provision_colab_serving.py`
  1. **`COLAB_KEEPALIVE_PING_JS` (L332–338) — DIRECT P-01 VIOLATION:**
     - Currently executes `document.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX: 120, clientY: 120 }));`!
     - **Required Edit:** Remove `document.dispatchEvent(new MouseEvent(...))` completely. Keep pure read-only telemetry inspection (`kernelState`, `url`). Verify zero other synthetic DOM clickers / mouse / keystroke spoofing exist in the serving keep-alive path.
     - **Callers & Tests:** Called only at `scripts/provision_colab_serving.py:6288`. Mocked in `tests/test_batch_architecture_and_ui.py:910`, `tests/test_fs016_esc_warm_reentry_mcp.py:944`, `tests/test_fs037_part1_image_studio_engine.py:1055`, `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1527` (preserving the constant name `COLAB_KEEPALIVE_PING_JS` and return shape `{ kernelState, url }` keeps all 4 tests green).
  2. **Headless Readiness Detection (`run_headless_colab_session` Phase A L5867–6155):**
     - Add `parse_readiness_sentinel(combined_output: str) -> Optional[Dict[str, Any]]` alongside `parse_fatal_unassign_sentinel` (L5108) to parse Cell 6's `PLATODOOM_COLAB_READY_JSON:{...}`.
     - Recognize readiness from `PLATODOOM_COLAB_READY_JSON` AND/OR `SANDCASTLE_COLAB_ENDPOINT_JSON` + verified live `/health` & `/v1/models` without ever waiting for `completedCount >= 6` or `kernelState == "idle"` (so Cell 6 remaining `busy` in its monitor loop NEVER hangs headless startup!).
     - Fix **L6045 auth-mismatch bug:** currently `if pr.get("auth_error") and completed_count >= 6 and "idle" in kernel_state.lower():` will NEVER trigger once Cell 6 stays running (`completed_count == 5`, `active_idx == 5`, `kernel_state == "busy"`). Update guard to trigger once Cell 5 has finished (`completed_count >= 5` or `active_idx >= 5` or readiness sentinel present).
     - Fix **Phase B tunnel recovery interaction (L6437):** When Cell 6 is actively running (`activeIdx == 5` / `kernelState == "busy"`), `COLAB_RERUN_CELL5_JS` queues Cell 5 behind Cell 6's running loop. Document/handle cleanly (e.g., Cell 6 itself can detect dead `cf_proc`/tunnel OR Phase B should check Cell 6 / kernel state honestly rather than assuming `cell5.run()` executes immediately behind a busy kernel).
     - Phase B activity check (L6308–6320): Also read `last_inference_activity_at` and `total_inference_requests` from `health_dict` (with fallback to `last_activity_epoch` and `total_requests_served`).

### Gap 3 — Terminal Cold-Boot Error Classification (`ERR-05`, `§4.2 #1`)
- **File:** `scripts/provision_colab_serving.py`
  1. **`COLAB_DOM_INSPECT_JS` (L309–316) — Missing Live Colab Quota Text:**
     - Current regexes:
       - `dialogErrors`: `/cannot connect to gpu|too many active sessions|manage sessions|experiencing issues provisioning runtimes|out of compute units|usage limit|runtime disconnected|runtime died/i`
       - `sessionLimitDialogs`: `/too many active sessions|manage sessions|terminate other sessions/i`
     - **Gap:** Does NOT match Google Colab's live dialog strings `"Too many sessions"` (without `"active"`) or `"Terminate an existing session to continue"`!
     - **Required Edit:** Expand both regexes to include `too many sessions|terminate an existing session` (and preserve all existing JS return keys because `platodoom/films_colab.py:2197,3563,4929,6124` and 4 test files consume `COLAB_DOM_INSPECT_JS`).
  2. **Structured Terminal Cold-Boot Classification (`scripts/provision_colab_serving.py`):**
     - **Gap:** `run_headless_colab_session` (L5809–5995), `mark_endpoint_offline` (L1931), `wait_for_directory_daemon_endpoint` (L5071), and `ensure_colab_serving_endpoint` (L8835) raise untyped `RuntimeError` strings with no canonical error code or `terminal_cold_boot` marker persisted in the registry.
     - **Required Addition:** Introduce a canonical pure classifier helper (e.g., `classify_colab_cold_boot_error(reason: str, *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None) -> Dict[str, Any]`) and typed exception / registry fields (`error_code`, `terminal_cold_boot: bool`) classifying:
       - `COLAB_SESSION_LIMIT` (`"Too many sessions"`, `"Too many active sessions"`, `"Terminate an existing session to continue"`, `"Manage sessions"`, `"terminate other sessions"`, `"out of compute units"`, `"usage limit"`),
       - `COLAB_VLLM_INCOMPATIBLE` (`unsupported_vllm_auto_context`, `"does not support native automatic context-length sizing"`, `"--max-model-len auto"` / `-1` rejection),
       - `COLAB_AUTH_EXPIRED` (`accounts.google.com`, `"requires Google sign-in"`, `"Google Colab authentication is not configured"`, `invalid_grant`).
     - Persist `error_code` and `terminal_cold_boot` in `mark_endpoint_offline(...)` and surface them in `wait_for_directory_daemon_endpoint` / `ensure_colab_serving_endpoint` (and JSON output of `main()`) so Part 3's AFK circuit breaker can consume them directly with zero fragile ad-hoc string scraping!

### Gap 4 — Standard `vLLM` Auto-Context Alignment at Setup Time (`ERR-05` vLLM, `§4.2 #3`, `§10 #5b`)
- **Files:** `curation/colab_server.py` (L2233–2295, L2508–2696, L3906–4091, L4370–4405), `scripts/provision_colab_serving.py` (`_build_cell2_hardware_code` L3583–3606), and `platodoom/catalog.py` (L284–289 — check carefully!).
- **Gap:**
  - Both Cell 2 (`scripts/provision_colab_serving.py:3583–3606`) and `_ensure_target_vllm_venv_installed(is_qwen4=False)` (`curation/colab_server.py:2663–2695`) install `vllm_spec` (`vllm==0.35.0`) and write `.platodoom_vllm_ready.json` **without ever probing `vllm serve --help` for `--max-model-len auto` / `-1`**.
  - As a result, an incompatible standard `vLLM` binary passes Cell 2 -> wastes bandwidth downloading weights in Cell 3 -> crashes repetitively in Cell 4 (`build_vllm_serve_args` L3238 `VLLMStartupError(error_code="unsupported_vllm_auto_context")`).
  - Furthermore, `_is_standard_vllm_venv_sentinel_ready` (L2508) only checks `vllm_spec` string equality and ignores auto-context capability.
- **Required Edit:**
  - In **Cell 2** (`_build_cell2_hardware_code` L3583–3606) AND **`_ensure_target_vllm_venv_installed(is_qwen4=False)`** (`curation/colab_server.py:2663–2695`):
    - Immediately after installing (or when validating a cached `/opt/vllm-venv` sentinel) when no explicit `PLATODOOM_MAX_MODEL_LEN` is set, run `[vllm_bin, "serve", "--help"]` and verify `supports_max_model_len_auto` (`auto` or `-1` in `--max-model-len` help section — matching `_detect_vllm_serve_capabilities`).
    - Persist `supports_max_model_len_auto` and `max_model_len_auto_token` into `.platodoom_vllm_ready.json` and check them in `_is_standard_vllm_venv_sentinel_ready` (backward-compatible when `require_auto_context` is checked).
    - If the installed standard `vLLM` binary lacks native auto-context support:
      - In Cell 2 when `engine_preference == "auto"` and a fitting catalog GGUF artifact exists (via `_select_gguf()`), cleanly switch `ACTIVE_ENGINE = 'llama.cpp'` and provision CUDA `llama.cpp` **before** Cell 3 downloads weights!
      - Otherwise (explicit `engine_preference == "vllm"` or no fitting GGUF, or inside `_ensure_target_vllm_venv_installed`), fail fast immediately at setup time with `error_code="unsupported_vllm_auto_context"` (`_c2_fail("unsupported_vllm_auto_context: ...")` -> `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` with `unassign_invoked=True`, or `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")`) so Cell 3 never downloads weights and headless provisioning classifies it as terminal `COLAB_VLLM_INCOMPATIBLE`!
  - **Existing Test Invariant Warning:** `tests/test_fs032_part2_engine_native_sizing.py:262–264` and `tests/test_qwen4_catalog_and_colab_serving.py:538` assert `VLLM_STANDARD_RUNTIME["vllm_spec"] == cs.DEFAULT_VLLM_SPEC == pcs.DEFAULT_VLLM_SPEC == "vllm==0.35.0"`. Keep `DEFAULT_VLLM_SPEC` consistent across all three files (or if a compatible fallback/upgrade spec is added, preserve `vllm==0.35.0` as the catalog pin unless tests are intentionally updated).
  - In `extract_vllm_root_cause_diagnostic` (`curation/colab_server.py:3906–4091`): detect `unsupported_vllm_auto_context` / `--max-model-len auto` rejection explicitly and return `error_code="unsupported_vllm_auto_context"`.

### Gap 5 — Manual Launch Terminal Handoff Operator Guidance (`§2.1 #4`) & Live Telemetry Propagation
1. **`platodoom/repl.py` (`run_manual_colab_launch_flow` L1292–1306 & L1456–1468, `COLAB_STAGE_LABELS` L2085):**
   - **Gap:** Current step 3 says only `"Click Runtime → Run all and wait for Cell 5 to display the public https:// tunnel URL."` — omits guidance to leave Cell 6 running and optionally enable Colab Pro+ **Background execution**.
   - **Required Edit:** Update the Manual Launch instructions in `run_manual_colab_launch_flow` (L1292–1306) — and concisely in the post-connect line (L1456–1468) — to remind Colab Pro+ operators to **leave Cell 6 running** (its active serving-monitor loop keeps Colab alive without spoofing) and optionally enable **Background execution** in Colab Runtime settings for long unattended AFK runs. Update fallback `COLAB_STAGE_LABELS[6]` at L2085 to match `scripts/provision_colab_serving.py`.
2. **`platodoom/cli.py` (L1514–1522):**
   - Non-interactive `manual_colab_requires_endpoint` error message delegates interactive runs to `run_manual_colab_launch_flow(session)` (L1505); optionally keep wording aligned.
3. **`platodoom/session.py` (`connect_manual_endpoint` L3815–3865, `ensure_endpoint` L4356–4360, `/exit` L7620–7628):**
   - Preserve `input_modalities` alongside `vision` in `reg_metadata` (L3846) when registering Manual Colab endpoints.
   - `shutdown()` (L6314–6540) already calls `POST /v1/internal/shutdown` for manual endpoints, which will cleanly stop Cell 6's foreground loop and unassign Colab within `<= 5.0 s`.
4. **`curation/api_client.py` (`_extract_primary_live_telemetry` L1498–1542):**
   - Add `input_modalities` (extracted from `/health` or `/v1/models`) plus `last_inference_activity_at` and `total_inference_requests` pass-through so downstream callers see uniform live telemetry from both `/health` and `/v1/models`.

### Gap 6 — Canonical Checked-In Notebook Synchronization (`notebooks/serve_sandcastle_vllm.ipynb`)
- After all edits to `curation/colab_server.py` and `scripts/provision_colab_serving.py`, **MUST** re-synthesize `notebooks/serve_sandcastle_vllm.ipynb` using `render_checked_in_serve_notebook_bytes()` so:
  1. All 6 code cells parse cleanly via `ast.parse()`,
  2. Zero local secrets are embedded,
  3. Byte-identity assertions pass across `test_fs032_part1_manual_colab_launch.py:648`, `test_fs032_part2_engine_native_sizing.py:299`, `test_fs029_native_engine_lifecycle_no_timers.py:167`, and `test_fs015_colab_dual_engine.py:1598`.

---

## 5. Regression Test Suites & Invariants Downstream Must Preserve

| Test File | Key Existing Invariants Affecting Part 1 |
|---|---|
| `tests/test_fs029_native_engine_lifecycle_no_timers.py` | Zero forbidden timer identifiers (`stall_timeout_sec`, `health_timeout_sec`, `chat_timeout`, `_warmup_timeout`, etc.); byte-identical `serve_sandcastle_vllm.ipynb`; 183-file `RUNTIME_BUNDLE_MANIFEST` parity; `test_generated_cell6_cloudflare_524_and_ngrok_3004_fallback_vs_real_failure` (L804) executes Cell 6 directly via `exec()` outside Colab and expects return. |
| `tests/test_fs032_part1_manual_colab_launch.py` | Manual Launch prompt `< 100 ms`, Enter default, PTY Esc/Ctrl+C zero processes, `serve_sandcastle_vllm.ipynb` byte identity, `0o600` local notebook, manual ownership (`launch_mode="manual"`, `daemon_pid=None`), remote `/shutdown` unassign. |
| `tests/test_fs032_part2_engine_native_sizing.py` | Zero residual hand-rolled math symbols; `DEFAULT_VLLM_SPEC == "vllm==0.35.0"`; `unsupported_vllm_auto_context` fail-fast with 0 `vllm serve` spawns; `serve_sandcastle_vllm.ipynb` byte identity & AST parse; 183-file manifest parity. |
| `tests/test_fs015_colab_dual_engine.py` | Cell 4 supervisor `/health`, `/v1/models`, `/v1/internal/shutdown`, fatal unassign sentinel priority before `dialogErrors`, `serve_sandcastle_vllm.ipynb` SSOT snapshot & zero secrets. |
| `tests/test_qwen4_catalog_and_colab_serving.py` | Cell 1/2/4 Qwen4 vs standard vLLM venv isolation and `vllm==0.35.0` static notebook check. |
| `tests/test_batch_architecture_and_ui.py` & `tests/test_fs016_esc_warm_reentry_mcp.py` | Mock `COLAB_DOM_INSPECT_JS` and `COLAB_KEEPALIVE_PING_JS` constants on `scripts.provision_colab_serving` and expect exact return keys (`sessionLimitDialogs`, `dialogErrors`, `kernelState`, etc.). |
