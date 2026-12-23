# Codebase & Dataflow Map — `functional_specification_029.md`

**Run ID:** `20261223T035049-563-hol4`  
**Branch:** `agent/codebase-mapper-20261223T035049-563-hol4`  
**Scope:** Elimination of hardcoded boot, warmup, readiness, proxy, tunnel-probe, and model/stack switch timers across the `vLLM` + `llama.cpp` Colab serving stack in favor of native engine lifecycle ownership, while strictly preserving fast crash detection (`<= 10.0 s`), Colab billing unassignment on genuine fatal failures (`<= 15.0 s`), instant warm-GPU discovery (`<= 1.0 s`), and single-source artifact synchronization.  
**Authoritative Vocabulary:** Aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261223T035049-563-hol4/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).  
**Excluded Out-of-Scope Surfaces:** `platodoom/films*.py`, `platodoom/batch_*.py`, `platodoom/channels.py`, `platodoom/character_swap.py`, `platodoom/episode_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `platodoom/person_ortho.py`, `platodoom/watermark.py`, `platodoom/web_api.py`, `channels/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Relevant Repository Layout
```text
platodoom-cli/
├── bin/
│   └── platodoom.mjs                       # Node CLI launcher; syncs .platodoom/runtime via RUNTIME_BUNDLE_MANIFEST (91 files)
├── curation/
│   ├── api_client.py                       # Pooled HTTP client (_open_http_request), probe_colab_health, probe_colab_qwen_endpoint, legacy VLLM clients
│   └── colab_server.py                     # Single-source Colab Cell 4 Port-8000 dual-engine supervisor (vLLM + llama.cpp) & proxy (L27..L7552)
├── notebooks/
│   └── serve_sandcastle_vllm.ipynb         # Checked-in 6-code-cell Colab serving template (9022 lines; must stay synced with colab_server.py & provision_colab_serving.py)
├── platodoom/
│   ├── bundle.py                           # Python mirror of RUNTIME_BUNDLE_MANIFEST (91 files) + global template sync
│   ├── catalog.py                          # Authoritative SSOT model/tier catalog & export_colab_catalog_payload()
│   ├── cli.py                              # CLI entrypoint (`platodoom ...`)
│   ├── config.py                           # User/workspace config resolution (0600 `.platodoom/config.json`)
│   ├── leases.py                           # Multi-session GPU lease / rotation-forwarding coordination
│   ├── repl.py                             # Interactive REPL slash-command loop (`/model`, `/vision`, `/stack`, `/shutdown`)
│   ├── session.py                          # PlatoSession lifecycle: warm attach, switch_model, _poll_inflight_model_switch, configure_stack, configure_multi_model_agents
│   ├── standby.py                          # Small-tier (`T4`/`v5e-1`) standby watchdog & provision_standby_small_instance
│   ├── swarm.py                            # Multi-model agent swarm runner (calls POST /v1/internal/load-stack)
│   └── vision.py                           # Multimodal image normalization, ledger & LocalVisionTransportProxy (127.0.0.1 loopback proxy)
├── scripts/
│   ├── omp_qwen_adapter.py                 # `omp` harness adapter; disables omp 300s stream timers; instantiates LocalVisionTransportProxy on Vision ON
│   ├── postinstall.mjs                     # Creates ~/.platodoom/venv with requirements.txt deps
│   └── provision_colab_serving.py          # Cells 1/2/3/5/6 generators, Drive notebook synthesis, headless Chrome Keep-Alive Daemon, warm discovery, in-place switch/stack callers, CLI
└── tests/
    ├── test_fs015_colab_dual_engine.py     # Dual-engine routing, spawn/retry, async switch, static notebook AST + SSOT + zero-secret checks
    ├── test_fs015_local_control_plane.py   # api_client probe/60s hybrid timeout check, session switch 409/shutdown, bundle manifest parity
    ├── test_fs016_esc_warm_reentry_mcp.py  # _ClientDisconnectMonitor, child crash detection, keepalive switch/inflight tolerance
    ├── test_fs023_standalone_afk_rsi_filter_warm_borrow.py # Residual stall-timer source inspection assertions (L510-L516)
    ├── test_fs024_terminal_ux_and_routing.py # Warm routing, PTY UX, bundle manifest parity
    ├── test_fs025_multimodal_vision.py     # LocalVisionTransportProxy, vision-off 400, Cell 3 Drive mmproj upgrade, stack vision propagation
    ├── test_omp_harness_rpc_cutover.py     # Bundle manifest parity & omp RPC checks
    └── test_qwen4_catalog_and_colab_serving.py # Static notebook checks, _attempt_inplace_endpoint_model_switch, stall-timer test (L1065-L1140)
```

### 1.2 Active Entry Points & Runtime Environment
- **User CLI Entry:** `bin/platodoom.mjs` -> bootstraps/verifies `<workspace>/.platodoom/runtime/` against `RUNTIME_BUNDLE_MANIFEST` SHA-256 digest -> executes `python -m platodoom.cli`.
- **Interactive / One-Shot Session Entry:** `platodoom/cli.py` -> `platodoom/session.py:PlatoSession` -> `platodoom/repl.py` & `scripts/omp_qwen_adapter.py`.
- **Colab Provisioner & Keep-Alive Daemon Entry:** `scripts/provision_colab_serving.py` (`ensure_colab_serving_endpoint`, `spawn_directory_keepalive_daemon`, `wait_for_directory_daemon_endpoint`, `run_headless_colab_session`, CLI `--ensure-serving` / `--keepalive-daemon` / `--switch-model` / `--sync-notebook`).
- **Colab Remote Serving Entry (inside Colab VM):** 6 code cells synthesized in memory by `scripts/provision_colab_serving.py:_build_headless_drive_notebook_bytes()` (and mirrored statically in `notebooks/serve_sandcastle_vllm.ipynb`), with Cell 4 single-sourced verbatim from `curation/colab_server.py:get_cell4_supervisor_source()`.
- **Local Python Test Interpreter:** `/opt/anaconda3/bin/python` has `pydantic`, `yaml`, `httpx 0.28.1`, `pytest`; system `python3` lacks `pydantic`/`httpx`.

