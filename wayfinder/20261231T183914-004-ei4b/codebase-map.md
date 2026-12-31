# FS-050 Part 4 Codebase & Dataflow Map

**Run ID:** `20261231T183914-004-ei4b`  
**Branch:** `agent/codebase-mapper-20261231T183914-004-ei4b`  
**Authoritative Spec:** `functional_specification_050.md` — **PART 4 OF 7 ONLY** (`§3.4 [films_colab]`, `§3.6.2 [vLLM/curation]`, `§3.6.3 [batch_orchestrator]`, `§3.7.1`, `§3.7.2`, `B-06`, `B-08`, `B-09`, `EC-20`, `EC-21`)  
**Authoritative Glossary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 0. Strict Part 4 Scope & Boundary Lock

This codebase builds on merged **FS-050 Parts 1–3** (`ec8f06e` on `main`). Part 4 owns **strictly** the local Colab control plane, Cross-Process 4-Plane 1-GPU Exclusivity Lock, Phase 1→2→3 GPU handoff seam, `batch_orchestrator.py` sweep removal, `films_colab.py` legacy voice staging cleanup, and Colab vLLM supervisor thinking + `1800.0 s` idle fixes.

### In-Scope Target Files (8 Editable Application Files)
1. `platodoom/leases.py` — Houses the new **Cross-Process 4-Plane 1-GPU Exclusivity Lock** engine (ZERO new runtime `.py` files under `platodoom/` so `RUNTIME_BUNDLE_MANIFEST` stays 100% synced without touching `bundle.py` or `bin/platodoom.mjs`).
2. `platodoom/films_colab.py` — Replaces the 4 isolated in-memory dicts as launch gates with the shared 4-Plane Lock across all 5 `launch_*_on_colab()` functions (both `autorun` and `open_tab`), removes legacy `voice_swap`/`dialogue_assembler`/`precision_override` staging & enforces `RETIRED_VOICE_MODE`, adds `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` parsing + fenced Plane 4 teardown, and enforces `max_concurrent_sessions = 1`.
3. `platodoom/batch_orchestrator.py` — Removes Step 2 (`sweep_pending_compile_jobs`) and `compile_timeout_sec` completely, defaults/enforces `max_concurrent_sessions = 1` (strict sequential FIFO across `episodes` & `swap`), and binds `run_batch_orchestrator_tick()` to the 4-Plane Lock (with Plane 4 release & cooldown re-verification across `auto_continue` sessions).
4. `platodoom/director_room.py` — Adds the Phase 1 → Phase 2 → Phase 3 sequential GPU handoff coordinator binding optional Phase 1 Colab vLLM teardown (`POST /v1/internal/shutdown` → `/health` unreachable `<= 15 s` → `mark_endpoint_forced_offline()` → Plane 4 clear) and `platodoom/world_deltas.py`'s existing `GPULockHooks` directly to `platodoom/leases.py`'s 4-Plane Lock.
5. `curation/colab_server.py` — Fixes `GET /v1/models` to export both `"reasoning"` and `"supports_enable_thinking"` (plus fixes `deepseek_r1_distill` fallback `supports_enable_thinking: False` to match `platodoom/catalog.py`), and updates `_extract_caller_thinking_flag()` + `_normalize_openai_chat_request_for_vllm()` to map all positive efforts (`minimal`/`low`/`medium`/`high`/`xhigh`/`max`) and nested `reasoning` objects.
6. `curation/api_client.py` — Removes hardcoded `enable_thinking: bool = False` default and fixed `timeout: int = 120` compile read timeout on `VLLMMultiLoRAClient` / `VLLMUnifiedClient` (using `timeout: Optional[float] = None` → bounded `10.0 s` connect + unbounded read).
7. `scripts/provision_colab_serving.py` — Updates Cell 6 default `PLATODOOM_CELL6_MAX_IDLE_SEC` from `"0.0"` to `"1800.0"` (`30 min`; `"0.0"` opt-in only), gates all new Colab GPU provisioning entrypoints with the 4-Plane Lock (preserving warm reuse of an already-live matching vLLM server), and clears Plane 4 on `terminate_directory_daemon()` / pre-boot abort.
8. `notebooks/serve_sandcastle_vllm.ipynb` — Deterministically regenerated via `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()` so Cell 1, Cell 4 (single-sourced from `curation/colab_server.py`), and Cell 6 (`PLATODOOM_CELL6_MAX_IDLE_SEC = "1800.0"`) remain 100% byte-aligned.

### Strictly Deferred / Forbidden Files (Parts 5–7 — DO NOT EDIT in Part 4)
- **Zero new `.py` files** under `platodoom/` (strictly enforced to avoid manifest drift).
- **Do NOT edit:** `notebooks/MiniMax_H3_*.ipynb` (all 5 MiniMax notebooks), `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/world_deltas.py`.
- **Cross-Part Compatibility Note (Part 4 vs Part 5):** Part 5 will update the 3 `{Direct Studio Notebook}`s to emit `direct_studio/session/active.json` and `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` and will remove legacy `voice_swap`/`Seed-VC v2` cells from the MiniMax notebooks. Therefore, in Part 4:
  - Plane 1 MUST inspect `direct_studio/session/active.json` cleanly when absent (`None` → not busy) and recognize live heartbeats (`<= 45.0 s`) when present.
  - `films_colab.py` MUST NOT add a staging check that rejects the unmodified Part 4 tracked `MiniMax_H3_*.ipynb` templates for still containing Seed-VC v2 cells (keep `_assert_episode_notebook_has_no_legacy_seed_vc_v1` as-is until Part 5 removes voice_swap from those notebooks).

---

## 1. Current Project Shape & Entry Points

### Directory Structure (Relevant Subsystems)
```text
platodoom-cli/
├── platodoom/
│   ├── leases.py                  # Atomic per-endpoint vLLM lease registry (1,221 LOC) -> HOST FOR 4-PLANE LOCK
│   ├── films_colab.py             # Direct Studio, Batch, Image Studio, Voice Studio Colab launchers (8,128 LOC)
│   ├── batch_orchestrator.py      # Off-GPU cron/on-demand FIFO batch orchestrator & CLI (1,508 LOC)
│   ├── batch_queue.py             # GCS FIFO queue storage & <=3s covering-index demand scanner (3,724 LOC)
│   ├── director_room.py           # Phase 1 Parallel Live Director Production Room (3,131 LOC, merged Part 3)
│   ├── world_deltas.py            # Phase 2 sub-batch engine, GPULockHooks, Phase 3 pre-flight lock (2,420 LOC, merged Part 3)
│   ├── image_studio.py            # Qwen-Image-2.1 store & image_studio/session/active.json (2,183 LOC)
│   ├── voice_studio.py            # Standalone VoxCPM2/Qwen3-TTS store & voice_studio/session/active.json (6,187 LOC)
│   ├── channels.py                # Episode manifest validation, assert_pure_native_video_audio, RefRegistry (14,812 LOC)
│   ├── llm_providers.py           # Universal provider registry & probe_colab_supervisor_capabilities() (6,511 LOC)
│   ├── config.py                  # 5-level config store, atomic_write_json, resolve_user_platodoom_home (1,166 LOC)
│   ├── catalog.py                 # SSOT 20-model catalog & resolve_vllm_model_parser_spec() (8,854 LOC)
│   ├── films.py                   # Localhost Studio HTTP server & FilmsError(status_code) (35,096 LOC — READ-ONLY)
│   ├── cli.py                     # CLI dispatcher (`platodoom batch` -> run_batch_cli) (READ-ONLY)
│   └── bundle.py                  # 202-entry RUNTIME_BUNDLE_MANIFEST (READ-ONLY; synced with bin/platodoom.mjs)
├── curation/
│   ├── colab_server.py            # Port-8000 Dual-Engine Supervisor (single-source for Cell 4) (8,680 LOC)
│   └── api_client.py              # _open_http_request, probe_colab_health, VLLMMultiLoRAClient (3,634 LOC)
├── scripts/
│   ├── provision_colab_serving.py # Colab vLLM provisioning, Cell 1-6 generators, Keep-Alive Daemon (10,118 LOC)
│   └── batch_cron_orchestrator.py # Standalone cron / on-demand wrapper calling run_batch_orchestrator_tick() (163 LOC)
└── notebooks/
    └── serve_sandcastle_vllm.ipynb # 7-cell vLLM/llama.cpp notebook rendered from colab_server.py + provision_colab_serving.py
```

