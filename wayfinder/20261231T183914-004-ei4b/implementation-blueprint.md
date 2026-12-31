# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 4 Run `20261231T183914-004-ei4b`)

## FS-050 PART 4 OF 7 Governance, 4-Plane 1-GPU Exclusivity Lock, Orchestrator Cleanup & vLLM Supervisor Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy and add ZERO new runtime `.py` files under `platodoom/` (implement the 4-Plane Lock cleanly inside `platodoom/leases.py` so `RUNTIME_BUNDLE_MANIFEST` stays 100% green). Fail fast with `COLAB_GPU_BUSY` naming exact `blocking_plane`, `holder`, and `remediation`—zero silent GPU preemption, zero blind lockfile deletion while a remote GPU is alive.
- **STRICT PART 4 SCOPE ONLY (`platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/director_room.py` [GPU lock wiring only], `curation/api_client.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb` & Part 4 pytest suite):**
  1. **Cross-Process 4-Plane 1-GPU Exclusivity Lock (§3.7.1, §3.7.2, B-09, EC-20 — `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/provision_colab_serving.py`, `platodoom/director_room.py`):**
     - Enforce `colab.max_concurrent_sessions = 1` across ALL 7 Colab launch entrypoints (`launch_episode_on_colab`, `launch_swap_on_colab`, `launch_conditional_batch_on_colab`, `launch_image_studio_on_colab`, `launch_voice_studio_on_colab`, `run_batch_orchestrator_tick`, `scripts/provision_colab_serving.py`) in BOTH `autorun` and `open_tab` modes BEFORE syncing a Drive launcher or booting a browser (`<= 4.0 s` check budget; fail fast `COLAB_GPU_BUSY` HTTP 409 / non-zero CLI exit).
     - Plane 1: Parallel GCS inspection of `image_studio/session/active.json`, `voice_studio/session/active.json`, and `direct_studio/session/active.json` (busy iff live state AND heartbeat age `<= 45.0 s`).
     - Plane 2: Inspect all 3 FIFO queue scopes (`queue/episodes/`, `queue/swap/`, `platodoomsocial/queue/`) via `inspect_queues_demand()` (`<= 3.0 s`, `0` `get_json` reads) for unexpired `CLAIMED`/`RENDERING`/`POST_PROCESSING` leases + non-blocking `fcntl.flock` probes on `~/.platodoom/locks/batch_orchestrator.lock` and `<PLATODOOM_HOME>/locks/batch_supervisor_{episodes,swap}.lock`; drain `episodes` and `swap` strictly sequentially FIFO.
     - Plane 3: Enumerate `~/.platodoom/leases/` (`list_all_endpoint_leases()`), prune dead/zombie PIDs and expired heartbeats, probe `GET <origin>/health` (`<= 3.0 s`), mark unreachable `0`-lease records offline via `mark_endpoint_forced_offline()`, and implement Phase 1 vLLM teardown (`POST /v1/internal/shutdown` with `{"unassign_runtime": true}` `<= 6 s` -> verify `/health` unreachable `<= 15 s` -> `mark_endpoint_forced_offline()` -> release Plane 4).
     - Plane 4: Replace the 4 isolated in-memory dicts in `films_colab.py` as launch gates with shared `~/.platodoom/locks/colab_gpu_session.json` (`0o600`, fields: `schema_version`, `session_id`, `owner_pid`, `owner_entrypoint`, `notebook_name`, `launch_mode`, `phase`, `channel_id`, `target_id`, `remote_state_ref`, `acquired_at`, `heartbeat_at`), serialized by exclusive `fcntl.flock(LOCK_EX)` on `~/.platodoom/locks/colab_gpu_session.lock`. Dead/zombie `owner_pid` reclaim is permitted ONLY after Planes 1–3 confirm zero live remote Colab GPU. Clear fenced by `session_id` only on pre-boot abort or verified terminal `offline` / `runtime.unassign()` receipt.
     - Wire `platodoom/director_room.py` Phase 1 -> Phase 2 -> Phase 3 GPU handoffs cleanly through this 4-Plane Lock.
  2. **Batch Orchestrator Duplicate Sweep Removal & `films_colab.py` Pure Native Cleanup (§3.4, §3.6.3, §3.7.2, B-03, B-08, EC-19, EC-21):**
     - Delete Step 2 (`sweep_pending_compile_jobs` and `compile_timeout_sec`) from `platodoom/batch_orchestrator.py` so `web_api.py` is the sole website compile owner (`0` LLM credentials needed in `batch_orchestrator.py`). Enforce `30–60 s` (`45 s` default) cooldown after `SESSION_SOFT_LIMIT_HANDOFF` + 4-Plane Lock re-verification + `3`-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`.
     - Remove all legacy `voice_swap`, `precision_override` (`dialogue_assembler`), and `legacy_timbre` staging hooks from `platodoom/films_colab.py`; track `direct_studio/session/active.json` and parse `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`.
  3. **Colab vLLM Supervisor Thinking & `1800.0 s` Idle Ceiling Fixes (§3.6.2, §3.7.1, B-06, B-08, B-09 — `serve_sandcastle_vllm.ipynb`, `curation/*`, `scripts/provision_colab_serving.py`):**
     - Fix `notebooks/serve_sandcastle_vllm.ipynb` Cell 4 and `curation/colab_server.py`: `GET /v1/models` exports BOTH `"reasoning"` and `"supports_enable_thinking"` consistent with Cell 1 catalog; `_extract_caller_thinking_flag` maps all positive efforts (`minimal`/`low`/`medium`/`high`/`xhigh`/`max`) AND nested `reasoning` objects.
     - Change default `PLATODOOM_CELL6_MAX_IDLE_SEC` from `0.0` to **`1800.0`** (`30 min`; `0.0` opt-in only) in BOTH `notebooks/serve_sandcastle_vllm.ipynb` Cell 6 and `scripts/provision_colab_serving.py`, keeping valid AST and `"outputs": []`.
     - Remove hardcoded `enable_thinking=False` override and fixed compile read timeout in `curation/api_client.py` (retaining bounded connect & `/health` timeouts).
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT edit `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_studio.py`, `platodoom/voice_studio.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `.sandcastle/scan-plan-implement-fs050-part{1..3,5..7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 4 files and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py` verifying: real multi-process `fcntl.flock` Plane 4 race (`COLAB_GPU_BUSY` HTTP 409, `0` Drive syncs); Plane 1/2/3 `COLAB_GPU_BUSY` detection across all 7 entrypoints in both `autorun` and `open_tab` modes; crashed dead-PID lockfile NOT reclaimed when remote Plane 1/2/3 is live and cleanly reclaimed when remote is offline; Phase 1 vLLM clean `POST /v1/internal/shutdown` failure blocking Phase 2; `0` occurrences of `sweep_pending_compile_jobs` / `compile_timeout_sec` in `batch_orchestrator.py`; `0` `dialogue_assembler` / `voice_swap` imports in `films_colab.py`; `serve_sandcastle_vllm.ipynb` valid AST + `"outputs": []` + Cell 4 `supports_enable_thinking` & `_extract_caller_thinking_flag` (`minimal`/`xhigh`/`max`/nested `reasoning`) + Cell 6 `1800.0` default; and `curation/api_client.py` zero `enable_thinking=False` override.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T183914-004-ei4b/refined-specification.md`, `wayfinder/20261231T183914-004-ei4b/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T183914-004-ei4b/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-050 Part 4 — System Architecture, Module Contracts & Execution DAG

**Run ID:** `20261231T183914-004-ei4b`  
**Owner:** `architecture-planner` (sole Stage 2 planner; hands off directly to single-owner Stage 3 `architecture-implementer`)  
**Scope:** **FS-050 Part 4 of 7 ONLY** — Cross-Process 4-Plane 1-GPU Exclusivity Lock, Phase 1→2→3 GPU Handoff Seam, Batch Orchestrator Duplicate Sweep Removal, `films_colab.py` Pure Native Audio Cleanup, and Colab vLLM Supervisor Thinking + `1800.0 s` Idle Ceiling Fixes (`§3.4 [films_colab]`, `§3.6.2 [vLLM/curation]`, `§3.6.3 [batch_orchestrator]`, `§3.7.1`, `§3.7.2`, `B-03`, `B-06`, `B-08`, `B-09`, `EC-19`, `EC-20`, `EC-21`)  
**Authoritative Vocabulary:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T183914-004-ei4b/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

---

## 0. Scope Lock, Architectural Invariants & Boundary Guardrails

### 0.1 Editable Files in Part 4 (Strictly 8 Application Files + 1 Pytest Suite)
Zero new runtime `.py` files may be created under `platodoom/` so `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` and `bin/platodoom.mjs`, 202 synced entries) stays 100% intact without manifest drift.

| # | File | Architectural Role in Part 4 |
|---|---|---|
| 1 | `platodoom/leases.py` | Host module for the **Cross-Process 4-Plane 1-GPU Exclusivity Lock** (`ColabGPUBusyError`, `probe_colab_gpu_planes`, `acquire_colab_gpu_lock`, `heartbeat_colab_gpu_lock`, `transfer_colab_gpu_lock_owner`, `release_colab_gpu_lock`, `inspect_colab_gpu_lock`, `build_colab_gpu_lock_hooks`). |
| 2 | `platodoom/films_colab.py` | 4-Plane Lock control plane across all 5 `launch_*_on_colab()` entrypoints (`autorun` + `open_tab`), zero silent preemption, `max_concurrent_sessions = 1` strict sequential FIFO, `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` receipt-first monitor, and complete removal of legacy `voice_swap`/`precision_override`/`dialogue_assembler`/`legacy_timbre` video staging hooks. |
| 3 | `platodoom/batch_orchestrator.py` | Complete removal of Step 2 (`sweep_pending_compile_jobs` and `compile_timeout_sec`), strict `max_concurrent_sessions = 1` sequential FIFO draining (deleting the dual-GPU `ThreadPoolExecutor(max_workers=2)` path), and 4-Plane Lock enforcement with release/re-acquire across `auto_continue` `30–60 s` cooldowns. |
| 4 | `platodoom/director_room.py` | Phase 1 → Phase 2 → Phase 3 sequential GPU handoff coordinator (`shutdown_phase1_colab_vllm_if_active`, `build_director_gpu_lock_hooks`, `handoff_phase1_to_phase2`, `run_phase2_with_gpu_lock`, `run_phase3_with_gpu_lock`, `run_sequential_chapter_pipeline`), preserving pure-stdlib top-level imports via lazy imports. |
| 5 | `curation/colab_server.py` | Fix `resolve_vllm_model_parser_spec` (`deepseek_r1_distill` `supports_enable_thinking: False`), export BOTH `"reasoning"` and `"supports_enable_thinking"` in `GET /v1/models`, expand `_extract_caller_thinking_flag` for all positive efforts (`minimal`/`low`/`medium`/`high`/`xhigh`/`max`) + nested `reasoning` objects, and sanitize `"reasoning"` + non-OpenAI `reasoning_effort` in `_normalize_openai_chat_request_for_vllm`. |
| 6 | `curation/api_client.py` | Remove hardcoded `enable_thinking: bool = False` default and fixed `timeout: int = 120` compile read timeout on `VLLMMultiLoRAClient` and `VLLMUnifiedClient` (use `timeout: Optional[float] = None` → bounded `10.0 s` TCP/TLS connect + unbounded read; retain bounded `health_check`/`list_models` timeouts). |
| 7 | `scripts/provision_colab_serving.py` | Change default `PLATODOOM_CELL6_MAX_IDLE_SEC` from `"0.0"` to `"1800.0"` (`30 min`; `"0.0"` opt-in only), gate all new Colab GPU boot entrypoints with the 4-Plane Lock (with fenced Parent→Daemon PID handoff, preserving warm reuse of live matching vLLM endpoints), and release Plane 4 in `terminate_directory_daemon()` / pre-boot aborts. |
| 8 | `notebooks/serve_sandcastle_vllm.ipynb` | Deterministically regenerated via `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()` after editing `curation/colab_server.py` and `scripts/provision_colab_serving.py` (valid JSON, valid Python AST on all code cells, `"outputs": []`, `"execution_count": null`). |
| 9 | `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py` | Comprehensive live runtime verification suite (real multi-process `fcntl.flock` races, live local HTTP `/health` & `/v1/internal/shutdown` servers, all 7 entrypoints × both launch modes, dead-PID reclaim vs remote-live preservation, AST + notebook parity checks). |

### 0.2 Strictly Forbidden / Out-of-Scope Files (Parts 5–7 — DO NOT EDIT)
- **Zero new `.py` files** under `platodoom/`.
- **Do NOT edit:** `notebooks/MiniMax_H3_*.ipynb` (all 5 MiniMax notebooks), `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_studio.py`, `platodoom/voice_studio.py`, `platodoom/world_deltas.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `platodoom/config.py`, `platodoom/batch_queue.py`, `scripts/batch_cron_orchestrator.py`.
- **Cross-Part Compatibility (Part 4 ↔ Part 5):**
  - Part 5 will update the 3 `{Direct Studio Notebook}`s to emit `direct_studio/session/active.json` and `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`, and will delete Seed-VC v2 cells from the MiniMax notebooks.
  - Therefore, in Part 4: (a) Plane 1 MUST treat missing `direct_studio/session/active.json` (`None`) as idle and live heartbeats (`<= 45.0 s`) as busy; (b) `films_colab.py` MUST keep `_assert_episode_notebook_has_no_legacy_seed_vc_v1()` unchanged (do NOT reject unmodified Part 4 tracked MiniMax templates).

### 0.3 First-Principles Physical Budgets & Invariants
1. **4-Plane Lock Wall-Clock Budget (`<= 4.0 s`):**
   - Sequential probing of Plane 1 (`~0.5 s`), Plane 2 (`<= 3.0 s`), and Plane 3 (`<= 3.0 s`) would hit `6.5 s`, violating the `<= 4.0 s` requirement.
   - **Architectural Resolution:** Inside `fcntl.flock(LOCK_EX)` on `colab_gpu_session.lock`, execute a `< 15 ms` Plane 4 fast-check first (immediate short-circuit `COLAB_GPU_BUSY` for live non-`open_tab` `owner_pid` holding a different `session_id`), and when remote verification is required, run **Planes 1, 2, and 3 CONCURRENTLY** in a bounded `ThreadPoolExecutor` with an overall hard deadline of **`3.5 s`** (`max(Plane 1, Plane 2, Plane 3) <= 3.5 s < 4.0 s`).
2. **Zero Silent Preemption & Zero Blind Lockfile Deletion (`EC-20`):**
   - No launcher may stop or kill another active session to steal the GPU.
   - A dead/zombie `owner_pid` in `colab_gpu_session.json` may ONLY be reclaimed AFTER Planes 1, 2, and 3 ALL confirm zero live remote Colab GPUs. If ANY remote plane reports a live GPU, `colab_gpu_session.json` is preserved untouched and `ColabGPUBusyError` names that exact live remote `blocking_plane`.
3. **Authenticated Plane 3 `/health` Reality (`curation/colab_server.py:7915`):**
   - `curation/colab_server.py` enforces Bearer auth BEFORE serving `GET /health`. Therefore Plane 3 MUST (a) look up the endpoint's bearer token from local `<platodoom_home>/sessions/*/endpoint.json`, `colab_endpoint.json`, `standby/endpoint.json`, or env (`PLATODOOM_TUNNEL_TOKEN`, `SANDCASTLE_VLLM_API_KEY`), and (b) treat HTTP `401`/`403` from an active supervisor as **LIVE / BUSY** (`plane3_vllm_endpoint`, `auth_protected_live=True`) — NEVER misclassifying an auth-protected live server as "unreachable" and forcing it offline!
   - Plane 3 MUST ignore records with `status in ("offline", "rotated")` (since `migrate_endpoint_leases()` marks old tunnel URLs `"rotated"`).
4. **Parent→Child Daemon Ownership Handoff (`provision_colab_serving.py`):**
   - When `spawn_directory_keepalive_daemon()` (PID `P1`) spawns detached `--keepalive-daemon` (PID `P2`), `P1` acquires Plane 4 BEFORE `Popen`, passes `PLATODOOM_GPU_LOCK_SESSION_ID=<sid>` to `P2`, and atomically transfers ownership via `transfer_colab_gpu_lock_owner(sid, expected_owner_pid=P1, new_owner_pid=P2)` under `LOCK_EX` so `P2` adopts `<sid>` cleanly without self-blocking and retains ownership after `P1` exits.
5. **Single-Owner Website Compilation (`§3.6.3`, `B-08`, `EC-19`):**
   - `platodoom/batch_orchestrator.py` has ZERO `sweep_pending_compile_jobs` imports/calls, ZERO `compile_timeout_sec` constants/clamps, and ZERO LLM credential dependencies. `platodoom/web_api.py` is the sole website compile owner.

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 Control-Plane Architecture Overview

```mermaid
flowchart TD
    subgraph Entrypoints["All 7 Colab Launch Entrypoints (autorun & open_tab)"]
        E1["films_colab.launch_episode_on_colab"]
        E2["films_colab.launch_swap_on_colab"]
        E3["films_colab.launch_conditional_batch_on_colab"]
        E4["films_colab.launch_image_studio_on_colab"]
        E5["films_colab.launch_voice_studio_on_colab"]
        E6["batch_orchestrator.run_batch_orchestrator_tick"]
        E7["provision_colab_serving (manual/daemon/headless/CLI)"]
        E8["director_room Phase 1->2->3 Handoff"]
    end

    subgraph LockEngine["platodoom/leases.py — 4-Plane 1-GPU Exclusivity Lock (<= 4.0 s)"]
        FLOCK["fcntl.flock(LOCK_EX) on ~/.platodoom/locks/colab_gpu_session.lock"]
        P4["Plane 4: ~/.platodoom/locks/colab_gpu_session.json (0o600)\nPID liveness / open_tab grace / adopt_session_id"]
        PAR["Concurrent Remote + Local Probes (ThreadPoolExecutor <= 3.5 s)"]
        P1["Plane 1: Parallel GCS active.json\nimage_studio | voice_studio | direct_studio\n(live state AND age <= 45.0 s)"]
        P2["Plane 2: inspect_queues_demand(scope=all)\n(episodes | swap | platodoomsocial)\n+ non-blocking flocks (orchestrator + supervisors)"]
        P3["Plane 3: list_all_endpoint_leases()\n+ GET <origin>/health (<= 3.0 s)\n+ mark_endpoint_forced_offline() if 0 leases & dead"]
        DEC{"All 4 Planes Clear?"}
        BUSY["FAIL FAST: ColabGPUBusyError\nCOLAB_GPU_BUSY (HTTP 409 / CLI exit 4)\nblocking_plane + holder + remediation\n(0 Drive syncs, 0 browser boots)"]
        WRITE["Atomic 0o600 Write colab_gpu_session.json\n(12 required schema fields)"]
    end

    E1 & E2 & E3 & E4 & E5 & E6 & E7 & E8 --> FLOCK
    FLOCK --> P4
    P4 -->|"Live non-open_tab PID (fast reject <15ms)"| BUSY
    P4 -->|"Empty / dead PID / open_tab / adopt"| PAR
    PAR --> P1 & P2 & P3
    P1 & P2 & P3 --> DEC
    DEC -->|"Any plane busy\n(preserves dead-PID lockfile if remote live!)"| BUSY
    DEC -->|"All clear"| WRITE