---

## 2. End-to-End Dataflow & Storage

### 2.1 Live Runtime Dataflow (Cold Boot -> Tunnel -> Readiness -> Inference -> Hot-Swap)
```text
[1. Local Client / Session]
  platodoom/cli.py -> PlatoSession (platodoom/session.py)
    ├── Warm Discovery (<= 1.0s): discover_warm_colab_endpoints(probe_timeout_sec=0.65)
    │     └── GET /v1/models + GET /health (strict <= 5.0s; KEEP FAST)
    ├── Cold Provisioning: ensure_colab_serving_endpoint() (scripts/provision_colab_serving.py)
    │     ├── Option A: SANDCASTLE_COLAB_PROVISION_CMD -> subprocess.run(..., timeout=300)  [DEFECT 5]
    │     └── Option B: spawn_directory_keepalive_daemon() + wait_for_directory_daemon_endpoint()
    │           └── Follower loop: polls endpoint.json every 2.0s, ZERO wall-clock cutoff (max_wait_sec=None),
    │               fails fast on Offline/Failed/Error or dead daemon PID (> 30s heartbeat stall).
    │
[2. Headless Keep-Alive Daemon (Mac-side Selenium Chrome)]
  run_headless_colab_session() (scripts/provision_colab_serving.py:5219-6140)
    ├── Synthesizes per-session .ipynb via _build_headless_drive_notebook_bytes() -> Drive or ephemeral upload
    ├── Executes Colab Cells 1..6 via window.colab.global.notebook.runAll()
    ├── Phase A Provisioning Loop (activity-based, ZERO wall-clock cutoff):
    │     ├── Fail-fast on PLATODOOM_COLAB_FATAL_UNASSIGN_JSON / dialog_errors / cell_errors
    │     └── Discovers tunnel JSON (DOM / GCS / local registry) -> probe_colab_qwen_endpoint(
    │           verify_inference=True, inference_timeout_sec=15.0 [60.0s hybrid floor in api_client.py]) [DEFECT 5]
    └── Phase B Keep-Alive Loop (15s heartbeat, tolerates switching & inflight_requests > 0, re-runs Cell 5 after 3 non-busy failures)
    │
[3. Remote Google Colab VM (Cells 1..6)]
  Cell 1: Injects SSOT catalog (/tmp/platodoom_catalog.json), defines _colab_fail_and_unassign(stage, reason), installs uv/hf_transfer/requests/pyngrok
  Cell 2: Measures GPU VRAM/cc/RAM/disk, routes engine (vLLM vs llama.cpp), installs ONLY target engine (zero timers on uv/cmake)
  Cell 3: Stages checkpoint from Drive cache or HF Hub / GCS (zero timers on snapshot_download)
  Cell 4 (curation/colab_server.py):
    ├── Instantiates BatchedQwen35ServingEngine -> switch_model() / load_model_stack()
    │     ├── _default_spawn_vllm_process_slot() [health_timeout_sec=300.0, Qwen4=900.0, PLATODOOM_BOOT_STALL_TIMEOUT_SEC] [DEFECT 1]
    │     ├── _default_spawn_llama_server_process_slot() [health_timeout_sec=600.0, PLATODOOM_BOOT_STALL_TIMEOUT_SEC]        [DEFECT 1]
    │     │     └── _wait_for_vllm_slot_health() -> polls 127.0.0.1:8001/health + proc.poll() crash check
    │     │         (raises TimeoutError at deadline -> _terminate_slot_process_group -> _cell4_fatal_unassign -> runtime.unassign())
    │     └── If Vision ON (in switch_model only): _verify_slot_multimodal_readiness(timeout_sec=90.0)                       [DEFECT 2]
    ├── Starts Port-8000 ThreadingHTTPServer (proxy helpers: timeout_sec=300.0 vLLM / 600.0 llama.cpp)                       [DEFECT 5]
    └── Runs Cell 4 post-boot text + vision warmup against 127.0.0.1:8000 (_warmup_timeout=240.0/360.0 -> _cell4_fatal_unassign) [DEFECT 2]
  Cell 5: Opens ngrok / cloudflared HTTPS tunnel to Port 8000, emits SANDCASTLE_COLAB_ENDPOINT_JSON
  Cell 6: Probes /health (10s), /v1/models (10s), and /v1/chat/completions text + vision (chat_timeout=180/300 -> _c6_fail -> runtime.unassign()) [DEFECT 3]
    │
[4. Live Inference & Mid-Session Model / Stack Switching]
  Inference:
    omp (PI_OPENAI_STREAM_*_TIMEOUT_MS=0)
      ├── [Vision ON] -> LocalVisionTransportProxy (platodoom/vision.py, timeout_sec=300.0) [SIBLING DEFECT 5]
      └── -> HTTPS Tunnel -> Colab Port 8000 (_proxy_*_to_vllm_slot, timeout_sec=300.0/600.0) [DEFECT 5]
            └── -> 127.0.0.1:8001 (vllm serve / llama-server)
  Hot-Swap / Stack Load:
    ├── scripts/provision_colab_serving.py:
    │     ├── _attempt_inplace_endpoint_model_switch(timeout_sec=360.0) -> POST /v1/internal/switch-model (async=True) -> polls /v1/internal/switch-status until 360s deadline [DEFECT 4]
    │     └── _attempt_inplace_endpoint_stack_load(timeout_sec=300.0) -> synchronous POST /v1/internal/load-stack [DEFECT 4]
    ├── platodoom/session.py:
    │     ├── switch_model() -> max(switch_timeout_sec=300.0, 120.0 + weights_gb * 5.0) -> _poll_inflight_model_switch(deadline) [DEFECT 4]
    │     ├── configure_stack() -> max(switch_timeout_sec=300.0, 120.0 + est_stack_weights_gb * 5.0) -> sync POST /v1/internal/load-stack [DEFECT 4]
    │     └── configure_multi_model_agents() -> max(switch_timeout_sec=300.0, 120.0 + est_alloc_weights_gb * 5.0) -> sync POST /v1/internal/load-stack [DEFECT 4]
    └── platodoom/swarm.py:
          └── run_multi_model_agent_swarm() -> sync POST /v1/internal/load-stack (timeout=30.0) [SIBLING DEFECT 4]
```

