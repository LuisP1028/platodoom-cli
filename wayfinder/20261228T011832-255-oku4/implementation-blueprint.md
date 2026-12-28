# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 1 Run `20261228T011832-255-oku4`)

## FS-044 PART 1 OF 6 Governance, Active Colab Serving & Headless Readiness Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never spoof browser mouse/key events, inject DOM clickers, or bypass Colab quotas/CAPTCHAs (P-01). Preserve FS-029 zero artificial boot/chat kill timers; extend existing modules cleanly without adding unnecessary new `.py` files that churn bundle manifests.
- **STRICT PART 1 SCOPE ONLY (`curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/{cli,repl,session,terminal_ui}.py` & Part 1 pytest suites):**
  - **IN SCOPE (§2, §4.2 #3, §8 rows 1–2, §9 rows 1–3, §10 #1 & #5b):**
    1. **Port-8000 Supervisor Live Activity & Capability Telemetry (`curation/colab_server.py`):**
       - Track real inference activity (`last_inference_activity_at`, `total_inference_requests`) on inference proxy requests and expose `last_inference_activity_at`, `total_inference_requests`, `active_leases` (or active request count), backend liveness (`vLLM` / `llama.cpp`), public tunnel liveness, and truthful live `vision` / `input_modalities` on local `/health` (and `/v1/models`).
       - Ensure `/v1/internal/shutdown` cleanly signals shutdown so Cell 6's foreground supervision loop exits deterministically within `<= 5.0 s`.
    2. **Cell 6 Immediate Readiness Sentinel + Foreground Serving-Supervision Loop (`scripts/provision_colab_serving.py` + `notebooks/serve_sandcastle_vllm.ipynb`):**
       - Immediately after Cell 6 passes `/health`, `/v1/models`, and chat readiness verification, flush a deterministic machine-readable readiness sentinel (`<= 5.0 s`) containing public HTTPS tunnel URL, active model, active engine, GPU tier, context length, and vision status BEFORE entering the supervision loop.
       - Immediately enter a lightweight foreground supervision loop (unless explicitly disabled by an operator flag for single-shot non-persistent verification) polling local loopback `/health` every `20–30 s` (`<= 10 ms` per poll, `0` GPU VRAM overhead).
       - Emit compact rate-limited single-line status heartbeats (`60–120 s` or on state transitions) using strictly bounded Jupyter output (e.g., `IPython.display.clear_output(wait=True)` or bounded rolling display lines) so browser tab RAM stays flat over `8+` hours.
       - Guarantee clean deterministic exit within `<= 5.0 s` under all 4 exit conditions: (a) operator `KeyboardInterrupt` / Stop Cell (no misleading crash traceback), (b) remote authenticated `/v1/internal/shutdown` / `/unassign`, (c) permanent backend death / consecutive loopback `/health` failures beyond bounded liveness threshold (logging exact backend tail diagnostic), and (d) optional operator-configured max idle-traffic duration exceeded with strictly zero requests and zero active leases (logging clean idle-timeout reason and invoking clean runtime unassignment).
       - Deterministically regenerate `notebooks/serve_sandcastle_vllm.ipynb` from the live Cell 1..6 generators so static and headless notebooks stay 100% parity-locked.
    3. **Non-Blocking Headless Selenium Readiness, Terminal Fault Classification & `vLLM` Auto-Context Setup (`scripts/provision_colab_serving.py` + `curation/colab_server.py`):**
       - Ensure headless Selenium provisioning detects `Online` readiness within `<= 5.0 s` from Cell 6's readiness sentinel / live tunnel `/health` WITHOUT blocking on Cell 6's execution spinner completing.
       - Emit clear, structured terminal cold-boot error classification (e.g., typed error / reason code markers) for account-level session quota exhaustion (`"Too many sessions"` / `"Terminate an existing session to continue"`), incompatible `vLLM` auto-context binary (`--max-model-len auto / -1`), and expired interactive authentication so Part 3's circuit breaker can trip immediately.
       - Verify standard `vLLM` binary native auto-context capability (`--max-model-len auto / -1`) at runtime setup/install time (aligning to a compatible build or natively supported engine) rather than booting weights and crashing repetitively in Cell 4.
    4. **Manual Launch Operator Guidance (`platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/terminal_ui.py`):**
       - Concisely remind Colab Pro+ operators during Manual Launch handoff to leave Cell 6 running (and optionally enable Colab's native **Background execution** in Runtime settings) so Google Colab keeps the GPU alive during long unattended AFK runs.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/afk/`, `platodoom/rsi/`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{2,3,4,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part1_colab_active_serving.py` with real local loopback HTTP servers verifying: Cell-6 readiness sentinel flush (`<= 5s`) prior to entering supervision loop, bounded DOM output behavior over repeated ticks, clean `<= 5s` exit on `KeyboardInterrupt`, `/v1/internal/shutdown`, permanent backend death, and optional idle-traffic ceiling, supervisor `/health` `last_inference_activity_at` + `total_inference_requests` updates on real requests, headless readiness transition without waiting for Cell 6 spinner completion, terminal cold-boot error classification (`"Too many sessions"`, incompatible `vLLM`, auth expiry), `vLLM` auto-context setup verification, canonical `serve_sandcastle_vllm.ipynb` parity, and Manual Launch operator guidance — plus keep `tests/test_fs029_native_engine_lifecycle_no_timers.py`, `tests/test_fs032_part1_manual_colab_launch.py`, `tests/test_fs032_part2_engine_native_sizing.py`, and `tests/test_qwen4_catalog_and_colab_serving.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T011832-255-oku4/refined-specification.md`, `wayfinder/20261228T011832-255-oku4/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T011832-255-oku4/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-044 Part 1 of 6

**Document ID:** `architecture-and-dag-fs044-part1`  
**Run ID:** `20261228T011832-255-oku4`  
**Branch:** `agent/architecture-planner-20261228T011832-255-oku4`  
**Planner Role:** `architecture-planner` (sole Stage 2 planner; zero application code written)  
**Downstream Stage 3 Owner:** `architecture-implementer` (single worktree, zero parallel merge collisions)  
**Authoritative Vocabulary:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Python Verification Interpreter:** `/opt/anaconda3/bin/python3`

---

## 0. Scope Boundary, First-Principles Physics & Non-Negotiable Invariants

### 0.1 Exact File Ownership (Zero Manifest Churn)
All Part 1 production edits live strictly inside **existing** files already tracked in `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` (183 entries) and `bin/platodoom.mjs`, introducing **zero** new runtime `.py` files:

| File | Action | Primary Ownership in Part 1 |
|---|---|---|
| `curation/colab_server.py` | **Modify** | Live inference activity telemetry (`last_inference_activity_at`, `total_inference_requests`, `idle_inference_seconds`), `input_modalities`, `backend_alive`, `tunnel_alive`/`tunnel_url`/`tunnel_provider`, clean `shutdown_requested`/`shutting_down` state on `GET /health` & `POST /v1/internal/shutdown`, setup-time standard `vLLM` auto-context capability probe & sentinel hardening (`_is_standard_vllm_venv_sentinel_ready`, `_ensure_target_vllm_venv_installed`, `_verify_standard_vllm_auto_context_or_raise`, `extract_vllm_root_cause_diagnostic`, `_cell4_fatal_unassign`). |
| `scripts/provision_colab_serving.py` | **Modify** | `P-01` removal of `MouseEvent` spoofing in `COLAB_KEEPALIVE_PING_JS`; live session-limit regex expansion in `COLAB_DOM_INSPECT_JS`; Cell-6-aware `COLAB_RERUN_CELL5_JS`; Cell 1 optional `error_code` on `_colab_fail_and_unassign`; Cell 2 setup-time standard `vLLM` `--max-model-len auto/-1` probe + `auto`-mode `llama.cpp` alignment / fail-fast unassign; Cell 5 tunnel state registration on `_engine`; Cell 6 immediate `PLATODOOM_COLAB_READY_JSON` sentinel + foreground serving-monitor loop with `O(1)` DOM output & 4 deterministic `<= 5.0 s` exits; `parse_readiness_sentinel`; `ColabColdBootError` + `classify_colab_cold_boot_error`; non-blocking Phase A readiness & Phase B inference-activity tracking; structured offline error persistence in `mark_endpoint_offline`, `wait_for_directory_daemon_endpoint`, `ensure_colab_serving_endpoint`, and `main()`. |
| `notebooks/serve_sandcastle_vllm.ipynb` | **Regenerate** | Deterministic 100% byte-identical regeneration via `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`. |
| `platodoom/repl.py` | **Modify** | Concise Colab Pro+ Manual Launch operator guidance in `run_manual_colab_launch_flow` (leave Cell 6 running + optional **Background execution** in Colab Runtime settings) and aligned `PROVISIONING_STAGE_LABELS[6]`. |
| `platodoom/cli.py` | **Modify** | Concise aligned wording in non-interactive `manual_colab_requires_endpoint` guidance message. |
| `platodoom/session.py` | **Modify** | Preserve authoritative `input_modalities` alongside `vision` in `connect_manual_endpoint` registry metadata and return payload. |
| `platodoom/terminal_ui.py` | **No Edit (Verified)** | Contains only low-level `RawTerminalGuard` / `InteractiveLineEditor` PTY primitives; zero Manual Launch copy lives here. |
| `curation/api_client.py` | **No Edit (Verified)** | `probe_colab_health()` already preserves all `/health` keys via `out = dict(payload)`, and `probe_colab_qwen_endpoint()` already returns raw `health` and `model_details` (`vision`, `input_modalities`). Keeping `api_client.py` untouched avoids cross-part merge collisions with Part 4. |
| `tests/test_fs044_part1_colab_active_serving.py` | **Create** | Comprehensive live-loopback & real-subprocess Part 1 verification suite covering every `{correct required outputs}` acceptance criterion. |

**Strictly Out of Scope (DO NOT TOUCH):** `platodoom/afk/`, `platodoom/rsi/`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `platodoom/catalog.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `/Users/diesel/desktop/mycastle`.

### 0.2 First-Principles Physical, Latency & Memory Model
Every design choice below is grounded in physical measurements and platform invariants rather than guesswork:

| Constraint / Failure Vector | Physical / Platform Reality | Architectural Solution & Bound |
|---|---|---|
| **Colab Idle Reclamation (`ERR-01`)** | Google Colab Pro+ Background Execution (up to 24h) tracks active Jupyter cell execution, NOT background OS sockets. Returning from Cell 6 immediately puts the kernel into `idle`, triggering VM reclamation during active AFK inference. | Cell 6 enters a genuine foreground Python supervision loop (`25.0 s` default tick, `20–30 s` budget) keeping the kernel legitimately active with **zero** synthetic mouse/key DOM spoofing (`P-01`). |
| **Cell-6 Readiness Handoff (`P-03`, `§8` row 1)** | If Selenium waits for Cell 6's spinner (`completedCount >= 6` / `kernelState == "idle"`), an infinite monitor loop hangs startup forever. | Cell 6 flushes `PLATODOOM_COLAB_READY_JSON:{...}` (`< 1 ms` after `_probe_base_once()`, `<< 5.0 s` budget) **before** entering the monitor loop. Phase A transitions to `Online` immediately upon sentinel/tunnel verification while `activeIdx == 5`, `completedCount == 5`, `kernelState == "busy"`. |
| **8–24 Hour Browser Tab Memory (`§8` row 2)** | Printing status lines every 25s for 24h appends `3,456` DOM nodes to Jupyter output; naively calling `clear_output(wait=True)` **destroys** the earlier `PLATODOOM_COLAB_READY_JSON` sentinel in cell stdout! | Use IPython `DisplayHandle` (`display(Pretty(line), display_id=True)` once, then `handle.update(...)` every `60–120 s` or on state transitions): strictly **`O(1)` DOM nodes** forever while **100% preserving** `PLATODOOM_COLAB_READY_JSON` in stream stdout. Plain non-IPython fallback caps emitted heartbeat lines at `PLATODOOM_CELL6_MAX_OUTPUT_LINES` (default `24`). |
| **Loopback Poll Overhead (`§8` row 2)** | Local loopback `GET http://127.0.0.1:8000/health` incurs zero TLS, zero GPU kernel launches, zero KV cache touches: `~1–3 ms` per `25 s` tick (`< 0.02%` CPU, `0 B` GPU VRAM). | Poll strictly `http://127.0.0.1:8000/health` (or `PLATODOOM_CELL6_LOOPBACK_URL`) with `timeout=5.0` every `25.0 s`. |
| **Deterministic `<= 5.0 s` Exit Latency (`§2.1 #3`)** | Naive `time.sleep(25.0)` delays reaction to `/v1/internal/shutdown` by up to `25 s`, breaching the `<= 5.0 s` exit budget; `_evict_loaded_model` inside `engine.close()` can also take up to `2.5 s`. | (1) `engine.close()` sets `_shutdown_requested = True`, `_shutdown_reason`, and `_shutdown_event.set()` **before** `_evict_loaded_model()`. (2) Cell 6 sleeps in `0.5 s` interruptible slices via `_engine._shutdown_event.wait(timeout=step)`. Result: `< 50 ms` wakeup on remote `/v1/internal/shutdown` and `< 500 ms` exit on `KeyboardInterrupt` (`<< 5.0 s` budget). |
| **Cell 5 Tunnel Recovery Behind Busy Cell 6** | Calling `cell5.run()` while Cell 6 holds the Jupyter kernel queues Cell 5 indefinitely behind Cell 6's loop. | `COLAB_RERUN_CELL5_JS` checks whether Cell 6 is busy; if so, invokes the sanctioned Colab kernel API `k.interrupt()` (clean `KeyboardInterrupt` exit in Cell 6), then runs `cell5.run()` followed by `cell6.run()` to resume active supervision. |
| **Setup-Time `vLLM` Auto-Context Waste (`ERR-05`, `§4.2 #3`)** | Installing an incompatible standard `vLLM` binary in Cell 2 without probing `vllm serve --help` wastes 15–60 GiB of Cell 3 download bandwidth before crashing in Cell 4. | Probe `[vllm_bin, "serve", "--help"]` (`~0.5–2 s`) inside **both** Cell 2 and `_ensure_target_vllm_venv_installed` **before** `download-kernels` and **before** Cell 3 weight staging. In `engine_preference == "auto"` with a fitting catalog GGUF, cleanly align to CUDA `llama.cpp` inside Cell 2; otherwise fail fast with `unsupported_vllm_auto_context` -> terminal `COLAB_VLLM_INCOMPATIBLE`. |

### 0.3 Preserved Legacy & Regression Test Invariants (Mandatory Guardrails)
1. **FS-029 Zero-Timer Static Audit (`tests/test_fs029_native_engine_lifecycle_no_timers.py:83`):**
   - NEVER introduce any of these identifiers into `curation/colab_server.py`, `scripts/provision_colab_serving.py`, or `notebooks/serve_sandcastle_vllm.ipynb`: `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, `health_timeout_sec`, `_warmup_timeout`, `chat_timeout`, `switch_timeout_sec`, `eff_health_timeout`, `stall_timeout_sec`, `timeout_sec: float = 420.0`.
   - Cell 6 idle ceiling (`PLATODOOM_CELL6_MAX_IDLE_SEC`) MUST default to `0` (disabled) so zero premature 5–15 min kill timers exist by default.
2. **FS-029 Standalone Cell-6 `exec()` Test (`tests/test_fs029_native_engine_lifecycle_no_timers.py:881`):**
   - Executes `_build_cell6_verification_code("")` outside Google Colab (`google.colab` absent, no `COLAB_*` env, no `_engine`/`http_srv` in `ns`, no `PLATODOOM_CELL6_KEEPALIVE_LOOP` env) with a 2-arg `_colab_fail_and_unassign = lambda stage, reason: ...` and expects `exec()` to return cleanly!
   - Therefore: (a) Cell 6 enters the monitor loop automatically inside Colab OR when `_engine`/`http_srv` is present in `globals()` OR when `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` is set (and skips it when `PLATODOOM_CELL6_SINGLE_SHOT=1` or `PLATODOOM_CELL6_KEEPALIVE_LOOP=0`, or when running standalone outside Colab with no in-kernel server); (b) every caller of `_colab_fail_and_unassign` MUST invoke it compatibly with both 2-arg mocks and 3-arg `(stage, reason, error_code=...)`.
3. **FS-032 Part 2 Runtime Pin Parity (`tests/test_fs032_part2_engine_native_sizing.py:262–264`, `tests/test_qwen4_catalog_and_colab_serving.py:538`):**
   - Keep `VLLM_STANDARD_RUNTIME["vllm_spec"] == cs.DEFAULT_VLLM_SPEC == pcs.DEFAULT_VLLM_SPEC == "vllm==0.35.0"`.
   - Keep `notebooks/serve_sandcastle_vllm.ipynb` 100% byte-identical to `render_checked_in_serve_notebook_bytes()`, all 6 code cells valid via `ast.parse()`, and zero secrets embedded.
   - Keep `RUNTIME_BUNDLE_MANIFEST` at exact 183-file parity between `platodoom/bundle.py` and `bin/platodoom.mjs`.
4. **Shared JS Constant Names & Return Shapes (`platodoom/films_colab.py` + 4 test suites):**
   - Preserve exact constant names `COLAB_DOM_INSPECT_JS`, `COLAB_KEEPALIVE_PING_JS`, `COLAB_RERUN_CELL5_JS`, `COLAB_DISCONNECT_RUNTIME_JS` and all existing returned keys (`kernelState`, `activeIdx`, `completedCount`, `cellErrors`, `dialogErrors`, `outageBanners`, `sessionLimitDialogs`, `combinedOutput`, `url`).

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 High-Level Component & Control-Plane Architecture

```mermaid
flowchart TD
    subgraph Local["Local Host (platodoom-cli)"]
        CLI["platodoom/cli.py & repl.py<br/>(Manual Launch Handoff + Cell-6 Pro+ Tip)"]
        SESS["platodoom/session.py<br/>(connect_manual_endpoint + shutdown)"]
        PROV["scripts/provision_colab_serving.py<br/>(Notebook Builders + Headless Selenium<br/>+ ColabColdBootError Classifier)"]
        REG[("Endpoint Registry JSON<br/>.sandcastle/colab_qwen_endpoint.json<br/>~/.platodoom/sessions/&lt;slug&gt;/endpoint.json")]
        NB[("Canonical Notebook<br/>notebooks/serve_sandcastle_vllm.ipynb")]
    end

    subgraph Colab["Google Colab Runtime (Single IPython Kernel)"]
        C1["Cell 1: Catalog SSOT +<br/>_colab_fail_and_unassign(stage, reason, error_code)"]
        C2["Cell 2: Hardware Router +<br/>Setup-Time vLLM Auto-Context Probe<br/>(vllm -&gt; llama.cpp align OR fail-fast)"]
        C3["Cell 3: Single-Format Weight Staging"]
        C4["Cell 4: Port-8000 Supervisor<br/>(BatchedQwen35ServingEngine + HTTP Server)"]
        ENG["Child Engine Process Group<br/>(vllm serve / llama-server)"]
        C5["Cell 5: Public HTTPS Tunnel<br/>(ngrok / cloudflared) +<br/>_engine.set_tunnel_state()"]
        C6["Cell 6: Readiness Probe -&gt;<br/>Flush PLATODOOM_COLAB_READY_JSON -&gt;<br/>Foreground Supervision Loop (25s)"]
    end

    CLI -->|"prepare_manual_colab_notebook()"| PROV
    PROV -->|"render_checked_in_serve_notebook_bytes()"| NB
    C1 --> C2 --> C3 --> C4 --> C5 --> C6
    C4 <-->|"Loopback :8001+"| ENG
    C5 -.->|"set_tunnel_state(probe_fn)"| C4
    C6 <-->|"Loopback GET /health (&lt;= 10ms)<br/>+ _engine._shutdown_event.wait(0.5s)"| C4
    PROV -->|"Phase A: DOM Inspect (PLATODOOM_COLAB_READY_JSON)<br/>+ Live Tunnel Probe (non-blocking on Cell 6)"| C6
    PROV -->|"Phase B: Read-Only COLAB_KEEPALIVE_PING_JS (no MouseEvent)<br/>+ Live /health inference activity"| C4
    PROV -->|"Structured error_code + terminal_cold_boot"| REG
    SESS -->|"GET /health + /v1/models (vision + input_modalities)<br/>POST /v1/internal/shutdown"| C4
    SESS --> REG
```

### 1.2 End-to-End Lifecycle Dataflows

#### Flow A — Setup-Time Standard `vLLM` Auto-Context Verification & Alignment (Cell 2 & Cell 4)
1. Cell 2 measures physical GPU VRAM, compute capability (`sm_XX`), host RAM (`/proc/meminfo`), and free disk, and executes the zero-math Dual-Engine Router (`vllm` vs `llama.cpp` vs `tpu`/`diffusion`).
2. When `ACTIVE_ENGINE == "vllm"` and `not ACTIVE_ARTIFACT.get("is_qwen4")`:
   - Determine `need_auto_ctx = not (PLATODOOM_MAX_MODEL_LEN is positive int)`.
   - Check `/opt/vllm-venv/.platodoom_vllm_ready.json` for BOTH `vllm_spec == expected_spec` AND (when `need_auto_ctx`) `supports_max_model_len_auto is True` AND `max_model_len_auto_token in ("auto", "-1")`.
   - On cache miss, install `vllm_spec` + runtime packages, then immediately run `[vllm_bin, "serve", "--help"]` (`_c2_probe_vllm_auto_context`) **before** `download-kernels` and **before** Cell 3 downloads model weights.
   - If `need_auto_ctx` and `not supports_auto`:
     - If `PLATODOOM_VLLM_AUTO_CONTEXT_UPGRADE_SPEC` (or catalog `auto_context_upgrade_spec`) is configured, install it and re-probe once.
     - If still unsupported:
       - **Case 1 (`engine_preference == "auto"` and no explicit vLLM precision pin and `_select_gguf()` returns a fitting catalog GGUF):** Switch `ACTIVE_ENGINE = "llama.cpp"`, update `SELECTED_MODEL_PRECISION`, `MEMORY_PLACEMENT`, `ACTIVE_ARTIFACT`, and env vars `PLATODOOM_ACTIVE_ENGINE` / `PLATODOOM_ACTIVE_ARTIFACT_JSON`, and fall directly into Cell 2's CUDA `llama.cpp` installation block (`if ACTIVE_ENGINE == 'llama.cpp':`). Zero safetensors downloaded; Cell 3 stages the GGUF cleanly.
       - **Case 2 (explicit `engine_preference == "vllm"` or explicit vLLM precision pin or no fitting GGUF):** Remove any stale `.platodoom_vllm_ready.json`, call `_c2_fail("unsupported_vllm_auto_context: ...", error_code="unsupported_vllm_auto_context")` -> flushes `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{"stage":"cell2","reason":"unsupported_vllm_auto_context: ...","error_code":"unsupported_vllm_auto_context","unassign_invoked":true}` and unassigns the Colab VM immediately with **0 bytes** downloaded in Cell 3.
3. Identical defense-in-depth runs inside `curation/colab_server.py::_ensure_target_vllm_venv_installed(is_qwen4=False)` during Cell 4 hot-swaps or direct supervisor startup, raising `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")` before `download-kernels` or `vllm serve` spawn.

#### Flow B — Active Serving Supervision & Deterministic Shutdown (Cell 4 → Cell 5 → Cell 6)

```mermaid
stateDiagram-v2
    [*] --> Cell6_Probe: "Cell 5 prints SANDCASTLE_COLAB_ENDPOINT_JSON"
    Cell6_Probe --> Cell6_Fatal: "Probe failed (non-DNS / HTTP 500 / 401)"
    Cell6_Fatal --> [*]: "_colab_fail_and_unassign('cell6', reason)"

    Cell6_Probe --> Flush_Sentinel: "/health + /v1/models + chat (+vision) OK"
    Flush_Sentinel --> SingleShot_Exit: "Single-shot flag OR non-Colab standalone"
    SingleShot_Exit --> [*]: "Return cleanly (sentinel flushed <= 5s)"

    Flush_Sentinel --> Supervising: "Colab OR in-kernel _engine OR KEEPALIVE_LOOP=1"

    Supervising --> Supervising: "Tick every 25s: loopback GET /health (<= 10ms)<br/>O(1) DisplayHandle update every 90s or state change"
    Supervising --> Exit_Interrupt: "KeyboardInterrupt / Colab Stop Cell (<= 0.5s)"
    Supervising --> Exit_Shutdown: "_engine._shutdown_event OR /health shutdown_requested (<= 0.5s)"
    Supervising --> Exit_BackendDead: "/health status=='crashed' OR >= 3 consecutive failures"
    Supervising --> Exit_IdleCeiling: "MAX_IDLE_SEC > 0 AND inflight==0 AND leases==0 AND idle >= ceiling"

    Exit_Interrupt --> [*]: "Clean message, 0 traceback, 0 unassign"
    Exit_Shutdown --> [*]: "Clean message, 0 crash log"
    Exit_BackendDead --> [*]: "Log backend diagnostic tail + unassign (if automated)"
    Exit_IdleCeiling --> [*]: "Log idle reason + engine.close() + runtime.unassign()"
```

#### Flow C — Non-Blocking Headless Provisioning & Terminal Cold-Boot Classification
1. `run_headless_colab_session()` launches isolated headless Chrome, runs `COLAB_RUN_ALL_JS`, and enters Phase A (`2.5 s` poll loop executing `COLAB_DOM_INSPECT_JS`).
2. **Fail-Fast Precedence in Phase A (Strict Order):**
   - **(0) Auth redirect (`accounts.google.com`)** -> classify `COLAB_AUTH_EXPIRED` (`terminal_cold_boot=True`) -> persist via `mark_endpoint_offline(...)` -> raise `ColabColdBootError`.
   - **(1) `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` (BEFORE `dialogErrors`)** -> classify via `classify_colab_cold_boot_error(..., fatal_unassign=fatal_unassign)` (detects `COLAB_VLLM_INCOMPATIBLE` when `unsupported_vllm_auto_context`, else `COLAB_CELL_ERROR`) -> persist -> raise `ColabColdBootError`.
   - **(2) `dialogErrors` / `sessionLimitDialogs` / `outageBanners`** -> classify via `classify_colab_cold_boot_error(..., dialog_errors=dialog_errors, session_limit_dialogs=session_limit_dialogs)` (matches `"Too many sessions"`, `"Too many active sessions"`, `"Terminate an existing session to continue"`, `"Manage sessions"`, `"out of compute units"`, `"usage limit"` -> `COLAB_SESSION_LIMIT`, `terminal_cold_boot=True`) -> persist -> raise `ColabColdBootError`.
   - **(3) `cellErrors`** -> disconnect runtime -> classify -> persist -> raise `ColabColdBootError`.
3. **Non-Blocking Readiness Discovery in Phase A:**
   - **(A) Primary:** `ready_sentinel = parse_readiness_sentinel(combined_out)` extracts `PLATODOOM_COLAB_READY_JSON:{...}`. Using `ready_sentinel["endpoint_url"]` (or fallback from `SANDCASTLE_COLAB_ENDPOINT_JSON`), probe via `probe_colab_qwen_endpoint(..., verify_inference=verify_inference, fetch_health=True)`. On `online == True`, register endpoint immediately (carrying live `vision`, `input_modalities`, `active_context_length`, `engine`, `gpu_tier`, `cell6_ready_sentinel=True`) and **break immediately to Phase B** — NEVER waiting for `completedCount >= 6` or `kernelState == "idle"`.
   - **(B) Secondary (Backward Compat):** Existing `SANDCASTLE_COLAB_ENDPOINT_JSON` + GCS + local registry discovery paths remain intact and also break to Phase B without waiting for Cell 6 to finish.
   - **(C) Auth-Mismatch Guard Fix:** Replace `completed_count >= 6 and "idle" in kernel_state.lower()` with `completed_count >= 5 or active_idx >= 5 or ready_sentinel is not None` so real HTTP 401 token mismatches fail fast in 3 ticks even while Cell 6 stays `busy`.
4. **Phase B Keep-Alive Loop (`15.0 s` tick):**
   - Executes **pure read-only** `COLAB_KEEPALIVE_PING_JS` (zero `MouseEvent` dispatch) + `COLAB_DOM_INSPECT_JS`.
   - Renews sliding `last_activity_ts` from active leases, `inflight_requests`, `total_inference_requests` (fallback `total_requests_served`), and `last_inference_activity_at` (fallback `last_activity_epoch`).
   - On `>= 3` consecutive non-busy tunnel probe failures with a live kernel, executes Cell-6-aware `COLAB_RERUN_CELL5_JS` (which interrupts Cell 6 cleanly if busy, runs Cell 5 to rotate tunnel, and queues Cell 6 to resume supervision).

---

## 2. Discrete Modules, Exact Function Responsibilities & Data Schemas

### 2.1 Module 1: `curation/colab_server.py` (Port-8000 Supervisor Core & Setup Verification)
All edits inside `# === BEGIN_COLAB_SUPERVISOR_CORE ===` .. `# === END_COLAB_SUPERVISOR_CORE ===` and `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` automatically single-source into Colab Cell 4 when `notebooks/serve_sandcastle_vllm.ipynb` is regenerated.

#### A. Standard `vLLM` Auto-Context Capability Verification
1. **`_needs_vllm_auto_context(explicit_max_model_len: Optional[int] = None) -> bool`** *(New private helper)*
   - **Responsibility:** Returns `False` iff `explicit_max_model_len` is a positive int OR `os.environ.get("PLATODOOM_MAX_MODEL_LEN")` parses to a positive int; otherwise returns `True`.
2. **`_is_standard_vllm_venv_sentinel_ready(venv_dir: Path | str = DEFAULT_VLLM_VENV_DIR, *, vllm_spec: Optional[str] = None, require_auto_context: Optional[bool] = None) -> bool`** *(Modify existing L2508)*
   - **Inputs:** `venv_dir`, optional `vllm_spec` (defaults to `DEFAULT_VLLM_SPEC = "vllm==0.35.0"`), optional `require_auto_context` (defaults to `_needs_vllm_auto_context()`).
   - **Output:** `bool`. Returns `True` iff `bin/vllm`, `bin/python`, and `.platodoom_vllm_ready.json` exist, `vllm_spec == expected_spec`, AND (when `require_auto_context` is `True`) `sdata.get("supports_max_model_len_auto") is True` and `sdata.get("max_model_len_auto_token") in ("auto", "-1")`.
3. **`_verify_standard_vllm_auto_context_or_raise(vllm_bin: str, *, explicit_max_model_len: Optional[int] = None, vllm_spec: Optional[str] = None) -> Dict[str, Any]`** *(New private helper)*
   - **Inputs:** `vllm_bin`, optional `explicit_max_model_len`, optional `vllm_spec`.
   - **Behavior:** Probes `_detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)`. If `_needs_vllm_auto_context(explicit_max_model_len)` is `True` and `not caps.get("supports_max_model_len_auto")`, raises `VLLMStartupError(msg, error_code="unsupported_vllm_auto_context", http_status=500, engine="vllm")`.
   - **Output:** Verified capabilities dict (`probed`, `supports_max_model_len_auto`, `max_model_len_auto_token`, `probe_error`).
4. **`_ensure_target_vllm_venv_installed(*, is_qwen4: bool, require_auto_context: Optional[bool] = None) -> str`** *(Modify existing L2554; standard branch L2656–2696)*
   - **Behavior (Standard Branch):**
     1. Compute `eff_req_auto = _needs_vllm_auto_context() if require_auto_context is None else bool(require_auto_context)`.
     2. Short-circuit if `_is_standard_vllm_venv_sentinel_ready(venv_dir, vllm_spec=std_vllm_spec, require_auto_context=eff_req_auto)`.
     3. Create venv & install `std_vllm_spec` + `std_pkgs` if binary missing or sentinel spec differs.
     4. Probe `caps = _detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)`.
     5. If `eff_req_auto` and not `caps.get("supports_max_model_len_auto")`:
        - Check optional `upgrade_spec = (os.environ.get("PLATODOOM_VLLM_AUTO_CONTEXT_UPGRADE_SPEC") or std_rt.get("auto_context_upgrade_spec") or "").strip()`. If set, install it (with optional `PLATODOOM_VLLM_AUTO_CONTEXT_INDEX_URL`) and re-probe once.
        - If STILL not `caps.get("supports_max_model_len_auto")`: delete stale `.platodoom_vllm_ready.json` if present and raise `VLLMStartupError(..., error_code="unsupported_vllm_auto_context", http_status=500, engine="vllm")` **before** `download-kernels`.
     6. Run `[vllm_bin, "download-kernels"]`.
     7. Write `.platodoom_vllm_ready.json` schema:
        ```json
        {
          "vllm_spec": "vllm==0.35.0",
          "supports_max_model_len_auto": true,
          "max_model_len_auto_token": "auto",
          "probed": true,
          "ts": 1735348712.123
        }
        ```
     8. Invalidate `_VENV_FST_CACHE` / `_VLLM_CAPABILITIES_CACHE` for `vllm_bin` and return `vllm_bin`.
5. **`extract_vllm_root_cause_diagnostic(log_text: str, max_chars: int = 6000, *, is_timeout: bool = False) -> Dict[str, Any]`** *(Modify existing L3906)*
   - **Enhancement:** Before generic `invalid_patterns`, detect `unsupported_vllm_auto_context`, `"does not support native automatic context-length sizing"`, or `--max-model-len` rejecting `auto`/`-1` (`invalid int value: 'auto'`, `unrecognized`, `not support`) and return `{"is_oom": False, "error_code": "unsupported_vllm_auto_context", "http_status": 500, ...}`.

#### B. Supervisor Activity, Tunnel & Clean Shutdown Telemetry
6. **`BatchedQwen35ServingEngine`** *(Modify existing L5985)*
   - **New Attributes in `__init__`:**
     - `self._server_started_at: float = time.time()`
     - `self._total_inference_requests: int = 0`
     - `self._last_inference_activity_at: Optional[float] = None`
     - `self._shutdown_reason: Optional[str] = None`
     - `self._tunnel_url: Optional[str] = None`
     - `self._tunnel_provider: Optional[str] = None`
     - `self._tunnel_probe_fn: Optional[Callable[[], bool]] = None`
   - **Modified `_record_request_served(self, count: int = 1)` (L6115):**
     - Under `_metrics_lock`: increments BOTH `_total_requests_served` and `_total_inference_requests`, updates BOTH `_last_activity_epoch` and `_last_inference_activity_at` to `now`.
   - **Modified `_track_inflight_request(self)` (L6122):**
     - Under `_metrics_lock` on enter & exit: updates `_inflight_requests`, `_last_activity_epoch`, AND `_last_inference_activity_at`.
   - **Preserved `_bind_engine_process_slot(self, ...)` (L6222):**
     - Deliberately does **NOT** modify `_total_inference_requests` or `_last_inference_activity_at` (non-inference lifecycle event).
   - **New `set_tunnel_state(self, *, public_url: Optional[str] = None, provider: Optional[str] = None, probe_fn: Optional[Callable[[], bool]] = None) -> None`:**
     - Stores tunnel metadata and non-blocking `O(1)` liveness probe callback under `_metrics_lock`.
   - **New `get_tunnel_status(self) -> Dict[str, Any]`:**
     - Returns `{"tunnel_url": Optional[str], "tunnel_provider": Optional[str], "tunnel_alive": Optional[bool]}`. Executes `probe_fn()` safely (catching exceptions -> `False`; returning `None` if no tunnel registered).
   - **Modified `close(self, reason: Optional[str] = None) -> None` (L6299):**
     - Sets `self._shutdown_requested = True`, sets `self._shutdown_reason = str(reason)` if provided, calls `self._shutdown_event.set()` **FIRST** (immediate `< 1 ms` Cell 6 wakeup), then calls `self._evict_loaded_model(verify_vram_reclaimed=False, terminate_timeout_sec=2.5)`.
7. **`_invoke_colab_runtime_unassign(reason: str = "shutdown", *, stage: Optional[str] = None, emit_fatal: bool = False, error_code: Optional[str] = None) -> bool`** *(Modify existing L7533)*
   - Includes `"error_code": str(error_code)` inside `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` when `emit_fatal=True` and `error_code` is non-empty.
8. **`build_openai_request_handler(...)` (`GET /health` L7774 & `POST /v1/internal/shutdown` L7919)** *(Modify existing)*
   - **`GET /health` Response Schema Additions (100% additive; zero legacy keys removed):**
     ```json
     {
       "status": "ok | switching | shutting_down | crashed | unloaded",
       "loaded": true,
       "backend_alive": true,
       "vision": false,
       "input_modalities": ["text"],
       "total_requests_served": 12,
       "total_inference_requests": 12,
       "inflight_requests": 0,
       "active_request_count": 0,
       "active_lease_count": 0,
       "last_activity_epoch": 1735348800.12,
       "last_inference_activity_at": 1735348800.12,
       "idle_seconds": 4.21,
       "idle_inference_seconds": 4.21,
       "server_started_at": 1735348700.00,
       "tunnel_alive": true,
       "tunnel_url": "https://example.trycloudflare.com",
       "tunnel_provider": "cloudflared",
       "shutdown_requested": false,
       "shutdown_reason": null
     }
     ```
   - **Shutdown Precedence on `GET /health`:** If `getattr(engine, "_shutdown_requested", False)` is `True`, return HTTP `503` with `status="shutting_down"`, `loaded=False`, `backend_alive=False`, `shutdown_requested=True`, `shutdown_reason=<reason>`, `model=None`, `root=None` BEFORE checking `switching`/`unloaded`/`crashed`.
   - **`POST /v1/internal/shutdown`:** Sets `setattr(engine, "_shutdown_reason", reason)` before calling `engine.close()` (preserving compatibility with zero-arg mock `engine.close()`).
9. **`_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` (`_cell4_fatal_unassign`)** *(Modify existing L8141)*
   - Signature: `def _cell4_fatal_unassign(reason: str, *, error_code: Optional[str] = None) -> None:`
   - Invokes `_colab_fail_and_unassign` safely (passing `error_code` only if accepted by signature) and passes `error_code=error_code` to `_invoke_colab_runtime_unassign`.
   - Passes `error_code=_boot_res.get("code")` when `_engine.switch_model(...)` / `_engine.load_model_stack(...)` fails.

---

### 2.2 Module 2: `scripts/provision_colab_serving.py` (Notebook Synthesis, Headless Selenium & Error Classification)

#### A. Policy-Compliant JS & DOM Inspection Constants
1. **`COLAB_KEEPALIVE_PING_JS` (L332):**
   - **DELETE** `document.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX: 120, clientY: 120 }));` (`P-01` hard gate).
   - Retain strictly pure read-only inspection returning `{ kernelState, url: window.location.href }`.
2. **`COLAB_DOM_INSPECT_JS` (L248, regexes L309–316):**
   - Expand `dialogErrors` regex to include `too many sessions|terminate an existing session`.
   - Expand `sessionLimitDialogs` regex to include `too many sessions|terminate an existing session`.
   - Preserve every returned JS key (`kernelState`, `activeIdx`, `completedCount`, `cellErrors`, `dialogErrors`, `outageBanners`, `sessionLimitDialogs`, `combinedOutput`).
3. **`COLAB_RERUN_CELL5_JS` (L340):**
   - If `codeCells[5]` (Cell 6) is currently running/busy and `kernel.interrupt` is callable, call `kernel.interrupt()` cleanly so Cell 6 exits via `KeyboardInterrupt`, then invoke `cell5.run()` and queue `cell6.run()` immediately afterward so active supervision resumes automatically after tunnel rotation.
4. **`COLAB_STAGE_LABELS[6]` (L376) & `get_colab_stage_labels(...)` (L605):**
   - Update Cell 6 label to `"Cell 6/6: Verifying end-to-end readiness & running active serving supervision loop"` (with model alias in `get_colab_stage_labels`).

#### B. Terminal Cold-Boot Error Classification & Exception Hierarchy
5. **Constants:**
   - `COLAB_COLD_BOOT_ERROR_SESSION_LIMIT = "COLAB_SESSION_LIMIT"`
   - `COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE = "COLAB_VLLM_INCOMPATIBLE"`
   - `COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED = "COLAB_AUTH_EXPIRED"`
   - `TERMINAL_COLD_BOOT_ERROR_CODES = frozenset({COLAB_COLD_BOOT_ERROR_SESSION_LIMIT, COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE, COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED})`
6. **`class ColabColdBootError(RuntimeError)`** *(New exception subclassing `RuntimeError`)*
   - **Fields:** `error_code: str`, `terminal_cold_boot: bool`, `reason: str`, `stage: Optional[str]`, `category: str`, `details: Dict[str, Any]`.
   - **Method:** `to_dict() -> Dict[str, Any]` returning structured JSON-serializable metadata (`error_code`, `terminal_cold_boot`, `category`, `stage`, `reason`).
7. **`classify_colab_cold_boot_error(reason: str = "", *, dialog_errors: Optional[Sequence[str]] = None, session_limit_dialogs: Optional[Sequence[str]] = None, fatal_unassign: Optional[Mapping[str, Any]] = None, current_url: Optional[str] = None, explicit_error_code: Optional[str] = None) -> Dict[str, Any]`** *(New pure classifier)*
   - **Output Schema:**
     ```python
     {
         "error_code": str,          # COLAB_SESSION_LIMIT | COLAB_VLLM_INCOMPATIBLE | COLAB_AUTH_EXPIRED | COLAB_RUNTIME_OUTAGE | COLAB_AUTH_MISMATCH | COLAB_CELL_ERROR | COLAB_PROVISIONING_ERROR
         "terminal_cold_boot": bool, # True strictly for TERMINAL_COLD_BOOT_ERROR_CODES
         "category": str,            # session_quota | engine_incompatible | auth_expired | runtime_outage | auth_mismatch | cell_error | transient
         "matched_signal": str,
     }
     ```
   - **Precedence:** (1) `explicit_error_code` if terminal -> (2) `COLAB_VLLM_INCOMPATIBLE` (`unsupported_vllm_auto_context`, `does not support native automatic context-length sizing`, `--max-model-len` + `auto`/`-1` error) -> (3) `COLAB_SESSION_LIMIT` (non-empty `session_limit_dialogs` OR `"too many sessions"`, `"too many active sessions"`, `"terminate an existing session"`, `"terminate other sessions"`, `"manage sessions"`, `"out of compute units"`, `"usage limit"`) -> (4) `COLAB_AUTH_EXPIRED` (`accounts.google.com`, `"requires google sign-in"`, `"google colab authentication is not configured"`, `"invalid_grant"`, `"browser upload did not load notebook cells"`) -> (5) non-terminal (`COLAB_RUNTIME_OUTAGE`, `COLAB_AUTH_MISMATCH`, `COLAB_CELL_ERROR`, `COLAB_PROVISIONING_ERROR`).
8. **`mark_endpoint_offline(..., error_code: Optional[str] = None, terminal_cold_boot: Optional[bool] = None) -> Dict[str, Any]`** *(Modify existing L1931)*
   - Auto-classifies `reason` via `classify_colab_cold_boot_error(reason)` whenever `error_code is None`, persisting `"error_code"` and `"terminal_cold_boot"` in `endpoint.json` / `colab_qwen_endpoint.json`.
   - `update_registry_status` & `register_colab_qwen_endpoint`: clear `"error_code": None, "terminal_cold_boot": False` whenever `status == "Online"`.
9. **`_extract_live_probe_model_metadata(probe, target_model=None) -> Dict[str, Any]`** *(Modify existing L691)*
   - Fallback to `probe["health"]["input_modalities"]` (or derive from `vision` boolean) when `model_details` omits `input_modalities`, ensuring live modality truth always persists into the registry.

#### C. Notebook Cell Builders (Cells 1, 2, 5, 6)
10. **`_build_cell1_setup_code(...)`** *(Modify existing L2545)*
    - Extend `_colab_fail_and_unassign(stage: str, reason: str, error_code: str = "")` to include `"error_code": str(error_code)` in `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` when non-empty (100% backward-compatible with 2-arg callers).
11. **`_build_cell2_hardware_code(...)`** *(Modify existing L3242)*
    - Add `re` to Cell 2's top-level import statement.
    - Add `_c2_fail(reason: str, error_code: str = "")` forwarding `error_code` safely (only if `_colab_fail_and_unassign` accepts 3 args / `error_code`).
    - Add `_c2_probe_vllm_auto_context(vllm_bin_path: str) -> Tuple[bool, Optional[str], Optional[str]]` matching `_detect_vllm_serve_capabilities` regexes exactly.
    - In the standard `vLLM` provisioning block (L3583–3606):
      - Validate cached sentinel's `supports_max_model_len_auto` when no explicit positive `PLATODOOM_MAX_MODEL_LEN` is set.
      - After install, probe `_c2_probe_vllm_auto_context(_v_bin)` **before** `download-kernels`.
      - If unsupported: try optional `PLATODOOM_VLLM_AUTO_CONTEXT_UPGRADE_SPEC` once; if still unsupported:
        - If `_c2_eng_pref == 'auto'` and not `_c2_req_prec` and `_select_gguf()` finds a fitting GGUF: switch `ACTIVE_ENGINE = 'llama.cpp'`, update `ACTIVE_ARTIFACT` & env vars, and flow into `if ACTIVE_ENGINE == 'llama.cpp':` (change `elif` -> `if`) to provision CUDA `llama-server` before Cell 3 runs!
        - Else: unlink stale `_v_sentinel` and call `_c2_fail(f"unsupported_vllm_auto_context: ...", error_code="unsupported_vllm_auto_context")` immediately before Cell 3 downloads weights.
      - On success: run `[_v_bin, 'download-kernels']` and write `.platodoom_vllm_ready.json` with `vllm_spec`, `supports_max_model_len_auto`, `max_model_len_auto_token`, `probed: True`, `ts`.
12. **`_build_cell5_tunnel_code(...)`** *(Modify existing L2771)*
    - Track `_tunnel_provider = "ngrok"` or `"cloudflared"`.
    - Register live tunnel state onto in-kernel `_engine` (if present and `hasattr(_engine, "set_tunnel_state")`) with an `O(1)` non-blocking `probe_fn`:
      - For `cloudflared`: `lambda _p=cf_proc: _p.poll() is None`
      - For `ngrok`: `lambda _u=public_url: any(getattr(t, "public_url", "").rstrip("/") == _u for t in ngrok.get_tunnels())` (guarded with `try/except -> False`)
    - Include `"input_modalities": ["text", "image"] if endpoint_meta["vision"] else ["text"]` in `endpoint_meta` (`SANDCASTLE_COLAB_ENDPOINT_JSON`).
13. **`_build_cell6_verification_code(...)`** *(Modify existing L3002)*
    - **Phase 1 (Verification — unchanged behavior + sentinel flush `<= 5.0 s`):**
      - Keep `_probe_base_once(base)` (including Cloudflare 524 / ngrok 3004 loopback fallback and DNS retry logic).
      - Extract `gpu_tier`, `vision` bool for primary model, `input_modalities`, `active_context_length`, `engine`, `memory_placement`, `endpoint_url`, `public_url`.
      - Determine `_should_run_monitor_loop` per §0.3 Rule 2.
      - Emit & flush `PLATODOOM_COLAB_READY_JSON:{...}` (`flush=True` + `sys.stdout.flush()`) immediately alongside `Headless readiness verified in ...` / `Interactive readiness verified: ...`.
      - Schema of `PLATODOOM_COLAB_READY_JSON`:
        ```json
        {
          "ok": true,
          "endpoint_url": "https://example.trycloudflare.com/v1",
          "public_url": "https://example.trycloudflare.com",
          "verified_base": "https://example.trycloudflare.com/v1",
          "model": "qwen3.8-27b",
          "models": ["qwen3.8-27b"],
          "engine": "llama.cpp",
          "gpu_tier": "L4",
          "active_context_length": 73728,
          "memory_placement": "hybrid_gpu_cpu_offload",
          "vision": false,
          "input_modalities": ["text"],
          "verified_at": "2026-12-28T01:20:00Z",
          "verified_epoch": 1735348800.123,
          "monitor_loop_starting": true
        }
        ```
    - **Phase 2 (Foreground Serving-Supervision Loop when `_should_run_monitor_loop` is `True`):**
      - Env controls (zero FS-029 forbidden identifiers):
        - `PLATODOOM_CELL6_MONITOR_INTERVAL_SEC` (default `25.0`, min `0.05`)
        - `PLATODOOM_CELL6_HEARTBEAT_LOG_INTERVAL_SEC` (default `90.0`, min `0.05`)
        - `PLATODOOM_CELL6_MAX_IDLE_SEC` (default `0.0` = disabled)
        - `PLATODOOM_CELL6_FAILURE_THRESHOLD` (default `3`, min `1`)
        - `PLATODOOM_CELL6_MAX_OUTPUT_LINES` (default `24`, min `1`)
      - Bounded output writer `_emit_monitor_status(line: str, *, force: bool = False)`:
        - If `IPython.display` provides a live `DisplayHandle` (`display({"text/plain": line}, raw=True, display_id=True)` or `Pretty` object with `.update(...)`): create handle ONCE, call `.update(...)` in place (**`O(1)` DOM nodes**, **zero `clear_output()`**, preserving `PLATODOOM_COLAB_READY_JSON`).
        - Else (plain stdout fallback): rate-limited to `>= _heartbeat_log_interval_sec` or state transitions, capped strictly at `<= _max_output_lines` printed status lines (always storing the latest lines in a bounded ring buffer on `cell6_monitor_state`).
      - Interruptible wait `_wait_monitor_interval(duration_sec)`:
        - Iterates in `step = min(0.5, remaining)` slices; checks `_engine._shutdown_requested` and calls `_engine._shutdown_event.wait(timeout=step)` if `_engine` is present in `globals()` (waking in `< 1 ms` on `/v1/internal/shutdown`), else `time.sleep(step)`.
      - Tick logic & 4 deterministic exit paths (`<= 5.0 s`):
        1. `KeyboardInterrupt` -> catch cleanly, set `cell6_monitor_state["exit_reason"] = "keyboard_interrupt"`, print single clean exit line, zero traceback, return cleanly.
        2. Remote shutdown (`_engine._shutdown_requested`, `_shutdown_event.is_set()`, or `/health` `shutdown_requested == True` / `status == "shutting_down"`) -> set `exit_reason = "remote_shutdown"`, print clean exit line with reason, return cleanly.
        3. Permanent backend death (`/health` `status == "crashed"` OR `_consecutive_health_failures >= _failure_threshold`) -> capture exact diagnostic tail (from `/health` `last_error_excerpt` / `crashed_slots` or in-kernel slot `log_path` tail), set `exit_reason = "backend_dead"`, print diagnostic tail, invoke clean fatal unassign (`_invoke_colab_runtime_unassign(..., stage="cell6_monitor", emit_fatal=True)` or `_colab_fail_and_unassign`) if `HEADLESS_SERVING` or `PLATODOOM_CELL6_UNASSIGN_ON_BACKEND_DEATH=1`, break cleanly.
        4. Operator idle ceiling (`_max_idle_sec > 0.0` AND strictly `inflight == 0` AND `active_leases == 0` AND `idle_inf_sec >= _max_idle_sec`) -> set `exit_reason = "idle_ceiling_exceeded"`, log clean idle-timeout message, call `_engine.close()` if in globals, invoke clean `_invoke_colab_runtime_unassign(reason=..., emit_fatal=False)` (or Colab `runtime.unassign()` helper), break cleanly.
      - Exposes `cell6_monitor_state: Dict[str, Any]` in `globals()` for deterministic runtime & test inspection.

#### D. Headless Sentinel Parsing, Phase A/B & Follower Integration
14. **`parse_readiness_sentinel(combined_output: str) -> Optional[Dict[str, Any]]`** *(New helper alongside `parse_fatal_unassign_sentinel` L5108)*
    - Parses latest `PLATODOOM_COLAB_READY_JSON:(\{[^\n]*\})`, returning the dict iff `isinstance(parsed, dict) and parsed.get("ok") is True`.
15. **`run_headless_colab_session(...)`** *(Modify existing L5596)*
    - Phase A:
      - Check `parse_readiness_sentinel(combined_out)` as primary non-blocking readiness trigger (`<= 5.0 s` Online transition while Cell 6 runs with `activeIdx=5, completedCount=5, kernelState="busy"`).
      - Fix L6045 auth-mismatch guard to `completed_count >= 5 or active_idx >= 5 or ready_sentinel is not None`.
      - Route ALL failure exits (auth redirect, upload failure, fatal unassign, dialog/session-limit errors, cell errors, auth mismatch) through `classify_colab_cold_boot_error(...)` -> `mark_endpoint_offline(..., error_code=..., terminal_cold_boot=...)` -> `raise ColabColdBootError(...)`.
    - Phase B:
      - Read `total_inference_requests` (fallback `total_requests_served`) and `last_inference_activity_at` (fallback `last_activity_epoch`) from `health_dict`.
      - Uses read-only `COLAB_KEEPALIVE_PING_JS` and Cell-6-aware `COLAB_RERUN_CELL5_JS`.
16. **`wait_for_directory_daemon_endpoint(...)` (L5071), `ensure_colab_serving_endpoint(...)` (L8835), and `main()` (L9150, L9198)** *(Modify existing)*
    - Propagate `error_code` and `terminal_cold_boot` faithfully via `ColabColdBootError` and `main()` stderr JSON (`{"ok": False, "error": ..., "error_code": ..., "terminal_cold_boot": ...}`).

---

### 2.3 Module 3: Manual Launch Operator Guidance & Live Modality Propagation
1. **`platodoom/repl.py` (`run_manual_colab_launch_flow` L1292–1306 & L1456–1468, `PROVISIONING_STAGE_LABELS` L2085):**
   - Add concise Step 5 in Manual Launch handoff instructions:
     `"  5. Leave Cell 6 running — its active serving-monitor loop keeps Colab alive (on Colab Pro+, optionally enable Runtime → Background execution for long AFK runs)."`
   - Add concise dimmed post-connect reminder line right after `Online (Manual Colab) ...` banner.
   - Update `PROVISIONING_STAGE_LABELS[6]` to match `COLAB_STAGE_LABELS[6]`.
2. **`platodoom/cli.py` (L1514–1522):**
   - Append concise Manual Colab reminder to leave Cell 6 running (and optionally enable Colab Pro+ Background execution) in the `manual_colab_requires_endpoint` error message.
3. **`platodoom/session.py` (`connect_manual_endpoint` L3815–3915):**
   - Extract live `input_modalities` from `health_sub` or `probe["model_details"]` (defaulting deterministically to `["text", "image"] if self.warm_vision_enabled else ["text"]`) and include `"input_modalities": live_input_modalities` in both `reg_metadata` and the returned connection dict.

### 2.4 Module 4: Canonical Checked-In Notebook (`notebooks/serve_sandcastle_vllm.ipynb`)
- Regenerate atomically using `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()` after all edits to `curation/colab_server.py` and `scripts/provision_colab_serving.py`.
- Verify: `disk_bytes == render_checked_in_serve_notebook_bytes()`, all 6 code cells pass `ast.parse()`, zero local secrets, zero FS-029 forbidden identifiers.

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module & Function Dependency Graph

```mermaid
flowchart LR
    M1A["Wave 1A: curation/colab_server.py<br/>/health telemetry + close() wakeup<br/>+ tunnel state hook"]
    M1B["Wave 1B: curation/colab_server.py<br/>Standard vLLM auto-context setup<br/>probe + sentinel + diagnostic"]
    M2A["Wave 2A: scripts/provision_colab_serving.py<br/>COLAB_KEEPALIVE_PING_JS (P-01)<br/>COLAB_DOM_INSPECT_JS + COLAB_RERUN_CELL5_JS<br/>ColabColdBootError + classifier"]
    M2B["Wave 2B: scripts/provision_colab_serving.py<br/>Cells 1, 2, 5, 6 builders<br/>(vLLM probe + READY sentinel + monitor loop)"]
    M2C["Wave 2C: scripts/provision_colab_serving.py<br/>parse_readiness_sentinel + Phase A/B<br/>+ follower / main() error propagation"]
    M3["Wave 3: platodoom/{repl,cli,session}.py<br/>Manual Launch Cell-6 Pro+ guidance<br/>+ input_modalities persistence"]
    M4["Wave 4: notebooks/serve_sandcastle_vllm.ipynb<br/>render_checked_in_serve_notebook_bytes()"]
    M5["Wave 5: tests/test_fs044_part1_colab_active_serving.py<br/>+ Full Part 1 Regression Suite"]

    M1A --> M2B
    M1B --> M2B
    M2A --> M2C
    M2B --> M2C
    M1A --> M3
    M2B --> M4
    M2C --> M4
    M1A --> M4
    M1B --> M4
    M3 --> M5
    M4 --> M5
```

### 3.2 Execution DAG — Sequential Critical Path vs. Parallelizable Work Units

Even though Stage 3 has a single `architecture-implementer` owner (zero merge conflicts), edits are sequenced cleanly into 5 deterministic waves with explicit parallelizable batches:

| Wave | Execution Mode | Work Units | Upstream Dependencies | Gate / Verification Before Advancing |
|---|---|---|---|---|
| **Wave 1** | **Parallel edits within `curation/colab_server.py`** | **1A:** `BatchedQwen35ServingEngine` metrics (`_total_inference_requests`, `_last_inference_activity_at`, `_server_started_at`, `set_tunnel_state`/`get_tunnel_status`, `close()` event-first wakeup), `GET /health`, `POST /v1/internal/shutdown`, `_invoke_colab_runtime_unassign`, `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`.<br/>**1B:** `_needs_vllm_auto_context`, `_is_standard_vllm_venv_sentinel_ready`, `_verify_standard_vllm_auto_context_or_raise`, `_ensure_target_vllm_venv_installed` standard-vLLM probe/align/fail-fast, `extract_vllm_root_cause_diagnostic`. | None | `py_compile` + `get_cell4_supervisor_source()` parses cleanly via `ast.parse()`. |
| **Wave 2** | **Sequential within `scripts/provision_colab_serving.py` (2A + 2B independent, then 2C)** | **2A:** Strip `MouseEvent` from `COLAB_KEEPALIVE_PING_JS`; expand `COLAB_DOM_INSPECT_JS` regexes; make `COLAB_RERUN_CELL5_JS` Cell-6-aware; add `ColabColdBootError` + `classify_colab_cold_boot_error`; update `mark_endpoint_offline`, `update_registry_status`, `register_colab_qwen_endpoint`, `_extract_live_probe_model_metadata`.<br/>**2B:** Update `_build_cell1_setup_code`, `_build_cell2_hardware_code` (vLLM auto-context setup probe + `auto`->`llama.cpp` align / fail-fast), `_build_cell5_tunnel_code` (`_engine.set_tunnel_state` + `input_modalities`), `_build_cell6_verification_code` (`PLATODOOM_COLAB_READY_JSON` + foreground supervision loop + `O(1)` DOM output + 4 exits), `COLAB_STAGE_LABELS` / `get_colab_stage_labels`.<br/>**2C:** Add `parse_readiness_sentinel`; update `run_headless_colab_session` Phase A (non-blocking readiness + fixed L6045 auth-mismatch guard + structured error exits) & Phase B (inference activity tracking); update `wait_for_directory_daemon_endpoint`, `ensure_colab_serving_endpoint`, and `main()`. | Wave 1 | `py_compile` + all 6 generated cells pass `ast.parse()`. |
| **Wave 3** | **Parallel across `platodoom/{repl,cli,session}.py`** | **3A:** `platodoom/repl.py` Manual Launch Cell-6 & Colab Pro+ Background Execution guidance + `PROVISIONING_STAGE_LABELS[6]`.<br/>**3B:** `platodoom/cli.py` non-interactive Manual Launch wording alignment.<br/>**3C:** `platodoom/session.py` `input_modalities` persistence in `connect_manual_endpoint`. | Wave 1A (can run in parallel with Wave 2) | `py_compile` on all 3 modules. |
| **Wave 4** | **Sequential Synchronization Gate** | Re-synthesize `notebooks/serve_sandcastle_vllm.ipynb` via `/opt/anaconda3/bin/python3` calling `render_checked_in_serve_notebook_bytes()` and verify exact byte identity + AST parse + zero secrets + zero FS-029 forbidden timers. | Waves 1, 2, 3 | Byte-identity & AST check passes. |
| **Wave 5** | **Verification & Regression Gate** | Author and run `tests/test_fs044_part1_colab_active_serving.py` against real loopback HTTP servers & spawned fake `vllm` executables, AND run full existing regression suites (`test_fs029`, `test_fs032_part1`, `test_fs032_part2`, `test_qwen4`, `test_fs015`, `test_fs016`, `test_colab_drive_notebook_sync`). | Wave 4 | **100% pass rate** across all new & existing tests; `git diff --stat` confirms zero out-of-scope files modified. |

---

## 4. Edge Cases, Failure Modes & Deterministic Recovery Matrix (Part 1 Exact Wiring)

| Scenario | Exact Code-Level Behavior | Observable Guarantee |
|---|---|---|
| **Colab Stop Cell (`KeyboardInterrupt`) during Cell 6 monitor loop** | Caught cleanly around the monitor loop; sets `cell6_monitor_state["exit_reason"] = "keyboard_interrupt"`; prints single clean exit line; does NOT call `_c6_fail` or `runtime.unassign()`. | Exits in `<= 0.5 s` (`<< 5.0 s`), zero traceback. |
| **Remote `POST /v1/internal/shutdown` during Cell 6 monitor loop** | `engine.close()` sets `_shutdown_requested = True`, `_shutdown_reason`, and `_shutdown_event.set()` BEFORE `_evict_loaded_model()`; `GET /health` immediately returns `503 {"status": "shutting_down", "shutdown_requested": true}`. Cell 6 wakes from `_shutdown_event.wait(0.5)` and exits cleanly. | Exits in `<= 0.5 s` (`<< 5.0 s`), zero crash diagnostics. |
| **Child `vllm` / `llama-server` dies mid-session** | Next loopback `GET /health` runs `engine._reap_dead_slots()`, returns `503 {"status": "crashed", "last_error_excerpt": "..."}`. Cell 6 logs exact backend diagnostic tail, invokes fatal unassign in automated mode, and exits cleanly. | Zero zombie cell burning compute units; exact diagnostic preserved. |
| **Port-8000 HTTP server crashes / stops accepting connections** | Cell 6 catches `RequestException`, verifies `_engine._shutdown_requested` is `False`, increments `_consecutive_health_failures`, and at `>= 3` logs last slot log tail + exits cleanly (releasing runtime in automated mode). | Deterministic bounded failure detection; never hangs forever. |
| **Optional `PLATODOOM_CELL6_MAX_IDLE_SEC` set while requests or leases are active** | Idle check requires **strictly** `inflight == 0` AND `active_leases == 0` AND `(now - last_inference_activity_at) >= max_idle_sec`. Active inference resets `idle_inf_sec = 0.0`. Only on genuine idle expiry does Cell 6 close `_engine` and call clean `_invoke_colab_runtime_unassign(emit_fatal=False)`. | Zero premature kills during active traffic; clean compute-unit release on true idle ceiling. |
| **Cell 6 runs for 8–24 hours in Colab browser** | `PLATODOOM_COLAB_READY_JSON` is printed once to stream stdout; periodic `90 s` heartbeats update a single IPython `DisplayHandle` in place (never calling `clear_output()`). | Strictly `O(1)` DOM nodes; `PLATODOOM_COLAB_READY_JSON` never erased. |
| **Headless Selenium provisioning sees Cell 6 stay `busy`** | Phase A parses `PLATODOOM_COLAB_READY_JSON`, probes tunnel `/health` + `/v1/models`, registers `Online`, and enters Phase B immediately while `activeIdx == 5`, `completedCount == 5`, `kernelState == "busy"`. | `Online` transition in `<= 5.0 s` without waiting for Cell 6 spinner completion. |
| **Cloudflare/ngrok tunnel dies while Cell 6 is busy in Phase B** | After 3 consecutive non-busy probe failures with live kernel, Phase B executes `COLAB_RERUN_CELL5_JS`, which calls `kernel.interrupt()` (clean Cell 6 exit), runs Cell 5 (new tunnel), and queues Cell 6 (resumes supervision). | Tunnel rotates cleanly without deadlocking behind Cell 6. |
| **Colab shows `"Too many sessions"` / `"Terminate an existing session to continue"`** | `COLAB_DOM_INSPECT_JS` captures it in both `dialogErrors` and `sessionLimitDialogs`; `classify_colab_cold_boot_error` returns `COLAB_SESSION_LIMIT`, `terminal_cold_boot=True`; persisted in `endpoint.json` and raised as `ColabColdBootError`. | Immediate terminal classification ready for Part 3 circuit breaker. |
| **Standard `vLLM` binary lacks `--max-model-len auto / -1` during setup** | Detected in Cell 2 (`_c2_probe_vllm_auto_context`) and `_ensure_target_vllm_venv_installed` BEFORE `download-kernels` and BEFORE Cell 3 weight download. In `auto` mode with fitting GGUF -> aligns to `llama.cpp`; otherwise fails fast with `unsupported_vllm_auto_context` -> `COLAB_VLLM_INCOMPATIBLE` (`terminal_cold_boot=True`). | `0` wasted Cell 3 weight downloads; `0` repetitive Cell 4 crashes. |
| **Standalone `exec(cell6_src, ns)` in `test_fs029` (outside Colab)** | `_in_colab_env=False`, `_in_kernel_server=False`, no `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` -> flushes `PLATODOOM_COLAB_READY_JSON`, prints verification line, and returns immediately. | `test_fs029` remains 100% green without modification. |

---

## 5. Runtime Verification Plan & Objectively Measurable `{correct required outputs}`

Stage 3 (`architecture-implementer`) is **`{sufficient}`** only after executing and passing ALL live verification checks below using `/opt/anaconda3/bin/python3 -m pytest`:

### 5.1 New Live Verification Suite: `tests/test_fs044_part1_colab_active_serving.py`
Every test runs against real local loopback `ThreadingHTTPServer` instances, real `BatchedQwen35ServingEngine`, real spawned fake `vllm` scripts, and real `exec()` of synthesized notebook cells:

1. **Supervisor `/health` Inference Telemetry & Shutdown Contract:**
   - Start real `create_openai_http_server(engine, ...)` backed by a loopback mock upstream.
   - Verify initial `/health`: `total_inference_requests == 0`, `last_inference_activity_at is None`, `backend_alive is True`, `vision` + `input_modalities` match slot (`["text"]` vs `["text", "image"]`), `shutdown_requested is False`, `tunnel_alive` reflects registered `set_tunnel_state` callback.
   - Issue real `POST /v1/chat/completions` (non-streaming AND streaming) -> verify `total_inference_requests` increments strictly by `1` per inference request and `last_inference_activity_at` advances monotonically (while `_bind_engine_process_slot` does NOT increment `total_inference_requests`).
   - Issue `POST /v1/internal/shutdown` -> verify `_engine._shutdown_event.is_set()` in `< 0.5 s` and `/health` reports HTTP `503` with `status == "shutting_down"` and `shutdown_requested is True`.
2. **Cell 6 Immediate Readiness Sentinel (`<= 5.0 s`) + Foreground Supervision Loop + Bounded DOM Output:**
   - Execute `_build_cell6_verification_code("")` in a background thread against a real loopback Port-8000 server with `PLATODOOM_CELL6_KEEPALIVE_LOOP=1`, `PLATODOOM_CELL6_MONITOR_INTERVAL_SEC=0.1`, `PLATODOOM_CELL6_HEARTBEAT_LOG_INTERVAL_SEC=0.1`.
   - Assert `PLATODOOM_COLAB_READY_JSON:{...}` flushes to stdout within `<= 5.0 s` BEFORE loop ticks execute, parses via `parse_readiness_sentinel()`, and contains `endpoint_url`, `model`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `input_modalities`, `monitor_loop_starting=True`.
   - With a fake `IPython.display` module recording `display(..., display_id=True)` and `handle.update(...)`: verify `display()` is called strictly **once**, `handle.update()` is called across multiple ticks, `clear_output()` is called **`0` times**, and `PLATODOOM_COLAB_READY_JSON` remains intact in stdout.
   - Without `IPython.display` across `40+` rapid ticks with `PLATODOOM_CELL6_MAX_OUTPUT_LINES=6`: verify total emitted heartbeat lines stay strictly `<= 6` (never unbounded).
3. **Cell 6 All 4 Deterministic `<= 5.0 s` Exit Conditions:**
   - **(a) `KeyboardInterrupt`:** Inject `KeyboardInterrupt` during supervision -> exits in `< 1.0 s`, `exit_reason == "keyboard_interrupt"`, zero unhandled exception, zero unassign calls.
   - **(b) Remote `/v1/internal/shutdown`:** Send real HTTP `POST /v1/internal/shutdown` while Cell 6 monitors with a `25.0 s` poll interval -> exits in `< 2.0 s` (`<< 5.0 s`) via `_engine._shutdown_event`, `exit_reason == "remote_shutdown"`.
   - **(c) Permanent Backend Death:** Switch loopback `/health` to `503 {"status": "crashed", "last_error_excerpt": "CUDA illegal memory access"}` (and separately test 3 consecutive connection refusals) -> exits in `< 2.0 s`, `exit_reason == "backend_dead"`, exact diagnostic tail logged, unassign invoked in automated mode.
   - **(d) Optional Idle Ceiling:** Configure `PLATODOOM_CELL6_MAX_IDLE_SEC=0.3`: verify loop stays alive while `inflight_requests > 0`; once `inflight_requests == 0` and idle exceeds `0.3 s`, exits cleanly in `< 2.0 s`, `exit_reason == "idle_ceiling_exceeded"`, invokes clean runtime unassignment (`emit_fatal=False`).
   - **(e) Single-Shot Opt-Out:** With `PLATODOOM_CELL6_SINGLE_SHOT=1` (or `PLATODOOM_CELL6_KEEPALIVE_LOOP=0`) even inside simulated `COLAB_GPU=1`, flushes sentinel and returns immediately with `0` monitor ticks.
4. **Policy Compliance (`P-01`), Non-Blocking Headless Readiness (`P-03`) & Terminal Cold-Boot Error Classification:**
   - Static audit: assert `MouseEvent`, `KeyboardEvent`, `dispatchEvent` are completely absent from `COLAB_KEEPALIVE_PING_JS` (and `scripts/provision_colab_serving.py`).
   - Fake Selenium driver test for `run_headless_colab_session`: Cell 6 remains actively running (`activeIdx=5`, `completedCount=5`, `kernelState="busy"`) and outputs `PLATODOOM_COLAB_READY_JSON:{...}` -> verify `run_headless_colab_session` transitions to `Online` within `<= 5.0 s` without waiting for `completedCount == 6` or `kernelState == "idle"`.
   - Verify HTTP 401 auth mismatch still fails fast in 3 ticks even while Cell 6 stays `busy` (`completedCount=5`, `activeIdx=5`).
   - Verify `COLAB_DOM_INSPECT_JS` regex text matches `"Too many sessions"` and `"Terminate an existing session to continue"` in both `dialogErrors` and `sessionLimitDialogs`.
   - Verify `classify_colab_cold_boot_error` & `run_headless_colab_session` & `wait_for_directory_daemon_endpoint` raise `ColabColdBootError` AND persist `error_code` + `terminal_cold_boot=True` into `endpoint.json` for:
     - `"Too many sessions"` / `"Terminate an existing session to continue"` -> `COLAB_SESSION_LIMIT`
     - `unsupported_vllm_auto_context` -> `COLAB_VLLM_INCOMPATIBLE`
     - `accounts.google.com` / `"requires Google sign-in"` -> `COLAB_AUTH_EXPIRED`
5. **Setup-Time Standard `vLLM` Auto-Context Verification & Alignment:**
   - Real fake `vllm` executable lacking `--max-model-len auto / -1`:
     - `_ensure_target_vllm_venv_installed(is_qwen4=False)` raises `VLLMStartupError(error_code="unsupported_vllm_auto_context")` before `download-kernels`, leaves zero `.platodoom_vllm_ready.json` sentinel on disk.
     - `_is_standard_vllm_venv_sentinel_ready` rejects legacy sentinels missing `supports_max_model_len_auto: True` when auto-context is required, and accepts verified sentinels.
     - Cell 2 generated code with fake unsupported `vllm`: (i) under `engine_preference="vllm"` fails fast in Cell 2 emitting `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` containing `unsupported_vllm_auto_context`; (ii) under `engine_preference="auto"` with a catalog GGUF switches `ACTIVE_ENGINE` to `llama.cpp` inside Cell 2 before Cell 3 runs!
     - Real fake `vllm` executable supporting `--max-model-len auto`: writes sentinel with `supports_max_model_len_auto: True, max_model_len_auto_token: "auto"` and passes cleanly.
   - `extract_vllm_root_cause_diagnostic` returns `error_code="unsupported_vllm_auto_context"` on `--max-model-len auto` rejection logs.
6. **Manual Launch Operator Guidance & Live `input_modalities` Persistence:**
   - Run `run_manual_colab_launch_flow` against a live loopback server and assert rendered output includes concise guidance to leave Cell 6 running and optionally enable Colab Pro+ **Background execution**; verify `connect_manual_endpoint` persists `input_modalities` into the session endpoint registry.
7. **Canonical Notebook Parity:**
   - Assert `notebooks/serve_sandcastle_vllm.ipynb` is byte-identical to `render_checked_in_serve_notebook_bytes()`, all 6 cells pass `ast.parse()`, Cell 6 embeds `PLATODOOM_COLAB_READY_JSON` and the foreground supervision loop, Cell 2 embeds `_c2_probe_vllm_auto_context`, and zero secrets or FS-029 forbidden timers exist.

### 5.2 Mandatory Regression Command
```bash
/opt/anaconda3/bin/python3 -m pytest -q \
  tests/test_fs044_part1_colab_active_serving.py \
  tests/test_fs029_native_engine_lifecycle_no_timers.py \
  tests/test_fs032_part1_manual_colab_launch.py \
  tests/test_fs032_part2_engine_native_sizing.py \
  tests/test_qwen4_catalog_and_colab_serving.py \
  tests/test_fs015_colab_dual_engine.py \
  tests/test_fs016_esc_warm_reentry_mcp.py \
  tests/test_colab_drive_notebook_sync.py
```
All suites must pass with **0 failures** and **0 skipped critical assertions**, and `git status -sb` must confirm edits stay strictly inside the Part 1 file ownership table (§0.1).

