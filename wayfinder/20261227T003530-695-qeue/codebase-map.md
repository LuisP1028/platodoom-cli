# Codebase & Dataflow Map — FS-041 Part 2 of 3 (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`)

**Run ID:** `20261227T003530-695-qeue`  
**Branch:** `agent/codebase-mapper-20261227T003530-695-qeue`  
**Base Commit:** `a14127f` (built on merged FS-041 Part 1 commit `b611be5` / `2a7c013`)  
**Target Scope (Blackboard Scope Override `seq=#1`):** Tracked Google Colab GPU Dual-Engine Worker Notebook `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`functional_specification_041.md` §1.2, §2, §3.1–§3.4, §4.1–§4.3, §5.1, §6, EC-01..EC-15, §8 #1–#4 ONLY) + lockstep 181→182 bundle/packaging registration and manifest-parity test updates.  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Strict Part 1 / Part 2 / Part 3 Scope Boundaries

| Boundary | Files | Status in FS-041 Part 2 |
|---|---|---|
| **Part 1 (Merged — DO NOT RE-ARCHITECT)** | `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py` | **Read-only contracts.** All domain validators, `VoiceStudioGCSStore`, structured `refs/voices/<voice_id>/` support, wipe protection, 6+1 `@param` notebook stamping, receipt parsing, and isolated `films_voice_studio` Selenium Auto-Run are already merged and tested (`tests/test_fs041_part1_voice_studio_contracts_and_store.py`). |
| **Part 2 (IN SCOPE — Primary Deliverable + Lockstep Packaging)** | **NEW:** `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `tests/test_fs041_part2_voice_studio_notebook_worker.py`<br>**EDIT:** `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, and the 7 existing manifest-count test files (`181` → `182`) | Build the complete tracked dual-engine Colab GPU worker notebook, register it in `RUNTIME_BUNDLE_MANIFEST` (`182` entries) & `package.json` `"files"`, update the 7 manifest-count tests (and Part 1's `assertNotIn` → `assertIn`), and verify all cells via AST/secret audit + loopback GCS execution tests. |
| **Part 3 (DEFERRED — DO NOT EDIT)** | `platodoom/films.py` | Deferred to `scan-plan-implement-fs041-part3.mts` (API routes & Studio UI). |
| **Out of Scope (READ-ONLY / SKIP)** | `notebooks/Qwen_Image_2_1_Studio.ipynb` (read-only reference ONLY), `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/` | **Zero edits.** |

---

## 2. Current Project Shape & Entry Points

### 2.1 Active Voice Studio & Packaging Footprint
```text
platodoom-cli/
├── functional_specification_041.md                 # Authoritative FS-041 pure requirements spec (311 lines)
├── LANGUAGE.md                                     # Authoritative domain vocabulary & evaluation parameters
├── docs/voxcpm2_and_qwen3_tts_official_contracts_research.md  # Primary-source upstream API & bug audit (189 lines)
├── platodoom/
│   ├── voice_studio.py                             # [Part 1, 4356 lines] Contracts, validators, VoiceStudioGCSStore
│   ├── films_colab.py                              # [Part 1, L5315–L6515] Voice Studio staging, stamping, receipt parser, Auto-Run
│   ├── channels.py                                 # [Part 1, L9855–L10090] Flat + structured refs/voices/ listing & ref validation
│   ├── gcs_storage.py                              # [Part 1, L61, L3846, L3858] voice_studio/ canonical prefix & wipe protection
│   └── bundle.py                                   # [EDIT: L28–L209] RUNTIME_BUNDLE_MANIFEST (currently 181 entries -> 182)
├── bin/platodoom.mjs                               # [EDIT: L15–L197] Lockstep JS RUNTIME_BUNDLE_MANIFEST (currently 181 -> 182)
├── package.json                                    # [EDIT: L16–L36] npm "files" explicit notebook list (7 -> 8 notebooks)
├── notebooks/
│   ├── Qwen_Image_2_1_Studio.ipynb                 # [Read-Only Reference] Proven 5-cell no-tunnel GCS Colab worker pattern
│   ├── Voice_Studio_VoxCPM2_Qwen3TTS.ipynb         # [MISSING — PRIMARY PART 2 DELIVERABLE]
│   └── (6 other untouched notebooks)
└── tests/
    ├── test_fs041_part1_voice_studio_contracts_and_store.py  # [EDIT L1595/L1597: 181->182 & assertNotIn->assertIn]
    ├── test_fs040_part1_comfyui_worker_and_store.py          # [Read-Only Reference] Notebook cell exec & loopback GCS test pattern
    ├── test_fs015_local_control_plane.py                     # [EDIT L130: 181->182]
    ├── test_fs026_part1_afk_foundation.py                    # [EDIT L1432: 181->182]
    ├── test_fs026_part2_afk_factory_e2e.py                   # [EDIT L704: 181->182]
    ├── test_fs032_part1_manual_colab_launch.py               # [EDIT L440: 181->182]
    ├── test_fs032_part2_engine_native_sizing.py              # [EDIT L310: 181->182]
    ├── test_fs037_part1_image_studio_engine.py               # [EDIT L1562: 181->182]
    └── test_fs041_part2_voice_studio_notebook_worker.py      # [NEW — Part 2 notebook verification suite]
