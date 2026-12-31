# Codebase & Dataflow Map — FS-050 Part 5 of 7 (All 6 Colab Media Notebooks)

**Run ID:** `20261231T192719-118-fb2i`  
**Branch:** `agent/codebase-mapper-20261231T192719-118-fb2i`  
**Authoritative Spec & Vocabulary:** [functional_specification_050.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/functional_specification_050.md) (§3.1, §3.3.3, §3.4, §3.5, §3.7.1, §3.7.2, B-02..B-05, B-09, EC-14, EC-17, EC-21, EC-22) and [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`).  
**Baseline:** Built on merged FS-050 Parts 1–4 (`9c67c7b` on `main`).

> [!IMPORTANT]
> **Strict Part 5 File Ownership Boundary:**
> - **IN SCOPE (6 Colab Media Notebooks ONLY + Part 5 tests if authored in later stages):**
>   1. `notebooks/MiniMax_H3_Episode_Engine.ipynb`
>   2. `notebooks/MiniMax_H3_Episode_Batch.ipynb`
>   3. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`
>   4. `notebooks/MiniMax_H3_Character_Swap.ipynb`
>   5. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
>   6. `notebooks/Qwen_Image_2_1_Studio.ipynb`
> - **STRICTLY EXCLUDED (DO NOT EDIT — owned by Parts 4, 6, 7 or preserved standalone):**
>   - `notebooks/serve_sandcastle_vllm.ipynb` (Part 4, verified SHA-256 prefix `e1218910a3c4471f`)
>   - `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (standalone Voice Studio, 100% untouched, verified SHA-256 prefix `b398ed2b5c599e49`)
>   - `platodoom/*.py`, `curation/`, `scripts/`, `web/`, `server/`, `bin/`, `package.json`

---

## 1. Current Project Shape & Entry Points

### 1.1 Notebook Inventory, Exact Cell Counts & Checksums

All 8 tracked Colab notebooks reside in `notebooks/` with **0 hardcoded LLM system prompts** across all 8 files (`§3.1` / `B-02` verified). Exact cell counts MUST be preserved across Part 5 edits because multiple existing test suites assert exact cell indices and lengths (`len(nb["cells"])`):

| Notebook | Role (`LANGUAGE.md`) | Total Cells (md / code) | Size (B) | SHA-256 (16) | Part 5 Scope |
|---|---|---:|---:|---|---|
| [MiniMax_H3_Episode_Engine.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Episode_Engine.ipynb) | `{Direct Studio Notebook}` (Base 20/30 + Realism 30) | **7** (1 md, 6 code) | 554,148 | `2bbcd614d2108dea` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, harden per-clip Realism LoRA, add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` |
| [MiniMax_H3_Episode_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Episode_Batch.ipynb) | `{FIFO Batch Notebook}` (`queue/episodes/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | 606,521 | `1d05ab8c43f09e3d` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, harden per-clip Realism LoRA, verify `36000 s` handoff & `{Web Delivery Packaging}` & `runtime.unassign()` |
| [MiniMax_H3_Prompt_Lab_Turbo8.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb) | `{Direct Studio Notebook}` (8-Step Turbo) | **6** (1 md, 5 code) | 510,285 | `5054c2289a94dc67` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` |
| [MiniMax_H3_Character_Swap.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap.ipynb) | `{Direct Studio Notebook}` (SAM 3.1 + H3 Relay 2.0) | **6** (1 md, 5 code) | 145,678 | `bb3c3cf8a51c2dd8` | **EDIT:** Add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` (both `full_swap` & `mask_preview_only`); preserve `ref_audios.ref_audio_0` source-video audio window |
| [MiniMax_H3_Character_Swap_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap_Batch.ipynb) | `{FIFO Batch Notebook}` (`queue/swap/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | 173,458 | `a132f2e0b52990d4` | **VERIFY / ALIGN:** Verify `36000 s` soft-limit boundary, `{Web Delivery Packaging}`, `PLATODOOM_BATCH_RECEIPT_JSON`, `runtime.unassign()`, `refs/`+`channels/` prefixes, and watermark byte-parity |
| [Qwen_Image_2_1_Studio.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Qwen_Image_2_1_Studio.ipynb) | Phase 2 Image Studio (Headless ComfyUI `Qwen-Image-2.1`) | **5** (1 md, 4 code) | 171,311 | `ebcefb7e5987b6cd` | **VERIFY / ALIGN:** Add/verify explicit reference path allowlist (`image_studio/`, `refs/` incl. `refs/state_variants/`, 4-segment `channels/<cid>/sets/<file>`), verify `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), `active.json` `offline`, and `WORKER_LOST` handling |
| [Voice_Studio_VoxCPM2_Qwen3TTS.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb) | Standalone Voice Studio | **6** (1 md, 5 code) | 312,481 | `b398ed2b5c599e49` | **UNTOUCHED (DO NOT EDIT)** |
| [serve_sandcastle_vllm.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/serve_sandcastle_vllm.ipynb) | Colab vLLM Serving | **7** (1 md, 6 code) | 730,910 | `e1218910a3c4471f` | **UNTOUCHED (Part 4)** |

### 1.2 Cell-by-Cell Architecture of the 6 Target Notebooks

- **`MiniMax_H3_Episode_Engine.ipynb` (7 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (currently documents retired Seed-VC v2.0 / RVC / RoFormer / WASAudioReverb / precision_override / `<Audio>`).
  - `Cell 1 [code]` (901L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `PRECISION`), `HeadlessGCSColabClient` (with `cas_update_json` / `ifGenerationMatch` at L344–353), `resolve_manifest_asset_gcs_path` (L463), `discover_episode_on_gcs` (L495), `resolve_episode_render_flags` (L527), `package_and_publish_web_delivery` (L590), GPU/VRAM (`>= 21 GiB`) & host RAM probes.
  - `Cell 2 [code]` (682L): ComfyUI install (`>= v0.49.1`), custom node clones (`ComfyUI-MiniMaxH3-Continuation` + **RETIRED** `TTS-Audio-Suite`, `was-node-suite-comfyui`, `Plachtaa/seed-vc`), preflight pack verifier, `probe_minimax_quant_kernels` (L497), `resolve_minimax_precision_and_vae` (L572).
  - `Cell 3 [code]` (178L): HF token resolution, base model downloads + conditional Realism LoRA download (skips when all clips are talking) + **RETIRED** `Kijai/MelBandRoFormer_comfy` prefetch (L169–178).
  - `Cell 4 [code]` (336L): ComfyUI server launch (`--cache-none`, `127.0.0.1:8188`), `REQUIRED_EPISODE_NODES` (L27–60, 29 nodes incl. `LoadAudio`), **RETIRED** `REQUIRED_VOICE_SWAP_NODES` (L62–70, 7 nodes), **RETIRED** `REQUIRED_HARD_AUDIO_LOCK_NODES` (L72–76, 3 nodes), **RETIRED** `verify_seed_vc_v2_runtime_preflight` (L88–178), `verify_comfyui_server_preflight` (L180–286).
  - `Cell 5 [code]` (6,766L): `@param`s (`REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`, `SCHEDULER`), **~2,800+ lines of RETIRED `dialogue_track`/`precision_override`/`voice_swap`/`Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`<Audio 1..3>`/`voice_refs` helpers**, Choice A Relay helpers (`relay_checkpoint_paths`, `partition_episode_render_segments`, `stage_reference_image_for_comfy`, `resolve_ref_image_max_edge_px`), `build_realism_production_graph` (L4308), `build_realism_relay_clip_graph` (L4526), `assemble_relay_chain_segment` (L5308), `resolve_relay_chain_execution_plan` (L5540), `_stage_engine_clip_assets` (L6122), and main per-clip/relay render loop (L6050–6766).
  - `Cell 6 [code]` (1,151L): Watermark helpers (`_apply_platodoom_watermark_standalone` L301–425), `stitch_episode_with_music_bed` (L549–1111 — has 3 legacy `voice_studio_locked`/`voice_swap`/`precision_override` lines at L587–590 alongside legitimate `dialogue_mode == "dialogue_allowed"` speech ducking), `package_and_publish_web_delivery` call (L1122–1136), inline preview (L1145–1151). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Episode_Batch.ipynb` (6 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (mentions retired Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override).
  - `Cell 1 [code]` (1,995L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, `PRECISION="auto"`), `HeadlessGCSColabClient`, OCC FIFO queue engine (`claim_next_fifo_job`, `BatchLeaseHeartbeat`, `release_job_for_session_soft_limit_fenced` recording `SESSION_SOFT_LIMIT_HANDOFF`, `mark_job_completed_fenced`, `fail_or_requeue_job_fenced`), `emit_batch_receipt_and_unassign` (L1132–1174), `resolve_manifest_asset_gcs_path` (L1179), byte-identical `_apply_platodoom_watermark_standalone` (L1486–1610), `package_and_publish_web_delivery` (L1613).
  - `Cell 2 [code]` (682L): Identical to Engine Cell 2 except `#@title` suffix `(1x Per Warm Session)`.
  - `Cell 3 [code]` (122L): Downloads base weights + Realism LoRA + conditional Turbo LoRA (`PRELOAD_TURBO_LORA` or queued demand scan). (Zero RoFormer/Seed-VC downloads here.)
  - `Cell 4 [code]` (336L): Identical to Engine Cell 4 except `COMFY_LOG = "/content/comfyui_episode_batch.log"` and ready print string.
  - `Cell 5 [code]` (7,764L): Same retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/`<Audio>` block as Engine Cell 5 (L140–L4228), `build_episode_clip_graph` (L4313), `build_episode_relay_clip_graph` (L4545), `stitch_episode_with_music_bed` (L6132), FIFO `while True:` drain loop (L6740–7754) with mid-episode `SESSION_SOFT_LIMIT_SEC` check (L6876–6896), `package_and_publish_web_delivery` (L7674), `mark_job_completed_fenced` (L7694), and `emit_batch_receipt_and_unassign(...)` (L7755–7764).

- **`MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (mentions retired Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override/`ref_audios`).
  - `Cell 1 [code]` (804L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`), `HeadlessGCSColabClient` (`cas_update_json` at L351), `resolve_manifest_asset_gcs_path` (L461), `package_and_publish_web_delivery` (L493), GPU/VRAM check. (Note: `EPISODE_ID` `@param` is in Cell 5!)
  - `Cell 2 [code]` (682L): Byte-identical to Engine Cell 2 (`sha=a752b77e887c`).
  - `Cell 3 [code]` (115L): Downloads base weights + `lightx2v/Minimax-h3-Turbo` (`minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors`). Already clean of legacy audio downloads.
  - `Cell 4 [code]` (336L): Identical to Engine Cell 4 except `COMFY_LOG = "/content/comfyui_prompt_lab.log"` and ready print string.
  - `Cell 5 [code]` (7,324L): `@param`s (`EPISODE_ID`, `REROLL_CLIP`, `DRAFT_RESOLUTION`, `STEPS`), same retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/`<Audio>` block (L150–4505), `concat_draft_clips_uniform` (L1166), `build_turbo8_clip_graph` (L4506 — already strips `r34l1sm`), `build_turbo8_relay_clip_graph` (L4687), `_stage_turbo8_clip_assets` (L6216), main render loop (L6150–6864), byte-identical `_apply_platodoom_watermark_standalone` (L7141–7265), concat + watermark + `package_and_publish_web_delivery` (L7268–7317), inline preview (L7319–7324). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Character_Swap.ipynb` (6 cells):**
  - `Cell 0 [md]` (5L): Header & architecture summary (already clean; needs mention of fenced `active.json` & unconditional `runtime.unassign()`).
  - `Cell 1 [code]` (898L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`), `HeadlessGCSColabClient` (`cas_update_json` at L356), `resolve_manifest_asset_gcs_path` (L466), `package_and_publish_web_delivery` (L496), GPU check, `discover_swap_job_on_gcs` (L807), `EXECUTION_MODE` (`full_swap` | `mask_preview_only`), `FORBIDDEN_PROFILE_COMBO` checks (forbids `r34l1sm` & Realism LoRA), parallel fetch of `<Video 1>` and `<Picture 1>`.
  - `Cell 2 [code]` (135L): ComfyUI + `akatz-ai/h3-relay` + FFmpeg + `comfy-kitchen` probe.
  - `Cell 3 [code]` (159L): Conditional downloads + strict Swap V1.5 LoRA SHA-256 verification.
  - `Cell 4 [code]` (135L): Start/reuse ComfyUI server & verify SAM 3.1 + H3 Relay 2.0 nodes.
  - `Cell 5 [code]` (1,243L): SAM 3.1 + H3 Relay 2.0 graph execution (`"ref_audios.ref_audio_0": ["window", 6]` at L433 is the **legitimate source-video audio window**, NOT a legacy voice ref!), mask preview contact sheet, byte-identical `_apply_platodoom_watermark_standalone` (L984–1108), `package_and_publish_web_delivery` (L1204, `full_swap` only), `run_receipt.json` upload (L1221), inline preview (L1236–1243). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Character_Swap_Batch.ipynb` (6 cells):**
  - `Cell 0 [md]` (5L): Header & architecture summary.
  - `Cell 1 [code]` (1,839L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, `PRECISION="auto"`), OCC FIFO queue engine, `emit_batch_receipt_and_unassign` (L979–1018), `resolve_manifest_asset_gcs_path` (L1023), byte-identical `_apply_platodoom_watermark_standalone` (L1330–1454), `package_and_publish_web_delivery` (L1457).
  - `Cell 2–4 [code]` (85L / 136L / 65L): ComfyUI + `h3-relay` + SAM 3.1 + Swap V1.5 weights + server start.
  - `Cell 5 [code]` (839L): FIFO swap drain loop checking `SESSION_SOFT_LIMIT_SEC` between jobs (L375–379), `SAM_TARGET_NOT_FOUND` gate, `"ref_audios.ref_audio_0": ["window", 6]` (legitimate source-video audio window at L287), `mask_preview_only` + `full_swap` handling, `package_and_publish_web_delivery` (L711), `mark_job_completed_fenced` (L762), and `emit_batch_receipt_and_unassign(...)` (L831–839).

- **`Qwen_Image_2_1_Studio.ipynb` (5 cells):**
  - `Cell 0 [md]` (8L): Header & architecture summary.
  - `Cell 1 [code]` (1,044L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN=30`, `SESSION_SOFT_LIMIT_SEC=28800`, `WEIGHT_PRECISION="bf16"`), `HeadlessGCSColabClient`, hardware gates, `claim_image_studio_session` (L761), `SessionHeartbeatThread` (`5.0 s` OCC CAS on `image_studio/session/active.json`, L803–886), `check_shutdown_requested` (L888), `emit_image_studio_receipt_and_unassign` (`PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON`, `state="offline"`, `unassign_invoked=True`, L908–982), guarded by `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` (L985).
  - `Cell 2 [code]` (393L): ComfyUI install, `comfy-kitchen` probe, precision resolution.
  - `Cell 3 [code]` (541L): Official `Comfy-Org/Qwen-Image-2.1` weight download & headless ComfyUI startup (`127.0.0.1:8188`).
  - `Cell 4 [code]` (1,467L): `build_qwen_comfy_prompt_graph` (L358), `execute_single_image_studio_job` (L796 — reference download loop at L843–859 currently passes `ref.get("gcs_object_path")` straight to `gcs.download_cached` **without** an explicit prefix/traversal allowlist check!), `run_image_studio_worker_loop` (L1166 — `WORKER_LOST` orphan recovery & inbox pointer cleanup at L1297–1325, unconditional `finally:` calling `terminate_comfyui_server`, `heartbeat.stop()`, and `emit_image_studio_receipt_and_unassign(..., invoke_unassign=True)` at L1421–1448).

---

## 2. End-to-End Dataflow & Storage Contracts (Merged Part 4 Ground Truth)

### 2.1 Plane 1 `direct_studio/session/active.json` & `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` Contract

Directly inspected in [platodoom/leases.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/leases.py#L1290-L1830) and [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/films_colab.py#L95-L115):

1. **GCS Object Path:** `direct_studio/session/active.json` (`DIRECT_STUDIO_ACTIVE_PATH` in `films_colab.py:95`, `PLANE1_ACTIVE_JSON_PATHS` in `leases.py:1296`).
2. **Plane 1 Liveness Rules (`leases._probe_plane1_gcs_active`, L1732–1829):**
   - Reads `state = str(rec.get("state") or rec.get("status") or "").strip().lower()`.
   - Terminal states (`PLANE1_TERMINAL_STATES`, L1298): `{"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"}`.
   - Active (live) states that block Plane 1: e.g., `"booting"`, `"installing"`, `"downloading_model"`, `"loading_pipeline"`, `"running"`, `"rendering"`, `"assembling"`, `"shutting_down"`.
   - Timestamp field inspected: `rec.get("updated_at") or rec.get("heartbeat_at") or rec.get("started_at")` (ISO-8601 UTC `YYYY-MM-DDTHH:MM:SSZ` or `...fZ`).
   - Stale threshold: `PLANE1_HEARTBEAT_STALE_SEC = 45.0` seconds (`leases.py:1292`). Publishing every **`5.0 s`** via background daemon thread matches `Qwen_Image_2_1_Studio.ipynb`'s `SessionHeartbeatThread` and keeps age `<= 5–10 s` throughout execution.
   - Holder metadata extracted by `leases.py:1803–1812`: `notebook_name`, `session_id`, `state`, `updated_at`, `gpu_name`.
   - Open-tab terminal verification (`leases._open_tab_terminal_verified_in_plane1`, L2198–2224): clears Plane 4 open-tab lock once `direct_studio/session/active.json` has `state in PLANE1_TERMINAL_STATES` (specifically `"offline"`) AND either `rec["session_id"] == local_rec["session_id"]` OR `updated_at >= local_rec["acquired_at"] - 1.0`.
3. **OCC Fencing (`session_id` + `worker_token`):**
   - Mirror `Qwen_Image_2_1_Studio.ipynb` Cell 1 (`claim_image_studio_session` L761, `SessionHeartbeatThread` L803, `emit_image_studio_receipt_and_unassign` L908):
     - Generate `ACTIVE_SESSION_ID = str(SESSION_ID or "").strip() or f"ds_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"` and `ACTIVE_WORKER_TOKEN = f"wt_{secrets.token_hex(8)}"`.
     - **Important Staging Note:** `platodoom/films_colab.py` (`build_configured_episode_notebook_dict` L1315–1328 and `build_configured_swap_notebook_dict` L1850–1857) currently stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`/`JOB_ID`, etc., and does **NOT** require or stamp `SESSION_ID`. Therefore, Direct Studio notebooks MUST NOT fail if `SESSION_ID` is empty (auto-generate `ACTIVE_SESSION_ID` at Cell 1 boot; optionally accept `SESSION_ID = ""  #@param {type:"string"}` or read env/default gracefully).
     - Every heartbeat write and terminal `state = "offline"` transition MUST use `GCS_CLIENT.cas_update_json("direct_studio/session/active.json", _mut)` (backed by `ifGenerationMatch`) and abort silently (`_CASAbort`) without overwriting if `curr["session_id"] != session_id` or `curr["worker_token"] != worker_token` (superseded fencing).
4. **Canonical `direct_studio/session/active.json` Payload Schema:**
   ```json
   {
     "schema_version": "1.0",
     "session_id": "ds_20261231_193000_a1b2c3d4",
     "worker_token": "wt_0123456789abcdef",
     "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
     "channel_id": "knightcore",
     "target_id": "ep_...",
     "state": "running",
     "gpu_name": "NVIDIA A100-SXM4-40GB",
     "gpu_vram_gb": 40.0,
     "unassign_invoked": false,
     "stop_reason": null,
     "message": "Rendering clip 1/3...",
     "error": null,
     "started_at": "2026-12-31T19:30:00Z",
     "updated_at": "2026-12-31T19:30:05Z"
   }
   ```
   On terminal `finally` teardown: transition to `"state": "offline"` (fenced by `session_id` + `worker_token`), `"unassign_invoked": bool(invoke_unassign)`, `"stop_reason": stop_reason` (`"completed"` | `"error"` | `"cancelled"`), `"error": error_message`, `"finished_at": now_iso`, `"updated_at": now_iso`.
5. **Canonical `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` Format (`films_colab.py:96-115, 2430-2470, 2790-2805, 3055-3070`):**
   - Regex parsed by Selenium worker: `r"PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})"` (must be single-line compact JSON printed to stdout + `sys.stdout.flush()` + short `flush_sleep_sec` ~`0.5 s` **BEFORE** calling `google.colab.runtime.unassign()`).
   - Required fields checked by `films_colab.py`:
     - `"unassign_invoked": true` (CRITICAL: `films_colab.py:2442, 2794, 3059` requires `observed_receipt.get("unassign_invoked") is True` to mark `terminal_verified=True` and release Plane 4 local lock `colab_gpu_session.json` immediately!)
     - `"session_id"`, `"worker_token"`, `"notebook_name"`, `"channel_id"`, `"target_id"`, `"ok"` (`bool`), `"stop_reason"` (`"completed"` | `"error"` | `"cancelled"`), `"final_state"` (`"offline"`), `"error"` (if failed), `"elapsed_sec"`, `"finished_at"`.
   - **Note on `unassign_invoked` in Colab vs. local test harnesses:** Mirror `Qwen_Image_2_1_Studio.ipynb:C1:L962-982` (`emit_image_studio_receipt_and_unassign(..., invoke_unassign=True, unassign_fn=None)`) so tests can pass a mock `unassign_fn` and verify `receipt["unassign_invoked"] is True`, while live Colab calls `from google.colab import runtime as colab_runtime; colab_runtime.unassign()`.

### 2.2 Pure Native MiniMax-H3 Audio & Per-Clip Realism LoRA Contract (Merged Part 2 Ground Truth)

Directly inspected in [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py#L3439-L3575) (`assert_pure_native_video_audio`) and [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py#L4125-L4160) (`resolve_clip_realism_lora_active`):

1. **`RETIRED_VOICE_MODE` Fail-Fast Contract (All 3 MiniMax Video Notebooks — `§3.4`, `EC-14`):**
   - Any episode manifest OR clip containing ANY of the following MUST fail fast with an error carrying code **`RETIRED_VOICE_MODE`** (in `Episode_Batch`, raise `StructuralJobError("RETIRED_VOICE_MODE", ...)` so the job fails permanently without retry; in `Episode_Engine` & `Prompt_Lab_Turbo8`, raise `ValueError("RETIRED_VOICE_MODE: ...")` / custom error caught by `finally` teardown so GPU still unassigns cleanly!):
     - `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}` (only `None`, `""`, or `"native"` allowed; other unknown strings fail fast as `INVALID_VOICE_MODE`).
     - Non-empty `voice_swap` (dict or truthy).
     - Non-empty `voice_references`, `voice_refs`, `voices`, or `assets.voices`.
     - Locked `dialogue_track` (`mode == "voice_studio_locked"` OR non-empty `dialogue_track.lines` OR non-empty `dialogue_track` dict with audio lock fields).
     - Prompt / situation text matching `r"<\s*Audio\s+(\d+)\s*>"` (case-insensitive `<Audio N>` tokens).
   - **Preservation rule (`EC-14`):** NEVER reject or promote visual character refs merely because they contain `default_character_ref` or `voice_id` metadata; treat them as pure visual references.
   - **Visual ref cap:** Pure visual refs only (`1 <= len(visual_refs) <= 9`; `0` audio refs).

2. **Strict Per-Clip Realism LoRA (`r34l1sm`) Contract (`§3.5 #4`, `B-04`, `EC-17`):**
   - In `Episode_Engine` (`C3`, `C5`) and `Episode_Batch` (`C5`), resolve Realism LoRA **strictly per clip** (matching `channels.resolve_clip_realism_lora_active`):
     - A clip is talking if ANY of:
       1. `clip.get("realism_lora_active") is False` (explicit manifest flag from Part 2 `channels.py:10236`), OR
       2. `str(clip.get("dialogue_mode") or "").strip().lower() == "dialogue_allowed"`, OR
       3. non-empty spoken `clip.get("dialogue")` list, OR
       4. `re.search(r"<d\b[^>]*>", str(clip.get("prompt") or ""), flags=re.IGNORECASE)` (`<d>...</d>` tag present).
     - When episode profile enables Realism LoRA (`realism_30step`, non-stylized, non-turbo, non-base):
       - **Silent clip** (`not is_talking_clip` and `clip.get("realism_lora_active") is not False`): `eff_use_realism_lora = True` → load `LoraLoaderModelOnly` (`h3-realism-people-t2v-i2v-r2v.safetensors`, strength `0.75`), keep/ensure `r34l1sm` once in `summary:`.
       - **Talking clip** (or `clip.get("realism_lora_active") is False`): `eff_use_realism_lora = False` → bypass Realism LoRA, route through Base Zero-LoRA `MiniMaxH3SigmaShift` (`shift_video=12.0`, `shift_audio=3.0`), strip `r34l1sm` from prompt, log `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
     - In `Prompt_Lab_Turbo8`: always 8-step Turbo (`eff_use_realism_lora = False`), always strips `r34l1sm`.
     - In `Character_Swap` / `Character_Swap_Batch`: Realism LoRA and `r34l1sm` remain strictly forbidden (`FORBIDDEN_PROFILE_COMBO`).

### 2.3 Phase 2 `Qwen_Image_2_1_Studio.ipynb` Path & Receipt Contract (Merged Part 2 Ground Truth)

Directly inspected in [platodoom/image_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py#L63-L68) and [L494–L565](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py#L494-L565):
- **Allowed reference read prefixes (Gate 1 & Gate 2):**
  - `image_studio/<non-empty>` (uploads & job outputs)
  - `refs/<non-empty>` (including `refs/people/...`, `refs/scenes/...`, `refs/assets/...`, `refs/styles/...`, and **`refs/state_variants/<entity_id>/<state_hash>.png`**)
  - Strictly 4-segment `channels/<cid>/sets/<filename>` matching `^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$`
- **Rejected paths:** empty, control chars, `\`, leading/trailing `/`, `//`, `.` or `..` traversal (`INVALID_MEDIA_PATH`), and non-set `channels/<cid>/*` or nested `channels/<cid>/sets/a/b.png` (`FORBIDDEN_MEDIA_PATH`).
- **Receipt & Teardown:** `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` with `"unassign_invoked": true`, `image_studio/session/active.json` transitioned to `"state": "offline"` (fenced by `session_id` + `worker_token`), followed by `google.colab.runtime.unassign()`.
- **`WORKER_LOST` Behavior:** In `run_image_studio_worker_loop` (`Cell 4:L1297-1325`), orphaned `running` jobs from dead/superseded sessions are transitioned via OCC CAS to `status = "failed"`, `error.code = "WORKER_LOST"`, and their `image_studio/inbox/<job_id>.json` pointer is deleted (reconciled on Phase 2 resume by `platodoom/director_room.py` against live GCS object existence).

### 2.4 `{FIFO Batch Notebook}` `36000 s` Handoff & `{Web Delivery Packaging}` Contract

Verified in `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`:
- `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0`.
- `MiniMax_H3_Episode_Batch.ipynb` already implements mid-episode clip-boundary soft-limit check (`Cell 5:L6876-6896`) calling `release_job_for_session_soft_limit_fenced` (`Cell 1:L957-1019`) which records `"outcome": "SESSION_SOFT_LIMIT_HANDOFF"` in `attempts.history`, preserves `completed_clips`, returns job to `QUEUED`, and exits cleanly to `emit_batch_receipt_and_unassign` (`PLATODOOM_BATCH_RECEIPT_JSON` with `unassign_invoked: true` + `runtime.unassign()`).
- `MiniMax_H3_Character_Swap_Batch.ipynb` already checks `SESSION_SOFT_LIMIT_SEC = 36000` between swap jobs (`Cell 5:L375-379`), emits `PLATODOOM_BATCH_RECEIPT_JSON`, and calls `runtime.unassign()`.
- Both Batch notebooks and all 3 Direct Studio notebooks share `package_and_publish_web_delivery(...)` producing `web_<id>.mp4` (`+faststart`, `<= 25%` master), non-black `poster_<id>.jpg` (`<= 150 KiB`), CAS `video_meta.json`, and CAS `feeds/catalog.json` update, plus byte-identical `_apply_platodoom_watermark_standalone`.

---

## 3. Existing Modules & Functions to Reuse / Preserve Intact

### 3.1 Byte-Identical 5-Notebook Watermark Function (MUST REMAIN 100% BYTE-IDENTICAL)

Verified across all 5 MiniMax video notebooks (`sha256` prefix **`beafb6fe63d99a60`**, **7,249 bytes**, 125 lines):

| Notebook | Cell | Line Range | Function |
|---|---|---|---|
| `MiniMax_H3_Episode_Engine.ipynb` | Cell 6 | L301–L425 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Episode_Batch.ipynb` | Cell 1 | L1486–L1610 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | Cell 5 | L7141–L7265 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Character_Swap.ipynb` | Cell 5 | L984–L1108 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Character_Swap_Batch.ipynb` | Cell 1 | L1330–L1454 | `def _apply_platodoom_watermark_standalone(...)` |

> [!WARNING]
> Do NOT modify a single byte of `_apply_platodoom_watermark_standalone` in any of the 5 notebooks. `tests/test_fs038_part3_audio_mastering.py` and `tests/test_fs042_part4_scalable_episode_assembly.py` enforce AST/byte hash equality across all 5 notebooks!

### 3.2 Reusable Existing Notebook Primitives

1. **OCC CAS GCS Client (`HeadlessGCSColabClient.cas_update_json`):**
   - Already present in **all 6 notebooks** (Cell 1):
     - `MiniMax_H3_Episode_Engine.ipynb` `C1:L161-462` (`cas_update_json` at `L353`)
     - `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` `C1:L161-460` (`cas_update_json` at `L351`)
     - `MiniMax_H3_Character_Swap.ipynb` `C1:L164-465` (`cas_update_json` at `L356`)
     - `MiniMax_H3_Episode_Batch.ipynb` `C1:L242-563`
     - `MiniMax_H3_Character_Swap_Batch.ipynb` `C1:L242-563`
     - `Qwen_Image_2_1_Studio.ipynb` `C1:L208-571`
   - Note: In the 3 `{Direct Studio Notebook}`s, `cas_update_json` does not yet catch a custom `_CASAbort` sentinel (unlike `Qwen_Image_2_1_Studio.ipynb:C1:L70,486-490`); reuse `Qwen_Image_2_1_Studio.ipynb`'s exact `_CASAbort` + `SessionHeartbeatThread` + `emit_*_receipt_and_unassign` design pattern for `direct_studio/session/active.json`.
2. **Fenced `5 s` Heartbeat & Receipt Template (`Qwen_Image_2_1_Studio.ipynb` Cell 1 L761–982):**
   - `claim_image_studio_session(...)` → model for `claim_direct_studio_session(...)` writing `direct_studio/session/active.json`.
   - `SessionHeartbeatThread` (`interval_sec=5.0`, `superseded_event`, OCC CAS fenced by `session_id` + `worker_token`) → model for `DirectStudioHeartbeatThread`.
   - `emit_image_studio_receipt_and_unassign(...)` (idempotent guard + fenced `offline` transition + `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:` stdout flush + `unassign_fn` / `colab_runtime.unassign()`) → model for `emit_direct_studio_receipt_and_unassign(...)`.
3. **Preserved MiniMax-H3 Core Pipeline Helpers (DO NOT delete when removing legacy voice modes!):**
   - `resolve_manifest_asset_gcs_path` (Cell 1 of all 5 MiniMax notebooks — already allows `refs/` incl. `refs/state_variants/`, `channels/`, `studio_assets/`; remove dead `cat == "voices"` branch in the 3 video notebooks if desired or reject via `RETIRED_VOICE_MODE` before resolution).
   - `resolve_episode_render_flags` (`Episode_Engine` C1:L527), `discover_episode_on_gcs`, `package_and_publish_web_delivery`.
   - `parse_comfyui_semver`, `_detect_installed_comfyui_version`, `probe_minimax_quant_kernels`, `resolve_minimax_precision_and_vae` (Cell 2).
   - `REQUIRED_EPISODE_NODES` (Cell 4 — keep 28 core MiniMax-H3 / Choice A Relay / Loader / Sampler nodes; drop `LoadAudio` since video clips have `0` audio inputs and zero voice-swap/hard-lock audio graphs — verified via call-site audit!).
   - Choice A Latent-Space Relay Race helpers (Cell 5 of all 3 video notebooks): `format_clip_index_token`, `relay_checkpoint_paths`, `expected_relay_clip_counts`, `relay_meta_checkpoint_path`, `load_relay_meta`, `save_relay_meta`, `record_clip_relay_meta` (simplified to pure native!), `should_reuse_standalone_clip_checkpoint` (simplified to pure native!), `resolve_clip_continuation_nb`, `partition_episode_render_segments`, `should_enable_context_windows`, `require_probed_vram_gb`, `check_host_ram_preflight`, `extract_clip_ref_guides`, `find_save_video_node_id`, `stage_reference_image_for_comfy`, `resolve_ref_image_max_edge_px`, `strip_realism_trigger_from_prompt`, `ensure_realism_trigger_in_prompt`, `is_valid_rendered_clip`, `submit_comfyui_clip`, `submit_comfyui_relay_pass`, `verify_safetensors_latent_file`, `verify_relay_video_part`, `verify_relay_audio_part`, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan`.
   - `stitch_episode_with_music_bed` (`Episode_Engine` C6:L549, `Episode_Batch` C5:L6132) and `concat_draft_clips_uniform` (`Prompt_Lab_Turbo8` C5:L1166) — preserve speech-ducked music bed & loudness mastering for native talking episodes (`dialogue_mode == "dialogue_allowed"` / `<d>` tags), stripping ONLY legacy `dialogue_track` / `voice_swap` / `precision_override` checks!
   - Character Swap `ref_audios.ref_audio_0: ["window", 6]` (`Character_Swap` C5:L433, `Character_Swap_Batch` C5:L287) — this feeds the **source `<Video 1>` audio window** into H3 Relay 2.0, NOT a legacy voice reference; MUST BE PRESERVED.

---

## 4. Required Code Edits, Additions & Callers (By Notebook)

### 4.1 Complete Removal Map of Legacy Video Voice Modes (All 3 MiniMax Video Notebooks)

Applies identically to:
- `notebooks/MiniMax_H3_Episode_Engine.ipynb`
- `notebooks/MiniMax_H3_Episode_Batch.ipynb`
- `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`

#### Cell 0 (Markdown)
- Remove all prose describing `Plachtaa/seed-vc` v2.0, `RVC v2`, `Mel-Band RoFormer`, `TTS-Audio-Suite`, `WAS-NS` / `WASAudioReverb`, `AudioMerge`, `Voice-Swap`, `Hard-Audio-Lock` / `precision_override` / `audio_denoise_mask`, and `ref_audios` / `<Audio 1..3>`.
- Update to describe: **100% Pure Native MiniMax-H3 Audio** (`0` voice refs, `1..9` visual refs, `RETIRED_VOICE_MODE` fail-fast), per-clip Realism LoRA bypass on talking clips, and (for the 2 Direct Studio video notebooks) fenced `5 s` `direct_studio/session/active.json` heartbeats + unconditional `finally` `runtime.unassign()`.

#### Cell 1 (GCS Backbone & Manifest Helpers)
- Add `assert_pure_native_video_audio_nb(episode_manifest)` (matching `platodoom/channels.py:3439-3575` semantics):
  - Checks both episode-level and per-clip fields: rejects `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}` (and any unknown non-`"native"` string), non-empty `voice_swap`, `voice_references`, `voice_refs`, `voices`, `assets.voices`, locked/non-empty `dialogue_track`, and `<Audio N>` tokens (`r"<\s*Audio\s+(\d+)\s*>"`) in `prompt` / `situation`.
  - Fails fast with `RETIRED_VOICE_MODE` (`StructuralJobError("RETIRED_VOICE_MODE", ...)` in `Episode_Batch`; `ValueError("RETIRED_VOICE_MODE: ...")` in `Episode_Engine` & `Prompt_Lab_Turbo8`).
  - Does NOT reject visual refs that carry `default_character_ref` or `voice_id`.
- In `Episode_Engine` & `Prompt_Lab_Turbo8` ONLY: add Direct Studio `direct_studio/session/active.json` claim, `5 s` `DirectStudioHeartbeatThread`, and idempotent `emit_direct_studio_receipt_and_unassign` (see §4.2 below).

#### Cell 2 (ComfyUI Install & Preflight — currently 682L in all 3 notebooks)
- **Update `#@title`** to remove `Authentic Seed-VC v2.0` reference.
- **DELETE** constants & repos:
  - `TTS_AUDIO_SUITE_REPO`, `WAS_SUITE_REPO`, `TTS_AUDIO_SUITE_DIR`, `WAS_SUITE_DIR` (L15–20)
  - `SEED_VC_V2_REPO`, `SEED_VC_V2_DIR`, `SEED_VC_V2_MINIMAL_PIP_PACKAGES` (L23–38)
- **DELETE** functions:
  - `_check_seed_vc_v2_yaml_speech_mode` (L84–125)
  - `verify_seed_vc_v2_repo_on_disk` (L126–172)
  - `patch_seed_vc_v2_compat` (L265–400)
- **CLEAN** `verify_comfyui_and_node_packs_preflight` (L173–264):
  - Remove `TTS-Audio-Suite`, `was-node-suite-comfyui`, and `seed_vc_v2_dir` checks; keep ComfyUI `>= v0.49.1` and `ComfyUI-MiniMaxH3-Continuation` (`continuation_nodes.py`) verification.
- **CLEAN** install/clone section (L423–485):
  - Keep `_clone_or_update_repo(CONTINUATION_NODE_REPO, CONTINUATION_NODE_DIR, "continuation_nodes.py")`.
  - Delete clones of `TTS_AUDIO_SUITE_REPO`, `WAS_SUITE_REPO`, `SEED_VC_V2_REPO`, call to `patch_seed_vc_v2_compat`, requirements install loop for `(TTS_AUDIO_SUITE_DIR, WAS_SUITE_DIR)`, and `_seed_vc_v2_pip` install.
- **KEEP** `parse_comfyui_semver`, `_detect_installed_comfyui_version`, `_clone_or_update_repo`, `probe_minimax_quant_kernels` (L497–571), `resolve_minimax_precision_and_vae` (L572–682).

#### Cell 3 (Model Downloads)
- **`MiniMax_H3_Episode_Engine.ipynb` (currently 178L):**
  - Clean `_boot_clip_is_talking(c)` (L128–138): remove `dialogue_track`, `voice_mode in ("voice_swap", "precision_override")`, and `voice_swap` checks; replace with pure-native per-clip check (`c.get("realism_lora_active") is False` OR `dialogue_mode == "dialogue_allowed"` OR non-empty `c.get("dialogue")` OR `<d>` tag in `prompt`). Also run `assert_pure_native_video_audio_nb(ACTIVE_EPISODE)` early!
  - Delete `all_clips_dialogue_locked` (L121–125) and `any_clip_needs_roformer` (L142–144).
  - **DELETE** `Kijai/MelBandRoFormer_comfy` / `MelBandRoformer_fp16.safetensors` download block (L169–178).
  - Keep Realism LoRA conditional skip when ALL clips are talking (downloads Realism LoRA whenever `BOOT_RENDER_FLAGS["use_realism_lora"]` is true and at least one clip is silent!).
- **`MiniMax_H3_Episode_Batch.ipynb` (122L) & `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (115L):**
  - Already have 0 RoFormer/Seed-VC/RVC weight downloads; clean only `verify_comfyui_and_node_packs_preflight(COMFY_DIR)` call if signature changed.

#### Cell 4 (ComfyUI Launch & Node Preflight — currently 336L in all 3 notebooks)
- **Update `#@title`** to remove `Voice-Swap, Hard-Lock & Seed-VC v2.0`.
- **DELETE:**
  - `SEED_VC_V2_DIR`, `SEED_VC_V2_REQUIRED_MODULES` (L15–25)
  - `REQUIRED_VOICE_SWAP_NODES` (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`, L62–70)
  - `REQUIRED_HARD_AUDIO_LOCK_NODES` (`VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask`, L72–76)
  - `verify_seed_vc_v2_runtime_preflight` (L88–178)
- **CLEAN** `REQUIRED_EPISODE_NODES` (L27–60):
  - Remove `"LoadAudio"` (L53) — 28 pure-native core nodes remain (verified zero callers of `LoadAudio` once voice refs / voice swap / hard lock are removed!).
- **CLEAN** `verify_comfyui_server_preflight` (L180–286) & call site (L323–336):
  - Probe strictly `REQUIRED_EPISODE_NODES` (28 core nodes) and ComfyUI `>= v0.49.1`; drop `required_voice_swap_nodes`, `required_hard_lock_nodes`, and `verify_seed_vc_v2`.

#### Cell 5 (Render Engine & Graph Builders) & `Episode_Engine` Cell 6 (Assembly)
Exact line ranges in **Episode Engine (`E`)**, **Episode Batch (`B`)**, and **Prompt Lab Turbo8 (`T`)**:

1. **DELETE retired constants (top of Cell 5):**
   - `MIN_VOICE_DURATION_SEC`, `MAX_VOICE_DURATION_SEC`, `MAX_TOTAL_VOICE_DURATION_SEC`, `MAX_VOICE_REFS_PER_CLIP`, `MAX_MIXED_REFS_PER_CLIP` (`E:L29-33`, `B:L16-20`, `T:L29-33`) — enforce `MAX_VISUAL_REFS_PER_CLIP = 9` instead.
   - `DIALOGUE_GUIDE_SAMPLE_RATE`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN`, `DIALOGUE_MASTER_SAMPLE_RATE`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN`, `STANDALONE_AUDIO_TOKENS_BY_FRAMES`, `CHAINED_AUDIO_TOKENS_BY_FRAMES` (`E:L49-54`, `B:L36-41`, `T:L49-54`) — note: check `RELAY_AUDIO_SAMPLE_RATE = 32000` is KEPT for Choice A Relay!
   - `VOICE_SWAP_*`, `DEFAULT_ROFORMER_MODEL`, `SEED_VC_V2_*`, `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC`, `VALID_CLIP_VOICE_MODES`, `VALID_ROOM_ACOUSTICS_PRESETS`, `ROOM_ACOUSTICS_PRESET_SPECS` (`E:L1693-1761`, `B:L1707-1775`, `T:L1927-1995`).
   - **KEEP** `REF_IMAGE_MAX_EDGE_PX = 1536` (`E:L1692`, `B:L1706`, `T:L1926`) and `resolve_ref_image_max_edge_px`!

2. **DELETE retired `precision_override` / locked `dialogue_track` functions:**
   - `_raise_dialogue_preflight_error`, `is_dialogue_track_locked`, `clip_dialogue_hash`, `resolve_clip_dialogue_spec`, `probe_wav_exact_samples`, `verify_dialogue_wav_pair`, `download_dialogue_wav_pair_hash_scoped` (`E:L150-514`, `B:L140-507`, `T:L150-514`).
   - `check_clip_dialogue_hash_match` (`E:L592-616`, `B:L585-609`, `T:L591-615`).
   - `encode_master_wav_to_relay_flac`, `resample_relay_flac_to_48k`, `remux_standalone_clip_with_master_audio`, `resample_standalone_clip_audio_to_48k` (`E:L702-1004`, `B:L695-997`, `T:L701-1003` — check `concat_draft_clips_uniform` in `T:L1166-1406` no longer needs `resample_standalone_clip_audio_to_48k` when `target_audio_sample_rate` is uniform or uses its own ffmpeg normalize pass!).

3. **DELETE retired `voice_swap` / `Seed-VC v2.0` / `RVC v2` / `Mel-Band RoFormer` / `WASAudioReverb` / Hard-Audio-Lock / `<Audio>` functions:**
   - `_raise_voice_swap_error` through `check_clip_audio_fingerprint_match` (KEEP ONLY `resolve_ref_image_max_edge_px`!):
     - `resolve_clip_voice_mode_nb`, `resolve_room_acoustics_nb`, `_evaluate_voice_ref_hygiene_nb`, `resolve_clip_voice_swap_spec`, `compute_voice_swap_spec_hash`, `verify_and_stage_voice_swap_assets`
     - `align_wav_32k_to_800_samples_nb`, `build_chained_guide_32k_window_wav`, `compute_hard_audio_mask_tokens`, `write_hard_audio_denoise_mask_png`
     - `offload_minimax_vram_for_voice_swap`, `SEED_VC_V2_REQUIRED_WEIGHTS`, `ensure_seed_vc_v2_weights_downloaded`, `run_seed_vc_v2_conversion`, `align_converted_vocal_to_source_stem`
     - `build_room_acoustics_reverb_inputs`, `build_voice_swap_stage1_separation_graph`, `_probe_audio_metrics_ffmpeg`, `assert_vocal_stem_audible`, `build_voice_swap_stage3_to_4_graph`, `build_voice_swap_stage2_to_4_graph`
     - `build_precision_override_acoustic_mix_graph`, `prepare_precision_override_ambient_bed`, `verify_output_audio_quality_and_parity`, `apply_headroom_limiter_and_package_clip_audio`, `submit_comfyui_audio_graph`, `_extract_lossless_clip_audio`, `execute_post_render_voice_swap_clip`, `execute_post_render_precision_override_audio`, `mux_standalone_clip_with_audio_lossless_video`, `check_clip_audio_fingerprint_match`
     - Exact spans: `E:L1762-4203` (keeping L1769–1785 `resolve_ref_image_max_edge_px`), `B:L1776-4217` (keeping L1783–1799), `T:L1996-4437` (keeping L2003–2019).
   - `probe_voice_duration_sec` (`E:L4237-4256`, `B:L4218-4228`, `T:L4486-4505`).

4. **SIMPLIFY preserved Relay/Checkpoint helpers (pure native):**
   - `record_clip_relay_meta` (`E:L617`, `B:L610`, `T:L616`): drop `dialogue_track_hash`, `voice_swap_hash`, `voice_swap_telemetry`, `precision_override_telemetry`; record `"voice_mode": "native"`.
   - `should_reuse_standalone_clip_checkpoint` (`E:L1005`, `B:L998`, `T:L1004`): drop `episode_has_dialogue_lock`, `dialogue_track_hash`, `desired_voice_swap_hash`, and `resample_standalone_clip_audio_to_48k` mismatch branches; keep file validity, dimensions, duration, and GCS checkpoint download reuse.
   - `resolve_relay_chain_execution_plan` (`E:L5540`, `B:L5560`, `T:L5659`): drop `dialogue_track_hash` and `voice_swap_hash` invalidation checks; keep segment/checkpoint/reroll resume logic.

5. **CLEAN ComfyUI Graph Builders & Enforce Per-Clip Realism LoRA + Zero `ref_audios` / Zero Hard-Lock:**
   - `Episode_Engine`: `build_realism_production_graph` (`E:L4308-4525`) & `build_realism_relay_clip_graph` (`E:L4526-4969`)
   - `Episode_Batch`: `build_episode_clip_graph` (`B:L4313-4537`) & `build_episode_relay_clip_graph` (`B:L4545-4995`)
   - `Prompt_Lab_Turbo8`: `build_turbo8_clip_graph` (`T:L4506-4686`) & `build_turbo8_relay_clip_graph` (`T:L4687-5089`)
   - In ALL 6 graph-builder functions:
     - Remove `audio_filenames` / `LoadAudio` / `ref_audios.ref_audio_*` node injection (if non-empty `audio_filenames` or `voice_refs` passed, fail fast with `RETIRED_VOICE_MODE`).
     - Remove `dialogue_guide_audio_filename`, `dialogue_denoise_mask_filename`, `dialogue_speech_token_spans`, `voice_mode`, `VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask` hard-audio-lock subgraph.
     - Remove `has_audio_refs` from `ensure_realism_trigger_in_prompt`.
     - In `Episode_Engine` & `Episode_Batch` (both standalone and relay builders): resolve `eff_use_realism_lora` **strictly per clip** honoring:
       - `realism_lora_active: bool | None` (if `False`, force `eff_use_realism_lora = False`),
       - `dialogue_mode == "dialogue_allowed"`,
       - non-empty `dialogue` list on `clip`,
       - `<d>` tag regex `r"<d\b[^>]*>"` in `prompt`.
       - When bypassed on a talking clip: emit `MiniMaxH3SigmaShift` (no `LoraLoaderModelOnly`), call `strip_realism_trigger_from_prompt(prompt)`, set scheduler (`raw_sched` if in `("simple", "beta")`, else `"simple"` when `int(steps) == 20 or is_talking_clip` else `"beta"`), and print `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
       - When active on a silent clip in photorealistic `realism_30step`: emit `LoraLoaderModelOnly` (`h3-realism-people-t2v-i2v-r2v.safetensors`, `strength_model=float(realism_strength)`) and `ensure_realism_trigger_in_prompt(prompt)`.

6. **CLEAN Asset Staging & Main Render Loop (Cell 5 of all 3 video notebooks) & Assembly (`Episode_Engine` Cell 6 / `Episode_Batch` Cell 5):**
   - Call `assert_pure_native_video_audio_nb(episode)` at the top of Cell 5 (`Episode_Engine`, `Prompt_Lab_Turbo8`) and immediately after loading `episode_doc` inside `Episode_Batch`'s `try:` block (so legacy batch jobs fail fast as `StructuralJobError("RETIRED_VOICE_MODE", ...)` without retrying!).
   - In `_stage_engine_clip_assets` (`E:L6122`), `_stage_batch_clip_assets` (`B:L6900`), and `_stage_turbo8_clip_assets` (`T:L6216`):
     - Delete `voice_refs` / `voice_references` staging, `<Audio N>` checks, `probe_voice_duration_sec` checks, `verify_and_stage_voice_swap_assets`, `download_dialogue_wav_pair_hash_scoped`, `build_chained_guide_32k_window_wav`, `write_hard_audio_denoise_mask_png`.
     - Enforce `1 <= len(visual_refs) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`).
     - Pass `realism_lora_active=seg_clip.get("realism_lora_active")`, `dialogue_mode=seg_clip.get("dialogue_mode")`, `has_spoken_dialogue=bool(seg_clip.get("dialogue"))` into the graph builders.
   - In main render loops: delete `execute_post_render_voice_swap_clip`, `execute_post_render_precision_override_audio`, `mux_standalone_clip_with_audio_lossless_video`, `resample_standalone_clip_audio_to_48k`, `resample_relay_flac_to_48k`, `episode_has_dialogue_lock`, and `staged_rvc_files` cleanup (`B:C5:L6770`).
   - In `stitch_episode_with_music_bed` (`Episode_Engine` C6:L583-595 & `Episode_Batch` C5:L6185-6196):
     - Replace `has_dialogue_locked_clips` legacy checks (`voice_studio_locked`, `voice_swap`, `precision_override`) with pure-native talking episode detection (`dialogue_mode == "dialogue_allowed"` OR non-empty `cl.get("dialogue")` OR `<d>` tag in `cl.get("prompt")`), preserving speech-ducked music-bed mixing (`sidechaincompress` + loudness normalization) for native talking episodes!
   - In `concat_draft_clips_uniform` (`Prompt_Lab_Turbo8` C5:L1166 & L7276): drop `episode_has_dialogue_lock` / `DIALOGUE_MASTER_SAMPLE_RATE` argument and pass `target_audio_sample_rate=None`.

---

### 4.2 Direct Studio Fenced `5 s` `active.json` Heartbeat & Unconditional `finally` `runtime.unassign()` (All 3 `{Direct Studio Notebook}`s)

Applies to:
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cells 1..6; 7 total cells)
2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cells 1..5; 6 total cells)
3. `notebooks/MiniMax_H3_Character_Swap.ipynb` (Cells 1..5; 6 total cells)

**Exact Architecture & Insertion Points (EC-22, §3.7.1 Plane 1, B-09):**

1. **Cell 1 (Define + Claim + Start `5 s` Heartbeat):**
   - Keep existing `#@param` names intact (`films_colab.py` stamps them via `_stamp_param_line`); optionally add `SESSION_ID = ""  #@param {type:"string"}` (auto-generates `ds_<utc>_<hex8>` if empty).
   - Add `_CASAbort` handling to `HeadlessGCSColabClient.cas_update_json` (identical to `Qwen_Image_2_1_Studio.ipynb:C1:L70,486-490`).
   - Add constants:
     - `DIRECT_STUDIO_SCHEMA_VERSION = "1.0"`
     - `DIRECT_STUDIO_ACTIVE_PATH = "direct_studio/session/active.json"`
     - `DIRECT_STUDIO_RECEIPT_PREFIX = "PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:"`
     - `DIRECT_STUDIO_NOTEBOOK_NAME = "<exact .ipynb filename>"`
   - Add functions (modeled directly on `Qwen_Image_2_1_Studio.ipynb:C1:L761-982`):
     - `claim_direct_studio_session(gcs, *, session_id, worker_token, notebook_name, channel_id, target_id, gpu_name, gpu_vram_gb, state="booting", message="") -> dict`
     - `class DirectStudioHeartbeatThread` (`interval_sec=5.0`, `superseded_event`, OCC CAS on `direct_studio/session/active.json` checking BOTH `session_id` AND `worker_token`, updating `updated_at` every `5 s`).
     - `emit_direct_studio_receipt_and_unassign(gcs, *, session_id, worker_token, notebook_name, channel_id, target_id, stop_reason, ok, started_mono, heartbeat=None, error_message=None, invoke_unassign=True, unassign_fn=None, flush_sleep_sec=0.5) -> dict`:
       - Guarded by idempotent `_DIRECT_STUDIO_TEARDOWN_DONE` flag so double-teardown never happens.
       - Stops `heartbeat` first (`heartbeat.stop()`).
       - Transitions `direct_studio/session/active.json` via fenced OCC CAS (`session_id` + `worker_token`) to `"state": "offline"`, `"unassign_invoked": bool(invoke_unassign)`, `"stop_reason": stop_reason`, `"error": error_message`, `"finished_at": now_iso`, `"updated_at": now_iso`.
       - Emits single-line `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:<json>` (`flush=True` + `sys.stdout.flush()` + `time.sleep(flush_sleep_sec)`).
       - Unconditionally invokes `unassign_fn()` or `from google.colab import runtime as colab_runtime; colab_runtime.unassign()` when `invoke_unassign=True`.
   - At the bottom of Cell 1 (after `GCS_CLIENT` init and GPU probe, wrapped in `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` for the new lifecycle boot OR guarded cleanly so notebook execution runs identically in Colab while unit tests can import the helpers cleanly!):
     - Create `DIRECT_STUDIO_SESSION_ID`, `DIRECT_STUDIO_WORKER_TOKEN`, `DIRECT_STUDIO_STARTED_MONO = time.monotonic()`.
     - Call `claim_direct_studio_session(...)` and start `DIRECT_STUDIO_HEARTBEAT = DirectStudioHeartbeatThread(..., interval_sec=5.0); DIRECT_STUDIO_HEARTBEAT.start()`.
     - If a post-claim gate fails inside Cell 1 (e.g., `Character_Swap` `FORBIDDEN_PROFILE_COMBO` or 0-byte asset fetch at L842–890), catch `BaseException` and call `emit_direct_studio_receipt_and_unassign(..., stop_reason="error", ok=False, error_message=str(exc))` before re-raising!

2. **Intermediate Cells (Cells 2, 3, 4 in all 3 Direct Studio notebooks + Cell 5 in `Episode_Engine`):**
   - Update `DIRECT_STUDIO_HEARTBEAT.set_state(state=..., message=...)` at cell start (`"installing"`, `"downloading_model"`, `"loading_pipeline"`, `"rendering"`).
   - Wrap executable body in `try: ... except BaseException as _ds_exc:` → call `emit_direct_studio_receipt_and_unassign(..., stop_reason=("cancelled" if isinstance(_ds_exc, KeyboardInterrupt) else "error"), ok=False, error_message=str(_ds_exc))` then `raise`!
   - **Why this is mandatory (`EC-22`):** In Colab `Run All`, an exception or user interrupt in Cell 2, 3, 4, or 5 halts execution immediately and NEVER runs the last cell. Without per-cell `except BaseException:` teardown, `direct_studio/session/active.json` would remain live until `45 s` stale expiry and the Colab GPU would NOT call `runtime.unassign()`!

3. **Final Cell (`Episode_Engine` Cell 6, `Prompt_Lab_Turbo8` Cell 5, `Character_Swap` Cell 5):**
   - Wrap the entire executable run block (after helper definitions) in:
     ```python
     _ds_ok = False
     _ds_stop_reason = "error"
     _ds_error = None
     try:
         # ... render / assemble / package / publish / inline display ...
         # (For Character_Swap: covers BOTH `full_swap` and `mask_preview_only` paths!)
         _ds_ok = True
         _ds_stop_reason = "completed"
     except KeyboardInterrupt as _ds_kb:
         _ds_stop_reason = "cancelled"
         _ds_error = f"Cancelled by operator: {_ds_kb}"
         raise
     except BaseException as _ds_exc:
         _ds_stop_reason = "error"
         _ds_error = f"{type(_ds_exc).__name__}: {_ds_exc}"
         raise
     finally:
         DIRECT_STUDIO_FINAL_RECEIPT = emit_direct_studio_receipt_and_unassign(
             GCS_CLIENT,
             session_id=DIRECT_STUDIO_SESSION_ID,
             worker_token=DIRECT_STUDIO_WORKER_TOKEN,
             notebook_name=DIRECT_STUDIO_NOTEBOOK_NAME,
             channel_id=...,
             target_id=...,
             stop_reason=_ds_stop_reason,
             ok=_ds_ok,
             started_mono=DIRECT_STUDIO_STARTED_MONO,
             heartbeat=globals().get("DIRECT_STUDIO_HEARTBEAT"),
             error_message=_ds_error,
             invoke_unassign=True,
         )
     ```
   - **CRITICAL Ordering:** Emit `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` and call `runtime.unassign()` **AFTER** `package_and_publish_web_delivery(...)` and `run_receipt.json` upload complete (and inside `finally:` even on error/cancel), so GCS outputs are 100% durable before the VM disconnects!

---

### 4.3 `Qwen_Image_2_1_Studio.ipynb` Verification & Alignment Edits

Directly verified against [Qwen_Image_2_1_Studio.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Qwen_Image_2_1_Studio.ipynb) (5 cells):
- **Already compliant:**
  - `PLATODOOM_NOTEBOOK_IMPORT_ONLY` guards on Cells 1, 2, 3, 4.
  - Fenced `5.0 s` `SessionHeartbeatThread` (`session_id` + `worker_token` OCC CAS on `image_studio/session/active.json`, `Cell 1:L803-886`).
  - `emit_image_studio_receipt_and_unassign` (`Cell 1:L908-982`) emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` with `"unassign_invoked": true`, sets `active.json` `"state": "offline"` (or `"error"` on crash), and invokes `google.colab.runtime.unassign()`.
  - `run_image_studio_worker_loop` (`Cell 4:L1166-1448`) recovers orphaned `running` jobs from superseded sessions as `failed` / `WORKER_LOST` and deletes stale inbox pointers (`L1297-1325`), and executes unconditional `finally:` teardown (`L1421-1448`).
  - `0` hardcoded LLM system prompts.
- **Identified Gaps to Align in Part 5:**
  1. **Explicit Reference Path Allowlist (`Cell 4:L843-845`):** Currently `execute_single_image_studio_job` passes `ref.get("gcs_object_path")` directly to `gcs.download_cached(ref_gcs_path, cache_dir)` with **zero** prefix/traversal validation. Add `validate_image_studio_reference_path(object_path: str) -> str` (mirroring `platodoom/image_studio.py:494-538` Gate 1/2):
     - Permits `image_studio/<non-empty>`, `refs/<non-empty>` (explicitly covering `refs/state_variants/<entity_id>/<state_hash>.png`), and 4-segment `channels/<cid>/sets/<filename>` (`^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$`).
     - Rejects traversal (`..`/`.`), backslashes, leading/trailing `/`, `//`, control chars (`INVALID_MEDIA_PATH`), and non-set `channels/<cid>/*` or nested `channels/<cid>/sets/a/b.png` (`FORBIDDEN_MEDIA_PATH`) before calling `gcs.download_cached(...)`!
  2. **Early Boot Failure Unassign (`Cell 2` & `Cell 3`):** Currently, if Cell 2 (`L375-384`) or Cell 3 (`L530-541`) raises an exception after Cell 1 claimed `active.json` and started `HEARTBEAT`, it marks `active.json` `"error"` and stops `HEARTBEAT` but does **not** emit `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` or call `runtime.unassign()` (leaving the GPU allocated on boot crash!). Wrapping Cell 2 & Cell 3's top-level runtime blocks (`if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):`) in `except BaseException:` calling `emit_image_studio_receipt_and_unassign(..., final_state="error", stop_reason="error", invoke_unassign=True)` closes this leak cleanly.
  3. **Verify `Cell 0` markdown & `Cell 4` docstring** reflect `refs/` (including `refs/state_variants/`) and `channels/<cid>/sets/` read support.

---

### 4.4 `MiniMax_H3_Character_Swap_Batch.ipynb` Verification & Alignment Check

Directly verified against [MiniMax_H3_Character_Swap_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap_Batch.ipynb) (6 cells):
- **Already compliant:**
  - `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0` (`Cell 1:L9-12`).
  - Checks `SESSION_SOFT_LIMIT_SEC` between jobs (`Cell 5:L375-379`), calls `package_and_publish_web_delivery` (`Cell 5:L711`), calls `mark_job_completed_fenced` (`Cell 5:L762`), emits `PLATODOOM_BATCH_RECEIPT_JSON` with `"unassign_invoked": bool(unassign_available)` (`Cell 1:L1010-1017`), and calls `_colab_runtime.unassign()` (`Cell 5:L831-839`).
  - `resolve_manifest_asset_gcs_path` (`Cell 1:L1023-1052`) already allows `refs/` (including `refs/state_variants/`), `channels/`, `studio_assets/`, `submissions/`, `platodoomsocial/`.
  - `_apply_platodoom_watermark_standalone` (`Cell 1:L1330-1454`) is 100% byte-identical (`beafb6fe63d99a60`).
  - `0` legacy `Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`voice_swap`/`precision_override` code; `"ref_audios.ref_audio_0": ["window", 6]` (`Cell 5:L287`) is the legitimate source-video audio window.
- **Minor Verification Item:** Confirm that if an unhandled error occurs inside the outer Cell 5 drain loop (outside the per-job `try/except`), `emit_batch_receipt_and_unassign(...)` is still guaranteed to run via an outer `try: ... finally:` around `while True:` (currently `emit_batch_receipt_and_unassign` at `Cell 5:L831` is bare after `while True:`, same in `Episode_Batch:C5:L7755` — wrapping the `while True:` drain loop in `try: ... finally: emit_batch_receipt_and_unassign(...)` in BOTH FIFO Batch notebooks guarantees zero GPU leak even on unexpected outer-loop errors!).

---

## 5. Upstream Callers, Downstream Consumers & Test Impact

### 5.1 Upstream Python Callers (READ-ONLY — Do NOT Edit in Part 5)
- [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/films_colab.py):
  - `build_configured_episode_notebook_dict` (L1218): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `SCHEDULER`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`; runs `_assert_notebook_has_no_hardcoded_secrets` and `_assert_episode_notebook_has_no_legacy_seed_vc_v1` (removing all Seed-VC cleanly satisfies this guard!).
  - `build_configured_swap_notebook_dict` (L1766): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`.
  - `build_configured_batch_notebook_dict` (L3780): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`.
  - `build_configured_image_studio_notebook_dict` (L6251): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `WEIGHT_PRECISION`.
    - **Read-Only Upstream Defect Observation (DO NOT edit in Part 5):** Line 6365 of `platodoom/films_colab.py` contains a pre-existing pasted guard `if qkind == "episodes":` inside `build_configured_image_studio_notebook_dict` where `qkind` is undefined (`NameError` if called directly). Noted for awareness only; strictly outside Part 5's `notebooks/` file boundary.
  - `_run_selenium_colab_episode_worker` (L2243): parses `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:<json>` via `parse_direct_studio_receipt_from_output` (L99) BEFORE evaluating `dialogErrors`, and releases Plane 4 lock with `terminal_verified=True` when `observed_receipt.get("unassign_invoked") is True`.
  - `run_selenium_colab_batch_worker` (L4193): parses `PLATODOOM_BATCH_RECEIPT_JSON:<json>`.
  - `_run_selenium_colab_image_studio_worker` (L6633): parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>`.
- [platodoom/leases.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/leases.py):
  - `_probe_plane1_gcs_active` (L1732) & `_open_tab_terminal_verified_in_plane1` (L2198): reads `image_studio/session/active.json`, `voice_studio/session/active.json`, and `direct_studio/session/active.json` (`45.0 s` staleness window, terminal states `{"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"}`).
- [platodoom/director_room.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/director_room.py):
  - Phase 2 launches `Qwen_Image_2_1_Studio.ipynb` (`refs/state_variants/...` + `channels/<cid>/sets/...`), reconciles `WORKER_LOST`, waits for `unassign_invoked: true` + `active.json` `offline`, then Phase 3 launches `MiniMax_H3_Episode_Batch.ipynb`.
- [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py) & [platodoom/image_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py):
  - Define canonical `assert_pure_native_video_audio`, `resolve_clip_realism_lora_active`, and `validate_media_proxy_path` / `derive_reference_source_kind` contracts mirrored in the 6 notebooks.

### 5.2 Existing Test Suites Touching the 6 Notebooks

- **Must continue passing (preserved invariants — cell counts, watermark byte-parity, relay, assembly, batch autocontinue, Image Studio, Part 4 4-plane lock):**
  - `tests/test_fs038_part2_colab_graphs.py` (cell counts, watermark, graph contracts)
  - `tests/test_fs038_part3_audio_mastering.py` (5-notebook byte-identical `_apply_platodoom_watermark_standalone`, cell counts, `stitch_episode_with_music_bed`)
  - `tests/test_fs042_part3_colab_relay_engine.py` (Choice A Relay engine, cell counts)
  - `tests/test_fs042_part4_scalable_episode_assembly.py` (O(1) assembly, watermark byte-parity, cell counts)
  - `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` (Batch `36000 s` `SESSION_SOFT_LIMIT_HANDOFF`, cell count = 6)
  - `tests/test_fs037_part1_image_studio_engine.py` & `tests/test_fs040_part1_comfyui_worker_and_store.py` (`Qwen_Image_2_1_Studio.ipynb`)
  - `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py` (4-plane lock, `direct_studio/session/active.json`, `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`)
  - `tests/test_colab_drive_notebook_sync.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_batch_architecture_and_ui.py`
- **Legacy pre-FS-050 voice-mode test suites (directly assert retired `Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`precision_override`/`voice_swap` code that FS-050 §3.4 explicitly removes):**
  - `tests/test_fs043_part4_colab_audio_guided_rendering.py` (legacy `dialogue_track` / `voice_studio_locked`)
  - `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` (legacy `voice_swap` + hard-audio-lock)
  - `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py` (legacy `Plachtaa/seed-vc` v2.0 + `WASAudioReverb`)
  - *(Note: Part 5 implementation should add a dedicated `tests/test_fs050_part5_colab_media_notebooks.py` verifying all FS-050 Part 5 contracts—zero retired voice modes across all 3 video notebooks, `RETIRED_VOICE_MODE` fail-fast, per-clip Realism LoRA bypass, 5-notebook byte-identical watermark, exact cell counts, fenced `5 s` `direct_studio/session/active.json` + unconditional `finally` `runtime.unassign()` in all 3 Direct Studio notebooks, `Episode_Batch`/`Swap_Batch` `36000 s` handoff & teardown, `Qwen_Image_2_1_Studio.ipynb` reference path allowlist & receipt, and untouched `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` checksum.)*