```

### 1.2 End-to-End Sequential 3-Phase Pipeline Dataflow (`director_room.py` → `world_deltas.py` → `leases.py`)

```mermaid
sequenceDiagram
    participant DR as director_room.py
    participant LE as platodoom/leases.py (4-Plane Lock)
    participant VLLM as Colab vLLM (Port-8000)
    participant WD as platodoom/world_deltas.py (Read-Only)
    participant GCS as {GCS Single Source of Truth}

    Note over DR: Phase 1 — Parallel Production Room (0 Image/Video GPUs)
    DR->>DR: room.run() -> Quiescence -> 6-Invariant Coherence Gate
    opt Phase 1 used Colab vLLM (or live vLLM lease active)
        DR->>VLLM: POST /v1/internal/shutdown {"unassign_runtime": true} (<= 6.0 s)
        loop Poll <= 15.0 s
            DR->>VLLM: GET /health (<= 3.0 s)
        end
        alt Still live after 15.0 s
            DR-->>DR: FAIL FAST DirectorRoomError("PHASE1_VLLM_SHUTDOWN_FAILED", 409)
        else Unreachable verified
            DR->>LE: mark_endpoint_forced_offline(endpoint_url)
            DR->>LE: release_colab_gpu_lock(vllm_session_id, terminal_verified=True)
        end
    end

    Note over DR,WD: Phase 2 — Single-GPU Base & World-Delta Images (Qwen-Image-2.1)
    DR->>LE: build_colab_gpu_lock_hooks() -> GPULockHooks
    DR->>WD: execute_phase2_subbatches(workspace, gpu_lock_hooks=hooks, ...)
    WD->>LE: hooks.verify_clear() + hooks.acquire("phase2_image")
    WD->>GCS: Reconcile GCS -> Sub-Batch 1 (v0_base) -> Sub-Batch 2 (state_variants)
    WD->>GCS: verify_phase2_gpu_released() (RECEIPT unassign_invoked=True & active.json=="offline")
    WD->>LE: hooks.release("phase2_image") -> verifies Planes 1-3 clear -> clears Plane 4

    Note over DR,WD: Phase 3 — Stateless Compile, 100% GCS Asset Lock & FIFO Batch Render
    DR->>WD: compile_chapter_episode(workspace, gpu_lock_hooks=hooks, enqueue_fn=...)
    WD->>WD: Stateless clip compilation (0 GPUs)
    WD->>GCS: verify_phase3_episode_assets_locked() (head_object size > 0)
    alt Any missing/0-byte PNG
        WD-->>DR: FAIL FAST MISSING_PREREQUISITE_IMAGES (0 GPUs booted, 0 locks touched)
    else 100% assets verified in GCS
        WD->>LE: hooks.verify_clear() + hooks.acquire("phase3_video")
        WD->>GCS: enqueue_fn(episode_manifest) -> MiniMax_H3_Episode_Batch.ipynb
        WD->>LE: hooks.release("phase3_video") -> clears Plane 4 once remote idle/unassigned
    end
