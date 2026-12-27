# Codebase & Dataflow Map — FS-043 Part 1 of 4 (`codebase-mapper`)

**Run ID:** `20261227T203309-852-6bpo`  
**Branch:** `agent/codebase-mapper-20261227T203309-852-6bpo`  
**Scope Authority:** `functional_specification_043.md` (§1, §2.1–§2.3, §3.1 [`voice_meta`], §3.2 [store], §8.1 [Whisper budget], `EC-01..EC-04`, `EC-16`, §9 #1 ONLY) + Blackboard Discovery Scope Override `[seq=#1]`  
**Glossary Alignment:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`.

> **STRICT PART 1 SCOPE BOUNDARY (DEFERRED FILES — DO NOT EDIT IN PART 1):**  
> Parts 2, 3, and 4 are strictly deferred to `scan-plan-implement-fs043-part{2,3,4}.mts`. Part 1 MUST NOT edit:
> `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `notebooks/MiniMax_H3_*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, or `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

The repository is an active Python + Node CLI / local studio / Colab notebook monorepo (`platodoom-cli`) packaged with a lockstep 182-entry runtime bundle manifest (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`).

### 1.1 Part 1 Target Files (Direct Edit / Creation Scope)
| File | Role | Current Size | Part 1 Action |
|---|---|---:|---|
| `platodoom/voice_studio.py` | Pure-stdlib Voice Studio domain engine, validators, clip-duration gates, and `VoiceStudioGCSStore` (`{GCS Single Source of Truth}` orchestrator) | 4,356 lines | **Modify** (add `voice_transcribe`, Whisper constants, transcript-duration sanity guard, non-destructive `evaluate_clip_duration_compatibility` + FS-042 continuation tiers, BUG-01/BUG-02/BUG-03 remediations, `list_dialogue_takes`, optional trim on `lock_voice_from_job`, one-to-one `default_character_ref` assignment, `.pt` invalidation on `ref_text` update) |
| `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` | 6-cell Colab GPU worker (`Cell 0` markdown + `Cells 1–5` code) running `VoxCPM2`, `Qwen3-TTS`, audio hygiene, LoRA training, and GCS FIFO loop | 6 cells (5,162 lines total) | **Modify** (add `openai/whisper-small` lazy staging + native `transformers==4.57.3` GPU ASR runner with single-residency unload, auto-ASR inside `voice_cleanup`, `voice_transcribe` job handler + atomic `voice_meta.json` update & stale `.pt` invalidation, non-destructive `clip_fit` evaluation on standalone synthesis, and BUG-01/BUG-02/BUG-04/BUG-05 fixes) |
| `tests/test_fs041_part1_voice_studio_contracts_and_store.py` | FS-041 Part 1 contract + loopback GCS store verification suite | 1,613 lines | **Evolve carefully** (preserve existing throwing `validate_dialogue_clip_duration` coverage if retained for hard gates; adjust only if any legacy assertion conflicts with FS-043 Part 1 invariants) |
| `tests/test_fs041_part2_colab_voice_notebook.py` | FS-041 Part 2 Colab notebook AST/structural/adapter/loopback E2E suite | 2,126 lines | **Evolve** (update L610 `_FakeQwenModel.generate_voice_clone` to accept/verify `non_streaming_mode=True` for BUG-02; evolve L1966–2000 legacy standalone overflow assertion from `status=="failed"`/`DIALOGUE_EXCEEDS_CLIP_DURATION` to `status=="completed"` + persisted WAV + `clip_fit.fits==False` / `DIALOGUE_EXCEEDS_TARGET_WINDOW`) |
| `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` | New comprehensive FS-043 Part 1 verification suite | *(new)* | **Create** (tests all FS-043 Part 1 contracts, Whisper ASR mock/real-ffmpeg cleanup, `voice_transcribe`, `TRANSCRIPT_DURATION_MISMATCH` Latin+CJK, non-destructive `clip_fit`, BUG-01..BUG-05, `list_dialogue_takes`, lock trimming, one-to-one `default_character_ref`, and EC-01..EC-04/EC-16) |

### 1.2 Adjacent Upstream/Downstream Files Inspected (Read-Only — Compatibility Contracts Only)
| File | Connection to Part 1 | Compatibility Constraint |
|---|---|---|
| `platodoom/films.py` | Imports `MINIMAX_H3_CLIP_TIERS`, `validate_dialogue_clip_duration`, `validate_voice_studio_job_request`, `VALID_UPLOAD_PURPOSES`, `VoiceStudioGCSStore` (L23054–23285, L24105–24170, L27036–27535) | **DEFERRED to Part 3.** Part 1 MUST keep `MINIMAX_H3_CLIP_TIERS` as 2-tuples `(sec, frames)` for standalone tiers (or preserve unpacking `for sec, frames in MINIMAX_H3_CLIP_TIERS` at `films.py:23195`), keep throwing `validate_dialogue_clip_duration(...)` intact for `films.py:23241,27143,27192`, and keep `lock_voice_from_job` / `update_voice_meta` new params strictly optional with backward-compatible defaults. |
| `platodoom/channels.py` | Defines `CANONICAL_CLIP_NUM_FRAMES = (124, 243, 362)`, `VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`, `CLIP_FPS = 24`, and `ChannelGCSStore.list_reference_files(category="voices", include_voices=True)` (L10224–10380) | **DEFERRED to Part 2.** `VoiceStudioGCSStore.list_voices()` delegates directly to `ChannelGCSStore.list_reference_files()` (single `list_objects`, zero `head_object` calls). |
| `platodoom/films_colab.py` | Stamps 7 `@param` fields in `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` Cell 1 and parses `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` (L5323–6518) | Preserve Cell 1 `@param` lines, 6-cell layout, cell IDs, zero-secret hygiene, and receipt prefix unchanged. |
| `platodoom/bundle.py` / `bin/platodoom.mjs` / `package.json` | 182-entry lockstep runtime bundle manifest (`platodoom/voice_studio.py` + `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` already listed) | Part 1 adds zero new runtime files (only a new test file under `tests/`), keeping 182-entry parity 100% green. |
| `tests/test_fs041_part3_voice_studio_api_and_ui.py` | Tests `platodoom/films.py` HTTP routes against `VoiceStudioGCSStore` & `validate_dialogue_clip_duration` (L905–1080) | Keeping `validate_dialogue_clip_duration` throwing & optional defaults preserves Part 3 tests green until Part 3 updates `films.py`. |

### 1.3 Local Test Execution Baseline
- **Stdlib test runner (verified green — 30/30 tests passing in 8.8s):**
  `python3 -m unittest tests/test_fs041_part1_voice_studio_contracts_and_store.py tests/test_fs041_part2_colab_voice_notebook.py`
  *(Note: `/opt/homebrew/bin/python3` is Python 3.14.7 with stdlib + `ffmpeg` available on PATH; `test_fs041_part1` verifies cold import of `platodoom.voice_studio` <= 500 ms with ZERO eager heavy imports: `torch`, `transformers`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `numpy`, `scipy`, `PIL`, `selenium`, `yaml`.)*
- **Important Note on `test_fs041_part2` AST/Forbidden-Pattern Gate (L697–732):**
  - Notebook MUST remain exactly 6 cells (`markdown`, `code` x5) with exact IDs `voice_studio_overview`, `voice_studio_cell_1_gcs_hw`, `voice_studio_cell_2_deps`, `voice_studio_cell_3_weights`, `voice_studio_cell_4_engines`, `voice_studio_cell_5_worker`, `outputs: []`, `execution_count: None`, and `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` guards.
  - Notebook MUST contain ZERO occurrences of forbidden patterns: `pip install voxcpm`, `load_denoiser=True`, `sft_12hz`, `cache_dir=` inside `from_pretrained`/`snapshot_download`, `flash-attn`/`flash_attn`, `torchcodec`, `wetext`, `kaldifst`, `ngrok`, `cloudflared`, `modelscope`.

---

## 2. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 2.1 GCS Object Topology (`gs://<bucket>/`)
```text
voice_studio/
  session/active.json                     # OCC CAS worker heartbeat + GPU tier/VRAM/state fencing
  session/control.json                    # Remote shutdown signal
  uploads/<upload_id>/<filename>          # Raw uploaded recordings (3-30s clone_ref/lora_clip or <=50MiB raw)
  inbox/<job_id>.json                     # Ascending FIFO queue pointer (written AFTER job.json, deleted LAST)
  jobs/<job_id>/
    job.json                              # Canonical job state, params, warnings, outputs[], timings, error
    outputs/
      take_00.wav .. take_03.wav          # Synthesized / designed WAVs (+ optional qwen_prompt_{1b7,0b6}.pt)
      cleaned.wav                         # Hygiene-mastered WAV from voice_cleanup (+ ASR fields in job.json)
      lora/lora_weights.safetensors       # Fine-tuned VoxCPM2 LoRA weights + lora_config.json + lora_preview.wav
  launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb

refs/voices/
  <flat_name>.<ext>                       # Legacy flat voice reference files (read-only backward compatibility)
  <voice_id>/
    master_ref.wav                        # Canonical locked reference WAV (24kHz or 48kHz, 3.0-30.0s)
    voice_meta.json                       # 15-field authoritative metadata (committed LAST; OCC CAS updates)
    raw_upload.<ext>                      # Optional preserved raw recording sidecar
    qwen_prompt_1b7.pt | qwen_prompt_0b6.pt # Optional cached Qwen3 VoiceClonePromptItem (INVALIDATED on ref_text change!)
    lora/lora_weights.safetensors + lora_config.json
```

### 2.2 Current Runtime Flow & Identified Failure Points
1. **Job Submission (`VoiceStudioGCSStore.create_job`, `platodoom/voice_studio.py:3515–3651`):**
   - Currently hydrates `voice_meta.json` **ONLY** when `needs_text_hydrate` is True AND neither `prompt_text` nor `ref_text` was supplied (L3539) — **BUG-03 root cause**: supplying `prompt_text` explicitly skips reading `voice_meta.json`, leaving `prompt_duration_sec` / `reference_duration_sec` unpopulated (`0`), which defeats BOTH the VoxCPM2 `StaticKVCache` budget AND the new `TRANSCRIPT_DURATION_MISMATCH` guard.
   - Calls `validate_voice_studio_job_request(effective_payload)` -> checks GCS object existence via `head_object()` -> commits `job.json` (`if_generation_match=0`) FIRST, then `inbox/<job_id>.json` (`if_generation_match=0`) SECOND.
2. **Colab Worker Boot & Weight Staging (`Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` Cells 1–3):**
   - Cell 1: Hardware gate (`T4`/`L4`/`A100`, `max_resident_models = 1` on `< 35 GiB`), OCC CAS session claim, 5s `SessionHeartbeatThread`.
   - Cell 2: Zero-conflict install (`qwen-tts==0.1.1` locking `transformers==4.57.3` & `accelerate==1.12.0` -> `--no-deps OpenBMB/VoxCPM@300e4260` -> constrained minimal deps + `audio-separator` + static `deep-filter` v0.5.6 CLI). **Zero new pip packages needed for Whisper ASR.**
   - Cell 3: Sets `HF_HOME` / `HF_HUB_CACHE` on NVMe, eagerly stages `openbmb/VoxCPM2` & `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`; `ALLOWED_HF_MODEL_REPOS` (L13–20) does **NOT** yet allow `"openai/whisper-small"`.
3. **Job Execution (`Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` Cells 4–5):**
   - `run_voice_studio_worker_loop` (Cell 5 L749) polls `voice_studio/inbox/` FIFO -> claims via OCC CAS -> calls `execute_single_voice_studio_job` (Cell 5 L157).
   - **Current defects in execution path:**
     - `voice_cleanup` (Cell 5 L466 -> Cell 4 `clean_uploaded_voice_recording` L749): cleans and uploads `cleaned.wav`, but runs **ZERO ASR** (`detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id` absent).
     - `voice_transcribe`: **does not exist** in `hb_state_map` (Cell 5 L235) or dispatcher.
     - `VoxCPM2Adapter.synthesize` (Cell 4 L1075):
       - **BUG-01** (L1095, L1173, L1259): passes `.strip()`-ed `prompt_text` verbatim into `build_prompt_cache` and `model.generate`, causing literal `prompt_text + target_text` boundary word fusion (e.g., `democratsStarling`).
       - **BUG-04** (L1116, L1220–1242): multi-take/multi-chunk fast path calls `tts_model.generate_with_prompt_cache(target_text=w_chunk, ...)` directly without collapsing embedded newlines/whitespace (`VoxCPM._generate` normalization skipped).
       - **BUG-05** (L1023, L1035–1064): `load_model` initializes base `VoxCPM2` with no `LoRAConfig`, so `model.load_lora(...)` throws `RuntimeError` (`OpenBMB/VoxCPM/src/voxcpm/core.py:293-297`) when a LoRA-enabled synthesis job (or post-LoRA verification preview) arrives!
     - `Qwen3TTSAdapter.synthesize_base_clone` (Cell 4 L1608, call at L1716–1721):
       - **BUG-02**: omits `non_streaming_mode=True` on `self.model.generate_voice_clone(...)`, so upstream defaults to `non_streaming_mode=False` and overlays/exhausts short `target_text + eos` inside long reference audio frames!
     - Clip-Duration Gate (Cell 5 L82–148, invoked at L297, L353, L423):
       - Calls `enforce_minimax_clip_duration_gate(...)` BEFORE uploading WAVs; on overflow, raises `VoiceStudioJobError("DIALOGUE_EXCEEDS_CLIP_DURATION", ...)`, discarding all synthesized WAVs and marking the job `failed` with `outputs: []`!
4. **Voice Lock, Metadata Update & Dialogue Reuse (`platodoom/voice_studio.py`):**
   - `lock_voice_from_job` (L3893–4094): server-side `rewriteTo` copy only (no optional `trim_start_sec`/`trim_end_sec` support; does not fall back to `target_out["detected_transcript"]`; does not clear conflicting `default_character_ref` bindings).
   - `update_voice_meta` (L4225–4263): OCC CAS update on `voice_meta.json`, but does **not** invalidate stale `qwen_prompt_{1b7,0b6}.pt` when `ref_text` changes and does **not** enforce one-to-one `default_character_ref` clearing.
   - `list_dialogue_takes`: **missing** from `VoiceStudioGCSStore`.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 `platodoom/voice_studio.py`
| Symbol | Exact Lines | Current Signature / Value | Reuse / Extension Role in Part 1 |
|---|---:|---|---|
| `VALID_VOICE_JOB_TYPES` | L118–123 | `("voice_design", "voice_synthesize", "voice_cleanup", "voice_lora_train")` | Extend with `"voice_transcribe"` (+ update `VALID_VOICE_ENGINES`, `VALID_SYNTHESIS_MODES`, `_COMPOUND_JOB_ALIASES` as needed). |
| `MINIMAX_H3_CLIP_TIERS` | L175–179 | `((5.0, 124), (10.0, 243), (15.0, 362))` | **Keep 2-tuple standalone structure intact for `films.py:23195`!** Add `MINIMAX_H3_CONTINUATION_CLIP_TIERS = ((4.25, 102), (6.375, 153), (8.5, 204), (10.625, 255), (12.75, 306))` and `MINIMAX_H3_ALL_CLIP_TIERS`. |
| `LIVE_VOICE_SESSION_STATES` | L182–192 | `("booting", "installing_deps", "downloading_models", "loading_model", "ready", "synthesizing", "cleaning_audio", "training_lora", "shutting_down")` | Add `"transcribing"` (synced with Notebook Cell 1) OR reuse `"cleaning_audio"` for `voice_transcribe`; note `films.py:23170` checks `active_job_id is not None` so adding `"transcribing"` keeps `is_busy=True` and passes `voice_studio.py` validation. |
| `validate_voxcpm2_request` | L981–1272 | `(payload: Mapping[str, Any]) -> Dict[str, Any]` | Extend with: (a) **BUG-01** `wire_prompt_text` non-CJK trailing space + trimmed persisted `prompt_text`; (b) **BUG-03** `2 * audio_patches` when `mode == "ultimate_clone"`; (c) **BUG-04** whitespace/newline collapsing on text & chunks; (d) `TRANSCRIPT_DURATION_MISMATCH` guard for `ultimate_clone` when `reference_duration_sec >= 6.0`. |
| `validate_qwen3_base_clone_request` | L2039–2262 | `(payload: Mapping[str, Any]) -> Dict[str, Any]` | Extend with: (a) **BUG-02** enforce & emit `"non_streaming_mode": True` (reject `False`); (b) `TRANSCRIPT_DURATION_MISMATCH` guard when `x_vector_only_mode == False` and `reference_duration_sec >= 6.0`. |
| `_resolve_optional_clip_tier` | L2347–2401 | `(*, target_clip_duration_sec=None, target_num_frames=None) -> Tuple[Optional[float], Optional[int]]` | Extend to accept both standalone (`5s/124f`, `10s/243f`, `15s/362f`) AND FS-042 continuation tiers (`4.25s/102f`, `6.375s[or 6.38s]/153f`, `8.5s/204f`, `10.625s[or 10.63s]/255f`, `12.75s/306f`), while keeping default `(None, None)`. |
| `validate_voice_studio_job_request` | L2404–2624 | `(payload: Mapping[str, Any]) -> Dict[str, Any]` | Extend to validate `job_type == "voice_transcribe"` (accepting `voice_id` and/or `source_gcs_path` under `voice_studio/` or `refs/voices/`, optional `apply_to_voice_meta: bool`, `language: Optional[str]`); preserve default `controllable_clone` when `voice_synthesize` omits `synthesis_mode` & prompt text. |
| `validate_voice_meta` | L2627–2812 | `(meta: Mapping[str, Any], *, require_timestamps: bool = False) -> Dict[str, Any]` | Keep exact 15-field schema (`duration_sec` already allows `3.0–30.0s`, supporting EC-16 28s voices). |
| `measure_wav_duration_exact` | L2873–2965 | `(data=None, *, sample_count=None, sample_rate=None, filename="audio.wav") -> Dict[str, Any]` | Reuse directly for exact unrounded WAV measurement after lock-time trimming and in clip-fit calculations. |
| `validate_dialogue_clip_duration` | L2968–3054 | `(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None) -> Dict[str, Any]` | **Preserve throwing behavior (`DIALOGUE_EXCEEDS_CLIP_DURATION`)** for strict Episode Studio / legacy `films.py` callers; add companion non-throwing `evaluate_clip_duration_compatibility(...)` supporting standalone + FS-042 continuation tiers. |
| `VoiceStudioGCSStore.create_job` | L3515–3651 | `(self, payload: Mapping[str, Any]) -> Dict[str, Any]` | Fix **BUG-03**: ALWAYS hydrate `refs/voices/<voice_id>/voice_meta.json` whenever `voice_id` is supplied (populating `reference_duration_sec`/`prompt_duration_sec`, `voice_meta_snapshot`, and `prompt_text`/`ref_text` when omitted), and support `voice_transcribe` `source_gcs_path` resolution from `voice_id`. |
| `VoiceStudioGCSStore.list_jobs` | L3767–3806 | `(self, *, limit: int = 50) -> Dict[str, Any]` | Reuse pattern (bounded `ThreadPoolExecutor(max_workers=8)`) inside new `list_dialogue_takes(...)`. |
| `VoiceStudioGCSStore.lock_voice_from_job` | L3893–4094 | `(self, job_id, *, voice_id, display_name, output_index=0, ref_text=None, language=None, default_character_ref=None, raw_upload_gcs_path=None, overwrite=False)` | Extend with optional `trim_start_sec: Optional[float] = None`, `trim_end_sec: Optional[float] = None`, `clear_previous_character_bindings: bool = True`, auto-fallback to `detected_transcript`/`detected_language` from `voice_cleanup`, and skip copying stale `.pt` when trimmed. |
| `VoiceStudioGCSStore.list_voices` | L4188–4206 | `(self) -> Dict[str, Any]` | Reuse inside `list_dialogue_takes` & one-to-one `default_character_ref` lookup (single `list_objects`, zero `head_object` calls). Optionally attach non-blocking `exceeds_legacy_h3_voice_ref_cap: bool` (`duration_sec > 15.0`) for EC-16 clarity. |
| `VoiceStudioGCSStore.update_voice_meta` | L4225–4263 | `(self, voice_id: str, updates: Mapping[str, Any]) -> Dict[str, Any]` | Extend with: (a) atomic invalidation of stale `qwen_prompt_{1b7,0b6}.pt` + clearing `qwen_prompt_model_size=None` whenever `ref_text` changes; (b) optional `clear_previous_character_bindings: bool = True` to enforce §3.1 one-to-one `default_character_ref` assignment (clearing prior owner via OCC CAS and returning `cleared_voice_ids`). |

### 3.2 `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (Cells 1–5)
| Cell & Symbol | Cell Line(s) | Current Behavior | Required Part 1 Edit |
|---|---:|---|---|
| **Cell 1:** `LIVE_VOICE_SESSION_STATES` | L59–69 | 9 states (`booting`..`shutting_down`) | Sync with `voice_studio.py` if adding `"transcribing"` (or map `voice_transcribe` -> `"cleaning_audio"` / `"transcribing"` consistently across both files). |
| **Cell 2:** `build_voice_studio_install_commands` / `verify_voice_studio_environment` | L108–404 | Pins `transformers==4.57.3`, `accelerate==1.12.0`, `torch>=2.5.0,<2.16` | **ZERO new pip packages!** Verify `WhisperProcessor` / `WhisperForConditionalGeneration` (or `transformers` Whisper classes) are natively available in `transformers==4.57.3` without touching install commands. |
| **Cell 3:** `ALLOWED_HF_MODEL_REPOS`, `DEFAULT_LAZY_HF_REPOS` | L13–29 | Only 4 TTS repos whitelisted | Add `WHISPER_ASR_MODEL_ID = "openai/whisper-small"` to `ALLOWED_HF_MODEL_REPOS` and `DEFAULT_LAZY_HF_REPOS` (do NOT add to `DEFAULT_EAGER_HF_REPOS` so cold boot & Cell 3 eager-staging test remain unchanged!). |
| **Cell 4:** `SingleResidencyModelManager` | L148–278 | Manages `voxcpm2`, `qwen3_tts_*` with `max_resident_models=1` on T4/L4 | Support unloading active TTS model before Whisper ASR (`unload_all(reason="whisper_asr")`) and cleanly unloading Whisper + `gc.collect()` + `torch.cuda.empty_cache()` immediately after transcription on `max_resident_models <= 1`. |
| **Cell 4:** *(New)* `transcribe_audio_whisper_small` / `WhisperASRAdapter` | *(insert near L805)* | **Missing** | Implement native `transformers==4.57.3` `openai/whisper-small` transcription (zero `cache_dir=`, `bfloat16`/`float16` on CUDA, 16 kHz mono WAV load via `ffmpeg` + stdlib/numpy without `torchcodec`, returns `detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id="openai/whisper-small"`, `asr_warning_code` (`ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`), and unloads immediately in `finally:` on T4/L4). |
| **Cell 4:** `clean_uploaded_voice_recording` | L749–804 | Runs dereverb -> denoise -> `master_and_trim_audio_ffmpeg`; returns audio metrics only | Keep `clean_uploaded_voice_recording` focused on audio hygiene (preserving existing `test_fs041_part2` unit tests), OR run auto-ASR cleanly right after mastering in Cell 5 `voice_cleanup` (with injectable `asr_fn` hook on `execute_single_voice_studio_job` / `run_voice_studio_worker_loop` so offline tests run deterministically!). |
| **Cell 4:** `VoxCPM2Adapter` (`load_model`, `load_and_verify_lora`, `disable_lora`, `synthesize`) | L998–1290 | Missing BUG-01 trailing space, BUG-04 prompt-cache whitespace normalization, BUG-05 `LoRAConfig` re-init | **BUG-01:** Add `format_voxcpm_wire_prompt_text_nb(prompt_text)` (single trailing `" "` for non-CJK) and pass to BOTH `build_prompt_cache` (L1173) and `model.generate` (L1259). **BUG-04:** Normalize newlines/whitespace (`re.sub(r"\s+", " ", ...)`) on every chunk before `generate_with_prompt_cache` AND `generate`. **BUG-05:** Read `<local_lora_dir>/lora_config.json`, detect if `self.model` lacks matching `LoRAConfig`, cleanly unload & re-init `VoxCPM.from_pretrained(..., load_denoiser=False, optimize=..., lora_config=LoRAConfig(...))` before calling `load_lora(...)`, and ensure `disable_lora()` cleanly reverts for `use_lora=False`. |
| **Cell 4:** `Qwen3TTSAdapter.synthesize_base_clone` | L1608–1746 | Calls `self.model.generate_voice_clone(...)` WITHOUT `non_streaming_mode=True` (L1716) | **BUG-02:** Explicitly pass `non_streaming_mode=True` into `self.model.generate_voice_clone(...)`. |
| **Cell 5:** `enforce_minimax_clip_duration_gate` & `execute_single_voice_studio_job` | L82–148, L157–746 | Throws `DIALOGUE_EXCEEDS_CLIP_DURATION` on standalone overflow (discards WAVs); no `voice_transcribe`; no auto-ASR in `voice_cleanup` | 1. Add FS-042 continuation tiers (`102f..306f`) + non-destructive `evaluate_minimax_clip_duration_fit(...)` returning structured `clip_fit` (`fits`, `excess_sec`, `recommended_tier_label`, `warning_code="DIALOGUE_EXCEEDS_TARGET_WINDOW"`). Never fail or discard standalone synthesis WAVs on overflow — ALWAYS upload & complete with `clip_fit` + job warnings. 2. In `voice_cleanup` (L466): run `openai/whisper-small` ASR on `cleaned.wav`, attach `detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id`, and non-fatal `ASR_EMPTY_TRANSCRIPT`/`ASR_UNAVAILABLE` warnings without corrupting `cleaned.wav`. 3. Add `elif job_type == "voice_transcribe":` handler: download `source_gcs_path` (or `refs/voices/<voice_id>/master_ref.wav`), run Whisper ASR, and when `apply_to_voice_meta=True` + `voice_id` + non-empty transcript, OCC CAS update `refs/voices/<voice_id>/voice_meta.json` (`ref_text`, `updated_at`, `qwen_prompt_model_size=None`) AND delete stale `qwen_prompt_1b7.pt` / `qwen_prompt_0b6.pt`! 4. Optionally measure/attach `measured_lufs` & `measured_true_peak_dbfs` on synthesized takes so `list_dialogue_takes` has live loudness telemetry. |

---

## 4. Required Code Edits, New Components & Exact Caller Impact

### 4.1 New Pure Helpers & Methods to Add in `platodoom/voice_studio.py`
1. **Constants:**
   - `WHISPER_ASR_MODEL_ID = "openai/whisper-small"`
   - `MINIMAX_H3_CONTINUATION_CLIP_TIERS = ((4.25, 102), (6.375, 153), (8.5, 204), (10.625, 255), (12.75, 306))`
   - `MINIMAX_H3_ALL_CLIP_TIERS` (labeled metadata table covering all 3 standalone + 5 FS-042 continuation tiers)
   - `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0`, `LATIN_MIN_WPS = 0.75`, `LATIN_MAX_WPS = 5.5`, `CJK_MIN_CPS = 1.2`, `CJK_MAX_CPS = 11.0`
   - `LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC = 15.0`
2. **`format_voxcpm_wire_prompt_text(prompt_text: str) -> str` (BUG-01 + BUG-04):**
   - Collapses internal newlines/repeated whitespace, preserves exact trimmed text in metadata, and appends a single ASCII space `" "` if non-empty and the last character is NOT CJK/CJK-punctuation (preventing `prompt_text + target_text` boundary token fusion).
3. **`normalize_voxcpm_text_whitespace(text: str) -> str` (BUG-04):**
   - Deterministically collapses `\r`, `\n`, and repeated whitespace to single spaces so single-take `generate()` and multi-take/chunk `generate_with_prompt_cache()` are bit-consistent.
4. **`evaluate_transcript_duration_sanity(transcript: str, reference_duration_sec: Optional[float]) -> Dict[str, Any]` & `validate_transcript_duration_sanity(...)` (EC-01, EC-02):**
   - Pure helper usable by `validate_voxcpm2_request`, `validate_qwen3_base_clone_request`, `create_job`, and Part 3 UI live pills.
   - Only enforces when `reference_duration_sec is not None and reference_duration_sec >= 6.0`.
   - Deterministically classifies Latin script (`latin_letters / total_letters >= 0.50` -> `words_per_sec` in `[0.75, 5.5]`) vs CJK / non-space-delimited scripts (`chars_per_sec` in `[1.2, 11.0]`). *(Design note for Planner: also handle space-delimited non-Latin alphabetic scripts like Cyrillic/Arabic gracefully so they aren't miscounted as CJK.)*
   - Fails fast (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`) with detected duration, word/char count, speaking rate, and both concrete remedies (switch to `VoxCPM2 Controllable` or run Auto-Transcribe / provide full verbatim transcript).
5. **`evaluate_clip_duration_compatibility(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None) -> Dict[str, Any]` (EC-04):**
   - Non-throwing companion to `validate_dialogue_clip_duration`.
   - When both targets are `None`: returns `{"fits": True, "gated": False, "warning_code": None, ...}`.
   - Supports all 3 standalone (`5s/124f`, `10s/243f`, `15s/362f`) AND all 5 FS-042 continuation tiers (`4.25s/102f`..`12.75s/306f`).
   - On overflow (`audio_duration_sec > round(target_sec - 0.15, 6)`): returns `{"fits": False, "excess_sec": ..., "recommended_clip_duration_sec": ..., "recommended_num_frames": ..., "recommended_tier_label": ..., "warning_code": "DIALOGUE_EXCEEDS_TARGET_WINDOW", "message": ...}` WITHOUT raising.
6. **`validate_voice_transcribe_request(payload: Mapping[str, Any]) -> Dict[str, Any]`:**
   - Validates `voice_id` and/or `source_gcs_path` (scoped strictly to `voice_studio/` or `refs/voices/`), `apply_to_voice_meta` (bool, requires `voice_id` when `True`), optional `language` hint, and `asr_model_id = "openai/whisper-small"`.
7. **`resolve_default_voice_for_character(voices: Sequence[Mapping[str, Any]], character_ref: str) -> Dict[str, Any]` (§3.1):**
   - Deterministically resolves the single authoritative voice for `refs/people/<file>`: picks the most recently `updated_at` voice if multiple legacy voices match, and returns an explicit non-silent `warning` + `duplicate_voice_ids` list whenever `len(matches) > 1`.
8. **`VoiceStudioGCSStore.list_dialogue_takes(self, *, voice_id=None, character_ref=None, q=None, limit=50) -> Dict[str, Any]` (§3.2):**
   - Queries completed `voice_synthesize` jobs, joins `list_voices()` display names & `default_character_ref`, emits all 17 required fields (`take_id` = `<job_id>:take_<NN>`, `job_id`, `take_index`, `gcs_object_path`, `preview_url`, `download_url`, `voice_id`, `voice_display_name`, `default_character_ref`, `engine`, `synthesis_mode`, `spoken_text`, `language`, `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `created_at`), and filters deterministically by `voice_id`, `character_ref`, `q`, and `limit`.
9. **Pure-stdlib WAV Excerpt Trimmer `_trim_pcm_wav_bytes(raw_wav, *, trim_start_sec, trim_end_sec)` for `lock_voice_from_job` (§2.1 #3):**
   - Zero heavy imports; validates `0.0 <= start < end <= src_dur` and `3.0 <= (end - start) <= 30.0`, slices exact PCM frames with click-free 10 ms edge fade, re-measures via `measure_wav_duration_exact`, and leaves zero-download `rewriteTo` untouched when `trim_start_sec is None and trim_end_sec is None`.

### 4.2 Legacy Test Assertions Requiring Clean Evolution
| Test File | Exact Line(s) | Current Legacy Assertion | Required Evolution in Part 1 |
|---|---:|---|---|
| `tests/test_fs041_part2_colab_voice_notebook.py` | L610–626 | `_FakeQwenModel.generate_voice_clone` signature omits `non_streaming_mode` | Accept `non_streaming_mode: bool = False`, record it in `self.clone_calls`, and assert `non_streaming_mode is True` (BUG-02). |
| `tests/test_fs041_part2_colab_voice_notebook.py` | L1966–2001 | Expects standalone `voice_synthesize` with `4.90s` vs `5.0s` tier to fail (`status == "failed"`, `error.code == "DIALOGUE_EXCEEDS_CLIP_DURATION"`, `outputs == []`) | Evolve to FS-043 §2.1 #2 / EC-04: job completes (`status == "completed"`), WAV is uploaded & preserved (`len(outputs) == 1`), `outputs[0]["clip_fit"]["fits"] is False`, `outputs[0]["clip_fit"]["warning_code"] == "DIALOGUE_EXCEEDS_TARGET_WINDOW"`, `recommended_clip_duration_sec == 10.0`. |
| `tests/test_fs041_part1_voice_studio_contracts_and_store.py` | L1200–1233 | Tests throwing `validate_dialogue_clip_duration(...)` raising `DIALOGUE_EXCEEDS_CLIP_DURATION` | **Keep intact!** (`validate_dialogue_clip_duration` remains the strict throwing validator used by `films.py` / Episode Studio; add new tests for non-destructive `evaluate_clip_duration_compatibility` in `tests/test_fs043_part1_voice_studio_hardening_and_asr.py`.) |
| `tests/test_fs041_part2_colab_voice_notebook.py` | L1813–1833, L1970–1979 | `j_vox`, `j_qbase`, `j_over` use `sir_aldric` (locked from a `4.0s` fake VoiceDesign take — `< 6.0s` sanity guard threshold, so unaffected!) | Verify no accidental `TRANSCRIPT_DURATION_MISMATCH` triggers on `< 6.0s` synthetic test fixtures; add explicit `>= 6.0s` fixtures in `test_fs043_part1` covering both passing & failing Latin/CJK speaking rates. |

---

## 5. First-Principles Physical Budgets & Acceptance Mapping (§8.1 & §9 #1)

| Budget / Invariant | Verified Target | Architectural Enforcement in Part 1 |
|---|---|---|
| **Whisper-small Dependencies** | **0** new pip packages; `transformers==4.57.3` & `accelerate==1.12.0` untouched | Native `transformers` `WhisperProcessor` + `WhisperForConditionalGeneration` in Notebook Cell 4; Cell 2 install commands untouched. |
| **Whisper-small Memory & NVMe** | `~970 MB` NVMe (`HF_HUB_CACHE`), `~1.1 GB` VRAM (`bf16`/`fp16`), `<= 2.5s` on L4 (`<= 5.0s` on T4) | Lazy staging via `ensure_hf_model_staged("openai/whisper-small")` (no `cache_dir=`); `unload_all(reason="whisper_asr")` before & explicit `del` + `gc.collect()` + `torch.cuda.empty_cache()` in `finally:` on `max_resident_models <= 1`. |
| **Local Mac Cold Import** | `<= 500 ms` cold import of `platodoom.voice_studio`; 0 heavy imports | Pure stdlib (`unicodedata`, `re`, `wave`, `struct`, `math`, `json`) in `platodoom/voice_studio.py`. |
| **BUG-01..BUG-05 Verification** | Zero boundary word fusion; `non_streaming_mode=True` on Qwen3 Base; always-hydrated `voice_meta` + `2x` `audio_patches` on Ultimate; normalized prompt-cache chunks; `LoRAConfig` re-init & clean `use_lora=False` revert | Covered by deterministic unit + fake-model + loopback GCS E2E tests in `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` and evolved `tests/test_fs041_part2_colab_voice_notebook.py`. |
| **Edge Cases EC-01..EC-04 & EC-16** | `TRANSCRIPT_DURATION_MISMATCH` (Latin + CJK), `ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE` non-silent warnings, non-destructive `clip_fit` overflow warning, `28s` (`>15s`) voices valid for Voice Studio synthesis | Verified directly with exact boundary cases (`6 words / 27.8s = 0.22 wps`, CJK `chars/sec`, silent WAV cleanup, `4.90s` vs `5s` & `15.04s` vs `10s`, `28.0s` voice lock & synthesis). |