### Active Colab GPU Launch Entry Points (All Must Obey 4-Plane Lock)
| Entry Point | File & Lines | Modes | Current Concurrency Gate (Flawed) |
|---|---|---|---|
| `launch_episode_on_colab()` | `platodoom/films_colab.py:2548-2712` | `open_tab`, `autorun` | In-memory `_AUTORUN_STATE` (`_AUTORUN_LOCK`); **silently preempts** prior worker via `stop_episode_colab_autorun(wait_sec=2.0)` (`L2667`); `open_tab` has **zero** gate. |
| `launch_swap_on_colab()` | `platodoom/films_colab.py:2715-2890` | `open_tab`, `autorun` | Same in-memory `_AUTORUN_STATE`; **silently preempts** prior worker (`L2843`); `open_tab` has **zero** gate. |
| `launch_conditional_batch_on_colab()` | `platodoom/films_colab.py:5264-5725` | `open_tab`, `autorun` | In-memory `_BATCH_AUTORUN_STATE` + per-queue flock `batch_supervisor_{episodes,swap}.lock`; defaults `max_concurrent_sessions=3` (`L3092`); `open_tab` has **zero** cross-plane gate; ignores Planes 1/3/4. |
| `launch_image_studio_on_colab()` | `platodoom/films_colab.py:6715-6918` | `open_tab`, `autorun` | In-memory `_IMAGE_STUDIO_AUTORUN_STATE`; **silently preempts** prior Image Studio worker (`L6812`); ignores Planes 1/2/3/4; `open_tab` has **zero** gate. |
| `launch_voice_studio_on_colab()` | `platodoom/films_colab.py:7917-8128` | `open_tab`, `autorun` | In-memory `_VOICE_STUDIO_AUTORUN_STATE`; **silently preempts** prior Voice Studio worker (`L8017`); ignores Planes 1/2/3/4; `open_tab` has **zero** gate. |
| `run_batch_orchestrator_tick()` | `platodoom/batch_orchestrator.py:580-1356` | headless/headed Selenium | Only holds `~/.platodoom/locks/batch_orchestrator.lock`; defaults `max_concurrent_sessions=3` (`L63,191`); allows 2-worker `ThreadPoolExecutor` (`L1170`); ignores Planes 1/3/4; runs removed Step 2 compile sweep (`L684-775`). |
| `ensure_colab_serving_endpoint()` / `prepare_manual_colab_notebook()` / `spawn_directory_keepalive_daemon()` / `run_headless_colab_session()` | `scripts/provision_colab_serving.py:5595,6055,6351,8690,9985` | background daemon, manual tab, CLI `--keepalive-daemon` | Only checks per-directory `keepalive.lock` / `colab_keepalive.lock` and vLLM endpoint leases; ignores Planes 1, 2, and 4 (can boot a second GPU alongside Image Studio, Voice Studio, Direct Studio, or Batch!). |
| Phase 1→2→3 Pipeline Handoff | `platodoom/director_room.py:2607-2790` + `platodoom/world_deltas.py:1539,2157` | sequential 3-phase | `DirectorProductionRoom.run()` stops at `phase1_complete`; does NOT shut down optional Phase 1 Colab vLLM or provide a concrete 4-Plane `GPULockHooks` binding for Phase 2 & Phase 3. |

### Runtime Configuration State (Verified Already Merged from Part 1)
- `platodoom/config.py:61`: `DEFAULT_USER_CONFIG_SCHEMA["colab"]["max_concurrent_sessions"] = 1` (already `1`).
- `platodoom/config.py:201-214`: `DEFAULT_USER_CONFIG_SCHEMA["batch"]` already omits `compile_timeout_sec` (and lines `641,668,914` strip it on config load).
- **Stale overrides still remaining in Part 4 files:**
  - `platodoom/batch_orchestrator.py:57,165-173`: still defines `"compile_timeout_sec": 45.0` and clamps `PLATODOOM_BATCH_COMPILE_TIMEOUT_SEC` to `min(45.0, ...)`.
  - `platodoom/batch_orchestrator.py:63,191`: still defaults `max_concurrent_sessions` to `3`.
  - `platodoom/films_colab.py:3092`: still defaults `max_concurrent_sessions` to `3`.
  - `scripts/provision_colab_serving.py:3616` & `notebooks/serve_sandcastle_vllm.ipynb` Cell 6 L323: still default `PLATODOOM_CELL6_MAX_IDLE_SEC` to `"0.0"` (unlimited idle burn).

---

## 2. End-to-End Dataflow & Storage Map

### Local Filesystem Storage & Locks (`0o700` dirs / `0o600` files)
| Path | Owner Module | Current Purpose & Locking | Part 4 Role |
|---|---|---|---|
| `<user_platodoom_home>/leases/<sha24>.json` & `.lock` | `platodoom/leases.py:72-95,188-212` | Per-endpoint vLLM owner/borrower lease registry serialized by `fcntl.flock(LOCK_EX)`. Fallback read from `<workspace_home>/leases/` (`L87-96`). | **Plane 3 source** via `list_all_endpoint_leases()` + `mark_endpoint_forced_offline()`. |
| `<user_platodoom_home>/locks/colab_gpu_session.lock` & `.json` | **NEW in `platodoom/leases.py`** | **Does not exist yet.** | **Plane 4 cross-process exclusivity lock** (`fcntl.flock(LOCK_EX)` on `.lock`; `0o600` atomic JSON on `.json`). |
| `~/.platodoom/locks/batch_orchestrator.lock` & `batch_sessions.json` | `platodoom/batch_orchestrator.py:61,115-127,225-272` | Non-blocking `fcntl.flock(LOCK_EX\|LOCK_NB)` overlap guard for cron/on-demand ticks. | **Plane 2 local lock probe** (non-blocking flock check). |
| `<PLATODOOM_HOME>/locks/batch_supervisor_{episodes,swap}.lock` | `platodoom/films_colab.py:3161-3204` | Non-blocking per-queue supervisor flock acquired in `launch_conditional_batch_on_colab()`. | **Plane 2 local lock probe** (non-blocking flock check). |
| `<project_root>/.sandcastle/colab_keepalive.lock` & `<PLATODOOM_HOME>/sessions/<slug>/keepalive.lock` | `scripts/provision_colab_serving.py:1268-1365` | Per-directory / per-session Keep-Alive Daemon lock & PID registry. | Preserved for per-session daemon tracking; Plane 4 guards global 1-GPU exclusivity. |
| `~/.platodoom/films/director/<channel_id>/<chapter_id>/...` & `channel_continuity.json` | `platodoom/director_tools.py`, `director_room.py`, `world_deltas.py` | Local atomic OCC chapter workspace (`chapter.json`, `entities.json`, `world_deltas.json`, `scenes/`, `shots/`, `visual_briefs/`). | Consumed by Phase 1→2→3 GPU handoff seam. |