### 2.2 State & Storage Locations
- **Local Session & Endpoint Registries:** `<workspace>/.platodoom/sessions/<slug>/endpoint.json`, `daemon.pid`, `colab_headless_session.log`, `keepalive_daemon.log`, `transcript.jsonl`; `<workspace>/.sandcastle/colab_qwen_endpoint.json`; `~/.sandcastle/daemons/<slug>/colab_qwen_endpoint.json`.
- **Lease & Rotation Store:** `<platodoom_home>/leases/` (managed by `platodoom/leases.py`, tracks owner/borrower leases and Cell 5 URL rotation links).
- **Standby Registry:** `<platodoom_home>/standby/endpoint.json` (`platodoom/standby.py`).
- **Hermetic Runtime Bundle:** `<workspace>/.platodoom/runtime/` (with `VERSION` 16-char digest) and global golden template `/opt/homebrew/share/platodoom/runtime` (`platodoom/bundle.py`, `bin/platodoom.mjs`).
- **Remote Colab Ephemeral Files:** `/tmp/platodoom_catalog.json` (SSOT snapshot), `/tmp/platodoom_vllm_slot_<port>.log`, `/tmp/platodoom_llama_slot_<port>.log`, `/content/models/` (checkpoint cache), `/opt/vllm-venv/`, `/opt/vllm-qwen4-venv/`, `/opt/llama-cpp/`.
- **In-Memory Server Switch State:** `BatchedQwen35ServingEngine._switch_job_state` (`status`: `"idle" | "running" | "succeeded" | "failed"`, `job_id`, `target_model`, `engine`, `precision`, `stage`, `started_at`, `finished_at`, `elapsed_sec`, `http_status`, `result`), exposed via `GET /v1/internal/switch-status`.

### 2.3 Complete Timer Classification Matrix (Defective Kill Clocks vs. Legitimate Point-in-Time Bounds)

