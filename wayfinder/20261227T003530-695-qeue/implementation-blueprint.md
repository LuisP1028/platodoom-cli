# Implementation Blueprint (Auto-Bridged Stage 2 for FS-041 Part 2 Run `20261227T003530-695-qeue`)

## FS-041 PART 2 OF 3 Governance, Colab Dual-Engine Worker Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`). Zero hardcoded secrets/tokens in the notebook; fail fast on every hardware, dependency, or upstream contract violation; never silently degrade or fall back to CPU.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Part 3 `films.py` API/UI Deferred):**
  - **IN SCOPE:**
    1. **New Tracked 5-Cell Colab GPU Notebook `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (§2, §3, §4, §5.1, §6, EC-01..EC-15):**
       - **Notebook Metadata:** `accelerator: 'GPU'`, `colab.gpuType: 'L4'` (compatible with L4 24GB, A100 40/80GB, and T4 16GB inference-only), clean JSON structure, zero cell outputs committed.
       - **Cell 1 — GCS Backbone, Session Fencing, Heartbeat & Fail-Fast Hardware Gate (§2.1):**
         - Exact 6 `@param` lines matching Part 1 `films_colab.py` stamping: `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`. Zero hardcoded secrets.
         - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` BEFORE PyTorch CUDA allocations.
         - Probe live CUDA GPU & NVMe free space: `< 14.5 GiB` or no CUDA -> fail fast `INSUFFICIENT_GPU_VRAM`; NVMe free `< 25.0 GiB` -> fail fast `INSUFFICIENT_NVME_SPACE`; classify tier (`t4_fp16_infer_only` for `14.5–20.9 GiB` forbidding LoRA with `INSUFFICIENT_VRAM_FOR_LORA`, `l4_bf16_lora` for `21.0–34.9 GiB`, `a100_bf16_full` for `>= 35.0 GiB`).
         - Reuse proven `HeadlessGCSColabClient`, OCC CAS fencing on `voice_studio/session/active.json`, `5.0s` `SessionHeartbeatThread`, and `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` structured receipt.
       - **Cell 2 — Zero-Conflict Colab Coexistence Install & Fail-Fast Dependency Gate (§2.2, EC-01..EC-03, EC-15):**
         - APT install `ffmpeg libsndfile1 sox libsox-fmt-all`; probe `gcc` (`HAS_GCC` flag -> deterministic `optimize=False` fallback with diagnostic log if missing, `#419`).
         - Assert Python `>= 3.10, < 3.13` and `torch >= 2.5.0, < 2.16` (fail fast `UNSUPPORTED_TORCH_VERSION` on PyTorch `2.16+` preventing `@torch.jit.script` crash `#496`).
         - Install **`qwen-tts==0.1.1`** FIRST (locking `transformers==4.57.3`, `accelerate==1.12.0`, `huggingface-hub<1.0,>=0.34.0`), then install **`git+https://github.com/OpenBMB/VoxCPM.git@300e4260`** strictly with **`--no-deps`**, followed ONLY by verified minimal runtime deps (`einops>=0.8.1`, `pydantic`, `safetensors`, `librosa`, `soundfile`, `tqdm`) + audio-cleanup tools (`audio-separator`, `deepfilternet` without overriding `transformers==4.57.3`) + conditional LoRA deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) ONLY when `ENABLE_LORA_TRAINING` is enabled. **NEVER install `flash-attn`, `torchcodec`, `wetext`, `kaldifst`, `gradio>=6`, `modelscope`, or `transformers>=5.x`!**
         - Mandatory post-install verification gate asserting `transformers.__version__ == '4.57.3'` (`TRANSFORMERS_VERSION_CONFLICT`), `accelerate.__version__ == '1.12.0'`, `torch < 2.16`, both `voxcpm` and `qwen_tts` import cleanly, and `inspect.signature(VoxCPM.generate)` exposes `seed` (`OUTDATED_VOXCPM_BUILD`).
       - **Cell 3 — Deterministic NVMe Weight Staging via `HF_HOME` / `HF_HUB_CACHE` (§2.2 #5, EC-04):**
         - Configure `HF_HOME` and `HF_HUB_CACHE` pointing to local NVMe (never passing `cache_dir=...` into `Qwen3TTSModel.from_pretrained`, avoiding `#389`).
         - Pre-stage official Apache-2.0 repos (`openbmb/VoxCPM2`, `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`; `Qwen/Qwen3-TTS-12Hz-1.7B-Base` lazy-loaded on demand) with warm NVMe reuse and zero ModelScope downloads.
       - **Cell 4 — Single-Active-Engine Manager, Audio Hygiene Pipeline, Official `VoxCPM2` & `Qwen3-TTS` Adapters & `VoxCPM2` LoRA Trainer (§3, §4, §5.1):**
         - Enforce strict single-engine GPU residency on `< 35.0 GiB` GPUs (release active model + `gc.collect()` + `torch.cuda.empty_cache()` before switching engines, running cleanup, or starting LoRA training).
         - **Pre-Clone Audio Hygiene (`clean_uploaded_voice_recording`):** `python-audio-separator` (Mel-Band Roformer + UVR-DeEcho-DeReverb) -> `DeepFilterNet` -> deterministic `FFmpeg` (`highpass=f=80`, `loudnorm` `-18` to `-16 LUFS` & true peak `<= -1.5 dBFS`, VAD trim preserving `150–250 ms` lead-in & `< 0.50s` trailing silence) -> lossless `48,000 Hz` mono PCM WAV (`master_ref.wav`) while preserving `raw_upload.*`, plus `16,000 Hz` mono WAV slicing for LoRA training.
         - **Official `VoxCPM2` Adapter:** Always initialize with `load_denoiser=False` and assert `model.denoiser is None` (EC-04); single-threaded sequential calls (`optimize=HAS_GCC` with safe `optimize=False` toggle); exact Mode 1 (`(sanitized_control)text`), Mode 2 (`reference_wav_path` + optional `(control)`), Mode 3 (`reference_wav_path` + `prompt_wav_path` + `prompt_text`, zero `(control)`, failing fast `INVALID_VOXCPM_MODE_CONFLICT`), `normalize=False`, `build_prompt_cache` + `generate_with_prompt_cache` for multi-line jobs, 1–3 sentence chunking + clean stitching, `48,000 Hz` mono float32 WAV export, `last_successful_seed` recording, and zero-reload LoRA hot-swapping (`load_lora` asserting `skipped == []` else `LORA_WEIGHT_MISMATCH` + `set_lora_enabled(True/False)`).
         - **Official `Qwen3-TTS` Adapter:** Load with `attn_implementation='sdpa'`, `bfloat16` (L4/A100) / `float16` (T4); `1.7B-VoiceDesign` (`1..4` audition takes, 11-lang enum, `<= 500` char `instruct`, `non_streaming_mode=True`, `max_new_tokens=2048`, `24,000 Hz` WAV); `1.7B-Base` (`create_voice_clone_prompt` + `generate_voice_clone`, strict `QWEN_BASE_INSTRUCT_UNSUPPORTED` on any `instruct`, `MISSING_REF_TEXT_FOR_ICL`, 1-D mono `float32` tuple downmix PR `#412`, `data:audio/wav;base64,` prefix PR `#413`, typed `List[VoiceClonePromptItem]` serialization/reload strictly tagged `1b7`/`0b6` with `QWEN_PROMPT_MODEL_MISMATCH`, batch cap `<= 4` on `16 GiB`, `24,000 Hz` WAV); strictly reject any `Qwen3-TTS` SFT request (`QWEN_SFT_PROHIBITED`).
         - **Official `VoxCPM2` LoRA Trainer:** Enforce `>= 21.0 GiB` VRAM (`INSUFFICIENT_VRAM_FOR_LORA`), `>= 60s` cleaned `16 kHz` clips (`3–30s`, `< 0.5s` trailing silence), sentence-cased `train.jsonl` + `val.jsonl` (`30–50%` `ref_audio`), locked YAML (`sample_rate: 16000`, `out_sample_rate: 48000`, `batch_size: 2`, `grad_accum_steps: 8`, `r: 32`, `alpha: 32`, `enable_lm: true`, `enable_dit: true`, `enable_proj: false`, `1–3` epochs early stopping), upload `lora_weights.safetensors` + `lora_config.json` to GCS `refs/voices/<voice_id>/lora/`.
       - **Cell 5 — Live No-Tunnel GCS FIFO Worker Loop, Clip-Duration Gate, Error Recovery & Clean `runtime.unassign()` (§5.3, §6):**
         - Poll `voice_studio/inbox/`, claim via OCC CAS, execute `voice_design` / `voice_cleanup` / `voice_synthesize` / `voice_lora_train`, enforce MiniMax-H3 clip-duration gate (`DIALOGUE_EXCEEDS_CLIP_DURATION`), upload outputs + `voice_meta.json` atomically to GCS, recover from single-job CUDA/runtime errors within `<= 5s` via CUDA cache flush returning to `ready`, honor cancel/shutdown/superseded cleanly, and terminate with receipt + `runtime.unassign()`.
    2. **Bundle Manifest Registration (`platodoom/bundle.py` & `bin/platodoom.mjs`):**
       - Add `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py` (Part 3), `platodoom/voice_studio.py` (Part 1 — unless a tiny bugfix is strictly necessary), `platodoom/films_colab.py`, `platodoom/channels.py`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{1,3}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, bundle manifest registration for the notebook, and Part 2 pytest verification suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs041_part2_colab_voice_notebook.py` validating: (1) notebook JSON validity, cell Python AST compilation, 6 `@param` stamps round-tripping through Part 1 `films_colab.build_configured_voice_studio_notebook_dict` + zero-secret guard; (2) Cell 1 hardware tier gating (`< 14.5 GiB`, T4 LoRA rejection, L4/A100 acceptance, NVMe `< 25 GiB` rejection); (3) Cell 2 coexistence & dependency gate (`torch >= 2.16` `UNSUPPORTED_TORCH_VERSION`, `transformers != 4.57.3` `TRANSFORMERS_VERSION_CONFLICT`, missing `seed` `OUTDATED_VOXCPM_BUILD`, missing `gcc` `optimize=False` fallback); (4) Cell 3 `HF_HOME`/`HF_HUB_CACHE` setup & zero `cache_dir=` arg on `Qwen3TTSModel`; (5) Cell 4 single-engine GPU unload switching, VoxCPM2 Modes 1/2/3 + `load_denoiser=False` + `INVALID_VOXCPM_MODE_CONFLICT` + LoRA hot-swap `skipped == []` / `LORA_WEIGHT_MISMATCH`, Qwen3-TTS VoiceDesign + Base stereo-tuple downmix + base64 prefix + typed `List[VoiceClonePromptItem]` + `QWEN_BASE_INSTRUCT_UNSUPPORTED` + `QWEN_SFT_PROHIBITED`, AND real local `ffmpeg` execution test on synthetic WAV verifying `80 Hz` highpass, loudness normalization, `150–250 ms` lead & `< 0.50s` trailing silence trimming; (6) Cell 5 FIFO worker loop, clip-duration overflow rejection, single-job CUDA error recovery returning to `ready`, cancel/shutdown receipt + `runtime.unassign()`; and (7) bundle manifest parity + `tests/test_fs041_part1_voice_studio_contracts_and_store.py` & `tests/test_colab_drive_notebook_sync.py` green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_041.md`
- Primary-Source Research Notes: `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`
- Primary-Source Research Notes: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T003530-695-qeue/refined-specification.md`, `wayfinder/20261227T003530-695-qeue/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T003530-695-qeue/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Specification & Execution DAG — FS-041 Part 2 of 3 (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`)

**Run ID:** `20261227T003530-695-qeue`  
**Owner:** `architecture-planner` (Sole Stage 2 Unified Planner — FS-041 Part 2)  
**Target Branch / Handoff:** `agent/architecture-planner-20261227T003530-695-qeue` → `architecture-implementer` (Sole Stage 3 Implementer)  
**Authoritative References:**
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)
- [functional_specification_041.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/functional_specification_041.md) (§1.2, §2, §3.1–§3.4, §4.1–§4.3, §5.1, §5.3, §6, EC-01..EC-15, §8 #1–#4)
- [docs/voxcpm2_and_qwen3_tts_official_contracts_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/docs/voxcpm2_and_qwen3_tts_official_contracts_research.md)
- [wayfinder/20261227T003530-695-qeue/codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/wayfinder/20261227T003530-695-qeue/codebase-map.md)
- Read-only Part 1 Contracts: [platodoom/voice_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/platodoom/voice_studio.py), [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/platodoom/films_colab.py), [notebooks/Qwen_Image_2_1_Studio.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T003530-695-qeue/notebooks/Qwen_Image_2_1_Studio.ipynb)

---

## 1. Strict Part 2 Scope Boundaries & Deliverable Reconciliation

### 1.1 Exact In-Scope File Matrix (12 Files Total — Zero Out-of-Scope Edits)

| Action | File Path | Exact Responsibility |
|---|---|---|
| **NEW** | `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` | Tracked 6-cell (`1` Markdown + `5` Code) `nbformat 4.5` no-tunnel `{GCS Single Source of Truth}` dual-engine Colab GPU worker (`openbmb/VoxCPM2` + `Qwen3-TTS` `1.7B-VoiceDesign` / `1.7B-Base` / `0.6B-Base` + Pre-Clone Audio Hygiene + `VoxCPM2` LoRA Fine-Tuning + MiniMax-H3 Clip-Duration Gate + Clean `runtime.unassign()`). Zero cell outputs committed; zero hardcoded secrets. |
| **NEW** | `tests/test_fs041_part2_colab_voice_notebook.py` | Comprehensive Part 2 verification suite (reconciling `refined-specification.md` L37 canonical filename over `codebase-map.md`'s draft name): AST/nbformat/secret/forbidden-pattern audit, live Part 1 `films_colab` `@param` stamping round-trip, Cell 1–5 deterministic unit tests, **real local `ffmpeg` audio-hygiene test on synthetic WAV**, real loopback HTTP GCS E2E paired with real `VoiceStudioGCSStore`, and 182-entry lockstep bundle parity. |
| **EDIT** | `platodoom/bundle.py` | Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `RUNTIME_BUNDLE_MANIFEST` immediately after `"notebooks/Qwen_Image_2_1_Studio.ipynb",` and before `"notebooks/serve_sandcastle_vllm.ipynb",` (`181` → `182` entries). |
| **EDIT** | `bin/platodoom.mjs` | Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` at the exact identical array index in `RUNTIME_BUNDLE_MANIFEST` (byte-for-byte parity with `platodoom/bundle.py`). |
| **EDIT** | `package.json` | Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `"files"` immediately after `"notebooks/Qwen_Image_2_1_Studio.ipynb",` (`7` → `8` notebooks). |
| **EDIT** | `tests/test_fs015_local_control_plane.py` | Update L130 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs026_part1_afk_foundation.py` | Update L1430 comment & L1432 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs026_part2_afk_factory_e2e.py` | Update L702 comment & L704 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs032_part1_manual_colab_launch.py` | Update L440 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs032_part2_engine_native_sizing.py` | Update L310 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs037_part1_image_studio_engine.py` | Update L1562 manifest length assertion `181` → `182`. |
| **EDIT** | `tests/test_fs041_part1_voice_studio_contracts_and_store.py` | Update L7/L1590/L1592/L1593/L1595 `181` → `182` AND L1597 `self.assertNotIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)` → `self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)`. |

### 1.2 Strictly Out-of-Scope Files (DO NOT MODIFY)
- **Part 1 (Merged — Read-Only Contracts):** `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py`.
- **Part 3 (Deferred):** `platodoom/films.py` (API routes & local Studio UI).
- **Other Notebooks & Subsystems:** `notebooks/Qwen_Image_2_1_Studio.ipynb` (read-only reference ONLY), `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/*.mts`, `.sandcastle/*.md`.

---

## 2. System Architecture, Physical Resource Model & End-to-End Dataflow

### 2.1 First-Principles Physical Feasibility & Resource Budget Model
Every runtime budget in `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` is mathematically bounded to prevent Colab OOM, disk exhaustion, dependency drift, or cold-boot stalls:

| Resource / Stage | Physical Budget | Exact Architectural Enforcement |
|---|---|---|
| **Local Mac Host (`M1 8 GiB`, `Py 3.14.7`)** | `<= 200 MiB` RAM; `0` neural weights | All neural TTS (`VoxCPM2`, `Qwen3-TTS`), AI dereverb (`python-audio-separator`), AI denoise (`DeepFilterNet`), and LoRA training run 100% on Colab GPU; local Mac only stages `.ipynb` + exchanges small JSON/WAV over GCS HTTPS. |
| **Colab GPU VRAM (T4 `16 GiB`, L4 `24 GiB`, A100 `40–80 GiB`)** | `< 14.5 GiB` / no CUDA → fail fast (`INSUFFICIENT_GPU_VRAM`)<br>`14.5–20.9 GiB` (T4) → inference only, `float16` Qwen, `code2wav_max_batch <= 4`, `allow_lora=False`<br>`21.0–34.9 GiB` (L4 default) → `bfloat16`, `max_resident_models=1`, `allow_lora=True` (`~20 GiB` peak)<br>`>= 35.0 GiB` (A100/H100) → `bfloat16`, `max_resident_models=2`, `allow_lora=True` | `SingleResidencyModelManager` enforces `max_resident_models == 1` on `< 35.0 GiB` GPUs (`del model; gc.collect(); torch.cuda.empty_cache()` before switching engines, running cleanup, or starting LoRA training). Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` BEFORE importing `torch`. |
| **Colab NVMe Disk** | `>= 25.0 GiB` free floor (`INSUFFICIENT_NVME_SPACE`) | Eager HF cache: `openbmb/VoxCPM2` (`4.96 GB`) + `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` (`4.52 GB`) = `9.48 GB`. Lazy on-demand: `Qwen3-TTS-12Hz-1.7B-Base` (`4.54 GB`) or `0.6B-Base` (`2.52 GB`). Leaves `>= 10 GiB` for audio separator models + LoRA checkpoints + per-job scratch (wiped in `finally:` after every job). |
| **Colab Cold / Warm Setup Time** | Cold `<= 4.0 min`; Warm VM `<= 25s` | Zero `flash-attn` compilation (SDPA native on both engines); skip reinstalling `torch` if Colab's preinstalled CUDA wheel already satisfies `2.5.0 <= torch < 2.16.0`; warm-VM sentinel file + live `verify_voice_studio_environment()` gate skips redundant pip/apt installs; `HF_HOME` / `HF_HUB_CACHE` reuses complete local NVMe snapshots. |
| **Dependency Pin Isolation** | Exact `transformers==4.57.3`, `accelerate==1.12.0`, `torch>=2.5.0,<2.16`, `OpenBMB/VoxCPM@300e4260` | Step A installs `qwen-tts==0.1.1` FIRST; writes pip constraint file `/tmp/platodoom_voice_studio_constraints.txt` pinning `transformers==4.57.3`, `accelerate==1.12.0`, `torch>=2.5.0,<2.16`, `huggingface-hub>=0.34.0,<1.0`; Step B installs `VoxCPM@300e4260` with `--no-deps`; Steps C/D/E (runtime deps, audio-hygiene deps, lazy LoRA deps) ALL pass `-c /tmp/platodoom_voice_studio_constraints.txt` so NO transitive wheel can ever drift `transformers` to `5.x` or `torch` to `2.16+`. |
| **Error Isolation & CUDA Recovery** | Single job error/OOM returns worker to `ready` in `<= 5.0s` | Per-job `try/except` catches non-fatal `VoiceStudioJobError`, `torch.cuda.OutOfMemoryError`, and runtime exceptions → releases cached references / runs `gc.collect(); torch.cuda.empty_cache()` → commits `job.json` (`status="failed"`, structured `error={code, message, details}`) → deletes `inbox/<job_id>.json` → resets `active.json` to `state="ready"`. |

### 2.2 End-to-End No-Tunnel `{GCS Single Source of Truth}` Dataflow

```mermaid
flowchart TD
    subgraph LocalMac["Local Mac Control Plane (Part 1 — Read-Only)"]
        VS["VoiceStudioGCSStore\n(platodoom/voice_studio.py)"]
        FC["films_colab.py\nstage_voice_studio_colab_notebook()\n_run_selenium_colab_voice_studio_worker()"]
        VS -->|"boot_session()"| FC
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        LN["voice_studio/launchers/\nVoice_Studio_VoxCPM2_Qwen3TTS.ipynb"]
        ACT["voice_studio/session/active.json\n(OCC CAS Lease + 5s Heartbeat)"]
        CTL["voice_studio/session/control.json\n(Atomic Remote Shutdown)"]
        UP["voice_studio/uploads/<upload_id>/<file>"]
        INB["voice_studio/inbox/<job_id>.json\n(FIFO Pointer — Written 2nd, Deleted Last)"]
        JOB["voice_studio/jobs/<job_id>/job.json\n(Validated Spec + Progress + Outputs + Error)"]
        OUT["voice_studio/jobs/<job_id>/outputs/*\n(take_XX.wav, cleaned.wav, qwen_prompt_*.pt, lora/*)"]
        REF["refs/voices/<voice_id>/\n(master_ref.wav, voice_meta.json, raw_upload.*, qwen_prompt_*.pt, lora/*)"]
    end

    subgraph Colab["Colab GPU Runtime (Part 2 — notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb)"]
        C1["Cell 1: GCS Auth + Hardware Gate +\nOCC CAS Session Claim + 5s Heartbeat"]
        C2["Cell 2: Zero-Conflict Coexistence Install +\nFail-Fast Dependency Verification Gate"]
        C3["Cell 3: HF_HOME / HF_HUB_CACHE NVMe Staging\n(Zero cache_dir=, Zero ModelScope)"]
        C4["Cell 4: SingleResidencyModelManager +\nAudio Hygiene + VoxCPM2 + Qwen3-TTS + LoRA Trainer"]
        C5["Cell 5: FIFO Worker Loop + Clip-Duration Gate +\nCUDA Recovery + Receipt & runtime.unassign()"]
        C1 --> C2 --> C3 --> C4 --> C5
    end

    FC -->|"Stamp 7 @params + 0-secret check"| LN
    FC -.->|"Auto-Run (films_voice_studio) or Drive open_tab"| C1
    VS -->|"1. put_json(ifGenMatch=0)"| JOB
    VS -->|"2. put_json(ifGenMatch=0)"| INB
    VS -->|"upload_raw_voice_audio()"| UP
    VS -->|"request_shutdown()"| CTL
    VS -->|"lock_voice_from_job() (server-side copy)"| REF

    C1 <-->|"OCC CAS claim & 5s beat"| ACT
    C5 -->|"FIFO ascending scan"| INB
    C5 <-->|"OCC CAS claim / progress / terminal"| JOB
    C5 -->|"Poll shutdown"| CTL
    C5 -->|"Download refs / uploads"| UP
    C5 -->|"Download locked refs / LoRAs / prompts"| REF
    C5 -->|"Upload WAV / .pt / lora FIRST"| OUT
    C5 -->|"Publish LoRA + CAS voice_meta (if target_voice_id)"| REF
    C5 -->|"Delete inbox pointer LAST"| INB
    C5 -.->|"PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<json>\n-> runtime.unassign()"| FC
```

### 2.3 Mandatory Part 1 Integration Contracts (Zero Schema Drift)
Every wire object produced or consumed by the notebook MUST match merged Part 1 (`platodoom/voice_studio.py` and `platodoom/films_colab.py`) byte-for-byte:

1. **All 7 Stamped `@param` Lines in Cell 1** (stamped by `films_colab.build_configured_voice_studio_notebook_dict` via `_stamp_param_line`):
   ```python
   GCS_BUCKET = ""  #@param {type:"string"}
   GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}
   SESSION_ID = ""  #@param {type:"string"}
   IDLE_TIMEOUT_MIN = 30  #@param {type:"integer"}
   SESSION_SOFT_LIMIT_SEC = 28800  #@param {type:"integer"}
   ENABLE_LORA_TRAINING = False  #@param {type:"boolean"}
   VOXCPM_OPTIMIZE = True  #@param {type:"boolean"}
   ```
2. **Exact `voice_studio/session/active.json` Schema** (consumed by `VoiceStudioGCSStore.get_session_status()` and `claim_next_job()`):
   - Valid live `state` values (`LIVE_VOICE_SESSION_STATES` — NEVER emit `"generating"` or `"downloading_model"`!):
     `"booting"`, `"installing_deps"`, `"downloading_models"`, `"loading_model"`, `"ready"`, `"synthesizing"`, `"cleaning_audio"`, `"training_lora"`, `"shutting_down"`.
   - Valid terminal `state` values: `"offline"`, `"error"`.
   - Required fields: `schema_version` (`"1.0"`), `session_id` (`"voc_sess_..."`), `worker_token` (`"wt_..."`), `state`, `gpu_name`, **`gpu_vram_gib`** (float), **`gpu_tier`** (`"t4"` | `"l4"` | `"a100_h100"` | `"unsupported"`), `host_ram_gib`, `nvme_free_gib`, `active_engine`, `active_job_id`, `supersedes_session_id`, `jobs_completed`, `jobs_failed`, `idle_timeout_sec`, `idle_remaining_sec`, `session_soft_limit_sec`, `enable_lora_training`, `voxcpm_optimize`, `unassign_invoked`, `stop_reason`, `message`, `error`, `details` (dict), `started_at`, `updated_at`.
3. **Exact `voice_studio/jobs/<job_id>/job.json` Schema & Parameter Nesting:**
   - Top-level keys created by Part 1: `schema_version`, `job_id`, `status`, `cancel_requested`, `job_type`, `engine`, `synthesis_mode`, `voice_id`, `target_clip_duration_sec`, `target_num_frames`, **`params` (dict)**, `warnings`, `claimed_by_session_id`, `progress` (`{step_current, step_total, elapsed_sec, message}`), `outputs` (list), `timings` (dict), `error` (`None` or `{code, message, details?}`), `created_at`, `started_at`, `updated_at`, `finished_at`.
   - **CRITICAL:** All engine-specific arguments live inside `job["params"]` (NOT flat top-level keys!).
4. **Exact `outputs[]` Entry Schema** (validated by `VoiceStudioGCSStore.lock_voice_from_job()` at `platodoom/voice_studio.py:3915–4058`):
   - Every artifact MUST be uploaded strictly under `voice_studio/jobs/<job_id>/outputs/<rel_name>`.
   - Each audio output item MUST include:
     - `index` (int, `0..N-1`)
     - `filename` (str, e.g. `"take_00.wav"`, `"cleaned.wav"`, `"lora_preview.wav"`)
     - `gcs_object_path` (str, `"voice_studio/jobs/<job_id>/outputs/..."`)
     - `gcs_uri` (str, `"gs://<bucket>/voice_studio/jobs/<job_id>/outputs/..."`)
     - `mime_type` (`"audio/wav"`)
     - `size_bytes` (int)
     - `sample_rate` (int: `48000`, `24000`, or `16000`)
     - `channels` (`1`)
     - `duration_sec` (float — exact unrounded or 6-decimal measured RIFF duration; REQUIRED by `lock_voice_from_job()`)
     - Optional provenance / sidecar keys consumed directly by `lock_voice_from_job()`:
       - `ref_text` (str — audition/dialogue text spoken in this take)
       - `language` (str — canonical language)
       - `seed` (int — exact `last_successful_seed` for VoxCPM2 takes)
       - `cleanup_applied` (bool — `True` for `voice_cleanup` outputs)
       - `qwen_prompt_gcs_path` (str — `"voice_studio/jobs/<job_id>/outputs/qwen_prompt_<size>.pt"` when Base prompt was generated)
       - `qwen_prompt_model_size` (`"1b7"` | `"0b6"`)
       - `lora_weights_gcs_path` (str — `"voice_studio/jobs/<job_id>/outputs/lora/lora_weights.safetensors"`)
       - `lora_config_gcs_path` (str — `"voice_studio/jobs/<job_id>/outputs/lora/lora_config.json"`)
       - `audio_metrics` (dict — `{measured_lufs, measured_true_peak_dbfs, measured_lead_in_ms, measured_trailing_silence_sec, highpass_hz}` for `voice_cleanup` outputs).
5. **Exact Receipt Sentinel** (parsed by `films_colab.parse_voice_studio_receipt_from_output` BEFORE `dialogErrors` check):
   - Single compact stdout line: `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<compact_json>`
   - Mandatory JSON fields: `schema_version` (`"1.0"`), `session_id`, `worker_token`, `stop_reason`, `final_state` (`"offline"` | `"error"`), `jobs_completed`, `jobs_failed`, `unassign_invoked` (`True` when calling `runtime.unassign()`), `finished_at`, plus `error` if non-empty.
6. **Zero-Secret Guard Compatibility:**
   - Must pass `films_colab._assert_notebook_has_no_hardcoded_secrets(nb, "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")` — split SA dict lookup key as `"private" + "_key"` (matching `Qwen_Image_2_1_Studio.ipynb`), zero literal `hf_...`, `ya29....`, `AIzaSy...`, `-----BEGIN ... PRIVATE KEY-----`, or `"client_secret": "..."`.
7. **Deterministic Import-Only Testability Guard:**
   - Every code cell (Cells 1–5) MUST wrap its top-level runtime execution block in `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` so `tests/test_fs041_part2_colab_voice_notebook.py` can `exec()` all 5 code cells cleanly in a shared namespace on local macOS without GPU, network, or Colab runtime side effects.

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Notebook Metadata & Cell 0 (Markdown Overview)
- **Notebook Top-Level Schema:**
  - `nbformat`: `4`, `nbformat_minor`: `5`
  - `metadata.accelerator`: `"GPU"`
  - `metadata.colab`: `{"name": "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", "gpuType": "L4", "provenance": []}`
  - `metadata.kernelspec`: `{"display_name": "Python 3", "language": "python", "name": "python3"}`
  - `metadata.language_info`: `{"name": "python"}`
  - All code cells carry `"execution_count": null`, `"outputs": []`, `"metadata": {"cellView": "form"}`.
- **Cell 0 (`id="voice_studio_overview"`, `cell_type="markdown"`):** Concise operator overview describing dual-engine Apache-2.0/MIT architecture (`openbmb/VoxCPM2` `48 kHz` + `Qwen3-TTS` `1.7B-VoiceDesign` & `1.7B-Base` `24 kHz`), hardware tiers (Colab L4 24 GB recommended default, A100 40/80 GB, T4 16 GB inference-only), no-tunnel `{GCS Single Source of Truth}` queue, and automatic `runtime.unassign()` on shutdown/idle.

---

### 3.2 Cell 1 — GCS Backbone, Fail-Fast Hardware Gate & Session Fencing (`id="voice_studio_cell_1_gcs_hw"`)

**Title:** `#@title 1. Connect Headless GCS Backbone, Verify Hardware Gates & Claim Session`  
**Early Environment Exports (executed BEFORE importing `torch`):**
- `os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")`
- `os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")`

**Module Constants:**
- `VOICE_STUDIO_SCHEMA_VERSION = "1.0"`
- `VOICE_SESSION_ACTIVE_PATH = "voice_studio/session/active.json"`
- `VOICE_SESSION_CONTROL_PATH = "voice_studio/session/control.json"`
- `VOICE_INBOX_PREFIX = "voice_studio/inbox/"`
- `VOICE_JOBS_PREFIX = "voice_studio/jobs/"`
- `VOICE_UPLOADS_PREFIX = "voice_studio/uploads/"`
- `VOICE_LIBRARY_PREFIX = "refs/voices/"`
- `VOICE_STUDIO_RECEIPT_PREFIX = "PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:"`
- `SESSION_STALE_AFTER_SEC = 45.0`
- `MIN_GPU_VRAM_GIB = 14.5`, `LORA_MIN_VRAM_GIB = 21.0`, `A100_MIN_VRAM_GIB = 35.0`, `FULL_SFT_MIN_VRAM_GIB = 38.0`, `MIN_NVME_FREE_GIB = 25.0`, `T4_CODE2WAV_MAX_BATCH = 4`
- `LIVE_VOICE_SESSION_STATES`, `TERMINAL_VOICE_SESSION_STATES` (exact match with `platodoom/voice_studio.py:157–168`)

**Discrete Classes & Functions:**

| Symbol | Input Contract | Output Contract / State Mutation | Error / Fail-Fast Behavior |
|---|---|---|---|
| `SessionSupersededError(RuntimeError)` | `(message: str)` | Raised when another worker owns `active.json`. | Signals clean `"superseded"` exit without overwriting newer lease. |
| `HardwareGateError(RuntimeError)` | `(code: str, detail_message: str)` | Carries `.code` and `.detail_message`. | Raised for `INSUFFICIENT_GPU_VRAM`, `INSUFFICIENT_NVME_SPACE`, `INSUFFICIENT_VRAM_FOR_LORA`. |
| `EnvironmentGateError(RuntimeError)` | `(code: str, detail_message: str)` | Carries `.code` and `.detail_message`. | Raised in Cell 2 for `UNSUPPORTED_PYTHON_VERSION`, `UNSUPPORTED_TORCH_VERSION`, `TRANSFORMERS_VERSION_CONFLICT`, `ACCELERATE_VERSION_CONFLICT`, `OUTDATED_VOXCPM_BUILD`. |
| `VoiceStudioJobError(RuntimeError)` | `(code: str, detail_message: str, *, details: dict | None = None)` | Carries `.code`, `.detail_message`, `.details`. | Non-fatal per-job domain/runtime failure committed to `job.json` (`status="failed"`), never crashing the warm session. |
| `_CASAbort(Exception)` | Internal control-flow exception | Aborts `cas_update_json` without retry. | Used for superseded fence & skip-job checks. |
| `_utc_iso_now(epoch_sec=None) -> str` / `_parse_utc_epoch(raw) -> float` | Optional epoch float / ISO-8601 UTC string | Standardized UTC `"%Y-%m-%dT%H:%M:%SZ"` / float epoch. | Returns `0.0` on malformed timestamps. |
| `HeadlessGCSColabClient` | `(bucket, project_id, *, api_base=..., upload_api_base=...)` | Reuses proven multi-source headless auth from `Qwen_Image_2_1_Studio.ipynb` (`/tmp/.platodoom_colab_runtime.json`, `PLATODOOM_GCS_ACCESS_TOKEN`, `PLATODOOM_GCS_SA_JSON`/`GCP_SA_JSON`, `GOOGLE_APPLICATION_CREDENTIALS`, Colab `userdata`, `google.auth.default`, split `"private"+"_key"`). Methods: `get_json`, `put_json(if_generation_match=...)`, `cas_update_json`, `list_objects`, `head_object`, `delete_object`, `download_to_path`, `download_cached`, `upload_file`, `upload_bytes`. | Refreshes expired tokens on HTTP `401`; retries transient `429/5xx` & `412` CAS conflicts with bounded exponential backoff; raises immediately on terminal `4xx` or exhausted retries. |
| `detect_colab_hardware() -> dict` | None (probes `torch.cuda` / `nvidia-smi` fallback, `/proc/meminfo`, `shutil.disk_usage("/content" or "/")`) | `{"cuda_available": bool, "gpu_name": str, "gpu_vram_gib": float, "host_ram_gib": float, "nvme_free_gib": float}` | Never fabricates fake GPU VRAM; reports `cuda_available=False, gpu_vram_gib=0.0` if no CUDA GPU exists. |
| `evaluate_voice_studio_hardware_gates(*, cuda_available, gpu_name, gpu_vram_gib, host_ram_gib, nvme_free_gib, enable_lora_training=False) -> dict` | Live probed hardware scalars + `enable_lora_training` flag | Returns normalized hardware policy dict: `{"gpu_name", "gpu_vram_gib", "host_ram_gib", "nvme_free_gib", "gpu_tier": "t4"|"l4"|"a100_h100", "tier_label", "qwen_dtype": "float16"|"bfloat16", "voxcpm_dtype": "bfloat16", "voxcpm_vae_dtype": "float32", "attn_implementation": "sdpa", "code2wav_max_batch": 4|8|16, "max_resident_models": 1|2, "allow_lora": bool, "allow_full_sft": bool, "recommended_lora_batch_size": int|None, "recommended_lora_grad_accum_steps": int|None, "warnings": list[str]}` | Fail-fast `HardwareGateError`:<br>• `not cuda_available` or `gpu_vram_gib < 14.5` → `INSUFFICIENT_GPU_VRAM`<br>• `nvme_free_gib < 25.0` → `INSUFFICIENT_NVME_SPACE`<br>• `enable_lora_training=True` and `gpu_vram_gib < 21.0` → `INSUFFICIENT_VRAM_FOR_LORA`. |
| `record_hardware_gate_failure(gcs, *, session_id, worker_token, hw_probe, err_code, err_msg, idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True) -> dict` | Failed gate context | Writes terminal `state="error"`, `gpu_vram_gib`, `gpu_tier="unsupported"|"t4"`, `error=f"{err_code}: {err_msg}"`, `stop_reason="error"` to `voice_studio/session/active.json`. | Best-effort CAS overwrite so local Studio UI immediately sees the exact failure code. |
| `claim_voice_studio_session(gcs, *, session_id, worker_token, hw_info, idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True) -> dict` | Validated `hw_info` + session config | Atomically claims `voice_studio/session/active.json` via CAS with `state="booting"`, capturing prior distinct `session_id` into `supersedes_session_id`. | Guarantees single-owner session lease before dependency install begins. |
| `SessionHeartbeatThread` | `(gcs, *, session_id, worker_token, interval_sec=5.0)` | Daemon thread running `beat_once()` every `5.0s` via OCC CAS on `voice_studio/session/active.json`; supports `set_state(flush=bool, state=..., active_engine=..., active_job_id=..., jobs_completed=..., jobs_failed=..., idle_remaining_sec=..., message=..., error=..., details=...)`, `stop()`, and `superseded_event`. | Validates `state` against `LIVE_VOICE_SESSION_STATES + TERMINAL_VOICE_SESSION_STATES`; detects ownership theft `(curr["session_id"] != session_id or curr["worker_token"] != worker_token)` → sets `superseded_event` & aborts CAS without clobbering newer worker. |
| `check_shutdown_requested(gcs, *, session_id, session_started_epoch) -> bool` | Reads `voice_studio/session/control.json` | Returns `True` iff `action == "shutdown"` and `target in (session_id, "*")` and `requested_epoch >= session_started_epoch - 1.0`. | Ignores stale pre-boot control documents from prior sessions. |
| `emit_voice_studio_receipt_and_unassign(gcs, *, session_id, worker_token, stop_reason, jobs_completed=0, jobs_failed=0, invoke_unassign=True, unassign_fn=None, flush_sleep_sec=0.5, final_state="offline", error_message=None) -> dict` | Terminal shutdown context + injectable `unassign_fn` | If `stop_reason != "superseded"`, writes fenced terminal `active.json` (`"offline"` or `"error"`). Prints single-line `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<compact_json>`, flushes `stdout`, sleeps `flush_sleep_sec`, then invokes `unassign_fn()` or `google.colab.runtime.unassign()`. | Never clobbers newer worker's `active.json` when `stop_reason == "superseded"`; guarantees receipt is flushed BEFORE kernel teardown so `films_colab.py` detects clean unassign. |

---

### 3.3 Cell 2 — Zero-Conflict Coexistence Install & Fail-Fast Verification Gate (`id="voice_studio_cell_2_deps"`)

**Title:** `#@title 2. Install Zero-Conflict Dual-Engine Dependencies & Run Fail-Fast Gate`  
**Module Constants:**
- `REQUIRED_TRANSFORMERS_VERSION = "4.57.3"`
- `REQUIRED_ACCELERATE_VERSION = "1.12.0"`
- `MIN_PYTHON_VERSION = (3, 10)`, `MAX_PYTHON_VERSION_EXCLUSIVE = (3, 13)`
- `MIN_TORCH_VERSION = (2, 5, 0)`, `MAX_TORCH_VERSION_EXCLUSIVE = (2, 16, 0)`
- `VOXCPM2_PINNED_COMMIT = "300e4260"`
- `VOXCPM2_REPO_URL = "https://github.com/OpenBMB/VoxCPM.git"`
- `VOXCPM2_PIP_SPEC = "git+https://github.com/OpenBMB/VoxCPM.git@300e4260"`
- `QWEN_TTS_PIP_SPEC = "qwen-tts==0.1.1"`
- `CONSTRAINTS_PATH = Path("/tmp/platodoom_voice_studio_constraints.txt")`
- `DEPS_SENTINEL_PATH = Path("/content/.platodoom_voice_studio_deps_ready_300e4260.json")`
- `VOXCPM_MINIMAL_RUNTIME_DEPS = ("einops>=0.8.1", "pydantic", "safetensors", "librosa", "soundfile", "tqdm")`
- `AUDIO_HYGIENE_DEPS = ("audio-separator", "deepfilternet")`
- `VOXCPM_LORA_DEPS = ("argbind", "datasets>=3,<4", "tensorboardX", "pyyaml", "matplotlib")`

**Discrete Functions:**

| Function | Input Contract | Output Contract | Fail-Fast / Coexistence Guarantees |
|---|---|---|---|
| `_parse_semver_tuple(raw: str, parts: int = 3) -> tuple[int, ...] | None` | Version string (e.g. `"2.6.0+cu124"`, `"3.11.11"`) | Integer tuple `(2, 6, 0)` or `None`. | Strips CUDA suffixes (`+cu124`, `dev0`) deterministically. |
| `check_python_and_torch_bounds(*, python_version: str, torch_version: str | None) -> None` | Current Python & pre-installed `torch` version | Returns `None` if valid. | Runs **BEFORE** importing `voxcpm`:<br>• Python outside `[3.10, 3.13)` → `EnvironmentGateError("UNSUPPORTED_PYTHON_VERSION", ...)`<br>• Preinstalled `torch` outside `[2.5.0, 2.16.0)` → `EnvironmentGateError("UNSUPPORTED_TORCH_VERSION", ...)` (EC-01, preventing PyTorch `2.16+` `@torch.jit.script` crash `#496`). |
| `write_pin_constraints_file(path: Path = CONSTRAINTS_PATH) -> Path` | Target path | Writes exact 4-line pip constraints file locking `transformers==4.57.3`, `accelerate==1.12.0`, `torch>=2.5.0,<2.16`, `huggingface-hub>=0.34.0,<1.0`. | Guarantees NO subsequent `pip install` (minimal deps, audio-separator, deepfilternet, or lazy LoRA deps) can drift `transformers` to `5.x` or `torch` to `2.16+`. |
| `build_voice_studio_install_commands(*, enable_lora_training: bool = False, include_audio_hygiene: bool = True, python_executable: str = sys.executable, constraints_path: Path = CONSTRAINTS_PATH, torch_already_compatible: bool = False, voxcpm_repo_dir: Path | str = "/content/VoxCPM_repo") -> list[dict]` | Install flags + executable + constraints path | Returns ordered list of command specs `[{"step": str, "cmd": list[str], "required": bool}]`:<br>1. `apt_system_audio`: `apt-get -qq update && apt-get -qq install -y ffmpeg libsndfile1 sox libsox-fmt-all`<br>2. `pip_qwen_tts_floor`: `[py, "-m", "pip", "install", "-q", *(["torch>=2.5.0,<2.16"] if not torch_already_compatible else []), "qwen-tts==0.1.1"]`<br>3. `pip_voxcpm_no_deps`: `[py, "-m", "pip", "install", "-q", "--no-deps", "git+https://github.com/OpenBMB/VoxCPM.git@300e4260"]`<br>4. `pip_voxcpm_minimal_deps`: `[py, "-m", "pip", "install", "-q", "-c", str(constraints), "einops>=0.8.1", "pydantic", "safetensors", "librosa", "soundfile", "tqdm"]`<br>5. `pip_audio_hygiene` (if enabled): `[py, "-m", "pip", "install", "-q", "-c", str(constraints), "audio-separator", "deepfilternet"]`<br>6. `pip_lora_deps` + `git_voxcpm_checkout` (ONLY when `enable_lora_training=True`): installs `VOXCPM_LORA_DEPS` with `-c constraints` and checks out `OpenBMB/VoxCPM@300e4260` for `scripts/train_voxcpm_finetune.py`. | **Strictly forbids:** plain `pip install voxcpm` (must include `--no-deps` + `@300e4260`), `flash-attn`, `torchcodec`, `wetext`, `kaldifst`, `gradio`, `modelscope`, `funasr`, `transformers>=5`. |
| `probe_gcc_availability(which_fn=shutil.which) -> dict` | Injectable `which_fn` | `{"has_gcc": bool, "gcc_path": str | None}` | EC-15: if `has_gcc` is `False`, never crashes lazily on first `torch.compile`; feeds deterministic `effective_voxcpm_optimize = False` fallback with visible log telemetry. |
| `verify_voice_studio_environment(*, python_version=..., torch_version=..., transformers_version=..., accelerate_version=..., cuda_available=..., voxcpm_generate_callable=..., qwen_tts_import_ok=..., has_gcc=..., voxcpm_optimize_requested=True) -> dict` | Live imported modules (or injectable stubs for unit tests) | Returns verified environment report: `{"ok": True, "python_version", "torch_version", "transformers_version": "4.57.3", "accelerate_version": "1.12.0", "cuda_available": True, "voxcpm_has_seed": True, "has_gcc": bool, "voxcpm_optimize_requested": bool, "effective_voxcpm_optimize": bool, "attn_implementation": "sdpa", "warnings": list[str]}` | Fail-fast `EnvironmentGateError`:<br>• `UNSUPPORTED_PYTHON_VERSION`<br>• `UNSUPPORTED_TORCH_VERSION` (EC-01, checked BEFORE `voxcpm` import)<br>• `INSUFFICIENT_GPU_VRAM` (`not cuda_available`)<br>• `TRANSFORMERS_VERSION_CONFLICT` (`!= "4.57.3"`, EC-02)<br>• `ACCELERATE_VERSION_CONFLICT` (`!= "1.12.0"`)<br>• `OUTDATED_VOXCPM_BUILD` (`"seed"` missing from `inspect.signature(VoxCPM.generate).parameters`, EC-03)<br>• `IMPORT_FAILED` (`voxcpm` or `qwen_tts` import failure). |
| `ensure_voice_studio_dependencies_installed(*, enable_lora_training=False, voxcpm_optimize_requested=True, sentinel_path=DEPS_SENTINEL_PATH, constraints_path=CONSTRAINTS_PATH, run_fn=subprocess.run, which_fn=shutil.which, verify_fn=None, heartbeat=None) -> dict` | Idempotent installer + warm-VM sentinel check + live verification | If sentinel exists (matching commit `300e4260` + `lora_ready >= enable_lora_training`) and `verify_fn()` passes → skips reinstall (`warm_reuse=True`, `<= 25s`). Otherwise updates heartbeat to `state="installing_deps"`, executes `build_voice_studio_install_commands(...)`, runs `verify_voice_studio_environment()`, writes sentinel, returns env report. | Records `state="error"` on `active.json` if any dependency gate fails before re-raising. |
| `ensure_voxcpm_lora_runtime_ready(*, voxcpm_repo_dir=..., constraints_path=CONSTRAINTS_PATH, run_fn=subprocess.run, verify_fn=None) -> Path` | Lazy LoRA bootstrap callable by Cell 4 if `voice_lora_train` arrives when `ENABLE_LORA_TRAINING=False` at boot | Installs `VOXCPM_LORA_DEPS` strictly under `-c constraints_path`, ensures `OpenBMB/VoxCPM@300e4260` checkout with `scripts/train_voxcpm_finetune.py`, re-runs `verify_voice_studio_environment()` asserting `transformers == "4.57.3"`, returns `train_script_path`. | Prevents any mid-session LoRA install from clobbering `transformers==4.57.3`! |

---

### 3.4 Cell 3 — Deterministic NVMe Weight Cache & Pre-Staging (`id="voice_studio_cell_3_weights"`)

**Title:** `#@title 3. Configure Deterministic NVMe HF Cache & Pre-Stage Official Weights`  
**Module Constants:**
- `VOXCPM2_MODEL_ID = "openbmb/VoxCPM2"`
- `QWEN_VOICE_DESIGN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"`
- `QWEN_BASE_1B7_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"`
- `QWEN_BASE_0B6_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"`
- `ALLOWED_HF_MODEL_REPOS = frozenset({VOXCPM2_MODEL_ID, QWEN_VOICE_DESIGN_MODEL_ID, QWEN_BASE_1B7_MODEL_ID, QWEN_BASE_0B6_MODEL_ID})`
- `DEFAULT_HF_CACHE_ROOT = Path("/content/hf_cache")` (falls back to `Path(tempfile.gettempdir()) / "platodoom_voice_hf_cache"` when `/content` absent)

**Discrete Functions:**

| Function | Input Contract | Output Contract | Critical Upstream Traps Prevented |
|---|---|---|---|
| `configure_hf_nvme_cache(cache_root: Path | str | None = None, *, env: dict | None = None) -> dict` | Local NVMe directory path | Creates `<cache_root>/hub` and exports `HF_HOME=<cache_root>`, `HF_HUB_CACHE=<cache_root>/hub`, `HF_HUB_DISABLE_TELEMETRY=1`, `MODELSCOPE_CACHE=""` (unsets/forbids ModelScope usage). Returns `{"hf_home": str, "hf_hub_cache": str}`. | **Fixes `Qwen3-TTS #389`:** sets process env vars exclusively so `Qwen3TTSModel.from_pretrained(...)` NEVER receives `cache_dir=...` (which upstream ignores for `speech_tokenizer` & `generation_config.json`). |
| `is_hf_repo_cached_locally(repo_id: str, *, hf_hub_cache: Path | str) -> Path | None` | Repo ID + local `HF_HUB_CACHE` path | Inspects `<hf_hub_cache>/models--<org>--<repo>/snapshots/*` for non-empty complete snapshot containing `config.json` and weight files (`*.safetensors` or `*.bin`/`*.pth`) with zero `.incomplete` files. Returns snapshot `Path` or `None`. | Guarantees warm-VM instant reuse (`<= 25s` boot) with zero redundant downloads. |
| `ensure_hf_model_staged(repo_id: str, *, hf_hub_cache: Path | str, snapshot_download_fn=None, heartbeat=None) -> dict` | Whitelisted Apache-2.0 HF repo ID | Rejects non-whitelisted repos or any ModelScope ID (`FORBIDDEN_MODEL_REPO`). Reuses local snapshot if complete; else updates heartbeat (`state="downloading_models"`), calls `huggingface_hub.snapshot_download(repo_id=repo_id)` relying strictly on `HF_HOME` / `HF_HUB_CACHE` env vars (zero `cache_dir=` passed into `Qwen3TTSModel`), returns `{"repo_id", "local_path", "warm_hit": bool, "elapsed_sec": float}`. | Zero ModelScope network pulls; deterministic NVMe reuse. |
| `stage_default_voice_studio_weights(*, cache_root=None, snapshot_download_fn=None, heartbeat=None) -> dict` | Optional cache root + injectable download fn | Configures `HF_HOME` & `HF_HUB_CACHE`, stages eager repos `[VOXCPM2_MODEL_ID, QWEN_VOICE_DESIGN_MODEL_ID]` (`4.96 GB + 4.52 GB`), records lazy repos `[QWEN_BASE_1B7_MODEL_ID, QWEN_BASE_0B6_MODEL_ID]`. Returns `{"hf_home", "hf_hub_cache", "staged": {...}, "lazy_repos": [...]}`. | Stays cleanly inside `<= 4.0 min` cold budget and `>= 25.0 GiB` NVMe budget; `1.7B-Base` / `0.6B-Base` are fetched lazily on first Qwen Base job. |

---

### 3.5 Cell 4 — Single-Residency Manager, Audio Hygiene, `VoxCPM2` & `Qwen3-TTS` Adapters & LoRA Trainer (`id="voice_studio_cell_4_engines"`)

**Title:** `#@title 4. Single-Residency Model Manager, Pre-Clone Audio Hygiene, VoxCPM2 & Qwen3-TTS Adapters & LoRA Trainer`

#### 3.5.1 `SingleResidencyModelManager`
| Method / Attribute | Contract |
|---|---|
| `__init__(self, *, hw_info: dict, env_info: dict, hf_hub_cache: Path | str, heartbeat=None, voxcpm_loader=None, qwen_loader=None, cuda_empty_cache_fn=None)` | Tracks `self.max_resident_models = int(hw_info.get("max_resident_models", 1))` (`1` on T4/L4 `< 35 GiB`, `2` on A100/H100 `>= 35 GiB`), `self._loaded: OrderedDict[str, Any]` (`"voxcpm2"`, `"qwen3_tts_voice_design"`, `"qwen3_tts_base_1b7"`, `"qwen3_tts_base_0b6"`), and `self._active_key: str | None`. |
| `unload_all(self, *, reason: str = "") -> list[str]` | Pops all resident model adapters, drops strong references, calls `gc.collect()` and `torch.cuda.empty_cache()` (plus `torch.cuda.ipc_collect()` if available), updates heartbeat `active_engine=None`, returns unloaded keys. Called automatically before Audio Cleanup, before `VoxCPM2` LoRA Training, on CUDA OOM recovery, and on worker shutdown. |
| `acquire(self, engine_key: str) -> Any` | If `engine_key` already in `self._loaded`, marks MRU and returns it immediately (zero reload). Otherwise, while `len(self._loaded) >= self.max_resident_models`, evicts LRU model + `gc.collect()` + `torch.cuda.empty_cache()`, updates heartbeat `state="loading_model", active_engine=engine_key`, loads requested engine via loader, verifies post-load invariants (`model.denoiser is None` for VoxCPM2), caches and returns adapter. |
| `flush_cuda_memory(self, *, unload_models: bool = False) -> None` | Optionally unloads models (on OOM), runs `gc.collect()` + `torch.cuda.empty_cache()`, guaranteed `<= 5.0s` recovery back to `ready`. |

#### 3.5.2 Pre-Clone Audio Hygiene Pipeline (`§5.1`, Real Local `ffmpeg` Verifiable)
| Function | Input Contract | Output Contract & Guarantees |
|---|---|---|
| `detect_speech_bounds_pcm16(wav_path: Path | str, *, frame_ms: int = 10, silence_threshold_dbfs: float = -42.0) -> dict` | Local mono PCM16 WAV file | Pure-stdlib (`wave` + `struct` + `math`, zero extra deps!) frame-RMS detector measuring `sample_rate`, `channels`, `duration_sec`, `first_speech_sec`, `last_speech_sec`, `leading_silence_ms`, `trailing_silence_sec`, `peak_dbfs`, `rms_dbfs`. | Fails fast with `VoiceStudioJobError("SILENT_OR_EMPTY_AUDIO", ...)` if audio has no frames above noise floor. |
| `master_and_trim_audio_ffmpeg(input_path: Path | str, output_path: Path | str, *, target_sample_rate: int = 48000, target_lufs: float = -17.0, true_peak_dbfs: float = -1.5, highpass_hz: int = 80, lead_in_ms: int = 200, max_trailing_silence_sec: float = 0.35, ffmpeg_bin: str = "ffmpeg") -> dict` | Raw or pre-denoised audio file + validated §5.1 parameters (`target_sample_rate` in `{16000, 48000}`, `target_lufs` in `[-18.0, -16.0]`, `true_peak_dbfs <= -1.5`, `highpass_hz` in `[60, 120]`, `lead_in_ms` in `[150, 250]`, `0 < max_trailing_silence_sec < 0.50`) | Executes deterministic real `ffmpeg` pipeline:<br>1. **Pass 1:** `highpass=f=<highpass_hz>,loudnorm=I=<target_lufs>:TP=<true_peak_dbfs>:LRA=11:print_format=json` → parses measured loudness JSON.<br>2. **Pass 2:** `highpass=f=<highpass_hz>,loudnorm=...:linear=true` → writes normalized mono PCM16 intermediate WAV at `target_sample_rate`.<br>3. **Speech-Boundary Detection:** calls `detect_speech_bounds_pcm16(norm_wav)` → computes exact cut window:<br>   • Lead-in: keeps `lead_in_ms` (`150–250 ms`) before `first_speech_sec`; if `first_speech_sec < lead_in_ms/1000`, prepends exact digital silence via `ffmpeg` (`adelay` / `aevalsrc=0` concat) so lead-in lands cleanly inside `[150, 250] ms`.<br>   • Tail: trims trailing silence to `min(actual_tail, max_trailing_silence_sec * 0.75)` (strictly `< max_trailing_silence_sec < 0.50s`) with `15 ms` click-free `afade=t=out`.<br>4. **Pass 3 (Trim + Export):** writes canonical mono `pcm_s16le` WAV (`-ac 1 -ar <target_sample_rate> -c:a pcm_s16le`) to `output_path`.<br>5. **Post-Mastering Verification:** re-measures `output_path` via `ffmpeg loudnorm` measurement + `detect_speech_bounds_pcm16` + exact RIFF WAV duration; asserts `measured_trailing_silence_sec < 0.50`, `measured_true_peak_dbfs <= true_peak_dbfs + 0.25` (no clipping), `sample_rate == target_sample_rate`, `channels == 1`. Returns full telemetry dict (`duration_sec`, `sample_rate`, `channels`, `size_bytes`, `measured_lufs`, `measured_true_peak_dbfs`, `measured_lead_in_ms`, `measured_trailing_silence_sec`, `highpass_hz`, `cleanup_applied: True`). | 100% locally testable with real `ffmpeg`; never silently swallows `ffmpeg` non-zero exit codes (`AUDIO_HYGIENE_FFMPEG_FAILED`); fails fast on silent audio (`SILENT_OR_EMPTY_AUDIO`) or un-trimmed tail (`EXCESSIVE_TRAILING_SILENCE`). |
| `clean_uploaded_voice_recording(input_path: Path | str, output_path: Path | str, *, params: dict, work_dir: Path | str, model_manager=None, separator_fn=None, denoise_fn=None, resemble_fn=None, ffmpeg_bin: str = "ffmpeg") -> dict` | Raw downloaded upload + `voice_cleanup` params + injectable stage hooks for tests | 1. On `< 35 GiB` GPUs, calls `model_manager.unload_all(reason="audio_hygiene")` first.<br>2. **Stage 1 — Dereverb & Vocal Isolation (`python-audio-separator`):** runs Mel-Band Roformer vocal isolation + UVR-DeEcho-DeReverb (`separator_fn` default invokes `audio_separator.separator.Separator` loading Mel-Band Roformer + UVR-DeEcho-DeReverb checkpoints in `work_dir`).<br>3. **Stage 2 — Noise Suppression (`DeepFilterNet`):** runs `DeepFilterNet` (`df.enhance`) preserving vocal timbre; if `params.get("enable_resemble_enhance_denoise_only")` is `True`, runs opt-in `resemble-enhance --denoise_only` instead/after.<br>4. **Stage 3 — Deterministic `ffmpeg` Mastering:** calls `master_and_trim_audio_ffmpeg(...)` writing `output_path` while leaving `input_path` (and GCS `raw_upload.*`) 100% untouched.<br>5. Cleans up intermediate scratch files & flushes CUDA memory. Returns verified telemetry dict. | Fail-fast `VoiceStudioJobError("AUDIO_HYGIENE_DEREVERB_FAILED" | "AUDIO_HYGIENE_DENOISE_FAILED" | "AUDIO_HYGIENE_FFMPEG_FAILED", ...)` — never silently skips stages in production mode. |

#### 3.5.3 `VoxCPM2Adapter` (`openbmb/VoxCPM2` — §3.1–§3.4, EC-04..EC-06, EC-11, EC-12, EC-15)
| Function / Method | Input Contract | Output Contract & Invariants |
|---|---|---|
| `sanitize_voxcpm_control_nb(control: str | None) -> str` | Raw control string | Strips ASCII & full-width `()（）` and collapses whitespace (EC-06). |
| `format_voxcpm_wire_text_nb(mode: str, target_text: str, control: str | None) -> tuple[str, str]` | Mode + text + control | Enforces exact Modes 1/2/3 wire format (`f"({clean}){text}"` with zero space after `)`); fails fast `INVALID_VOXCPM_MODE_CONFLICT` if `mode == "ultimate_clone"` and `control` is non-empty (EC-05). |
| `chunk_dialogue_sentences_nb(text: str, max_sentences: int = 3) -> dict` | Dialogue text | Mirrors Part 1 `1–3` sentence boundary chunking + `< 1s` single-word warning (EC-12). |
| `stitch_audio_chunks_float32(chunks: list[np.ndarray], sample_rate: int, *, pause_ms: int = 120, fade_ms: int = 10, peak_ceiling_dbfs: float = -1.0) -> np.ndarray` | 1-D `float32` audio chunks | Concatenates chunks with `10 ms` cosine edge fades + `120 ms` clean inter-chunk silence; applies transparent peak ceiling ONLY if `max(abs(wav)) > 10**(-1.0/20)` (`0.89125`) guaranteeing `0` clipping & true peak `<= -1.0 dBFS` (§6). |
| `write_mono_wav_float32_to_pcm16(wav_1d: np.ndarray, sample_rate: int, dest_path: Path | str) -> dict` | 1-D mono float32 array + `sample_rate` (`48000` or `24000`) | Writes lossless mono `pcm_s16le` RIFF WAV, returns exact `{path, size_bytes, sample_rate, channels: 1, sample_count, duration_sec}` where `duration_sec = len(wav_1d) / sample_rate` (unrounded!). |
| `VoxCPM2Adapter.__init__(self, model, *, effective_optimize: bool)` | Loaded `VoxCPM` instance | **EC-04 Assertion:** Immediately checks `if getattr(model, "denoiser", None) is not None: raise VoiceStudioJobError("VOXCPM_DENOISER_FORBIDDEN", ...)`. Creates dedicated `self._lock = threading.Lock()` enforcing single-threaded sequential calls (EC-15 / `#97/#107/#125`). Tracks `self._active_lora_key = None`, `self._lora_enabled = False`, and `self._prompt_cache = {}`. |
| `VoxCPM2Adapter.load_and_verify_lora(self, local_lora_dir: Path | str, *, lora_key: str) -> dict` | Local directory containing `lora_weights.safetensors` + `lora_config.json` | Acquires `self._lock`. Calls `loaded, skipped = self.model.load_lora(str(local_lora_dir))`. **EC-11 Fail-Fast:** asserts `not skipped and len(loaded) > 0`, else disables LoRA and raises `VoiceStudioJobError("LORA_WEIGHT_MISMATCH", ...)`. Calls `self.model.set_lora_enabled(True)`. Updates `self._active_lora_key = lora_key`, `self._lora_enabled = True`, clears stale prompt cache. Returns `{"loaded_count": len(loaded), "skipped_count": 0}`. |
| `VoxCPM2Adapter.disable_lora(self) -> None` | None | Acquires `self._lock`; if `self._lora_enabled` (or `hasattr(self.model, "set_lora_enabled")`), calls `self.model.set_lora_enabled(False)` without reloading base weights! Sets `self._lora_enabled = False`. |
| `VoxCPM2Adapter.synthesize(self, *, params: dict, local_ref_wav: str | None, local_prompt_wav: str | None, local_lora_dir: str | None, lora_key: str | None, out_dir: Path, check_cancel_fn=None) -> list[dict]` | Validated `voxcpm2` job params + local staged refs/LoRA | 1. **Defensive re-validation:** rejects `load_denoiser=True`/`denoise=True`/`streaming=True` (`VOXCPM_DENOISER_FORBIDDEN`/`VOXCPM_STREAMING_UNSUPPORTED`), enforces EC-05 (`INVALID_VOXCPM_MODE_CONFLICT` if `control` + `prompt_wav`/`prompt_text`), enforces EC-06 (`normalize=False` whenever `control`/tags/phonemes active; strip `()（）`).<br>2. **LoRA Hot-Swap:** calls `load_and_verify_lora(...)` if `local_lora_dir` set, else `disable_lora()`.<br>3. **Per-Speaker Prompt Cache (§3.3 #6):** If `mode in ("ultimate_clone", "controllable_clone")` and `len(wire_chunks) * num_takes >= 2` and `tts_model.build_prompt_cache` supports the mode's kwargs (verified via `inspect.signature`), builds `prompt_cache` ONCE and synthesizes chunks via `tts_model.generate_with_prompt_cache(...)`; otherwise invokes `model.generate(text=wire_chunk, reference_wav_path=..., prompt_wav_path=..., prompt_text=..., cfg_value=..., inference_timesteps=..., min_len=..., max_len=..., normalize=False, denoise=False, retry_badcase=..., retry_badcase_max_times=..., retry_badcase_ratio_threshold=..., seed=take_seed)` strictly inside `self._lock`.<br>4. Loops `take_idx in range(num_takes)` with `take_seed = (base_seed + take_idx) % (2**31)`, checking `check_cancel_fn()` between takes/chunks, capturing `last_successful_seed`, stitching multi-chunk arrays, exporting `48,000 Hz` mono WAV (`take_00.wav`..). Returns list of take result dicts. |

#### 3.5.4 `Qwen3TTSAdapter` (`Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base}` & `0.6B-Base` — §4.1–§4.3, EC-07..EC-09, EC-13)
| Function / Method | Input Contract | Output Contract & Invariants |
|---|---|---|
| `normalize_qwen_ref_audio_input(ref_audio: Any) -> Any` | `(waveform, sr)` tuple, base64 string, data URI, or file path | **EC-08 / PR `#412`:** Converts any `(wav, sr)` tuple (including 2-D stereo `(2, N)` or `(N, 2)`) into contiguous **1-D mono `np.float32`** `(mono_1d, int(sr))`.<br>**EC-08 / PR `#413`:** Prefixes any raw base64 audio string with `data:audio/wav;base64,<b64>` (validating strict base64 decoding). Passes local file paths unchanged. |
| `save_qwen_voice_clone_prompt(prompt_items: list, dest_path: Path | str, *, model_id: str, model_size: str) -> Path` | `List[VoiceClonePromptItem]` + `model_size` (`"1b7"` \| `"0b6"`) | Detaches tensors to CPU and saves plain dict `{"schema_version": "1.0", "model_id": model_id, "model_size": model_size, "embedding_dim": 2048|1024, "items": [...]}` via `torch.save(...)` so reload works strictly with `weights_only=True`. |
| `load_qwen_voice_clone_prompt(pt_path: Path | str, *, expected_model_size: str, item_cls=None) -> list` | `.pt` path + active model size (`"1b7"` \| `"0b6"`) | Loads via `torch.load(str(pt_path), map_location="cpu", weights_only=True)`. **EC-09 Fail-Fast:** Checks `payload["model_size"] == expected_model_size` AND verifies `ref_spk_embedding.shape[-1] == (2048 if expected_model_size == "1b7" else 1024)` when shape available; mismatches raise `VoiceStudioJobError("QWEN_PROMPT_MODEL_MISMATCH", ...)`. Reconstructs **typed `List[VoiceClonePromptItem]`** (NEVER returns raw `dict`s!). |
| `Qwen3TTSAdapter.load_model(model_id: str, *, hw_info: dict, hf_hub_cache: Path | str, model_cls=None)` | Official Qwen3-TTS HF model ID | Resolves `dtype = torch.float16 if hw_info["qwen_dtype"] == "float16" else torch.bfloat16`. Calls `Qwen3TTSModel.from_pretrained(model_id, device_map="cuda:0", dtype=dtype, attn_implementation="sdpa")` — **ZERO `cache_dir=` kwarg (Issue `#389`)**! |
| `Qwen3TTSAdapter.synthesize_voice_design(self, *, params: dict, out_dir: Path, check_cancel_fn=None) -> list[dict]` | Validated `voice_design` params (`texts`, `languages`, `instruct`, `audition_count`/`num_takes`, `non_streaming_mode=True`, `max_new_tokens<=2048`) | **EC-13 Defensive Guard:** Rejects `ref_audio`/`voice_clone_prompt`, rejects empty / `> 500` char / celebrity `instruct` (`INVALID_VOICE_DESIGN_INSTRUCT`), validates exact 11-language enum (`INVALID_QWEN_LANGUAGE`), caps `max_new_tokens <= 2048`. Runs `audition_count` (`1..4`) takes via `model.generate_voice_design(text=..., language=..., instruct=..., non_streaming_mode=True, max_new_tokens=...)` (checking `check_cancel_fn()` between takes), exports `24,000 Hz` mono WAV (`take_00.wav`..), tags each take with `ref_text`, `language`, `sample_rate=24000`, `duration_sec`. |
| `Qwen3TTSAdapter.synthesize_base_clone(self, *, params: dict, hw_info: dict, local_ref_wav: str | None, local_prompt_pt: str | None, out_dir: Path, check_cancel_fn=None) -> dict` | Validated `voice_clone` params + local ref WAV / `.pt` | **Defensive Guards:**<br>• **EC-07:** Non-empty `instruct` or `control` → fail fast `QWEN_BASE_INSTRUCT_UNSUPPORTED`.<br>• **ICL Guard:** `x_vector_only_mode=False` without `ref_text` → fail fast `MISSING_REF_TEXT_FOR_ICL`.<br>• **T4 Batch Cap (`#410`):** On `hw_info["gpu_tier"] == "t4"` (`code2wav_max_batch == 4`), fail fast `QWEN_BATCH_SIZE_EXCEEDED` if explicit `batch_size > 4`, and sub-batch chunk execution at `<= hw_info["code2wav_max_batch"]`.<br>• **Prompt Reuse & Persistence:** If `local_prompt_pt` provided, loads via `load_qwen_voice_clone_prompt(..., expected_model_size=model_size)`. Else calls `normalize_qwen_ref_audio_input(...)` → `prompt_items = model.create_voice_clone_prompt(ref_audio=norm_ref, ref_text=ref_text, x_vector_only_mode=x_vec)` → persists CPU `.pt` to `out_dir / f"qwen_prompt_{model_size}.pt"` via `save_qwen_voice_clone_prompt(...)`.<br>• Calls `model.generate_voice_clone(text=sub_batch, language=sub_langs, voice_clone_prompt=prompt_items, max_new_tokens=max_new_tokens)` (strictly typed `List[VoiceClonePromptItem]`), stitches chunks cleanly if chunked, exports `24,000 Hz` mono WAV (`take_00.wav`), returns `{"takes": [...], "prompt_pt_path": Path | None, "prompt_model_size": model_size}`. |

#### 3.5.5 Official `VoxCPM2` LoRA Fine-Tuning Orchestrator (`§3.4`, EC-10, EC-11)
| Function | Input Contract | Output Contract & Invariants |
|---|---|---|
| `prepare_voxcpm2_lora_dataset_local(*, gcs, dataset: dict, config: dict, work_dir: Path, ffmpeg_bin: str = "ffmpeg") -> dict` | GCS client + validated `train_rows` / `val_rows` + `config` | 1. Checks `total_duration_sec >= 60.0` (`INSUFFICIENT_LORA_AUDIO`), `config["sample_rate"] == 16000` & `config["out_sample_rate"] == 48000` (`INVALID_LORA_SAMPLE_RATE`).<br>2. Downloads unique clip GCS objects to `work_dir/raw/`.<br>3. Converts/verifies EVERY clip to **`16,000 Hz` mono PCM16 WAV** with trailing silence strictly `< 0.50s` (`0.35s` cap via `master_and_trim_audio_ffmpeg` or `ffmpeg` resample + tail trim) into `work_dir/clips/`.<br>4. Rewrites `work_dir/train.jsonl` and `work_dir/val.jsonl` with absolute/relative local clip paths (preserving `text`, `duration`, `ref_audio`, `ref_duration`).<br>5. Renders `work_dir/lora_train.yaml` locking `sample_rate: 16000`, `out_sample_rate: 48000`, `pretrained_path: openbmb/VoxCPM2`, `train_manifest_path`, `val_manifest_path`, `save_path`, `batch_size`, `grad_accum_steps`, `max_batch_tokens`, `learning_rate`, `max_steps`, `save_interval`, `valid_interval`, `lambdas`, `lora: {enable_lm, enable_dit, enable_proj, r, alpha, dropout}`, `distribute: true`, `hf_model_id: openbmb/VoxCPM2`. Returns `{"train_jsonl", "val_jsonl", "yaml_path", "save_dir", "clip_count", "total_duration_sec"}`. |
| `run_voxcpm2_lora_training(*, gcs, job: dict, hw_info: dict, model_manager, work_dir: Path, ensure_lora_runtime_fn=..., train_runner_fn=None, check_cancel_fn=None, progress_cb=None, ffmpeg_bin: str = "ffmpeg") -> dict` | Full `voice_lora_train` job + hardware info + model manager | 1. **Fail-Fast Gates:** Rejects Qwen SFT (`QWEN_SFT_PROHIBITED`); checks `hw_info["allow_lora"]` & `gpu_vram_gib >= 21.0` (`INSUFFICIENT_VRAM_FOR_LORA`, EC-10); checks `sample_rate == 16000` (`INVALID_LORA_SAMPLE_RATE`) & `total_duration_sec >= 60.0` (`INSUFFICIENT_LORA_AUDIO`).<br>2. **Lazy Runtime Prep:** Calls `ensure_lora_runtime_fn()` (maintaining `transformers==4.57.3`).<br>3. **VRAM Clearing:** Calls `model_manager.unload_all(reason="voxcpm2_lora_train")` BEFORE launching training so full `>= 21 GiB` VRAM is available.<br>4. **Dataset Prep:** Calls `prepare_voxcpm2_lora_dataset_local(...)`.<br>5. **Training Execution:** Runs `[sys.executable, str(train_script), "--config_path", str(yaml_path)]` (or injectable `train_runner_fn`) streaming logs, tracking validation loss at `valid_interval` (`50–100` steps), selecting best validation checkpoint (`lora_weights.safetensors` + `lora_config.json`, falling back to `latest/`), polling `check_cancel_fn()` cooperatively (terminating subprocess cleanly on cancel/shutdown/superseded).<br>6. **Mandatory Hot-Swap Verification (EC-11):** Acquires `VoxCPM2Adapter` via `model_manager.acquire("voxcpm2")`, calls `adapter.load_and_verify_lora(best_ckpt_dir, lora_key=...)` asserting `skipped == []` & `len(loaded) > 0` (`LORA_WEIGHT_MISMATCH`), generates `48,000 Hz` verification preview WAV (`lora_preview.wav`), then calls `adapter.disable_lora()` (`set_lora_enabled(False)`) proving zero-reload base restoration!<br>7. Returns `{"best_ckpt_dir", "lora_weights_local", "lora_config_local", "preview_wav", "hot_swap_verified": True, "best_val_loss", "steps_completed", "target_voice_id"}`. |

---

### 3.6 Cell 5 — Live No-Tunnel GCS FIFO Worker Loop, Clip-Duration Gate, CUDA Recovery & Clean Unassign (`id="voice_studio_cell_5_worker"`)

**Title:** `#@title 5. Live No-Tunnel GCS FIFO Worker Loop, Clip-Duration Gate, CUDA Recovery & Clean Unassign`

| Function | Input Contract | Output Contract & Invariants |
|---|---|---|
| `measure_wav_duration_exact_nb(data_or_path: bytes | Path | str) -> dict` | WAV bytes or local WAV path | Pure-stdlib RIFF WAV parser computing **exact unrounded** `duration_sec = data_chunk_size / byte_rate`, `sample_rate`, `channels`, `bits_per_sample`, `sample_count`, `size_bytes`. (Matches `platodoom/voice_studio.py:measure_wav_duration_exact`.) |
| `enforce_minimax_clip_duration_gate(audio_duration_sec: float, *, target_clip_duration_sec: float | None, target_num_frames: int | None = None) -> dict | None` | Measured exact WAV duration + optional MiniMax-H3 clip target (`5.0/124f`, `10.0/243f`, `15.0/362f`) | Returns `None` when both targets are `None`. Otherwise checks `audio_duration_sec <= round(target_clip_duration_sec - 0.15, 6)` at full precision. **EC-14 Fail-Fast:** if exceeded, raises `VoiceStudioJobError("DIALOGUE_EXCEEDS_CLIP_DURATION", ...)` with `details={audio_duration_sec, target_clip_duration_sec, target_num_frames, max_allowed_sec, excess_sec, recommended_clip_duration_sec, recommended_num_frames}` — **NEVER truncates audio!** |
| `execute_single_voice_studio_job(gcs, *, job: dict, hw_info: dict, model_manager, session_id: str, session_started_epoch: float, heartbeat=None, work_dir: Path, cache_dir: Path, cleanup_fn=None, lora_train_fn=None) -> tuple[str, bool, str | None, str | None]` | Claimed `job.json` doc + worker context | Returns `(outcome, should_exit, exit_reason, fatal_err)` where `outcome` ∈ `("completed", "cancelled", "failed")`:<br>1. Rejects any Qwen SFT job (`QWEN_SFT_PROHIBITED`).<br>2. Maps `job_type` → live heartbeat state: `voice_design` / `voice_synthesize` → `"synthesizing"`, `voice_cleanup` → `"cleaning_audio"`, `voice_lora_train` → `"training_lora"`.<br>3. Downloads required GCS inputs (`reference_wav_path`, `prompt_wav_path`, `ref_audio_gcs_path`, `voice_clone_prompt_gcs_path`, `lora_gcs_prefix/*`, `source_gcs_path`) into per-job scratch (`work_dir/<job_id>/`).<br>4. Dispatches:<br>   • `voice_design` (`voxcpm2` or `qwen3_tts`)<br>   • `voice_synthesize` (`voxcpm2` controllable/ultimate clone or `qwen3_tts` base clone)<br>   • `voice_cleanup` (`clean_uploaded_voice_recording`)<br>   • `voice_lora_train` (`run_voxcpm2_lora_training`)<br>5. Runs `enforce_minimax_clip_duration_gate(...)` on every synthesized dialogue take BEFORE committing `completed`!<br>6. **Topological Commit Order:**<br>   a. Upload all output files (`take_XX.wav`, `cleaned.wav`, `qwen_prompt_<size>.pt`, `lora/{lora_weights.safetensors,lora_config.json}`, `lora_preview.wav`) strictly under `voice_studio/jobs/<job_id>/outputs/...` FIRST (and for `voice_lora_train` with `target_voice_id`, also upload `refs/voices/<target_voice_id>/lora/*` & OCC-CAS update `refs/voices/<target_voice_id>/voice_meta.json` if it exists).<br>   b. Commit terminal `voice_studio/jobs/<job_id>/job.json` (`status="completed"`, `outputs`, `timings`, `finished_at`) via OCC CAS SECOND.<br>   c. Delete `voice_studio/inbox/<job_id>.json` LAST.<br>7. **Non-Fatal Error & CUDA OOM Recovery (§6):** Catches `VoiceStudioJobError`, `torch.cuda.OutOfMemoryError` (mapped to `CUDA_OOM`), and unexpected per-job exceptions → calls `model_manager.flush_cuda_memory(unload_models=is_oom)` within `<= 5.0s` → commits `job.json` (`status="failed"`, `error={code, message, details}`) → deletes `inbox/<job_id>.json` → returns `("failed", False, None, None)` so the warm Colab session stays alive and returns immediately to `ready`!<br>8. **Cooperative Cancellation / Shutdown / Superseded:** Checks `job["cancel_requested"]`, `check_shutdown_requested(...)`, and `heartbeat.superseded_event` between takes/chunks/steps; on cancel commits `status="cancelled"` + deletes inbox; on shutdown/superseded sets `should_exit=True, exit_reason=...`.<br>9. `finally:` deletes `work_dir/<job_id>/` scratch cleanly so NVMe never fills up. |
| `run_voice_studio_worker_loop(gcs, *, hw_info: dict, model_manager, session_id: str, worker_token: str, session_started_epoch: float, idle_timeout_sec: float, soft_limit_sec: float, heartbeat=None, poll_interval_sec: float = 1.5, work_dir=None, cache_dir=None, invoke_unassign: bool = True, unassign_fn=None, cleanup_fn=None, lora_train_fn=None, max_iterations: int | None = None, flush_sleep_sec: float = 0.5) -> dict` | Live worker runtime context + injectable hooks for E2E loopback tests | Main FIFO loop:<br>1. Checks `max_iterations`, `heartbeat.superseded_event` (`stop_reason="superseded"`), `check_shutdown_requested` (`"user_shutdown"`), `soft_limit_sec` (`"soft_limit"`), `idle_timeout_sec` (`"idle_timeout"`).<br>2. Sets heartbeat `state="ready"`, `active_job_id=None`, `idle_remaining_sec`.<br>3. Lists `voice_studio/inbox/*.json` in ascending lexicographical FIFO order (monotonic `voc_YYYYMMDD_HHMMSS_<subsec><rand>`).<br>4. Reconciles any `running` job whose `claimed_by_session_id` belongs to a stale/dead session (`WORKER_LOST`) and deletes stale inbox pointers for already-terminal jobs.<br>5. Claims earliest `queued` job via OCC CAS (`queued` → `running`, honoring pre-claim `cancel_requested` → `cancelled`).<br>6. Invokes `execute_single_voice_studio_job(...)`, increments `jobs_completed` / `jobs_failed`, refreshes `last_activity_mono`, resets heartbeat to `state="ready"`.<br>7. **`finally:` Guaranteed Teardown:** calls `model_manager.unload_all(reason=stop_reason)`, sets heartbeat `state="shutting_down"` (unless `stop_reason == "superseded"`), stops `heartbeat`, calls `emit_voice_studio_receipt_and_unassign(..., invoke_unassign=invoke_unassign, unassign_fn=unassign_fn)`, and returns the receipt dict. |

---

## 4. Upstream Edge-Case & Contract Defense Matrix (EC-01 .. EC-15)

| ID | Failure Mode / Upstream Trap | Enforced In | Deterministic Fail-Fast Code / Behavior |
|---|---|---|---|
| **EC-01** | PyTorch `>= 2.16` removes `@torch.jit.script` (`VoxCPM #496`) | Cell 2 `check_python_and_torch_bounds` + `verify_voice_studio_environment` | Checked **BEFORE** `import voxcpm` → `EnvironmentGateError("UNSUPPORTED_TORCH_VERSION")` |
| **EC-02** | `transformers` drifted off `4.57.3` (`Qwen3-TTS #237`) | Cell 2 pip constraints file + `verify_voice_studio_environment` | `EnvironmentGateError("TRANSFORMERS_VERSION_CONFLICT")` |
| **EC-03** | Stale PyPI `voxcpm==2.0.3` missing `seed` (`#351`) | Cell 2 `--no-deps @300e4260` + `inspect.signature(VoxCPM.generate)` | `EnvironmentGateError("OUTDATED_VOXCPM_BUILD")` |
| **EC-04** | `VoxCPM2` initialized with `load_denoiser=True` (ModelScope pull) | Cell 4 `VoxCPM2Adapter.__init__` + `synthesize` | Hardcoded `load_denoiser=False`, asserts `model.denoiser is None` → `VOXCPM_DENOISER_FORBIDDEN` |
| **EC-05** | `(control)` combined with `prompt_wav_path`/`prompt_text` (`#360/#465`) | Cell 4 `format_voxcpm_wire_text_nb` + `VoxCPM2Adapter.synthesize` | `VoiceStudioJobError("INVALID_VOXCPM_MODE_CONFLICT")` |
| **EC-06** | Nested `()（）` in `control`, or `normalize=True` with `(control)`/tags | Cell 4 `sanitize_voxcpm_control_nb` + `VoxCPM2Adapter.synthesize` | Strips `()（）`, collapses spaces; rejects `normalize=True` (`VOXCPM_NORMALIZE_UNSAFE`) |
| **EC-07** | `instruct`/`control` passed to `Qwen3-TTS-1.7B-Base` (`#25`) | Cell 4 `Qwen3TTSAdapter.synthesize_base_clone` | `VoiceStudioJobError("QWEN_BASE_INSTRUCT_UNSUPPORTED")` |
| **EC-08** | Stereo `(wav, sr)` tuple (`#412`) or raw base64 (`#413`) | Cell 4 `normalize_qwen_ref_audio_input` | Downmixes to 1-D mono `float32`; prefixes `data:audio/wav;base64,` |
| **EC-09** | `.pt` prompt loaded as raw `dict` or across `0b6`/`1b7` sizes | Cell 4 `load_qwen_voice_clone_prompt` | Reconstructs typed `List[VoiceClonePromptItem]`, verifies `model_size` & embedding dim → `QWEN_PROMPT_MODEL_MISMATCH` |
| **EC-10** | LoRA on T4 (`< 21 GiB`), `sample_rate=48000`, tail `>= 0.5s`, or `< 60s` | Cell 1/4 `evaluate_voice_studio_hardware_gates`, `run_voxcpm2_lora_training`, `prepare_voxcpm2_lora_dataset_local` | `INSUFFICIENT_VRAM_FOR_LORA`, `INVALID_LORA_SAMPLE_RATE`, `INSUFFICIENT_LORA_AUDIO`, auto-trim `< 0.50s` tail |
| **EC-11** | LoRA `load_lora()` returns non-empty `skipped` keys | Cell 4 `VoxCPM2Adapter.load_and_verify_lora` | Asserts `skipped == [] and len(loaded) > 0` → `LORA_WEIGHT_MISMATCH` |
| **EC-12** | Long scripts (`> 3` sentences) or isolated `< 1s` word (`#234/#357/#372`) | Cell 4 `chunk_dialogue_sentences_nb` + `stitch_audio_chunks_float32` | Auto-chunks `1–3` sentences + cosine-faded stitch; attaches short-utterance warning |
| **EC-13** | Qwen VoiceDesign `> 500` char `instruct`, celebrity, empty, bad language | Cell 4 `Qwen3TTSAdapter.synthesize_voice_design` | `INVALID_VOICE_DESIGN_INSTRUCT` / `MISSING_VOICE_DESIGN_INSTRUCT` / `INVALID_QWEN_LANGUAGE` |
| **EC-14** | Synthesized dialogue exceeds `target_clip_duration_sec - 0.15s` | Cell 5 `measure_wav_duration_exact_nb` + `enforce_minimax_clip_duration_gate` | `DIALOGUE_EXCEEDS_CLIP_DURATION` with exact measured duration & next tier recommendation |
| **EC-15** | Missing `gcc` (`#419`) or multithreaded CUDA Graph crash (`#97/#209`) | Cell 2 `probe_gcc_availability` + Cell 4 `self._lock` + Cell 5 OOM recovery | Deterministic `effective_voxcpm_optimize = False` fallback + visible log; single-threaded lock; `<= 5s` CUDA recovery |
| **SFT Block** | Any `Qwen3-TTS` SFT / `sft_12hz` request | Cell 4/5 `run_voxcpm2_lora_training` + `execute_single_voice_studio_job` | Unconditional `QWEN_SFT_PROHIBITED` |

---

## 5. Dependency Graph & Execution DAG

### 5.1 Colab Notebook Runtime Execution DAG (Sequential Gates vs Parallel Threads)

```mermaid
flowchart LR
    subgraph SequentialBoot["Sequential Fail-Fast Boot Pipeline"]
        S1["Cell 1: Parse 7 @params +\nExport PYTORCH_CUDA_ALLOC_CONF +\nInit HeadlessGCSColabClient"]
        S2["Cell 1: Hardware Gate\n(VRAM >= 14.5, NVMe >= 25,\nLoRA VRAM >= 21 if enabled)"]
        S3["Cell 1: OCC CAS Claim\nvoice_studio/session/active.json"]
        S4["Cell 2: Zero-Conflict Install\n(APT -> qwen-tts==0.1.1 ->\nconstraints -> --no-deps VoxCPM@300e4260 ->\nruntime/hygiene/[lora])"]
        S5["Cell 2: Post-Install Gate\n(tf==4.57.3, acc==1.12.0,\ntorch<2.16, VoxCPM seed, gcc probe)"]
        S6["Cell 3: Export HF_HOME/HF_HUB_CACHE +\nStage VoxCPM2 & Qwen3-VoiceDesign"]
        S7["Cell 4: Instantiate\nSingleResidencyModelManager +\nAdapters & Pipelines"]
        S8["Cell 5: Enter FIFO Worker Loop\n(Single-Threaded GPU Execution)"]
        S9["Cell 5 Finally: Unload Models ->\nStop Heartbeat -> Flush Receipt ->\nruntime.unassign()"]

        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9
    end

    subgraph ParallelBG["Concurrent Background Thread (Started After S3)"]
        HB["SessionHeartbeatThread\n(5.0s OCC CAS Lease Beat &\nSuperseded Fence Detection)"]
    end

    S3 -.->|"start()"| HB
    HB -.->|"superseded_event / state updates"| S8
    S9 -.->|"stop() before receipt"| HB
```

**Explicit Sequential vs Parallel Rules Inside the Colab Runtime:**
- **Strictly Sequential:**
  1. `PYTORCH_CUDA_ALLOC_CONF` export BEFORE `import torch`.
  2. Hardware gate BEFORE dependency install & weight downloads (zero wasted compute on CPU/low-NVMe VMs).
  3. `qwen-tts==0.1.1` install BEFORE `OpenBMB/VoxCPM@300e4260 --no-deps` install BEFORE `verify_voice_studio_environment()`.
  4. `HF_HOME` / `HF_HUB_CACHE` export BEFORE `snapshot_download()` / `from_pretrained()`.
  5. All GPU inference (`VoxCPM2`, `Qwen3-TTS`), neural audio cleanup, and `VoxCPM2` LoRA training execute **strictly sequentially** (single-threaded `_voxcpm_lock`, single-model residency on `< 35 GiB` GPUs).
  6. Per-job GCS commit order: **Upload Outputs → Commit `job.json` → Delete `inbox/<job_id>.json`** (and for LoRA with `target_voice_id`: Upload `refs/voices/<id>/lora/*` → OCC-CAS `voice_meta.json`).
  7. Teardown order: **Unload Models → Stop Heartbeat → Write Terminal `active.json` (if not superseded) → Print & Flush `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` → Sleep `0.5s` → `runtime.unassign()`**.
- **Parallel Execution Paths:**
  1. `SessionHeartbeatThread` runs concurrently in the background on a `5.0s` cadence alongside Cells 2–5, fenced by `(session_id, worker_token)`.
  2. Within `prepare_voxcpm2_lora_dataset_local`, downloading distinct raw GCS clips can be parallelized across a bounded pool (`<= 4` workers) BEFORE sequential local ffmpeg `16 kHz` tail-trimming and single-process GPU training.

---

### 5.2 Stage 3 Implementation & Verification Execution DAG (For `architecture-implementer`)

```mermaid
flowchart TD
    T1["Step 1 [Sequential]: Author\nnotebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb\n(Cell 0 Markdown + Cells 1..5 Code,\nnbformat 4.5, zero outputs, zero secrets)"]

    T2A["Step 2A [Parallel]: Register Notebook\nin platodoom/bundle.py (181->182),\nbin/platodoom.mjs (181->182),\npackage.json files (7->8)"]
    T2B["Step 2B [Parallel]: Update 7 Existing\nManifest-Count Tests (181->182 +\nPart 1 assertNotIn->assertIn)"]
    T2C["Step 2C [Parallel]: Author Comprehensive\ntests/test_fs041_part2_colab_voice_notebook.py\n(AST/Secret/Stamping + Cells 1..5 +\nReal Local ffmpeg Test + Loopback GCS E2E)"]

    T3["Step 3 [Sequential Verification Gate]:\nExecute Full Verification Suite:\n1. test_fs041_part2_colab_voice_notebook.py\n2. test_fs041_part1_voice_studio_contracts_and_store.py\n3. test_colab_drive_notebook_sync.py\n4. All 6 updated manifest-parity test files\n5. git status & scope cleanliness audit"]

    T1 --> T2A
    T1 --> T2B
    T1 --> T2C
    T2A --> T3
    T2B --> T3
    T2C --> T3
```

---

## 6. Verification Plan & Measurable `{correct required outputs}` for Part 2 (`tests/test_fs041_part2_colab_voice_notebook.py`)

`architecture-implementer` MUST verify every single assertion below against live execution (local Python `ast`, real `ffmpeg 9.0.1` binary, real `VoiceStudioGCSStore` + loopback HTTP GCS server, real `films_colab` stamping & receipt parser):

1. **Group 1 — Structural, AST, Secret & Forbidden-Pattern Audit + Live Part 1 Stamping:**
   - Parse `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`: `nbformat == 4`, `nbformat_minor == 5`, `cells` types `["markdown", "code", "code", "code", "code", "code"]`, `metadata.accelerator == "GPU"`, `metadata.colab.gpuType == "L4"`, zero committed outputs (`outputs == []`).
   - `ast.parse()` succeeds on all 5 code cells.
   - `films_colab._assert_notebook_has_no_hardcoded_secrets(nb, "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")` passes.
   - Forbidden-pattern scan confirms ZERO occurrences of: plain `pip install voxcpm` (without `--no-deps`), `load_denoiser=True`, `sft_12hz`, `cache_dir=` passed to `Qwen3TTSModel`, `flash-attn` build/install, `torchcodec`, `wetext`, `kaldifst`, `ngrok`, `cloudflared`, `modelscope` downloads.
   - Live round-trip through `films_colab.build_configured_voice_studio_notebook_dict(...)` and `films_colab.stage_voice_studio_colab_notebook(...)` stamps all 7 `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`, `VOXCPM_OPTIMIZE`) cleanly without mutating the tracked `.ipynb` on disk.
2. **Group 2 — Cell 1 Hardware Tiers, Session Fencing & `active.json` Schema:**
   - `cuda_available=False` or `vram=12.0` → `HardwareGateError("INSUFFICIENT_GPU_VRAM")` + `record_hardware_gate_failure` writes `state="error"`, `gpu_vram_gib=12.0`.
   - `nvme_free_gib=20.0` → `HardwareGateError("INSUFFICIENT_NVME_SPACE")`.
   - T4 (`15.0 GiB`): inference allowed (`gpu_tier="t4"`, `qwen_dtype="float16"`, `code2wav_max_batch=4`, `allow_lora=False`, `max_resident_models=1`); `enable_lora_training=True` → `HardwareGateError("INSUFFICIENT_VRAM_FOR_LORA")`.
   - L4 (`22.5 GiB`): `gpu_tier="l4"`, `qwen_dtype="bfloat16"`, `allow_lora=True`, `max_resident_models=1`.
   - A100 (`40.0 GiB`): `gpu_tier="a100_h100"`, `allow_lora=True`, `max_resident_models=2`.
   - `claim_voice_studio_session` + `SessionHeartbeatThread` round-trips with real `VoiceStudioGCSStore.get_session_status()` (`is_live=True`, exact `gpu_vram_gib`, `gpu_tier`, `LIVE_VOICE_SESSION_STATES`) and detects superseding session cleanly without overwriting newer lease.
3. **Group 3 — Cell 2 Zero-Conflict Coexistence & Post-Install Gate:**
   - `build_voice_studio_install_commands(...)` installs `qwen-tts==0.1.1` BEFORE `--no-deps git+https://github.com/OpenBMB/VoxCPM.git@300e4260`, passes `-c constraints` to minimal/hygiene/LoRA steps, and omits LoRA deps when `enable_lora_training=False`.
   - `verify_voice_studio_environment(...)`:
     - `torch="2.16.0"` → `UNSUPPORTED_TORCH_VERSION` (EC-01)
     - `transformers="5.0.0"` → `TRANSFORMERS_VERSION_CONFLICT` (EC-02)
     - `accelerate="1.11.0"` → `ACCELERATE_VERSION_CONFLICT`
     - `VoxCPM.generate` missing `seed` → `OUTDATED_VOXCPM_BUILD` (EC-03)
     - `has_gcc=False` + `voxcpm_optimize_requested=True` → `effective_voxcpm_optimize == False` with explicit warning (EC-15).
4. **Group 4 — Cell 3 Deterministic NVMe `HF_HOME` / `HF_HUB_CACHE` Staging:**
   - Sets `HF_HOME` and `HF_HUB_CACHE`, stages `openbmb/VoxCPM2` + `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` eagerly, skips re-download on warm cache hit, rejects ModelScope/unlisted repos, and verifies zero `cache_dir=` kwarg passed into `Qwen3TTSModel.from_pretrained`.
5. **Group 5 — Cell 4 Single-Residency Switching, `VoxCPM2`, `Qwen3-TTS`, Real Local `ffmpeg` Audio Hygiene & LoRA Trainer:**
   - `SingleResidencyModelManager` on L4 (`max_resident_models=1`) deterministically unloads `qwen3_tts_voice_design` + calls `gc.collect()` + `cuda_empty_cache_fn()` before loading `voxcpm2`.
   - `VoxCPM2Adapter`: enforces `load_denoiser=False` & `model.denoiser is None` (EC-04), tests all 3 modes (Voice Design, Controllable Cloning, Ultimate Cloning), EC-05 `INVALID_VOXCPM_MODE_CONFLICT`, EC-06 parenthesis stripping & `normalize=False`, prompt cache reuse (`build_prompt_cache` + `generate_with_prompt_cache`), multi-chunk stitching, `last_successful_seed`, and LoRA hot-swap (`skipped == []` succeeds + `set_lora_enabled(False)` base revert; non-empty `skipped` fails fast `LORA_WEIGHT_MISMATCH`, EC-11).
   - `Qwen3TTSAdapter`: `1.7B-VoiceDesign` multi-take audition + EC-13 (`> 500` chars / celebrity / bad language); `1.7B-Base` ICL cloning + EC-07 `QWEN_BASE_INSTRUCT_UNSUPPORTED` + EC-08 stereo `(2, N)` / `(N, 2)` float32 mono downmix & `data:audio/wav;base64,` prefix + EC-09 `.pt` save/load as typed `List[VoiceClonePromptItem]` & `0b6`↔`1b7` `QWEN_PROMPT_MODEL_MISMATCH` + T4 `batch_size > 4` `QWEN_BATCH_SIZE_EXCEEDED` + `QWEN_SFT_PROHIBITED`.
   - **Real Local `ffmpeg` Audio Hygiene Verification:** Synthesize a real noisy WAV containing `40 Hz` rumble + speech-band `440 Hz`/`880 Hz` tone with `1.2s` leading silence and `1.5s` trailing silence → execute `master_and_trim_audio_ffmpeg(...)` using the live local `ffmpeg` binary → objectively verify:
     - `40 Hz` rumble attenuated by `80 Hz` highpass (RMS energy ratio verified)
     - Loudness normalized near `-17.0 LUFS` (`[-19.5, -14.5] LUFS`) and true peak `<= -1.2 dBFS` (zero clipping)
     - Output is mono `pcm_s16le` at `48,000 Hz` (and `16,000 Hz` LoRA mode)
     - Measured lead-in strictly within **`150–250 ms`**
     - Measured trailing silence strictly **`< 0.50s`**.
   - `run_voxcpm2_lora_training`: verifies T4 `INSUFFICIENT_VRAM_FOR_LORA`, `< 60s` `INSUFFICIENT_LORA_AUDIO`, `sample_rate=48000` `INVALID_LORA_SAMPLE_RATE`, full local `16 kHz` dataset prep + locked YAML (`sample_rate: 16000`, `out_sample_rate: 48000`) + `unload_all()` prior to train + GCS upload + hot-swap verify (`skipped == []` + `set_lora_enabled(False)`).
6. **Group 6 — Cell 5 Real Loopback HTTP GCS Worker E2E Paired with Real `VoiceStudioGCSStore`:**
   - Full lifecycle through real `VoiceStudioGCSStore.create_job()` → `run_voice_studio_worker_loop(...)`:
     - `voice_design` (`qwen3_tts`) → `VoiceStudioGCSStore.lock_voice_from_job()` promotes `master_ref.wav` + `voice_meta.json` cleanly into `refs/voices/<voice_id>/`!
     - `voice_synthesize` (`voxcpm2` Ultimate Clone) using locked `voice_id` → completes with `48,000 Hz` output!
     - `voice_synthesize` with `target_clip_duration_sec=5.0` producing a `4.90s` WAV → fails fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` (EC-14) WITHOUT truncating audio!
     - `voice_cleanup` → completes with `cleaned.wav` + telemetry!
     - `voice_lora_train` → uploads `lora_weights.safetensors` & `lora_config.json` + updates `voice_meta.json` `has_lora=True` + verifies hot-swap!
     - Single-job CUDA OOM / error recovery: failing job marks `status="failed"`, deletes inbox pointer, flushes CUDA memory, returns worker to `ready`, and the immediately following queued job succeeds!
     - Pre-claim & mid-job cancellation (`cancel_job()`), remote shutdown (`request_shutdown()`), idle timeout, soft limit, and superseded session exit all emit `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<json>` parsed cleanly by `films_colab.parse_voice_studio_receipt_from_output()` and invoke `unassign_fn()`!
7. **Group 7 — Lockstep 182-Entry Bundle Manifest Parity & Regression Suite:**
   - `len(plato_bundle.RUNTIME_BUNDLE_MANIFEST) == 182`, exact byte-for-byte match with `bin/platodoom.mjs`, `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` present in `RUNTIME_BUNDLE_MANIFEST` AND `package.json` `"files"`, all 182 files exist on disk, `compute_bundle_digest()` valid.
   - All existing suites pass green: `tests/test_fs041_part1_voice_studio_contracts_and_store.py`, `tests/test_colab_drive_notebook_sync.py`, and all 6 updated manifest-count test files.