```

### 2.2 Staging & Execution Entry Points (`platodoom/films_colab.py` & `platodoom/voice_studio.py`)
1. `VoiceStudioGCSStore.boot_session(...)` (`platodoom/voice_studio.py:3350–3377`) delegates directly to `films_colab.launch_voice_studio_on_colab(...)` (`platodoom/films_colab.py:6304–6515`).
2. `stage_voice_studio_colab_notebook(...)` (`platodoom/films_colab.py:5624–5758`) calls `build_configured_voice_studio_notebook_dict(...)` (`platodoom/films_colab.py:5428–5568`), which loads tracked `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` via `_resolve_notebook_template_path(...)`, stamps `@param` fields in memory without mutating disk, runs `_assert_notebook_has_no_hardcoded_secrets(...)`, writes local `0o600` copy under `<PLATODOOM_HOME>/staged_notebooks/voice_studio/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, uploads to GCS `voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, and optionally syncs to Drive (`open_tab`) or launches isolated Selenium profile `films_voice_studio` (`autorun`).
3. `_run_selenium_colab_voice_studio_worker(...)` (`platodoom/films_colab.py:5815–6301`) hydrates `code_cell_count >= 2`, triggers `Run All`, polls DOM, and performs **receipt-first unassign detection** via `parse_voice_studio_receipt_from_output(combined_out)` BEFORE checking `dialogErrors` so `google.colab.runtime.unassign()` transitions cleanly to `state="offline"`, `error=None`, `ok=True`.

---

## 3. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage Contract

### 3.1 Control-Plane & Storage Topology (`gs://<bucket>/`)
```text
gs://<bucket>/
├── voice_studio/
│   ├── session/
│   │   ├── active.json                         # OCC CAS session lease & 5s heartbeat telemetry (stale > 45.0s)
│   │   └── control.json                        # Atomic remote shutdown signal {"session_id", "action": "shutdown", "requested_at"}
│   ├── launchers/
│   │   └── Voice_Studio_VoxCPM2_Qwen3TTS.ipynb # Stamped launcher snapshot written by films_colab.py
│   ├── uploads/<upload_id>/<clean_file>        # Raw user audio uploads (clone_ref, lora_clip, long_raw_for_slicing)
│   ├── inbox/<job_id>.json                     # FIFO pointer written SECOND (after job.json), deleted LAST after terminal job commit
│   └── jobs/<job_id>/
│       ├── job.json                            # Full validated job spec + live progress + outputs[] + timings + error
│       └── outputs/                            # Worker-uploaded audio/prompt/LoRA outputs (MUST reside under this prefix!)
│           ├── take_00.wav .. take_03.wav      # VoiceDesign / synthesis WAV outputs (48 kHz VoxCPM2 or 24 kHz Qwen3-TTS)
│           ├── cleaned.wav                     # Audio hygiene output (48 kHz or 16 kHz mono PCM WAV)
│           ├── qwen_prompt_1b7.pt              # Optional serialized List[VoiceClonePromptItem] (CPU, weights_only=True safe)
│           └── lora/
│               ├── lora_weights.safetensors    # Trained VoxCPM2 LoRA weights
│               └── lora_config.json            # Trained VoxCPM2 LoRA config
└── refs/voices/
    ├── <legacy_flat>.<ext>                     # 100% preserved backward-compatible flat voice files
    └── <voice_id>/                             # Canonical FS-041 structured character voice folder
        ├── master_ref.wav                      # Cleaned lossless mono PCM WAV (6–10s sweet spot, 3–30s valid, <0.5s tail)
        ├── voice_meta.json                     # Canonical 15-field JSON metadata (committed LAST)
        ├── raw_upload.<ext>                    # Optional untouched original recording
        ├── qwen_prompt_1b7.pt / _0b6.pt        # Optional cached Qwen3-TTS prompt tagged by model size
        └── lora/
            ├── lora_weights.safetensors        # Persisted VoxCPM2 LoRA adapter for zero-reload hot-swap
            └── lora_config.json
```

### 3.2 Critical Contract Differences vs `notebooks/Qwen_Image_2_1_Studio.ipynb` (TRAP AVOIDANCE!)
Downstream planners and implementers MUST reuse the proven architecture of `notebooks/Qwen_Image_2_1_Studio.ipynb`, while strictly honoring these **exact Voice Studio schema differences** enforced by merged Part 1 code:

| Contract Surface | `Qwen_Image_2_1_Studio.ipynb` (Reference ONLY) | `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (MANDATORY Part 1 Contract) | Source Proof |
|---|---|---|---|
| **Notebook `@param` fields** | `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `WEIGHT_PRECISION` | **6 Required + 1 Optional (include ALL 7):**<br>`GCS_BUCKET = ""  #@param {type:"string"}`<br>`GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}`<br>`SESSION_ID = ""  #@param {type:"string"}`<br>`IDLE_TIMEOUT_MIN = 30  #@param {type:"integer"}`<br>`SESSION_SOFT_LIMIT_SEC = 28800  #@param {type:"integer"}`<br>`ENABLE_LORA_TRAINING = False  #@param {type:"boolean"}`<br>`VOXCPM_OPTIMIZE = True  #@param {type:"boolean"}` | `platodoom/films_colab.py:5484–5545` |
| **Default Colab GPU metadata** | `colab.gpuType = "A100"` | `colab.gpuType = "L4"` (`metadata.accelerator = "GPU"`, `colab.name = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `nbformat = 4`, `nbformat_minor = 5`) | `platodoom/films_colab.py:5563–5566`, FS-041 §2.1 |
| **GCS Paths** | `image_studio/session/{active,control}.json`, `image_studio/{inbox,jobs}/` | `voice_studio/session/active.json`, `voice_studio/session/control.json`, `voice_studio/inbox/`, `voice_studio/jobs/` | `platodoom/voice_studio.py:66–73` |
| **`active.json` VRAM field** | `gpu_vram_gb` | **`gpu_vram_gib`** (plus `gpu_tier` in `("t4", "l4", "a100_h100")`, `active_engine`, `supersedes_session_id`, `details`) | `platodoom/voice_studio.py:3310–3325` |
| **Valid live `active.json` `state` enum** | `"booting"`, `"downloading_model"`, `"ready"`, `"generating"`, `"shutting_down"` | **`LIVE_VOICE_SESSION_STATES`:**<br>`"booting"`, `"installing_deps"`, `"downloading_models"`, `"loading_model"`, `"ready"`, `"synthesizing"`, `"cleaning_audio"`, `"training_lora"`, `"shutting_down"`<br>*(Terminal: `"offline"`, `"error"`. NEVER write `"generating"` or `"downloading_model"` — `get_session_status()` would mark the session `offline`!)* | `platodoom/voice_studio.py:157–168`, `3224–3245` |
| **Job parameter location in `job.json`** | Flat top-level keys (`job["prompt"]`, `job["seed"]`, etc.) | **Nested inside `job["params"]`!** Top-level carries `job_id`, `status`, `cancel_requested`, `job_type`, `engine`, `synthesis_mode`, `voice_id`, `target_clip_duration_sec`, `target_num_frames`, `params`, `warnings`, `claimed_by_session_id`, `progress`, `outputs`, `timings`, `error`, timestamps. | `platodoom/voice_studio.py:3571–3596` |
| **Receipt stdout sentinel** | `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` | **`PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<json>`** (compact single-line JSON matched by `VOICE_STUDIO_RECEIPT_SENTINEL_RE`, MUST include `session_id`, `stop_reason`, `jobs_completed`, `unassign_invoked: true` prior to `runtime.unassign()`) | `platodoom/films_colab.py:5323, 5761–5776, 6103–6150` |
| **Session ID prefix** | `img_sess_...` | `voc_sess_...` (fallback generation when `SESSION_ID` param is empty) | `platodoom/films_colab.py:5364–5366` |
| **Execution model** | Subprocess ComfyUI HTTP/WS daemon (`127.0.0.1:8188`) | **In-process Python GPU worker** with strict **single-model residency** on `< 35.0 GiB` GPUs (T4/L4): unload inactive engine (`del model; gc.collect(); torch.cuda.empty_cache()`) before switching between `VoxCPM2`, `Qwen3-TTS-1.7B-VoiceDesign`, `Qwen3-TTS-1.7B-Base`, Audio Cleanup models, and `VoxCPM2` LoRA training. | FS-041 §2.1, §2.2 #6, §6 |

### 3.3 Exact `job.json` Inputs & Required `outputs[]` Contract Across All 4 Job Types

Every output written by the worker MUST reside under `voice_studio/jobs/<job_id>/outputs/...` (validated strictly by `VoiceStudioGCSStore.lock_voice_from_job()` at `platodoom/voice_studio.py:3915`) and include exact measured `duration_sec` (required at `platodoom/voice_studio.py:3972`), `sample_rate`, `channels`, `size_bytes`, `index`, `filename`, `gcs_object_path`:

1. **`voice_design`** (`engine`: `"voxcpm2"` | `"qwen3_tts"`, `synthesis_mode`: `"voice_design"`):
   - **`voxcpm2` `params`:** `wire_chunks`, `chunks`, `wire_text`, `text`, `control`, `normalize` (`False`), `load_denoiser` (`False`), `denoise` (`False`), `streaming` (`False`), `cfg_value`, `inference_timesteps`, `min_len`, `max_len`, `retry_badcase`, `retry_badcase_max_times`, `retry_badcase_ratio_threshold`, `num_takes` (`1..4`), `optimize`, `seed`.
     - Worker runs `num_takes` sequential takes (incrementing seed `(seed + i) % 2**31`), single-threaded, logging `model.tts_model.last_successful_seed`, exporting `48,000 Hz` mono `float32`/PCM16 WAVs (`take_00.wav`..).
   - **`qwen3_tts` `params`:** `model_id` (`"Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"`), `texts`, `languages`, `instruct`, `audition_count`/`num_takes` (`1..4`), `non_streaming_mode` (`True`), `max_new_tokens` (`<= 2048`), `attn_implementation` (`"sdpa"`).
     - Worker generates `audition_count` takes (`24,000 Hz` mono WAVs, `take_00.wav`..) using `generate_voice_design(...)`, each take tagged with `ref_text`, `language`, `sample_rate=24000`, `duration_sec`.
2. **`voice_synthesize`** (`engine`: `"voxcpm2"` with `controllable_clone` | `ultimate_clone`, OR `engine`: `"qwen3_tts"` with `voice_clone`):
   - **`voxcpm2` `params`:** `synthesis_mode`, `wire_chunks`, `chunks`, `control`, `reference_wav_path`, `prompt_wav_path`, `prompt_text`, `lora_gcs_prefix`, `normalize`, `cfg_value`, `inference_timesteps`, `min_len`, `max_len`, `retry_badcase*`, `num_takes`, `seed`.
     - **Defensive re-validation on worker:** Enforce EC-04 (`model.denoiser is None`), EC-05 (`INVALID_VOXCPM_MODE_CONFLICT` if `control` + `prompt_wav_path`/`prompt_text`), EC-06 (strip `()（）`, `normalize=False`), EC-11 (if `lora_gcs_prefix` set, download `lora_weights.safetensors` + `lora_config.json`, call `loaded, skipped = model.load_lora(local_dir)`, assert `skipped == []` and `len(loaded) > 0` else fail fast `LORA_WEIGHT_MISMATCH`, call `model.set_lora_enabled(True)`; otherwise call `model.set_lora_enabled(False)` so base weights run cleanly with zero reload!).
     - **Per-speaker prompt cache (§3.3 #6):** When rendering `>= 2` chunks/takes for the same reference/prompt in `ultimate_clone`/`controllable_clone`, call `model.tts_model.build_prompt_cache(...)` once and synthesize chunks via `model.tts_model.generate_with_prompt_cache(...)`, stitching multi-chunk WAVs cleanly with short crossfade/pause.
   - **`qwen3_tts` `params`:** `model_id` (`1.7B-Base` or `0.6B-Base`), `model_size` (`"1b7"` | `"0b6"`), `chunks`, `texts`, `languages`, `x_vector_only_mode`, `icl_mode`, `ref_text`, `ref_audio_gcs_path`, `ref_audio_data_uri`, `voice_clone_prompt_gcs_path`, `prompt_model_size`, `batch_size`, `max_new_tokens`.
     - **Defensive guards:** Reject non-empty `instruct`/`control` (`QWEN_BASE_INSTRUCT_UNSUPPORTED`, EC-07); normalize any `(wav, sr)` tuple to **1-D mono `float32`** (EC-08 / PR `#412`); prefix base64 with `data:audio/wav;base64,` (EC-08 / PR `#413`); enforce T4 batch `<= 4`; load/serialize `.pt` prompts strictly as typed **`List[VoiceClonePromptItem]`** on CPU (`weights_only=True` safe) with embedded `model_size` verification (`QWEN_PROMPT_MODEL_MISMATCH`, EC-09); upload freshly built `.pt` to `voice_studio/jobs/<job_id>/outputs/qwen_prompt_<size>.pt` and record `qwen_prompt_gcs_path` + `qwen_prompt_model_size` on output metadata (so `lock_voice_from_job` can copy it automatically).
   - **MiniMax-H3 Clip Duration Compatibility Gate (§5.3, EC-14):** If `job.get("target_clip_duration_sec")` is non-null (`5.0` / `10.0` / `15.0`), measure exact unrounded duration (`len(wav) / sr` & RIFF WAV bytes) BEFORE committing `completed`. If `duration_sec > target_clip_duration_sec - 0.15`, fail fast with `error.code = "DIALOGUE_EXCEEDS_CLIP_DURATION"` + exact measured vs ceiling + recommended next clip tier (`10s` / `15s`) — NEVER truncate speech!
3. **`voice_cleanup`** (`engine`: `"audio_hygiene"`, `synthesis_mode`: `"audio_cleanup"`):
   - **`params`:** `source_gcs_path`, `target_sample_rate` (`48000` | `16000`), `target_lufs` (`-18.0..-16.0`), `true_peak_dbfs` (`<= -1.5`), `highpass_hz` (`80`), `lead_in_ms` (`150..250`), `max_trailing_silence_sec` (`< 0.50`), `dereverb_backend` (`"python-audio-separator"`), `denoise_backend` (`"deepfilternet"`), `enable_resemble_enhance_denoise_only` (`bool`).
   - **Pipeline (§5.1):** Unload any resident TTS model first on `< 35 GiB` GPUs → download `source_gcs_path` (leaving original raw upload untouched) → (1) `python-audio-separator` vocal isolation (Mel-Band Roformer) + dereverb (UVR-DeEcho-DeReverb) → (2) `DeepFilterNet` noise suppression (opt-in `resemble-enhance --denoise_only`) → (3) deterministic `ffmpeg` mastering: `highpass=f=<highpass_hz>`, two-pass `loudnorm` targeting `I=<target_lufs>:TP=<true_peak_dbfs>:LRA=11`, VAD edge trimming leaving `150–250 ms` lead-in margin and strictly `< 0.50s` trailing silence, export mono PCM WAV at `target_sample_rate` → upload to `voice_studio/jobs/<job_id>/outputs/cleaned.wav` with `cleanup_applied: True`, measured LUFS, true peak, lead-in ms, trailing silence sec, `duration_sec`, `sample_rate`.
4. **`voice_lora_train`** (`engine`: `"voxcpm2"`, `synthesis_mode`: `"lora_train"`):
   - **`params`:** `model_id` (`"openbmb/VoxCPM2"`), `dataset` (`train_rows`, `val_rows`, `train_jsonl`, `val_jsonl`, `total_duration_sec`, ...), `config` (`sample_rate: 16000`, `out_sample_rate: 48000`, `batch_size`, `grad_accum_steps`, `max_batch_tokens`, `learning_rate`, `max_steps`, `save_interval`, `valid_interval`, `lora`, ...), `yaml_text`, `target_voice_id`.
   - **Execution (§3.4, EC-10, EC-11):**
     - Fail fast on `< 21.0 GiB` GPU (`INSUFFICIENT_VRAM_FOR_LORA`), `< 60.0s` total clean speech (`INSUFFICIENT_LORA_AUDIO`), or `sample_rate != 16000` (`INVALID_LORA_SAMPLE_RATE`).
     - Ensure LoRA training deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) are installed lazily if `ENABLE_LORA_TRAINING=False` at boot (without touching `transformers==4.57.3`!).
     - Unload resident inference models completely before launching training (`gc.collect(); torch.cuda.empty_cache()`).
     - Stage all audio clips locally as `16,000 Hz` mono WAVs with `< 0.50s` trailing silence enforced, rewrite local `train.jsonl` / `val.jsonl` paths + `lora_train.yaml` (strictly locking `sample_rate: 16000`, `out_sample_rate: 48000`).
     - Run official `VoxCPM` LoRA training entrypoint (`scripts/train_voxcpm_finetune.py` / `python -m voxcpm.training...` from the pinned `OpenBMB/VoxCPM@300e4260` checkout), tracking validation loss at `valid_interval` (`50–100` steps) and retaining best validation checkpoint alongside `latest/`, monitoring `cancel_requested` / `control.json` / `superseded` cooperatively between steps/checkpoints.
     - Upload `lora_weights.safetensors` & `lora_config.json` to `voice_studio/jobs/<job_id>/outputs/lora/` AND (if `target_voice_id` is provided) also publish to `refs/voices/<target_voice_id>/lora/{lora_weights.safetensors,lora_config.json}` + OCC-CAS update `refs/voices/<target_voice_id>/voice_meta.json` (`has_lora=True`, `lora_gcs_prefix="refs/voices/<target_voice_id>/lora/"`) when `voice_meta.json` exists.
     - Immediately verify zero-reload hot-swap on `VoxCPM2`: `loaded, skipped = model.load_lora(local_best_dir)` → assert `skipped == []` and `len(loaded) > 0` (`LORA_WEIGHT_MISMATCH`, EC-11) → `set_lora_enabled(True)` + synthesize verification preview WAV (`voice_studio/jobs/<job_id>/outputs/lora_preview.wav`) → `set_lora_enabled(False)` to verify clean base restoration!