| Surface | Location | Current Value | Category | Action Required |
|---|---|---:|---|---|
| Engine health-wait loop | `curation/colab_server.py:3747,3751,3758,3772,3844-3855` | `300.0s` + `stall_timeout_sec` | **DEFECT 1 (Kill Clock)** | Eliminate default wall-clock boot deadline & all log-mtime stall-timer logic; wait on native `/health` while child `process.poll() is None`. |
| `vLLM` slot spawner | `curation/colab_server.py:3962,4070-4089` | `300.0s` / `900.0s` (Qwen4) + `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` | **DEFECT 1 (Kill Clock)** | Eliminate `300s`/`900s` Qwen4 special case & stall env var; preserve `emit_progress=True` and crash fail-fast (`<= 10s`). |
| `llama.cpp` slot spawner | `curation/colab_server.py:4164,4245-4262` | `600.0s` + `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` | **DEFECT 1 (Kill Clock)** | Eliminate `600s` deadline & stall env var; preserve `emit_progress=True` and crash fail-fast (`<= 10s`). |
| Multimodal PNG readiness probe | `curation/colab_server.py:4654,4678,6252` | `90.0s` (`600.0s` llama.cpp override) | **DEFECT 2 (Kill Clock)** | Eliminate `90.0s` kill cutoff; rely on live engine proxy/process liveness. |
| Cell 4 post-boot warmup loop | `curation/colab_server.py:7467,7486,7509` | `240.0s` (vLLM) / `360.0s` (llama.cpp) | **DEFECT 2 (Kill Clock)** | Eliminate `240s`/`360s` kill cutoffs so Cell 4 never calls `_cell4_fatal_unassign` on slow healthy JIT/vision/hybrid warmup. |
| Cell 6 readiness chat probes | `scripts/provision_colab_serving.py:3036,3072,3098` | `180s` (vLLM) / `300s` (llama.cpp/hybrid) | **DEFECT 3 (Kill Clock)** | Eliminate `180s`/`300s` chat read kill cutoffs (e.g. connect-only timeout `(10, None)` or `None`), preserving `10s` on `/health` & `/models`. |
| In-place switch poller | `scripts/provision_colab_serving.py:6885,6958-6980` | `360.0s` | **DEFECT 4 (Kill Clock)** | Eliminate `360.0s` countdown; poll `/v1/internal/switch-status` until terminal `succeeded`/`failed` or observable remote dead/unreachable signal. |
| In-place stack load caller | `scripts/provision_colab_serving.py:7002,7024` | `300.0s` | **DEFECT 4 (Kill Clock)** | Eliminate `300.0s` cutoff; align with async `/v1/internal/load-stack` + `/v1/internal/switch-status` polling (or unbounded read + liveness). |
| Session switch & stack callers | `platodoom/session.py:3953-4022,4076,4190,4606-4607,4845-4930` | `max(300.0, 120.0 + weights_gb * 5.0)` | **DEFECT 4 (Kill Clock + Formula)** | Eliminate `120.0 + weights_gb * 5.0` formula, `switch_timeout_sec` countdown, and `deadline` cap in `_poll_inflight_model_switch`; track live remote status & dead-endpoint/daemon failure signals; fix missing `bearer_token` at L4923/L4928. |
| Swarm stack load caller | `platodoom/swarm.py:1052` | `30.0s` | **SIBLING DEFECT 4** | Eliminate hardcoded `30.0s` synchronous `/v1/internal/load-stack` timeout (align with async stack-load / unbounded wait). |
| In-Colab Port-8000 proxy helpers | `curation/colab_server.py:4853-4863,4982-4999,5258-5266` | `300.0s` (vLLM) / `600.0s` (llama.cpp) | **DEFECT 5 (Proxy Kill Clock)** | Eliminate `300s`/`600s` upstream read cutoffs (use bounded connect timeout + `None` read timeout so slow hybrid/vision generation never cuts off while `_ClientDisconnectMonitor` still aborts instantly). |
| Local Vision loopback proxy | `platodoom/vision.py:2072,2079,2216-2218` | `300.0s` | **SIBLING DEFECT 5** | Eliminate `300.0s` upstream read cutoff in `LocalVisionTransportProxy` (invoked on EVERY Vision-ON turn by `scripts/omp_qwen_adapter.py:4437,5667`). |
| Headless tunnel inference probe | `scripts/provision_colab_serving.py:888,957-981,5615,5689,5723` & `curation/api_client.py:1519,1943-1948,2018` | `15.0s` (`60.0s` hybrid floor) | **DEFECT 5 (Probe Kill Clock)** | Eliminate `15.0s`/`60.0s` hardcoded inference probe cutoff (and fix `_open_http_request` `float(None)` bug at `curation/api_client.py:120` so `timeout=None` works cleanly); keep `/v1/models` & `/health` `<= 5.0s`. |
| Custom provision command | `scripts/provision_colab_serving.py:7779` | `300s` | **DEFECT 5 (Provision Kill Clock)** | Remove hardcoded `timeout=300` from `subprocess.run(cmd_argv, ...)` to match zero-cutoff daemon follower loop. |
| Standby small-GPU provisioner | `platodoom/standby.py:387,405,419` | `420.0s` (`max_wait_sec`) | **SIBLING DEFECT (Review)** | Passes `max_wait_sec=420.0` to `ensure_colab_serving_endpoint` -> kills standby daemon if T4/v5e-1 cold boot exceeds 7 min. Recommend making `timeout_sec: Optional[float] = None` by default. |
| Point-in-time `/health` & `/models` discovery | `curation/colab_server.py:3801` (`1.0s`), `curation/api_client.py:1420,1551` (`<= 5.0s`), `scripts/provision_colab_serving.py:6367,6429` (`0.65s`), `platodoom/session.py:3391,4657` (`0.65s`) | `0.65s`–`5.0s` | **LEGITIMATE (KEEP)** | Point-in-time liveness / warm-GPU discovery checks; required for `<= 1.0 s` warm discovery budget. |
| Process teardown & VRAM reclaim | `curation/colab_server.py:3260-3399` (`10.0s`/`5.0s`/`15.0s`), `scripts/provision_colab_serving.py:1387-1510` (`6.0s`/`5.0s`) | `5.0s`–`15.0s` | **LEGITIMATE (KEEP)** | Bounded SIGTERM->SIGKILL escalation & Colab shutdown unassign window (`<= 15.0 s` budget). |
| Dead-daemon heartbeat detection | `scripts/provision_colab_serving.py:4803,4890` | `30.0s` (only when PID is dead) | **LEGITIMATE (KEEP)** | Detects crashed local daemon only when `not pid_alive`; imposes zero wall-clock boot cutoff. |

---

## 3. Existing Modules & Functions to Reuse

Downstream stages MUST extend and reuse these existing canonical modules/functions instead of creating shadow helpers:

1. **`curation/colab_server.py`** (Single-source Colab supervisor core, `L27-L7284`, plus Cell 4 bootstrap template `L7287-L7533`):
   - `get_cell4_supervisor_source(env_bootstrap: str = "") -> str` (`L7536-L7552`): Extracts the canonical Cell 4 code between `# === BEGIN_COLAB_SUPERVISOR_CORE ===` and `# === END_COLAB_SUPERVISOR_CORE ===` + `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`.
   - `extract_vllm_root_cause_diagnostic(log_text: str, max_chars: int = 6000, *, is_timeout: bool = False) -> Dict[str, Any]` (`L3553-L3740`): Extracts structured root cause (`is_oom`, `error_code`, `http_status`, `root_cause_line`, `diagnostic_excerpt`, `reported_max_model_len`) from both `vLLM` and `llama.cpp` logs. **Note:** Keep `is_timeout` parameter compatible because `tests/test_qwen4_catalog_and_colab_serving.py:1047` explicitly exercises it.
   - `_read_vllm_log_tail_milestone(log_path: str) -> str`: Already used by `_wait_for_vllm_slot_health` to stream live boot milestones (`torch.compile`, Triton warmup, CUDA graph capture, GGUF layer offload).
   - `_terminate_slot_process_group(slot: EngineProcessSlot, timeout_sec: float = 10.0, poll_vram: bool = True, vram_reclaim_timeout_sec: float = 15.0) -> Dict[str, Any]` (`L3257-L3410`): Clean POSIX process-group SIGTERM->SIGKILL + VRAM reclamation verification.
   - `_ClientDisconnectMonitor(client_sock, on_disconnect, *, poll_interval_sec: float = 0.05)` (`L4891-L4973`): Immediately propagates `Esc`/`Ctrl-C` client EOF/RST to `raw_sock.shutdown(socket.SHUT_RDWR)` during prefill & SSE streaming — ensures removing proxy read timeouts NEVER breaks cancellation.
   - `BatchedQwen35ServingEngine._reap_dead_slots(self) -> List[Dict[str, Any]]` (`L5525-L5583`): Detects exited child `vllm serve` / `llama-server` processes and populates `_crashed_slots` + `_last_error_excerpt` for `/health` (`HTTP 503`, `status="crashed"`).
   - `BatchedQwen35ServingEngine.start_switch_model_async(self, *, sync_callback=None, **switch_kwargs) -> Dict[str, Any]` (`L5707-L5860`) & `get_switch_job_status(self) -> Dict[str, Any]` (`L5691-L5702`): Existing tunnel-safe HTTP 202 async transition state machine (`GET /v1/internal/switch-status`). Reuse this exact job-state machinery (`_switch_job_state` / `/v1/internal/switch-status`) to support optional `async: True` on `POST /v1/internal/load-stack` (`_handle_load_stack_body`, `L7043-L7070`) so multi-model stack loads never hit Cloudflare 100s (HTTP 524) or ngrok 300s (`ERR_NGROK_3004`) proxy cutoffs either!
   - `_invoke_colab_runtime_unassign(reason: str = "shutdown", *, stage: Optional[str] = None, emit_fatal: bool = False) -> bool` (`L6689-L6724`): Emits `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` / `PLATODOOM_COLAB_SHUTDOWN_JSON` and invokes `google.colab.runtime.unassign()`.

