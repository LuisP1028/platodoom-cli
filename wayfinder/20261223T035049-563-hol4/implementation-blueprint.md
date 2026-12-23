# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261223T035049-563-hol4`)

## FS-029 Governance, Anti-Band-Aid Mandate & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).
- **NON-NEGOTIABLE ANTI-BAND-AID MANDATE:**
  - **STRICTLY FORBIDDEN:** Do NOT bump hardcoded timer constants (e.g., `300s -> 600s/900s/1800s`), do NOT add per-model or per-vision timeout exceptions, do NOT keep or invent `weights_gb * k` duration heuristics, and do NOT smuggle in replacement log-silence or wall-clock boot/warmup/switch watchdogs under new names. Any band-aid monkey patch is automatically `{insufficient}`.
  - **NATIVE ENGINE OWNERSHIP:** Delegate startup coordination, model loading, kernel compilation, warmup, readiness (`/health`), and immediate non-zero exit on real crashes natively to `vLLM` (`vllm serve`) and `llama.cpp` (`llama-server`). Preserve fast point-in-time TCP connect / warm-GPU discovery probes (`<= 1.0 s`) strictly for discovery, never as total-duration kill clocks on engine startup, warmup, switching, or active inference.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-029 edits across `curation/colab_server.py`, `notebooks/serve_sandcastle_vllm.ipynb` (regenerated & AST-verified), `scripts/provision_colab_serving.py`, `platodoom/session.py`, `curation/api_client.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, and regression/integration tests.
- **All 6 FS-029 Defects MUST Be Resolved Together (Zero Half-Removals):**
  1. **Defect 1 (Cell 4 Boot Timers):** Eliminate hardcoded wall-clock boot deadlines (`300s` / `600s` / `900s`) and residual stall-timer kills for both `vLLM` and `llama.cpp`; await native `/health` readiness while preserving `<= 10.0 s` immediate crash fail-fast on non-zero child process exit and clean `<= 15.0 s` Colab unassignment on real fatal failures.
  2. **Defect 2 (Cell 4 Warmup & Vision Probe Timers):** Eliminate hardcoded `240s`/`360s` warmup and `90s` multimodal readiness fatal kill clocks so healthy progressing engines are never unassigned during cold JIT/vision/hybrid warmup.
  3. **Defect 3 (Cell 6 Readiness Chat Timers):** Eliminate hardcoded `180s`/`300s` Cell 6 readiness chat kill clocks that destroy healthy provisioned Colab VMs.
  4. **Defect 4 (Client Switch & Stack Timers):** Eliminate hardcoded `300s`/`360s` switch/stack deadlines and hand-rolled `120.0 + weights_gb * 5.0` formulas; rely on live `/v1/internal/switch-status` state transitions, observable server liveness, and explicit operator cancellation.
  5. **Defect 5 (In-Colab Proxy, Tunnel Probe & Custom Provision Timers):** Eliminate hardcoded `300s`/`600s` proxy upstream timeouts that cut off active `vLLM` / hybrid `llama.cpp` generation, hardcoded `15s`/`60s` inference readiness timeouts during tunnel discovery, and hardcoded `300s` custom-provision cutoffs (while keeping immediate client-disconnect `Esc`/`Ctrl-C` abort propagation intact).
  6. **Defect 6 (Regression Guardrails & Synchronization):** Add strict static + live-subprocess + loopback-server regression tests proving `0` hardcoded boot/warmup/Cell-6/proxy/switch kill timers remain, proving slow startup survival beyond prior cutoffs, proving `<= 10.0 s` fail-fast on real non-zero child crash, proving live switch-status progression + remote-failure fail-fast, and keeping `notebooks/serve_sandcastle_vllm.ipynb` and `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) `100%` synchronized.
- **Runtime Verification Hygiene:** Run real spawned-subprocess tests (slow healthy startup AND immediate non-zero crash exit), real loopback HTTP tests (async switch-status progression, remote failure fail-fast, long proxy streaming + disconnect abort), and full existing serving/session/vision pytest suites in isolated temp homes. Never mutate live `~/.platodoom/sessions/`, live `~/.rsi/`, or `/Users/diesel/desktop/mycastle`. Leave zero background processes open.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..028.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_029.md`
- Refined Specification & Codebase Map: `wayfinder/20261223T035049-563-hol4/refined-specification.md`, `wayfinder/20261223T035049-563-hol4/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261223T035049-563-hol4/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — `functional_specification_029.md`

**Run ID:** `20261223T035049-563-hol4`  
**Branch:** `agent/architecture-planner-20261223T035049-563-hol4`  
**Owner:** `architecture-planner` (sole Stage 2 planner; unified handoff to sole Stage 3 implementer `architecture-implementer`)  
**Governing Specifications:** `functional_specification_029.md`, `wayfinder/20261223T035049-563-hol4/refined-specification.md`, `wayfinder/20261223T035049-563-hol4/codebase-map.md`, `LANGUAGE.md`, `RULE[user_global]`.

---

## 1. Architectural Mandate, Evaluation Taxonomy & First-Principles Physics Model

### 1.1 Evaluation Taxonomy Alignment (`LANGUAGE.md`)
Every design choice and verification gate in this specification is strictly governed by `LANGUAGE.md`:
- **`{errors}` Eliminated:** Hardcoded wall-clock boot deadlines (`300.0s` / `600.0s` / `900.0s`), log-mtime stall-timer plumbing (`stall_timeout_sec` / `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`), Cell 4 warmup (`240.0s` / `360.0s`) and multimodal readiness (`90.0s`) kill timers, Cell 6 readiness chat (`180s` / `300s`) kill timers, client model-switch (`360.0s`) and stack-load (`300.0s` / `30.0s`) timers, hand-rolled `120.0 + weights_gb * 5.0` heuristics, Port-8000 and `LocalVisionTransportProxy` `300.0s` / `600.0s` inference read cutoffs, tunnel-discovery `15.0s` / `60.0s` inference probe cutoffs, custom-provision `300s` subprocess cutoff, standby `420.0s` cold-boot cutoff, `_open_http_request` `float(None)` crash, and missing `bearer_token` forwarding on switch-poll recovery.
- **`{correctness}` Invariant:** Native `vLLM` (`vllm serve`) and `llama.cpp` (`llama-server`) processes exclusively own engine startup, weight loading, kernel compilation, warmup, `/health` readiness signaling, and immediate non-zero exit on real crashes. No layer may raise, substitute, or disguise wall-clock boot/warmup/switch/inference kill timers under any new name or formula.
- **`{functionality}` Objective:** Any healthy, actively progressing cold boot (including `qwen3.8-27b` Vision ON exceeding `300s`, Qwen4 PLE/FP8 boots, or oversized hybrid GPU+CPU-RAM `llama.cpp` GGUF loads), post-boot readiness verification, in-place single-model/multi-model hot-swap, or long-context/multimodal inference turn completes cleanly without synthetic timeout kills or false `runtime.unassign()`, while real engine crashes, remote VM disconnects, and operator cancellations fail fast cleanly.
- **`{sufficient}` Gate:** Zero ambiguity across all 6 FS-029 defects + 3 discovered sibling defects, exact module/function signatures and I/O contracts, explicit upstream/downstream caller wiring, deterministic single-source notebook/bundle synchronization, and real subprocess + loopback HTTP verification.

### 1.2 First-Principles Latency & Failure-Mode Physics Model
Before specifying edits, we model every timing and failure boundary across the physical stack (`Mac Client <-> HTTPS Tunnel <-> Colab Port 8000 Supervisor <-> Loopback 127.0.0.1:8001 Native Engine`):

