# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 5 Run `20261231T192719-118-fb2i`)

## FS-050 PART 5 OF 7 Governance, Pure Native Video Notebooks, Direct Studio Unassign & Image Studio Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{GCS Single Source of Truth}`, `{Web Delivery Packaging}`). Every modified `.ipynb` MUST have valid JSON, valid Python AST across all code cells, `"outputs": []`, `0` hardcoded LLM system prompts, and byte-identical `_apply_platodoom_watermark_standalone` across all 5 MiniMax notebooks. Never touch `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` or `notebooks/serve_sandcastle_vllm.ipynb`.
- **STRICT PART 5 SCOPE ONLY (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb` & Part 5 pytest suites):**
  1. **100% Pure Native MiniMax-H3 Audio Across All 3 Video Notebooks (§3.4, §3.5, B-03, B-04, EC-14, EC-17):**
     - Permanently remove ALL `voice_swap` (`Plachtaa/seed-vc`, `RVC v2`, `Mel-Band RoFormer`, `WASAudioReverb`), `precision_override` (locked `dialogue_track` audio latent conditioning), and `legacy_timbre` / `<Audio 1..3>` / `voice_refs` downloads, helpers, and workflow branches from `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, and `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`.
     - Enforce fail-fast `RETIRED_VOICE_MODE` on any incoming manifest/job containing legacy `voice_mode` (`voice_swap`/`precision_override`/`legacy_timbre`), non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`, locked `dialogue_track`, or `<Audio N>` tokens.
     - Enforce strict **per-clip** Realism LoRA (`r34l1sm`) handling: talking clips (`realism_lora_active == False` or `<d>` spoken dialogue) bypass Realism LoRA via Base Zero-LoRA (`MiniMaxH3SigmaShift`) / Turbo, while silent photorealistic `realism_30step` clips render cleanly with Realism LoRA (`0.75`) in the same chapter.
  2. **All 3 `{Direct Studio Notebook}`s Fenced `5 s` `active.json` Heartbeats & Unconditional `finally` `runtime.unassign()` (§3.7.1, B-09, EC-22):**
     - Update `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `MiniMax_H3_Character_Swap.ipynb` to publish `5 s` OCC CAS heartbeats to `direct_studio/session/active.json` (fenced by `session_id` + `worker_token`).
     - Wrap execution in an unconditional `finally` teardown covering normal completion, runtime exception, and operator cancellation that emits `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`, transitions `direct_studio/session/active.json` to `state = "offline"` (fenced), and invokes `google.colab.runtime.unassign()`.
  3. **`{FIFO Batch Notebook}`s & `Qwen_Image_2_1_Studio.ipynb` Alignment (§3.3.3, §3.7.2, B-05, EC-21):**
     - Verify `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb` preserve `LEASE_TTL_SEC = 900`, `60 s` heartbeats, `NVME_MIN_FREE_GB >= 15.0`, `O(1)` decode RAM (`<= 4.2 GiB` CPU RGB buffer, `MIN_RELAY_HOST_RAM_GB >= 12.0 GiB`), fenced `36000 s` `SESSION_SOFT_LIMIT_HANDOFF` -> `runtime.unassign()`, `{Web Delivery Packaging}` (`web_<id>.mp4 <= 25%` +faststart, non-black `poster_<id>.jpg <= 150 KiB`, `video_meta.json`, atomic `feeds/catalog.json`), `PLATODOOM_BATCH_RECEIPT_JSON`, and `runtime.unassign() <= 30 s` of empty queue.
     - Verify `Qwen_Image_2_1_Studio.ipynb` accepts `refs/` (including `refs/state_variants/`) and `channels/<cid>/sets/` reads, enforces `num_images_per_prompt = 1` & `<= 10` refs/edit, preserves clean `failed/WORKER_LOST` handling for GCS-existence resume, emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), sets `image_studio/session/active.json` `offline`, and calls `runtime.unassign()`.
  - **STRICTLY OUT OF SCOPE FOR PART 5 (DO NOT TOUCH):** Do NOT edit `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, ANY `platodoom/*.py`, `curation/`, `scripts/`, `web/`, `server/`, `bin/`, `package.json`, `.sandcastle/scan-plan-implement-fs050-part{1..4,6,7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 6 Colab media notebooks and Part 5 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part5_colab_media_notebooks.py` verifying: valid JSON, valid Python AST, `"outputs": []`, `0` hardcoded LLM system prompts, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone`; `0` `seed-vc`/`ComfyUI_Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`precision_override`/`<Audio ` remnants across all 3 video notebooks; live execution of extracted fail-fast `RETIRED_VOICE_MODE` and per-clip Realism LoRA router helpers; live execution of extracted Direct Studio `active.json` OCC heartbeat + unconditional `finally` `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` + `offline` + `runtime.unassign()` teardown on both success and induced exception; `Qwen_Image_2_1_Studio.ipynb` prefix allowlist (`refs/state_variants/` + `channels/<cid>/sets/`) and receipt check; `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` untouched; and update superseded FS-046/FS-047 Part 3 voice-swap notebook tests so the suite stays 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T192719-118-fb2i/refined-specification.md`, `wayfinder/20261231T192719-118-fb2i/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T192719-118-fb2i/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Contracts & Execution DAG — FS-050 Part 5 of 7 (All 6 Colab Media Notebooks)

**Run ID:** `20261231T192719-118-fb2i`  
**Branch:** `agent/architecture-planner-20261231T192719-118-fb2i`  
**Planner:** `architecture-planner` (sole active Stage 2 planner; single-owner Stage 3 handoff to `architecture-implementer`)  
**Authoritative Spec & Vocabulary:** [functional_specification_050.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T192719-118-fb2i/functional_specification_050.md) (§3.1, §3.3.3, §3.4, §3.5, §3.7.1, §3.7.2, B-02..B-05, B-09, EC-14, EC-17, EC-21, EC-22), [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T192719-118-fb2i/wayfinder/20261231T192719-118-fb2i/codebase-map.md), and [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T192719-118-fb2i/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Scope Boundaries, Ownership & Invariants

### 1.1 Strict File Ownership (Part 5 ONLY)

| Track | File Path | Role (`LANGUAGE.md`) | Cell Count (Invariant) | Part 5 Action |
|---|---|---|---:|---|
| **M1** | `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (Base 20/30 + Realism 30) | **7** (1 md, 6 code) | Remove all legacy video voice modes; add `RETIRED_VOICE_MODE` gate; harden per-clip Realism LoRA; add fenced `5 s` `direct_studio/session/active.json` heartbeat & unconditional `finally` `runtime.unassign()` |
| **M2** | `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (`queue/episodes/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | Remove all legacy video voice modes; add `StructuralJobError("RETIRED_VOICE_MODE")` gate; harden per-clip Realism LoRA; wrap outer `while True:` drain loop in `try / finally` `emit_batch_receipt_and_unassign`; preserve `36000 s` `SESSION_SOFT_LIMIT_HANDOFF` & `{Web Delivery Packaging}` |
| **M3** | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-Step Turbo Draft) | **6** (1 md, 5 code) | Remove all legacy video voice modes; add `RETIRED_VOICE_MODE` gate; add fenced `5 s` `direct_studio/session/active.json` heartbeat & unconditional `finally` `runtime.unassign()` |
| **M4** | `notebooks/MiniMax_H3_Character_Swap.ipynb` | `{Direct Studio Notebook}` (SAM 3.1 + H3 Relay 2.0) | **6** (1 md, 5 code) | Add fenced `5 s` `direct_studio/session/active.json` heartbeat & unconditional `finally` `runtime.unassign()` covering BOTH `full_swap` and `mask_preview_only`; preserve legitimate `ref_audios.ref_audio_0: ["window", 6]` source-video audio window |
| **M5** | `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | `{FIFO Batch Notebook}` (`queue/swap/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | Verify & align `36000 s` soft-limit boundary, `{Web Delivery Packaging}`, `refs/`+`channels/` resolution, `PLATODOOM_BATCH_RECEIPT_JSON`, and wrap outer `while True:` drain loop in `try / finally` `emit_batch_receipt_and_unassign`; preserve `ref_audios.ref_audio_0: ["window", 6]` |
| **M6** | `notebooks/Qwen_Image_2_1_Studio.ipynb` | Phase 2 Image Studio (Headless ComfyUI `Qwen-Image-2.1`) | **5** (1 md, 4 code) | Add fail-fast `validate_image_studio_reference_path` (`image_studio/`, `refs/` incl. `refs/state_variants/`, 4-segment `channels/<cid>/sets/<file>`), `<= 10` refs (`TOO_MANY_REFERENCE_IMAGES`) & `num_images_per_prompt` validation in Cell 4; add boot-crash `except BaseException` unassign in Cells 2 & 3; preserve `WORKER_LOST` & receipt contract |
| **T-NEW** | `tests/test_fs050_part5_colab_media_notebooks.py` | Dedicated FS-050 Part 5 verification suite | — | Create comprehensive static + live extracted execution suite (groups T1–T6) |
| **T-UPD** | `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py`, `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py`, `tests/test_fs043_part4_colab_audio_guided_rendering.py`, `tests/test_fs042_part3_colab_relay_engine.py`, `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` | Superseded / affected legacy notebook test suites | — | Update legacy voice-swap / locked `dialogue_track` / `offload_minimax_vram_for_voice_swap` expectations to align with FS-050 pure native audio so the full notebook test matrix stays 100% green |

**STRICTLY OUT OF SCOPE (ZERO EDITS PERMITTED IN PART 5):**
- `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (must retain exact SHA-256 prefix `b398ed2b5c599e49`)
- `notebooks/serve_sandcastle_vllm.ipynb` (Part 4 owned; must retain exact SHA-256 prefix `e1218910a3c4471f`)
- ALL `platodoom/*.py`, `curation/`, `scripts/`, `web/`, `server/`, `bin/`, `package.json`, `.sandcastle/*`
- **Read-Only Upstream Observation (DO NOT touch in Part 5):** `platodoom/films_colab.py:6365` contains a pre-existing `if qkind == "episodes":` (`NameError`) inside `build_configured_image_studio_notebook_dict` that breaks 5 staging tests in `test_fs037_part1_image_studio_engine.py` / `test_fs040_part1_comfyui_worker_and_store.py`. All direct notebook tests (`test_notebook_structural_*`, `test_cell1_*`..`test_cell4_*`) in those two files pass 100% and must remain 100% green.

### 1.2 Non-Negotiable Cross-Notebook Invariants

1. **Valid JSON, Valid Python AST, Clean Outputs, Zero Secrets, Zero Hardcoded LLM System Prompts:** Every `.ipynb` parses via `json.loads`, every code cell parses via `ast.parse` and has `"outputs": []` and `"execution_count": null`, passes `films_colab._assert_notebook_has_no_hardcoded_secrets` and `_assert_episode_notebook_has_no_legacy_seed_vc_v1`, and contains `0` hardcoded LLM system prompts.
2. **Exact Cell Counts Preserved (`7 / 6 / 6 / 6 / 6 / 5`):** Existing suites (`test_fs038_part2`, `test_fs038_part3`, `test_fs042_part3`, `test_fs042_part4`, `test_fs044_part5`, `test_fs037_part1`, `test_fs040_part1`, `test_colab_drive_notebook_sync`) assert exact cell lengths and cell indices. Never insert, split, or merge cells.
3. **5-Notebook Byte-Identical Watermark Invariant:** `_apply_platodoom_watermark_standalone` (`sha256` prefix **`beafb6fe63d99a60`**, 7,249 bytes, 125 lines) MUST remain **100% byte-for-byte identical** across all 5 MiniMax notebooks (`Episode_Engine` C6, `Episode_Batch` C1, `Prompt_Lab_Turbo8` C5, `Character_Swap` C5, `Character_Swap_Batch` C1).
4. **Zero Legacy Voice Remnants Across All 3 Video Notebooks (`M1`, `M2`, `M3`):** Exact **`0`** occurrences across all cells (markdown + code) of:
   - `seed-vc` / `Seed-VC` / `ComfyUI_Seed-VC`
   - `RVC` / `RVCEngineNode` / `LoadRVCModelNode` / `staged_rvc_files`
   - `RoFormer` / `MelBandRoFormer`
   - `WASAudioReverb` / `was-node-suite` / `TTS-Audio-Suite`
   - `precision_override` / `legacy_timbre`
   - `<Audio ` (literal substring)
   - `VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask`, `VocalRemovalNode`, `UnifiedVoiceChangerNode`, `AudioMerge`, `AudioAdjustVolume`, `offload_minimax_vram_for_voice_swap`
5. **Cell 1 Column-0 Extraction Boundary (`GCS_CLIENT = HeadlessGCSColabClient`):** Existing tests (`test_fs035_social_full_parity.py:907`, `test_fs044_part5_batch_backlog_and_autocontinue.py:1625`, `test_batch_storage_and_compiler.py:816`) extract pure helpers from Cell 1 by slicing `cell1_src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]`. Therefore, ALL new pure-Python helper classes/functions in Cell 1 of `M1..M5` MUST be placed **strictly above** the column-0 `GCS_CLIENT = HeadlessGCSColabClient(...)` line, with zero open `if` block straddling that boundary.
6. **FFmpeg Audio Mastering Invariants Preserved (`test_fs038_part3`, `test_fs042_part4`):** Zero case-insensitive `amix`; every `alimiter=` includes `:level=false`; preserve `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`, `sidechaincompress=threshold=0.05` + post-`sidechaincompress` `apad` alignment, and `apre_wm` in `stitch_episode_with_music_bed`.

---

## 2. First-Principles System Architecture & End-to-End Dataflow

### 2.1 End-to-End Sequential 1-GPU Architecture & Control Planes

All 6 target notebooks integrate directly with the merged FS-050 Part 2 (`channels.py`, `image_studio.py`) and Part 4 (`leases.py`, `films_colab.py`, `director_room.py`, `batch_orchestrator.py`) host infrastructure via `{GCS Single Source of Truth}` and structured stdout receipts:

```mermaid
flowchart TD
    subgraph Host["Local Host Orchestration (Merged Parts 2 & 4 — READ-ONLY)"]
        LOCK["4-Plane 1-GPU Exclusivity Lock<br/>platodoom/leases.py<br/>Plane 1: active.json (45s TTL)<br/>Plane 2: FIFO queues + flock<br/>Plane 3: vLLM /health<br/>Plane 4: colab_gpu_session.json"]
        FC["platodoom/films_colab.py<br/>Notebook @param Stamping<br/>Selenium DOM Receipt Parsers"]
        DR["platodoom/director_room.py<br/>Phase 2 -> Phase 3 Sequencer"]
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        P1_IMG["image_studio/session/active.json"]
        P1_DS["direct_studio/session/active.json"]
        Q_EP["queue/episodes/*.json<br/>platodoomsocial/queue/*.json"]
        Q_SW["queue/swap/*.json<br/>platodoomsocial/queue/*.json"]
        REFS["refs/** (incl. refs/state_variants/<eid>/<hash>.png)<br/>channels/<cid>/sets/<file>"]
        WEB["{Web Delivery Packaging}<br/>web_<id>.mp4, poster_<id>.jpg,<br/>video_meta.json, feeds/catalog.json"]
    end

    subgraph NB_IMG["Phase 2 Image Studio (M6)"]
        QWEN["Qwen_Image_2_1_Studio.ipynb (5 cells)<br/>validate_image_studio_reference_path<br/>5s OCC active.json + WORKER_LOST<br/>PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON -> unassign()"]
    end

    subgraph NB_DS["{Direct Studio Notebook}s (M1, M3, M4)"]
        ENG["MiniMax_H3_Episode_Engine.ipynb (7 cells)<br/>Pure Native + Per-Clip Realism LoRA"]
        T8["MiniMax_H3_Prompt_Lab_Turbo8.ipynb (6 cells)<br/>Pure Native + 8-Step Turbo"]
        CSW["MiniMax_H3_Character_Swap.ipynb (6 cells)<br/>SAM 3.1 + H3 Relay 2.0 (full_swap | mask_preview_only)"]
    end

    subgraph NB_FIFO["{FIFO Batch Notebook}s (M2, M5)"]
        EBAT["MiniMax_H3_Episode_Batch.ipynb (6 cells)<br/>Pure Native + Per-Clip LoRA + 36000s Handoff"]
        SBAT["MiniMax_H3_Character_Swap_Batch.ipynb (6 cells)<br/>SAM 3.1 + H3 Relay 2.0 + 36000s Boundary"]
    end

    DR --> LOCK
    FC --> LOCK
    LOCK -->|Phase 2| QWEN
    LOCK -->|Direct Studio| ENG
    LOCK -->|Direct Studio| T8
    LOCK -->|Direct Studio| CSW
    LOCK -->|Phase 3 / FIFO| EBAT
    LOCK -->|FIFO Swap| SBAT

    QWEN <-->|5s OCC CAS + offline| P1_IMG
    QWEN -->|Allowed Read Gate| REFS
    ENG & T8 & CSW <-->|5s OCC CAS + offline| P1_DS
    ENG & T8 & CSW -->|1..9 Visual Refs / Source Video| REFS
    ENG & T8 & CSW -->|Publish BEFORE unassign| WEB
    ENG & T8 & CSW -->|PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON| FC

    EBAT <-->|OCC Lease 900s / 60s HB / 36000s Handoff| Q_EP
    SBAT <-->|OCC Lease 900s / 60s HB / 36000s Boundary| Q_SW
    EBAT & SBAT -->|Visual Refs + Checkpoints| REFS
    EBAT & SBAT -->|Publish BEFORE complete| WEB
    EBAT & SBAT -->|PLATODOOM_BATCH_RECEIPT_JSON| FC
```

### 2.2 Physical & Operational Timing Budgets (First-Principles Verification)

| Budget / Invariant | Exact Parameter | Physical / Codebase Grounding |
|---|---|---|
| **Plane 1 Direct Studio Heartbeat Margin** | Heartbeat `interval_sec = 5.0 s` vs `PLANE1_HEARTBEAT_STALE_SEC = 45.0 s` (`leases.py:1292`) | `9x` safety margin; tolerates up to 8 consecutive transient GCS timeouts before Plane 1 considers the session stale; matches `Qwen_Image_2_1_Studio.ipynb`. |
| **Receipt Flush Before Disconnect** | `sys.stdout.flush()` + `time.sleep(0.5)` strictly **before** `google.colab.runtime.unassign()` | Ensures Selenium DOM monitor (`films_colab.py:2430`) observes `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`) prior to Colab's disconnect dialog modal. |
| **FIFO Batch Lease & Soft Limit** | `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0` | `15x` lease margin; `36000 s` (`10 h`) cleanly pre-empts Colab's `12 h` hard VM termination with `SESSION_SOFT_LIMIT_HANDOFF` at clip/job boundary. |
| **Empty-Queue-to-Unassign Latency** | `<= 30 s` (`~0.5 s` flush + immediate `unassign()`) | Zero idle GPU billing after queue drain. |
| **MiniMax-H3 Memory & Ref Bounds** | `1 <= len(visual_refs) <= 9`, `0` video voice refs, `REF_IMAGE_MAX_EDGE_PX = 1536`, `O(1)` decode RAM (`<= 4.2 GiB` CPU RGB buffer, `MIN_RELAY_HOST_RAM_GB >= 12.0 GiB`), `VRAM >= 21.0 GiB` | Prevents L4/A100 OOM and host RAM exhaustion across arbitrary-length chapters. |
| **Qwen-Image-2.1 Phase 2 Bounds** | `0 <= len(refs) <= 10`, `num_images_per_prompt` default `1` (validated integer in `[1, 4]`), `batch_size = 1` per ComfyUI pass | Matches `image_studio.py` (`MAX_REFERENCE_IMAGES = 10`, `[1, 4]` interactive variations, `1` for Phase 2 Director jobs). |

---

## 3. Shared Cross-Notebook Contracts (Zero-Ambiguity Specifications)

### 3.1 Contract C1 — Pure Native MiniMax-H3 Audio & Fail-Fast `RETIRED_VOICE_MODE` (Notebooks M1, M2, M3)

Defined identically in Cell 1 (strictly above `GCS_CLIENT = HeadlessGCSColabClient`) of `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, and `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`:

#### Constants
- `VALID_VIDEO_VOICE_MODES = ("native",)`
- `MAX_VISUAL_REFS_PER_CLIP = 9`
- `_LEGACY_AUDIO_TAG_RE = re.compile(r"<\s*audio\s+(\d+)\s*>", re.IGNORECASE)` *(Note: zero literal `"<Audio "` substring!)*
- `_DIALOGUE_TAG_RE = re.compile(r"<d\b[^>]*>", re.IGNORECASE)`

#### Function: `assert_pure_native_video_audio_nb(episode_manifest: dict, *, error_cls=None) -> str`
- **Responsibility:** Fail-fast mirror of `platodoom/channels.py:assert_pure_native_video_audio` enforcing FS-050 §3.4 / EC-14 at episode and clip levels.
- **Inputs:**
  - `episode_manifest`: `dict` (full episode manifest JSON loaded from GCS) OR single clip `dict` (when `"clips"` is absent).
  - `error_cls`: optional callable/exception class. In `Episode_Batch`, callers pass `error_cls=StructuralJobError` so `RETIRED_VOICE_MODE` raises `StructuralJobError("RETIRED_VOICE_MODE", msg)` (permanent non-retryable failure); in `Episode_Engine` and `Prompt_Lab_Turbo8`, defaults to raising `ValueError(f"{code}: {msg}")` (caught by Direct Studio `except BaseException` / `finally` teardown so GPU still unassigns cleanly).
- **Exact Validation Rules (checked on BOTH root `episode_manifest` AND every `clip` in `episode_manifest.get("clips") or []`):**
  1. **`voice_mode` (Strict Positive Allowlist — Zero `precision_override` / `legacy_timbre` Remnants):**
     - If `voice_mode` is not `None`:
       - If `isinstance(voice_mode, bool)` or not `isinstance(voice_mode, str)` → fail with `INVALID_VOICE_MODE`.
       - Normalize `norm_vm = voice_mode.strip().lower()`.
       - If `norm_vm` and `norm_vm not in VALID_VIDEO_VOICE_MODES` → fail with **`RETIRED_VOICE_MODE`** (rejects `"voice_swap"`, `"precision_override"`, `"legacy_timbre"`, or any other non-`"native"` mode cleanly without embedding retired mode literals anywhere in the notebook!).
  2. **Retired Mapping/Sequence Fields (`voice_swap`, `voice_references`, `voice_refs`, `voices`, `assets.voices`):**
     - Any truthy/non-empty `voice_swap`, `voice_references`, `voice_refs`, `voices` on episode or clip, OR non-empty `(episode.get("assets") or {}).get("voices")` → fail with **`RETIRED_VOICE_MODE`**.
     - Any item in `clip.get("references") or []` whose `category == "voices"` or `kind == "voice"` → fail with **`RETIRED_VOICE_MODE`**.
  3. **Retired Locked `dialogue_track`:**
     - If `dialogue_track` is a `dict` AND ANY of:
       - `str(dialogue_track.get("mode") or "").strip().lower() == "voice_studio_locked"`, OR
       - non-empty `dialogue_track.get("lines")` list/tuple, OR
       - any non-empty audio-lock path/span key (`assembled_guide_32k_gcs_path`, `assembled_master_48k_gcs_path`, `guide_32k_gcs_path`, `master_48k_gcs_path`, `speech_token_spans`)
       → fail with **`RETIRED_VOICE_MODE`**.
  4. **Retired Audio Slot Tokens (`<Audio N>`):**
     - Scan `prompt`, `situation`, `detailed_description` strings on episode and every clip with `_LEGACY_AUDIO_TAG_RE.search(...)` → if matched, fail with **`RETIRED_VOICE_MODE`** (error message avoids literal `"<Audio "` substring: `"Legacy audio slot tag is retired for video pipelines (FS-050 §3.4)."`).
  5. **EC-14 Visual Ref Preservation Invariant:**
     - NEVER inspect or reject `default_character_ref` or `voice_id` keys on visual character references in `clip["references"]` (returning Voice Studio characters attach cleanly as pure visual refs).
- **Output:** `"native"` on pass.

#### Function: `is_talking_clip_nb(clip: dict) -> bool`
- **Responsibility:** Pure-native talking detection shared across Cell 3 (Engine boot download skip), Cell 5 (graph builders), and Cell 6 / Batch Cell 5 (`stitch_episode_with_music_bed` speech ducking).
- **Exact Rule:** Returns `True` iff ANY of:
  1. `str(clip.get("dialogue_mode") or "").strip().lower() == "dialogue_allowed"`, OR
  2. `isinstance(clip.get("dialogue"), (list, tuple))` and `len(clip.get("dialogue") or ()) > 0`, OR
  3. `_DIALOGUE_TAG_RE.search(f"{clip.get('prompt') or ''}\n{clip.get('detailed_description') or ''}") is not None`.

#### Function: `resolve_clip_realism_lora_active_nb(*, episode_use_realism_lora: bool, clip: dict | None = None, realism_lora_active: bool | None = None, dialogue_mode: str | None = None, has_spoken_dialogue: bool = False, prompt: str = "", detailed_description: str = "", is_stylized: bool = False) -> tuple[bool, bool]`
- **Responsibility:** Strict per-clip Realism LoRA (`r34l1sm`) resolver mirroring `platodoom/channels.py:resolve_clip_realism_lora_active` (§3.5 #4, B-04, EC-17).
- **Returns:** `(eff_use_realism_lora: bool, bypassed_for_talking: bool)`
- **Exact Decision Logic:**
  1. Determine `talking`: `True` if `has_spoken_dialogue` OR `str(dialogue_mode or "").strip().lower() == "dialogue_allowed"` OR `_DIALOGUE_TAG_RE.search(f"{prompt}\n{detailed_description}")` OR (`isinstance(clip, dict)` and `is_talking_clip_nb(clip)`).
  2. Determine explicit clip flag: `explicit_flag = realism_lora_active if realism_lora_active is not None else (clip.get("realism_lora_active") if isinstance(clip, dict) else None)`.
  3. If `is_stylized` or not `bool(episode_use_realism_lora)`: return `(False, False)`.
  4. If `explicit_flag is False`: return `(False, True if talking else False)`.
  5. If `talking`: return `(False, True)`.
  6. Otherwise (photorealistic `realism_30step` silent clip): return `(True, False)`.

---

### 3.2 Contract C2 — Direct Studio Fenced `5 s` `active.json` Heartbeat & Unconditional `finally` Teardown (Notebooks M1, M3, M4)

Defined identically in Cell 1 (strictly above `GCS_CLIENT = HeadlessGCSColabClient`) of `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `MiniMax_H3_Character_Swap.ipynb`, mirroring `Qwen_Image_2_1_Studio.ipynb` and matching `platodoom/leases.py:1292-1829,2198-2224` and `platodoom/films_colab.py:95-115,2430-2470`:

#### Constants & Sentinel
- `DIRECT_STUDIO_SCHEMA_VERSION = "1.0"`
- `DIRECT_STUDIO_ACTIVE_PATH = "direct_studio/session/active.json"`
- `DIRECT_STUDIO_RECEIPT_PREFIX = "PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:"`
- `DIRECT_STUDIO_NOTEBOOK_NAME = "<exact .ipynb basename>"`
- `class _CASAbort(Exception): pass`
- `_DIRECT_STUDIO_FINALIZED_SESSIONS: set[tuple[str, str]] = set()` *(Keyed by `(session_id, worker_token)` so double-teardown is prevented within one live Colab session while sequential unit tests with distinct `session_id`s in the same namespace execute cleanly without cross-test pollution!)*

#### Patch to `HeadlessGCSColabClient.cas_update_json` (M1, M3, M4 Cell 1)
Wrap `nxt = mutator_fn(cur)` to propagate `_CASAbort` immediately without retrying:
```python
try:
    nxt = mutator_fn(cur)
except _CASAbort:
    raise
```

#### Function: `claim_direct_studio_session(gcs, *, session_id: str, worker_token: str, notebook_name: str, channel_id: str, target_id: str, gpu_name: str, gpu_vram_gb: float, state: str = "booting", message: str = "") -> dict`
- **Responsibility:** Writes initial fenced live lease to `direct_studio/session/active.json` via `gcs.cas_update_json`.
- **Written JSON Schema:**
  ```json
  {
    "schema_version": "1.0",
    "session_id": "<session_id>",
    "worker_token": "<worker_token>",
    "notebook_name": "<notebook_name>",
    "channel_id": "<channel_id>",
    "target_id": "<target_id>",
    "state": "booting",
    "gpu_name": "<gpu_name>",
    "gpu_vram_gb": 40.0,
    "unassign_invoked": false,
    "stop_reason": null,
    "message": "<message>",
    "error": null,
    "started_at": "<iso8601_utc>",
    "updated_at": "<iso8601_utc>"
  }
  ```

#### Class: `DirectStudioHeartbeatThread`
- **Init:** `(gcs, *, session_id: str, worker_token: str, interval_sec: float = 5.0, initial_state: str = "booting", channel_id: str = "", target_id: str = "", message: str = "")`
- **Attributes:** `superseded_event: threading.Event`, `_stop_event: threading.Event`, `_lock: threading.Lock`, `interval_sec = max(0.05, float(interval_sec))` *(allows fast `0.05–0.1 s` intervals in unit tests while Colab boots with `5.0 s`!)*.
- **Methods:**
  - `set_state(*, flush: bool = True, **updates) -> bool`: updates tracked state (`state`, `target_id`, `channel_id`, `message`, `error`) and optionally beats immediately.
  - `beat_once() -> bool`: runs `gcs.cas_update_json(DIRECT_STUDIO_ACTIVE_PATH, _mut)`:
    - If `curr` is not a `dict` → `raise _CASAbort("missing")`.
    - If `str(curr.get("session_id") or "") != self.session_id` OR `str(curr.get("worker_token") or "") != self.worker_token` → `self.superseded_event.set(); raise _CASAbort("superseded")`.
    - Updates `curr` with tracked state fields + `curr["updated_at"] = _utc_iso_now()`.
    - Catches `_CASAbort` returning `False`; logs transient GCS errors without crashing worker thread.
  - `start() -> DirectStudioHeartbeatThread`: starts daemon thread `"direct-studio-heartbeat"`.
  - `stop() -> None`: sets `_stop_event` and joins thread (`timeout=3.0`).

#### Function: `emit_direct_studio_receipt_and_unassign(gcs, *, session_id: str, worker_token: str, notebook_name: str, channel_id: str, target_id: str, stop_reason: str, ok: bool, started_mono: float, heartbeat=None, error_message: str | None = None, invoke_unassign: bool = True, unassign_fn=None, flush_sleep_sec: float = 0.5, update_active_json: bool = True) -> dict`
- **Responsibility:** Idempotent, fenced terminal teardown covering normal completion (`"completed"`), runtime exception (`"error"`), and operator cancellation (`"cancelled"`).
- **Exact Ordered Execution:**
  1. Check `session_key = (str(session_id), str(worker_token))`. If already in `_DIRECT_STUDIO_FINALIZED_SESSIONS`, return cached/minimal idempotent receipt immediately (zero duplicate stdout sentinel, zero double `unassign()`). Add `session_key` to `_DIRECT_STUDIO_FINALIZED_SESSIONS` immediately.
  2. If `heartbeat is not None`: call `heartbeat.stop()` inside `try/except`.
  3. Compute `finished_iso = _utc_iso_now()` and `elapsed_sec = round(max(0.0, time.monotonic() - float(started_mono)), 2)`.
  4. If `update_active_json` and `gcs is not None` and `str(stop_reason) != "superseded"`:
     - Run fenced `gcs.cas_update_json(DIRECT_STUDIO_ACTIVE_PATH, _offline_mut)`:
       - Verifies BOTH `str(curr.get("session_id") or "") == str(session_id)` AND `str(curr.get("worker_token") or "") == str(worker_token)` (else raises `_CASAbort("superseded")`).
       - Sets:
         - `curr["state"] = "offline"` *(terminal in `leases.PLANE1_TERMINAL_STATES`)*
         - `curr["unassign_invoked"] = bool(invoke_unassign)`
         - `curr["stop_reason"] = str(stop_reason)`
         - `curr["error"] = str(error_message) if error_message else None`
         - `curr["target_id"] = str(target_id or curr.get("target_id") or "")`
         - `curr["finished_at"] = finished_iso`
         - `curr["updated_at"] = finished_iso`
     - Swallow `_CASAbort` and print warning on transient GCS failure (NEVER block receipt emission or `runtime.unassign()`!).
  5. Build single-line receipt dict:
     ```json
     {
       "schema_version": "1.0",
       "session_id": "<session_id>",
       "worker_token": "<worker_token>",
       "notebook_name": "<notebook_name>",
       "channel_id": "<channel_id>",
       "target_id": "<target_id>",
       "ok": true,
       "stop_reason": "completed",
       "final_state": "offline",
       "unassign_invoked": true,
       "elapsed_sec": 12.34,
       "finished_at": "<iso8601_utc>"
     }
     ```
     *(Include `"error": str(error_message)` when `error_message` is non-empty.)*
  6. Emit `print(f"{DIRECT_STUDIO_RECEIPT_PREFIX}{json.dumps(receipt, separators=(',', ':'))}", flush=True)`, call `sys.stdout.flush()`, and `if flush_sleep_sec > 0: time.sleep(float(flush_sleep_sec))`.
  7. If `invoke_unassign`:
     - If `callable(unassign_fn)`: call `unassign_fn()`.
     - Else: `from google.colab import runtime as _colab_runtime; _colab_runtime.unassign()` (catching `ImportError`/non-Colab env cleanly with log message).
  8. Return `receipt`.

#### Function: `run_direct_studio_lifecycle(body_fn, *, gcs, session_id: str, worker_token: str, notebook_name: str, channel_id: str, target_id_fn=None, started_mono: float, heartbeat=None, invoke_unassign: bool = True, unassign_fn=None, flush_sleep_sec: float = 0.5) -> tuple[Any, dict]`
- **Responsibility:** Reusable unconditional `try / except KeyboardInterrupt / except BaseException / finally` harness used by the final cell of all 3 Direct Studio notebooks AND exercised directly by unit tests on normal completion, induced runtime exception, and `KeyboardInterrupt`!
- **Behavior:**
  - Executes `result = body_fn()`.
  - On normal return: `_ds_ok = True`, `_ds_stop_reason = "completed"`, `_ds_error = None`.
  - On `KeyboardInterrupt as _kb`: `_ds_ok = False`, `_ds_stop_reason = "cancelled"`, `_ds_error = f"Cancelled by operator: {_kb}"`, re-raises.
  - On `BaseException as _exc`: `_ds_ok = False`, `_ds_stop_reason = "error"`, `_ds_error = f"{type(_exc).__name__}: {_exc}"`, re-raises.
  - In `finally:`: resolves current `target_id = target_id_fn() if callable(target_id_fn) else ""` and calls `emit_direct_studio_receipt_and_unassign(...)`.

#### Multi-Cell Teardown Coverage Across Colab `Run All` (`EC-22`)
Because Colab `Run All` halts on an unhandled exception in ANY cell and skips later cells:
- **Cell 1 (post-boot):**
  - If GPU/VRAM check fails before claim: emit `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` (`ok=False`, `stop_reason="error"`, `unassign_invoked=True`, `update_active_json=False`) + `runtime.unassign()`, then re-raise.
  - Once GPU check passes: claim `direct_studio/session/active.json` (`state="booting"`), start `DIRECT_STUDIO_HEARTBEAT` (`interval_sec=5.0`).
  - For `Character_Swap` Cell 1 post-claim job discovery / `FORBIDDEN_PROFILE_COMBO` / parallel asset download: wrap in `try: ... except BaseException as _ds_exc: emit_direct_studio_receipt_and_unassign(...); raise`.
- **Intermediate Cells (Cells 2, 3, 4 in all 3 Direct Studio notebooks + Cell 5 in `Episode_Engine`):**
  - Update `DIRECT_STUDIO_HEARTBEAT.set_state(state=..., message=...)` (`"installing"`, `"downloading_model"`, `"loading_pipeline"`, `"rendering"`).
  - Wrap the entire executable body (after top-level helper definitions) in:
    ```python
    try:
        ...
    except KeyboardInterrupt as _ds_kb:
        emit_direct_studio_receipt_and_unassign(..., stop_reason="cancelled", ok=False, error_message=f"Cancelled by operator: {_ds_kb}", invoke_unassign=True)
        raise
    except BaseException as _ds_exc:
        emit_direct_studio_receipt_and_unassign(..., stop_reason="error", ok=False, error_message=f"{type(_ds_exc).__name__}: {_ds_exc}", invoke_unassign=True)
        raise
    ```
- **Final Cell (`Episode_Engine` C6, `Prompt_Lab_Turbo8` C5, `Character_Swap` C5):**
  - Wrap entire executable body (through `package_and_publish_web_delivery(...)`, `run_receipt.json` upload, and inline preview — covering BOTH `full_swap` and `mask_preview_only` in `Character_Swap`) in `try / except KeyboardInterrupt / except BaseException / finally: emit_direct_studio_receipt_and_unassign(..., invoke_unassign=True)`.
  - Guarantees `package_and_publish_web_delivery` and GCS uploads complete **before** `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` and `runtime.unassign()` fire!

---

### 3.3 Contract C3 — `{FIFO Batch Notebook}` Hardening & Verification (Notebooks M2, M5)

Applies to `MiniMax_H3_Episode_Batch.ipynb` (M2) and `MiniMax_H3_Character_Swap_Batch.ipynb` (M5):
1. **Preserved Mandatory Constants & Behavior:**
   - `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0`.
   - `Episode_Batch`: `MIN_RELAY_HOST_RAM_GB >= 12.0`, `O(1)` decode RAM (`<= 4.2 GiB` CPU RGB buffer), mid-episode clip-boundary soft-limit check calling `release_job_for_session_soft_limit_fenced` (`SESSION_SOFT_LIMIT_HANDOFF`), preserving `completed_clips` and returning job to `QUEUED` without incrementing failure strike count.
   - `Character_Swap_Batch`: between-job `SESSION_SOFT_LIMIT_SEC = 36000` check, `SAM_TARGET_NOT_FOUND` gate, `"ref_audios.ref_audio_0": ["window", 6]` source-video audio window preserved.
   - Both notebooks: `{Web Delivery Packaging}` (`package_and_publish_web_delivery`: `web_<id>.mp4 <= 25%` +faststart, non-black `poster_<id>.jpg <= 150 KiB`, `video_meta.json`, atomic CAS `feeds/catalog.json`), `resolve_manifest_asset_gcs_path` supporting `refs/` (incl. `refs/state_variants/`) & `channels/`, byte-identical `_apply_platodoom_watermark_standalone` (`beafb6fe63d99a60`).
2. **Idempotent `emit_batch_receipt_and_unassign` + Unconditional Outer `try / finally`:**
   - Add optional `unassign_fn=None` and `flush_sleep_sec: float = 0.5` kwargs (defaulting to current Colab behavior) to `emit_batch_receipt_and_unassign(...)`, plus `_BATCH_FINALIZED_SESSIONS: set[str] = set()` idempotency keyed by `(ACTIVE_WORKER_ID, SESSION_START_MONOTONIC)` and return `receipt: dict` so unit tests can invoke it live with a mock `unassign_fn` and assert `PLATODOOM_BATCH_RECEIPT_JSON` + `"unassign_invoked": true`.
   - Wrap the Cell 5 `while True:` drain loop in `try: ... except KeyboardInterrupt: stop_reason = "cancelled"; raise except BaseException: stop_reason = "error"; raise finally: emit_batch_receipt_and_unassign(...)` so an unexpected outer-loop exception or cancellation still emits `PLATODOOM_BATCH_RECEIPT_JSON` and calls `runtime.unassign()`!

---

### 3.4 Contract C4 — `Qwen_Image_2_1_Studio.ipynb` Reference Gate, Variation Guard & Boot-Crash Teardown (Notebook M6)

Applies to `notebooks/Qwen_Image_2_1_Studio.ipynb` (5 cells):
1. **Cell 4 Reference Prefix Allowlist & Traversal Guard (Mirror of `platodoom/image_studio.py:494-538`):**
   - Add constants:
     - `MAX_IMAGE_STUDIO_REFERENCES = 10`
     - `MIN_IMAGE_STUDIO_NUM_IMAGES = 1`
     - `MAX_IMAGE_STUDIO_NUM_IMAGES = 4`
     - `_CHANNEL_SET_REF_PATH_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$")`
   - Add `validate_image_studio_reference_path(object_path: str) -> str`:
     - Rejects non-string, blank, control characters (`ord(ch) < 32 or ord(ch) == 127`), `\`, leading/trailing `/`, `//`, or any segment in `("", ".", "..")` with `ValueError("INVALID_MEDIA_PATH: ...")`.
     - Accepts:
       - `image_studio/<non-empty>`
       - `refs/<non-empty>` (explicitly supporting `refs/people/...`, `refs/scenes/...`, `refs/assets/...`, `refs/styles/...`, and **`refs/state_variants/<entity_id>/<state_hash>.png`**)
       - strictly 4-segment `channels/<cid>/sets/<filename>` matching `_CHANNEL_SET_REF_PATH_RE`.
     - Rejects all other paths (including non-set `channels/<cid>/*` and nested `channels/<cid>/sets/sub/x.png`) with `ValueError("FORBIDDEN_MEDIA_PATH: ...")`.
   - Inside `execute_single_image_studio_job(...)` BEFORE downloading any reference:
     - Validate `raw_num = 1 if job.get("num_images_per_prompt") is None else job["num_images_per_prompt"]`: if `isinstance(raw_num, bool)` or not `isinstance(raw_num, int)` or not `(MIN_IMAGE_STUDIO_NUM_IMAGES <= raw_num <= MAX_IMAGE_STUDIO_NUM_IMAGES)` → raise `ValueError("INVALID_NUM_IMAGES: ...")` *(preserves `1` for Phase 2 Director jobs and `[1, 4]` for interactive Image Studio tests with zero silent clamping!)*.
     - Validate `raw_refs = list(job.get("references") or [])`: if `len(raw_refs) > MAX_IMAGE_STUDIO_REFERENCES` → raise `ValueError(f"TOO_MANY_REFERENCE_IMAGES: Qwen-Image-2.1 supports at most {MAX_IMAGE_STUDIO_REFERENCES} references; got {len(raw_refs)}.")`.
     - For every `ref` in `raw_refs`, validate `ref_gcs_path = validate_image_studio_reference_path(str(ref.get("gcs_object_path") or ""))` BEFORE calling `gcs.download_cached(ref_gcs_path, cache_dir)`.
2. **Cell 1 Idempotent Receipt Guard & Cells 2–3 Boot-Crash Unassign:**
   - In Cell 1 `emit_image_studio_receipt_and_unassign(...)`: track `_IMAGE_STUDIO_FINALIZED_SESSIONS: set[tuple[str, str]] = set()` keyed by `(str(session_id), str(worker_token))` (with optional `allow_repeat: bool = False` for backward compatibility if any existing test calls it twice with the same session ID — wait: verify `test_fs037` / `test_fs040` first: each test creates a distinct `session_id`, and guarding ONLY in the Cell 2/3 boot-crash `except` vs Cell 4 `finally` avoids any risk to existing Cell 1 unit tests!). Even cleaner: keep `emit_image_studio_receipt_and_unassign` pure and check `_IMAGE_STUDIO_BOOT_UNASSIGNED` only inside the `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` runtime blocks of Cells 2 & 3!
   - Wrap the `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` runtime blocks in Cell 2 (`L374-393`) and Cell 3 (`L529-541`) in:
     ```python
     try:
         ...
     except BaseException as _img_boot_exc:
         _stop = "cancelled" if isinstance(_img_boot_exc, KeyboardInterrupt) else "error"
         if globals().get("HEARTBEAT") is not None:
             HEARTBEAT.stop()
         if globals().get("GCS_CLIENT") is not None and globals().get("ACTIVE_SESSION_ID"):
             emit_image_studio_receipt_and_unassign(
                 GCS_CLIENT,
                 session_id=ACTIVE_SESSION_ID,
                 worker_token=ACTIVE_WORKER_TOKEN,
                 stop_reason=_stop,
                 jobs_completed=0,
                 jobs_failed=0,
                 invoke_unassign=True,
                 final_state="error" if _stop == "error" else "offline",
                 error_message=f"{type(_img_boot_exc).__name__}: {_img_boot_exc}",
             )
         raise
     ```
3. **Preserved Invariants (Zero Regression):**
   - `WORKER_LOST` orphan recovery + inbox pointer deletion (`Cell 4:L1297-1325`).
   - `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), `image_studio/session/active.json` `state = "offline"`, `google.colab.runtime.unassign()` in `run_image_studio_worker_loop` unconditional `finally:`.
   - Zero forbidden tokens (`QwenImage21Pipeline`, `enable_model_cpu_offload`, `TextEncodeQwenImageEdit`, `TextEncodeQwenImageEditPlus`, `Qwen-Image-2.1-Turbo`, `mask_image=`, `guidance_scale=`, `ngrok`, `cloudflared`).

---

## 4. Discrete Module Decomposition (Cell-by-Cell Edit Blueprint)

### Module M1: `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 Cells — `{Direct Studio Notebook}`)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0 [md]** | Replace retired Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override/`ref_audios` prose with: 100% Pure Native MiniMax-H3 Audio (`1..9` visual refs, `0` voice refs, `RETIRED_VOICE_MODE` fail-fast), strict per-clip Realism LoRA bypass on talking clips, Choice A Relay, `{Web Delivery Packaging}`, and fenced `5 s` `direct_studio/session/active.json` + unconditional `finally` `runtime.unassign()`. |
| **C1 [code]** | Keep all 6 existing `#@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `PRECISION`) + add optional `SESSION_ID = ""  #@param {type:"string"}`. Above `GCS_CLIENT = HeadlessGCSColabClient(...)`: add `_CASAbort`, update `HeadlessGCSColabClient.cas_update_json` to re-raise `_CASAbort`, add `assert_pure_native_video_audio_nb`, `is_talking_clip_nb`, `resolve_clip_realism_lora_active_nb`, `claim_direct_studio_session`, `DirectStudioHeartbeatThread`, `emit_direct_studio_receipt_and_unassign`, `run_direct_studio_lifecycle`. Remove dead `cat == "voices"` branch from `resolve_manifest_asset_gcs_path`. In boot section (at/after `GCS_CLIENT = HeadlessGCSColabClient(...)`): initialize `DIRECT_STUDIO_SESSION_ID`, `DIRECT_STUDIO_WORKER_TOKEN`, `DIRECT_STUDIO_STARTED_MONO`; wrap GPU/VRAM check to emit receipt + `unassign()` on failure; call `claim_direct_studio_session` (`state="booting"`) and start `DIRECT_STUDIO_HEARTBEAT` (`5.0 s`). |
| **C2 [code]** | Update `#@title` (remove Seed-VC v2.0). Delete `TTS_AUDIO_SUITE_*`, `WAS_SUITE_*`, `SEED_VC_V2_*`, `_check_seed_vc_v2_yaml_speech_mode`, `verify_seed_vc_v2_repo_on_disk`, `patch_seed_vc_v2_compat`, and clones/pip installs for `TTS-Audio-Suite`, `was-node-suite-comfyui`, `Plachtaa/seed-vc`. Clean `verify_comfyui_and_node_packs_preflight(comfy_dir)` to verify strictly ComfyUI `>= v0.49.1` and `ComfyUI-MiniMaxH3-Continuation`. Preserve `parse_comfyui_semver`, `_detect_installed_comfyui_version`, `_clone_or_update_repo`, `probe_minimax_quant_kernels`, `resolve_minimax_precision_and_vae`. Wrap executable install/probe block with `DIRECT_STUDIO_HEARTBEAT.set_state(state="installing", ...)` + `except BaseException` Direct Studio teardown. |
| **C3 [code]** | Update heartbeat `state="downloading_model"`; wrap executable body in `except BaseException` Direct Studio teardown. Immediately after `discover_episode_on_gcs`, call `assert_pure_native_video_audio_nb(ACTIVE_EPISODE)` (fails fast before downloading weights). Replace `_boot_clip_is_talking` with `resolve_clip_realism_lora_active_nb` / `is_talking_clip_nb`; delete `all_clips_dialogue_locked`, `any_clip_needs_roformer`, and `Kijai/MelBandRoFormer_comfy` download block. Download Realism LoRA whenever `BOOT_RENDER_FLAGS["use_realism_lora"]` is true and `any(resolve_clip_realism_lora_active_nb(episode_use_realism_lora=True, clip=c)[0] for c in _boot_clips)` (skips with `DIALOGUE_LOCK_REALISM_LORA_BYPASSED` only when ALL clips are talking). |
| **C4 [code]** | Update `#@title` (remove Voice-Swap/Hard-Lock/Seed-VC v2.0). Delete `SEED_VC_V2_DIR`, `SEED_VC_V2_REQUIRED_MODULES`, `REQUIRED_VOICE_SWAP_NODES`, `REQUIRED_HARD_AUDIO_LOCK_NODES`, `verify_seed_vc_v2_runtime_preflight`. Keep `REQUIRED_EPISODE_NODES` at the exact **29** official core stock ComfyUI + MiniMax-H3 + Choice A Relay nodes (`--cache-none`). Clean `verify_comfyui_server_preflight` to probe strictly ComfyUI `>= v0.49.1` and `REQUIRED_EPISODE_NODES`. Wrap server launch & preflight with `DIRECT_STUDIO_HEARTBEAT.set_state(state="loading_pipeline", ...)` + `except BaseException` Direct Studio teardown. |
| **C5 [code]** | Delete ALL retired constants (`MIN_VOICE_DURATION_SEC`..`MAX_MIXED_REFS_PER_CLIP`, `DIALOGUE_GUIDE_*`, `DIALOGUE_MASTER_*`, `STANDALONE_AUDIO_TOKENS_BY_FRAMES`, `CHAINED_AUDIO_TOKENS_BY_FRAMES`, `VOICE_SWAP_*`, `SEED_VC_V2_*`, `VALID_ROOM_ACOUSTICS_PRESETS`, `ROOM_ACOUSTICS_PRESET_SPECS`) and ALL ~40 retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/hard-lock/48k-remux functions (`_raise_dialogue_preflight_error`..`download_dialogue_wav_pair_hash_scoped`, `check_clip_dialogue_hash_match`, `encode_master_wav_to_relay_flac`..`resample_standalone_clip_audio_to_48k`, `_raise_voice_swap_error`..`check_clip_audio_fingerprint_match`, `probe_voice_duration_sec`), **preserving** `REF_IMAGE_MAX_EDGE_PX = 1536`, `resolve_ref_image_max_edge_px`, and all Choice A Relay helpers (`RELAY_AUDIO_SAMPLE_RATE = 32000`, etc.). Add `MAX_VISUAL_REFS_PER_CLIP = 9`. Simplify `record_clip_relay_meta`, `should_reuse_standalone_clip_checkpoint`, `resolve_relay_chain_execution_plan` to pure native (`voice_mode="native"`). Update `ensure_realism_trigger_in_prompt(prompt, *, has_audio_refs=False)` (fail fast with `RETIRED_VOICE_MODE` if `has_audio_refs=True`). Update `build_realism_production_graph` & `build_realism_relay_clip_graph`: fail fast `RETIRED_VOICE_MODE` on non-empty `ref_audio_names`, non-`"native"` `voice_mode`, or non-empty `dialogue_guide_audio_name`/`hard_audio_mask_image_name`; enforce `1 <= len(ref_image_names) <= 9`; emit **0** `LoadAudio` / `ref_audios.*` / hard-lock nodes; route Realism LoRA strictly per clip via `resolve_clip_realism_lora_active_nb` (logging `DIALOGUE_LOCK_REALISM_LORA_BYPASSED` and switching to `MiniMaxH3SigmaShift` + `strip_realism_trigger_from_prompt` + `"simple"` scheduler on talking clips while keeping `LoraLoaderModelOnly` + `r34l1sm` on silent clips in photorealistic `realism_30step`). Clean `_stage_engine_clip_assets` & main render loop (calling `assert_pure_native_video_audio_nb(ACTIVE_EPISODE)`, updating heartbeat `state="rendering", target_id=ep_id`, removing all post-render voice-swap/precision-override branches, wrapping executable run body in `except BaseException` Direct Studio teardown). |
| **C6 [code]** | Keep `_apply_platodoom_watermark_standalone` **100% BYTE-IDENTICAL** (`beafb6fe63d99a60`). In `stitch_episode_with_music_bed`, replace legacy `dialogue_track`/`voice_swap`/`precision_override` lines (`L587-590`) with pure-native `is_talking_clip_nb(cl)` (preserving `sidechaincompress` speech ducking, `apad`, `alimiter:level=false`, `amerge+pan`). Wrap executable assembly + `package_and_publish_web_delivery(...)` + inline preview in unconditional `try / except KeyboardInterrupt / except BaseException / finally: emit_direct_studio_receipt_and_unassign(..., invoke_unassign=True)` after updating heartbeat `state="assembling"`. |

### Module M2: `notebooks/MiniMax_H3_Episode_Batch.ipynb` (6 Cells — `{FIFO Batch Notebook}`)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0 [md]** | Remove retired voice-swap/Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override prose; document 100% Pure Native MiniMax-H3 Audio, per-clip Realism LoRA, `36000 s` `SESSION_SOFT_LIMIT_HANDOFF`, `{Web Delivery Packaging}`, and immediate `runtime.unassign()`. |
| **C1 [code]** | Preserve all 9 `#@param`s (`LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, etc.) and byte-identical `_apply_platodoom_watermark_standalone` (`beafb6fe63d99a60`). Above `GCS_CLIENT = HeadlessGCSColabClient(...)`: add `assert_pure_native_video_audio_nb` (accepting `error_cls=StructuralJobError`), `is_talking_clip_nb`, `resolve_clip_realism_lora_active_nb`; drop dead `cat == "voices"` branch in `resolve_manifest_asset_gcs_path`; harden `emit_batch_receipt_and_unassign` with optional `unassign_fn=None`, `flush_sleep_sec: float = 0.5`, per-session idempotency guard, and `return receipt`. |
| **C2 [code]** | Same clean ComfyUI `>= v0.49.1` + `ComfyUI-MiniMaxH3-Continuation` + `probe_minimax_quant_kernels` + `resolve_minimax_precision_and_vae` as M1 Cell 2 (zero `TTS-Audio-Suite`, `was-node-suite`, `Plachtaa/seed-vc`). |
| **C3 [code]** | Already zero RoFormer/Seed-VC downloads; align `verify_comfyui_and_node_packs_preflight(COMFY_DIR)` call if needed; preserve base + Realism LoRA + conditional Turbo LoRA download. |
| **C4 [code]** | Same clean 29-node `REQUIRED_EPISODE_NODES` + `--cache-none` as M1 Cell 4 (keeping `COMFY_LOG = "/content/comfyui_episode_batch.log"`); delete `REQUIRED_VOICE_SWAP_NODES`, `REQUIRED_HARD_AUDIO_LOCK_NODES`, `SEED_VC_V2_*`, `verify_seed_vc_v2_runtime_preflight`. |
| **C5 [code]** | Same pure-native deletion of all ~40 retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/hard-lock helpers & constants as M1 Cell 5 (preserving `REF_IMAGE_MAX_EDGE_PX = 1536`, `resolve_ref_image_max_edge_px`, `MIN_RELAY_HOST_RAM_GB >= 12.0`, and all Choice A Relay helpers). Update `build_episode_clip_graph` & `build_episode_relay_clip_graph` with fail-fast `StructuralJobError("RETIRED_VOICE_MODE", ...)` on audio refs/retired args, `0` `LoadAudio`/`ref_audios.*`/hard-lock nodes, and strict per-clip `resolve_clip_realism_lora_active_nb`. Clean `stitch_episode_with_music_bed` talking check to `is_talking_clip_nb(cl)`. Inside the FIFO drain loop: call `assert_pure_native_video_audio_nb(episode_doc, error_cls=StructuralJobError)` right after loading `episode_doc`; delete `staged_rvc_files` and all post-render voice-swap/precision-override branches; preserve mid-episode `SESSION_SOFT_LIMIT_SEC` `release_job_for_session_soft_limit_fenced` (`SESSION_SOFT_LIMIT_HANDOFF`) and `package_and_publish_web_delivery`; wrap the entire `while True:` drain loop in `try: ... except KeyboardInterrupt: stop_reason = "cancelled"; raise except BaseException: stop_reason = "error"; raise finally: emit_batch_receipt_and_unassign(...)`. |

### Module M3: `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 Cells — `{Direct Studio Notebook}`)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0 [md]** | Update prose to 100% Pure Native MiniMax-H3 Audio (8-Step Turbo), `RETIRED_VOICE_MODE` fail-fast, fenced `5 s` `direct_studio/session/active.json` heartbeats & unconditional `finally` `runtime.unassign()`. |
| **C1 [code]** | Keep all 4 existing `#@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`) + optional `SESSION_ID = ""  #@param {type:"string"}`. Above `GCS_CLIENT = HeadlessGCSColabClient(...)`: add `_CASAbort`, update `HeadlessGCSColabClient.cas_update_json`, add `assert_pure_native_video_audio_nb`, `is_talking_clip_nb`, `claim_direct_studio_session`, `DirectStudioHeartbeatThread`, `emit_direct_studio_receipt_and_unassign`, `run_direct_studio_lifecycle` (`DIRECT_STUDIO_NOTEBOOK_NAME = "MiniMax_H3_Prompt_Lab_Turbo8.ipynb"`). Drop dead `cat == "voices"` branch in `resolve_manifest_asset_gcs_path`. Boot section claims `active.json` (`target_id=""` until Cell 5 discovers `EPISODE_ID`) and starts `5.0 s` heartbeat (handling GPU/VRAM errors with receipt + `unassign()`). |
| **C2 [code]** | Same clean ComfyUI `>= v0.49.1` + `ComfyUI-MiniMaxH3-Continuation` install/preflight + kernel probes as M1 Cell 2, wrapped with `DIRECT_STUDIO_HEARTBEAT.set_state(state="installing", ...)` + `except BaseException` Direct Studio teardown. |
| **C3 [code]** | Already zero RoFormer/Seed-VC downloads; wrap download block with `DIRECT_STUDIO_HEARTBEAT.set_state(state="downloading_model", ...)` + `except BaseException` Direct Studio teardown. |
| **C4 [code]** | Same clean 29-node `REQUIRED_EPISODE_NODES` + `--cache-none` as M1 Cell 4 (keeping `COMFY_LOG = "/content/comfyui_prompt_lab.log"`), wrapped with `DIRECT_STUDIO_HEARTBEAT.set_state(state="loading_pipeline", ...)` + `except BaseException` Direct Studio teardown. |
| **C5 [code]** | Delete all ~40 retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/hard-lock helpers & constants (preserving `REF_IMAGE_MAX_EDGE_PX = 1536`, `resolve_ref_image_max_edge_px`, `concat_draft_clips_uniform`, and all Choice A Relay helpers). Clean `build_turbo8_clip_graph` & `build_turbo8_relay_clip_graph`: fail fast `RETIRED_VOICE_MODE` on non-empty `staged_audio_names`/`ref_audio_names` or retired args; `0` `LoadAudio`/`ref_audios.*`/hard-lock nodes; always strips `r34l1sm`. Keep `_apply_platodoom_watermark_standalone` **100% BYTE-IDENTICAL** (`beafb6fe63d99a60`). Clean `_stage_turbo8_clip_assets` and pass `target_audio_sample_rate=None` to `concat_draft_clips_uniform`. Wrap entire executable body (after helper defs, from `ACTIVE_VRAM_GB` through `package_and_publish_web_delivery` and inline preview) in unconditional `try / except KeyboardInterrupt / except BaseException / finally: emit_direct_studio_receipt_and_unassign(..., invoke_unassign=True)` — calling `assert_pure_native_video_audio_nb(episode)` and updating heartbeat `target_id=ep_id` immediately upon manifest load! |

### Module M4: `notebooks/MiniMax_H3_Character_Swap.ipynb` (6 Cells — `{Direct Studio Notebook}`)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0 [md]** | Add fenced `5 s` `direct_studio/session/active.json` heartbeat & unconditional `finally` `runtime.unassign()` documentation. |
| **C1 [code]** | Keep all 6 existing `#@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`) + optional `SESSION_ID = ""  #@param {type:"string"}`. Above `GCS_CLIENT = HeadlessGCSColabClient(...)`: add `_CASAbort`, update `HeadlessGCSColabClient.cas_update_json`, add `claim_direct_studio_session`, `DirectStudioHeartbeatThread`, `emit_direct_studio_receipt_and_unassign`, `run_direct_studio_lifecycle` (`DIRECT_STUDIO_NOTEBOOK_NAME = "MiniMax_H3_Character_Swap.ipynb"`). In boot section: wrap GPU check to emit receipt + `unassign()` on failure; claim `direct_studio/session/active.json` (`state="booting"`, `target_id=JOB_ID`), start `5.0 s` heartbeat; wrap post-claim `discover_swap_job_on_gcs`, `FORBIDDEN_PROFILE_COMBO` checks, and parallel `<Video 1>`/`<Picture 1>` GCS downloads in `except BaseException` Direct Studio teardown (updating heartbeat `target_id=ACTIVE_JOB_ID`). |
| **C2–C4 [code]** | Update heartbeat state (`"installing"`, `"downloading_model"`, `"loading_pipeline"`) and wrap executable bodies in `except BaseException` Direct Studio teardown. |
| **C5 [code]** | **PRESERVE** `"ref_audios.ref_audio_0": ["window", 6]` (legitimate source `<Video 1>` audio window for H3 Relay 2.0) and **PRESERVE** `_apply_platodoom_watermark_standalone` **100% BYTE-IDENTICAL** (`beafb6fe63d99a60`). Wrap entire executable run block (after helper defs, covering BOTH `full_swap` and `mask_preview_only`, through `package_and_publish_web_delivery`, `run_receipt.json` GCS upload, and inline preview) in unconditional `try / except KeyboardInterrupt / except BaseException / finally: emit_direct_studio_receipt_and_unassign(..., invoke_unassign=True)`. |

### Module M5: `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (6 Cells — `{FIFO Batch Notebook}`)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0–C4 [code/md]** | Verify intact: `LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, `resolve_manifest_asset_gcs_path` (`refs/`+`channels/`), `package_and_publish_web_delivery`, byte-identical `_apply_platodoom_watermark_standalone` (`beafb6fe63d99a60`), zero legacy voice-swap code. In C1 `emit_batch_receipt_and_unassign`: add optional `unassign_fn=None`, `flush_sleep_sec: float = 0.5`, per-session idempotency guard, and `return receipt`. |
| **C5 [code]** | **PRESERVE** `"ref_audios.ref_audio_0": ["window", 6]`, `SESSION_SOFT_LIMIT_SEC = 36000` check between jobs, `SAM_TARGET_NOT_FOUND` gate, `full_swap` + `mask_preview_only`, `package_and_publish_web_delivery`, and `mark_job_completed_fenced`. Wrap outer `while True:` drain loop in `try: ... except KeyboardInterrupt: stop_reason = "cancelled"; raise except BaseException: stop_reason = "error"; raise finally: emit_batch_receipt_and_unassign(...)`. |

### Module M6: `notebooks/Qwen_Image_2_1_Studio.ipynb` (5 Cells — Phase 2 Image Studio)

| Cell | Exact Edits & Function Responsibilities |
|---|---|
| **C0 [md]** | Document `image_studio/`, `refs/` (including `refs/state_variants/<entity_id>/<state_hash>.png`), and 4-segment `channels/<cid>/sets/<file>` reference read allowlist alongside `WORKER_LOST` & `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON`. |
| **C1 [code]** | Preserve all 6 `#@param`s, `PLATODOOM_NOTEBOOK_IMPORT_ONLY` guard, `claim_image_studio_session`, `5 s` `SessionHeartbeatThread`, and `emit_image_studio_receipt_and_unassign` (`PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON`, `unassign_invoked: true`, `state: "offline"`, `runtime.unassign()`). |
| **C2 & C3 [code]** | Inside `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` runtime blocks, add `try / except BaseException` invoking `HEARTBEAT.stop()` + `emit_image_studio_receipt_and_unassign(..., final_state="error"|"offline", stop_reason="error"|"cancelled", invoke_unassign=True)` before re-raising so boot crashes never strand an allocated GPU. |
| **C4 [code]** | Add `MAX_IMAGE_STUDIO_REFERENCES = 10`, `MIN_IMAGE_STUDIO_NUM_IMAGES = 1`, `MAX_IMAGE_STUDIO_NUM_IMAGES = 4`, `_CHANNEL_SET_REF_PATH_RE`, and `validate_image_studio_reference_path(object_path: str) -> str` (Contract C4). Inside `execute_single_image_studio_job`, enforce `num_images_per_prompt` in `[1, 4]` (default `1`, fail-fast `INVALID_NUM_IMAGES`), `len(references) <= 10` (`TOO_MANY_REFERENCE_IMAGES`), and `validate_image_studio_reference_path(ref_gcs_path)` before any `gcs.download_cached` call. Preserve `WORKER_LOST` orphan recovery + inbox pointer cleanup (`L1297-1325`) and unconditional `finally` teardown (`L1421-1448`). |

---

## 5. Dependency Graph & Execution DAG (Single-Owner Stage 3)

Because `architecture-implementer` is the sole Stage 3 owner across all 6 notebooks and Part 5 tests, the DAG below separates **prerequisite invariant checks**, **independent notebook editing tracks** (which can be coded/validated independently in batched edits), **legacy test alignment**, and the **final cross-notebook parity & live runtime verification gate**:

```mermaid
flowchart TD
    S0["Stage 0: Baseline Snapshot<br/>Record SHA-256 of Voice_Studio & serve_sandcastle_vllm<br/>Extract exact 7,249B _apply_platodoom_watermark_standalone baseline"]

    subgraph Wave1["Stage 1: Shared Helper Spec & Independent Notebook Edits (No Cross-Notebook Code Imports)"]
        direction LR
        T1["Track M1: MiniMax_H3_Episode_Engine.ipynb<br/>C0..C6: Pure Native + Per-Clip LoRA + Direct Studio Active/Finally"]
        T2["Track M2: MiniMax_H3_Episode_Batch.ipynb<br/>C0..C5: Pure Native + Per-Clip LoRA + StructuralJobError + Outer Finally"]
        T3["Track M3: MiniMax_H3_Prompt_Lab_Turbo8.ipynb<br/>C0..C5: Pure Native + Turbo8 + Direct Studio Active/Finally"]
        T4["Track M4: MiniMax_H3_Character_Swap.ipynb<br/>C0..C5: Direct Studio Active/Finally (Preserve ref_audios.ref_audio_0)"]
        T5["Track M5: MiniMax_H3_Character_Swap_Batch.ipynb<br/>C1 & C5: Outer Finally + Idempotent Receipt (Preserve ref_audios.ref_audio_0)"]
        T6["Track M6: Qwen_Image_2_1_Studio.ipynb<br/>C0, C2, C3, C4: Ref Allowlist + <=10 Refs + Boot-Crash Unassign"]
    end

    S2["Stage 2: Cross-Notebook Static & Parity Audit<br/>Valid JSON + AST + outputs=[] + exact cell counts (7/6/6/6/6/5)<br/>5-NB byte-identical watermark (beafb6fe63d99a60)<br/>0 forbidden remnants across M1/M2/M3<br/>Voice_Studio & serve_sandcastle_vllm SHA-256 unchanged"]

    subgraph Wave3["Stage 3: Verification Suites (New + Superseded Alignment)"]
        direction LR
        V_NEW["Create tests/test_fs050_part5_colab_media_notebooks.py<br/>T1..T6 live extracted execution"]
        V_UPD["Update Superseded Legacy Suites<br/>test_fs046_part3, test_fs047_part3, test_fs043_part4,<br/>test_fs042_part3 (surgical), test_fs044_part5 (surgical)"]
    end

    S4["Stage 4: Live Pytest Gate (Zero Mocks for Core Logic)<br/>Run Part 5 + Part 2 + Part 4 + FS-038 + FS-042 + FS-043 +<br/>FS-044 + FS-046 + FS-047 + Qwen C1-C4 direct notebook tests"]

    S0 --> T1 & T2 & T3 & T4 & T5 & T6
    T1 & T2 & T3 & T4 & T5 & T6 --> S2
    S2 --> V_NEW & V_UPD
    V_NEW & V_UPD --> S4
```

### Sequential vs. Parallelizable Execution Notes
1. **Sequential Gate 1 (`S0 -> Wave 1`):** Capture the exact baseline watermark SHA-256 (`beafb6fe63d99a60`) and untouched notebook hashes before modifying any `.ipynb` JSON.
2. **Parallelizable Tracks (`M1..M6`):** Each `.ipynb` is self-contained with zero cross-notebook Python imports. Tracks `M1..M3` share identical C1 pure-native helpers, identical C2/C4 ComfyUI preflight cleanup, and matching C5 retired-voice removals; `M1`, `M3`, `M4` share identical C1 Direct Studio `active.json` + `finally` lifecycle primitives; `M2` and `M5` share identical `emit_batch_receipt_and_unassign` hardening; `M6` is completely independent.
3. **Sequential Gate 2 (`Wave 1 -> S2`):** Run an automated Python verifier script across all 8 tracked notebooks confirming JSON/AST validity, exact cell counts, byte-identical watermark hash, `0` forbidden remnants across `M1..M3`, `0` hardcoded LLM system prompts, `films_colab` secret/Seed-VC v1 guards, and untouched hashes for `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` and `serve_sandcastle_vllm.ipynb`.
4. **Parallelizable Test Authoring (`V_NEW`, `V_UPD`):** Author `tests/test_fs050_part5_colab_media_notebooks.py` and align the 5 superseded/affected legacy test files.
5. **Sequential Final Verification Gate (`S4`):** Execute all tests live via `PYTHONPATH=. /opt/homebrew/bin/pytest` and confirm 100% pass (zero failures, zero skipped Part 5 checks, zero modifications to out-of-scope files in `git diff --name-only`).

---

## 6. Measurable `{correct required outputs}` & `{sufficient}` Verification Matrix

Stage 3 achieves `{sufficient}` completion ONLY when every row below passes against live code execution:

| Group | Target Notebooks / Files | Exact Measurable `{correct required outputs}` |
|---|---|---|
| **T1 — Static Hygiene, Parity & Zero Remnants** | All 6 edited notebooks + 2 untouched notebooks | Exact cell counts (`7/6/6/6/6/5`); valid JSON & Python AST in every code cell; `"outputs": []` & `"execution_count": null`; `0` secrets; `0` hardcoded LLM system prompts; 5-notebook `_apply_platodoom_watermark_standalone` SHA-256 identical (`beafb6fe63d99a60`); **`0`** occurrences of `seed-vc`, `Seed-VC`, `ComfyUI_Seed-VC`, `RVC`, `RVCEngineNode`, `LoadRVCModelNode`, `RoFormer`, `MelBandRoFormer`, `WASAudioReverb`, `was-node-suite`, `TTS-Audio-Suite`, `precision_override`, `legacy_timbre`, `<Audio `, `offload_minimax_vram_for_voice_swap` across `M1`, `M2`, `M3`; `0` `LoadAudio`/`ref_audios`/`VAEEncodeAudio`/`ImageToMask`/`SetLatentNoiseMask` in `M1`/`M2`/`M3` Cell 5; `ref_audios.ref_audio_0` preserved in `M4`/`M5`; `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`b398ed2b5c599e49`) & `serve_sandcastle_vllm.ipynb` (`e1218910a3c4471f`) untouched. |
| **T2 — Live `RETIRED_VOICE_MODE` Fail-Fast** | Extracted C1 & C5 of `M1`, `M2`, `M3` | Live execution rejects `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`/`assets.voices`, locked/non-empty `dialogue_track`, and `<Audio 1>` tokens with `RETIRED_VOICE_MODE` (`StructuralJobError` in `M2`); accepts pure-native manifests and visual character refs carrying `default_character_ref` / `voice_id` (`EC-14`); graph builders reject non-empty audio refs with `RETIRED_VOICE_MODE` and emit `0` `LoadAudio`/`ref_audios` nodes. |
| **T3 — Live Per-Clip Realism LoRA Router** | Extracted C1, C3, C5 of `M1`, `M2`, `M3` | Mixed photorealistic `realism_30step` chapter (`Clip 1` silent, `Clip 2` talking with `<d>` / `dialogue_allowed` / `realism_lora_active=False`, `Clip 3` silent): `Clip 1` & `Clip 3` emit `LoraLoaderModelOnly` (`0.75`) + `r34l1sm`; `Clip 2` bypasses Realism LoRA → `MiniMaxH3SigmaShift` (`12.0`/`3.0`), `0` `r34l1sm`, `"simple"` scheduler, prints `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`. `M1` Cell 3 downloads Realism LoRA on mixed chapters and skips only when ALL clips are talking. `M3` always strips `r34l1sm`. |
| **T4 — Live Direct Studio `5 s` OCC Heartbeat & `finally` Teardown** | Extracted C1 + AST of C2..C6/C5 across `M1`, `M3`, `M4` | Live OCC CAS GCS test confirms: `claim_direct_studio_session` writes `direct_studio/session/active.json` (detected busy by `leases._probe_plane1_gcs_active`); `DirectStudioHeartbeatThread` updates `updated_at` via CAS and sets `superseded_event` without overwriting on foreign `(session_id, worker_token)`; `run_direct_studio_lifecycle` on **success**, **induced exception**, and **`KeyboardInterrupt`** ALWAYS transitions `active.json` to `"state": "offline"` (verified terminal by `leases._open_tab_terminal_verified_in_plane1` and idle by `_probe_plane1_gcs_active`), emits single-line `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` parsed by `films_colab.parse_direct_studio_receipt_from_output` with `"unassign_invoked": true`, and invokes `unassign_fn` exactly once (idempotent per `(session_id, worker_token)`). AST confirms every intermediate cell has `except BaseException` teardown and every final cell has unconditional `finally` teardown after GCS publish (both `full_swap` and `mask_preview_only` in `M4`). |
| **T5 — `{FIFO Batch Notebook}` Alignment** | `M2`, `M5` | `LEASE_TTL_SEC==900`, `HEARTBEAT_INTERVAL_SEC==60`, `SESSION_SOFT_LIMIT_SEC==36000`, `NVME_MIN_FREE_GB==15.0`, `MIN_RELAY_HOST_RAM_GB>=12.0`, `SESSION_SOFT_LIMIT_HANDOFF`, `{Web Delivery Packaging}`, `refs/state_variants/` + `channels/` path resolution, outer `try / finally` wrapping Cell 5 `while True:` drain loop, live `emit_batch_receipt_and_unassign` emitting valid `PLATODOOM_BATCH_RECEIPT_JSON` + single `unassign_fn` call. |
| **T6 — `Qwen_Image_2_1_Studio.ipynb` Alignment** | `M6` | Live extracted `validate_image_studio_reference_path` & `execute_single_image_studio_job` accept `image_studio/...`, `refs/...`, `refs/state_variants/<eid>/<hash>.png`, and 4-segment `channels/<cid>/sets/<file>`; reject traversal/`\`/`//`/control chars (`INVALID_MEDIA_PATH`) and non-set `channels/<cid>/*` or nested sets (`FORBIDDEN_MEDIA_PATH`); reject `11` refs (`TOO_MANY_REFERENCE_IMAGES`, `0` downloads) and invalid `num_images_per_prompt` (`0`, `5`, `INVALID_NUM_IMAGES`); preserve `WORKER_LOST`, `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), `active.json` `offline`, and Cell 2/3 boot-crash `except BaseException` unassign. |
| **T7 — Full Regression & Legacy Suite Alignment** | All preserved & updated suites | `PYTHONPATH=. /opt/homebrew/bin/pytest` passes 100% across `test_fs050_part5_colab_media_notebooks.py`, `test_fs050_part2_native_audio_compilers_and_image_gates.py`, `test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py`, `test_fs038_part2_colab_graphs.py`, `test_fs038_part3_audio_mastering.py`, `test_fs042_part3_colab_relay_engine.py`, `test_fs042_part4_scalable_episode_assembly.py`, `test_fs043_part4_colab_audio_guided_rendering.py`, `test_fs044_part5_batch_backlog_and_autocontinue.py`, `test_fs046_part3_colab_voice_swap_and_hard_lock.py`, `test_fs047_part3_colab_seed_vc_v2_and_telemetry.py`, and direct notebook tests in `test_fs037_part1_image_studio_engine.py` & `test_fs040_part1_comfyui_worker_and_store.py`. `git diff --name-only` contains ONLY the 6 target notebooks and Part 5 test files. |