2. **`curation/api_client.py`**:
   - `_open_http_request(req: urllib.request.Request, timeout: Optional[float] = 10.0) -> Any` (`L93-L143`): Shared pooled `httpx.Client` / `urllib.request.urlopen` wrapper. **Reuse & fix** so `timeout=None` does not crash on `float(timeout)` (`L120`) — pass `httpx.Timeout(None, connect=10.0)` (or `None`) when `timeout is None`.
   - `probe_colab_health(...)` (`L1415-L1480`) and `probe_colab_qwen_endpoint(...)` (`L1513-L2060`): Canonical endpoint health, `/v1/models`, and optional inference readiness prober.

3. **`scripts/provision_colab_serving.py`**:
   - `wait_for_directory_daemon_endpoint(...)` (`L4798-L4899`): Reference zero-wall-clock-cutoff activity/liveness follower loop (`max_wait_sec: Optional[float] = None`, dead-daemon PID detection, fail-fast on `Offline`/`Failed`/`Error`).
   - `_build_headless_drive_notebook_bytes(...)` (`L3690-L3995`): Authoritative generator of all 6 Colab cells (Cell 1..Cell 6) into `.ipynb` bytes. Used BOTH for runtime Drive/browser uploads AND as the single-source synthesizer for refreshing checked-in `notebooks/serve_sandcastle_vllm.ipynb` (with secret-free defaults).
   - `is_directory_daemon_alive(repo_dir, session_slug=...)` & `is_pid_alive(pid)`: Reusable local liveness checks for detecting dead remote Colab daemons mid-switch without arbitrary wall-clock timers.

4. **`platodoom/bundle.py` & `bin/platodoom.mjs`**:
   - `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:29-121` & `bin/platodoom.mjs:16-108`), `compute_bundle_digest()`, `sync_global_platodoom_template()`, and CLI `python3 -m platodoom.bundle --install-global --force`.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 Defect 1 — Native Engine Startup Wait & Elimination of Boot/Stall Kill Timers
- **Files to Modify:**
  - `curation/colab_server.py`:
    - `_wait_for_vllm_slot_health` (`L3743-L3856`): Remove hardcoded default `timeout_sec: float = 300.0` (change to `timeout_sec: Optional[float] = None` with no deadline when `None`, or remove deadline cutoff completely when `None`) and remove all `stall_timeout_sec` log-mtime stall-kill logic (`L3751, L3767-3768, L3844-3849`) so silent `torch.compile`/JIT/shard-loading phases NEVER trigger `TimeoutError`. Keep `if process is not None and process.poll() is not None:` immediate crash check before & after each 1.0s `/health` poll (`<= 10.0 s` fail-fast with `VLLMStartupError` + verbatim diagnostic), and keep live log milestone progress emission (`_read_vllm_log_tail_milestone`).
    - `_default_spawn_vllm_process_slot` (`L3941-L4142`, specifically `L3962, L4070-L4089`): Remove `health_timeout_sec: float = 300.0` default (`Optional[float] = None`), remove the Qwen4 `900.0s` special case (`eff_health_timeout = max(..., 900.0) if is_q4_slot ...`), remove `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` / `eff_stall_timeout` plumbing, and keep `emit_progress=True` unconditionally so boot milestones always print.
    - `_default_spawn_llama_server_process_slot` (`L4145-L4300`, specifically `L4164, L4245-L4262`): Remove `health_timeout_sec: float = 600.0` default (`Optional[float] = None`) and remove `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` / `eff_llama_stall` plumbing; keep `emit_progress=True`.
    - **Caller Compatibility Note:** `BatchedQwen35ServingEngine._spawn_for_selection` (`L5913-L5976`) does not pass `health_timeout_sec`, so changing default to `None` cleanly removes all boot cutoffs in production. `tests/test_fs015_colab_dual_engine.py:832,882,980` passes `health_timeout_sec=10.0` / `5.0` — check whether keeping optional kwarg `health_timeout_sec: Optional[float] = None` (strictly `None` by default, never armed by production callers) or updating those test calls is cleaner under FS-029's strict static audit! (Under FS-029 §8.1: zero hardcoded `300s`/`600s`/`900s` boot deadlines anywhere; if optional `timeout_sec: Optional[float] = None` is retained only for explicit test injection, ensure zero production code passes a finite wall-clock boot timeout and zero stall-timer code exists.)
  - `notebooks/serve_sandcastle_vllm.ipynb` (`L4728-L5285`): Regenerate from single-source generators (see §4.6).