### GCS `{GCS Single Source of Truth}` Objects & Prefixes
| GCS Path / Prefix | Owner Module | Current Schema / Semantics | Part 4 Plane / Seam |
|---|---|---|---|
| `image_studio/session/active.json` | `platodoom/image_studio.py:57,151-161,1256-1340` | JSON `{session_id, state, updated_at, started_at, active_job_id, ...}`. Live states: `("booting", "downloading_model", "loading_pipeline", "ready", "generating", "shutting_down")`; terminal: `("offline", "error")`. Stale TTL: **`45.0 s`** (`SESSION_STALE_AFTER_SEC`). | **Plane 1** parallel read. Busy iff live state AND `age_sec <= 45.0`. |
| `voice_studio/session/active.json` | `platodoom/voice_studio.py:74,83,283-295,4466-4550` | JSON `{session_id, state, updated_at, started_at, active_job_id, ...}`. Live states: `("booting", "installing_deps", "downloading_models", "loading_model", "ready", "synthesizing", "cleaning_audio", "transcribing", "training_lora", "shutting_down")`; terminal: `("offline", "error")`. Stale TTL: **`45.0 s`**. | **Plane 1** parallel read. Busy iff live state AND `age_sec <= 45.0`. |
| `direct_studio/session/active.json` | **NEW (reader in Part 4 `leases.py`; notebook emitters in Part 5)** | JSON `{session_id, worker_token, notebook_name, channel_id, target_id, state, updated_at, started_at, ...}`. Terminal states: `("offline", "error", "completed", "cancelled", "stopped")`; any non-terminal state (e.g. `"booting"`, `"running"`, `"rendering"`, `"shutting_down"`) with `age_sec <= 45.0` is live. | **Plane 1** parallel read (missing object = idle). |
| `queue/episodes/`, `queue/swap/`, `platodoomsocial/queue/` | `platodoom/batch_queue.py:54,996-1105` | Hot FIFO tickets scanned via `inspect_queues_demand(gcs, queue_scope="all")` (`<= 3.0 s`, up to 3 parallel `list_objects(..., delimiter="/")`, `0` `get_json` reads). Counts unexpired `CLAIMED`/`RENDERING`/`POST_PROCESSING` leases (`lease_expires_epoch > now`) in `demand["episodes"]["active_leased_count"]` & `demand["swap"]["active_leased_count"]`. | **Plane 2** remote batch lease probe. |
| `refs/...`, `channels/<cid>/sets/...` | `platodoom/world_deltas.py:1866-2035` | Verified via `verify_phase3_episode_assets_locked()` (`head_object` `size_bytes > 0`) strictly before Phase 3 GPU lock acquisition. | **Phase 3 Pre-Flight Lock** (`MISSING_PREREQUISITE_IMAGES`, `0` GPUs booted). |