```

### 1.3 State Transitions & Ownership Rules Across Lock Modes

| Lock Mode (`launch_mode`) | Acquired By | Heartbeat Owner | Reclaim / Release Rule |
|---|---|---|---|
| `"autorun"` / `"headless"` / `"pipeline"` | `launch_*_on_colab(mode="autorun")`, `run_batch_orchestrator_tick`, `spawn_directory_keepalive_daemon` → `run_headless_colab_session`, `director_room` Phase 2/3 | Active local worker thread / keepalive daemon via `heartbeat_colab_gpu_lock(session_id)` | Held strictly while `is_pid_alive(owner_pid)` is `True`. Released fenced by `session_id` in worker `finally:` ONLY when `pre_boot_abort=True` OR `terminal_verified=True` (receipt `unassign_invoked is True` / vLLM `/health` unreachable) OR Planes 1–3 confirm zero live remote GPU. If `owner_pid` crashes (`is_pid_alive == False`), reclaim is permitted **strictly iff** Planes 1–3 ALL report clear (EC-20). |
| `"open_tab"` | `launch_*_on_colab(mode="open_tab")`, `prepare_manual_colab_notebook`, `--sync-notebook` | None (browser tab owned by human) | Acquired BEFORE Drive sync; released with `pre_boot_abort=True` if staging or Drive sync raises an exception. After successful Drive sync, remains locked against concurrent/rapid launches: (a) ALWAYS probes Planes 1–3 first (blocking immediately if remote Colab GPU is running); (b) if Planes 1–3 are clear AND `remote_state_ref` shows verified terminal `offline` with `updated_at >= acquired_at` (or matching `session_id`), reclaims immediately; (c) if Planes 1–3 are clear and no terminal receipt yet, blocks with `COLAB_GPU_BUSY` (`plane4_local_lock`) during `OPEN_TAB_BOOT_GRACE_SEC = 120.0 s` (configurable via `PLATODOOM_OPEN_TAB_GRACE_SEC`), then allows reclaim once Planes 1–3 confirm `0` live remote GPUs. |
| Warm vLLM Reuse (`new_gpu=False`) | `ensure_colab_serving_endpoint()` Steps 1–2 | Existing vLLM daemon | Does NOT boot a new GPU and does NOT call `acquire_colab_gpu_lock()`; attaches as borrower/reuser to the already-live matching vLLM server cleanly. |
| Nested Same-Process Pipeline Handoff (`adopt_session_id`) | `director_room.py` → `films_colab.py` / `batch_orchestrator.py`; `spawn_directory_keepalive_daemon` → `--keepalive-daemon` | Single owning process / transferred daemon PID | `acquire_colab_gpu_lock(..., adopt_session_id=S)` succeeds ONLY if current Plane 4 `session_id == S` AND `owner_pid == os.getpid()`, preserving strict cross-process and cross-caller exclusivity while eliminating nested self-deadlocks. |

### 1.4 Plane 4 Lockfile JSON Schema (`~/.platodoom/locks/colab_gpu_session.json`, `0o600`)
Exact mandatory 12-field schema (§3.7.1):
```json
{
  "schema_version": 1,
  "session_id": "gpu_20261231T183914Z_a1b2c3d4",
  "owner_pid": 42190,
  "owner_entrypoint": "launch_image_studio_on_colab",
  "notebook_name": "Qwen_Image_2_1_Studio.ipynb",
  "launch_mode": "autorun",
  "phase": "image_studio",
  "channel_id": "knightcore",
  "target_id": "img_sess_01",
  "remote_state_ref": "image_studio/session/active.json",
  "acquired_at": "2026-12-31T18:39:14.123456Z",
  "heartbeat_at": "2026-12-31T18:39:44.654321Z"
}
```
- `channel_id` and `target_id` are `Optional[str]` (`null` when not channel-scoped, e.g. Image Studio / Voice Studio / vLLM).
- Directory `<user_platodoom_home>/locks/` is created with mode `0o700`; both `colab_gpu_session.lock` and `colab_gpu_session.json` are enforced `0o600` (atomic temp-file + `os.replace` via `platodoom.config.atomic_write_json`).

---

## 2. Discrete Modules & Exact Function Responsibilities

### Module 1: `platodoom/leases.py` — Cross-Process 4-Plane 1-GPU Exclusivity Lock Engine

**Reused Existing Functions (Unchanged Contracts):**
- `normalize_lease_endpoint_url(raw_url)` (`L43`)
- `is_pid_alive(pid)` (`L99`) — OS liveness + Linux `/proc` & macOS `ps` zombie (`Z`) detection.
- `list_all_endpoint_leases(*, env=None, pid_alive_fn=is_pid_alive)` (`L1185`) — scans user-global + workspace-fallback `leases/*.json`, pruning dead PIDs & expired heartbeats.
- `mark_endpoint_forced_offline(endpoint_url, *, actor_session_slug, reason, propagate_registries=True, env=None)` (`L1011`).
- `atomic_write_json`, `resolve_platodoom_home`, `resolve_user_platodoom_home` (already imported from `platodoom.config`).

**New Constants & Exception:**
- `COLAB_GPU_LOCK_SCHEMA_VERSION: int = 1`
- `COLAB_GPU_BUSY_CODE: str = "COLAB_GPU_BUSY"`
- `PLANE1_HEARTBEAT_STALE_SEC: float = 45.0`
- `PLANE1_ACTIVE_JSON_PATHS: Tuple[Tuple[str, str], ...] = (("image_studio", "image_studio/session/active.json"), ("voice_studio", "voice_studio/session/active.json"), ("direct_studio", "direct_studio/session/active.json"))`
- `PLANE1_TERMINAL_STATES: FrozenSet[str] = frozenset({"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"})`
- `PLANE3_HEALTH_TIMEOUT_SEC: float = 3.0`
- `FOUR_PLANE_CHECK_BUDGET_SEC: float = 4.0`
- `DEFAULT_OPEN_TAB_BOOT_GRACE_SEC: float = 120.0`
- `class ColabGPUBusyError(RuntimeError)`:
  - Attributes: `code = "COLAB_GPU_BUSY"`, `status_code = 409`, `blocking_plane: str` (one of `"plane1_gcs_active"`, `"plane2_batch_queue"`, `"plane3_vllm_endpoint"`, `"plane4_local_lock"`), `holder: Dict[str, Any]`, `remediation: str`, `message: str`, `details: Dict[str, Any]` (`{"blocking_plane": ..., "holder": ..., "remediation": ..., "stale_local_lock_preserved": bool, "planes": ...}`).
  - Method `to_dict() -> Dict[str, Any]` returning `{"ok": False, "error_code": "COLAB_GPU_BUSY", "status_code": 409, "blocking_plane": ..., "holder": ..., "remediation": ..., "message": ..., "details": ...}`.

**New Functions & Exact Contracts:**

| Function | Exact Signature | Responsibility & Input/Output Contract |
|---|---|---|
| `resolve_colab_gpu_lock_paths` | `(env: Optional[Mapping[str, str]] = None) -> Tuple[Path, Path]` | Resolves `<user_platodoom_home>/locks/colab_gpu_session.lock` and `colab_gpu_session.json`. Ensures `locks/` dir exists with `0o700`. |
| `_parse_utc_iso_epoch` | `(raw: Any) -> Optional[float]` | Parses ISO-8601 UTC timestamps (`...Z` or `+00:00`) or numeric epoch floats cleanly; returns `None` on invalid/non-finite inputs. |
| `_resolve_bearer_token_for_endpoint` | `(norm_url: str, *, env: Optional[Mapping[str, str]] = None) -> Optional[str]` | Looks up bearer token for `norm_url` across `<platodoom_home>/sessions/*/{endpoint,colab_endpoint}.json`, `<platodoom_home>/standby/endpoint.json`, `<user_platodoom_home>/sessions/*/...`, and env (`PLATODOOM_TUNNEL_TOKEN`, `SANDCASTLE_VLLM_API_KEY`). Never logs or exposes token in returned errors/dicts. |
| `_probe_vllm_endpoint_health` | `(endpoint_url: str, *, bearer_token: Optional[str] = None, timeout_sec: float = 3.0) -> Dict[str, Any]` | Issues bounded `GET <origin>/health` (`timeout <= 3.0 s`, `urllib.request`, `ngrok-skip-browser-warning: true`, optional `Authorization: Bearer <tok>`). Returns `{"live": bool, "http_status": int, "auth_protected_live": bool, "status": str, "error": Optional[str], "latency_ms": float}`. `live=True` on HTTP `200` (when `status` not in `("offline", "shutting_down")`), HTTP `401`/`403` (supervisor alive & auth-protected!), or HTTP `503` with `status == "switching"` / `inflight_requests > 0`. `live=False` on connection/DNS/timeout or HTTP `404`/`502`/`530`. |
| `_probe_local_flock_held` | `(lock_path: Path) -> Tuple[bool, Optional[Dict[str, Any]]]` | Non-destructively probes `lock_path` via `fcntl.flock(LOCK_EX \| LOCK_NB)` ONLY if `lock_path.exists()`. Never truncates or deletes the file. If locked (`BlockingIOError`/`EAGAIN`/`EWOULDBLOCK`), reads JSON holder metadata if present and returns `(True, holder)`. |
| `_probe_plane1_gcs_active` | `(*, gcs: Any, now_epoch: float) -> Dict[str, Any]` | Reads `image_studio/session/active.json`, `voice_studio/session/active.json`, and `direct_studio/session/active.json` concurrently (`ThreadPoolExecutor(max_workers=3)`). Missing object (`None`) = idle. Live iff `state.lower() not in PLANE1_TERMINAL_STATES` AND `0 <= now_epoch - updated_epoch <= 45.0` (falling back to `started_at` if `updated_at` absent; negative clock skew clamped `max(0.0, age)`). Returns `{"busy": bool, "holder": Optional[Dict], "remediation": str, "records": Dict[str, Optional[Dict]], "skipped": bool}`. |
| `_probe_plane2_batch` | `(*, gcs: Any, env: Optional[Mapping[str, str]], config: Optional[Mapping[str, Any]], now_epoch: float, ignore_local_lock_paths: Sequence[Path \| str]) -> Dict[str, Any]` | (a) When `gcs` is configured: calls `platodoom.batch_queue.inspect_queues_demand(gcs, now_epoch=now_epoch, queue_scope="all")` (`<= 3.0 s`, `0` `get_json` reads). Busy if `episodes.active_leased_count > 0` or `swap.active_leased_count > 0`. Preserves returned `demand` dict for zero-duplicate-call reuse by `launch_conditional_batch_on_colab`! (b) Probes non-blocking flocks on configured `batch.cron_lock_path` (default `~/.platodoom/locks/batch_orchestrator.lock`, plus user-home variant if different) and `<platodoom_home>/locks/batch_supervisor_{episodes,swap}.lock`, skipping resolved paths matching `ignore_local_lock_paths`. Returns `{"busy": bool, "holder": Optional[Dict], "remediation": str, "demand": Optional[Dict], "local_locks": Dict}`. |
| `_probe_plane3_vllm` | `(*, env: Optional[Mapping[str, str]], pid_alive_fn: Callable, health_probe_fn: Optional[Callable], ignore_vllm_endpoint_url: Optional[str]) -> Dict[str, Any]` | Calls `list_all_endpoint_leases(env=env, pid_alive_fn=pid_alive_fn)`. Filters to records with `status not in ("offline", "rotated")` and `norm_url != normalize_lease_endpoint_url(ignore_vllm_endpoint_url or "")`. Probes all active candidates concurrently (`timeout <= 3.0 s`). If live → busy (`plane3_vllm_endpoint`). If unreachable AND `active_lease_count == 0` AND (`owner_daemon_pid` is None or dead) → automatically calls `mark_endpoint_forced_offline(norm_url, actor_session_slug="colab_gpu_lock", reason="Unreachable with 0 local leases during 4-plane check", env=env)` and treats as clear! If unreachable BUT `owner_daemon_pid` is alive → busy (keepalive daemon actively recovering a live GPU tunnel). Returns `{"busy": bool, "holder": Optional[Dict], "remediation": str, "checked": List[Dict], "marked_offline": List[str]}`. |
| `probe_colab_gpu_planes` | `(*, gcs: Optional[Any] = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, now_epoch: Optional[float] = None, pid_alive_fn: Callable = is_pid_alive, health_probe_fn: Optional[Callable] = None, ignore_local_lock_paths: Sequence[Path \| str] = (), ignore_vllm_endpoint_url: Optional[str] = None, ignore_session_id: Optional[str] = None) -> Dict[str, Any]` | Runs Planes 1, 2, and 3 **concurrently** (`ThreadPoolExecutor(max_workers=3)`, overall deadline `3.5 s`) plus Plane 4 inspection. Returns `{"clear": bool, "blocking_plane": Optional[str], "holder": Optional[Dict], "remediation": Optional[str], "stale_local_lock": bool, "local_record": Optional[Dict], "demand": Optional[Dict], "planes": {"plane1": ..., "plane2": ..., "plane3": ..., "plane4": ...}, "elapsed_ms": float}`. Deterministic precedence: if Plane 1/2/3 is busy, reports that live remote plane (even when Plane 4 has a dead PID!). |
| `acquire_colab_gpu_lock` | `(*, owner_entrypoint: str, notebook_name: str, launch_mode: str, phase: str, channel_id: Optional[str] = None, target_id: Optional[str] = None, session_id: Optional[str] = None, remote_state_ref: Optional[str] = None, gcs: Optional[Any] = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, pid_alive_fn: Callable = is_pid_alive, health_probe_fn: Optional[Callable] = None, ignore_local_lock_paths: Sequence[Path \| str] = (), ignore_vllm_endpoint_url: Optional[str] = None, adopt_session_id: Optional[str] = None) -> Dict[str, Any]` | Acquires exclusive `fcntl.flock(LOCK_EX)` on `colab_gpu_session.lock`. Inside the lock: (1) reads `colab_gpu_session.json`; (2) handles fenced `adopt_session_id` (valid iff `rec["session_id"] == adopt_session_id` AND `rec["owner_pid"] == os.getpid()`, refreshing `heartbeat_at` & returning record); (3) fast-rejects (`< 15 ms`) if `rec` exists, `launch_mode != "open_tab"`, and `pid_alive_fn(rec["owner_pid"])` is `True` → raises `ColabGPUBusyError(blocking_plane="plane4_local_lock", ...)`; (4) runs concurrent Planes 1–3 probe (`<= 3.5 s`); if ANY of Planes 1–3 is busy → **preserves existing lockfile untouched** and raises `ColabGPUBusyError` naming exact live remote `blocking_plane`; (5) if `rec` is live `open_tab` (`pid_alive` True) and Planes 1–3 are clear → checks whether Plane 1 `remote_state_ref` shows verified terminal `offline` with `updated_at >= acquired_at` (or matching `session_id`); if NOT terminal AND `age < OPEN_TAB_BOOT_GRACE_SEC`, raises `ColabGPUBusyError(blocking_plane="plane4_local_lock", ...)`; (6) if all 4 planes clear (including dead/zombie `owner_pid` after Planes 1–3 all clear!), atomically writes `0o600` `colab_gpu_session.json` with all 12 required schema fields and returns `{"ok": True, "record": new_rec, "session_id": new_sid, "reclaimed_stale_lock": bool, "demand": plane2_demand, "elapsed_ms": float}`. |
| `heartbeat_colab_gpu_lock` | `(session_id: str, *, remote_state_ref: Optional[str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` | Under `LOCK_EX`, updates `heartbeat_at` (and `remote_state_ref` if supplied) strictly iff current record's `session_id == session_id`. Returns `{"ok": True, "updated": bool, "record": ...}`. |
| `transfer_colab_gpu_lock_owner` | `(session_id: str, *, expected_owner_pid: int, new_owner_pid: int, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` | Under `LOCK_EX`, atomically transfers `owner_pid` from `expected_owner_pid` to `new_owner_pid` strictly iff `record["session_id"] == session_id` and `record["owner_pid"] == expected_owner_pid`. Used by `spawn_directory_keepalive_daemon()` for race-free Parent→Daemon PID handoff. |
| `release_colab_gpu_lock` | `(session_id: str, *, pre_boot_abort: bool = False, terminal_verified: bool = False, reason: str = "", gcs: Optional[Any] = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, health_probe_fn: Optional[Callable] = None, ignore_local_lock_paths: Sequence[Path \| str] = ()) -> Dict[str, Any]` | Under `LOCK_EX`: (1) if `colab_gpu_session.json` absent → returns `{"ok": True, "released": False, "reason": "not_present"}`; (2) if `record["session_id"] != session_id` → NEVER deletes foreign lockfile, returns `{"ok": False, "released": False, "reason": "session_id_mismatch"}`; (3) if `not pre_boot_abort and not terminal_verified`: runs Planes 1–3 probe; if ANY remote plane is still live → REFUSES to clear `colab_gpu_session.json` and returns `{"ok": False, "released": False, "reason": "remote_gpu_still_active", "blocking_plane": ..., "holder": ...}`; (4) otherwise unlinks `colab_gpu_session.json` cleanly and returns `{"ok": True, "released": True, "session_id": session_id, "reason": reason}`. |
| `inspect_colab_gpu_lock` | `(*, env: Optional[Mapping[str, str]] = None, pid_alive_fn: Callable = is_pid_alive) -> Optional[Dict[str, Any]]` | Read-only snapshot of `colab_gpu_session.json` enriched with `owner_pid_alive: bool` (returns `None` if absent). |
| `build_colab_gpu_lock_hooks` | `(*, gcs: Optional[Any] = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, owner_entrypoint: str = "director_room", launch_mode: str = "autorun", channel_id: Optional[str] = None, target_id: Optional[str] = None, health_probe_fn: Optional[Callable] = None, ignore_local_lock_paths: Sequence[Path \| str] = ()) -> GPULockHooks` | Returns a `platodoom.world_deltas.GPULockHooks` instance whose `verify_clear()`, `acquire(phase, meta)`, and `release(phase, meta)` bind directly to `probe_colab_gpu_planes`, `acquire_colab_gpu_lock`, and `release_colab_gpu_lock` (with `terminal_verified=False, pre_boot_abort=False` on `release` so Plane 4 ONLY clears once Planes 1–3 confirm zero live remote GPU!). Tracks per-phase `session_id` in a thread-safe map exposed via `hooks.get_active_session_id(phase)` for nested caller adoption. |

---

### Module 2: `platodoom/films_colab.py` — 4-Plane Control Plane & Pure Native Audio Cleanup

**Removals (Mandatory — Zero Legacy Video Voice Coupling):**
1. Remove unused legacy imports from `platodoom.channels`: `has_explicit_spoken_dialogue_input`, `is_dialogue_track_locked`, `resolve_room_acoustics_preset`. Import `assert_pure_native_video_audio`.
2. Delete `summarize_episode_voice_swap_staging()` (`L1052-1161`) completely. Replace with `_validate_episode_pure_native_audio(manifest: Mapping[str, Any]) -> Dict[str, Any]` that calls `assert_pure_native_video_audio(clip)` on every clip (failing fast with `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` on any retired `voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `voices`, locked `dialogue_track`, or `<Audio N>` token) and returns `{"voice_mode": "native", "voice_modes_summary": {"native": clip_count}}`.
3. Clean `_align_manifest_for_target_profile()` (`L1379-1451`):
   - Call `assert_pure_native_video_audio(clip)` on every clip.
   - Remove all `clip_locked`, `clip_voice_swap`, `precision_override`, and `voice_references` branches; pass `has_voices=False` unconditionally to `build_expected_summary_task_tags()`.
   - Detect talking clips strictly via `str(clip.get("dialogue_mode") or "").lower() == "dialogue_allowed"` OR non-empty `clip.get("dialogue_turns")` OR `<d>` tag in `clip.get("prompt")`. Strip `r34l1sm` on talking clips; preserve/inject `r34l1sm` on silent photorealistic clips (`realism_30step`).
4. Clean `stage_episode_colab_notebook()` (`L1564-1620, 1728-1780`):
   - Delete `from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled` and the entire `is_dialogue_track_locked` assembly block.
   - Delete the `VOICE_SWAP_EMPTY_DIALOGUE` loop.
   - Run `_validate_episode_pure_native_audio(staged_episode_doc)` on both draft manifests and GCS-loaded manifests (`RETIRED_VOICE_MODE` fail-fast).
   - Remove `stage2_voice_swap_backends`, `room_acoustics_summary`, `voice_ref_advisories`, `perceptual_verification_required`, `perceptual_verification_status`, and `precision_override_turbo_advisory` from the return dict; emit `"voice_mode": "native"` and `"voice_modes_summary": {"native": clip_count}`.
   - Preserve `_assert_episode_notebook_has_no_legacy_seed_vc_v1()` unchanged until Part 5 edits the tracked MiniMax notebooks.
5. Remove all 4 silent-preemption calls:
   - Delete `stop_episode_colab_autorun(wait_sec=2.0)` in `launch_episode_on_colab()` (`L2667`) and `launch_swap_on_colab()` (`L2843`).
   - Delete `stop_image_studio_colab_autorun(wait_sec=2.0)` in `launch_image_studio_on_colab()` (`L6812`).
   - Delete `stop_voice_studio_colab_autorun(wait_sec=2.0)` in `launch_voice_studio_on_colab()` (`L8017`).

**New Direct Studio Receipt & Shared 4-Plane Helpers:**
- `DIRECT_STUDIO_ACTIVE_PATH: str = "direct_studio/session/active.json"`
- `DIRECT_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`
- `parse_direct_studio_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]`: parses last valid JSON match (matching `parse_batch_receipt_from_output`).
- `_acquire_films_gpu_lock(...) -> Dict[str, Any]`: calls `platodoom.leases.acquire_colab_gpu_lock(...)`, translating `ColabGPUBusyError` into `FilmsError("COLAB_GPU_BUSY", exc.message, status_code=409, details=exc.details)` so all `platodoom/films.py` HTTP routes return HTTP `409 Conflict` automatically without editing `platodoom/films.py`.
- `_release_films_gpu_lock(session_id: Optional[str], *, pre_boot_abort: bool = False, terminal_verified: bool = False, reason: str = "", gcs: Any = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, ignore_local_lock_paths: Sequence[Path | str] = ()) -> Optional[Dict[str, Any]]`: safe wrapper around `platodoom.leases.release_colab_gpu_lock(...)`.

**4-Plane Lock Wiring Across All 5 Launch Functions (`autorun` AND `open_tab`):**
1. **`launch_episode_on_colab()` & `launch_swap_on_colab()`:**
   - Accept optional `adopt_gpu_session_id: Optional[str] = None` & `health_probe_fn: Optional[Callable] = None`.
   - Call `_acquire_films_gpu_lock(owner_entrypoint="launch_episode_on_colab"|"launch_swap_on_colab", notebook_name=..., launch_mode=eff_mode, phase="direct_episode"|"direct_swap", channel_id=channel_id, target_id=episode_id or job_id, remote_state_ref=DIRECT_STUDIO_ACTIVE_PATH, gcs=store._gcs(), env=eff_env, config=config, adopt_session_id=adopt_gpu_session_id, health_probe_fn=health_probe_fn)` **BEFORE** `_preflight_autorun_environment()` or `stage_*_colab_notebook(..., sync_to_drive=...)`!
   - Wrap preflight + staging/Drive-sync in `try ... except Exception: _release_films_gpu_lock(gpu_session_id, pre_boot_abort=True, ...); raise`.
   - For `autorun`: wrap `target_fn` inside a small lifecycle closure so BOTH the real `_run_selenium_colab_episode_worker` AND any injected test `worker_fn` release Plane 4 in `finally:` (`pre_boot_abort=True` if worker never triggered Colab Run All, `terminal_verified=True` if `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` confirmed `unassign_invoked is True`, else Planes 1–3 probe).
   - Inside `_run_selenium_colab_episode_worker()`: inspect `parse_direct_studio_receipt_from_output(combined_out)` BEFORE evaluating `dialogErrors` (so `runtime.unassign()` disconnect modals complete cleanly with `receipt` captured!), call `heartbeat_colab_gpu_lock(gpu_session_id)` during the monitor loop, and track `boot_triggered: bool` accurately.
2. **`launch_conditional_batch_on_colab()`:**
   - Change `_resolve_batch_colab_settings()` default `max_concurrent_sessions` from `3` → **`1`** (`L3092`), clamp effective `max_sessions = 1`, and remove the parallel multi-thread batch launch branch completely.
   - Inside `_BATCH_LAUNCH_MUTEX`:
     1. Acquire `colab_gpu_session.lock` (`LOCK_EX`) via a dedicated helper `acquire_colab_gpu_lock_if_demand(...)` OR run `_acquire_films_gpu_lock` / atomic check-and-acquire:
        - Probe all 4 planes FIRST (reusing Plane 2's `demand` dict — zero extra GCS roundtrips!).
        - If ANY plane (Plane 1, Plane 2 active lease or local lock, Plane 3 live vLLM, Plane 4 local lock) is busy → fail fast immediately with **`FilmsError("COLAB_GPU_BUSY", status_code=409, details=...)`** (zero silent preemption, zero `already_running` masking, zero Drive syncs!).
        - If ALL 4 planes are clear AND `eligible_targets` is empty → return `noop=True` (`0` Plane 4 lock written, `0` Drive syncs, `0` GPUs booted).
        - If ALL 4 planes are clear AND `eligible_targets` is non-empty → order `eligible_targets` strictly FIFO by `(earliest_queued_at, 0 if qk=="episodes" else 1)` (selecting strictly 1 queue for `open_tab`, sequential 1-at-a-time FIFO queue list for `autorun`), atomically write Plane 4 `colab_gpu_session.json` (`phase="batch_render"`, `launch_mode=eff_mode`, `remote_state_ref=f"queue/{first_qk}/"`), then acquire `batch_supervisor_<qk>.lock` (for `autorun`) and stage/sync (releasing Plane 4 with `pre_boot_abort=True` on any staging/Drive-sync/preflight exception!).
     2. Inside `_run_single_queue_supervisor()`:
        - Heartbeat Plane 4 during session execution.
        - After Session `N` finishes (`receipt` has `unassign_invoked=True` or worker aborted pre-boot): release Plane 4 (`_release_films_gpu_lock(cur_gpu_sid, pre_boot_abort=..., terminal_verified=..., gcs=gcs, env=env, ignore_local_lock_paths=(sup_lock_path,))`) **BEFORE** entering the `30–60 s` cooldown!
        - After cooldown (and confirming `rem_after_cd > 0`): **re-verify & re-acquire** the 4-Plane Lock (`ignore_local_lock_paths=(sup_lock_path,)`) BEFORE staging/launching Session `N+1`! If `ColabGPUBusyError` is raised after cooldown, halt cleanly with `error_code="COLAB_GPU_BUSY"` (zero second GPU boot!).
        - In sequential multi-queue mode (`episodes` then `swap`), Queue 1's supervisor releases Plane 4 upon completion, and Queue 2 acquires a fresh 4-Plane Lock before staging/launching!
3. **`launch_image_studio_on_colab()` & `launch_voice_studio_on_colab()`:**
   - Acquire 4-Plane Lock (`phase="image_studio"` / `"voice_studio"`, `remote_state_ref="image_studio/session/active.json"` / `"voice_studio/session/active.json"`, `launch_mode=eff_mode`) **BEFORE** `_preflight_autorun_environment()` or `stage_*_colab_notebook(..., sync_to_drive=...)`.
   - Release with `pre_boot_abort=True` on any preflight/staging/Drive-sync exception.
   - In `autorun` wrapper `_invoke_worker()`: pass `gpu_session_id` (only if `target_runner` accepts it or via `staged["gpu_lock_session_id"]`), heartbeat inside real Selenium workers, and release Plane 4 in `finally:` fenced by `gpu_session_id` (`terminal_verified=bool(isinstance(receipt, Mapping) and receipt.get("unassign_invoked") is True)`, `pre_boot_abort=not boot_triggered`, else Planes 1–3 probe).
4. The 4 module-level dicts (`_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, `_IMAGE_STUDIO_AUTORUN_STATE`, `_VOICE_STUDIO_AUTORUN_STATE`) remain strictly read-only UI/telemetry caches (`get_*_colab_autorun_status()`).

---

### Module 3: `platodoom/batch_orchestrator.py` — Sweep Removal, 1-GPU FIFO & 4-Plane Lock

**Removals (Mandatory — Zero Occurrences):**
1. Delete `"compile_timeout_sec"` from `DEFAULT_BATCH_ORCHESTRATOR_SETTINGS` (`L57`), `resolve_batch_orchestrator_config()` (`L165-173`), and all docstrings/comments.
2. Delete `_run_compile_sweep_once()`, `from platodoom.gemini_compiler import sweep_pending_compile_jobs`, both mid-loop re-sweep blocks (`L1020-1025`, `L1138-1144`), and the `compile_sweep_fn` invocation. Zero occurrences of `sweep_pending_compile_jobs` or `compile_timeout_sec` anywhere in the file!
3. Change `DEFAULT_BATCH_ORCHESTRATOR_SETTINGS["max_concurrent_sessions"]` from `3` → **`1`** (`L63`) and `resolve_batch_orchestrator_config()` default from `3` → **`1`** (`L191`). Enforce `max_sessions = 1` strictly under 1-GPU exclusivity and delete the `ThreadPoolExecutor(max_workers=2)` dual-GPU parallel launch block (`L1170-1188`).
4. Remove unused `from concurrent.futures import ThreadPoolExecutor` import once the dual-GPU block is deleted.

**Updated Control Flow (`run_batch_orchestrator_tick`):**
- **Retired `compile_only=True` Guard:** Immediately persist and return structured fail-fast receipt `{ok: False, status: "RETIRED_COMPILE_SWEEP", error_code: "SINGLE_OWNER_WEB_COMPILE", exit_code: 2, message: "Website prompt compilation is owned exclusively by platodoom/web_api.py (batch_orchestrator.py runs zero compile sweeps)."}` (zero LLM credentials needed, zero `gemini_compiler` import).
- **Step 1 — Local Overlap Guard:** Acquire non-blocking `batch_orchestrator.lock` (`LOCK_EX | LOCK_NB`). On overlap, return `SKIPPED_OVERLAP` (`exit_code=0`).
- **Step 2 — Smart Conditional Queue Pre-Check (`<= 3.0 s`):** Run `inspect_queues_demand(gcs, queue_scope=queue_scope)` + `reclaim_or_fail_expired_leases()` if `not dry_run` and `total_stale > 0`. If `targets` is empty, run terminal archiving and return `NOOP_EMPTY_QUEUES` (`exit_code=0`). If `dry_run=True`, return `DRY_RUN_READY` (`exit_code=0`, `max_concurrent_sessions=1`, `execution_plan` in `{"auto_continue", "sequential", "single"}`).
- **Step 3 — 4-Plane 1-GPU Lock + Strictly Sequential FIFO Execution:**
  - Helper `_acquire_orch_gpu_lock(target_qk, notebook_name)` calls `platodoom.leases.acquire_colab_gpu_lock(owner_entrypoint="batch_orchestrator", notebook_name=notebook_name, launch_mode="autorun", phase="phase3_video", target_id=f"{orch_run_id}_{target_qk}", remote_state_ref=f"queue/{target_qk}/", gcs=gcs, env=eff_env, config=eff_cfg, ignore_local_lock_paths=(lock_path,), health_probe_fn=health_probe_fn)`.
  - On `ColabGPUBusyError`: persist receipt `{ok: False, status: "COLAB_GPU_BUSY", error_code: "COLAB_GPU_BUSY", blocking_plane: exc.blocking_plane, holder: exc.holder, remediation: exc.remediation, details: exc.details, exit_code: 4, colab_sessions_launched: 0, launched_queues: [], message: str(exc)}` and return immediately (`0` Drive syncs, `0` browser boots, non-zero CLI exit `4`).
  - Order `targets` strictly sequentially FIFO via `_select_next_fifo_target()`.
  - For EACH session (single, sequential pair, `recheck_after_exit`, and `auto_continue`):
    1. Acquire 4-Plane Lock BEFORE `_preflight_autorun_environment()` / `_stage_one()` / `_execute_staged()`.
    2. On preflight or staging exception, call `release_colab_gpu_lock(gpu_sid, pre_boot_abort=True, reason="staging_or_preflight_failed", env=eff_env)`.
    3. After `_execute_staged()` exits, determine `terminal_verified = bool(isinstance(w_receipt, Mapping) and w_receipt.get("unassign_invoked") is True)` and release Plane 4 (`release_colab_gpu_lock(gpu_sid, pre_boot_abort=..., terminal_verified=terminal_verified, gcs=gcs, env=eff_env, config=eff_cfg, ignore_local_lock_paths=(lock_path,))`) **BEFORE** any cooldown or next queue!
    4. In `auto_continue`: enforce bounded `30–60 s` (`45.0 s` default) cooldown after `SESSION_SOFT_LIMIT_HANDOFF` / non-empty exit, preserve `3`-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`, and re-verify & re-acquire the 4-Plane Lock after cooldown before staging Session `N+1`! (If `COLAB_GPU_BUSY` occurs on Session `N+1`, return `COLAB_GPU_BUSY` receipt with `exit_code=4`.)

---

### Module 4: `platodoom/director_room.py` — Phase 1 → Phase 2 → Phase 3 GPU Handoff Seam

**Import Hygiene Invariant:** Keep top-level imports strictly pure stdlib + `platodoom.director_tools` + `platodoom.world_deltas`. Lazy-import `platodoom.leases`, `urllib.request`, and `platodoom.world_deltas.{execute_phase2_subbatches, compile_chapter_episode}` inside the handoff functions/methods below.

**New Functions & Methods:**

| Function / Method | Exact Signature | Responsibility & Fail-Fast Contract |
|---|---|---|
| `shutdown_phase1_colab_vllm_if_active` (module helper + method on `DirectorProductionRoom`) | `(*, endpoint_url: Optional[str] = None, bearer_token: Optional[str] = None, actor_session_slug: str = "director_phase1", env: Optional[Mapping[str, str]] = None, check_all_vllm_leases: bool = True, shutdown_timeout_sec: float = 6.0, health_unreachable_timeout_sec: float = 15.0, poll_interval_sec: float = 0.5, shutdown_fn: Optional[Callable] = None, health_probe_fn: Optional[Callable] = None) -> Dict[str, Any]` | Detects active Phase 1 Colab vLLM endpoint(s) (explicit `endpoint_url`, `self._resolved_provider.base_url` if `preset_id == "colab_supervisor"`, and/or non-offline/non-rotated records in `leases.list_all_endpoint_leases(env=env)` when `check_all_vllm_leases=True`). For each active endpoint: (1) issues authenticated `POST <origin>/v1/internal/shutdown` with `{"unassign_runtime": True, "reason": "phase1_to_phase2_handoff"}` (`timeout <= 6.0 s`); (2) polls `GET <origin>/health` (`<= 3.0 s`/probe) until unreachable within `<= 15.0 s`; (3) if `/health` remains live (`200`/`401`/`403`/`switching`) after `15.0 s`, raises **`DirectorRoomError("PHASE1_VLLM_SHUTDOWN_FAILED", ..., status_code=409)`** without marking offline or clearing Plane 4 (strictly blocking Phase 2 per EC-20!); (4) once `/health` unreachable is verified, calls `leases.mark_endpoint_forced_offline(ep_url, actor_session_slug=..., reason=..., env=env)` and releases Plane 4 if held by `phase == "vllm_serving"` (fenced by its `session_id`, `terminal_verified=True`). |
| `build_director_gpu_lock_hooks` (module helper + method) | `(*, gcs: Optional[Any] = None, env: Optional[Mapping[str, str]] = None, config: Optional[Mapping[str, Any]] = None, channel_id: Optional[str] = None, chapter_id: Optional[str] = None, launch_mode: str = "autorun", health_probe_fn: Optional[Callable] = None) -> GPULockHooks` | Delegates to `platodoom.leases.build_colab_gpu_lock_hooks(..., owner_entrypoint="director_room", channel_id=channel_id, target_id=chapter_id, ...)`. |
| `DirectorProductionRoom.handoff_phase1_to_phase2` | `(self, *, endpoint_url: Optional[str] = None, bearer_token: Optional[str] = None, shutdown_fn: Optional[Callable] = None, health_probe_fn: Optional[Callable] = None, health_unreachable_timeout_sec: float = 15.0, poll_interval_sec: float = 0.5) -> Dict[str, Any]` | Verifies `chapter.json` reached `"phase1_complete"` (fails fast `PHASE1_NOT_COMPLETE` otherwise), invokes `shutdown_phase1_colab_vllm_if_active(...)` (passing `self._resolved_provider` URL/token if `preset_id == "colab_supervisor"`), then verifies `leases.probe_colab_gpu_planes(...)` confirms Plane 3 is clear, and emits `"phase1_to_phase2_handoff"` event. |
| `DirectorProductionRoom.run_phase2_with_gpu_lock` | `(self, *, gcs_store: Any, image_studio_store: Any, wait_for_job_fn: Callable, shutdown_receipt_fn: Optional[Callable[[], str]] = None, compiler_kwargs: Optional[Mapping[str, Any]] = None, session_id: Optional[str] = None, health_probe_fn: Optional[Callable] = None, shutdown_fn: Optional[Callable] = None) -> Dict[str, Any]` | Runs `handoff_phase1_to_phase2(...)` first, constructs `hooks = self.build_director_gpu_lock_hooks(gcs=gcs_store, ...)`, and delegates to `world_deltas.execute_phase2_subbatches(self.workspace, gcs_store=gcs_store, image_studio_store=image_studio_store, wait_for_job_fn=wait_for_job_fn, gpu_lock_hooks=hooks, shutdown_receipt_fn=shutdown_receipt_fn, compiler_kwargs=compiler_kwargs, cancel_token=self.cancel_token, session_id=session_id)`. |
| `DirectorProductionRoom.run_phase3_with_gpu_lock` | `(self, *, gcs_store: Any, episode_id: Optional[str] = None, enqueue_fn: Optional[Callable] = None, compiler_kwargs: Optional[Mapping[str, Any]] = None, health_probe_fn: Optional[Callable] = None, commit_continuity: bool = True) -> Dict[str, Any]` | Builds `hooks = self.build_director_gpu_lock_hooks(gcs=gcs_store, ...)` and delegates to `world_deltas.compile_chapter_episode(self.workspace, gcs_store=gcs_store, episode_id=episode_id, director_repair_factory=lambda sid, shid: build_tier2_shot_director_repair_fn(self, scene_id=sid, shot_id=shid), gpu_lock_hooks=hooks, compiler_kwargs=compiler_kwargs, cancel_token=self.cancel_token, enqueue_fn=enqueue_fn, commit_continuity=commit_continuity)`. Guarantees `verify_phase3_episode_assets_locked()` executes BEFORE any GPU lock acquisition (`MISSING_PREREQUISITE_IMAGES` boots `0` GPUs!). |
| `DirectorProductionRoom.run_sequential_chapter_pipeline` | `(self, *, gcs_store: Any, image_studio_store: Any, wait_for_job_fn: Callable, shutdown_receipt_fn: Callable[[], str], enqueue_fn: Optional[Callable] = None, episode_id: Optional[str] = None, phase2_compiler_kwargs: Optional[Mapping[str, Any]] = None, phase3_compiler_kwargs: Optional[Mapping[str, Any]] = None, shutdown_fn: Optional[Callable] = None, health_probe_fn: Optional[Callable] = None) -> Dict[str, Any]` | Executes full strict sequential 3-phase flow: Phase 1 (`self.run()` if not already `phase1_complete`) → `run_phase2_with_gpu_lock(...)` → `run_phase3_with_gpu_lock(...)`. |

---

### Module 5: `curation/colab_server.py` — Port-8000 Supervisor Thinking Contract Fixes

1. **`resolve_vllm_model_parser_spec()` (`L449-456`):**
   - Change `deepseek_r1_distill` fallback `"supports_enable_thinking": True` → **`False`** so it matches `platodoom/catalog.py:7170` and Cell 1 catalog (`r1-*` always reasons and does NOT accept `enable_thinking`).
2. **`GET /v1/models` handler (`L7932-7971`):**
   - Emit BOTH `"reasoning": has_reas` AND **`"supports_enable_thinking": bool(p_spec.get("supports_enable_thinking", False))`** in every item of `models_data`, matching Cell 1 catalog and consumed by `platodoom/llm_providers.py:3185`.
3. **`_extract_caller_thinking_flag(payload: Dict[str, Any]) -> Optional[bool]` (`L4924-4951`):**
   - Retain precedence: (1) `enable_thinking` (`bool`), (2) `chat_template_kwargs.enable_thinking` (`bool`), (3) `thinking` (`bool` or `dict` with `enabled`/`type`).
   - Expand `reasoning_effort` (`str`):
     - Negative set → `False`: `{"none", "off", "disabled", "false", "0"}`
     - Positive set → `True`: `{"minimal", "low", "medium", "high", "xhigh", "max", "enabled", "true", "on"}`
   - Add nested `payload.get("reasoning")` support:
     - If `isinstance(reas, bool)` → return `reas`.
     - If `isinstance(reas, dict)`:
       - `isinstance(reas.get("enabled"), bool)` → return `bool(reas["enabled"])`.
       - `isinstance(reas.get("effort"), str)` → evaluate against the exact same positive/negative effort sets above (`minimal`/`low`/`medium`/`high`/`xhigh`/`max`/`enabled`/`true`/`on` → `True`; `none`/`off`/`disabled`/`false`/`0` → `False`).
       - `isinstance(reas.get("max_tokens"), int)` (and not `bool`) → `True` if `> 0` else `False`.
4. **`_normalize_openai_chat_request_for_vllm()` (`L5400-5425`):**
   - Pop `"reasoning"` alongside `("enable_thinking", "thinking", "prefer_batched")` AFTER `_extract_caller_thinking_flag(out)` translates it into `chat_template_kwargs["enable_thinking"]`.
   - If `"reasoning_effort"` is present and its lowercased string is NOT in standard OpenAI `("low", "medium", "high")` (e.g., `"minimal"`, `"xhigh"`, `"max"`, `"none"`, `"off"`, `"disabled"`, `"enabled"`, `"true"`, `"on"`), pop `"reasoning_effort"` after translating it to `chat_template_kwargs["enable_thinking"]` so upstream `vLLM`/`llama-server` Pydantic validators never reject extended effort strings with HTTP 400/422.

---

### Module 6: `curation/api_client.py` — Remove Hardcoded `enable_thinking=False` & Compile Read Timeout

1. **`VLLMMultiLoRAClient.__init__()` (`L2963-2975`) & `VLLMUnifiedClient.__init__()` (`L3161-3175`):**
   - Change `timeout: int = 120` → **`timeout: Optional[float] = None`**.
   - `_open_http_request(request, timeout=self.timeout)` (`L93-128`) already maps `timeout=None` → `httpx.Timeout(None, connect=10.0)` (bounded `10.0 s` TCP/TLS connect, unbounded compile read deadline).
   - Keep `health_check()` (`timeout=5`) and `list_models()` (`timeout=10`) strictly bounded.
2. **`VLLMMultiLoRAClient.chat_completion()` (`L3024-3095`):**
   - Change `enable_thinking: bool = False` → **`enable_thinking: Optional[bool] = None`**, and add optional `reasoning_effort: Optional[str] = None`, `reasoning: Optional[Dict[str, Any]] = None`.
   - Remove hardcoded `"chat_template_kwargs": {"enable_thinking": enable_thinking}` from the base payload dict.
   - Only attach `"chat_template_kwargs": {"enable_thinking": bool(enable_thinking)}` when `enable_thinking is not None`.
   - Only attach `"reasoning_effort": str(reasoning_effort)` when `reasoning_effort is not None` and `"reasoning": dict(reasoning)` when `isinstance(reasoning, Mapping)`.
   - Note: `probe_colab_qwen_endpoint()` (`L2066`) is a bounded `max_tokens=16` readiness warmup probe (not compilation), so it retains its bounded probe timeout (`timeout_sec=5.0`).

---

### Module 7: `scripts/provision_colab_serving.py` — `1800.0 s` Idle Default & 4-Plane Provisioning Lock

1. **Cell 6 Default `PLATODOOM_CELL6_MAX_IDLE_SEC = "1800.0"` (`L3616`, comment `L3849`):**
   - Replace:
     ```python
     _max_idle_sec = max(0.0, float(os.environ.get("PLATODOOM_CELL6_MAX_IDLE_SEC") or "0.0"))
     ```
     with:
     ```python
     _raw_max_idle_env = os.environ.get("PLATODOOM_CELL6_MAX_IDLE_SEC")
     _max_idle_sec = max(
         0.0,
         float(_raw_max_idle_env.strip() if (_raw_max_idle_env is not None and _raw_max_idle_env.strip()) else "1800.0"),
     )
     ```
   - Verify truth table: unset → `1800.0` (`30 min`); `""` → `1800.0`; `"0"` / `"0.0"` → `0.0` (explicit opt-in disable); `"0.25"` → `0.25` (preserves `test_fs044_part1_colab_active_serving.py:829`).
   - Update comment at `L3849` from `(disabled by default: 0.0)` to `(default 1800.0s / 30 min; set 0.0 to opt out)`.
2. **Optional GCS Resolution Helper for 4-Plane Lock (`_build_optional_gcs_store_for_4plane_lock`):**
   - If explicit `gcs` object is passed, use it directly.
   - Otherwise, check `_resolve_configured_gcs_bucket_and_project(project_root)`: if a bucket is configured AND real GCS credentials exist on disk / ADC (without raising on missing credentials in offline/vLLM-only unit tests), instantiate `FilmsGCSStore`; otherwise return `None` (Planes 2 local flocks + Plane 3 vLLM leases/`/health` + Plane 4 lockfile ALWAYS execute!).
3. **4-Plane Lock Gate on All Cold GPU Boot Entrypoints (Preserving Warm Reuse!):**
   - Helper `_acquire_vllm_gpu_lock(*, launch_mode, effective_slug, model_alias, repo_dir, gcs=None, env=None, adopt_session_id=None, health_probe_fn=None) -> Dict[str, Any]` calling `platodoom.leases.acquire_colab_gpu_lock(owner_entrypoint="provision_colab_serving", notebook_name="serve_sandcastle_vllm.ipynb", launch_mode=launch_mode, phase="vllm_serving", target_id=effective_slug, remote_state_ref=f"vllm:{effective_slug}", gcs=eff_gcs, env=env, adopt_session_id=adopt_session_id, health_probe_fn=health_probe_fn)`.
   - **`prepare_manual_colab_notebook()` (`L6055`):** Acquire `_acquire_vllm_gpu_lock(launch_mode="open_tab", ...)` BEFORE synthesizing local `.ipynb` or syncing to Google Drive; release with `pre_boot_abort=True` on exception; include `"gpu_lock_session_id": lock_rec["session_id"]` in return payload.
   - **`spawn_directory_keepalive_daemon()` (`L5595`):** Acquire `_acquire_vllm_gpu_lock(launch_mode="autorun", ...)` BEFORE `subprocess.Popen(...)`, pass `PLATODOOM_GPU_LOCK_SESSION_ID = lock_sid` in `daemon_env`, and immediately transfer ownership via `leases.transfer_colab_gpu_lock_owner(lock_sid, expected_owner_pid=os.getpid(), new_owner_pid=int(proc.pid), env=env)`. If `Popen` fails, release with `pre_boot_abort=True`.
   - **`run_headless_colab_session()` (`L6351`):**
     - Read `adopt_sid = gpu_lock_session_id or os.environ.get("PLATODOOM_GPU_LOCK_SESSION_ID") or None`.
     - Acquire/adopt `_acquire_vllm_gpu_lock(launch_mode="autorun", adopt_session_id=adopt_sid, ...)` BEFORE booting Selenium browser (after `try_acquire_directory_lock` confirms this process is the launcher and not a follower).
     - Inside the keepalive loop, call `leases.heartbeat_colab_gpu_lock(gpu_sid, remote_state_ref=ep_url)` alongside registry heartbeats.
     - On SIGTERM / idle TTL expiry (after `_request_remote_colab_shutdown` + `mark_endpoint_offline`), call `leases.release_colab_gpu_lock(gpu_sid, terminal_verified=remote_ok, reason=unassign_reason)`.
     - In `finally:`, if `registered_rec is None` (pre-boot abort before endpoint came online), call `leases.release_colab_gpu_lock(gpu_sid, pre_boot_abort=True, reason="headless_pre_boot_abort")`.
   - **`ensure_colab_serving_endpoint()` (`L8690`):**
     - **Steps 1–2 (`new_gpu=False` warm reuse / follower attach):** UNCHANGED — borrowing an already-live matching vLLM endpoint NEVER acquires a new Plane 4 lock and NEVER self-blocks!
     - **Step 5 (cold GPU provisioning, including `new_gpu=True`):** Gate the in-process headless branch (`sync_serve_notebook_to_google_drive` + `run_headless_colab_session`) AND the `spawn_directory_keepalive_daemon` branch BEFORE Drive sync / browser boot (`spawn_directory_keepalive_daemon` handles its own atomic acquire+transfer; in-process branch acquires before Drive sync and passes `gpu_lock_session_id` into `run_headless_colab_session`, releasing with `pre_boot_abort=True` on failure!).
   - **CLI `main()` (`L9810, L9985, L10095`):**
     - Gate `--sync-notebook` with `_acquire_vllm_gpu_lock(launch_mode="open_tab", ...)` BEFORE `sync_serve_notebook_to_google_drive()` (release with `pre_boot_abort=True` on sync exception).
     - Gate `--keepalive-daemon` BEFORE Drive sync / `run_headless_colab_session` (adopting `PLATODOOM_GPU_LOCK_SESSION_ID` when spawned by `spawn_directory_keepalive_daemon()`).
     - Catch `platodoom.leases.ColabGPUBusyError` explicitly in `main()`, print structured JSON `{"ok": False, "error": str(exc), "error_code": "COLAB_GPU_BUSY", "blocking_plane": exc.blocking_plane, "holder": exc.holder, "remediation": exc.remediation}` to `stderr`, and return exit code **`4`** (non-zero!).
   - **`terminate_directory_daemon()` (`L1726-1868`):**
     - After `_request_remote_colab_shutdown` + `mark_endpoint_offline`, inspect Plane 4 (`leases.inspect_colab_gpu_lock()`): if Plane 4 holds `phase == "vllm_serving"` (matching `target_id == effective_slug` or `owner_pid == pid`), call `leases.release_colab_gpu_lock(cur_sid, terminal_verified=bool(remote_shutdown.get("ok")), reason=f"terminate_directory_daemon:{effective_slug}")`!

---

### Module 8: `notebooks/serve_sandcastle_vllm.ipynb` — Deterministic Regeneration

- NEVER hand-edit `.ipynb` JSON!
- Regenerate strictly via:
  ```python
  from pathlib import Path
  from scripts.provision_colab_serving import render_checked_in_serve_notebook_bytes
  nb_bytes = render_checked_in_serve_notebook_bytes()
  Path("notebooks/serve_sandcastle_vllm.ipynb").write_bytes(nb_bytes)
  ```
- Guarantees 100% byte parity with `curation/colab_server.py` (Cell 4), `scripts/provision_colab_serving.py` (Cells 1–6 including `PLATODOOM_CELL6_MAX_IDLE_SEC = "1800.0"`), valid AST on every code cell, `"outputs": []`, `"execution_count": null`, and full green pass on existing notebook parity tests (`test_fs029`, `test_fs032`, `test_fs044_part1`).

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph

```mermaid
flowchart LR
    M1["1. platodoom/leases.py\n(4-Plane Lock Engine)"]
    M2["2. platodoom/films_colab.py\n(5 Launchers + Pure Native Cleanup)"]
    M3["3. platodoom/batch_orchestrator.py\n(Sweep Removal + 1-GPU + 4-Plane Lock)"]
    M4["4. platodoom/director_room.py\n(Phase 1->2->3 GPU Handoff)"]
    M5["5. curation/colab_server.py\n(Thinking Contract + /v1/models)"]
    M6["6. curation/api_client.py\n(No enable_thinking=False / No 120s Read Timeout)"]
    M7["7. scripts/provision_colab_serving.py\n(1800.0s Idle Default + 4-Plane Gate)"]
    M8["8. notebooks/serve_sandcastle_vllm.ipynb\n(Regenerated from M5 + M7)"]
    M9["9. tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py\n(Live Multi-Process & HTTP Verification)"]

    M1 --> M2
    M1 --> M3
    M1 --> M4
    M1 --> M7
    M2 --> M3
    M5 --> M8
    M7 --> M8
    M1 & M2 & M3 & M4 & M5 & M6 & M7 & M8 --> M9
```

### 3.2 Implementation Execution DAG (Sequential Waves vs. Parallelizable Independent Units)

Because Stage 3 has a single implementer (`architecture-implementer`) in one worktree, the DAG below defines the exact topological wave order so every upstream contract exists before downstream callers integrate it, and identifies independent tracks cleanly:

- **Wave 1 — Core Foundations (2 Independent Tracks):**
  - **Track 1A (`platodoom/leases.py`):** Implement `ColabGPUBusyError`, Plane 1–4 concurrent probe engine (`<= 4.0 s`), `acquire_colab_gpu_lock`, `heartbeat_colab_gpu_lock`, `transfer_colab_gpu_lock_owner`, `release_colab_gpu_lock`, `inspect_colab_gpu_lock`, and `build_colab_gpu_lock_hooks`.
  - **Track 1B (`curation/colab_server.py` + `curation/api_client.py`):** Fix `deepseek_r1_distill` `supports_enable_thinking: False`, `GET /v1/models` dual fields, `_extract_caller_thinking_flag` (`minimal`/`xhigh`/`max`/nested `reasoning`), `_normalize_openai_chat_request_for_vllm` sanitization; remove `enable_thinking: bool = False` & `timeout: int = 120` defaults on `VLLMMultiLoRAClient` / `VLLMUnifiedClient`.

- **Wave 2 — Control-Plane Consumers (Depends on Track 1A; Track 2C also feeds Wave 3):**
  - **Track 2A (`platodoom/films_colab.py`):** Remove legacy `voice_swap`/`dialogue_assembler`/`precision_override` hooks, add `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` parser, remove all 4 silent-preemption `stop_*_colab_autorun` calls, wire all 5 `launch_*_on_colab` functions (`autorun` + `open_tab`) to `platodoom/leases.py`, enforce `max_concurrent_sessions = 1` sequential FIFO and cooldown Plane 4 release/re-acquire.
  - **Track 2B (`platodoom/director_room.py`):** Add `shutdown_phase1_colab_vllm_if_active`, `build_director_gpu_lock_hooks`, `handoff_phase1_to_phase2`, `run_phase2_with_gpu_lock`, `run_phase3_with_gpu_lock`, and `run_sequential_chapter_pipeline` (strictly lazy imports!).
  - **Track 2C (`scripts/provision_colab_serving.py`):** Set default `PLATODOOM_CELL6_MAX_IDLE_SEC = "1800.0"`, wire 4-Plane Lock gates + Parent→Daemon PID handoff + `terminate_directory_daemon()` Plane 4 release + CLI `ColabGPUBusyError` exit code `4` (preserving warm reuse).

- **Wave 3 — Downstream Orchestrator & Deterministic Notebook Regeneration (Depends on Tracks 1B, 2A, 2C):**
  - **Track 3A (`platodoom/batch_orchestrator.py`):** Depends on Track 1A + Track 2A. Delete Step 2 (`sweep_pending_compile_jobs`, `compile_timeout_sec`) and dual-GPU `ThreadPoolExecutor(max_workers=2)`, enforce `max_concurrent_sessions = 1` sequential FIFO, wire 4-Plane Lock (`ignore_local_lock_paths=(lock_path,)`, `COLAB_GPU_BUSY` exit `4`, release/re-acquire across `auto_continue` cooldowns).
  - **Track 3B (`notebooks/serve_sandcastle_vllm.ipynb`):** Depends on Track 1B (`curation/colab_server.py`) + Track 2C (`scripts/provision_colab_serving.py`). Regenerate deterministically via `render_checked_in_serve_notebook_bytes()` and verify valid AST + `"outputs": []` + zero parity drift.

- **Wave 4 — Live Runtime Verification & Regression Gate (Depends on Waves 1–3):**
  - Write and execute `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py`.
  - Run full regression checks on Parts 1–3 (`tests/test_fs050_part1_*.py`, `tests/test_fs050_part2_*.py`, `tests/test_fs050_part3_*.py`) and notebook parity tests (`tests/test_fs029_native_engine_lifecycle_no_timers.py`, `tests/test_fs044_part1_colab_active_serving.py`).
  - Run static hygiene checks: `0` new files under `platodoom/`, `0` edits to forbidden Parts 5–7 files, `0` occurrences of `sweep_pending_compile_jobs` / `compile_timeout_sec` in `platodoom/batch_orchestrator.py`, `0` occurrences of `dialogue_assembler` / `voice_swap` staging in `platodoom/films_colab.py`, and `0` `enable_thinking=False` overrides in `VLLMMultiLoRAClient.chat_completion`.

---

## 4. Measurable `{correct required outputs}` & `{sufficient}` Verification Matrix

`architecture-implementer` MUST verify every item below against live processes, real OS `fcntl.flock` locks, and live loopback HTTP servers in `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py`:

| Verification ID | Live Runtime Scenario | Required Observable Output (`{correct required outputs}`) |
|---|---|---|
| **V-01** | **Real Multi-Process `fcntl.flock` Plane 4 Race:** Spawn 2+ independent Python subprocesses simultaneously targeting `acquire_colab_gpu_lock()` / `films_colab.launch_*_on_colab()` in the same `PLATODOOM_HOME`. | Strictly `1` winner writes `0o600` `colab_gpu_session.json` with all 12 schema fields; every loser fails fast with `COLAB_GPU_BUSY` (`HTTP 409`, `blocking_plane="plane4_local_lock"`, `0` Drive syncs, `0` browser boots). |
| **V-02** | **All 7 Entrypoints × Both Modes (`autorun` & `open_tab`) Across Planes 1, 2, 3, 4:** Test `launch_episode_on_colab`, `launch_swap_on_colab`, `launch_conditional_batch_on_colab`, `launch_image_studio_on_colab`, `launch_voice_studio_on_colab`, `run_batch_orchestrator_tick`, and `scripts/provision_colab_serving.py` (`prepare_manual_colab_notebook`, `spawn_directory_keepalive_daemon`, CLI `--sync-notebook` / `--keepalive-daemon`). | Every entrypoint rejects immediately (`<= 4.0 s`) with `COLAB_GPU_BUSY` (`FilmsError` `409` or CLI exit `4`) naming exact `blocking_plane`, `holder`, and `remediation` for: Plane 1 live `image_studio`/`voice_studio`/`direct_studio` `active.json` (`<= 45 s`); Plane 2 unexpired GCS lease across `queue/episodes/`, `queue/swap/`, `platodoomsocial/queue/` OR held `batch_orchestrator.lock` / `batch_supervisor_*.lock`; Plane 3 live loopback `/health` (`200` AND `401` auth-protected!); and Plane 4 live lockfile. Zero Drive syncs; zero browser boots; zero silent preemption. |
| **V-03** | **Dead/Zombie PID Reclaim Invariant (EC-20):** Write `colab_gpu_session.json` with a dead `owner_pid`: (a) while remote Plane 1 (`active.json` `<= 45 s`), Plane 2 (active lease), or Plane 3 (live `/health`) is live; (b) after all remote planes are offline/clear. | (a) Rejects with `COLAB_GPU_BUSY` naming the exact live remote `blocking_plane` AND preserves `colab_gpu_session.json` untouched; (b) marks unreachable `0`-lease Plane 3 endpoint offline via `mark_endpoint_forced_offline()` and cleanly reclaims `colab_gpu_session.json` (`reclaimed_stale_lock=True`). |
| **V-04** | **Fenced Release & `open_tab` Lifecycle:** Attempt `release_colab_gpu_lock(wrong_sid)`; attempt release without `pre_boot_abort` while Plane 1 is still live; verify `open_tab` blocks rapid second launch within grace window and reclaims immediately once Plane 1 `active.json` reports `offline` (`updated_at >= acquired_at`). | Foreign `session_id` rejected (`released=False`); live remote blocks premature clear (`released=False`); verified `offline` or `pre_boot_abort=True` clears lockfile cleanly. |
| **V-05** | **Phase 1→2→3 Handoff (`director_room.py` + `world_deltas.py` + live loopback `/v1/internal/shutdown` & `/health`):** (a) Phase 1 vLLM `/health` stays `200` after `POST /v1/internal/shutdown`; (b) `/v1/internal/shutdown` stops `/health` cleanly, then Phase 2 runs via `build_director_gpu_lock_hooks()` and releases after `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON`, then Phase 3 fails fast on missing GCS PNG (`MISSING_PREREQUISITE_IMAGES`, `0` locks acquired) and succeeds when 100% GCS assets exist. | (a) Raises `DirectorRoomError("PHASE1_VLLM_SHUTDOWN_FAILED", 409)` blocking Phase 2; (b) marks vLLM offline, clears Plane 4, enforces Phase 2 `phase2_image` lock + verified release, enforces Phase 3 pre-flight lock before `phase3_video` lock. |
| **V-06** | **Batch Orchestrator Cleanup & Cooldown Re-Verification (`batch_orchestrator.py`):** Source-code + runtime audit. | `0` occurrences of `sweep_pending_compile_jobs` or `compile_timeout_sec` in `platodoom/batch_orchestrator.py`; `compile_only=True` returns `SINGLE_OWNER_WEB_COMPILE` (`exit_code=2`); `max_concurrent_sessions == 1`; mixed `episodes`+`swap` drains strictly sequentially FIFO; `auto_continue` releases Plane 4 before `30–60 s` cooldown, re-acquires after cooldown, and trips `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` after 3 zero-progress sessions. |
| **V-07** | **`films_colab.py` Pure Native Audio Cleanup & Direct Studio Receipt:** Source-code + runtime audit. | `0` imports/references to `dialogue_assembler` or `summarize_episode_voice_swap_staging` in `platodoom/films_colab.py`; legacy `voice_swap`/`precision_override`/`legacy_timbre`/`<Audio 1>` manifest fails fast with `RETIRED_VOICE_MODE` (`HTTP 400`); `parse_direct_studio_receipt_from_output()` parses `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`. |
| **V-08** | **Colab vLLM Thinking Contract, `1800.0 s` Idle Default & `curation/api_client.py`:** Live loopback `colab_server.py` HTTP server + notebook AST/JSON audit + `VLLMMultiLoRAClient` payload inspection. | `GET /v1/models` returns BOTH `"reasoning"` and `"supports_enable_thinking"` (with `deepseek_r1_distill` `supports_enable_thinking == False`); `_extract_caller_thinking_flag` maps `minimal`/`low`/`medium`/`high`/`xhigh`/`max` → `True`, `none`/`off` → `False`, and nested `{"reasoning": {"effort": "xhigh"}}` / `{"reasoning": {"enabled": False}}` / `{"reasoning": {"max_tokens": 512}}`; `_normalize_openai_chat_request_for_vllm` strips `"reasoning"` and extended `reasoning_effort`; `notebooks/serve_sandcastle_vllm.ipynb` passes `ast.parse` on all code cells, has `"outputs": []`, matches `render_checked_in_serve_notebook_bytes()`, and Cell 6 defaults `PLATODOOM_CELL6_MAX_IDLE_SEC` to `1800.0` (with `"0.0"` opt-out working); `VLLMMultiLoRAClient.chat_completion()` omits `chat_template_kwargs.enable_thinking` by default and defaults `timeout=None`. |
| **V-09** | **Non-Regression & Manifest Hygiene:** Run Parts 1–3 test suites, notebook parity tests (`test_fs029`, `test_fs044_part1`), and git diff file check. | 100% pass on Parts 1–3 + notebook parity tests; `0` new files under `platodoom/`; `0` edits to any forbidden Parts 5–7 file. |