- **Upstream Callers / Downstream Consumers:**
  - `BatchedQwen35ServingEngine.__init__` (`L5417-L5418`), `_spawn_for_selection` (`L5913-L5976`), `switch_model` (`L6235-L6248`), `load_model_stack` (`L6530-L6542`), Cell 4 bootstrap `_cell4_fatal_unassign` (`L7294-L7440`).

### 4.2 Defect 2 — Elimination of Cell 4 Post-Boot Warmup & Multimodal Vision-Probe Kill Timers
- **Files to Modify:**
  - `curation/colab_server.py`:
    - `_verify_slot_multimodal_readiness` (`L4649-L4686`, called from `switch_model` at `L6249-L6256`): Remove hardcoded `timeout_sec: float = 90.0` (make `timeout_sec: Optional[float] = None`, forwarding `timeout_sec=timeout_sec` to `_proxy_chat_completion_to_vllm_slot`). Optionally accept `process` / rely on loopback TCP disconnect on real engine crash so a dead child engine fails immediately instead of hanging.
    - `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` post-boot warmup block (`L7464-L7529`): Remove `_warmup_timeout = 360.0 if _primary_engine_c4 == "llama.cpp" else 240.0` and do NOT kill the Colab VM (`_cell4_fatal_unassign`) via an artificial socket timeout while the engine process is alive. Either pass `timeout=None` (bounded TCP connect via loopback + fail-fast if engine dies or returns non-200 HTTP error, while checking child engine liveness) or avoid redundant duplicate vision probe when `switch_model()` already verified multimodal readiness. Ensure real engine crashes / HTTP 5xx still trigger `_cell4_fatal_unassign` promptly (`<= 15.0 s`).
  - `notebooks/serve_sandcastle_vllm.ipynb` (`L5634-L5671`, `L7234-L7241`, `L8444-L8509`): Regenerate from single-source generators.
- **Upstream Callers / Downstream Consumers:**
  - `BatchedQwen35ServingEngine.switch_model` (`L6249-L6256`); Colab Cell 4 execution -> Cell 5 tunnel -> Cell 6 verification.

### 4.3 Defect 3 — Elimination of Cell 6 Readiness-Verification Chat Kill Timers
- **Files to Modify:**
  - `scripts/provision_colab_serving.py`:
    - `_build_cell6_verification_code` (`L2955-L3146`, specifically `L3036, L3072, L3098`): Remove hardcoded `chat_timeout = 300 if (active_engine == "llama.cpp" or active_placement == "hybrid_gpu_cpu_offload") else 180`. Keep point-in-time `timeout=10` on `GET /health` (`L3031`) and `GET /v1/models` (`L3038`). On the text (`L3072`) and multimodal vision (`L3098`) `POST /v1/chat/completions` probes, use `(10, None)` (10s connect timeout, no read kill timeout) or `None` so slow first-token hybrid `llama.cpp` / Vision prefill never trips `_c6_fail` -> `runtime.unassign()`, while real engine crashes / HTTP 4xx/5xx / TCP disconnect still fail fast. Also note: if public tunnel proxy returns HTTP 524/503 during a >100s Cloudflare read, Cell 6 can verify via loopback `http://127.0.0.1:8000/v1` or check `/health` rather than unassigning a healthy VM.
  - `notebooks/serve_sandcastle_vllm.ipynb` (`L8765-L8955`): Regenerate from single-source generators.
- **Upstream Callers / Downstream Consumers:**
  - `_build_headless_drive_notebook_bytes` (`L3988`) -> `sync_serve_notebook_to_google_drive` & `_write_ephemeral_local_notebook` -> Colab Cell 6 execution -> `run_headless_colab_session` DOM monitor.