---

## 4. Existing Modules, Functions & Patterns to Reuse

### 4.1 Read-Only Reference Patterns from `notebooks/Qwen_Image_2_1_Studio.ipynb`
Reuse and adapt (strictly updating all prefixes, states, field names, and receipt sentinels to Voice Studio):
- **Cell 1 (`qwen_image_studio_cell_1_gcs_hw`):**
  - `HeadlessGCSColabClient` (L208–L570): multi-source headless auth (`/tmp/.platodoom_colab_runtime.json`, `PLATODOOM_GCS_ACCESS_TOKEN`, `PLATODOOM_GCS_SA_JSON`/`GCP_SA_JSON`, `GOOGLE_APPLICATION_CREDENTIALS`, Colab `userdata` secrets, `google.auth.default`), split `"private" + "_key"` literal to satisfy `_assert_notebook_has_no_hardcoded_secrets`, no-cache `get_json`, `ifGenerationMatch` `put_json`, exponential-backoff `cas_update_json`, `list_objects`, `delete_object`, `head_object`, `download_to_path`, `download_cached`, `upload_file`.
  - `SessionHeartbeatThread` (L803–L885): 5-second background OCC CAS heartbeat thread fenced by `(session_id, worker_token)` setting `superseded_event` immediately when a newer worker claims `active.json`.
  - `check_shutdown_requested(...)` (L888–L905): exact session ID match or `"*"` with `requested_at >= session_started_epoch - 1.0`.
  - `emit_*_receipt_and_unassign(...)` (L908–L985): fenced `offline`/`error` update on `active.json` (skipped when `stop_reason == "superseded"` so newer worker's lease is never overwritten!), `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<compact_json>`, `sys.stdout.flush()`, short flush sleep, `google.colab.runtime.unassign()` with injectable `unassign_fn` for tests.
  - `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` guard on top-level execution in every code cell so unit tests can `exec()` every cell deterministically without GPU/network side effects!
- **Cell 4 (`qwen_image_studio_cell_4_worker`):**
  - `run_*_worker_loop(...)` (L1166–L1448): FIFO `list_objects(INBOX_PREFIX)` ascending scan, dead-session `WORKER_LOST` job recovery, OCC CAS `queued` → `running` claim (handling pre-claim `cancel_requested`), idle timeout / soft limit / remote shutdown / superseded exit loop, per-job exception isolation (`CUDA_OOM` + `gc.collect()` + `torch.cuda.empty_cache()` returning worker to `ready` within `<= 5s`, FS-041 §6), `finally:` cleanup + guaranteed receipt & `runtime.unassign()`.

### 4.2 Part 1 Modules Exercised Directly by Callers & Tests (DO NOT EDIT)
- `platodoom/films_colab.py`:
  - `VOICE_STUDIO_NOTEBOOK_NAME`, `VOICE_STUDIO_BACKING_NOTEBOOK`, `VOICE_STUDIO_GCS_LAUNCHER_PATH`, `VOICE_STUDIO_RECEIPT_SENTINEL_RE` (L5319–L5323)
  - `build_configured_voice_studio_notebook_dict(...)` (L5428–L5568)
  - `_stamp_param_line(...)` (L955–L966) & `_assert_notebook_has_no_hardcoded_secrets(...)` (L969–L997)
  - `stage_voice_studio_colab_notebook(...)` (L5624–L5758)
  - `parse_voice_studio_receipt_from_output(...)` (L5761–L5776)
  - `_run_selenium_colab_voice_studio_worker(...)` (L5815–L6301)
  - `launch_voice_studio_on_colab(...)` (L6304–L6515)
- `platodoom/voice_studio.py`:
  - All constants (`LIVE_VOICE_SESSION_STATES`, `REQUIRED_TRANSFORMERS_VERSION="4.57.3"`, `REQUIRED_ACCELERATE_VERSION="1.12.0"`, `MIN_TORCH_VERSION=(2,5,0)`, `MAX_TORCH_VERSION_EXCLUSIVE=(2,16,0)`, `VOXCPM2_PINNED_COMMIT="300e4260"`, `MIN_GPU_VRAM_GIB=14.5`, `LORA_MIN_VRAM_GIB=21.0`, `A100_MIN_VRAM_GIB=35.0`, `MIN_NVME_FREE_GIB=25.0`, `T4_CODE2WAV_MAX_BATCH=4`, `VOXCPM2_INLINE_TAGS`, `QWEN3_TTS_LANGUAGES`, `MINIMAX_H3_CLIP_TIERS`, `MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC=0.15`)
  - All validators & `VoiceStudioGCSStore` methods (L1–L4356) — used directly in integration tests to produce real GCS job documents and consume worker outputs via `lock_voice_from_job()`, `get_session_status()`, `list_voices()`.
- `platodoom/bundle.py`:
  - `RUNTIME_BUNDLE_MANIFEST` (L28–L209), `compute_bundle_digest(...)` (L247–L263), `bootstrap_directory_platodoom_runtime(...)` (L394–L458).

---

## 5. Required Additions, Code Edits & All Downstream Callers

### 5.1 NEW Primary Deliverable: `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`
Recommended clean 6-cell nbformat 4.5 structure (1 Markdown overview + 5 Code cells, all guarded by `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` and `metadata.cellView = "form"`):
- **Cell 0 (Markdown):** Overview, Colab L4 24GB (recommended) / A100 / T4 (inference-only) hardware guidance, Apache-2.0/MIT dual-engine architecture, clean unassign notes.
- **Cell 1 (Code — GCS Backbone, Hardware Gates & Session Claim):**
  - Exact 7 `@param` lines (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`, `VOXCPM_OPTIMIZE`).
  - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, `HF_HOME`, and `HF_HUB_CACHE` (local NVMe `/content/hf_cache`) BEFORE importing `torch`/`huggingface_hub`.
  - `HeadlessGCSColabClient`, `HardwareGateError`, `SessionSupersededError`, `detect_colab_hardware()`, `evaluate_voice_studio_hardware_gates()` (enforcing `< 14.5 GiB` / no CUDA → `INSUFFICIENT_GPU_VRAM`, `< 25.0 GiB` NVMe → `INSUFFICIENT_NVME_SPACE`, T4 `14.5–20.9` inference-only + `float16` Qwen + `code2wav_max_batch=4` + `allow_lora=False`, L4 `21.0–34.9` `bfloat16` + LoRA enabled + `max_resident_models=1`, A100/H100 `>= 35.0` `bfloat16` + LoRA enabled; if `ENABLE_LORA_TRAINING=True` on T4 → fail fast `INSUFFICIENT_VRAM_FOR_LORA`!), `record_hardware_gate_failure()`, `claim_voice_studio_session()`, `SessionHeartbeatThread` (`5.0s`), `check_shutdown_requested()`, `emit_voice_studio_receipt_and_unassign()` (`PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:`).
- **Cell 2 (Code — Zero-Conflict Dependency Coexistence Setup & Fail-Fast Verification Gate):**
  - Transition `active.json` to `state="installing_deps"`.
  - Pre-install Python (`3.10 <= py < 3.13`) & PyTorch (`2.5.0 <= torch < 2.16`, EC-01 `UNSUPPORTED_TORCH_VERSION`) checks BEFORE importing `voxcpm`.
  - Warm-VM sentinel idempotency (skip reinstall when sentinel + verification gate already pass, `<= 25s` warm reuse).
  - Exact APT install: `ffmpeg`, `libsndfile1`, `sox`, `libsox-fmt-all` + `gcc` presence probe (if absent, deterministic fallback `effective_voxcpm_optimize=False` with visible log, EC-15).
  - Exact zero-conflict pip install sequence (§2.2 #3):
    1. `pip install -q "torch>=2.5.0,<2.16" "qwen-tts==0.1.1"` (locks `transformers==4.57.3`, `accelerate==1.12.0`, `huggingface-hub<1.0,>=0.34.0`).
    2. `pip install -q --no-deps "git+https://github.com/OpenBMB/VoxCPM.git@300e4260"` (NEVER plain `pip install voxcpm`!).
    3. Minimal VoxCPM runtime deps: `einops>=0.8.1`, `pydantic`, `safetensors`, `librosa`, `soundfile`, `tqdm`.
    4. Audio hygiene deps (`audio-separator[gpu]` or `audio-separator`, `deepfilternet`) installed with `--no-deps` or constrained so `transformers==4.57.3` and `torch<2.16` are NEVER clobbered!
    5. Conditional LoRA deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) + sparse/shallow clone of `OpenBMB/VoxCPM` pinned at `300e4260` (for official `train_voxcpm_finetune.py` script) when `ENABLE_LORA_TRAINING=True` (or lazily before a `voice_lora_train` job).
  - **Fail-Fast Post-Install Verification Gate (`verify_voice_studio_environment()`):**
    - Assert `transformers.__version__ == "4.57.3"` (`TRANSFORMERS_VERSION_CONFLICT`, EC-02)
    - Assert `accelerate.__version__ == "1.12.0"` (`ACCELERATE_VERSION_CONFLICT`)
    - Assert `2.5.0 <= torch < 2.16.0` (`UNSUPPORTED_TORCH_VERSION`, EC-01) and `torch.cuda.is_available()`
    - Import both `voxcpm` and `qwen_tts` cleanly; inspect `inspect.signature(voxcpm.VoxCPM.generate).parameters` for `"seed"` (`OUTDATED_VOXCPM_BUILD`, EC-03).
    - Zero `flash-attn` compilation, zero `torchcodec`/`wetext`/`kaldifst`/`modelscope`/`gradio>=6` pulls.
- **Cell 3 (Code — Deterministic HF Weight Cache, Single-Residency Engine Manager, `VoxCPM2` & `Qwen3-TTS` Adapters):**
  - Transition `active.json` to `state="downloading_models"` / `"loading_model"`.
  - Pre-cache `openbmb/VoxCPM2` (`4.96 GB`) and `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` (`4.52 GB`) via `HF_HOME` / `HF_HUB_CACHE` (never `cache_dir=...`, Issue `#389`; lazy-fetch `Qwen/Qwen3-TTS-12Hz-1.7B-Base` / `0.6B-Base` when requested), warm-NVMe skip if complete.
  - `SingleResidencyModelManager`: on `< 35.0 GiB` GPUs (`max_resident_models == 1`), strictly unloads active model (`del` + `gc.collect()` + `torch.cuda.empty_cache()`) before loading another engine or running cleanup/LoRA.
  - **`VoxCPM2Adapter`:**
    - Initializes with `load_denoiser=False` (asserts `model.denoiser is None`, EC-04), `optimize=effective_optimize`, VAE strictly `float32`, single-threaded lock around `generate()`/`generate_with_prompt_cache()` (EC-15).
    - Enforces Mode 1 (`voice_design`), Mode 2 (`controllable_clone`), Mode 3 (`ultimate_clone`), EC-05 (`INVALID_VOXCPM_MODE_CONFLICT`), EC-06 (strip `()（）`, `normalize=False`), EC-12 (sentence chunking + crossfade stitch + `< 1s` warning).
    - Prompt cache reuse (`build_prompt_cache` + `generate_with_prompt_cache`) across multi-chunk / multi-take character runs.
    - LoRA hot-swap (`load_lora(lora_dir)` asserting `skipped == []` & `loaded != []`, EC-11 `LORA_WEIGHT_MISMATCH`; `set_lora_enabled(True/False)` zero base reload).
    - Captures `model.tts_model.last_successful_seed` and writes `48,000 Hz` mono WAV.
  - **`Qwen3TTSAdapter`:**
    - Loads `VoiceDesign` / `1.7B-Base` / `0.6B-Base` with `attn_implementation="sdpa"`, `dtype=bfloat16` (L4/A100) or `float16` (T4), zero `cache_dir=...` kwarg.
    - `VoiceDesign`: enforces 11-language enum, `<= 500` char original `instruct`, `non_streaming_mode=True`, `max_new_tokens <= 2048` (EC-13), generates `1..4` audition takes (`24,000 Hz` mono WAV).
    - `Base`: hard-rejects non-empty `instruct`/`control` (`QWEN_BASE_INSTRUCT_UNSUPPORTED`, EC-07), enforces `ref_text` in ICL mode, downmixes all `(wav, sr)` tuples to 1-D mono `float32` (EC-08 / PR `#412`), prefixes raw base64 with `data:audio/wav;base64,` (EC-08 / PR `#413`), enforces T4 batch `<= 4`, serializes/reloads `.pt` strictly as CPU `List[VoiceClonePromptItem]` (`weights_only=True` safe) with embedded `model_size` verification (`QWEN_PROMPT_MODEL_MISMATCH`, EC-09), outputs `24,000 Hz` mono WAV.
- **Cell 4 (Code — Pre-Clone Audio Hygiene Pipeline, Clip-Duration Gate & `VoxCPM2` LoRA Trainer):**
  - `run_pre_clone_audio_hygiene(...)`: `python-audio-separator` (Mel-Band Roformer + UVR-DeEcho-DeReverb) → `DeepFilterNet` (optional opt-in `resemble-enhance --denoise_only`) → deterministic `ffmpeg` (`highpass=80`, two-pass `loudnorm` `-18..-16 LUFS`, true peak `<= -1.5 dBFS`, VAD trim leaving `150–250 ms` lead-in & strictly `< 0.50s` trailing silence) → mono PCM WAV (`48 kHz` master or `16 kHz` LoRA) + measured telemetry.
  - `measure_wav_duration_exact_nb(...)` & `enforce_minimax_clip_duration_gate(...)` (unrounded `len(wav) / sr` & RIFF measurement, fail fast `DIALOGUE_EXCEEDS_CLIP_DURATION` at `target_clip_duration_sec - 0.15s`, EC-14).
  - `run_voxcpm2_lora_training(...)`: GPU VRAM `>= 21.0 GiB` check (EC-10), `>= 60s` total clean speech check, `16,000 Hz` mono `< 0.50s` tail-trimmed dataset staging, deterministic YAML locking `sample_rate: 16000` & `out_sample_rate: 48000`, `train_voxcpm_finetune.py` execution with best-val-loss tracking & cooperative cancellation, GCS upload to `jobs/<job_id>/outputs/lora/` (+ `refs/voices/<voice_id>/lora/` & `voice_meta.json` update if `target_voice_id` set), immediate hot-swap verification (`load_lora` `skipped == []`, preview WAV, `set_lora_enabled(False)`).
- **Cell 5 (Code — Live No-Tunnel GCS FIFO Worker Loop, Non-Fatal CUDA Recovery & Clean Unassign):**
  - `execute_single_voice_studio_job(...)`: dispatches all 4 `job_type`s (`voice_design`, `voice_synthesize`, `voice_cleanup`, `voice_lora_train`), updates `active.json` state (`synthesizing` / `cleaning_audio` / `training_lora`), updates `job.json` progress, checks `cancel_requested` / `control.json` / `superseded_event` cooperatively, enforces clip-duration gate, uploads outputs FIRST → commits `job.json` (`completed`/`cancelled`/`failed`) → deletes `inbox/<job_id>.json` LAST, flushes CUDA memory on non-fatal errors/OOM within `<= 5s` returning worker to `ready`, cleans up per-job local scratch.
  - `run_voice_studio_worker_loop(...)`: FIFO `voice_studio/inbox/` scan, dead-session `WORKER_LOST` recovery, OCC CAS `queued` → `running` claim, idle timeout (`IDLE_TIMEOUT_MIN * 60`), soft limit (`SESSION_SOFT_LIMIT_SEC`), remote `control.json` shutdown, superseded exit, `finally:` unload models + stop heartbeat + `emit_voice_studio_receipt_and_unassign(..., invoke_unassign=True)`.

### 5.2 Required Lockstep Bundle & Packaging Edits (181 → 182 Entries)
1. **`platodoom/bundle.py` (L196–L197):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `RUNTIME_BUNDLE_MANIFEST` immediately after `"notebooks/Qwen_Image_2_1_Studio.ipynb",` and before `"notebooks/serve_sandcastle_vllm.ipynb",` (total `182` entries).
2. **`bin/platodoom.mjs` (L184–L185):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` at the exact identical index in `RUNTIME_BUNDLE_MANIFEST` (byte-for-byte array parity with `platodoom/bundle.py`).
3. **`package.json` (L27–L28):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `"files"` right after `"notebooks/Qwen_Image_2_1_Studio.ipynb",`.

### 5.3 Existing Test Callers Impacted by 181 → 182 Manifest Count Bump
All **7** existing test files that assert exact `len(RUNTIME_BUNDLE_MANIFEST) == 181` MUST be updated to `182` (matching how FS-041 Part 1 commit `2a7c013` updated them from `180` → `181`):
1. `tests/test_fs015_local_control_plane.py` — L130 (`181` → `182`)
2. `tests/test_fs026_part1_afk_foundation.py` — L1430 comment & L1432 (`181` → `182`)
3. `tests/test_fs026_part2_afk_factory_e2e.py` — L702 comment & L704 (`181` → `182`)
4. `tests/test_fs032_part1_manual_colab_launch.py` — L440 (`181` → `182`)
5. `tests/test_fs032_part2_engine_native_sizing.py` — L310 (`181` → `182`)
6. `tests/test_fs037_part1_image_studio_engine.py` — L1562 (`181` → `182`)
7. `tests/test_fs041_part1_voice_studio_contracts_and_store.py` — L1595 (`181` → `182`) AND **L1597** (`self.assertNotIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)` → `self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)`!)

### 5.4 New Verification Test Suite (`tests/test_fs041_part2_voice_studio_notebook_worker.py`)
Model after `tests/test_fs040_part1_comfyui_worker_and_store.py`'s `TestFS040ComfyUINotebookWorker`:
- Structural JSON/nbformat 4.5 check, `ast.parse()` on every code cell, `_assert_notebook_has_no_hardcoded_secrets()`, forbidden-pattern scan (zero `pip install voxcpm` without `--no-deps`, zero `load_denoiser=True`, zero `sft_12hz`, zero `cache_dir=` on `Qwen3TTSModel`, zero `flash-attn` build, zero `ngrok`/`cloudflared`/`modelscope`).
- Live stamping test calling `films_colab.build_configured_voice_studio_notebook_dict()` & `stage_voice_studio_colab_notebook()` against the REAL tracked `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (all 7 `@param` fields stamped cleanly without mutating disk).
- `PLATODOOM_NOTEBOOK_IMPORT_ONLY=1` execution of all code cells testing:
  - Cell 1 hardware tiers (CPU/<14.5 fail, NVMe<25 fail, T4 inference-only + LoRA reject, L4 24GB LoRA allowed, A100), `active.json` exact field schema (`gpu_vram_gib`, `gpu_tier`, `LIVE_VOICE_SESSION_STATES`), session fencing.
  - Cell 2 install command ordering (`qwen-tts==0.1.1` → `--no-deps OpenBMB/VoxCPM@300e4260`), EC-01 (`torch>=2.16`), EC-02 (`transformers!=4.57.3`), EC-03 (missing `seed`), EC-15 (missing `gcc` → `optimize=False` fallback).
  - Cell 3 `SingleResidencyModelManager` model unloading on L4/T4, `VoxCPM2Adapter` all 3 modes + prompt cache + EC-04/05/06/11/12 + LoRA hot-swap (`skipped == []`, `set_lora_enabled(False)`), `Qwen3TTSAdapter` VoiceDesign + Base ICL `.pt` persistence + EC-07/08/09/13 + T4 batch `<= 4`.
  - Cell 4 pre-clone audio hygiene ffmpeg pipeline & telemetry, unrounded MiniMax-H3 clip-duration gate (EC-14), `VoxCPM2` LoRA training pipeline (`sample_rate: 16000` lock, `< 0.50s` tail trim, `INSUFFICIENT_VRAM_FOR_LORA`, `INSUFFICIENT_LORA_AUDIO`, GCS upload + hot-swap verify).
  - Cell 5 real loopback HTTP GCS worker loop E2E paired with real `VoiceStudioGCSStore` (`create_job` → worker claim → `voice_design` → `lock_voice_from_job` → `voice_synthesize` → `voice_cleanup` → `voice_lora_train` → cancel → non-fatal CUDA OOM recovery → follow-up job succeeds → remote shutdown / idle timeout / soft limit / superseded exit → `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` parsed by `films_colab.parse_voice_studio_receipt_from_output()` + `unassign_fn` verified).
  - 182-entry lockstep manifest parity (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `compute_bundle_digest`).
