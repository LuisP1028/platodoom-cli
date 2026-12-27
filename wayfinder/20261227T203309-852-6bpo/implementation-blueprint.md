# Implementation Blueprint (Auto-Bridged Stage 2 for FS-043 Part 1 Run `20261227T203309-852-6bpo`)

## FS-043 PART 1 OF 4 Governance, Voice Studio Hardening & ASR Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`). Zero new pip dependencies for ASR (preserve `transformers==4.57.3`, `accelerate==1.12.0`, Python `< 3.14`, static `deep-filter` v0.5.6 intact); never fabricate placeholder transcripts on ASR failure; fail fast on transcript-vs-duration mismatch before GPU execution.
- **STRICT PART 1 SCOPE ONLY (`platodoom/voice_studio.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` & Part 1 pytest suites):**
  - **IN SCOPE:**
    1. **Native `openai/whisper-small` Auto-ASR on `voice_cleanup` & New `voice_transcribe` Job Type (§2.2, §8.1, EC-03):**
       - Add `voice_transcribe` to `VALID_VOICE_JOB_TYPES` in `platodoom/voice_studio.py` and Cell 5 dispatcher in `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, accepting `voice_id` or validated `source_gcs_path` (under `voice_studio/` or `refs/voices/`) plus optional `apply_to_voice_meta: bool`.
       - Implement native `transformers==4.57.3` `openai/whisper-small` ASR helper in Cell 4 (GPU `bfloat16`/`float16`, zero new pip packages, immediately unloading Whisper + freeing CUDA cache on T4/L4 `max_resident_models == 1`).
       - Run Whisper ASR automatically inside `run_voice_cleanup` on `cleaned.wav` and attach `detected_transcript`, `detected_language`, `detected_word_count`, and `asr_model_id: 'openai/whisper-small'` to the completed output; surface explicit `ASR_EMPTY_TRANSCRIPT` or `ASR_UNAVAILABLE` warning without crashing cleanup or inventing fake text.
       - In `voice_transcribe`, when `apply_to_voice_meta=True` and `voice_id` is supplied, atomically update `refs/voices/<voice_id>/voice_meta.json` `ref_text` and `updated_at`, and clear/invalidate stale cached `qwen_prompt_1b7.pt` metadata so mismatched prompts are never reused.
    2. **Deterministic Transcript-vs-Duration Sanity Guard (§2.2 #3, EC-01, EC-02):**
       - Enforce on `VoxCPM2 Ultimate` (`ultimate_clone`) and `Qwen3-TTS 1.7B-Base` ICL (`x_vector_only_mode=False`) whenever reference audio duration `>= 6.0s`.
       - Latin-script transcripts (`>= 50%` Latin letters): reject (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`) when `words_per_sec < 0.75` or `words_per_sec > 5.5`.
       - CJK/non-space-delimited scripts: reject (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`) when `chars_per_sec < 1.2` or `chars_per_sec > 11.0`.
       - Include detected duration, word/char count, computed rate, and concrete remediation advice (`VoxCPM2 Controllable` or `Auto-Transcribe`).
    3. **Non-Destructive Standalone Clip-Fit Indicators (§2.1 #2, EC-04):**
       - Default `target_clip_duration_sec` / `target_num_frames` to `None` on `voice_synthesize`.
       - Support standalone tiers (`5s/124f`, `10s/243f`, `15s/362f`) AND FS-042 chained extension tiers (`102f/4.25s`, `153f/6.38s`, `204f/8.50s`, `255f/10.63s`, `306f/12.75s`).
       - In BOTH `voice_studio.py` and `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, when synthesized audio exceeds an optional target window (`target_dur - 0.15s`), **persist all WAV outputs and complete the job (`status='completed'`)** with structured `clip_fit` warning metadata (`fits: False`, `excess_sec`, `recommended_tier_label`, `warning_code: 'DIALOGUE_EXCEEDS_TARGET_WINDOW'`) — NEVER fail/discard generated audio.
    4. **Five Audited Upstream Model-Contract Bug Fixes (§2.3 BUG-01..BUG-05):**
       - **BUG-01:** Ensure non-CJK `prompt_text` passed into `VoxCPM2` `ultimate_clone` (`generate` & `build_prompt_cache`) has a single trailing space `' '` so upstream `prompt_text + target_text` never fuses boundary words, while keeping trimmed `prompt_text` in persisted metadata.
       - **BUG-02:** Pass `non_streaming_mode=True` explicitly to `Qwen3TTSAdapter.synthesize_base_clone` `generate_voice_clone(...)`.
       - **BUG-03:** In `VoiceStudioGCSStore.create_job`, ALWAYS hydrate `voice_meta.json` (`duration_sec`, `ref_text`, `lora_gcs_prefix`) whenever `voice_id` is supplied (even if `prompt_text` was passed explicitly), and count `2 * audio_patches` in `ultimate_clone` prefix token accounting.
       - **BUG-04:** Normalize newlines (`\n -> ' '`) and collapse repeated spaces on every chunk before `tts_model.generate_with_prompt_cache(...)` to match `VoxCPM._generate`.
       - **BUG-05:** In `VoxCPM2Adapter`, load persisted `lora_config.json` from GCS and initialize/re-initialize `VoxCPM` with matching `LoRAConfig` before calling `load_lora(...)` (and cleanly disable/reset LoRA state when `use_lora=False`).
    5. **Dialogue Takes Store Query, Optional Lock Trim & Atomic Character Reassignment (§2.1 #3, §3.1–§3.2, EC-16):**
       - Add `VoiceStudioGCSStore.list_dialogue_takes(voice_id=..., character_ref=..., q=..., limit=...)` returning standardized take records (`take_id`, `job_id`, `take_index`, `gcs_object_path`, `voice_id`, `voice_display_name`, `default_character_ref`, `engine`, `synthesis_mode`, `spoken_text`, `language`, `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `created_at`).
       - Support optional `trim_start_sec` / `trim_end_sec` (resulting `3.0..30.0s`, real FFmpeg/soundfile trim) during `lock_voice_from_job`.
       - Support atomic one-to-one `default_character_ref` assignment (`clear_previous_owner=True` option on `update_voice_meta` / `lock_voice_from_job`).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `notebooks/MiniMax_H3_*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{2,3,4}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` verifying Whisper ASR cleanup & VRAM unload, `voice_transcribe` + stale `.pt` invalidation, `ASR_EMPTY_TRANSCRIPT`/`ASR_UNAVAILABLE` non-silent warnings, Latin & CJK `TRANSCRIPT_DURATION_MISMATCH` boundaries, non-destructive `clip_fit` overflow persistence across standalone + FS-042 `51m` tiers, BUG-01..BUG-05 regressions, `list_dialogue_takes` filtering, real FFmpeg lock trimming, and one-to-one `default_character_ref` reassignment — plus keep `tests/test_fs041_part1_voice_studio_contracts_and_store.py`, `tests/test_fs041_part2_colab_voice_notebook.py`, and `tests/test_colab_drive_notebook_sync.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_043.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T203309-852-6bpo/refined-specification.md`, `wayfinder/20261227T203309-852-6bpo/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T203309-852-6bpo/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-043 Part 1 of 4 (`architecture-planner`)

**Run ID:** `20261227T203309-852-6bpo`  
**Planner Branch:** `agent/architecture-planner-20261227T203309-852-6bpo`  
**Single-Owner Stage 3 Implementer:** `architecture-implementer` (zero parallel Stage 3 collision risk)  
**Scope Authority:** `functional_specification_043.md` (§1, §2.1–§2.3, §3.1 [`voice_meta` & one-to-one binding], §3.2 [`list_dialogue_takes` store], §8.1 [Whisper ASR & import budgets], `EC-01..EC-04`, `EC-16`, §9 #1 ONLY) + `wayfinder/20261227T203309-852-6bpo/refined-specification.md` + `wayfinder/20261227T203309-852-6bpo/codebase-map.md`.  
**Authoritative Glossary (`LANGUAGE.md`):** Strictly aligned with `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, and `{GCS Single Source of Truth}`.

---

## 1. Scope Boundaries & Backward-Compatibility Contracts

### 1.1 Exact Part 1 File Ownership (Direct Edit / Creation Scope)
| File | Action | Architectural Responsibility |
|---|---|---|
| `platodoom/voice_studio.py` | **Modify** | Pure-stdlib domain constants, Whisper ASR / `voice_transcribe` validator, BUG-01/02/03/04 validators, deterministic Latin/CJK transcript-duration sanity guard (`TRANSCRIPT_DURATION_MISMATCH`), non-destructive `evaluate_clip_duration_compatibility` + FS-042 `51m` continuation tiers, `resolve_default_voice_for_character`, `trim_wav_bytes_excerpt`, and `VoiceStudioGCSStore` evolutions (`create_job` BUG-03 hydration, `list_dialogue_takes`, optional trim on `lock_voice_from_job`, stale `.pt` invalidation & `clear_previous_owner` on `update_voice_meta`/`lock_voice_from_job`, EC-16 `>15s` non-blocking badge fields on `list_voices`). |
| `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` | **Modify** | 6-cell Colab GPU worker: Cell 1 `"transcribing"` state; Cell 3 lazy whitelist for `openai/whisper-small`; Cell 4 native `transformers==4.57.3` `transcribe_audio_whisper_small` (single-residency unload, zero `cache_dir=`, zero `torchcodec`, zero new pip deps), BUG-01/04/05 in `VoxCPM2Adapter`, BUG-02 (`non_streaming_mode=True`) in `Qwen3TTSAdapter`; Cell 5 auto-ASR in `voice_cleanup`, new `voice_transcribe` job + atomic `voice_meta.json` update & stale `.pt` deletion, non-destructive `evaluate_minimax_clip_duration_fit` across all synthesis branches, loudness telemetry (`measured_lufs`/`measured_true_peak_dbfs`), and deduplicated `job_warnings` commit. |
| `tests/test_fs041_part2_colab_voice_notebook.py` | **Evolve (2 surgical updates)** | (1) Update `_FakeQwenModel.generate_voice_clone` (L610–626) to accept/record `non_streaming_mode: bool = False` and assert `non_streaming_mode is True` (BUG-02); (2) Evolve L1966–2001 standalone overflow assertion (`4.90s` vs `5.0s`) from `status == "failed"` / `outputs == []` to FS-043 non-destructive `status == "completed"` + persisted WAV + `clip_fit.fits is False` / `DIALOGUE_EXCEEDS_TARGET_WINDOW` (EC-04). |
| `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` | **Create** | Exhaustive Part 1 unit + real-FFmpeg + fake-model + loopback GCS E2E verification suite covering Whisper ASR cleanup/unload, `voice_transcribe` + stale `.pt` invalidation, `ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`, Latin & CJK `TRANSCRIPT_DURATION_MISMATCH`, non-destructive `clip_fit` across standalone + FS-042 `51m` tiers, BUG-01..BUG-05 regressions, `list_dialogue_takes`, real FFmpeg lock trimming, one-to-one `default_character_ref` reassignment, EC-16 28s voice flow, and cold-import / dependency budgets. |

### 1.2 Strictly Deferred Files (DO NOT TOUCH in Part 1) & Live Compatibility Invariants
Part 1 MUST NOT modify `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `notebooks/MiniMax_H3_*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, or `/Users/diesel/desktop/mycastle`.

Because `platodoom/films.py` and `tests/test_fs041_part{1,3}_*.py` remain read-only during Part 1, `platodoom/voice_studio.py` MUST uphold these strict backward-compatibility contracts:
1. **`MINIMAX_H3_CLIP_TIERS` stays a 3-entry tuple of 2-tuples `((5.0, 124), (10.0, 243), (15.0, 362))`** so `for sec, frames in MINIMAX_H3_CLIP_TIERS` at `platodoom/films.py:23195` unpacks cleanly without edits. New continuation tiers live in `MINIMAX_H3_CONTINUATION_CLIP_TIERS` and `MINIMAX_H3_ALL_CLIP_TIERS`.
2. **`validate_dialogue_clip_duration(...)` preserves its throwing contract (`DIALOGUE_EXCEEDS_CLIP_DURATION`)** for `platodoom/films.py:23241,27143,27192` and `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1200–1233`. Non-destructive standalone clip-fit evaluation lives in the new companion `evaluate_clip_duration_compatibility(...)` (and Cell 5 `evaluate_minimax_clip_duration_fit(...)`).
3. **All new parameters on `lock_voice_from_job`, `save_structured_voice`, and `update_voice_meta` are strictly optional keyword arguments with backward-compatible defaults**, so existing callers in `platodoom/films.py:24143,27506` and `test_fs041_part{1,2,3}` continue passing untouched.
4. **Bundle parity (`platodoom/bundle.py` 182 entries):** Part 1 adds zero new runtime modules under `platodoom/` or `notebooks/` (only a new test file under `tests/`), keeping `tests/test_colab_drive_notebook_sync.py` and bundle manifest parity 100% green.
5. **Notebook structural & forbidden-pattern invariants (`tests/test_fs041_part2_colab_voice_notebook.py:697–732`):**
   - Exactly 6 cells (`markdown`, `code` x5) with IDs `voice_studio_overview`, `voice_studio_cell_1_gcs_hw`, `voice_studio_cell_2_deps`, `voice_studio_cell_3_weights`, `voice_studio_cell_4_engines`, `voice_studio_cell_5_worker`, `"outputs": []`, `"execution_count": null`, valid Python AST per code cell, `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` guard per code cell, all 7 `@param` lines in Cell 1 preserved, and zero hardcoded secrets.
   - Zero occurrences anywhere in the notebook of: `pip install voxcpm`, `load_denoiser=True`, `sft_12hz`, `cache_dir=` inside any `from_pretrained(...)`/`snapshot_download(...)` call, `flash-attn`/`flash_attn`, `torchcodec`, `wetext`, `kaldifst`, `ngrok`, `cloudflared`, `modelscope`.

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 End-to-End Runtime Dataflow (`{GCS Single Source of Truth}`)

```mermaid
flowchart TD
    subgraph Local["Local Mac Engine (platodoom/voice_studio.py — Pure Stdlib <= 500ms Cold Import)"]
        V["Unified Request & Contract Validators\n- validate_voice_studio_job_request\n- validate_voxcpm2_request (BUG-01/03/04)\n- validate_qwen3_base_clone_request (BUG-02)\n- validate_voice_transcribe_request\n- evaluate_transcript_duration_sanity (EC-01/02)\n- evaluate_clip_duration_compatibility (EC-04)"]
        S["VoiceStudioGCSStore\n- create_job (BUG-03 full voice_meta hydration)\n- list_dialogue_takes (1 list voices + bounded pool)\n- lock_voice_from_job (rewriteTo OR FFmpeg excerpt trim)\n- update_voice_meta (OCC CAS + stale .pt delete + clear_previous_owner)\n- list_voices (EC-16 >15s non-blocking metadata)"]
        V --> S
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        U["voice_studio/uploads/<upload_id>/<file>"]
        J["voice_studio/jobs/<job_id>/job.json + outputs/*"]
        I["voice_studio/inbox/<job_id>.json (FIFO)"]
        R["refs/voices/<voice_id>/\n  master_ref.wav\n  voice_meta.json (15 fields, committed LAST)\n  qwen_prompt_{1b7,0b6}.pt (deleted on ref_text change)\n  lora/{lora_weights.safetensors, lora_config.json}"]
    end

    subgraph Colab["Colab GPU Worker (notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb)"]
        C3["Cell 3: NVMe HF Cache (HF_HUB_CACHE)\nEager: VoxCPM2, Qwen3-VoiceDesign\nLazy: Qwen3-Base-{1.7B,0.6B}, openai/whisper-small"]
        C4_ASR["Cell 4: transcribe_audio_whisper_small\nNative transformers==4.57.3 (0 new pips)\nUnload TTS -> bf16/fp16 -> FFmpeg 16k PCM -> Unload VRAM"]
        C4_VOX["Cell 4: VoxCPM2Adapter\nBUG-01 wire_prompt_text trailing ' '\nBUG-04 whitespace collapse on chunks\nBUG-05 LoRAConfig re-init & disable_lora revert"]
        C4_QWEN["Cell 4: Qwen3TTSAdapter\nBUG-02 explicit non_streaming_mode=True"]
        C5["Cell 5: execute_single_voice_studio_job\n- voice_cleanup -> clean + auto-ASR (non-fatal warnings)\n- voice_transcribe -> ASR + OCC voice_meta & .pt delete\n- voice_design / voice_synthesize -> non-destructive clip_fit\n- Topological commit: outputs -> job.json -> delete inbox"]
        C3 --> C4_ASR
        C3 --> C4_VOX
        C3 --> C4_QWEN
        C5 --> C4_ASR
        C5 --> C4_VOX
        C5 --> C4_QWEN
    end

    S -- "1. get_json(voice_meta) + head_object(refs)\n2. put job.json -> put inbox" --> J
    S --> I
    S <--> R
    U --> C5
    I -- "FIFO OCC CAS Claim" --> C5
    R -- "Download ref / LoRA / master_ref" --> C5
    C5 -- "Upload WAVs / Update job.json / Delete stale .pt" --> J
    C5 -- "OCC CAS update voice_meta & delete stale .pt" --> R
```

### 2.2 Core State Transitions & Fail-Fast Project Logic

1. **Always-Hydrate `create_job` + Fail-Fast Transcript Sanity Gate (BUG-03 + EC-01 + EC-02):**
   - Structural validation runs FIRST with **0 GCS roundtrips** (rejects non-mapping payloads, `QWEN_SFT_PROHIBITED`, unknown `job_type`, malformed `voice_id`).
   - Whenever `voice_id` is supplied (on ANY job type: `voice_synthesize`, `voice_transcribe`, `voice_lora_train`), `create_job` performs ONE `gcs.get_json(f"refs/voices/{vid}/voice_meta.json")` read — **even if the caller explicitly provided `prompt_text` or `ref_text`** (eliminating BUG-03!).
   - Hydration rules from `meta_doc`:
     - Always inject `reference_duration_sec` and `prompt_duration_sec` from `meta_doc["duration_sec"]` (when omitted by caller).
     - Inject `prompt_text` / `ref_text` from `meta_doc["ref_text"]` **ONLY** when omitted by caller AND the job mode actually accepts a reference transcript (`ultimate_clone` or Qwen3 `voice_clone` with `x_vector_only_mode` not `True`). **Never** inject `prompt_text` into `controllable_clone` or `voice_design` (which forbid `prompt_text` with `INVALID_VOXCPM_MODE_CONFLICT`).
     - If `use_lora is True` and `lora_gcs_prefix` is omitted: inject `meta_doc["lora_gcs_prefix"]` when `meta_doc.get("has_lora")` is True, or fail fast (`HTTP 400`, `LORA_NOT_AVAILABLE`). Never inject `lora_gcs_prefix` when `use_lora` is `False`/omitted.
     - If `job_type == "voice_transcribe"` and `source_gcs_path` is omitted: default `source_gcs_path = f"refs/voices/{vid}/master_ref.wav"`.
     - Attach lightweight `voice_meta_snapshot` (`voice_id`, `display_name`, `origin`, `duration_sec`, `default_character_ref`, `has_lora`) onto `job_doc`.
   - Next, `validate_voice_studio_job_request(effective_payload)` runs **before** any GCS writes:
     - For `VoxCPM2` `ultimate_clone`: counts `2 * ceil(audio_dur * 6.25)` audio patches (`ref_audio_feat` + `prompt_audio_feat`, BUG-03), normalizes whitespace (BUG-04), produces `wire_prompt_text` with single non-CJK trailing `" "` while keeping `prompt_text` trimmed (BUG-01), and runs `validate_transcript_duration_sanity(prompt_text, audio_dur)` whenever `audio_dur >= 6.0` (EC-01/EC-02).
     - For `Qwen3-TTS` Base `voice_clone`: enforces `non_streaming_mode=True` (BUG-02) and runs `validate_transcript_duration_sanity(ref_text, audio_dur)` whenever `x_vector_only_mode is False` and `audio_dur >= 6.0`.
   - Next, `create_job` verifies every referenced GCS object exists via `head_object()`. As a defense-in-depth safeguard for flat `refs/voices/<file>` references (without structured `voice_id`), if `reference_duration_sec` was still unknown and `head_object(ref_path)` exposes `metadata.duration_sec >= 6.0`, `create_job` runs `validate_transcript_duration_sanity` before writing `job.json` or `inbox/`.
   - Only after ALL gates pass does `create_job` commit `job.json` (`if_generation_match=0`) FIRST and `inbox/<job_id>.json` (`if_generation_match=0`) SECOND.

2. **Automatic Whisper ASR on `voice_cleanup` & On-Demand `voice_transcribe` (EC-03):**
   - `voice_cleanup`: runs dereverb -> denoise -> FFmpeg mastering to produce `cleaned.wav` -> measures exact WAV duration -> runs `transcribe_audio_whisper_small(cleaned_local, ...)` -> uploads `cleaned.wav` -> attaches `detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id: "openai/whisper-small"`, and `asr_warning_code` (`None` | `"ASR_EMPTY_TRANSCRIPT"` | `"ASR_UNAVAILABLE"`) to `outputs[0]`.
   - **Fault Isolation:** Inside `voice_cleanup`, if Whisper returns empty text or cannot load/run, `cleaned.wav` is STILL uploaded and the job completes (`status == "completed"`) with `detected_transcript == ""` (NEVER placeholder text) and an explicit warning appended to `job["warnings"]`.
   - `voice_transcribe`: downloads `source_gcs_path` -> runs `transcribe_audio_whisper_small` -> if `ASR_UNAVAILABLE`, fails fast with `VoiceStudioJobError("ASR_UNAVAILABLE", ...)` (never silently pretending transcription succeeded) -> if `ASR_EMPTY_TRANSCRIPT`, completes with `detected_transcript == ""`, `voice_meta_updated == False` (NEVER overwrites `voice_meta.json` with empty text!), and explicit warning -> if non-empty transcript AND `apply_to_voice_meta is True` AND `voice_id` is set:
     1. Atomically updates `refs/voices/<voice_id>/voice_meta.json` via OCC CAS (`ref_text = detected_transcript`, `qwen_prompt_model_size = None`, `updated_at = now_iso`; updates `language` only if existing `language` is empty or `"Auto"` and `detected_language` is concrete).
     2. Deletes stale cached Qwen3 prompts `refs/voices/<voice_id>/qwen_prompt_1b7.pt` and `refs/voices/<voice_id>/qwen_prompt_0b6.pt` (`ignore_missing=True`) so a `.pt` built from a prior mismatched `ref_text` can NEVER be reused.

3. **Non-Destructive Standalone Clip-Fit Evaluation (EC-04):**
   - `target_clip_duration_sec` and `target_num_frames` default to `None` on `voice_synthesize` / `voice_design`.
   - When provided (any of the 3 standalone tiers or 5 FS-042 `51m` continuation tiers), Cell 5 evaluates `clip_fit = evaluate_minimax_clip_duration_fit(...)` for every generated take.
   - Even when `clip_fit["fits"] is False`, Cell 5 **NEVER raises or discards audio**: it uploads every WAV to `voice_studio/jobs/<job_id>/outputs/take_NN.wav`, attaches `clip_fit` to the output record, appends a `DIALOGUE_EXCEEDS_TARGET_WINDOW` warning to `job["warnings"]`, and completes the job (`status == "completed"`).

4. **Lock-Time Excerpt Trimming, Stale `.pt` Invalidation & One-to-One `default_character_ref` Reassignment:**
   - `lock_voice_from_job`:
     - When `trim_start_sec is None and trim_end_sec is None`: preserves zero-download server-side GCS `rewriteTo` copy.
     - When either trim bound is supplied: validates `[start, end]` and resulting duration `[3.0, 30.0]s` fail-fast -> downloads source WAV -> trims via real local `ffmpeg` (with 10 ms edge fades; pure-stdlib PCM16 fallback only if `ffmpeg` binary is absent) -> re-measures exact duration -> uploads trimmed `master_ref.wav` -> skips copying stale `qwen_prompt_*.pt` (`qwen_prompt_model_size = None`) -> commits `voice_meta.json` LAST.
     - Auto-populates `ref_text` from `target_out.get("ref_text") or target_out.get("detected_transcript") or j_params.get("text") or ""` and `language` from `target_out.get("language") or target_out.get("detected_language") or j_params.get("language") or "English"`.
   - `update_voice_meta`:
     - Whenever `ref_text` changes (compared against `curr["ref_text"]`), atomically clears `qwen_prompt_model_size = None` inside the OCC CAS commit and deletes `qwen_prompt_1b7.pt` & `qwen_prompt_0b6.pt` immediately after CAS commit.
   - One-to-one `default_character_ref` (`clear_previous_owner=True` on `update_voice_meta`, `lock_voice_from_job`, `save_structured_voice`):
     - Commits the new owner's `voice_meta.json` FIRST (zero orphaned-character window if validation/CAS fails), then lists structured voices and atomically clears `default_character_ref = None` via OCC CAS on every other `voice_id != vid` still claiming that exact `character_ref` (re-verifying ownership inside the CAS mutator so concurrent reassignments to a third character are never clobbered).

---

## 3. Discrete Modules, Constants & Function Responsibilities

### 3.1 Module 1: `platodoom/voice_studio.py`

#### 3.1.1 New & Updated Constants (Section A)
| Symbol | Exact Value / Shape | Contract |
|---|---|---|
| `WHISPER_ASR_MODEL_ID` | `"openai/whisper-small"` | Canonical MIT 244M ASR model ID (native `transformers==4.57.3`, 0 new pip deps). |
| `VALID_VOICE_JOB_TYPES` | `("voice_design", "voice_synthesize", "voice_cleanup", "voice_lora_train", "voice_transcribe")` | Adds `"voice_transcribe"`. |
| `VALID_VOICE_ENGINES` | `("voxcpm2", "qwen3_tts", "audio_hygiene", "whisper_asr")` | Adds `"whisper_asr"`. |
| `VALID_SYNTHESIS_MODES` | `("voice_design", "controllable_clone", "ultimate_clone", "voice_clone", "audio_cleanup", "lora_train", "transcribe")` | Adds `"transcribe"`. |
| `_COMPOUND_JOB_ALIASES` | Existing 7 entries + `"whisper_transcribe": ("voice_transcribe", "whisper_asr", "transcribe")` | Keeps all legacy aliases intact. |
| `LIVE_VOICE_SESSION_STATES` | Existing 9 states + `"transcribing"` | Synced identically with Notebook Cell 1. |
| `MINIMAX_H3_CLIP_TIERS` | `((5.0, 124), (10.0, 243), (15.0, 362))` | **UNCHANGED 2-tuple shape** for `platodoom/films.py:23195`. |
| `MINIMAX_H3_CONTINUATION_CLIP_TIERS` | `((4.25, 102), (6.375, 153), (8.5, 204), (10.625, 255), (12.75, 306))` | Exact FS-042 `51m` continuation tiers (`m = 2..6` @ 24 fps). |
| `MINIMAX_H3_ALL_CLIP_TIERS` | Tuple of 8 immutable dicts (`mode`, `duration_sec`, `num_frames`, `max_audio_sec`, `label`, `aliases_sec`) | Full catalog covering all 3 standalone (`5s/124f`, `10s/243f`, `15s/362f`) + 5 continuation (`4.25s/102f`, `6.375s[6.38s]/153f`, `8.5s/204f`, `10.625s[10.63s]/255f`, `12.75s/306f`) tiers. |
| `TRANSCRIPT_SANITY_MIN_DURATION_SEC` | `6.0` | Minimum reference duration for `TRANSCRIPT_DURATION_MISMATCH` enforcement. |
| `TRANSCRIPT_LATIN_MIN_WPS` / `TRANSCRIPT_LATIN_MAX_WPS` | `0.75` / `5.5` | Speaking-rate bounds for Latin & space-delimited scripts. |
| `TRANSCRIPT_CJK_MIN_CPS` / `TRANSCRIPT_CJK_MAX_CPS` | `1.2` / `11.0` | Character-rate bounds for CJK / non-space-delimited scripts. |
| `LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC` | `15.0` | Non-blocking threshold for EC-16 legacy `<Audio 1..3>` badge. |

#### 3.1.2 Pure Helpers & Validators in `platodoom/voice_studio.py`
1. **`normalize_voxcpm_text_whitespace(text: str) -> str` (BUG-04):**
   - **Input:** Raw string `text`.
   - **Logic:** Replaces `\r\n`, `\r`, `\n`, `\t`, and all runs of Unicode whitespace with a single ASCII space `" "`, stripped at both ends (`re.sub(r"\s+", " ", str(text or "")).strip()`).
   - **Output:** Normalized single-line string.
   - **Callers:** `format_voxcpm_wire_text`, `format_voxcpm_wire_prompt_text`, `validate_voxcpm2_request`.

2. **`format_voxcpm_wire_prompt_text(prompt_text: Optional[str]) -> Optional[str]` (BUG-01 + BUG-04):**
   - **Input:** `prompt_text: Optional[str]`.
   - **Logic:**
     - If `None` or blank after `normalize_voxcpm_text_whitespace`, return `None`.
     - Let `clean = normalize_voxcpm_text_whitespace(prompt_text)`.
     - Inspect final character `last = clean[-1]`. If `last` is a Chinese/Japanese ideograph, Hiragana, Katakana, or CJK/Fullwidth punctuation (`\u3000-\u30ff`, `\u3400-\u4dbf`, `\u4e00-\u9fff`, `\uf900-\ufaff`, `\uff00-\uffef`, `\U00020000-\U0002ebef`), return `clean` as-is (no trailing space).
     - Otherwise (Latin, Hangul, Cyrillic, Arabic, digits, ASCII punctuation `.!?,;:'")`), return `clean + " "` (exactly ONE trailing ASCII space so upstream `prompt_text + target_text` never fuses boundary words like `democratsStarling`).
   - **Output:** Wire-safe `prompt_text` string or `None`. Note: persisted `params["prompt_text"]` remains exact trimmed `clean` (no trailing space); `params["wire_prompt_text"]` carries the wire string.

3. **`evaluate_transcript_duration_sanity(transcript: str, reference_duration_sec: Optional[float]) -> Dict[str, Any]` & `validate_transcript_duration_sanity(transcript: str, reference_duration_sec: Optional[float]) -> Dict[str, Any]` (EC-01, EC-02):**
   - **Input:** `transcript: str`, `reference_duration_sec: Optional[float]`.
   - **Logic:**
     - Strip `[...]` inline tags and `{...}` phoneme overrides; normalize whitespace.
     - Classify letters using pure-stdlib `unicodedata`:
       - `latin_letters`: `ch.isalpha()` and `"LATIN"` in `unicodedata.name(ch, "")`.
       - `cjk_chars`: codepoints in Han (`\u3400-\u4dbf`, `\u4e00-\u9fff`, `\uf900-\ufaff`, `\U00020000-\U0002ebef`), Hiragana (`\u3040-\u309f`), Katakana (`\u30a0-\u30ff`, `\u31f0-\u31ff`), Hangul (`\uac00-\ud7af`, `\u1100-\u11ff`, `\u3130-\u318f`).
       - `total_letters`: all `ch.isalpha()`.
     - Script mode:
       - If `total_letters > 0 and (latin_letters / total_letters) >= 0.50`: `script_class = "latin"`, `unit = "words_per_sec"`, `count = len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", plain))`, bounds `[0.75, 5.5]`.
       - Else if `cjk_chars > 0 and (cjk_chars / max(1, total_letters)) >= 0.50`: `script_class = "cjk"`, `unit = "chars_per_sec"`, `count = sum(1 for ch in plain if ch.isalnum())`, bounds `[1.2, 11.0]`.
       - Else (space-delimited non-Latin like Russian/Arabic vs non-space scripts like Thai): if `len(plain.split()) <= 2 and total_letters >= 10`, use `script_class = "non_space_other"`, `unit = "chars_per_sec"`, bounds `[1.2, 11.0]`; otherwise `script_class = "alphabetic_other"`, `unit = "words_per_sec"`, bounds `[0.75, 5.5]`.
     - If `reference_duration_sec is None` or `not math.isfinite(float(reference_duration_sec))` or `float(reference_duration_sec) < 6.0`:
       - Return `{"ok": True, "enforced": False, "code": None, "reference_duration_sec": ..., "script_class": ..., "unit": ..., "count": count, "rate": round(count / dur, 4) if dur > 0 else None, "min_rate": min_r, "max_rate": max_r, "message": None}`.
     - Compute `rate = float(count) / float(dur)`.
     - If `min_r <= rate <= max_r`: return `"ok": True, "enforced": True, "code": None, ...`.
     - Else: return `"ok": False, "enforced": True, "code": "TRANSCRIPT_DURATION_MISMATCH", "direction": "too_short" if rate < min_r else "too_long", "message": ...` explicitly reporting detected duration, count (`words` or `chars`), computed rate, valid range, and BOTH remedies: **(a) switch to `VoxCPM2 Controllable` (no transcript required), or (b) run `Auto-Transcribe` / provide the full verbatim transcript of the entire reference clip (`0.0s` to end)**.
   - **`validate_transcript_duration_sanity`** calls `evaluate_transcript_duration_sanity` and raises `FilmsValidationError("TRANSCRIPT_DURATION_MISMATCH", res["message"], status_code=400, details=res)` whenever `not res["ok"]`.

4. **`_resolve_optional_clip_tier(*, target_clip_duration_sec=None, target_num_frames=None) -> Tuple[Optional[float], Optional[int]]` (Extended):**
   - **Input:** Optional `target_clip_duration_sec` (float/int) and/or `target_num_frames` (int).
   - **Logic:**
     - If both `None`, return `(None, None)`.
     - Accepts all 3 standalone tiers (`5.0/124`, `10.0/243`, `15.0/362`) AND all 5 FS-042 continuation tiers (`4.25/102`, `6.375/153`, `8.5/204`, `10.625/255`, `12.75/306`), plus 2-decimal rounded UI aliases `6.38 -> (6.375, 153)` and `10.63 -> (10.625, 255)` (matching tolerance `1e-6`).
     - Rejects unknown or conflicting `(sec, frames)` combinations with `FilmsValidationError("INVALID_CLIP_DURATION", ..., status_code=400)`.
   - **Output:** `(canonical_sec, canonical_frames)`.

5. **`evaluate_clip_duration_compatibility(audio_duration_sec: float, *, target_clip_duration_sec: Optional[float] = None, target_num_frames: Optional[int] = None) -> Dict[str, Any]` (EC-04 — Non-Throwing):**
   - **Input:** Positive finite `audio_duration_sec`; optional `target_clip_duration_sec` / `target_num_frames` (defaults to `None` = ungated!).
   - **Logic:**
     - Validates `audio_duration_sec` is positive finite float (raises `INVALID_AUDIO_FORMAT` on invalid number).
     - Resolves target via `_resolve_optional_clip_tier(...)`.
     - If ungated `(None, None)`: returns `{"ok": True, "gated": False, "fits": True, "audio_duration_sec": dur, "target_clip_duration_sec": None, "target_num_frames": None, "target_tier_mode": None, "target_tier_label": None, "max_allowed_sec": None, "safety_margin_sec": 0.15, "excess_sec": 0.0, "headroom_sec": None, "recommended_clip_duration_sec": None, "recommended_num_frames": None, "recommended_tier_label": None, "warning_code": None, "message": None}`.
     - Computes `max_allowed = round(target_sec - 0.15, 6)`.
     - If `dur <= max_allowed`: returns `fits=True`, `excess_sec=0.0`, `headroom_sec=round(max_allowed - dur, 6)`, `warning_code=None`.
     - If `dur > max_allowed`: finds smallest larger tier in same tier family (`standalone` vs `continuation`) where `dur <= round(t_sec - 0.15, 6)`; if none in continuation fits and `dur <= 14.85`, falls back to suggesting standalone `15s (362f)` or `"Split across chained clips"`; if `dur > 14.85`, sets `recommended_clip_duration_sec=None`, `recommended_num_frames=None`, `recommended_tier_label="Split across chained clips"`.
     - Returns `{"ok": True, "gated": True, "fits": False, ..., "excess_sec": round(dur - max_allowed, 6), "headroom_sec": 0.0, "recommended_clip_duration_sec": rec_sec, "recommended_num_frames": rec_frames, "recommended_tier_label": rec_label, "warning_code": "DIALOGUE_EXCEEDS_TARGET_WINDOW", "message": ...}` **WITHOUT raising**.
   - **`validate_dialogue_clip_duration`** retains its exact throwing behavior (`DIALOGUE_EXCEEDS_CLIP_DURATION`, default `5.0s` when both target args are `None`) for legacy `films.py` & Episode Studio hard gates, delegating tier resolution to the updated `_resolve_optional_clip_tier`.

6. **`validate_voxcpm2_request(payload: Mapping[str, Any]) -> Dict[str, Any]` (BUG-01, BUG-03, BUG-04, EC-01/02):**
   - Normalize `target_text` via `normalize_voxcpm_text_whitespace` for wire paths (`wire_text`, `chunks`, `wire_chunks`) while preserving clean trimmed `text`.
   - Compute `prompt_text = normalize_voxcpm_text_whitespace(raw_prompt_text)` (trimmed, persisted) and `wire_prompt_text = format_voxcpm_wire_prompt_text(prompt_text)` (trailing `" "` for non-CJK, BUG-01).
   - **BUG-03:** Compute `audio_dur = max(prompt_duration_sec, reference_duration_sec)` (positive finite floats). Compute `base_audio_patches = int(math.ceil(audio_dur * VOXCPM2_LM_PATCH_HZ)) if audio_dur > 0 else 0`. Set `effective_audio_patches = (2 * base_audio_patches) if mode == "ultimate_clone" else (base_audio_patches if mode == "controllable_clone" else 0)`. Compute `estimated_prefix_tokens = effective_audio_patches + max(1, int(math.ceil(text_chars / 2.0)))` (when `estimated_prefix_tokens` is not explicitly overridden).
   - **EC-01/EC-02:** When `mode == "ultimate_clone"` and `audio_dur >= TRANSCRIPT_SANITY_MIN_DURATION_SEC`, invoke `validate_transcript_duration_sanity(prompt_text, audio_dur)`.
   - Include `"wire_prompt_text": wire_prompt_text`, `"reference_duration_sec": audio_dur if audio_dur > 0 else None`, `"audio_patches": effective_audio_patches` in returned dict.

7. **`validate_qwen3_base_clone_request(payload: Mapping[str, Any]) -> Dict[str, Any]` (BUG-02, EC-01/02):**
   - **BUG-02:** Validate `raw_ns = payload.get("non_streaming_mode", True)`. If `raw_ns is not True`, fail fast with `FilmsValidationError("QWEN_STREAMING_MODE_UNSUPPORTED", ..., status_code=400)`. Emit `"non_streaming_mode": True` in returned dict.
   - **EC-01/EC-02:** Extract `audio_dur` from `reference_duration_sec` / `prompt_duration_sec`. When `not raw_xvec` (ICL mode) and `audio_dur >= TRANSCRIPT_SANITY_MIN_DURATION_SEC`, invoke `validate_transcript_duration_sanity(ref_text, audio_dur)`.
   - Include `"reference_duration_sec": audio_dur if audio_dur > 0 else None` in returned dict.

8. **`validate_voice_transcribe_request(payload: Mapping[str, Any]) -> Dict[str, Any]` (NEW):**
   - **Inputs:** `voice_id` (optional str), `source_gcs_path` (optional str), `apply_to_voice_meta` (optional bool, default `False`), `language` (optional str | None, default `None`).
   - **Validation:**
     - Validate `voice_id` if present.
     - Resolve `source_gcs_path`: if omitted and `voice_id` is set, default to `build_structured_voice_paths(voice_id)["master_ref"]`. If still missing, raise `FilmsValidationError("MISSING_TRANSCRIBE_SOURCE", ..., status_code=400)`.
     - Validate `source_gcs_path` via `validate_voice_media_proxy_path` (strictly under `voice_studio/` or `refs/voices/`; traversal -> 400 `INVALID_MEDIA_PATH`, outside prefix -> 403 `FORBIDDEN_MEDIA_PATH`).
     - Validate `apply_to_voice_meta` is bool; if `True` and `voice_id is None`, raise `FilmsValidationError("MISSING_VOICE_ID_FOR_META_UPDATE", ..., status_code=400)`.
     - Validate optional `language`: `None` / `""` / `"auto"` -> `None`; accept canonical `QWEN3_TTS_LANGUAGES` or 2-letter ISO-639-1 codes (`en`, `zh`, `ja`, `ko`, `fr`, `de`, `es`, `it`, `pt`, `ru`, `ar`) normalized cleanly; reject invalid non-string / control chars with `INVALID_LANGUAGE`.
   - **Output:** `{"asr_model_id": WHISPER_ASR_MODEL_ID, "voice_id": voice_id, "source_gcs_path": src_path, "apply_to_voice_meta": bool(apply_to_voice_meta), "language": eff_lang, "warnings": []}`.

9. **`validate_voice_studio_job_request(payload: Mapping[str, Any]) -> Dict[str, Any]` (Extended):**
   - Adds `voice_transcribe` routing (`engine = raw_eng or "whisper_asr"`, rejects other engines with `INVALID_ENGINE`, `synthesis_mode = "transcribe"`).
   - Preserves default `controllable_clone` when `job_type == "voice_synthesize"`, `engine == "voxcpm2"`, and `synthesis_mode`/`prompt_text`/`prompt_wav_path` are omitted (§2.1 #1).
   - Preserves default `target_clip_duration_sec = None` / `target_num_frames = None` (§2.1 #2).

10. **`resolve_default_voice_for_character(voices: Sequence[Mapping[str, Any]], character_ref: str) -> Dict[str, Any]` (NEW — §3.1):**
    - Validates `character_ref` against `_SAFE_PEOPLE_REF_RE` (`refs/people/<file>`).
    - Filters `voices` where `default_character_ref == character_ref`.
    - Sorts matches by `(_parse_utc_iso_epoch(v.get("updated_at")) or 0.0, str(v.get("voice_id") or ""))` descending.
    - Returns `{"character_ref": character_ref, "voice": winner, "voice_id": winner_vid, "duplicate_voice_ids": dup_vids, "warning": non_silent_warning_or_None}`.

11. **`build_voice_studio_media_url(gcs_object_path: str, *, download: bool = False) -> str` (NEW — Pure URL Helper):**
    - Matches `platodoom/films.py:23054` verbatim: `/api/voice-studio/media?path=<quote(path, safe='')>[&download=1]`.

12. **`trim_wav_bytes_excerpt(raw_wav: bytes, *, trim_start_sec: Optional[float] = None, trim_end_sec: Optional[float] = None, target_sample_rate: Optional[int] = None, ffmpeg_bin: Optional[str] = None) -> Dict[str, Any]` (NEW — §2.1 #3):**
    - Validates `raw_wav` via `measure_wav_duration_exact`, resolves `eff_start` / `eff_end`, fails fast with `INVALID_TRIM_RANGE` (`HTTP 400`) if `eff_start < 0`, `eff_end <= eff_start`, `eff_end > src_dur + 1e-3`, or `(eff_end - eff_start) < 3.0` or `> 30.0`.
    - Primary path: executes real `ffmpeg` (`shutil.which(ffmpeg_bin or "ffmpeg")`) with `-ss`, `-to`, 10 ms `afade` in/out, mono PCM16 (`-ac 1 -c:a pcm_s16le`, preserving `target_sample_rate` or source rate in `{24000, 48000}`).
    - Fallback path (only if `ffmpeg` binary absent): pure-stdlib PCM16 WAV frame slicing with linear 10 ms edge fades.
    - Re-measures output via `measure_wav_duration_exact` and returns `{"wav_bytes": bytes, "duration_sec": float, "sample_rate": int, "channels": int, "sample_count": int, "trim_start_sec": eff_start, "trim_end_sec": eff_end, "backend": "ffmpeg" | "stdlib_pcm16"}`.

#### 3.1.3 `VoiceStudioGCSStore` Method Evolutions (`platodoom/voice_studio.py` Section G)
1. **`create_job(self, payload: Mapping[str, Any]) -> Dict[str, Any]` (BUG-03 + `voice_transcribe`):**
   - Structural fail-fast check BEFORE any GCS read (`Mapping`, `QWEN_SFT_PROHIBITED`, valid `job_type` / alias, valid `voice_id`).
   - Whenever `voice_id` is present, ALWAYS read `refs/voices/<voice_id>/voice_meta.json` ONCE:
     - Populate `reference_duration_sec` and `prompt_duration_sec` from `meta_doc["duration_sec"]` (when omitted).
     - Hydrate `prompt_text`/`ref_text` ONLY when omitted AND mode requires transcript (`ultimate_clone` or Qwen3 ICL `voice_clone` with `x_vector_only_mode` not `True`).
     - Hydrate `lora_gcs_prefix` ONLY when `use_lora is True` and omitted (raising `LORA_NOT_AVAILABLE` if `meta_doc` lacks a trained LoRA).
     - Default `source_gcs_path = vpaths["master_ref"]` when `job_type == "voice_transcribe"` and omitted.
   - Run `validate_voice_studio_job_request(effective_payload)`.
   - Verify every referenced GCS object exists via `head_object()` (including `source_gcs_path` for `voice_transcribe`). For flat `refs/voices/` references without `voice_id` where `reference_duration_sec` was unknown, inspect `head_meta["metadata"].get("duration_sec")` and run `validate_transcript_duration_sanity` if `>= 6.0s` on `ultimate_clone` / Qwen3 ICL.
   - Commit `job.json` FIRST (`if_generation_match=0`), then `inbox/<job_id>.json` SECOND (`if_generation_match=0`).

2. **`list_dialogue_takes(self, *, voice_id: Optional[str] = None, character_ref: Optional[str] = None, q: Optional[str] = None, limit: int = 50) -> Dict[str, Any]` (NEW — §3.2):**
   - Bounded single `list_voices()` join + `list_jobs(limit=min(200, max(eff_limit * 3, 100)))` (parallel `ThreadPoolExecutor(max_workers=8)`).
   - Filters strictly to `status == "completed"` and `job_type == "voice_synthesize"`, extracting every output WAV under `voice_studio/jobs/<job_id>/outputs/`.
   - Emits all 18 standardized fields (`take_id`, `job_id`, `take_index`, `gcs_object_path`, `preview_url`, `download_url`, `voice_id`, `voice_display_name`, `default_character_ref`, `engine`, `synthesis_mode`, `spoken_text`, `language`, `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `clip_fit`, `created_at`).
   - Deterministic filtering (`voice_id`, `character_ref`, case-insensitive `q` across `spoken_text`/`voice_display_name`/`voice_id`/`take_id`), sorted `(created_at DESC, job_id DESC, take_index ASC)`, capped to `eff_limit`.

3. **`lock_voice_from_job(self, job_id, *, voice_id, display_name, output_index=0, ref_text=None, language=None, default_character_ref=None, raw_upload_gcs_path=None, overwrite=False, trim_start_sec=None, trim_end_sec=None, clear_previous_owner=False, ffmpeg_bin=None) -> Dict[str, Any]` (Extended):**
   - Auto-fallback: `eff_ref_text` falls back to `target_out.get("ref_text") or target_out.get("detected_transcript") or j_params.get("text") or ""`; `eff_language` falls back to `target_out.get("language") or target_out.get("detected_language") or j_params.get("language") or "English"`.
   - When `trim_start_sec is None and trim_end_sec is None`: exact server-side GCS `rewriteTo` copy (unchanged).
   - When trimmed: fail-fast range check -> `gcs.get_bytes(src_path)` -> `trim_wav_bytes_excerpt(...)` -> `gcs.put_bytes(vpaths["master_ref"], trimmed_bytes, ...)` -> skip `.pt` copy (`qwen_prompt_model_size = None`) -> attach non-blocking warning if `ref_text` was not explicitly updated -> commit `voice_meta.json` LAST.
   - When `clear_previous_owner is True` and `validated_meta["default_character_ref"]`: atomically clear prior owner voice(s) via OCC CAS helper `_clear_previous_character_owners(...)` and include `cleared_previous_owner_voice_ids` in return dict.

4. **`update_voice_meta(self, voice_id: str, updates: Mapping[str, Any], *, clear_previous_owner: Optional[bool] = None) -> Dict[str, Any]` (Extended):**
   - Accepts `clear_previous_owner` either as keyword arg or optional boolean key `"clear_previous_owner"` inside `updates` (stripped before `validate_voice_meta`, defaulting to `False`).
   - Inside OCC CAS mutator: detect `ref_text_changed = ("ref_text" in clean_updates and str(clean_updates["ref_text"] or "").strip() != str(curr.get("ref_text") or "").strip())`; when `ref_text_changed`, set `merged["qwen_prompt_model_size"] = None`.
   - After OCC CAS succeeds:
     - If `ref_text_changed`: delete `refs/voices/<vid>/qwen_prompt_1b7.pt` and `refs/voices/<vid>/qwen_prompt_0b6.pt` (`ignore_missing=True`), recording `invalidated_qwen_prompt_paths`.
     - If `eff_clear_prev` and `updated_meta.get("default_character_ref")`: run `_clear_previous_character_owners(vid, updated_meta["default_character_ref"])`, recording `cleared_previous_owner_voice_ids`.

5. **`save_structured_voice(..., clear_previous_owner: bool = False)` (Extended):**
   - Optional symmetry with `lock_voice_from_job` / `update_voice_meta` for one-to-one `default_character_ref` assignment.

6. **`list_voices(self) -> Dict[str, Any]` (EC-16 Enhancement):**
   - Preserves single `list_objects` call (0 `head_object` calls).
   - Attaches non-blocking fields on each voice dict:
     - `exceeds_legacy_h3_voice_ref_cap: bool` (`duration_sec > 15.0`)
     - `valid_for_voice_studio_dialogue: bool` (`True`)

---

### 3.2 Module 2: `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (Cells 1–5)

| Cell | Symbols Added / Modified | Exact Contract & Invariants |
|---|---|---|
| **Cell 1** | `LIVE_VOICE_SESSION_STATES` | Add `"transcribing"` (exact parity with `platodoom/voice_studio.py`). Preserve all 7 `@param` lines, auth logic, and receipt format untouched. |
| **Cell 2** | *(Unchanged)* | **0 new pip packages.** Preserves `transformers==4.57.3`, `accelerate==1.12.0`, `torch>=2.5.0,<2.16`, Python `<3.14`, `--no-deps OpenBMB/VoxCPM@300e4260`, static `deep-filter` v0.5.6. |
| **Cell 3** | `WHISPER_ASR_MODEL_ID`, `ALLOWED_HF_MODEL_REPOS`, `DEFAULT_LAZY_HF_REPOS` | Add `WHISPER_ASR_MODEL_ID = "openai/whisper-small"` to `ALLOWED_HF_MODEL_REPOS` and `DEFAULT_LAZY_HF_REPOS`. **Do NOT add to `DEFAULT_EAGER_HF_REPOS`** (keeps cold boot fast and `TestGroup4Cell3NVMeWeightStaging` green). |
| **Cell 4** | `_load_audio_16k_mono_for_whisper`, `transcribe_audio_whisper_small` *(NEW)* | Native `transformers==4.57.3` (`WhisperProcessor`, `WhisperForConditionalGeneration`) GPU ASR (`bfloat16` on L4/A100, `float16` on T4, `float32` CPU fallback). Decodes audio via `ffmpeg` -> 16 kHz mono PCM16 (ZERO `torchcodec`). Stages via `ensure_hf_model_staged(WHISPER_ASR_MODEL_ID, ...)` (ZERO `cache_dir=` kwarg!). Evicts TTS models first on `max_resident_models <= 1` (`model_manager.unload_all(reason="whisper_asr")`), transcribes in `<= 30s` chunks under `torch.inference_mode()`, extracts detected language + verbatim transcript + word/token count, and **unconditionally deletes model/processor + `gc.collect()` + CUDA cache flush in `finally:`**. Surfaces `ASR_EMPTY_TRANSCRIPT` on empty output and `ASR_UNAVAILABLE` (non-crashing when `fail_on_unavailable=False`, throwing `VoiceStudioJobError("ASR_UNAVAILABLE", ...)` when `fail_on_unavailable=True`). |
| **Cell 4** | `normalize_voxcpm_text_whitespace_nb`, `format_voxcpm_wire_prompt_text_nb`, `parse_voxcpm_lora_config_json_nb` *(NEW)* | Mirror `platodoom/voice_studio.py` BUG-01/BUG-04 logic exactly + parse both nested `{"lora_config": {...}}` and flat `{"r": ..., "alpha": ...}` `lora_config.json` formats for BUG-05. |
| **Cell 4** | `VoxCPM2Adapter` (`__init__`, `load_model`, `load_and_verify_lora`, `disable_lora`, `synthesize`) | **BUG-01:** Pass `wire_prompt_text = format_voxcpm_wire_prompt_text_nb(prompt_text)` to BOTH `tts_model.build_prompt_cache(prompt_text=wire_prompt_text, ...)` AND `self.model.generate(prompt_text=wire_prompt_text, ...)` while keeping trimmed `full_text` / `prompt_text` in metadata. **BUG-04:** Normalize every `w_chunk` via `normalize_voxcpm_text_whitespace_nb` BEFORE BOTH `generate_with_prompt_cache(target_text=w_chunk, ...)` AND `generate(text=w_chunk, ...)`. **BUG-05:** Store `_model_id`, `_voxcpm_cls`, `_lora_config_cls`, `_loaded_lora_config_sig`; inside `load_and_verify_lora`, parse `lora_config.json`, detect missing or mismatched `LoRAConfig` on `self.model`, cleanly unload old model (`del old; gc.collect(); empty_cache()`), re-init `VoxCPM.from_pretrained(..., load_denoiser=False, optimize=..., lora_config=LoRAConfig(...))`, assert `denoiser is None`, load LoRA with `skipped == []`, enable LoRA, and ensure `disable_lora()` cleanly reverts for `use_lora=False` + clears `_prompt_cache`. |
| **Cell 4** | `Qwen3TTSAdapter.synthesize_base_clone` | **BUG-02:** Reject `params.get("non_streaming_mode") is False` (`QWEN_STREAMING_MODE_UNSUPPORTED`) and explicitly pass `non_streaming_mode=True` into `self.model.generate_voice_clone(...)`. |
| **Cell 5** | `MINIMAX_H3_CONTINUATION_CLIP_TIERS_NB`, `evaluate_minimax_clip_duration_fit`, `measure_wav_loudness_nb` *(NEW)* | Mirror `evaluate_clip_duration_compatibility` for standalone (`5s/124f`, `10s/243f`, `15s/362f`) + FS-042 continuation (`4.25s/102f`, `6.375s[6.38s]/153f`, `8.5s/204f`, `10.625s[10.63s]/255f`, `12.75s/306f`) tiers. Keep `enforce_minimax_clip_duration_gate` as a thin throwing wrapper for backward compatibility. Measure `measured_lufs` & `measured_true_peak_dbfs` via `ffmpeg` loudnorm pass (or stdlib RMS/peak fallback). |
| **Cell 5** | `execute_single_voice_studio_job`, `run_voice_studio_worker_loop` | Add injectable `asr_fn=None` kwarg. Add `"voice_transcribe": "transcribing"` to `hb_state_map`. Track `job_warnings: list[str]` and merge deduplicated into `curr["warnings"]` on completion. Replace throwing gate calls across all 3 synthesis branches (`voxcpm2`, `qwen3_tts` design, `qwen3_tts` base) with non-destructive `clip_fit = evaluate_minimax_clip_duration_fit(...)`, ALWAYS uploading WAVs and attaching `clip_fit`, `measured_lufs`, `measured_true_peak_dbfs`. Run auto-ASR after `clean_uploaded_voice_recording` in `voice_cleanup` (fault-isolated: never crashes cleanup, never fabricates text). Add `elif job_type == "voice_transcribe":` handler downloading `source_gcs_path`, running Whisper ASR, and when `apply_to_voice_meta=True` + `voice_id` + non-empty transcript, OCC CAS updating `refs/voices/<voice_id>/voice_meta.json` (`ref_text`, `qwen_prompt_model_size=None`, `updated_at`) AND deleting stale `qwen_prompt_{1b7,0b6}.pt`. |

---

### 3.3 Module 3: Test & Verification Suites

1. **`tests/test_fs041_part2_colab_voice_notebook.py` (Surgical Evolutions ONLY):**
   - **L610–626 (`_FakeQwenModel.generate_voice_clone`):** Add `non_streaming_mode: bool = False` kwarg, record `"non_streaming_mode": non_streaming_mode` in `self.clone_calls`, and assert `base_model.clone_calls[-1]["non_streaming_mode"] is True` (BUG-02).
   - **L1966–2001 (Step 7a standalone clip-duration overflow):** Evolve assertion to FS-043 EC-04: `over_doc["status"] == "completed"`, `len(over_doc["outputs"]) == 1`, `state.exists(over_doc["outputs"][0]["gcs_object_path"])`, `over_doc["outputs"][0]["clip_fit"]["fits"] is False`, `over_doc["outputs"][0]["clip_fit"]["warning_code"] == "DIALOGUE_EXCEEDS_TARGET_WINDOW"`, `over_doc["outputs"][0]["clip_fit"]["recommended_clip_duration_sec"] == 10.0`, `over_doc["outputs"][0]["clip_fit"]["recommended_num_frames"] == 243`, and `any("DIALOGUE_EXCEEDS_TARGET_WINDOW" in w for w in over_doc["warnings"])`.

2. **`tests/test_fs043_part1_voice_studio_hardening_and_asr.py` (NEW Comprehensive Suite):**
   - **Group 1 — Cold Import & Zero-Dependency Invariants:** Subprocess cold import of `platodoom.voice_studio` `<= 500 ms` with zero heavy imports; verify Cell 2 install commands contain ZERO new pip packages (`transformers==4.57.3`, `accelerate==1.12.0` untouched) and Cell 3 has `openai/whisper-small` in `ALLOWED_HF_MODEL_REPOS` + `DEFAULT_LAZY_HF_REPOS` (NOT `DEFAULT_EAGER_HF_REPOS`).
   - **Group 2 — Transcript-vs-Duration Sanity Guard (`EC-01`, `EC-02`):**
     - Latin low rate (`6 words / 27.8s = 0.22 wps < 0.75`) -> `HTTP 400` `TRANSCRIPT_DURATION_MISMATCH` with duration, count, rate, and both remedies (`VoxCPM2 Controllable`, `Auto-Transcribe`).
     - Latin high rate (`50 words / 6.0s = 8.33 wps > 5.5`) -> `TRANSCRIPT_DURATION_MISMATCH`.
     - Latin boundary passes (`0.75 wps`, `2.5 wps`, `5.5 wps`); `< 6.0s` reference skips guard (`4 words / 5.5s` passes).
     - CJK Chinese/Japanese/Korean valid rates (`1.2..11.0 chars/sec`) pass without false rejection; CJK too short (`2 chars / 10.0s = 0.2 cps`) and too dense (`80 chars / 6.0s = 13.3 cps`) fail fast with `TRANSCRIPT_DURATION_MISMATCH`.
     - Applied on BOTH `VoxCPM2 Ultimate` and `Qwen3-TTS 1.7B-Base` ICL (`x_vector_only_mode=False`), skipped on `VoxCPM2 Controllable` and Qwen3 `x_vector_only_mode=True`.
   - **Group 3 — Non-Destructive Standalone Clip-Fit Indicators & FS-042 `51m` Tiers (`EC-04`):**
     - Default `voice_synthesize` leaves `target_clip_duration_sec=None`, `target_num_frames=None`, and `synthesis_mode="controllable_clone"`.
     - `evaluate_clip_duration_compatibility` verifies all 3 standalone tiers (`124f`, `243f`, `362f`) + all 5 FS-042 continuation tiers (`102f/4.25s`, `153f/6.375s[6.38s]`, `204f/8.5s`, `255f/10.625s[10.63s]`, `306f/12.75s`).
     - Overflow case `15.04s` vs `10.0s` returns `fits=False`, `excess_sec=5.19`, `warning_code="DIALOGUE_EXCEEDS_TARGET_WINDOW"`, without throwing.
     - Loopback worker E2E confirms overflow synthesis persists WAV to GCS, completes (`status == "completed"`), and emits `clip_fit` + job warning.
   - **Group 4 — Upstream Model-Contract Regressions (`BUG-01..BUG-05`):**
     - **BUG-01:** English/Latin `prompt_text` gets single trailing `" "` on wire (`build_prompt_cache` AND `generate`) so `prompt_text + target_text` produces `"democrats Starling"` (zero fusion) while persisted `params["prompt_text"]` stays trimmed; Chinese/Japanese CJK `prompt_text` adds no trailing space.
     - **BUG-02:** `validate_qwen3_base_clone_request` enforces `non_streaming_mode=True` (rejects `False`); `Qwen3TTSAdapter.synthesize_base_clone` explicitly passes `non_streaming_mode=True` to `generate_voice_clone`.
     - **BUG-03:** `VoiceStudioGCSStore.create_job` ALWAYS hydrates `voice_meta.json` even when caller explicitly supplies `prompt_text` (blocking `6 words / 27.8s` via `TRANSCRIPT_DURATION_MISMATCH` with 0 GCS writes!) and `validate_voxcpm2_request` counts `2 * audio_patches` in `ultimate_clone` (catching StaticKVCache boundary overflows).
     - **BUG-04:** Multi-take/multi-chunk `VoxCPM2Adapter` collapses embedded `\r\n` / `\n` / double spaces on every chunk before `generate_with_prompt_cache` identically to single-take `generate`.
     - **BUG-05:** Realistic `_StrictLoRAVoxCPMModel` (raises `RuntimeError` if `lora_config is None` or rank mismatches) verifies automatic unload + `from_pretrained(..., load_denoiser=False, lora_config=LoRAConfig(...))` re-init from `lora_config.json`, `skipped == []` verification, rank-change re-init (`r=32 -> r=16`), and clean `disable_lora()` revert when next job requests `use_lora=False`.
   - **Group 5 — Whisper ASR Auto-Cleanup, `voice_transcribe`, VRAM Unload & `EC-03`:**
     - Direct unit test of `transcribe_audio_whisper_small` with real local `ffmpeg` 16 kHz decode + fake `WhisperProcessor`/`WhisperForConditionalGeneration` verifying: TTS eviction on `max_resident_models=1`, zero `cache_dir=`, exact `detected_transcript`/`detected_language`/`detected_word_count`/`asr_model_id="openai/whisper-small"`, immediate CUDA cache flush in `finally:`, and `>30s` chunked transcription.
     - Loopback GCS E2E `voice_cleanup`: real `ffmpeg` audio hygiene + Whisper ASR attaches `detected_transcript`; silent WAV triggers `ASR_EMPTY_TRANSCRIPT` with blank `detected_transcript == ""`; failing Whisper triggers `ASR_UNAVAILABLE` without crashing or corrupting `cleaned.wav`.
     - Loopback GCS E2E `voice_transcribe`: `apply_to_voice_meta=True` atomically updates `voice_meta.json` `ref_text` & `updated_at`, clears `qwen_prompt_model_size=None`, and deletes stale `qwen_prompt_1b7.pt` / `qwen_prompt_0b6.pt`; `ASR_EMPTY_TRANSCRIPT` does NOT wipe existing `voice_meta.json` `ref_text`; `ASR_UNAVAILABLE` fails fast.
   - **Group 6 — `list_dialogue_takes`, Real FFmpeg Lock Trim, Atomic One-to-One `default_character_ref` & `EC-16`:**
     - `list_dialogue_takes` returns all 18 standardized fields across multiple completed `voice_synthesize` jobs (excluding `voice_design`/`voice_cleanup`/failed jobs) and filters accurately by `voice_id`, `character_ref`, `q`, and `limit`.
     - `lock_voice_from_job` with `trim_start_sec=2.0, trim_end_sec=9.5` on a real 25s WAV produces an exact ~7.5s `master_ref.wav` via real local `ffmpeg`, skips copying stale `.pt`, auto-inherits `detected_transcript` from `voice_cleanup`, and rejects out-of-range trims (`< 3.0s`, `> 30.0s`, `end > src_dur`).
     - `update_voice_meta(..., clear_previous_owner=True)` and `lock_voice_from_job(..., clear_previous_owner=True)` atomically clear prior owner's `default_character_ref`, invalidate stale `.pt` on `ref_text` edits, and `resolve_default_voice_for_character` deterministically resolves legacy duplicate bindings with a non-silent warning.
     - **EC-16:** Locking a 28.0s voice succeeds cleanly, `list_voices()` flags `exceeds_legacy_h3_voice_ref_cap=True` + `valid_for_voice_studio_dialogue=True`, and `create_job` + synthesis (`VoxCPM2` Controllable, Ultimate with valid transcript, Qwen3 Base with `non_streaming_mode=True`) all succeed.

---

## 4. First-Principles Physical Budgets & Failure-Isolation Matrix

| Subsystem / Invariant | Empirical Physical Budget | Failure-Isolation / Fail-Fast Rule |
|---|---|---|
| **Local Cold Import (`platodoom/voice_studio.py`)** | `<= 500 ms`, `<= 200 MiB` RSS; **0** heavy imports (`unicodedata` + `urllib.parse` stdlib only) | Enforced by fresh-interpreter subprocess assertion in tests. |
| **Whisper-small ASR (`openai/whisper-small`)** | **0** new pip installs (`transformers==4.57.3` native); `~970 MB` NVMe (`HF_HUB_CACHE`); `~1.1 GB` VRAM (`bf16`/`fp16`); `<= 2.5s` L4 / `<= 5.0s` T4 for 30s clip | On `max_resident_models <= 1`: evicts TTS before load, deletes model + `gc.collect()` + CUDA flush in `finally:`. Inside `voice_cleanup`: non-fatal `ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE` warning preserving `cleaned.wav`. Inside `voice_transcribe`: fails fast on `ASR_UNAVAILABLE`, refuses to clobber `voice_meta.json` on `ASR_EMPTY_TRANSCRIPT`. |
| **`create_job` Validation & Hydration** | `0` GCS writes on invalid payload; `1` `get_json(voice_meta.json)` whenever `voice_id` set | Fails fast (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`, `VOXCPM_CONTEXT_OVERFLOW`, `QWEN_STREAMING_MODE_UNSUPPORTED`) before writing `job.json` or `inbox/`. |
| **`list_dialogue_takes` Query** | `1` `list_objects("refs/voices/")` (0 `head_object`) + `1` `list_objects("voice_studio/jobs/")` + `<= 8`-worker parallel `get_json` bounded to `<= 200` jobs (`O(V + J)`) | Never issues unbounded `head_object()` fan-outs; deterministic newest-first ordering. |
| **Lock-Time Excerpt Trim (`lock_voice_from_job`)** | Untrimmed: `0` bytes downloaded (`rewriteTo`). Trimmed: `<= 2.9 MB` download/upload (30s 48k mono WAV) + `<= 100 ms` local `ffmpeg` trim | Invalid range (`< 3.0s`, `> 30.0s`, `end > src_dur`) fails fast before mutating GCS; stale `.pt` is NEVER copied for a trimmed excerpt. |
| **Atomic Metadata Updates (`update_voice_meta`)** | `1` OCC CAS write + `<= 2` `.pt` deletes (if `ref_text` changed) + `<= P` OCC CAS clears (if `clear_previous_owner=True`) | New owner committed FIRST; prior owner CAS re-checks ownership before clearing so concurrent updates cannot clobber unrelated assignments. |

---

## 5. Module Dependency Graph & Execution DAG

### 5.1 Dependency Graph & Parallel/Sequential Execution DAG

```mermaid
flowchart LR
    T1["Step 1 (Sequential Foundation)\nplatodoom/voice_studio.py\nConstants + Pure Helpers\n(BUG-01/04 text, EC-01/02 sanity,\nEC-04 clip_fit + 51m tiers,\nvoice_transcribe validator,\nresolve_default_voice, trim helper)"]
    T2["Step 2 (Sequential Core Store)\nplatodoom/voice_studio.py\nValidators + VoiceStudioGCSStore\n(BUG-02/03, create_job hydration,\nlist_dialogue_takes, lock trim,\nupdate_voice_meta .pt invalidation\n& clear_previous_owner, EC-16)"]
    T3["Step 3A (Parallelizable Notebook Track)\nVoice_Studio_VoxCPM2_Qwen3TTS.ipynb\nCells 1 & 3\n('transcribing' state +\nlazy openai/whisper-small whitelist)"]
    T4["Step 3B (Parallelizable Notebook Track)\nVoice_Studio_VoxCPM2_Qwen3TTS.ipynb\nCell 4 Engines & ASR\n(transcribe_audio_whisper_small,\nVoxCPM2 BUG-01/04/05,\nQwen3 BUG-02)"]
    T5["Step 4 (Sequential Notebook Integration)\nVoice_Studio_VoxCPM2_Qwen3TTS.ipynb\nCell 5 Worker Loop\n(auto-ASR in voice_cleanup,\nvoice_transcribe + .pt delete,\nnon-destructive clip_fit + loudness,\njob_warnings merge)"]
    T6["Step 5A (Parallelizable Test Evolution)\ntests/test_fs041_part2_colab_voice_notebook.py\n(_FakeQwenModel non_streaming_mode\n+ L1966 non-destructive clip_fit)"]
    T7["Step 5B (Parallelizable New Test Suite)\ntests/test_fs043_part1_voice_studio_hardening_and_asr.py\n(Groups 1-6 full contract, FFmpeg,\nWhisper mock & loopback GCS E2E)"]
    T8["Step 6 (Sequential Full Verification Gate)\nRun all 4 regression + new suites +\nNotebook AST/Secret/Forbidden audit +\nGit diff scope verification"]

    T1 --> T2
    T1 --> T3
    T3 --> T4
    T2 --> T5
    T4 --> T5
    T5 --> T6
    T2 --> T7
    T5 --> T7
    T6 --> T8
    T7 --> T8
```

### 5.2 Explicit Sequential vs. Parallel Path Breakdown for `architecture-implementer`
- **Sequential Critical Path (Must Run In Order):**
  1. **`Step 1 -> Step 2` (`platodoom/voice_studio.py`):** Establish canonical constants, pure helpers, and validators before wiring `VoiceStudioGCSStore` methods (`create_job`, `list_dialogue_takes`, `lock_voice_from_job`, `update_voice_meta`, `list_voices`).
  2. **`Step 3A -> Step 3B -> Step 4` (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`):** Cell 1 & Cell 3 constants (`WHISPER_ASR_MODEL_ID`, `"transcribing"`) MUST precede Cell 4 (`transcribe_audio_whisper_small`, `VoxCPM2Adapter`, `Qwen3TTSAdapter`), which MUST precede Cell 5 (`execute_single_voice_studio_job`, `run_voice_studio_worker_loop`) so cell execution order stays self-consistent when run top-to-bottom in Colab and when loaded via `_load_notebook_namespace()`.
  3. **`Step 6` (Final Verification Gate):** Runs ONLY after all code edits and test files are written.
- **Parallelizable Paths (Independent Design / Authoring Units):**
  - **Notebook Cell 1/3/4 drafting (`Step 3A/3B`)** can proceed independently of `VoiceStudioGCSStore` store methods (`Step 2`) once pure contract schemas (`Step 1`) are locked (and in single-owner Stage 3, edits to `.ipynb` should still be applied cleanly in one structured Python notebook-update pass so JSON formatting, cell IDs, `outputs: []`, and `execution_count: null` stay spotless).
  - **Test evolution (`Step 5A`: `test_fs041_part2`) and new suite creation (`Step 5B`: `test_fs043_part1`)** have zero cross-file dependencies once `Step 2` and `Step 4` complete.

### 5.3 Mandatory Final Verification Commands (`{correct required outputs}`)
`architecture-implementer` is NOT done until ALL of the following pass with exit code `0` and ZERO edits outside Part 1 scope:
1. **FS-043 Part 1 + FS-041 Regression + Drive Notebook Sync Suites:**
   ```bash
   python3 -m unittest \
     tests/test_fs043_part1_voice_studio_hardening_and_asr.py \
     tests/test_fs041_part1_voice_studio_contracts_and_store.py \
     tests/test_fs041_part2_colab_voice_notebook.py \
     tests/test_fs041_part3_voice_studio_api_and_ui.py \
     tests/test_colab_drive_notebook_sync.py
   ```
2. **Scope Integrity Check (Zero Deferred Files Touched):**
   ```bash
   git status --short
   ```
   Confirm ONLY `platodoom/voice_studio.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `tests/test_fs041_part2_colab_voice_notebook.py`, and `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` (plus expected `wayfinder/` / `handoff/` artifacts) are modified/added.
3. **Cold Import Latency Check:**
   Verified inside `tests/test_fs043_part1_voice_studio_hardening_and_asr.py` (`python3 -c "import platodoom.voice_studio"` `<= 500 ms` with zero heavy modules loaded in `sys.modules`).