| Physical Path | Real-World Physics / Failure Signal | Worst-Case Bound | Compliance vs. FS-029 §6 Budget |
|---|---|---:|---|
| **Native Engine Startup (`/health` poll loop)** | `torch.compile`, FlashInfer/Triton JIT, multimodal profiling, CUDA graph capture, and GGUF offload legitimately span `60s`–`900s+` with multi-minute log-quiet periods. Real crashes (`CUDA PTX`, OOM, invalid args) terminate the child PID non-zero immediately. | Boot wait: **unbounded** while `process.poll() is None`. Crash detection: `<= 1.0s` loopback `/health` socket timeout + `0.15s` poll sleep = **`<= 1.15s`** (typ. `< 0.2s` on loopback `ECONNREFUSED`). | `0` boot kill timers; `<= 1.15s << 10.0s` crash fail-fast budget. |
| **Colab Fatal Unassignment on Real Crash** | `VLLMStartupError` -> `_terminate_slot_process_group(timeout_sec=5.0)` -> `_cell4_fatal_unassign` -> `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` flush (`0.5s`) -> `google.colab.runtime.unassign()`. | `<= 1.15s` detect + `<= 5.0s` teardown + `0.5s` flush = **`<= 6.65s`**. | `<= 6.65s << 15.0s` Colab unassignment budget; `0` false unassigns on healthy boots. |
| **Warm-GPU Discovery (`GET /v1/models` + `/health`)** | Point-in-time liveness check against already-online serving endpoints. | `probe_timeout_sec=0.65s` (strict cap `<= 5.0s` on `/v1/models` & `/health`). | `<= 0.65s <= 1.0s` warm-GPU discovery budget preserved. |
| **In-Colab Port 8000 -> `127.0.0.1:8001` & Local Vision Proxy** | Connect to loopback (`127.0.0.1:8001`) or tunnel origin completes in `< 10.0s`; response read (`prefill` + `decode`) may span minutes on hybrid CPU-RAM GGUF or multi-image Vision turns. Child crash closes kernel TCP socket (`FIN`/`RST`) in `< 5ms`; client `Esc`/`Ctrl-C` triggers `_ClientDisconnectMonitor` (`50ms` select) -> `raw_sock.shutdown(SHUT_RDWR)`. | TCP connect: `<= 10.0s`; Read: **`None`** (unbounded); Crash unblock: `< 0.25s`; Client `Esc` abort: `<= 0.05s`. | `0` active-generation proxy cutoffs; instant cancellation preserved. |
| **Cell 6 Tunnel Readiness & Gateway Proxy Limits** | Cloudflare Quick Tunnels enforce a hard `100s` non-streaming origin timeout (`HTTP 524`) and ngrok enforces `300s` (`ERR_NGROK_3004`). Cell 6 runs *inside* the Colab VM and already proves external tunnel auth/routing via `GET /health` (`10s`) and `GET /v1/models` (`10s`). | Text/vision chat probe uses `timeout=(10, None)`. If external tunnel proxy returns `524` or `503 + ERR_NGROK_3004` while local `http://127.0.0.1:8000/health` is `200 OK`, Cell 6 falls back to loopback `http://127.0.0.1:8000/v1/chat/completions` (`timeout=(10, None)`). | `0` Cell 6 chat kill timers; immune to Cloudflare `524` false GPU kills. |
| **Remote Model Switch & Multi-Model Stack Load** | Downloads (`20–80 GiB`), venv/binary install, and Vision-ON boots routinely exceed `100s`/`300s`/`360s`. Synchronous `POST /v1/internal/load-stack` hits Cloudflare `524` / ngrok `ERR_NGROK_3004`. | `POST /v1/internal/{switch-model,load-stack}` with `"async": true` returns `HTTP 202` in `< 1s` (`30s` handshake timeout only). Client polls `GET /v1/internal/switch-status` (`8–10s` per poll, `2–3s` interval) with **zero total deadline**. Resets `consecutive_unreachable = 0` on every live `running` response; fails fast immediately on `failed`/`crashed`/HTTP `401`/dead local daemon PID, or after `10` consecutive unreachable polls (`~25–30s` continuous outage). | `0` switch/stack countdowns; `0` `weights_gb * k` formulas; immediate remote-failure & dead-VM detection. |

### 1.3 Strict Timer Boundary Invariant (Zero-Tolerance Classification)
All timers across the serving stack are partitioned strictly into two classes:
1. **FORBIDDEN — Total-Duration Kill Clocks (`count MUST == 0`):** Any wall-clock ceiling, log-mtime stall watchdog, per-model tier exception (Qwen4 vs. standard), per-engine ceiling (`vLLM` vs. `llama.cpp`), or `weights_gb * k` heuristic governing engine startup, warmup, readiness chat, model/stack switching, active inference proxying, tunnel inference verification, custom provisioning, or standby cold boots.
2. **PERMITTED — Point-in-Time Liveness, Connect & Teardown Bounds ONLY:**
   - Loopback `/health` poll socket timeout: `1.0s` (`curation/colab_server.py`).
   - TCP/TLS connect timeout before disabling read timeout: `10.0s` (`colab_server.py`, `vision.py`, `api_client.py`, Cell 6 `timeout=(10, None)`).
   - Warm discovery & metadata probes (`GET /v1/models`, `GET /health`, `GET /props`): `0.65s`–`5.0s` (Cell 6 `/health` & `/models`: `10s`).
   - Async job acceptance handshake (`POST` returning `HTTP 202`) & single status poll (`GET /v1/internal/switch-status`): `30.0s` handshake / `8.0s`–`10.0s` per status poll.
   - Process-group teardown (`SIGTERM -> SIGKILL`), VRAM reclamation check, remote `/v1/internal/shutdown`, and dead-daemon heartbeat window (only when daemon PID is dead): `5.0s`–`30.0s`.

---

## 2. End-to-End System Architecture & Dataflow

```mermaid
flowchart TD
    subgraph LocalMac["Local Mac Control Plane"]
        CLI["platodoom/cli.py & repl.py"]
        Sess["platodoom/session.py\nPlatoSession"]
        Swarm["platodoom/swarm.py\nrun_multi_model_agent_swarm"]
        Standby["platodoom/standby.py\nprovision_standby_small_instance\n(timeout_sec=None default)"]
        Prov["scripts/provision_colab_serving.py\nensure_colab_serving_endpoint\nwait_for_directory_daemon_endpoint (max_wait_sec=None)\nSANDCASTLE_COLAB_PROVISION_CMD (no timeout=300)"]
        API["curation/api_client.py\n_open_http_request (timeout=None -> httpx connect=10s, read=None)\nprobe_colab_qwen_endpoint (models<=5s, inference=None)"]
        VisProxy["platodoom/vision.py\nLocalVisionTransportProxy\n(connect=10s, read=None)"]
        Daemon["Headless Keep-Alive Daemon\nrun_headless_colab_session\n(Phase A zero cutoff; probe inference_timeout_sec=None)"]
    end

    subgraph Tunnel["HTTPS Tunnel (ngrok / cloudflared)"]
        Edge["Public HTTPS Endpoint"]
    end

    subgraph ColabVM["Google Colab VM (Single-Sourced 6-Cell Notebook)"]
        C13["Cells 1-3: Catalog SSOT, Dual-Engine Install, Checkpoint Stage (0 timers)"]
        C4Boot["Cell 4 Bootstrap & Warmup\n_post_loopback_warmup_json (connect=10s, read=None)\nReal crash/5xx -> _cell4_fatal_unassign (<=15s)"]
        Sup["Port-8000 Supervisor (curation/colab_server.py)\nBatchedQwen35ServingEngine\n- start_switch_model_async -> HTTP 202\n- start_load_model_stack_async -> HTTP 202\n- GET /v1/internal/switch-status\n- Proxy helpers (connect=10s, read=None + _ClientDisconnectMonitor)"]
        Wait["_wait_for_vllm_slot_health\n(0 wall-clock / 0 stall timers;\n1.0s /health poll + process.poll() <=1.15s crash fail-fast +\ncancel_event immediate abort)"]
        Engine["Native Child Process Group\nvllm serve OR llama-server\n(127.0.0.1:8001+)"]
        C5["Cell 5: Tunnel Publish"]
        C6["Cell 6 Readiness Verification\n/health (10s), /v1/models (10s),\nchat+vision timeout=(10, None) +\n524/ERR_NGROK_3004 loopback fallback"]
    end

    CLI --> Sess
    CLI --> Swarm
    CLI --> Standby
    Standby --> Prov
    Sess --> Prov
    Swarm --> Prov
    Prov --> Daemon
    Prov --> API
    Daemon --> API
    Daemon --> C13
    C13 --> C4Boot --> Sup --> Wait --> Engine
    C4Boot --> C5 --> C6
    C6 --> Edge
    C6 -. "HTTP 524 / ERR_NGROK_3004 fallback if local /health 200" .-> Sup
    Sess -- "Inference (Vision ON via VisProxy)" --> VisProxy --> Edge --> Sup --> Engine
    Sess -- "POST async=True -> 202 -> poll /switch-status (0 deadline)" --> Edge
    Prov -- "POST async=True -> 202 -> poll /switch-status (0 deadline)" --> Edge
    Swarm -- "POST async=True -> 202 -> poll /switch-status (0 deadline)" --> Edge
```

### 2.1 Core State Machines & Project Logic

#### State Machine A — Native Engine Boot & Crash Fail-Fast (`curation/colab_server.py`)
1. `BatchedQwen35ServingEngine._spawn_for_selection` dispatches to `_default_spawn_vllm_process_slot` or `_default_spawn_llama_server_process_slot`, passing `cancel_event=self._shutdown_event`.
2. Spawner launches child in a new POSIX session (`start_new_session=True`), capturing combined stdout/stderr to `/tmp/platodoom_{vllm,llama}_slot_<port>.log`.
3. `_wait_for_vllm_slot_health` enters an unbounded liveness loop (`while True`) with **zero** `timeout_sec` and **zero** `stall_timeout_sec`:
   - **Cancelled (`cancel_event.is_set()`):** raises `RuntimeError` immediately -> spawner calls `_terminate_slot_process_group(slot, timeout_sec=5.0)` -> `0` zombies.
   - **Child Exited (`process.poll() is not None`):** checked *before* and *immediately after* every `1.0s` `/health` request -> reads log -> calls `extract_vllm_root_cause_diagnostic(raw_log)` -> raises `VLLMStartupError` with verbatim root cause (`<= 1.15s` worst case) -> spawner runs single bounded `--max-model-len` retry ONLY if `vLLM` reported feasible `reported_max_model_len >= 4096`; otherwise cleans up process group and propagates -> Cell 4 calls `_cell4_fatal_unassign` (`<= 6.65s` total).
   - **Child Alive & `/health` != 200:** logs live milestone updates from `_read_vllm_log_tail_milestone(log_path)` every `progress_interval_sec` (`15.0s`) or on phase transition (`>= 5.0s`); quiet compile/load phases NEVER fail; sleeps `poll_interval_sec` (`0.15s`, interruptible via `cancel_event.wait(...)`).
   - **Child Alive & `/health` == 200:** returns `True` -> spawner reads live `/v1/models` (and `/props` for `llama.cpp`) -> returns healthy `EngineProcessSlot`.
4. For Vision-ON single-model boots, `switch_model()` calls `_verify_slot_multimodal_readiness(..., process=e_slot.process, log_path=e_slot.log_path)` using bounded `10.0s` TCP connect, `None` read timeout, and a `0.25s` child-exit socket-abort watcher so slow cold vision warmup always succeeds while a real child crash unblocks immediately.