### 4.4 Defect 4 — Elimination of Client-Side Model-Switch & Stack-Load Timers and `weights_gb * 5.0` Heuristics
- **Files to Modify:**
  - `curation/colab_server.py` (Server parity for tunnel-safe async stack loads):
    - `_handle_load_stack_body` (`L7043-L7070`) & `BatchedQwen35ServingEngine`: Currently `/v1/internal/switch-model` supports `"async": True` (`start_switch_model_async` -> HTTP 202 + `GET /v1/internal/switch-status`), while `/v1/internal/load-stack` is strictly synchronous. Adding optional `async: True` (`start_load_model_stack_async`) reusing `_switch_job_state` & `GET /v1/internal/switch-status` eliminates ngrok 300s (`ERR_NGROK_3004`) / Cloudflare 100s (`HTTP 524`) tunnel drops during long multi-model downloads & boots!
  - `scripts/provision_colab_serving.py`:
    - `_attempt_inplace_endpoint_model_switch` (`L6881-L6994`): Remove hardcoded `timeout_sec: float = 360.0` wall-clock countdown (`deadline` at `L6958`, `L6980`). Keep bounded point-in-time per-request timeouts on `POST /v1/internal/switch-model` (`async=True`, e.g. `30.0s` for HTTP 202 handshake) and each `GET /v1/internal/switch-status` poll (`10.0s`). Poll indefinitely while remote `status == "running"` (emitting optional stage progress), return immediately on `status == "succeeded"` or `"failed"`, and fail fast via bounded consecutive unreachable/5xx poll failures (detecting dead Colab VM/tunnel mid-switch cleanly per FS-029 Edge Case 5) rather than a blind countdown!
    - `_attempt_inplace_endpoint_stack_load` (`L6997-L7039`): Remove hardcoded `timeout_sec: float = 300.0` cutoff. Send `"async": True` and poll `/v1/internal/switch-status` using the exact same live-status / dead-endpoint polling pattern (with backward-compatible handling if an older server replies HTTP 200 synchronously, using `timeout=None` on fallback or status recovery on 524/ERR_NGROK_3004).
    - **All Callers in `scripts/provision_colab_serving.py`:** `ensure_colab_serving_endpoint` (`L7234, L7243, L7379, L7388, L7616, L7625`) and CLI `--switch-model` (`L8110`).
  - `platodoom/session.py`:
    - `_poll_inflight_model_switch` (`L3949-L4022`): Remove mandatory `deadline: float` wall-clock kill cap (`while time.perf_counter() < deadline:`). Poll `GET /v1/internal/switch-status` (`timeout=8.0`) + `/health` (`timeout=5.0`) continuously while remote `status == "running"` or `health.status == "switching"` (printing/emitting stage progress so operator sees live activity). Return immediately on `succeeded` / `failed` / `crashed` / `unloaded + last_switch_error`. Detect remote VM disconnect/death deterministically via bounded consecutive unreachable errors + checking local owner daemon PID liveness (`is_pid_alive` / `is_directory_daemon_alive`) and respecting `KeyboardInterrupt` / cancellation events!
    - `switch_model` (`L4605-L4607, L4845-L4930`): Remove `estimated_weights_gb`, `switch_timeout = max(float(self.config.get("switch_timeout_sec", 300.0)), 120.0 + estimated_weights_gb * 5.0)`, and `deadline = time.perf_counter() + max(5.0, switch_timeout)`. Send `"async": True` on `POST /v1/internal/switch-model` (short handshake timeout e.g. 30s, or `None` if sync server), then call `_poll_inflight_model_switch(norm_ep, target_alias, bearer_token=next_bearer_token)` (also fixing the existing bug at `L4923` & `L4928` where `bearer_token=next_bearer_token` was omitted!).
    - `configure_stack` (`L4075-L4078`) & `configure_multi_model_agents` (`L4189-L4203`): Remove `switch_timeout = max(float(self.config.get("switch_timeout_sec", 300.0)), 120.0 + est_*_weights_gb * 5.0)`. Use `"async": True` + `_poll_inflight_model_switch(...)` (with `timeout=None` fallback if synchronous 200).
  - `platodoom/swarm.py` (**Sibling Surface**):
    - `run_multi_model_agent_swarm` (`L1019-L1072`, specifically `L1052`): Replace hardcoded `with _open_swarm_http_request(req, timeout=30.0)` on `POST /v1/internal/load-stack` with async + switch-status polling (or `timeout=None` when sync) so swarm stack loads don't abort at 30s!
- **Upstream Callers / Downstream Consumers:**
  - `platodoom/repl.py` (`/model`, `/vision`, `/stack` commands -> `session.switch_model`, `session.configure_stack`, `session.configure_multi_model_agents`).
  - `platodoom/cli.py` (`platodoom -m ...`, `--stack`, `--vision`).
  - `scripts/provision_colab_serving.py` (`--switch-model`, `ensure_colab_serving_endpoint` warm-switch paths).