### Current Broken Dataflows (Root Causes to Fix in Part 4)
1. **4-Way Concurrency Split-Brain (`films_colab.py` + `batch_orchestrator.py` + `provision_colab_serving.py`):**
   - `films_colab.py` isolates state across 4 independent module globals (`_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, `_IMAGE_STUDIO_AUTORUN_STATE`, `_VOICE_STUDIO_AUTORUN_STATE`). Starting Image Studio, Voice Studio, Direct Episode/Swap, Batch, or Colab vLLM from another tab/route/process never checks the other 3 surfaces, causing simultaneous multi-GPU Colab boots and compute-unit burn.
   - Worse, `launch_episode_on_colab`, `launch_swap_on_colab`, `launch_image_studio_on_colab`, and `launch_voice_studio_on_colab` silently call `stop_*_colab_autorun(wait_sec=2.0)` to preempt an active local session instead of rejecting with `COLAB_GPU_BUSY` (`HTTP 409`).
   - All 5 `open_tab` modes sync Drive launchers without checking any lock plane.
2. **Duplicate Website Compile Sweep & Legacy Compile Timeout (`batch_orchestrator.py`):**
   - `run_batch_orchestrator_tick()` executes Step 2 (`sweep_pending_compile_jobs` at `L684-775`, plus re-sweeps inside `auto_continue` at `L1020-1025` and `recheck_after_exit` at `L1138-1144`), importing `platodoom.gemini_compiler` and applying a clamped `<= 45.0 s` `compile_timeout_sec` (`L57,165-173`). This violates §3.6.3 (single-owner compilation in `web_api.py`, `0` LLM credentials needed in `batch_orchestrator.py`, zero arbitrary compile timeouts).
3. **Legacy Video Voice Coupling Still Present in `films_colab.py`:**
   - Although Part 2 already updated `platodoom/channels.py:4254-4349` (`resolve_clip_voice_mode()` now calls `assert_pure_native_video_audio()` and raises `RETIRED_VOICE_MODE`), `platodoom/films_colab.py` still contains dead/coupled legacy scaffolding:
     - `summarize_episode_voice_swap_staging()` (`L1052-1161`) tracks `voice_swap`/`precision_override`/`legacy_timbre`, `stage2_voice_swap_backends` (`seed_vc_v2_official`/`rvc_v2`), `room_acoustics_summary`, `voice_ref_advisories`, and `perceptual_verification_required`.
     - `_align_manifest_for_target_profile()` (`L1400-1429`) branches on `precision_override`, `is_dialogue_track_locked()`, `voice_swap`, and `voice_references`.
     - `stage_episode_colab_notebook()` (`L1564-1620, 1728-1780`) imports `from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled`, runs a `VOICE_SWAP_EMPTY_DIALOGUE` check, and returns `precision_override_turbo_advisory` & legacy voice swap summaries.
4. **Colab vLLM Thinking Bugs & `0.0` Idle Default (`curation/colab_server.py`, `curation/api_client.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`):**
   - `curation/colab_server.py:7932-7971` (`GET /v1/models`) emits `"reasoning": has_reas` and **omits** `"supports_enable_thinking"` (and `L455` hardcodes `"supports_enable_thinking": True` on `deepseek_r1_distill` fallback, contradicting `platodoom/catalog.py:7170` & Cell 1 catalog where `r1-*` has `supports_enable_thinking: False`).
   - `curation/colab_server.py:4924-4951` (`_extract_caller_thinking_flag`) only recognizes `("low", "medium", "high", "enabled", "true", "on")` for `reasoning_effort` — **dropping** `"minimal"`, `"xhigh"`, `"max"` — and **completely ignores** nested `payload.get("reasoning")` objects (`{"effort": ...}` / `{"enabled": bool}`).
   - `curation/colab_server.py:5418` (`_normalize_openai_chat_request_for_vllm`) pops `("enable_thinking", "thinking", "prefer_batched")` after extracting thinking flag, but leaves nested `"reasoning"` dict in the payload forwarded to vLLM/llama-server (which should be popped after extraction so OpenRouter-style `{"reasoning": {"effort": "high"}}` never causes upstream HTTP 400).
   - `curation/api_client.py:2967,3032,3079,3165`: `VLLMMultiLoRAClient` and `VLLMUnifiedClient` default to `timeout: int = 120` (fixed read timeout) and `enable_thinking: bool = False` (forcing `"chat_template_kwargs": {"enable_thinking": False}` on every completion!).
   - `scripts/provision_colab_serving.py:3616` (and synced `notebooks/serve_sandcastle_vllm.ipynb` Cell 6 L323): `_max_idle_sec = max(0.0, float(os.environ.get("PLATODOOM_CELL6_MAX_IDLE_SEC") or "0.0"))` disables idle auto-unassign by default instead of **`1800.0 s`** (`30 min`).
5. **Unbound Phase 1→2→3 GPU Handoff Seam (`platodoom/director_room.py`):**
   - `DirectorProductionRoom.run()` (`L2607-2790`) finishes Phase 1 cleanly, and `platodoom/world_deltas.py` already defines `GPULockHooks` (`L99-108`), `execute_phase2_subbatches(..., gpu_lock_hooks=...)` (`L1539`), `verify_phase2_gpu_released(...)` (`L1348`), and `compile_chapter_episode(..., gpu_lock_hooks=...)` (`L2157`), **but** `director_room.py` has no Phase 1 optional Colab vLLM shutdown step (`POST /v1/internal/shutdown` → `/health` unreachable `<= 15 s` → `mark_endpoint_forced_offline()` → Plane 4 clear) and no factory/orchestrator binding `GPULockHooks` to `platodoom/leases.py`'s 4-Plane Lock.

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### `platodoom/leases.py` (Reuse & Extend In-Place)
- `resolve_user_platodoom_home(env=...)` / `resolve_platodoom_home(env=...)` & `atomic_write_json(path, payload, mode=0o600)` — already imported from `platodoom.config` (`L24`).
- `is_pid_alive(pid: Optional[int]) -> bool` (`L99-143`) — deterministic OS liveness + zombie (`Z`) detection on Linux (`/proc/<pid>/stat`) and macOS (`ps -p <pid> -o stat=`, `timeout=1.0`). Reuse directly for Plane 4 `owner_pid` check!
- `list_all_endpoint_leases(*, env=None, pid_alive_fn=is_pid_alive) -> Dict[str, Dict[str, Any]]` (`L1185-1221`) — scans user-global + workspace-fallback `leases/*.json`, prunes dead PIDs & expired non-PID heartbeats, returns `{normalized_endpoint_url: summary}` with `status`, `active_lease_count`, `owner_session_slug`, `owner_pid`, `owner_daemon_pid`, `active_model`, `gpu_tier`. Reuse directly in Plane 3!
- `mark_endpoint_forced_offline(endpoint_url: str, *, actor_session_slug: str, reason: str, propagate_registries: bool = True, env=None) -> Dict[str, Any]` (`L1011-1057`) — atomically marks endpoint `status="offline"`, clears leases, propagates offline to session/standby registries. Reuse directly in Plane 3 auto-cleanup AND Phase 1 vLLM teardown!
- `normalize_lease_endpoint_url(raw_url: str) -> str` (`L43-56`) — normalizes to `.../v1` without importing `curation.api_client`.

### `platodoom/batch_queue.py` (Reuse Directly — Do Not Duplicate)
- `inspect_queues_demand(gcs: FilmsGCSStore, *, now_epoch: Optional[float] = None, queue_scope: str = "all") -> Dict[str, Any]` (`L1072-1105`) — scans all 3 prefixes (`platodoomsocial/queue/`, `queue/episodes/`, `queue/swap/`) concurrently (`<= 3 s`, `0` `get_json` reads). Returns:
  ```python
  {
    "ok": True, "queue_scope": "all", "elapsed_ms": float,
    "episodes": {"active_leased_count": int, "eligible_gpu_count": int, "queued_count": int, "stale_reclaimable_count": int, "earliest_queued_at": str|None, ...},
    "swap":     {"active_leased_count": int, "eligible_gpu_count": int, "queued_count": int, "stale_reclaimable_count": int, "earliest_queued_at": str|None, ...},
    "any_pending_compile": bool, "any_gpu_demand": bool,
  }
  ```
- `reclaim_jobs_for_dead_worker(...)`, `reclaim_or_fail_expired_leases(...)`, `snapshot_queue_progress(...)`, `compute_progress_delta(...)`, `archive_expired_terminal_jobs(...)` — reused unchanged in `batch_orchestrator.py` and `films_colab.py`.

### `platodoom/world_deltas.py` (Reuse Directly — Do Not Edit)
- `GPULockHooks(verify_clear=Callable[[], Dict], acquire=Callable[[str, Mapping], Dict], release=Callable[[str, Mapping], None])` (`L99-108`) — already wired into:
  - `execute_phase2_subbatches(workspace, *, gcs_store, image_studio_store, wait_for_job_fn, gpu_lock_hooks=None, shutdown_receipt_fn=None, ...)` (`L1539-1693`) — calls `verify_clear()` & `acquire("phase2_image", lock_meta)`, runs Sub-Batch 1 → Sub-Batch 2, verifies `verify_phase2_gpu_released()`, and calls `release("phase2_image", lock_meta)` in `finally`.
  - `compile_chapter_episode(workspace, *, gcs_store, ..., gpu_lock_hooks=None, ..., enqueue_fn=None, ...)` (`L2157-2420`) — compiles all shots statelessly (`0` GPUs), runs mandatory `verify_phase3_episode_assets_locked()` (`MISSING_PREREQUISITE_IMAGES`, `0` GPUs booted), and ONLY AFTER 100% GCS asset pre-flight passes calls `verify_clear()` & `acquire("phase3_video", lock_meta)` → `enqueue_fn(episode_manifest)` → `release("phase3_video", lock_meta)`.
- `verify_phase2_gpu_released(*, image_studio_store, receipt_text=None, session_id=None) -> Dict[str, Any]` (`L1348-1401`) — parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked is True`) and asserts `image_studio_store.get_session_status(reconcile_stale_jobs=False)["raw_state"] == "offline"`.

### `platodoom/channels.py` & `platodoom/films.py` (Reuse Directly — Do Not Edit)
- `assert_pure_native_video_audio(...)` & `resolve_clip_voice_mode(...)` (`platodoom/channels.py:4291-4327`) — already fail fast with `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` on retired `voice_mode`, non-empty `voice_swap`/`voice_references`/`voice_refs`, or locked `dialogue_track`.
- `FilmsError(code, message, *, status_code=400, details=None)` (`platodoom/films.py:230-258`) — HTTP handlers in `platodoom/films.py` automatically serialize `FilmsError("COLAB_GPU_BUSY", ..., status_code=409, details={"blocking_plane": ..., "holder": ..., "remediation": ...})` as HTTP `409 Conflict` JSON without needing any edit to `platodoom/films.py`!

### `scripts/provision_colab_serving.py` & `curation/api_client.py` (Reuse Directly)
- `_request_remote_colab_shutdown(endpoint_url, *, bearer_token=None, reason="owner_shutdown", unassign_runtime=True, timeout_sec=6.0) -> Dict[str, Any]` (`scripts/provision_colab_serving.py:1666-1723`) — sends authenticated `POST <origin>/v1/internal/shutdown` with `{"unassign_runtime": True, "reason": ...}` (`<= 6 s` bounded timeout). Reuse directly in Phase 1 vLLM teardown!
- `render_checked_in_serve_notebook_bytes(notebook_path=None, catalog_payload=None) -> bytes` (`scripts/provision_colab_serving.py:4873-4891`) — deterministically regenerates `notebooks/serve_sandcastle_vllm.ipynb` from live Cell 1–6 generators + `curation/colab_server.py`.
- `_open_http_request(req, timeout=None)` (`curation/api_client.py:93-128`) — already implements `httpx.Timeout(None, connect=10.0)` when `timeout is None`!
- `probe_colab_health(endpoint_url, *, api_key=None, bearer_token=None, timeout_sec=5.0)` (`curation/api_client.py:1420-1496`) — reusable bounded `/health` probe helper (use `timeout_sec <= 3.0` for Plane 3).

---

## 4. Required Code Edits, Additions & Callers (File-by-File Plan Input)

### 4.1 `platodoom/leases.py` — Add Cross-Process 4-Plane 1-GPU Exclusivity Lock Engine
**New Constants & Exception (zero new `.py` files under `platodoom/`):**
- `COLAB_GPU_LOCK_SCHEMA_VERSION = 1`
- `COLAB_GPU_BUSY_CODE = "COLAB_GPU_BUSY"`
- `PLANE1_HEARTBEAT_STALE_SEC = 45.0`
- `PLANE1_ACTIVE_JSON_PATHS = (("image_studio", "image_studio/session/active.json"), ("voice_studio", "voice_studio/session/active.json"), ("direct_studio", "direct_studio/session/active.json"))`
- `PLANE1_TERMINAL_STATES = frozenset({"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"})`
- `PLANE3_HEALTH_TIMEOUT_SEC = 3.0`
- `class ColabGPUBusyError(RuntimeError)` carrying `.code = "COLAB_GPU_BUSY"`, `.status_code = 409`, `.blocking_plane`, `.holder`, `.remediation`, `.details`, and `.to_dict()`.

**New Core Functions in `platodoom/leases.py`:**
1. `resolve_colab_gpu_lock_paths(env=None) -> Tuple[Path, Path]` — resolves `<user_platodoom_home>/locks/colab_gpu_session.lock` and `colab_gpu_session.json` (`0o700` dir, `0o600` files).
2. `probe_colab_gpu_planes(*, gcs=None, env=None, config=None, now_epoch=None, pid_alive_fn=is_pid_alive, health_probe_fn=None, ignore_local_lock_paths=(), ignore_vllm_endpoint_url=None, ignore_session_id=None) -> Dict[str, Any]` — runs bounded (`<= 4.0 s` total) checks across all 4 planes:
   - **Plane 1 (GCS `active.json`):** parallel reads of `image_studio/session/active.json`, `voice_studio/session/active.json`, `direct_studio/session/active.json` via `ThreadPoolExecutor(max_workers=3)` when `gcs` is configured/supplied. Busy iff `state` not in `PLANE1_TERMINAL_STATES` AND `updated_at` (or `started_at`) age `<= 45.0 s`.
   - **Plane 2 (GCS Batch Leases + Local Orchestrator/Supervisor Flocks):** calls `inspect_queues_demand(gcs, queue_scope="all", now_epoch=now)` when `gcs` is configured (`active_leased_count > 0` in `episodes` or `swap` → busy), AND non-blocking `fcntl.flock(LOCK_EX | LOCK_NB)` probes on `~/.platodoom/locks/batch_orchestrator.lock` (or configured `batch.cron_lock_path`) and `<PLATODOOM_HOME>/locks/batch_supervisor_{episodes,swap}.lock` (skipping any path in `ignore_local_lock_paths` held by the calling process itself).
   - **Plane 3 (Local vLLM Endpoint Leases + Live `/health`):** calls `list_all_endpoint_leases(env=env, pid_alive_fn=pid_alive_fn)`; for each record with `status != "offline"` (excluding `ignore_vllm_endpoint_url` when verifying warm self-reuse), runs bounded `GET <origin>/health` (`<= 3.0 s`, honoring `bearer_token` if available from session/standby registry or env). Busy if HTTP `200 OK`; if unreachable with `active_lease_count == 0`, automatically calls `mark_endpoint_forced_offline(ep_url, actor_session_slug="colab_gpu_lock", reason="Unreachable with 0 local leases during 4-plane check", env=env)`.
   - **Plane 4 (Local Lockfile):** inspects `colab_gpu_session.json`. Busy if `owner_pid` is alive (`pid_alive_fn(owner_pid)` is `True`) and `session_id != ignore_session_id`. If `owner_pid` is dead/zombie, marks `stale_local_lock=True`; caller may ONLY reclaim if Planes 1–3 ALL report clear (EC-20!).
3. `acquire_colab_gpu_lock(*, owner_entrypoint, notebook_name, launch_mode, phase, channel_id=None, target_id=None, session_id=None, remote_state_ref=None, gcs=None, env=None, config=None, pid_alive_fn=is_pid_alive, health_probe_fn=None, ignore_local_lock_paths=()) -> Dict[str, Any]` — acquires exclusive `fcntl.flock(LOCK_EX)` on `colab_gpu_session.lock`, runs all 4 plane checks atomically inside the critical section, raises `ColabGPUBusyError` (`COLAB_GPU_BUSY`, `409`, naming `blocking_plane`, `holder`, `remediation`) if ANY plane is occupied (including dead `owner_pid` with live remote GPU on Plane 1/2/3!), and on all-clear atomically writes `0o600` `colab_gpu_session.json` with all 12 required schema fields:
   `{schema_version, session_id, owner_pid, owner_entrypoint, notebook_name, launch_mode, phase, channel_id, target_id, remote_state_ref, acquired_at, heartbeat_at}`.
4. `heartbeat_colab_gpu_lock(session_id: str, *, remote_state_ref=None, env=None) -> Dict[str, Any]` — fenced update of `heartbeat_at` (and optional `remote_state_ref`) under `LOCK_EX` iff current `session_id` matches.
5. `release_colab_gpu_lock(session_id: str, *, pre_boot_abort: bool = False, terminal_verified: bool = False, reason: str = "", gcs=None, env=None, config=None, health_probe_fn=None) -> Dict[str, Any]` — fenced under `LOCK_EX`: only clears `colab_gpu_session.json` when `session_id` matches AND (`pre_boot_abort=True` OR `terminal_verified=True` OR Planes 1–3 confirm zero live remote GPU). Never clears another holder's `session_id`.
6. `inspect_colab_gpu_lock(*, env=None, pid_alive_fn=is_pid_alive) -> Optional[Dict[str, Any]]` — read-only inspection of current Plane 4 record for status/telemetry.
7. `build_colab_gpu_lock_hooks(*, gcs=None, env=None, config=None, owner_entrypoint="director_room", channel_id=None, target_id=None, health_probe_fn=None) -> GPULockHooks` — returns a `platodoom.world_deltas.GPULockHooks` adapter bound directly to `probe_colab_gpu_planes`, `acquire_colab_gpu_lock`, and `release_colab_gpu_lock`!

### 4.2 `platodoom/films_colab.py` — 4-Plane Lock Control Plane & Legacy Voice Cleanup
**Required Edits:**
1. **Legacy Video Voice Cleanup (§3.4, B-03):**
   - Remove legacy imports (`has_explicit_spoken_dialogue_input`, `is_dialogue_track_locked`, `resolve_room_acoustics_preset` at `L68-73`); import `assert_pure_native_video_audio` from `platodoom.channels`.
   - Remove `summarize_episode_voice_swap_staging()` (`L1052-1161`) or replace with a pure-native validator calling `assert_pure_native_video_audio()` on every clip (`RETIRED_VOICE_MODE` fail-fast on `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`, locked `dialogue_track`, or `<Audio N>` tokens).
   - Clean `_align_manifest_for_target_profile()` (`L1379-1451`): strip `clip_locked`/`clip_voice_swap`/`precision_override`/`voice_references` logic; validate pure native via `assert_pure_native_video_audio()` (`has_voices=False` always); detect talking strictly via `dialogue_mode == "dialogue_allowed"` (and `<d>` tags / `dialogue_turns`) for per-clip `r34l1sm` stripping/injection.
   - Clean `stage_episode_colab_notebook()` (`L1564-1620, 1728-1780`): delete `from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled`, delete `VOICE_SWAP_EMPTY_DIALOGUE` branch, enforce `assert_pure_native_video_audio()` on every clip in staged/loaded manifests, and remove `stage2_voice_swap_backends`, `room_acoustics_summary`, `voice_ref_advisories`, `perceptual_verification_*`, and `precision_override_turbo_advisory` (keep `"voice_mode": "native"` / `"voice_modes_summary": {"native": len(clips)}` cleanly if helpful, zero legacy keys).
   - Note: Keep `_assert_episode_notebook_has_no_legacy_seed_vc_v1()` (`L1017-1049`) intact so unmodified Part 4 `.ipynb` templates do not fail staging prior to Part 5.
2. **4-Plane Exclusivity Lock Across ALL 5 Launch Functions (`autorun` AND `open_tab`):**
   - Helper `_acquire_films_gpu_lock(...)` wrapping `leases.acquire_colab_gpu_lock(...)` and translating `ColabGPUBusyError` into `FilmsError("COLAB_GPU_BUSY", err.message, status_code=409, details=err.details)` so all `platodoom/films.py` HTTP routes automatically return HTTP `409 Conflict`!
   - **`launch_episode_on_colab()` (`L2548`) & `launch_swap_on_colab()` (`L2715`):**
     - **Remove** silent preemption `stop_episode_colab_autorun(wait_sec=2.0)` (`L2667`, `L2843`).
     - Acquire 4-Plane Lock (`phase="direct_episode"` / `"direct_swap"`, `launch_mode=eff_mode`, `remote_state_ref="direct_studio/session/active.json"`) **BEFORE** `sync_to_drive` (`stage_*_colab_notebook`) or Selenium boot! On staging/pre-boot failure, call `release_colab_gpu_lock(session_id, pre_boot_abort=True)`.
     - Add `DIRECT_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")` & `parse_direct_studio_receipt_from_output()`; inside `_run_selenium_colab_episode_worker()` (`L2261-2545`), capture receipt, heartbeat Plane 4 lock, and release Plane 4 lock in `finally` fenced by `session_id` (`pre_boot_abort=True` if failure happened before Run All, `terminal_verified=True` if receipt confirms `unassign_invoked` or `direct_studio/session/active.json` is offline/absent).
   - **`launch_conditional_batch_on_colab()` (`L5264`):**
     - Change `_resolve_batch_colab_settings()` default `max_concurrent_sessions` from `3` → **`1`** (`L3092`) and enforce strictly sequential 1-GPU FIFO execution (`episodes` vs `swap` ordered by `earliest_queued_at`).
     - Acquire 4-Plane Lock (`phase="batch_render"`, `launch_mode=eff_mode`, `remote_state_ref=f"queue/{qk}/"`, passing `ignore_local_lock_paths` for its own newly acquired `batch_supervisor_<qk>.lock`) **BEFORE** Drive sync (`open_tab`) or worker spawn (`autorun`).
     - Inside `_run_single_queue_supervisor()` (`L4607-5260`): release Plane 4 lock after verified batch receipt (`unassign_invoked=True`) or pre-boot abort **before** entering the `30–60 s` cooldown, and **re-verify & re-acquire** the 4-Plane Lock before staging/launching Session `N+1`!
     - On `COLAB_GPU_BUSY`, release any acquired `batch_supervisor_<qk>.lock` and propagate `FilmsError("COLAB_GPU_BUSY", status_code=409)`.
   - **`launch_image_studio_on_colab()` (`L6715`) & `launch_voice_studio_on_colab()` (`L7917`):**
     - **Remove** silent preemption `stop_image_studio_colab_autorun(wait_sec=2.0)` (`L6812`) and `stop_voice_studio_colab_autorun(wait_sec=2.0)` (`L8017`).
     - Acquire 4-Plane Lock (`phase="image_studio"` / `"voice_studio"`, `remote_state_ref="image_studio/session/active.json"` / `"voice_studio/session/active.json"`) **BEFORE** Drive sync (`open_tab`) or Selenium boot (`autorun`); release on pre-boot abort or verified terminal `PLATODOOM_{IMAGE,VOICE}_STUDIO_RECEIPT_JSON` (`unassign_invoked=True`) / `offline` state in worker `finally`.
   - Keep the 4 module-level dicts (`_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, `_IMAGE_STUDIO_AUTORUN_STATE`, `_VOICE_STUDIO_AUTORUN_STATE`) strictly as read-only UI/telemetry caches for `get_*_colab_autorun_status()`.

### 4.3 `platodoom/batch_orchestrator.py` — Remove Step 2 Compile Sweep, Remove `compile_timeout_sec`, Enforce 1-GPU 4-Plane Lock
**Required Edits:**
1. **Remove `compile_timeout_sec` & Fix `max_concurrent_sessions` default:**
   - Remove `"compile_timeout_sec": 45.0` from `DEFAULT_BATCH_ORCHESTRATOR_SETTINGS` (`L57`) and `resolve_batch_orchestrator_config()` (`L165-173`).
   - Change `"max_concurrent_sessions"` default from `3` → **`1`** (`L63, L191`) and enforce `max_sessions = 1` under 1-GPU exclusivity (remove dual-GPU parallel `ThreadPoolExecutor(max_workers=2)` path at `L1170-1180`; when both `episodes` and `swap` have demand, drain strictly sequentially FIFO ordered by `_select_next_fifo_target()`).
2. **Delete Step 2 (`sweep_pending_compile_jobs`) Completely:**
   - Delete `_run_compile_sweep_once()` (`L684-740`), the `from platodoom.gemini_compiler import sweep_pending_compile_jobs` import, and both mid-loop re-sweep calls (`L1020-1025`, `L1138-1144`).
   - Keep zero LLM credential dependency in `batch_orchestrator.py` (`web_api.py` is sole owner of website compilation).
   - If `compile_only=True` is passed (e.g. legacy CLI `platodoom batch compile` / `batch_cron_orchestrator.py --compile-only`), fail fast cleanly with structured receipt (`ok=False`, `status="RETIRED_COMPILE_SWEEP"`, `error_code="SINGLE_OWNER_WEB_COMPILE"`, `exit_code=2`) naming `platodoom/web_api.py` as the sole website compile owner (zero `sweep_pending_compile_jobs` call!).
   - Keep `compile_sweep_fn` kwarg ignored/retired or removed cleanly after verifying callers (`scripts/batch_cron_orchestrator.py` does NOT pass `compile_sweep_fn`, `cli.py` does NOT pass it; only old tests passed it).
3. **Bind `run_batch_orchestrator_tick()` to 4-Plane Exclusivity Lock:**
   - In Step 4 (after confirming non-empty `targets` and not `dry_run`), BEFORE staging/launching Colab, call `acquire_colab_gpu_lock(..., owner_entrypoint="batch_orchestrator", phase="phase3_video", ignore_local_lock_paths=(lock_path,))`.
   - If `ColabGPUBusyError` is raised: persist receipt with `ok=False`, `status="COLAB_GPU_BUSY"`, `error_code="COLAB_GPU_BUSY"`, `blocking_plane=...`, `holder=...`, `remediation=...`, `exit_code=4` (non-zero CLI exit; `0` Drive syncs / `0` browser boots!).
   - Release Plane 4 lock (`release_colab_gpu_lock(session_id, ...)`) after each worker finishes (on pre-boot abort or verified `PLATODOOM_BATCH_RECEIPT_JSON` `unassign_invoked=True`), and in `auto_continue` mode release BEFORE the `30–60 s` cooldown and **re-verify & re-acquire** the 4-Plane Lock before Session `N+1`!

### 4.4 `platodoom/director_room.py` — Phase 1 → Phase 2 → Phase 3 Sequential GPU Handoff Seam
**Required Additions (extending `platodoom/director_room.py`, zero new `.py` files):**
1. **`shutdown_phase1_colab_vllm_if_active(...) -> Dict[str, Any]`** (method on `DirectorProductionRoom` + module-level helper):
   - Detects whether Phase 1 used optional Colab vLLM (`self._resolved_provider.preset_id == "colab_supervisor"`, or explicit `vllm_endpoint_url`, or live endpoint from `leases.list_all_endpoint_leases()`).
   - If active:
     1. Calls authenticated `POST <origin>/v1/internal/shutdown` with `{"unassign_runtime": True, "reason": "phase1_to_phase2_handoff"}` (`timeout_sec <= 6.0 s`, reusing `_request_remote_colab_shutdown` or direct HTTP helper).
     2. Polls `GET <origin>/health` until unreachable within `<= 15.0 s`. If still returning `200 OK` after `15.0 s` (or shutdown POST fails and `/health` remains alive), raises `DirectorRoomError("PHASE1_VLLM_SHUTDOWN_FAILED", ..., status_code=409)` — strictly blocking Phase 2 (EC-20)!
     3. Calls `leases.mark_endpoint_forced_offline(endpoint_url, actor_session_slug=f"director_{chapter_id}", reason="Phase 1 complete — handing GPU to Phase 2", env=env)`.
     4. Clears Plane 4 lockfile (fenced by `session_id` if held by Phase 1 vLLM).
2. **`build_director_gpu_lock_hooks(...)` & `run_sequential_chapter_pipeline(...)`** (or methods `handoff_phase1_to_phase2()`, `run_phase2_with_gpu_lock()`, `run_phase3_with_gpu_lock()`):
   - Binds `platodoom/leases.py`'s `build_colab_gpu_lock_hooks()` directly into `platodoom/world_deltas.py`'s `execute_phase2_subbatches(..., gpu_lock_hooks=hooks)` and `compile_chapter_episode(..., gpu_lock_hooks=hooks)`.
   - Guarantees strict sequential order: Phase 1 quiescence & Pre-Image Coherence Gate → optional Phase 1 vLLM shutdown & Plane 4 clear → Phase 2 (`phase="phase2_image"`, Sub-Batch 1 → Sub-Batch 2 → `verify_phase2_gpu_released()` → release Plane 4) → Phase 3 (`compile_chapter_episode()` compiles statelessly → mandatory `verify_phase3_episode_assets_locked()` raising `MISSING_PREREQUISITE_IMAGES` with `0` GPUs booted → verify 4-Plane Lock clear & acquire `phase="phase3_video"` → enqueue/launch `MiniMax_H3_Episode_Batch.ipynb` → release Plane 4 on verified receipt).

### 4.5 `curation/colab_server.py` & `notebooks/serve_sandcastle_vllm.ipynb` — Thinking Contract & `1800.0 s` Idle Fix
**Required Edits in `curation/colab_server.py`:**
1. **`resolve_vllm_model_parser_spec()` (`L450-457`):** Fix `deepseek_r1_distill` fallback `"supports_enable_thinking"` from `True` → `False` to match `platodoom/catalog.py:7170` and Cell 1 catalog.
2. **`GET /v1/models` (`L7932-7971`):** Add `"supports_enable_thinking": bool(p_spec.get("supports_enable_thinking", False))` alongside `"reasoning": has_reas` on every model record (consistent with Cell 1 catalog and consumed directly by `platodoom/llm_providers.py:3185`).
3. **`_extract_caller_thinking_flag(payload)` (`L4924-4951`):**
   - Expand `reasoning_effort` positive tokens to `("minimal", "low", "medium", "high", "xhigh", "max", "enabled", "true", "on")` and negative tokens to `("none", "off", "disabled", "false", "0")`.
   - Support nested `payload.get("reasoning")`:
     - `bool` → return directly;
     - `dict` → inspect `enabled` (`bool`), `effort` (same positive/negative effort sets), and `max_tokens` (`int > 0` → `True`, `0` → `False`).
4. **`_normalize_openai_chat_request_for_vllm()` (`L5400-5425`):** Pop `"reasoning"` (in addition to `"enable_thinking"`, `"thinking"`, `"prefer_batched"`) after `_extract_caller_thinking_flag(out)` translates it into `chat_template_kwargs["enable_thinking"]`, so downstream `vLLM`/`llama-server` never rejects an OpenRouter-style nested `"reasoning"` dict.
5. **Regenerate `notebooks/serve_sandcastle_vllm.ipynb`** via `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()` so Cell 1, Cell 4, and Cell 6 are byte-identical to the generator (satisfying all existing notebook parity tests!).

### 4.6 `curation/api_client.py` — Remove Hardcoded `enable_thinking=False` & Fixed Compile Read Timeout
**Required Edits:**
1. **`VLLMMultiLoRAClient.__init__()` (`L2961-2975`) & `VLLMUnifiedClient.__init__()` (`L3160-3175`):**
   - Change `timeout: int = 120` → `timeout: Optional[float] = None` so `_open_http_request(request, timeout=self.timeout)` uses bounded `10.0 s` TCP/TLS connect with unbounded read deadline (retaining `health_check` `timeout=5` and `list_models` `timeout=10`).
2. **`VLLMMultiLoRAClient.chat_completion()` (`L3025-3090`):**
   - Change `enable_thinking: bool = False` → `enable_thinking: Optional[bool] = None`, plus optional `reasoning_effort: Optional[str] = None` and `reasoning: Optional[Dict[str, Any]] = None`.
   - Only emit `"chat_template_kwargs": {"enable_thinking": bool(enable_thinking)}` when `enable_thinking is not None` (never hardcoding `enable_thinking=False`!). Forward `reasoning_effort` or `reasoning` if explicitly provided.
   - Note: `probe_colab_qwen_endpoint()` (`L2066`) is a short `max_tokens=16` readiness warmup probe (not compilation), so its warmup probe can stay fast/bounded.

### 4.7 `scripts/provision_colab_serving.py` — Default `1800.0 s` Idle Ceiling & 4-Plane Provisioning Lock Gate
**Required Edits:**
1. **Cell 6 Default `PLATODOOM_CELL6_MAX_IDLE_SEC = "1800.0"` (`L3616`, comment at `L3849`):**
   - Change default from `"0.0"` to `"1800.0"` (`30 min`), ensuring explicit `PLATODOOM_CELL6_MAX_IDLE_SEC="0"` or `"0.0"` still parses to `0.0` (opt-in disable).
2. **4-Plane Exclusivity Lock Gate on All New GPU Boot Entrypoints:**
   - Gate `prepare_manual_colab_notebook()` (`L6055` — manual/open_tab boot), `spawn_directory_keepalive_daemon()` (`L5595`), `run_headless_colab_session()` (`L6351`), `ensure_colab_serving_endpoint()` Step 5 new GPU boot (`L9583+`), and `--keepalive-daemon` / `--sync-notebook` CLI branches (`L9810, L9985`) with `platodoom.leases.acquire_colab_gpu_lock(..., owner_entrypoint="provision_colab_serving", notebook_name="serve_sandcastle_vllm.ipynb", phase="vllm_serving")`.
   - **Important Preservation:** In `ensure_colab_serving_endpoint()` Steps 1–2 (`L8835-9470`), borrowing/reusing an ALREADY-LIVE matching warm vLLM endpoint (with `new_gpu=False`) does NOT boot a new GPU and MUST NOT self-block on Plane 3/4; ONLY cold provisioning (Step 5 / `new_gpu=True` / `prepare_manual_colab_notebook` / `--keepalive-daemon` / `--sync-notebook`) acquires the 4-Plane Lock and rejects with `ColabGPUBusyError` (`COLAB_GPU_BUSY`, CLI non-zero exit with structured JSON `error_code: "COLAB_GPU_BUSY"`) when another GPU is active!
   - Release Plane 4 lockfile (fenced by `session_id`) inside `terminate_directory_daemon()` (`L1726-1868`, after remote shutdown + `mark_endpoint_forced_offline`), and on pre-boot abort in `run_headless_colab_session()`.

---

## 5. Complete Upstream Callers, Downstream Consumers & Test Impact Matrix

### Upstream Callers & Downstream Consumers (All Audited)
| Modified Target | Upstream Callers (Read-Only) | Downstream Consumers / Contract Notes |
|---|---|---|
| `platodoom/leases.py` (new 4-Plane Lock) | `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/director_room.py`, `scripts/provision_colab_serving.py`, `platodoom/cli.py:390` (`list_all_endpoint_leases`) | `platodoom/world_deltas.py` (`GPULockHooks` protocol), `platodoom/films.py` (propagates `FilmsError("COLAB_GPU_BUSY", status_code=409)` automatically). |
| `platodoom/films_colab.py` (5 `launch_*_on_colab` + `stage_episode_colab_notebook`) | `platodoom/films.py:32393,32464,32546,32565,33243`, `platodoom/image_studio.py:1361`, `platodoom/voice_studio.py:4656`, `platodoom/batch_orchestrator.py:786,955` | `platodoom/films.py` routes catch `FilmsError` and return `exc.status_code` (`409` for `COLAB_GPU_BUSY`, `400` for `RETIRED_VOICE_MODE`). |
| `platodoom/batch_orchestrator.py` (`run_batch_orchestrator_tick`, `run_batch_cli`) | `scripts/batch_cron_orchestrator.py:125-156`, `platodoom/cli.py:790,899`, `platodoom/web_api.py` (via `trigger_ondemand_orchestrator`) | `trigger_ondemand_orchestrator()` spawns `scripts/batch_cron_orchestrator.py --social-safety-check --headless --json`; receives exit code `0` on success/noop, non-zero on `COLAB_GPU_BUSY`. |
| `platodoom/director_room.py` (Phase 1→2→3 GPU handoff) | Future Studio / CLI orchestration (Part 6–7) & direct Python callers | `platodoom/world_deltas.py` (`execute_phase2_subbatches`, `verify_phase2_gpu_released`, `compile_chapter_episode`, `verify_phase3_episode_assets_locked`). |
| `curation/colab_server.py` & `notebooks/serve_sandcastle_vllm.ipynb` | `scripts/provision_colab_serving.py:3291,4873` (`_build_cell4_unified_server_code`, `render_checked_in_serve_notebook_bytes`) | `platodoom/llm_providers.py:3150-3220` (`probe_colab_supervisor_capabilities` reads BOTH `supports_enable_thinking` and `reasoning` from `GET /v1/models`). |
| `curation/api_client.py` (`VLLMMultiLoRAClient`, `VLLMUnifiedClient`) | `curation/` & sandcastle clients | Connects to Port-8000 supervisor (`curation/colab_server.py`) via `_open_http_request(req, timeout=None)`. |
| `scripts/provision_colab_serving.py` | `platodoom/session.py:4452,6039`, `platodoom/repl.py:1242`, `platodoom/standby.py:427`, `platodoom/swarm.py:1087`, `scripts/qwen_worktree_agent.py:407` | All warm-reuse callers pass `new_gpu=False` and continue attaching to live vLLM servers seamlessly; new GPU boots enforce 4-Plane `COLAB_GPU_BUSY`. |

### Existing Test Suites Impacted (Awareness for Planners/Testers)
- **Notebook Parity Tests (MUST pass after regenerating `serve_sandcastle_vllm.ipynb`):**
  - `tests/test_fs029_native_engine_lifecycle_no_timers.py:170`
  - `tests/test_fs032_part1_manual_colab_launch.py:650`
  - `tests/test_fs032_part2_engine_native_sizing.py:301`
  - `tests/test_fs044_part1_colab_active_serving.py:829,1451` (explicitly sets `PLATODOOM_CELL6_MAX_IDLE_SEC="0.25"` in its idle test, and checks byte-parity of `serve_sandcastle_vllm.ipynb`!)
- **Batch / Orchestrator Tests Referencing Removed Step 2 or `max_concurrent_sessions=2`:**
  - `tests/test_batch_architecture_and_ui.py:534,1160` (mocks `sweep_pending_compile_jobs` and tests `max_concurrent_sessions=2` parallel mode)
  - `tests/test_fs035_social_full_parity.py:689-860` (`run_batch_orchestrator_tick`)
  - `tests/test_fs044_part5_batch_backlog_and_autocontinue.py:908-1560` (Auto-Continue & `launch_conditional_batch_on_colab` — ensure test env isolates `PLATODOOM_HOME` / `HOME` so Plane 4 lockfiles never bleed across tests!)
- **Legacy `voice_swap` Staging Tests:**
  - `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py:871-910` & `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py:1367-1465` (tested removed `summarize_episode_voice_swap_staging` / `voice_swap` staging on `films_colab.py`; superseded by FS-050 §3.4 `RETIRED_VOICE_MODE`).
- **Part 1–3 FS-050 Tests (MUST remain 100% green):**
  - `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py`
  - `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py`
  - `tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py`