#### State Machine B — Tunnel-Safe Async Switch & Multi-Model Stack Load (`colab_server.py` <-> `session.py` / `provision_colab_serving.py` / `swarm.py`)
1. **Server (`BatchedQwen35ServingEngine`):**
   - Both `POST /v1/internal/switch-model` and `POST /v1/internal/load-stack` accept `"async": true` (while preserving synchronous HTTP `200` when `"async"` is false/omitted for legacy callers and unit tests).
   - Both `start_switch_model_async` and the new `start_load_model_stack_async` share `self._control_lock`, `self._switch_job_state`, `self._set_switch_job_stage(...)`, and `GET /v1/internal/switch-status`.
   - Pre-flight lock + syntax + hardware/VRAM validation runs synchronously in `< 20 ms`, returning `400` / `409` (`switch_in_progress`) / `507` (`insufficient_vram`) immediately when rejected, or atomically setting `_switch_job_state["status"] = "running"` BEFORE spawning the worker thread and returning `HTTP 202 Accepted` with `job_id` and `poll_url: "/v1/internal/switch-status"`.
   - Worker thread transitions `stage` through `"staging" -> "evicting_prior" -> "booting_<engine>" -> "verifying_vision_probe" -> "succeeded" | "failed"`.
2. **Client (`_poll_remote_switch_status` / `PlatoSession._poll_inflight_model_switch`):**
   - Sends `POST` with `"async": true` using a `30.0s` **handshake-only** timeout (never a total switch timer).
   - Outcomes of handshake:
     - `HTTP 200` (fast sync / already loaded / legacy server): return parsed result immediately (`ok=True` or fail-fast on `ok=False`).
     - `HTTP 202` or `body.get("accepted") is True`: enter live status polling loop.
     - `HTTP 524`, `HTTP 503` containing `ERR_NGROK_3004`, or handshake `TimeoutError` (older synchronous server): enter live status polling loop (`bearer_token` always preserved!).
     - `HTTP 400`, `401`, `409` (`switch_in_progress`), `507` (`insufficient_vram`): fail fast immediately (preserving exact `409` vs `507` tier-upgrade dispatch in `PlatoSession.switch_model`).
   - Live status polling loop (`while True` — **ZERO** wall-clock deadline):
     - Checks optional `cancel_event` and propagates `KeyboardInterrupt` immediately.
     - Calls `GET /v1/internal/switch-status` (`timeout=8.0` or `10.0` per single poll):
       - `HTTP 200`: resets `consecutive_unreachable = 0`. Emits observable stage telemetry on stage changes / periodic intervals.
         - `status == "succeeded"`: returns `result` immediately.
         - `status == "failed"`: returns/raises failure immediately with verbatim remote diagnostic.
         - `status == "running"`: sleeps `poll_interval_sec` (`2.0s`–`3.0s`) and continues without any total-duration ceiling.
         - `status == "idle"`: falls through to `/health` + `/v1/models` verification (`crashed` / `unloaded + last_switch_error` fails fast; `switching` resets `consecutive_unreachable = 0` and continues; target model resident on `/v1/models` returns success; otherwise after `3` consecutive `idle` mismatches fails cleanly with diagnostic).
       - `HTTP 401` / `403`: fails fast immediately (`Unauthorized`).
       - `HTTP 404` (older server lacking `/switch-status`): falls back cleanly to `/health` (`5.0s`) + `/v1/models` (`5.0s`).
       - Transport error / `HTTP 502` / `503` (`ERR_NGROK_3200`) / timeout:
         1. If `resolve_rotated_endpoint_url` (when available in `PlatoSession`) points to a rotated live URL, switches active polling URL and retries immediately.
         2. If local daemon liveness predicate (`daemon_alive_fn()`) explicitly returns `False`, fails fast immediately (`Remote Colab daemon terminated mid-switch`).
         3. Increments `consecutive_unreachable += 1`; fails fast once `consecutive_unreachable >= max_consecutive_unreachable` (`10` consecutive unreachable polls, ~25–30s of continuous total unreachability — **NOT** a switch duration timer because every healthy `running` poll resets it to `0`).

---

## 3. Discrete Modules & Function Responsibilities

Zero new runtime files are created — all logic integrates directly into existing canonical modules (`codebase-map.md` §3), maintaining `100%` 1:1 `RUNTIME_BUNDLE_MANIFEST` parity without manifest churn.

### Module 1: `curation/colab_server.py` (Single-Source Colab Cell 4 Supervisor & Proxy)
*All core changes reside between `# === BEGIN_COLAB_SUPERVISOR_CORE ===` and `# === END_COLAB_SUPERVISOR_CORE ===`, plus `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`, so `get_cell4_supervisor_source()` propagates them automatically.*