### 4.5 Defect 5 — Elimination of In-Colab Proxy, Local Vision Proxy, Tunnel-Probe & Custom-Provision Timers
- **Files to Modify:**
  - `curation/colab_server.py` (and synced `notebooks/serve_sandcastle_vllm.ipynb`):
    - `_proxy_chat_completion_to_vllm_slot` (`L4848-L4888`): Change `timeout_sec: float = 300.0` to `timeout_sec: Optional[float] = None`, remove `eff_timeout = max(float(timeout_sec), 600.0) if engine == "llama.cpp" else float(timeout_sec)`. Connect with bounded TCP connect timeout (e.g. `10.0s`), then set `conn.sock.settimeout(timeout_sec)` (`None` by default) so active generation / vision prefill / hybrid `llama.cpp` inference is NEVER cut off by an arbitrary timer while dead loopback ports fail immediately.
    - `_proxy_sse_chat_completion_to_vllm_slot` (`L4976-L5248`): Same removal of `300.0s`/`600.0s` read timeout; keep `_ClientDisconnectMonitor` intact so `Esc`/`Ctrl-C` still triggers immediate `SHUT_RDWR` abort.
    - `_proxy_stream_to_token_queue` (`L5251-L5303`): Same removal of `300.0s`/`600.0s` read timeout.
  - `platodoom/vision.py` (**Sibling Surface in Live Vision-ON Hot Path**):
    - `LocalVisionTransportProxy.__init__` (`L2072, L2079`) & `_forward` (`L2215-L2220`): Change `timeout_sec: float = 300.0` to `timeout_sec: Optional[float] = None`. Connect with bounded connect timeout (`10.0s`), then `conn.sock.settimeout(proxy.timeout_sec)` (`None` by default) so Vision-ON turns through `scripts/omp_qwen_adapter.py:4437,5667` aren't killed at 300s!
  - `curation/api_client.py`:
    - `_open_http_request` (`L93-L125`): Change signature to `timeout: Optional[float] = 10.0` and handle `timeout is None` cleanly (`httpx.Timeout(None, connect=10.0)` for `httpx`; `urllib.request.urlopen(req)` or `timeout=None` for stdlib) instead of crashing with `TypeError` on `float(None)` (`L120`).
    - `probe_colab_qwen_endpoint` (`L1519, L1943-L1948, L2018`): Change `inference_timeout_sec: Optional[float] = None` (remove `15.0` default and `60.0` hybrid special-case floor!). Keep `strict_timeout = min(max(float(timeout_sec), 0.2), 5.0)` strictly for point-in-time `GET /v1/models` and `GET /health` probes (`<= 1.0s` warm discovery preserved!). When `verify_inference=True`, pass `timeout=inf_timeout` (`None` by default) to `_open_http_request` so an active slow hybrid or vision readiness probe is never killed prematurely.
  - `scripts/provision_colab_serving.py`:
    - Local wrapper/fallback `probe_colab_qwen_endpoint` (`L888, L957-L981`): Change `inference_timeout_sec: Optional[float] = None` and remove `60.0` hybrid floor + `max(2.0, eff_inf_timeout)` so fallback matches `curation/api_client.py` 100%.
    - `run_headless_colab_session` 3 candidate discovery probes (`L5615, L5689, L5723`): Remove hardcoded `inference_timeout_sec=15.0` (let it default to `None`).
    - `SANDCASTLE_COLAB_PROVISION_CMD` subprocess runner (`L7779`): Remove hardcoded `timeout=300` from `subprocess.run(cmd_argv, ...)` (matching `wait_for_directory_daemon_endpoint`'s zero wall-clock cutoff discipline).
  - `platodoom/standby.py` (**Sibling Surface for Planner Review**):
    - `provision_standby_small_instance` (`L383-L425`): Currently defaults `timeout_sec: float = 420.0` and passes `max_wait_sec=bounded_wait_sec` to `ensure_colab_serving_endpoint`. Recommend changing default to `timeout_sec: Optional[float] = None` (passing `max_wait_sec=timeout_sec` only when explicitly specified) so standby cold boots follow the same zero-arbitrary-cutoff lifecycle discipline.

### 4.6 Defect 6, Test Updates & Artifact Synchronization Surfaces
- **Existing Tests Directly Affected by FS-029 Removals:**
  1. `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py` (`L510-L516`): Currently asserts `"eff_stall_timeout: Optional[float] = None" in vllm_src` and `"eff_llama_stall: Optional[float] = None" in llama_src`. **Must update** to assert zero stall-timer plumbing (`stall_timeout_sec`, `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`) AND zero hardcoded `300.0`/`600.0`/`900.0` boot deadlines!
  2. `tests/test_qwen4_catalog_and_colab_serving.py` (`L1065-L1140`): Currently asserts `_wait_for_vllm_slot_health(..., stall_timeout_sec=0.35)` raises `TimeoutError("...stalled with no log activity...")`. **Directly conflicts with FS-029 Defect 1 & Edge Case 3** — must replace with real-subprocess tests proving (a) quiet/slow startup completes cleanly when `/health` returns 200 without stall/boot timeout, and (b) non-zero child exit fails fast (`<= 10.0s`) with verbatim diagnostic. Keep `L1047` (`extract_vllm_root_cause_diagnostic(..., is_timeout=True)`) passing.
  3. `tests/test_fs015_local_control_plane.py` (`L449-L479`): Currently records `float(timeout)` in `_fake_open` and asserts `self.assertGreaterEqual(recorded_timeouts[-1], 60.0)` for hybrid `llama.cpp` inference probe. **Must update** to allow `None` timeout in `_fake_open` and assert `recorded_timeouts[-1] is None` (unbounded inference probe) while `/health` and `/v1/models` remain `<= 5.0s`!
  4. `tests/test_fs015_colab_dual_engine.py` (`L832, L882, L980`): Passes `health_timeout_sec=10.0` / `5.0` to `_default_spawn_vllm_process_slot` / `_default_spawn_llama_server_process_slot`; update calls (or preserve optional kwarg defaulting to `None`) and keep static notebook tests (`L549-L599`, `L1529-L1551`) and async switch test (`L1603-L1710`) green.
- **New Regression Guardrails Needed (FS-029 §8):**
  - Static anti-regression audit across `curation/colab_server.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `scripts/provision_colab_serving.py`, `platodoom/session.py`, `platodoom/vision.py`, `platodoom/swarm.py`, and `curation/api_client.py` confirming `0` hardcoded boot deadlines (`300.0`/`600.0`/`900.0`), `0` Qwen4 boot-timer special cases, `0` log-mtime stall timers (`PLATODOOM_BOOT_STALL_TIMEOUT_SEC`), `0` Cell 4/Cell 6 fatal warmup/chat kill timers, `0` `120.0 + weights_gb * 5.0` formulas, and `0` proxy `300.0`/`600.0` read cutoffs.
  - Real spawned subprocess behavioral tests: slow boot exceeding former timer windows succeeds via `/health` with 0 kills; silent boot with zero log writes succeeds; crashing subprocess fails fast in `<= 10.0s` with verbatim stderr and 0 zombie processes; slow async model/stack switch polls `/v1/internal/switch-status` cleanly to completion without local countdown expiry; dead/failed remote switch fails fast immediately.
- **Artifact & Runtime Synchronization Procedure (Zero-Drift Requirement):**
  1. Regenerate `notebooks/serve_sandcastle_vllm.ipynb` deterministically from `scripts/provision_colab_serving.py:_build_headless_drive_notebook_bytes()` using sanitized, secret-free defaults (`session_slug="default"`, `model_alias="qwen3.8-27b"`, `gpu_override="A100"`, `enable_vision=False`, `bearer_token=""`, `_resolve_local_hf_token -> ""`, `_resolve_local_ngrok_authtoken -> ""`) so all 6 code cells match live generators 100%, parse cleanly via `ast.parse()`, match `export_colab_catalog_payload()`, and contain 0 secrets.
  2. Maintain 100% 1:1 `RUNTIME_BUNDLE_MANIFEST` parity between `platodoom/bundle.py` and `bin/platodoom.mjs` (verified by `test_fs015_local_control_plane.py:128`, `test_fs024_terminal_ux_and_routing.py:1342`, `test_omp_harness_rpc_cutover.py:841`). If any new runtime module is added, add it to BOTH manifests; refresh runtime bundles via `python3 -m platodoom.bundle --install-global --force` during final verification if applicable.