| Function / Method | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `_wait_for_vllm_slot_health(host, port, process=None, poll_interval_sec=0.15, log_path=None, *, emit_progress=False, progress_interval_sec=15.0, engine_label="vllm", cancel_event=None) -> bool` | **Defect 1.** Polls loopback `GET /health` (`timeout=1.0s` per poll) indefinitely while `process.poll() is None`. Removes `timeout_sec`, `stall_timeout_sec`, `deadline`, `last_activity_mono`, and all `TimeoutError` raises. Emits milestone progress purely as telemetry. Checks `process.poll() is not None` before and after each `/health` request (`<= 1.15s` crash detection) and checks `cancel_event.is_set()` for immediate shutdown abort. | **In:** `host: str`, `port: int`, `process: Optional[Popen]`, `poll_interval_sec: float`, `log_path: Optional[str]`, `emit_progress: bool`, `progress_interval_sec: float`, `engine_label: str`, `cancel_event: Optional[threading.Event]`. **Out:** `True` on HTTP `200`. **Raises:** `VLLMStartupError` (verbatim `extract_vllm_root_cause_diagnostic`) on non-zero child exit; `RuntimeError` on `cancel_event`. | `_default_spawn_vllm_process_slot`, `_default_spawn_llama_server_process_slot`, unit/integration tests. |
| `_default_spawn_vllm_process_slot(..., cancel_event=None, ...)` | **Defect 1.** Spawns `vllm serve` in a new session, calls `_wait_for_vllm_slot_health(..., emit_progress=True, engine_label="vllm", cancel_event=cancel_event)`. Removes `health_timeout_sec` (`300.0` / `900.0` Qwen4 special case) and `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` / `eff_stall_timeout`. Preserves single bounded `--max-model-len` retry on vLLM's reported feasible length `>= 4096` and live `/v1/models` metadata readback. | **In:** Existing spawn kwargs minus `health_timeout_sec`, plus `cancel_event: Optional[threading.Event] = None`. **Out:** `EngineProcessSlot(healthy=True)`. **Raises:** `VLLMStartupError` / `RuntimeError` after `_terminate_slot_process_group(timeout_sec=5.0)`. | `BatchedQwen35ServingEngine._spawn_for_selection`. |
| `_default_spawn_llama_server_process_slot(..., cancel_event=None, ...)` | **Defect 1.** Spawns `llama-server`, calls `_wait_for_vllm_slot_health(..., emit_progress=True, engine_label="llama.cpp", cancel_event=cancel_event)`. Removes `health_timeout_sec` (`600.0`) and `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` / `eff_llama_stall`. Preserves `/props` + `/v1/models` readback and `_detect_llama_server_memory_placement`. | **In:** Existing spawn kwargs minus `health_timeout_sec`, plus `cancel_event: Optional[threading.Event] = None`. **Out:** `EngineProcessSlot(healthy=True)`. **Raises:** `VLLMStartupError` / `RuntimeError` after `_terminate_slot_process_group(timeout_sec=5.0)`. | `BatchedQwen35ServingEngine._spawn_for_selection`. |
| `_connect_upstream_http(host, port, *, connect_timeout_sec=10.0, read_timeout_sec=None) -> http.client.HTTPConnection` | **Defect 2 & 5 (New Shared Core Helper).** Opens loopback TCP connection with bounded `connect_timeout_sec` (`10.0s`), immediately applies `conn.sock.settimeout(read_timeout_sec)` (`None` by default) and `TCP_NODELAY`. Eliminates duplicate connection setup across all 3 proxy helpers and Cell 4 warmup. | **In:** `host: str`, `port: int`, `connect_timeout_sec: float = 10.0`, `read_timeout_sec: Optional[float] = None`. **Out:** Connected `HTTPConnection`. **Raises:** `OSError` / `TimeoutError` only if TCP connect fails within `10.0s`. | `_proxy_chat_completion_to_vllm_slot`, `_proxy_sse_chat_completion_to_vllm_slot`, `_proxy_stream_to_token_queue`, `_post_loopback_warmup_json`. |
| `_ChildProcessExitAbortWatcher(process, on_exit, *, poll_interval_sec=0.25)` | **Defect 2 & 5 (New Lightweight Core Helper).** Mirroring `_ClientDisconnectMonitor`, watches an optional `process` while a blocking non-streaming loopback read (`_verify_slot_multimodal_readiness` or Cell 4 warmup) is in flight; if `process.poll() is not None`, immediately invokes `on_exit()` (`sock.shutdown(SHUT_RDWR)`), guaranteeing `<= 0.25s` unblock even on abnormal child death. | **In:** `process: Optional[Any]`, `on_exit: Callable[[], None]`, `poll_interval_sec: float = 0.25`. **Out:** Context/start-stop lifecycle with `exited: threading.Event`. | `_proxy_chat_completion_to_vllm_slot`, `_post_loopback_warmup_json`. |
| `_proxy_chat_completion_to_vllm_slot(slot_host, slot_port, slot_alias, payload, timeout_sec=None, *, engine="vllm", connect_timeout_sec=10.0, process=None) -> Tuple[int, Dict[str, Any]]` | **Defect 5.** Removes `timeout_sec: float = 300.0` default and `max(..., 600.0)` llama.cpp branch. Uses `_connect_upstream_http(..., connect_timeout_sec=connect_timeout_sec, read_timeout_sec=timeout_sec)` and optional `_ChildProcessExitAbortWatcher(process, ...)`. | **In:** `timeout_sec: Optional[float] = None`, `connect_timeout_sec: float = 10.0`, `process: Optional[Any] = None`. **Out:** `(http_status, response_dict)`. | `BatchedQwen35ServingEngine.handle_chat_completion`, `_verify_slot_multimodal_readiness`. |
| `_proxy_sse_chat_completion_to_vllm_slot(handler, slot_host, slot_port, slot_alias, payload, timeout_sec=None, *, engine="vllm", connect_timeout_sec=10.0) -> None` | **Defect 5.** Removes `300.0` default and `600.0` llama.cpp override. Uses `_connect_upstream_http(..., connect_timeout_sec=connect_timeout_sec, read_timeout_sec=timeout_sec)`. Preserves `_ClientDisconnectMonitor` (`50ms` client EOF/RST -> `SHUT_RDWR` upstream abort) verbatim. | **In:** `timeout_sec: Optional[float] = None`, `connect_timeout_sec: float = 10.0`. **Out:** Streams SSE chunks until `[DONE]` or client disconnect. | `_handle_sse_streaming_chat_completion`. |
| `_proxy_stream_to_token_queue(slot_host, slot_port, slot_alias, payload, token_queue, abort_event, timeout_sec=None, *, engine="vllm", connect_timeout_sec=10.0) -> None` | **Defect 5.** Removes `300.0` default and `600.0` llama.cpp override. Uses `_connect_upstream_http(..., connect_timeout_sec=connect_timeout_sec, read_timeout_sec=timeout_sec)`. | **In:** `timeout_sec: Optional[float] = None`, `connect_timeout_sec: float = 10.0`. **Out:** Enqueues normalized chunks into `token_queue`. | `BatchedQwen35ServingEngine.stream_chat_completion`. |
| `_verify_slot_multimodal_readiness(host, port, model_alias, engine="vllm", *, process=None, log_path=None) -> Dict[str, Any]` | **Defect 2.** Removes hardcoded `timeout_sec: float = 90.0`. Forwards to `_proxy_chat_completion_to_vllm_slot(..., timeout_sec=None, engine=engine, process=process)`. On non-200 or socket/child error, attaches `extract_vllm_root_cause_diagnostic` from `log_path` and raises `RuntimeError` immediately. | **In:** `host`, `port`, `model_alias`, `engine`, `process`, `log_path`. **Out:** `{"ok": True, "status_code": 200, "vision_verified": True}`. **Raises:** `RuntimeError`. | `BatchedQwen35ServingEngine.switch_model` (`L6249-L6256`, updated to pass `process=e_slot.process, log_path=e_slot.log_path`). |
| `_post_loopback_warmup_json(port, path, payload, headers, *, connect_timeout_sec=10.0, process=None) -> Dict[str, Any]` | **Defect 2 (New Core Helper for Cell 4 Warmup).** Executes a loopback HTTP POST (`127.0.0.1:<port>`) via `_connect_upstream_http(..., connect_timeout_sec=connect_timeout_sec, read_timeout_sec=None)` with optional `_ChildProcessExitAbortWatcher(process, ...)`. Raises `RuntimeError` immediately on non-200 HTTP status, broken pipe/connection reset, or child exit. | **In:** `port: int`, `path: str`, `payload: Mapping[str, Any]`, `headers: Mapping[str, str]`, `connect_timeout_sec: float = 10.0`, `process: Optional[Any] = None`. **Out:** Parsed JSON `dict`. **Raises:** `RuntimeError` / `OSError`. | `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` (text + vision warmup), unit/integration tests. |
| `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` (`L7464-L7529`) | **Defect 2.** Removes `_warmup_timeout = 360.0 if _primary_engine_c4 == "llama.cpp" else 240.0` and `urllib.request.urlopen(..., timeout=_warmup_timeout)`. Calls `_post_loopback_warmup_json(8000, "/v1/chat/completions", ..., process=getattr(getattr(_primary_slot_c4, "vllm_slot", None), "process", None))`. Preserves `_cell4_fatal_unassign` strictly on real HTTP/engine crashes. | **In:** Bound `http_srv` on `:8000`, `loaded_models_registry`. **Out:** Logs warmup confirmation or invokes `_cell4_fatal_unassign` on real failure. | Cell 4 in Colab runtime & `notebooks/serve_sandcastle_vllm.ipynb`. |
| `BatchedQwen35ServingEngine.__init__` / `close` / `_spawn_for_selection` | **Defect 1 & Edge Case 7.** Adds `self._shutdown_event = threading.Event()`, sets it in `close()`, and passes `cancel_event=self._shutdown_event` through `_spawn_for_selection` into both spawners (filtered safely via `_invoke_spawner_filtered` so custom test spawners don't break!). | **In:** Standard constructor/close calls. **Out:** Clean cancellation of active boot loops upon `/v1/internal/shutdown` or `close()`. | Cell 4 bootstrap, `do_POST /v1/internal/shutdown`, tests. |
| `BatchedQwen35ServingEngine.start_switch_model_async` & **NEW** `start_load_model_stack_async(self, stack_specs, *, sync_callback=None, **load_kwargs) -> Dict[str, Any]` | **Defect 4 (Server Parity).** Guards against double-launch race (`self._switch_job_state.get("status") == "running"` -> HTTP `409`). Adds `start_load_model_stack_async` validating lock + cardinality (`1..3`) + hardware/VRAM fit synchronously (< 20ms), initializing `_switch_job_state` (`status="running"`, `job_id="st-..."`, `target_model=",".join(aliases)`), launching background worker calling `self.load_model_stack(...)`, and returning HTTP `202 Accepted`. Adds `_set_switch_job_stage(...)` calls inside `load_model_stack` (`staging`, `evicting_prior`, `booting_<engine>`). | **In:** `stack_specs`, `sync_callback`, `load_kwargs`. **Out:** HTTP `202` accepted payload (`poll_url="/v1/internal/switch-status"`) or immediate `400`/`409`/`507` rejection dict. | `build_openai_request_handler._handle_load_stack_body`. |
| `build_openai_request_handler._handle_load_stack_body(self, body)` | **Defect 4.** When `bool(body.get("async") or body.get("async_mode"))` is True, invokes `engine.start_load_model_stack_async(..., sync_callback=_sync_ns)` and replies with `res["http_status"]` (`202` / `400` / `409` / `507`). Otherwise preserves exact synchronous `engine.load_model_stack(...)` HTTP `200` path. | **In:** JSON request dict. **Out:** HTTP `202` (async) or `200`/`400`/`409`/`507` (sync). | `POST /v1/internal/load-stack`, `/v1/models/load_stack`, `/v1/internal/switch-model` (stack payload). |
| `extract_vllm_root_cause_diagnostic(..., is_timeout=False)` | **Compatibility Preserve.** Keep signature and `is_timeout` classification branch intact so existing diagnostic test (`tests/test_qwen4_catalog_and_colab_serving.py:1047`) continues passing. | Unchanged contract. | `_wait_for_vllm_slot_health`, spawner exception handlers, Cell 4 warmup error handler, tests. |

---

### Module 2: `curation/api_client.py` (Pooled HTTP Client & Canonical Endpoint Prober)

| Function | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `_open_http_request(req, timeout=10.0) -> Any` | **Defect 5 (Root-Cause Fix for `timeout=None`).** Change signature to `timeout: Optional[float] = 10.0`. When `timeout is None`: for `httpx`, pass `timeout=httpx.Timeout(None, connect=10.0)` (bounded 10s TCP/TLS connect, unbounded read); for stdlib `urllib.request.urlopen`, pass `timeout=None`. Never execute `float(None)`. | **In:** `req: urllib.request.Request`, `timeout: Optional[float] = 10.0`. **Out:** Context-manager HTTP response. **Raises:** `urllib.error.HTTPError`, `urllib.error.URLError`, `socket.timeout` (only on finite timeout or `10.0s` connect failure). | `probe_colab_health`, `probe_colab_qwen_endpoint`, `platodoom/session.py`, `platodoom/swarm.py`. |
| `probe_colab_qwen_endpoint(..., timeout_sec=5.0, verify_inference=False, verify_vision_inference=False, inference_timeout_sec=None, ...)` | **Defect 5.** Change default `inference_timeout_sec: Optional[float] = None` (removes hardcoded `15.0` default AND removes the `60.0` hybrid `llama.cpp` floor!). Keep `strict_timeout = min(max(float(timeout_sec), 0.2), 5.0)` strictly for point-in-time `GET /v1/models` and `GET /health` probes (`<= 1.0s` warm discovery preserved). Compute `inf_timeout = max(0.5, float(inference_timeout_sec)) if inference_timeout_sec is not None else None` and pass to `_open_http_request(inf_req, timeout=inf_timeout)`. | **In:** `inference_timeout_sec: Optional[float] = None`. **Out:** Existing probe result dict (`online`, `ok`, `models`, `inference_verified`, `vision_inference_verified`, live telemetry fields). | `scripts/provision_colab_serving.py`, `platodoom/session.py`, `platodoom/standby.py`, `scripts/omp_qwen_adapter.py`. |

---

### Module 3: `scripts/provision_colab_serving.py` (Cell 6 Generator, Notebook Synthesizer, Tunnel Discovery, In-Place Switch/Stack & Custom Provision)

| Function | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `probe_colab_qwen_endpoint(..., inference_timeout_sec=None, ...)` (`L882-L995`) | **Defect 5.** Change default `inference_timeout_sec: Optional[float] = None`. In the legacy fallback branch (`L957-L981`), remove `60.0` hybrid floor and `max(2.0, eff_inf_timeout)`; pass `timeout=(max(2.0, float(inference_timeout_sec)) if inference_timeout_sec is not None else None)` cleanly to `urllib.request.urlopen`. | **In/Out:** 100% parity with `curation/api_client.py:probe_colab_qwen_endpoint`. | Internal callers across `provision_colab_serving.py`. |
| `_build_cell6_verification_code(env_bootstrap, c6_warmup_marker=...) -> str` (`L2955-L3146`) | **Defect 3.** Remove `chat_timeout = 300 if (active_engine == "llama.cpp" or active_placement == "hybrid_gpu_cpu_offload") else 180` completely. Keep point-in-time `timeout=10` on `GET /health` and `GET /v1/models`. For both text and vision `POST /v1/chat/completions`, pass `timeout=(10, None)` (10s connect, zero read kill timeout). Add tunnel-gateway fallback helper inside Cell 6: if `target_base` is a public tunnel URL (not `127.0.0.1`/`localhost`) and `r_chat`/`r_vis` returns `HTTP 524` or (`HTTP 503` and `"ERR_NGROK_3004"` in body), check `GET http://127.0.0.1:8000/health` (`timeout=10`) — if `200 OK`, complete the chat/vision readiness verification directly against `http://127.0.0.1:8000/v1/chat/completions` (`timeout=(10, None)`) instead of unassigning a healthy VM. Real `401`, `400`, `500`, `crashed` `503`, or loopback failures still invoke `_c6_fail` -> `runtime.unassign()` immediately. | **In:** `env_bootstrap: str`, `c6_warmup_marker: str`. **Out:** Valid Python Cell 6 source string (AST-parseable). | `_build_headless_drive_notebook_bytes`. |
| `_build_headless_drive_notebook_bytes(..., include_local_secrets=True) -> bytes` & **NEW** `render_checked_in_serve_notebook_bytes(notebook_path=None, catalog_payload=None) -> bytes` | **Defect 6 (Zero-Drift Notebook Sync).** Add `include_local_secrets: bool = True` to `_build_headless_drive_notebook_bytes`; when `False`, skip local `HF_TOKEN`, `NGROK_AUTHTOKEN`, `PLATODOOM_TUNNEL_TOKEN`, `gcloud` ADC, and force deterministic `tunnel_provider="ngrok"`. `render_checked_in_serve_notebook_bytes()` calls `_build_headless_drive_notebook_bytes` with canonical secret-free defaults (`session_slug="default"`, `model_alias="qwen3.8-27b"`, `gpu_override="A100"`, `enable_vision=False`, `bearer_token=""`, `include_local_secrets=False`) to regenerate `notebooks/serve_sandcastle_vllm.ipynb` deterministically and enable drift testing. | **In:** Optional `notebook_path`, `catalog_payload`. **Out:** UTF-8 `.ipynb` JSON bytes with 7 cells (1 markdown + 6 line-split code cells), 0 secrets, SSOT catalog matching `export_colab_catalog_payload()`. | Notebook regeneration script/command, FS-029 drift verification tests. |
| `run_headless_colab_session(...)` (`L5605-L5735`) | **Defect 5.** Remove hardcoded `inference_timeout_sec=15.0` from all 3 candidate tunnel discovery `probe_colab_qwen_endpoint` calls (`L5615` DOM JSON, `L5689` GCS blob, `L5723` local registry), allowing `inference_timeout_sec=None`. Keep `timeout_sec=5.0` and `dns_retry_window_sec=25.0`. | **In/Out:** Existing daemon contract; slow hybrid/vision inference verification never falsely marks a live tunnel `not_online`. | Headless Keep-Alive Daemon (`--keepalive-daemon`). |
| `_poll_remote_switch_status(base_v1, headers, *, target_label, expected_models=None, poll_interval_sec=2.0, max_consecutive_unreachable=10, daemon_alive_fn=None, progress_callback=None, cancel_event=None) -> Tuple[bool, str]` | **Defect 4 (New Shared Poller in `provision_colab_serving.py`).** Polls `GET {base_v1}/internal/switch-status` (`timeout=10.0` per poll) with **zero wall-clock deadline**. Handles `succeeded`, `failed` (immediate fail-fast), `running` (resets `consecutive_unreachable=0`, emits progress), `idle` (verifies `/health` + `/v1/models`), `404` (legacy `/health` + `/v1/models` fallback), `401`/`403` (immediate fail-fast), and transport/tunnel outage (`daemon_alive_fn() is False` immediate fail-fast or `consecutive_unreachable >= max_consecutive_unreachable`). | **In:** `base_v1: str`, `headers: Mapping[str, str]`, `target_label: str`, optional `expected_models`, `poll_interval_sec`, `max_consecutive_unreachable`, `daemon_alive_fn`, `progress_callback`, `cancel_event`. **Out:** `(True, "")` or `(False, diagnostic_str)`. | `_attempt_inplace_endpoint_model_switch`, `_attempt_inplace_endpoint_stack_load`. |
| `_attempt_inplace_endpoint_model_switch(endpoint_url, target_model, bearer_token=None, config=None, available_vram_gb=None, enable_vision=None, engine_preference=None, gguf_repo_id=None, gguf_file=None, max_model_len=None, *, poll_interval_sec=2.0, max_consecutive_unreachable=10, daemon_alive_fn=None) -> Tuple[bool, str]` | **Defect 4.** Removes `timeout_sec: float = 360.0` and `deadline = time.monotonic() + ...`. Sends `POST /v1/internal/switch-model` with `"async": True` and `30.0s` handshake timeout only. On `202` / `accepted=True` / `524` / `ERR_NGROK_3004` / handshake `TimeoutError`, delegates to `_poll_remote_switch_status(...)`. On `200`, evaluates `body.get("ok")` directly (keeping `test_qwen4_catalog_and_colab_serving.py:790` green). | **In:** Target model/vision/engine params (zero wall-clock `timeout_sec`). **Out:** `(ok: bool, err_msg: str)`. | `ensure_colab_serving_endpoint` (`L7243, L7388, L7625`), CLI `--switch-model` (`L8110`). |
| `_attempt_inplace_endpoint_stack_load(endpoint_url, models, stack_preset=None, bearer_token=None, agent_counts=None, enable_vision=None, *, poll_interval_sec=2.0, max_consecutive_unreachable=10, daemon_alive_fn=None) -> Tuple[bool, str]` | **Defect 4.** Removes `timeout_sec: float = 300.0`. Adds `"async": True` to `req_obj`, sends `POST /v1/internal/load-stack` with `30.0s` handshake timeout only, and delegates `202` / `accepted=True` / `524` / `ERR_NGROK_3004` / handshake `TimeoutError` to `_poll_remote_switch_status(...)` (accepting synchronous `200` cleanly for older servers). | **In:** Stack model specs, `agent_counts`, `enable_vision` (zero wall-clock `timeout_sec`). **Out:** `(ok: bool, err_msg: str)`. | `ensure_colab_serving_endpoint` (`L7234, L7379, L7616`). |
| `ensure_colab_serving_endpoint` (`L7770-L7790`) | **Defect 5.** Removes hardcoded `timeout=300` from `subprocess.run(cmd_argv, shell=False, cwd=str(REPO_ROOT), capture_output=True, text=True)` for `SANDCASTLE_COLAB_PROVISION_CMD`. Passes optional `daemon_alive_fn` when calling `_attempt_inplace_endpoint_*` on daemon-backed endpoints. | **In/Out:** Matches `wait_for_directory_daemon_endpoint` (`max_wait_sec=None`) zero-cutoff discipline. | `PlatoSession`, `standby.py`, `swarm.py`, `qwen_worktree_agent.py`, CLI `--ensure-serving`. |

---

### Module 4: `platodoom/session.py` (Interactive Session Switch & Multi-Model Stack Lifecycle)

| Method | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `PlatoSession._is_bound_daemon_alive(self) -> Optional[bool]` | **Defect 4 (New Helper).** Returns `True` if a tracked local Keep-Alive Daemon (`owned_daemon_pid`, `adopted_daemon_pid`, or `is_directory_daemon_alive(self.project_root, session_slug=...)`) is alive, `False` if a local daemon was explicitly bound and is now verified dead, or `None` if connected to an unmanaged external URL (`--endpoint`). | **Out:** `Optional[bool]`. | `_poll_inflight_model_switch`. |
| `PlatoSession._poll_inflight_model_switch(self, base_url, target_alias, bearer_token=None, *, expected_models=None, poll_interval_sec=2.0, max_consecutive_unreachable=10, cancel_event=None) -> Dict[str, Any]` (`L3949-L4022`) | **Defect 4.** Removes `deadline: float` parameter and `while time.perf_counter() < deadline:` cap completely! Polls `GET /v1/internal/switch-status` (`timeout=8.0`) + `/health` (`timeout=5.0`) continuously while remote `status == "running"` or `health.status == "switching"`. Emits live stage progress via `self._emit_lifecycle_notice(...)` when `stage` changes or periodically. Returns immediately on `succeeded` / `failed` / `crashed` / `unloaded + last_switch_error` / HTTP `401`. Checks `resolve_rotated_endpoint_url` on unreachable errors; fails fast immediately if `_is_bound_daemon_alive() is False` or after `max_consecutive_unreachable` (`10`) consecutive unreachable polls. Propagates `KeyboardInterrupt` immediately. | **In:** `base_url: str`, `target_alias: str`, `bearer_token: Optional[str] = None`, `expected_models: Optional[Sequence[str]] = None`, `poll_interval_sec: float = 2.0`, `max_consecutive_unreachable: int = 10`, `cancel_event: Optional[threading.Event] = None`. **Out:** Server result dict (`{"ok": True, ...}` or `{"ok": False, ...}`). **Raises:** `RuntimeError` on remote crash/dead daemon/confirmed unreachable. | `switch_model`, `configure_stack`, `configure_multi_model_agents`. |
| `PlatoSession.switch_model(...)` (`L4605-L4607`, `L4845-L4930`) | **Defect 4.** Removes `estimated_weights_gb`, `switch_timeout = max(float(self.config.get("switch_timeout_sec", 300.0)), 120.0 + estimated_weights_gb * 5.0)`, and `deadline = time.perf_counter() + ...`. Sends `POST /v1/internal/switch-model` (`"async": True`) with `timeout=30.0` (handshake only!). Passes `bearer_token=next_bearer_token` consistently across ALL 4 `_poll_inflight_model_switch` call sites (`202`/`accepted`, `524`/`ERR_NGROK_3004`, `TimeoutError`, and `"timed out"` exception — fixing existing omission bugs at `L4923` & `L4928`!). Preserves exact HTTP `409` fail-fast vs. HTTP `507` `tier_upgrade` behavior. | **In/Out:** Identical external return dict (`ok`, `active_model`, `transition_type`, `enable_vision`, etc.). | `platodoom/repl.py` (`/model`, `/vision`), `platodoom/cli.py`, tests. |
| `PlatoSession.configure_stack(...)` (`L4058-L4105`) | **Defect 4.** Removes `est_stack_weights_gb` and `switch_timeout = max(..., 120.0 + est_stack_weights_gb * 5.0)`. Adds `"async": True` to `req_body`, uses `timeout=30.0` handshake on `POST /v1/internal/load-stack`, and polls `_poll_inflight_model_switch(norm_ep, ",".join(stack_aliases), bearer_token=self.bearer_token, expected_models=stack_aliases)` on `202` / `accepted=True` / `524` / `ERR_NGROK_3004` / handshake timeout (accepting synchronous `200` too). | **In/Out:** Existing stack configuration dict. | `platodoom/repl.py` (`/stack`), `platodoom/cli.py`. |
| `PlatoSession.configure_multi_model_agents(...)` (`L4180-L4235`) | **Defect 4.** Removes `est_alloc_weights_gb` and `switch_timeout = max(..., 120.0 + est_alloc_weights_gb * 5.0)`. Adds `"async": True` to `req_body`, uses `timeout=30.0` handshake across `("/internal/load-stack", "/models/load_stack")` (preserving `404` route fallback), and polls `_poll_inflight_model_switch(norm_ep, ",".join(loaded_aliases), bearer_token=self.bearer_token, expected_models=loaded_aliases)` on `202` / `accepted=True` / `524` / `ERR_NGROK_3004` / handshake timeout. | **In/Out:** Existing multi-model allocation dict. | `configure_stack`, `platodoom/repl.py`, `platodoom/cli.py`. |
| `_open_session_http_request(req, timeout=30.0)` (`L90-L95`) | **Keep Intact.** Already guards `timeout is None` cleanly and is explicitly asserted by `tests/test_rsi_omp_and_caps_cleanup.py:118`. | Unchanged contract. | `PlatoSession` HTTP calls. |

---

### Module 5: `platodoom/vision.py` (Sibling Defect 5 — Local Vision-ON Loopback Proxy)

| Class / Method | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `LocalVisionTransportProxy.__init__(..., timeout_sec=None, connect_timeout_sec=10.0)` (`L2061-L2085`) & `_Handler._forward` (`L2215-L2225`) | **Sibling Defect 5.** Eliminates `timeout_sec: float = 300.0` that sits in the hot path of EVERY Vision-ON `omp` turn. Stores `self.timeout_sec = None if timeout_sec is None else float(timeout_sec)` and `self.connect_timeout_sec = max(1.0, float(connect_timeout_sec))`. In `_forward`, opens `HTTPConnection`/`HTTPSConnection` with `timeout=proxy.connect_timeout_sec`, calls `conn.connect()`, then sets `conn.sock.settimeout(proxy.timeout_sec)` (`None` by default) and `TCP_NODELAY`. Preserves `BrokenPipeError`/`ConnectionResetError` cleanup on client `Esc`/`Ctrl-C`. | **In:** `timeout_sec: Optional[float] = None`, `connect_timeout_sec: float = 10.0`. **Out:** Forwards JSON & SSE Vision-ON turns with zero `300s` read cutoff. | `scripts/omp_qwen_adapter.py` (`L4437, L5667`), `tests/test_fs025_multimodal_vision.py`. |

---

### Module 6: `platodoom/swarm.py` (Sibling Defect 4 — Multi-Model Swarm Stack Loader)

| Function | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `_open_swarm_http_request(req, timeout=30.0) -> Any` (`L61-L65`) | **Sibling Defect 4.** Change signature to `timeout: Optional[float] = 30.0` and delegate safely when `timeout is None` (`urllib.request.urlopen(req, timeout=None)` or fixed `_open_http_request`). | **In:** `timeout: Optional[float] = 30.0`. **Out:** Context-manager response. | `run_multi_model_agent_swarm`. |
| `run_multi_model_agent_swarm(...)` (`L1019-L1072`) | **Sibling Defect 4.** Eliminates the `30.0s` synchronous cutoff on `POST /v1/internal/load-stack`. Adds `"async": True` to `load_body`, uses `timeout=30.0` strictly for the `HTTP 202` handshake, and delegates `202` / `accepted=True` / `524` / `ERR_NGROK_3004` / handshake `TimeoutError` to `_poll_remote_switch_status` (reused from `scripts.provision_colab_serving`)! Preserves `404` route fallback (`/v1/models/load_stack`) and `use_cache and not force_refresh` graceful unreachable fallback. | **In/Out:** Existing swarm orchestration result dict. | `platodoom/cli.py`, swarm tests. |

---

### Module 7: `platodoom/standby.py` (Sibling Surface — Standby Small-GPU Provisioner)

| Function | Exact Responsibility | Input / Output & Error Contract | Callers |
|---|---|---|---|
| `provision_standby_small_instance(model_alias, gpu_tier="T4", workspace_dir=None, timeout_sec=None) -> Dict[str, Any]` (`L383-L425`) | **Sibling Defect.** Removes hardcoded `timeout_sec: float = 420.0` default (`max_wait_sec=420.0`) that killed slow cold T4/v5e-1 standby boots. Defaults `timeout_sec: Optional[float] = None`, passing `timeout_sec=(5.0 if timeout_sec is None else min(max(1.0, float(timeout_sec)), 5.0))` and `max_wait_sec=(None if timeout_sec is None else max(1.0, float(timeout_sec)))` into `ensure_colab_serving_endpoint`. | **In:** `timeout_sec: Optional[float] = None`. **Out:** Provisioned endpoint record dict; terminates standby daemon on exception. | `run_standby_watchdog_cycle` (`L681`), CLI standby commands. |

---

### Module 8: Synchronized Artifacts (`notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/bundle.py`, `bin/platodoom.mjs`)
- **`notebooks/serve_sandcastle_vllm.ipynb`:** Regenerated deterministically via `scripts/provision_colab_serving.py:render_checked_in_serve_notebook_bytes()` after all edits to `curation/colab_server.py` and `scripts/provision_colab_serving.py` are complete. Verified for:
  - 7 cells total (`1` markdown + `6` line-split code cells), every code cell passes `ast.parse()`.
  - Cell 1 `_PLATODOOM_CATALOG_JSON_STR == platodoom.catalog.export_colab_catalog_payload()`.
  - Cell 4 matches `curation/colab_server.py:get_cell4_supervisor_source(...)` (zero `300.0`/`600.0`/`900.0` boot timers, zero `stall_timeout_sec`/`PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, zero `_warmup_timeout`, zero `300.0`/`600.0` proxy timeouts).
  - Cell 6 matches `scripts/provision_colab_serving.py:_build_cell6_verification_code(...)` (zero `chat_timeout = 300 ... else 180`, uses `timeout=(10, None)` + 524 loopback fallback).
  - Zero leaked secrets (`NGROK_AUTHTOKEN`, `PLATODOOM_HF_TOKEN`, `SANDCASTLE_SERVING_TOKEN`, `HF_TOKEN`, `PLATODOOM_TUNNEL_TOKEN`, `application_default_credentials`).
- **`platodoom/bundle.py` & `bin/platodoom.mjs`:** All 7 modified Python modules + `notebooks/serve_sandcastle_vllm.ipynb` are ALREADY tracked in `RUNTIME_BUNDLE_MANIFEST` (91 entries). Zero new manifest entries needed; verify 1:1 list equality between `platodoom/bundle.py` and `bin/platodoom.mjs`, non-empty `compute_bundle_digest()`, and isolated temp-directory bundle materialization (do **NOT** mutate `/opt/homebrew/share/platodoom/runtime` or live `~/.platodoom/` from the unmerged Stage 3 worktree!).

---

### Module 9: Regression Guardrails & Existing Test Alignments (`Defect 6`)

#### 9.1 Existing Tests Requiring Alignment (4 Files)
1. **`tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py` (`L510-L516`):**
   - Replace obsolete assertions (`"eff_stall_timeout: Optional[float] = None" in vllm_src` / `"eff_llama_stall: Optional[float] = None" in llama_src`) with positive FS-029 assertions verifying **zero** `stall_timeout_sec`, **zero** `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, and **zero** `health_timeout_sec` / `300.0` / `600.0` / `900.0` boot deadlines in `_default_spawn_vllm_process_slot`, `_default_spawn_llama_server_process_slot`, and `_wait_for_vllm_slot_health`.
2. **`tests/test_qwen4_catalog_and_colab_serving.py` (`L1065-L1140`):**
   - Replace the contradictory `stall_timeout_sec=0.35` -> `TimeoutError("stalled with no log activity")` test with real-behavior assertions proving:
     - Quiet startup (zero log writes for `> 0.6s`) while child is alive completes cleanly with `True` once `/health` returns `200` (Edge Case 3).
     - Active milestone startup prints `[vllm-boot :<port>] ready in` and completes cleanly without any `timeout_sec`/`stall_timeout_sec` argument.
     - Keep `L1047` (`extract_vllm_root_cause_diagnostic(..., is_timeout=True)`) completely untouched and passing.
3. **`tests/test_fs015_local_control_plane.py` (`L449-L479`):**
   - Update `_fake_open(req, timeout=5.0)` to record `timeout` directly (without `float(None)` crash) and assert: `/v1/models` and `/health` probes stay `<= 5.0s`, while the final `/v1/chat/completions` inference probe uses `timeout is None` (zero hardcoded `15.0s`/`60.0s` cutoff!).
4. **`tests/test_fs015_colab_dual_engine.py` (`L832, L882, L980`):**
   - Remove obsolete `health_timeout_sec=10.0` / `5.0` keyword arguments from the 3 spawner test calls now that `health_timeout_sec` is eliminated from `_default_spawn_vllm_process_slot` and `_default_spawn_llama_server_process_slot`.

#### 9.2 New Comprehensive FS-029 Test Suite (`tests/test_fs029_native_engine_lifecycle_no_timers.py`)
Must combine **Static Anti-Regression Audits** + **Real Spawned Subprocess Tests** + **Real Loopback HTTP Server Tests** (zero shallow mocks for lifecycle proofs):
1. **Static Anti-Regression Audit (All 6 Defects + Siblings + Notebook Parity):**
   - Inspects `curation/colab_server.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `scripts/provision_colab_serving.py`, `platodoom/session.py`, `platodoom/vision.py`, `platodoom/swarm.py`, `platodoom/standby.py`, and `curation/api_client.py`:
     - `0` occurrences of `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, `stall_timeout_sec` (in `colab_server.py` / notebook), `health_timeout_sec`, `_warmup_timeout`, `chat_timeout`, `switch_timeout_sec`, `120.0 + .*weights_gb \* 5\.0`, `eff_health_timeout`, `max(float(timeout_sec), 600.0)`, `inference_timeout_sec=15.0`, `timeout=300` on `SANDCASTLE_COLAB_PROVISION_CMD`.
     - Signature inspections verifying: `_wait_for_vllm_slot_health` has no `timeout_sec` / `stall_timeout_sec`; `_proxy_*_to_vllm_slot`, `_proxy_stream_to_token_queue`, `LocalVisionTransportProxy.__init__`, `probe_colab_qwen_endpoint(..., inference_timeout_sec=None)`, and `provision_standby_small_instance(..., timeout_sec=None)` all default to `None`.
     - Notebook Cell 4 & Cell 6 synchronization parity check against `render_checked_in_serve_notebook_bytes()`, AST parse of all 6 cells, and `0` secrets.
     - `RUNTIME_BUNDLE_MANIFEST` 1:1 parity between `platodoom/bundle.py` and `bin/platodoom.mjs`, plus isolated temp-dir materialization check.
2. **Real Spawned Subprocess Lifecycle Tests (`subprocess.Popen`, `start_new_session=True`):**
   - **Slow Healthy + Quiet Startup Survival:** Spawns a real child Python process that writes zero log bytes during a quiet compile delay (`> 1.5s`), emits a milestone, and then binds a real `127.0.0.1` HTTP server returning `200 OK` on `/health`. Verifies `_wait_for_vllm_slot_health` waits patiently with `0` timeout errors and returns `True`.
   - **Immediate Non-Zero Crash Fail-Fast (`<= 10.0s` budget):** Spawns a real child process (including a grandchild to verify process-group cleanup) that logs a realistic CUDA PTX error (`RuntimeError: CUDA error: cudaErrorUnsupportedPtxVersion`) and exits with code `1` after `0.2s`. Verifies `_wait_for_vllm_slot_health` raises `VLLMStartupError` in `<= 2.0s` (`<< 10.0s`) containing the verbatim root cause, and `_terminate_slot_process_group` leaves `0` orphan/zombie processes.
   - **Operator Cancellation Mid-Boot:** Spawns a long-sleeping child process, triggers `cancel_event.set()` after `0.25s`, and verifies `_wait_for_vllm_slot_health` aborts in `<= 1.0s` and cleans up the child process group cleanly.
3. **Real Loopback HTTP Server Tests (`ThreadingHTTPServer` on `127.0.0.1:0`):**
   - **Cell 4 Warmup & Multimodal Probe (Slow Success + Crash Fail-Fast):** Verifies `_post_loopback_warmup_json` and `_verify_slot_multimodal_readiness` succeed cleanly on a slow delayed response (`> 1.2s`) and fail fast (`<= 1.5s`) when the backing process crashes or returns HTTP `500`.
   - **Proxy Streaming Without Read Cutoff + Immediate `Esc` Disconnect Abort:** Verifies `_proxy_chat_completion_to_vllm_slot`, `_proxy_sse_chat_completion_to_vllm_slot`, and `LocalVisionTransportProxy` survive delayed prefill/inter-token gaps without read timeout AND verifies `_ClientDisconnectMonitor` aborts upstream generation within `<= 0.5s` when the client closes its socket mid-prefill.
   - **Async Model Switch & Async Multi-Model Stack Load Progression + Remote Failure + Dead-Server Fail-Fast:**
     - Real `BatchedQwen35ServingEngine` + `ThreadingHTTPServer`: verifies BOTH `POST /v1/internal/switch-model (async=True)` AND `POST /v1/internal/load-stack (async=True)` return `HTTP 202`, transition through `"running"` stages, and complete via `PlatoSession.switch_model`, `PlatoSession.configure_stack`, `_attempt_inplace_endpoint_model_switch`, and `_attempt_inplace_endpoint_stack_load` with zero local countdown expiry.
     - Real remote failure (`status="failed"` with diagnostic): verifies immediate fail-fast with exact remote error.
     - Real remote death mid-switch (loopback server shut down after `2` `"running"` polls): verifies deterministic fail-fast via `max_consecutive_unreachable` (and immediate fail-fast when `daemon_alive_fn` returns `False`).
   - **Cell 6 Cloudflare `524` Loopback Fallback:** Executes generated Cell 6 `_probe_base_once` logic against real loopback servers simulating a public tunnel returning `HTTP 524` on `/v1/chat/completions` while `127.0.0.1:8000/health` is `200 OK` -> verifies Cell 6 succeeds via loopback without triggering `_c6_fail` / `runtime.unassign()`, while a real `HTTP 401` or `500` still triggers `_c6_fail` immediately.
   - **Pooled `_open_http_request(timeout=None)` & `probe_colab_qwen_endpoint`:** Verifies real loopback HTTP request with `timeout=None` succeeds via `httpx.Timeout(None, connect=10.0)` without `TypeError`, while warm `/v1/models` discovery still enforces `<= 1.0s` / `<= 5.0s`.

---

## 4. Module Dependency Graph & Stage 3 Execution DAG

### 4.1 Module Dependency Graph (Acyclic)

```mermaid
graph LR
    API["curation/api_client.py\n(_open_http_request, probe_colab_qwen_endpoint)"]
    SRV["curation/colab_server.py\n(Supervisor Core + Cell 4 Template)"]
    VIS["platodoom/vision.py\n(LocalVisionTransportProxy)"]
    PROV["scripts/provision_colab_serving.py\n(Cell 6, Notebook Builder, Switch Poller, Provision)"]
    SESS["platodoom/session.py\n(PlatoSession switch/stack)"]
    SWARM["platodoom/swarm.py\n(run_multi_model_agent_swarm)"]
    STBY["platodoom/standby.py\n(provision_standby_small_instance)"]
    NB["notebooks/serve_sandcastle_vllm.ipynb\n(Generated Artifact)"]
    BND["platodoom/bundle.py & bin/platodoom.mjs\n(Manifest Parity Check)"]
    TESTS["tests/ (4 updated + test_fs029_*.py)"]

    API --> PROV
    API --> SESS
    API --> SWARM
    API --> STBY
    SRV --> PROV
    PROV --> SESS
    PROV --> SWARM
    PROV --> STBY
    SRV --> NB
    PROV --> NB
    NB --> BND
    SRV --> TESTS
    API --> TESTS
    VIS --> TESTS
    PROV --> TESTS
    SESS --> TESTS
    SWARM --> TESTS
    STBY --> TESTS
    NB --> TESTS
    BND --> TESTS
```

### 4.2 Stage 3 Execution DAG (`architecture-implementer` — Single Owner, Zero Collisions)

Even with a single Stage 3 implementer, execution is organized into strict **Sequential Critical-Path Tiers** and **Independent Parallel Batches** (edit independent modules in parallel per tier; run dependent synthesis & verification strictly after upstream tiers settle):

```mermaid
flowchart TD
    T1A["Tier 1A (Parallel)\ncuration/colab_server.py\nDefects 1, 2, 4-server, 5-proxy"]
    T1B["Tier 1B (Parallel)\ncuration/api_client.py\nDefect 5 (_open_http_request + probe)"]
    T1C["Tier 1C (Parallel)\nplatodoom/vision.py\nSibling Defect 5 (LocalVisionTransportProxy)"]

    T2["Tier 2 (Sequential after Tier 1A + 1B)\nscripts/provision_colab_serving.py\nDefects 3, 4-poller, 5-discovery/custom-cmd, Notebook Renderer"]

    T3A["Tier 3A (Parallel after Tier 2)\nplatodoom/session.py\nDefect 4 (switch_model, configure_stack, multi-model, _poll_inflight_model_switch)"]
    T3B["Tier 3B (Parallel after Tier 2)\nplatodoom/swarm.py\nSibling Defect 4 (async load-stack)"]
    T3C["Tier 3C (Parallel after Tier 2)\nplatodoom/standby.py\nSibling Defect (timeout_sec=None)"]
    T3D["Tier 3D (Parallel after Tier 2)\nRegenerate notebooks/serve_sandcastle_vllm.ipynb\nvia render_checked_in_serve_notebook_bytes()"]

    T4A["Tier 4A (Parallel after Tier 3)\nUpdate 4 existing test files\n(fs023, qwen4, fs015_local, fs015_dual)"]
    T4B["Tier 4B (Parallel after Tier 3)\nCreate tests/test_fs029_native_engine_lifecycle_no_timers.py\n(Static + Real Subprocess + Real Loopback HTTP)"]

    T5["Tier 5 (Sequential Verification Gate)\n1. Run pytest on test_fs029 + all serving/session/vision/dual-engine suites\n2. AST-parse & zero-secret audit notebooks/serve_sandcastle_vllm.ipynb\n3. Verify RUNTIME_BUNDLE_MANIFEST parity + isolated temp-dir bundle sync\n4. Verify git status (strict out-of-scope check) & 0 orphan processes"]

    T1A --> T2
    T1B --> T2
    T2 --> T3A
    T2 --> T3B
    T2 --> T3C
    T2 --> T3D
    T1C --> T4B
    T3A --> T4A
    T3B --> T4A
    T3C --> T4A
    T3D --> T4A
    T3A --> T4B
    T3B --> T4B
    T3C --> T4B
    T3D --> T4B
    T4A --> T5
    T4B --> T5
```

### 4.3 Concrete Execution Checklist by Tier
- **Tier 1 (Parallel Leaf Foundations — zero inter-dependencies):**
  - `T1A` (`curation/colab_server.py`): Implement `_connect_upstream_http`, `_ChildProcessExitAbortWatcher`, `_post_loopback_warmup_json`, clean `_wait_for_vllm_slot_health`, clean `_default_spawn_vllm_process_slot` & `_default_spawn_llama_server_process_slot`, clean `_verify_slot_multimodal_readiness`, clean `_proxy_*` helpers, `self._shutdown_event`, `start_load_model_stack_async`, `_handle_load_stack_body(async=True)`, and clean `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`.
  - `T1B` (`curation/api_client.py`): Fix `_open_http_request(timeout=None)` (`httpx.Timeout(None, connect=10.0)`) and update `probe_colab_qwen_endpoint(inference_timeout_sec=None)` removing `15.0` default and `60.0` hybrid floor.
  - `T1C` (`platodoom/vision.py`): Update `LocalVisionTransportProxy` (`timeout_sec=None`, `connect_timeout_sec=10.0`).
- **Tier 2 (Sequential Bridge — depends on `T1A` + `T1B`):**
  - `T2` (`scripts/provision_colab_serving.py`): Update Cell 6 generator (`timeout=(10, None)` + `524`/`ERR_NGROK_3004` loopback fallback), add `include_local_secrets` & `render_checked_in_serve_notebook_bytes()`, update wrapper `probe_colab_qwen_endpoint`, remove `inference_timeout_sec=15.0` at all 3 tunnel-discovery sites, implement `_poll_remote_switch_status`, refactor `_attempt_inplace_endpoint_model_switch` & `_attempt_inplace_endpoint_stack_load` (zero `360s`/`300s` cutoffs), and remove `timeout=300` from `SANDCASTLE_COLAB_PROVISION_CMD`.
- **Tier 3 (Parallel Consumers & Artifact Regeneration — depends on `T2`):**
  - `T3A` (`platodoom/session.py`): Add `_is_bound_daemon_alive`, refactor `_poll_inflight_model_switch` (zero `deadline`, stage progress, rotation lookup, daemon/unreachable fail-fast), remove all three `120.0 + weights_gb * 5.0` formulas and `switch_timeout_sec` cutoffs across `switch_model`, `configure_stack`, and `configure_multi_model_agents`, fix missing `bearer_token=next_bearer_token` at `L4923`/`L4928`.
  - `T3B` (`platodoom/swarm.py`): Support `timeout=None` in `_open_swarm_http_request` and upgrade `POST /v1/internal/load-stack` to `"async": True` + `_poll_remote_switch_status`.
  - `T3C` (`platodoom/standby.py`): Change `provision_standby_small_instance(..., timeout_sec: Optional[float] = None)`.
  - `T3D` (`notebooks/serve_sandcastle_vllm.ipynb`): Regenerate cleanly via `render_checked_in_serve_notebook_bytes()`.
- **Tier 4 (Parallel Test Updates & New FS-029 Guardrails — depends on `T1C` + `T3`):**
  - `T4A`: Update `test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `test_qwen4_catalog_and_colab_serving.py`, `test_fs015_local_control_plane.py`, and `test_fs015_colab_dual_engine.py`.
  - `T4B`: Author `tests/test_fs029_native_engine_lifecycle_no_timers.py` with static, real-subprocess, and real-loopback HTTP tests.
- **Tier 5 (Sequential Verification & Hygiene Gate — depends on `T4`):**
  - Execute `/opt/anaconda3/bin/python -m pytest -v` on `tests/test_fs029_native_engine_lifecycle_no_timers.py` plus ALL affected serving/session/vision/bundle suites:
    - `tests/test_fs015_colab_dual_engine.py`
    - `tests/test_fs015_local_control_plane.py`
    - `tests/test_fs016_esc_warm_reentry_mcp.py`
    - `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`
    - `tests/test_fs024_terminal_ux_and_routing.py`
    - `tests/test_fs025_multimodal_vision.py`
    - `tests/test_qwen4_catalog_and_colab_serving.py`
    - `tests/test_qwen4_cli_session_vision.py`
    - `tests/test_rsi_omp_and_caps_cleanup.py`
    - `tests/test_omp_harness_rpc_cutover.py`
  - Verify `git diff --name-only` touches ZERO out-of-scope files (`platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `.sandcastle/*`), leaves ZERO mutations to live `~/.platodoom/sessions/`, `~/.rsi/`, `/opt/homebrew/share/platodoom/runtime`, or `/Users/diesel/desktop/mycastle`, and leaves ZERO background child processes running.

---

## 5. Objectively Measurable `{correct required outputs}` & `{sufficient}` Criteria

Stage 3 implementation is **`{sufficient}`** if and only if ALL of the following are empirically demonstrated:
1. **Zero Hardcoded Kill Clocks (`{correctness}`):** Static regex & signature audits prove `0` remaining boot deadlines (`300.0`/`600.0`/`900.0`), `0` Qwen4 boot-timer overrides, `0` `PLATODOOM_BOOT_STALL_TIMEOUT_SEC` / `stall_timeout_sec` hooks in `colab_server.py` or `serve_sandcastle_vllm.ipynb`, `0` Cell 4/Cell 6 fatal warmup/chat timers (`240.0`/`360.0`/`180`/`300`/`90.0`), `0` `120.0 + weights_gb * 5.0` formulas, `0` proxy `300.0`/`600.0` read timeouts (both Port-8000 and `LocalVisionTransportProxy`), `0` `inference_timeout_sec=15.0`/`60.0` cutoffs, `0` `timeout=300` on `SANDCASTLE_COLAB_PROVISION_CMD`, and `0` `420.0s` default cutoff in `standby.py`.
2. **Real Subprocess & Loopback Behavioral Proofs (`{correctness}` & `{functionality}`):**
   - Real quiet/slow child startup completes via `/health` (`HTTP 200`) with `0` synthetic timeout errors.
   - Real crashing child process fails fast in `<= 10.0s` (target `<= 2.0s`) with verbatim stderr diagnostic and `0` orphan processes.
   - Real loopback async `/v1/internal/switch-model` and `/v1/internal/load-stack` progress through `GET /v1/internal/switch-status` to completion without local countdown expiry; real remote `failed` or dead server fails fast deterministically.
   - Real loopback proxy streaming survives delayed prefill without read timeout while `Esc`/client socket close aborts upstream within `<= 0.5s`.
   - Real Cell 6 loopback test proves Cloudflare `HTTP 524` falls back cleanly to `127.0.0.1:8000` without triggering `runtime.unassign()`.
3. **100% Artifact Sync & Zero Regression:**
   - `notebooks/serve_sandcastle_vllm.ipynb` matches `render_checked_in_serve_notebook_bytes()`, parses cleanly across all 6 code cells, matches `export_colab_catalog_payload()`, and contains `0` secrets.
   - `platodoom/bundle.py` and `bin/platodoom.mjs` retain exact 1:1 `RUNTIME_BUNDLE_MANIFEST` parity and materialize cleanly in an isolated temp directory.
   - All existing serving/session/vision/dual-engine/bundle pytest suites + new `tests/test_fs029_native_engine_lifecycle_no_timers.py` pass with `0` failures.
4. **Live Human-Review Handoff Readiness (`functional_specification_029.md` §8.3):**
   - Branch remains cleanly committed for human review and live Google Colab A100/H100 `qwen3.8-27b` Vision-ON (>5 min cold boot) + `llama.cpp` GGUF hybrid end-to-end verification before merging.

