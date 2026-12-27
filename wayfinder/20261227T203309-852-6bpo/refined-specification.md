# Refined Specification (Auto-Bridged Stage 1 for FS-043 Part 1 Run `20261227T203309-852-6bpo`)

## Active FS-043 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T203309-852-6bpo/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261227T203309-852-6bpo/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/voice_studio.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` & Part 1 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261227T203309-852-6bpo` for human review and merge before running `scan-plan-implement-fs043-part2.mts`.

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

## Seed Specification (`functional_specification_043.md`)
# Functional Specification 043: Voice Studio Hardening, Automatic Reference Transcription & End-to-End Character Dialogue-to-MiniMax-H3 Audio-Guided Video Bridge

**Document ID:** `functional_specification_043`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` — Voice Studio (`VoxCPM2` + `Qwen3-TTS` Colab worker & UI), Episode Studio (`{Custom Clip Builder}`, character↔voice bindings, per-clip multi-character dialogue timeline & deterministic audio assembler), Episode/Single-Clip Compilers & Validators, `{GCS Single Source of Truth}` Dialogue Library, `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`), and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`)  
**Builds On & Evolves:**
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Official MiniMax-H3 Dialogue Syntax Contract & Per-Clip Dialogue Controls)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Utility-Only Local Studio UI Architecture)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (`{Public TikTok-Style Website}` `+ Create` Parity — **PLATODOOM WORLD `<= 15s` single-clip cap strictly unchanged**)
- [functional_specification_038.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_038.md) (Native Single-Pass Execution, Shared Chain Seed, Overlap-Aligned Timelines, Reference Slot Integrity, Keyframe Pre-Crop & Lossless FFmpeg Audio Mastering — **strictly preserved**)
- [functional_specification_041.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_041.md) (`VoxCPM2` & `Qwen3-TTS` Colab Voice Studio, Audio Hygiene, Own-Voice LoRA & `refs/voices/` Library — **evolves default synthesis mode, clip-fit gate ergonomics, automatic ASR transcription, and model-contract bug remediations**)
- [functional_specification_042.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_042.md) (Unlimited Variable-Length Chaining on the Exact `39f` / `51m` Latent-Space Relay Grid & Scalable `1..N` FFmpeg Assembly — **strictly preserved and extended with exact `frame_idx=39` audio-guided dialogue anchoring**)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Primary Sources & Live Telemetry Audited Prior to Specification:**
- [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voice_cloning_and_minimax_h3_research.md) — Primary-source audit proving why native MiniMax-H3 `<Audio 1..3>` voice cloning fails multi-speaker casts (`MiniMax-AI/MiniMax-H3 #17, #100`; `Comfy-Org/ComfyUI #16155`) and verifying ComfyUI's native `MiniMaxH3AddGuide(audio=...)` fixed-audio anchoring (`#18311`).
- [voxcpm2_and_qwen3_tts_official_contracts_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voxcpm2_and_qwen3_tts_official_contracts_research.md) — Official `OpenBMB/VoxCPM` (`300e4260`) and `QwenLM/Qwen3-TTS` contracts.
- Direct upstream source audits (`2026-12-27`):
  - `Comfy-Org/ComfyUI` (`master`): `comfy_extras/nodes_minimax_h3.py` (`MiniMaxH3AddGuide` L183–257, `MiniMaxH3ReferenceToVideo` L260–382), `comfy/ldm/minimax/model.py` (`FRAME_RESCALE = 5/3`, `AUDIO_COND_TIMESTEP = 1.0`, `PackedLayout` L394–505, `_cond_audio_rows` L593–605), `comfy/model_base.py` (`MiniMaxH3._cond_latents` L2346–2351), `comfy/sd.py` (`MiniMaxH3AudioVAE` `downscale_ratio = 800`, open PR `#15972`).
  - `ttulttul/ComfyUI-Minimax-H3-Continuation` (`main`): `continuation_nodes.py` (`_reject_conflicting_head_guides` L444–457 confirming `0 <= position < 39` guard and exact `frame_idx = 39` non-conflicting compatibility with `MiniMaxH3LatentTailGuide`).
  - `OpenBMB/VoxCPM@300e4260`: `app.py` (defaulting to Controllable Cloning with `show_prompt_text=False` and auto-ASR when Ultimate Cloning is enabled), `src/voxcpm/core.py` (whitespace normalization, `load_lora` pre-init guard), `src/voxcpm/model/voxcpm2.py` (literal `prompt_text + target_text` concatenation).
  - `QwenLM/Qwen3-TTS`: `qwen_tts/inference/qwen3_tts_model.py` (`generate_voice_clone` defaulting `non_streaming_mode=False`) and `modeling_qwen3_tts.py` (dual-track overlay burying short target text inside long reference audio frames when `non_streaming_mode=False`).
- Live Colab L4 production telemetry & direct audio inspection (`2026-12-27`, `gs://platodoom-films/voice_studio/jobs/voc_20261227_*` and `refs/voices/cleaned_voice/`).

---

## 1. Executive Summary, Feasibility Gate & Active Pushback Decisions

### 1.1 Core Desired `{functionality}`
Close the end-to-end production loop between **Voice Studio** and **Episode Studio** so operators never have to rely on MiniMax-H3's unreliable native voice cloning (`<Audio 1..3>`), while fixing every live usability and model-contract defect diagnosed in Voice Studio production:

1. **Reliable, Frictionless Voice Studio (`VoxCPM2` + `Qwen3-TTS`):**
   - Out-of-the-box voice cloning works immediately on cleaned recordings with **zero manual transcription required** (defaulting to audio-only `VoxCPM2 Controllable` cloning) and **zero artificial clip-length rejection** during standalone synthesis.
   - Cleaning a voice recording on Colab automatically produces a verbatim speech-to-text transcript (`ASR`) so high-fidelity transcript-aligned cloning (`VoxCPM2 Ultimate` and `Qwen3-TTS 1.7B-Base`) works accurately on the first click, backed by a deterministic transcript-vs-duration mismatch guard and five upstream model-contract bug fixes.
2. **Seamless Character ↔ Voice Identity Management:**
   - Every character reference (`refs/people/<file>`) can be linked to a Voice Studio voice (`refs/voices/<voice_id>/`) and viewed/assigned directly from **both** Voice Studio and Episode Studio without switching tools.
3. **Per-Clip Multi-Character Dialogue Timeline & Deterministic Audio Assembly:**
   - Inside Episode Studio (`{Custom Clip Builder}`), operators attach **actual finished Voice Studio speech lines** (either selected from existing synthesized takes or synthesized inline on demand) to specific characters (`<Subject N>`) or an off-screen narrator on any clip — supporting single-speaker lines, back-and-forth multi-character dialogue turns, and deliberate overlapping speech at exact timestamps.
   - The Studio backend deterministically assembles all dialogue turns on a clip into two frame-exact synchronized tracks stored in `{GCS Single Source of Truth}`: a **pristine 48 kHz studio dialogue master** and an **exact-sample 32 kHz stereo guide waveform**.
4. **Audio-Guided MiniMax-H3 Rendering & Pristine 48 kHz Dialogue Re-Mux (Standalone + FS-042 Chained Relay):**
   - Across both `{Direct Studio Notebook}` and `{FIFO Batch Notebook}`, Colab locks the assembled 32 kHz dialogue guide onto the MiniMax-H3 timeline via ComfyUI's native **`MiniMaxH3AddGuide(audio=...)`** (`frame_idx = 0` for standalone clips; `frame_idx = 39` for FS-042 chained continuation clips) while passing **zero** standalone `<Audio 1..3>` voice-timbre references and synchronizing the exact verbatim `<d>[Language] ...</d>` speaker lines in the prompt.
   - MiniMax-H3 animates each character's lip movements, facial expressions, and physical acting directly to the locked Voice Studio audio.
   - During final episode assembly, the system substitutes the **pristine 48 kHz Voice Studio dialogue master** (optionally paired with speech-ducked channel background music) as the clip's audio stream — guaranteeing 100% authentic character voices across unlimited speakers with zero 32 kHz BigVGAN vocoder haze and zero A/V drift across `1..N` chained clips.

### 1.2 Feasibility Alignment & Active Pushback Decisions (First-Principles Verification)

| # | Architectural Premise / Potential Trap | Empirical / Mathematical Proof | Binding Specification Decision |
|---|---|---|---|
| **P-01** | Using MiniMax-H3's existing `<Audio 1..3>` voice-reference slot (`ref_audios`) for cloned character casts | Upstream `comfy/ldm/minimax/model.py` packs all `ref_audios` under one shared `audio_tag=2` with zero per-slot ID embedding. Controlled tests (`MiniMax-H3 #17, #100`; `ComfyUI #16155`) proved 0/20 multi-speaker slot-swap fidelity, same-gender collapse, and 3/5 gibberish rate. | **Audio-Guided Dialogue Lock (`MiniMaxH3AddGuide(audio=...)`)** is the primary multi-character dialogue bridge. Clips with an active locked dialogue track MUST send **zero** standalone `ref_audios` to `MiniMaxH3ReferenceToVideo` (legacy `<Audio 1..3>` remains available only on clips without a locked dialogue track). |
| **P-02** | Mixing MiniMax-H3's decoded audio track directly with the pristine 48 kHz Voice Studio dialogue track | When `MiniMaxH3AddGuide(audio=...)` anchors speech, MiniMax-H3's denoised audio output contains a 32 kHz BigVGAN roundtrip of that exact same speech. Summing both tracks produces severe comb-filtering and phase hollowness. | **Raw blending is strictly prohibited.** Dialogue-locked clips MUST substitute the pristine 48 kHz Voice Studio dialogue master in place of H3's decoded audio (layered only with clean external channel music or optional non-vocal beds). |
| **P-03** | Feeding short dialogue WAVs directly into `MiniMaxH3AddGuide(audio=...)` without full-clip silence padding or sample alignment | (a) Unpadded short audio leaves the tail of the clip unanchored, inviting hallucinated trailing speech/noise; (b) ComfyUI's `MiniMaxH3AudioVAE` leaves `crop_input = True` (`downscale_ratio = 800`, open PR `#15972`), deleting up to 400 leading samples (`12.5 ms`) whenever `samples % 800 != 0`. | Every clip dialogue guide WAV MUST be padded to the **exact clip audio token boundary**: `N_guide_32k = T_aud * 800` samples at `32,000 Hz` stereo (`N_guide_32k % 800 == 0` → **0 cropped samples**), and every clip master WAV MUST span the identical duration `N_master_48k = T_aud * 1200` samples at `48,000 Hz` stereo. |
| **P-04** | Combining Audio-Guided Dialogue with FS-042 Latent-Space Relay Chaining (`overlap_frames = 39`, `extension_frames = 51m`) | In `ttulttul/continuation_nodes.py`, `MiniMaxH3LatentTailGuide` occupies `[0, 39)` (`65` audio tokens = `1.625s`) and rejects any competing guide at `0 <= frame_idx < 39`. In `comfy/ldm/minimax/model.py`, `FRAME_RESCALE = 5/3`, so `frame_idx = 39` lands on `cond_t = target_origin + (5/3) * 39 = target_origin + 65.0` — an **exact integer audio token** — and `51m` extension frames span **exact integers** at both 32 kHz (`68,000 * m` samples) and 48 kHz (`102,000 * m` samples). | Chained continuation clips with locked dialogue MUST anchor the new segment's `51m`-frame dialogue guide via `MiniMaxH3AddGuide(audio=..., frame_idx=39)` alongside `MiniMaxH3LatentTailGuide`, achieving contiguous, non-overlapping coverage `[0, 65)` + `[65, 65 + 85m)` with **0.000 ms cumulative drift** across `1..∞` clips. |
| **P-05** | Adding `funasr`, `modelscope`, or `faster-whisper` for Voice Studio auto-transcription on Colab Python 3.13 | Live Colab Python 3.13 runs strictly pinned `transformers==4.57.3`, `accelerate==1.12.0`, `huggingface-hub<1.0`. Extra ASR stacks risk wheel/C++ ABI/numpy conflicts and multi-GB bloat. `transformers==4.57.3` ALREADY includes native Whisper ASR support with zero new pip installs. | Automatic transcription MUST use official **`openai/whisper-small`** (MIT, 244M params, ~970 MB, 99 languages) via the already-installed `transformers==4.57.3` runtime — **zero additional pip dependencies**, unloaded immediately after use on single-model GPUs (`T4`/`L4`). |
| **P-06** | Running `fal/MiniMax-H3-Realism-People-LoRA` (`r34l1sm`) or negative `"no subtitles"` prompts on dialogue-locked clips | Primary Hugging Face Discussions (`#4, #14, #15`) document `r34l1sm` hallucinating extra speech even with an audio guide; `ComfyUI #18311` documents `"no subtitles"` triggering hallucinated subtitle bars under `MiniMaxH3AddGuide`. | Dialogue-locked clips MUST unconditionally bypass `r34l1sm` Realism LoRA (logging explicit bypass telemetry) and MUST omit negative subtitle phrasing in favor of positive clean-frame cinematography descriptions. |
| **P-07** | Failing & discarding Voice Studio synthesis jobs when audio exceeds a MiniMax-H3 clip preset | Operators auditioning or generating dialogue in Voice Studio lost rendered 15s WAVs because the default dropdown enforced a `5s` hard failure (`DIALOGUE_EXCEEDS_CLIP_DURATION`), and FS-042 removed the 15s episode cap. | Voice Studio synthesis MUST default to **no clip gate (`None`)** and MUST **always persist & return the generated WAV** even when an optional target window indicator is exceeded (surfacing an explicit overflow warning badge + recommended tier). Hard physical fit enforcement moves strictly to **Episode Studio pre-launch validation**, paired with 1-click clip auto-sizing. |
| **P-08** | Scope boundary for `{Public TikTok-Style Website}` (PLATODOOM WORLD) | Public web submissions remain bounded to single `<= 15s` clips per FS-035 operational safety budgets. | FS-043 does **not** alter `{Public TikTok-Style Website}` upload limits or public web submission flows. |

---

## 2. Voice Studio Hardening, Auto-ASR & Model-Contract Remediations

All six defects below were empirically verified in live Colab production runs and upstream model source code and MUST be remediated alongside the dialogue bridge so operators can reliably produce clean character speech before attaching it to episodes.

### 2.1 Default Modes, Non-Destructive Clip-Fit Indicators & Clear Workflow Separation
1. **Default Cloning Mode (`VoxCPM2 Controllable`):**
   - Voice Studio's **Synthesize** panel MUST default to **`VoxCPM2 Controllable`** (`controllable_clone`, audio-only reference cloning requiring **zero** reference transcript), matching official `OpenBMB/VoxCPM/app.py`.
   - Switching to **`VoxCPM2 Ultimate`** (`ultimate_clone`) or **`Qwen3-TTS 1.7B-Base`** (`voice_clone`, ICL mode) MUST clearly indicate that an **exact word-for-word transcript of the entire reference clip (`0.0s` to end)** is required.
2. **Non-Destructive Standalone Clip-Fit Indicator:**
   - Voice Studio's **Target Clip Window** selector MUST default to **`None (No clip gate)`**.
   - Optional clip-fit targets MUST expand to include both standalone tiers (`5s / 124f`, `10s / 243f`, `15s / 362f`) and FS-042 continuation tiers (`102f / 4.25s`, `153f / 6.38s`, `204f / 8.50s`, `255f / 10.63s`, `306f / 12.75s`).
   - When a target window is selected and synthesized speech exceeds `target_duration_sec - 0.15s`, the Colab worker MUST **still complete the job, persist all generated WAV outputs to GCS, and return HTTP 200 / `status: "completed"`**, attaching structured `clip_fit` warning metadata (`fits: false`, `excess_sec`, `recommended_tier_label`, `warning_code: "DIALOGUE_EXCEEDS_TARGET_WINDOW"`) so the user can listen, download, or choose a larger clip window without losing GPU work.
3. **Clear Visual Separation of Quick Clone vs. Optional LoRA Training:**
   - The **Clone, Clean & LoRA** tab MUST visually separate **Quick Voice Clone (1 clip, 3–30s; 5–12s recommended)** from **Optional Own-Voice LoRA Fine-Tuning (multiple 3–30s clips totaling >= 60s, recommended 5–10 min)** using independent section framing (never misleading sequential `1.` → `2.` numbering that implies LoRA training is required to clone a voice).
   - Locking a cleaned voice MUST optionally allow specifying a clean start/end excerpt (`trim_start_sec`, `trim_end_sec`, resulting length `3.0–30.0s`, highlighting `5–12s` as optimal) so operators uploading a 25–30s clip can lock a crisp 6–12s reference clip without re-editing externally.
   - Any voice whose `duration_sec > 15.0s` remains 100% valid for **Voice Studio synthesis & Audio-Guided Dialogue Lock** (where VoxCPM2/Qwen3 generate arbitrary clip-sized lines), while clearly displaying a non-blocking informational badge explaining it exceeds MiniMax-H3's legacy `<= 15s` `<Audio 1..3>` timbre-reference cap.

### 2.2 Automatic Speech-to-Text (`ASR`) & Transcript-Duration Sanity Guard
1. **Automatic ASR on `voice_cleanup`:**
   - Immediately after FFmpeg mastering produces `cleaned.wav` inside a `voice_cleanup` job, the Colab Voice Studio worker MUST run **`openai/whisper-small`** via native `transformers==4.57.3` ASR (using GPU `bfloat16`/`float16`, zero new pip packages) to transcribe the full cleaned audio from `0.0s` to end.
   - Persist `detected_transcript` (verbatim sentence-cased text), `detected_language`, `detected_word_count`, and `asr_model_id` (`"openai/whisper-small"`) on the completed job output object.
   - Unload the Whisper model and free CUDA cache immediately after transcription on `T4` / `L4` (`max_resident_models = 1`) so TTS VRAM residency budgets remain untouched.
   - In the Voice Studio UI, completing a `voice_cleanup` job MUST automatically pre-populate the **Editable Verbatim Transcript (`ref_text`)** input with `detected_transcript` (clearly labeled as auto-transcribed and editable before locking).
   - **Fail-Fast / Non-Silent Failure:** If Whisper returns empty text (e.g., silent or non-speech clip) or cannot load weights, the cleanup job MUST still surface an explicit `ASR_EMPTY_TRANSCRIPT` or `ASR_UNAVAILABLE` warning in job telemetry and UI — **never** fabricating placeholder text or copying a previous dialogue line into `ref_text`.
2. **On-Demand `voice_transcribe` Job Type (Repairing Existing Voices):**
   - Add a lightweight job type `voice_transcribe` accepting either `voice_id` (reads `refs/voices/<voice_id>/master_ref.wav`) or a valid `source_gcs_path` under `voice_studio/` or `refs/voices/`.
   - Runs the same `openai/whisper-small` ASR pass on Colab, returns `detected_transcript` + `detected_language` + `detected_word_count`, and (when `apply_to_voice_meta: true` and `voice_id` is provided) atomically updates `refs/voices/<voice_id>/voice_meta.json`'s `ref_text` and `updated_at` timestamp (invalidating any stale cached Qwen3 `.pt` prompt built from the prior mismatched `ref_text`!).
   - Expose a 1-click **"Auto-Transcribe"** button on every Voice Library card and inside the Edit Voice modal.
3. **Deterministic Transcript-vs-Duration Sanity Guard:**
   - Applies to every **`VoxCPM2 Ultimate`** (`ultimate_clone`) and **`Qwen3-TTS 1.7B-Base` ICL** (`x_vector_only_mode = false`) request whenever reference audio duration `>= 6.0s`.
   - For Latin-script transcripts (detected deterministically when Latin alphabetic characters constitute `>= 50%` of non-whitespace letters), compute `words_per_sec = word_count / reference_duration_sec`:
     - **Hard Reject (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`)** when `words_per_sec < 0.75` or `words_per_sec > 5.5` (e.g., 6 words paired with a 27.8s clip = `0.22 words/sec`, or a pasted multi-paragraph script paired with a 6s clip).
     - Error message MUST explicitly report detected audio duration, transcript word count, computed speaking rate, and the two concrete remedies: *(a) switch to `VoxCPM2 Controllable` (no transcript required), or (b) run Auto-Transcribe / provide the complete verbatim transcript of the entire clip*.
   - For CJK / non-space-delimited scripts (Chinese, Japanese, Korean), apply an equivalent character-rate floor/ceiling (`chars_per_sec < 1.2` or `chars_per_sec > 11.0` for clips `>= 6.0s`) rather than whitespace word splitting.
   - Surface a live speaking-rate status pill in the Voice Studio UI beneath `ref_text` so mismatches are visible *before* submission.

### 2.3 Mandatory Upstream Model-Contract Bug Fixes
The following five verified bugs MUST be eliminated at their root cause:

| ID | Affected Subsystem | Verified Root Cause | Required Behavioral Outcome |
|---|---|---|---|
| **BUG-01** | `VoxCPM2` Ultimate Cloning (`voice_studio` validator & Colab adapter) | Upstream `OpenBMB/VoxCPM@300e4260` literally executes `prompt_text + target_text` with no separator; stripping trailing whitespace fuses boundary words (e.g., `democratsStarling`). | Before calling `VoxCPM2` in `ultimate_clone`, deterministically ensure non-CJK `prompt_text` ends with a single space `" "` (while preserving exact trimmed `prompt_text` in persisted metadata), eliminating boundary token fusion. |
| **BUG-02** | `Qwen3-TTS 1.7B-Base` Cloning (Colab adapter) | Upstream `generate_voice_clone` defaults `non_streaming_mode=False`, causing long reference audio (`codec_lens > text_lens`) to overlay and exhaust all `target_text + eos` tokens inside the reference prefix, leaving zero text to generate. | Every `Qwen3-TTS 1.7B-Base` clone call MUST explicitly pass `non_streaming_mode=True`. |
| **BUG-03** | `VoxCPM2` Context-Window Budget (`voice_studio` job creation & validator) | `create_job` skipped reading `voice_meta.json` whenever `prompt_text` was supplied (leaving `prompt_duration_sec = 0`), and the validator counted reference audio patches once instead of twice in `ultimate_clone` (`ref_audio_feat` + `prompt_audio_feat`). | Always hydrate `voice_meta.json` duration & metadata whenever `voice_id` is supplied, and account for `2 * audio_patches` in `ultimate_clone` prefix token budgeting. |
| **BUG-04** | `VoxCPM2` Multi-Take Prompt-Cache Path (Colab adapter) | Multi-take / multi-chunk calls invoke `generate_with_prompt_cache` directly, skipping `VoxCPM._generate`'s newline-to-space and repeated-whitespace collapsing. | Apply identical newline/whitespace normalization to every chunk before `generate_with_prompt_cache` so single-take and multi-take synthesis are bit-consistent. |
| **BUG-05** | `VoxCPM2` LoRA Hot-Swap Loading (Colab adapter) | Loading base `VoxCPM2` without a `LoRAConfig` causes `load_lora(...)` to raise `RuntimeError` (`core.py:293-297`) when a LoRA-enabled synthesis job arrives. | When a synthesis job requests a `lora_gcs_prefix`, load the adapter's persisted `lora_config.json` from GCS and ensure the resident `VoxCPM2` model is initialized with that matching `LoRAConfig` before calling `load_lora(...)` (and cleanly disables/unloads LoRA weights when subsequent jobs request `use_lora=false`). |

---

## 3. Character ↔ Voice Binding & Persistent Dialogue Takes Library

### 3.1 Bidirectional Character ↔ Voice Identity Binding
- Preserve `default_character_ref` (`null` or `refs/people/<filename>`) in `refs/voices/<voice_id>/voice_meta.json` as the single authoritative link between a character image and a voice identity.
- **One-to-One Default Resolution Rule:** Assigning `voice_id` as the default voice for `refs/people/<file>` updates `voice_meta.json` atomically; if another voice previously claimed the exact same `default_character_ref` and the operator confirms reassignment from Episode Studio, clear the old voice's `default_character_ref` (or deterministically resolve the most recently updated voice if multiple legacy records exist, surfacing a non-silent warning).
- **Episode Studio Visibility & Direct Editing:**
  - Every attached character chip (`kind == "person"`) inside Episode Studio's `{Custom Clip Builder}` MUST display a compact voice-link badge showing either the linked voice's display name (e.g., `Voice: Trump Voice`) or `No voice linked`.
  - Clicking the badge opens an inline dropdown listing all available `{GCS Single Source of Truth}` voices (`refs/voices/`) so the operator can link or switch a character's voice without leaving Episode Studio (persisting directly to `voice_meta.json`).

### 3.2 Persistent Voice Studio Dialogue Takes Library (Zero Dead Ends)
- Every completed `voice_synthesize` job's output takes (`voice_studio/jobs/<job_id>/outputs/take_NN.wav`) MUST be first-class reusable dialogue assets queryable through a dedicated Studio API endpoint (`GET /api/voice-studio/dialogue-takes`) supporting optional filters: `voice_id`, `character_ref`, `limit`, and `q` (text search).
- Each returned dialogue take record MUST expose:
  - `take_id` (deterministic composite `<job_id>:take_<NN>`)
  - `job_id`, `take_index`, `gcs_object_path`, `preview_url`, `download_url`
  - `voice_id`, `voice_display_name`, `default_character_ref`
  - `engine`, `synthesis_mode`, `spoken_text`, `language`
  - `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `created_at`
- In Voice Studio's Audition Deck, completed `voice_synthesize` take cards MUST present:
  - Primary action: **"Send to Episode Clip"** (opens a quick picker targeting the active episode's clip list & character slots, or copies into the Episode Studio dialogue picker).
  - Secondary actions: **"Download WAV"** and **"Save Take as New Voice Ref"** (clarifying that locking a dialogue take creates a new voice reference rather than attaching dialogue to a scene).

---

## 4. Per-Clip Multi-Character Dialogue Timeline & Deterministic Audio Assembly Contract

### 4.1 Exact Mathematical Timeline Grid (Standalone & FS-042 Chained Relay)
MiniMax-H3 operates at `24 FPS` video and `40 Hz` audio latents (`1 audio token = 25 ms = 800 samples @ 32,000 Hz = 1,200 samples @ 48,000 Hz`). Every dialogue-locked clip MUST target the exact integer audio-token count `T_aud` of its video segment:

| Clip Mode | Video Frames (`F`) | Video Duration (`F / 24`) | Exact Audio Tokens (`T_aud`) | Guide WAV (`32 kHz` stereo, `T_aud * 800`) | Master WAV (`48 kHz` stereo, `T_aud * 1200`) | Max Spoken End (`T_seg - 0.15s`) | `MiniMaxH3AddGuide` `frame_idx` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standalone 5s | `124` | `5.1667s` | `207` (`5.175s`) | `165,600` (`% 800 == 0`) | `248,400` | `5.0167s` | `0` |
| Standalone 10s | `243` | `10.1250s` | `405` (`10.125s`) | `324,000` (`% 800 == 0`) | `486,000` | `9.9750s` | `0` |
| Standalone 15s | `362` | `15.0833s` | `603` (`15.075s`) | `482,400` (`% 800 == 0`) | `723,600` | `14.9250s` | `0` |
| Chained `m=2` | `+102` (window `141`) | `4.2500s` | `170` (`4.250s`) | `136,000` (`% 800 == 0`) | `204,000` | `4.1000s` | `39` |
| Chained `m=3` | `+153` (window `192`) | `6.3750s` | `255` (`6.375s`) | `204,000` (`% 800 == 0`) | `306,000` | `6.2250s` | `39` |
| Chained `m=4` | `+204` (window `243`) | `8.5000s` | `340` (`8.500s`) | `272,000` (`% 800 == 0`) | `408,000` | `8.3500s` | `39` |
| Chained `m=5` | `+255` (window `294`) | `10.6250s` | `425` (`10.625s`) | `340,000` (`% 800 == 0`) | `510,000` | `10.4750s` | `39` |
| Chained `m=6` | `+306` (window `345`) | `12.7500s` | `510` (`12.750s`) | `408,000` (`% 800 == 0`) | `612,000` | `12.6000s` | `39` |

**Mathematical Guarantee:**
- Because `N_guide_32k` is ALWAYS an exact multiple of `800`, ComfyUI's `MiniMaxH3AudioVAE` (`downscale_ratio = 800`) performs **zero sample cropping** (completely immune to ComfyUI `#15972`).
- Because `T_aud * 800 / 32000 == T_aud * 1200 / 48000 == T_aud / 40.0`, the 48 kHz studio master and the 32 kHz MiniMax-H3 audio guide have **identical microsecond duration**, matching MiniMax-H3's own `LTXVAudioVAEDecode` sample timeline to **0.000 ms** across every standalone and FS-042 chained clip.

### 4.2 Per-Clip `dialogue_track` Schema (`episode.json`)
Each clip entry in `channels/<channel_id>/episodes/<episode_id>/episode.json` gains an optional `dialogue_track` object. Omitting `dialogue_track` (or setting `mode: "none"` with `lines: []`) preserves 100% backward compatibility with all existing episodes.

Required fields when `dialogue_track.mode == "voice_studio_locked"`:
- `schema_version`: `"1.0"`
- `mode`: `"voice_studio_locked"`
- `audio_policy`: `"studio_dialogue_only"` *(default — pristine 48 kHz studio dialogue + optional ducked channel background music)*
- `target_frame_count`: Exact integer (`124`, `243`, `362` for standalone; `102`, `153`, `204`, `255`, `306` for chained continuation segments)
- `target_audio_tokens`: Exact integer `T_aud` from §4.1
- `clip_duration_sec`: `T_aud / 40.0`
- `lines`: Non-empty ordered list (`1..16` turns) sorted by `(start_offset_sec, line_index)`, where each line contains:
  - `line_id`: Unique slug/ID within clip (e.g., `"line_01"`)
  - `speaker_type`: `"character"` or `"off_screen_narrator"`
  - `character_ref`: Required canonical `refs/people/<file>` when `speaker_type == "character"` (MUST match one of the clip's attached visual `references`!); `null` when `speaker_type == "off_screen_narrator"`
  - `subject_slot`: Resolved `1`-based `<Subject N>` slot from the clip's visual slot layout (or `null` for off-screen narrator)
  - `speaker_tag`: Deterministic global speaker ID (`"S1"`, `"S2"`, ...) assigned strictly in chronological order of first vocal appearance per speaker
  - `voice_id`: Canonical Voice Studio slug (or null only for legacy uploaded dialogue WAVs, though Voice Studio takes always populate `voice_id`)
  - `take_id`: Source Voice Studio take identifier (`<job_id>:take_<NN>`) when sourced from Voice Studio
  - `audio_gcs_path`: Canonical GCS path under `voice_studio/jobs/...` or `channels/<channel_id>/episodes/<episode_id>/dialogue/...`
  - `spoken_text`: Exact non-empty verbatim dialogue spoken in `audio_gcs_path`
  - `language`: Official MiniMax-H3 language enum (`Arabic`, `Chinese`, `English`, `French`, `German`, `Italian`, `Japanese`, `Korean`, `Portuguese`, `Russian`, `Spanish`)
  - `start_offset_sec`: Non-negative float (`>= 0.0`, default `0.25` for Line 1; auto-sequenced default `prev.end_offset_sec + 0.30` for subsequent turns; operator-editable to allow tighter beats or deliberate overlapping banter)
  - `duration_sec`: Exact probed float duration of `audio_gcs_path` (`> 0.0`)
  - `end_offset_sec`: `round(start_offset_sec + duration_sec, 6)`
  - `gain_db`: Optional float in `[-6.0, +6.0]` (default `0.0`)
- `assembled_master_48k_gcs_path`: `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_master_48k.wav`
- `assembled_guide_32k_gcs_path`: `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_guide_32k.wav`
- `assembled_guide_sample_count`: Exact `T_aud * 800`
- `assembled_master_sample_count`: Exact `T_aud * 1200`
- `dialogue_track_hash`: Deterministic SHA-256 hex digest over `(target_frame_count, target_audio_tokens, audio_policy, ordered [(line_id, speaker_type, character_ref, audio_gcs_path, audio_generation, spoken_text, language, start_offset_sec, gain_db)])`.

### 4.3 Deterministic Multi-Line Clip Audio Assembly Contract
When an operator previews a clip's dialogue track or compiles/saves/launches an episode containing `dialogue_track.mode == "voice_studio_locked"`:
1. **Validation & Hard Duration Gate:**
   - Verify every line's `audio_gcs_path` exists in `{GCS Single Source of Truth}`, is readable audio, and matches its declared duration within `<= 50 ms` tolerance.
   - Verify every `"character"` line's `character_ref` is present in the clip's attached visual `references` (fail fast with `DIALOGUE_SPEAKER_NOT_IN_CLIP` if a character was removed from the clip without updating its dialogue lines!).
   - Verify `max(line.end_offset_sec) <= (clip_duration_sec - 0.15)` (fail fast with `DIALOGUE_EXCEEDS_CLIP_WINDOW`, reporting exact overflow seconds and the smallest valid standalone or `51m` chained frame count that fits!).
   - Enforce **mutual exclusion** with legacy `<Audio 1..3>` voice references: a clip with `dialogue_track.mode == "voice_studio_locked"` MUST emit `voice_references: []` to the MiniMax-H3 manifest (never passing both `dialogue_track` and standalone `ref_audios`).
2. **Deterministic FFmpeg Mix & Exact-Sample Mastering:**
   - Homogenize every input line regardless of source engine (e.g., `24 kHz` Qwen3 takes mixed with `48 kHz` VoxCPM2 takes in the same scene) to **48,000 Hz stereo float** via high-quality resampling.
   - Apply each line's optional `gain_db` and gentle `10 ms` fade-in/fade-out edges to prevent click transients at silence transitions.
   - Place each line at its exact millisecond `start_offset_sec` onto a zero-filled silence canvas spanning `T_aud / 40.0` seconds; sum overlapping lines without unintended attenuation (apply transparent true-peak limiting `<= -1.5 dBFS` only if simultaneous peaks exceed ceiling) and loudness-normalize spoken content to **`-17.0 LUFS` ± 1.0 LU** (true peak `<= -1.5 dBFS`).
   - Emit two bit-deterministic files and upload both to `{GCS Single Source of Truth}`:
     - **`clip_<index_token>_master_48k.wav`**: `48,000 Hz`, stereo (`2 ch`), PCM 16-bit (or 24-bit), exact sample count `T_aud * 1200`.
     - **`clip_<index_token>_guide_32k.wav`**: `32,000 Hz`, stereo (`2 ch`), PCM 16-bit, exact sample count `T_aud * 800` (derived directly from the assembled 48 kHz master so timing is sample-identical).
   - Skip redundant re-assembly/re-upload when existing GCS artifacts match `dialogue_track_hash` and verified exact sample counts.

---

## 5. Episode Compiler & Prompt Synchronization Contract

When compiling a clip (single-clip `{Custom Clip Builder}` compile, full episode compile, or clip re-roll) whose `dialogue_track.mode == "voice_studio_locked"`:

1. **Zero Audio-Reference Tokens:**
   - Effective `dialogue_mode` is unconditionally `"dialogue_allowed"`.
   - `summary` MUST begin with `[reference generation]` — NEVER `[reference generation + audio reference]`.
   - ZERO `<Audio N>` tokens may appear in any of the 6 prompt sections (`subject_definitions`, `retention_analysis`, `summary`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`).
2. **Exact Speaker Attribution, Verbatim Lines & Lip-Sync Beat Cues:**
   - Pass every line from `dialogue_track.lines` in chronological order into compiler instructions with exact timestamps (`[t=start..end]`):
     - **On-screen character turn:** `<Subject N> (Sx) says, <d>[Language] {exact_spoken_text}</d>` accompanied by concise facial/lip/acting direction matched to the beat and an explicit lip-closure cue whenever followed by a silent gap `>= 0.40s` or clip tail.
     - **Off-screen narrator turn:** `The off-screen narrator (Sx) says in an off-screen voiceover: <d>[Language] {exact_spoken_text}</d> while on-screen characters' lips remain closed.`
     - **Overlapping turns** (`line[k+1].start_offset_sec < line[k].end_offset_sec`): explicitly marked as overlapping dialogue with compound speaker IDs `(Sx,Sy)` per FS-031 rules.
     - **Opening silence (`line[0].start_offset_sec >= 0.50s`):** explicitly note that characters keep their mouths closed during the opening beat before `<Subject N>` begins speaking.
3. **Positive Clean-Frame Wording (ComfyUI `#18311` Guard):**
   - Never inject negative `"no subtitles"` / `"without subtitles"` phrasing into dialogue-locked prompts (which empirically triggers burned-in caption bars under `MiniMaxH3AddGuide`); preserve positive clean-frame phrasing instead.
4. **Post-Compile Verbatim Integrity Gate:**
   - After compilation, deterministically verify that every line's exact `spoken_text` appears inside `<d>[Language] ...</d>` in `detailed_description` in chronological order, and zero `<Audio N>` tokens leaked into the prompt. Fail fast (or repair deterministically before persisting) if any dialogue line was dropped or paraphrased.

---

## 6. Colab Execution, Relay Checkpointing & Pristine 48 kHz Re-Mux Contract

Applies identically across all three MiniMax-H3 notebooks: `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`) and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`).

### 6.1 Preflight Staging & Integrity Checks
For every clip with `dialogue_track.mode == "voice_studio_locked"`:
1. Download both `assembled_guide_32k_gcs_path` and `assembled_master_48k_gcs_path` from `{GCS Single Source of Truth}` to local Colab NVMe.
2. Probe both files via `ffprobe` / `soundfile` and verify:
   - Guide WAV: `sample_rate == 32000`, `channels == 2`, `num_samples == target_audio_tokens * 800` (`num_samples % 800 == 0`).
   - Master WAV: `sample_rate == 48000`, `channels == 2`, `num_samples == target_audio_tokens * 1200`.
   - Fail fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` on any mismatch or missing file (never silently falling back to unguided synthesis!).
3. Stage the 32 kHz guide WAV into ComfyUI's input directory under a unique clip-scoped filename.

### 6.2 ComfyUI Audio-Guided Graph Contract
1. **Zero `ref_audios`:** Do not wire any `ref_audios.ref_audio_*` inputs on `MiniMaxH3ReferenceToVideo`.
2. **Realism LoRA Bypass & Scheduler Hygiene:**
   - Unconditionally disable `fal/MiniMax-H3-Realism-People-LoRA` (`r34l1sm`) for dialogue-locked clips even when channel defaults request Realism LoRA, emitting an explicit log event (`[dialogue-lock] Realism LoRA bypassed on Clip <N> to prevent hallucinated speech`).
   - On stock Base 20-step dialogue-locked clips, use ComfyUI's official `"simple"` scheduler with `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)` (preserving Turbo 8-step compatibility when explicitly invoked on Turbo8 draft mode, also with zero Realism LoRA).
3. **Native `MiniMaxH3AddGuide(audio=...)` Wiring:**
   - Load the staged 32 kHz guide WAV via core `LoadAudio`.
   - Chain a core **`MiniMaxH3AddGuide`** node onto `positive` conditioning with:
     - `audio_vae`: loaded FP32 `MiniMaxH3AudioVAE`
     - `latent`: the clip's active target AV latent (`MiniMaxH3ReferenceToVideo` output latent for standalone clips; `MiniMaxH3GuidedContinuationWindow` output latent for chained continuation clips)
     - `audio`: loaded 32 kHz guide WAV
     - `frame_idx`: **`0`** for standalone clips (`chain_from_previous == false`), or **`39`** for FS-042 chained continuation clips (`chain_from_previous == true`).
   - Preserve full compatibility with visual keyframe guides (`start_frame` at `frame_idx=0` on standalone clips; `end_frame` at `frame_idx=-1` on standalone or chained clips) and `MiniMaxH3LatentTailGuide` (because `frame_idx=39` sits strictly outside `[0, 39)` and aligns to exact audio token `65`).
4. **Video-Only / Audio-Tail Preservation:**
   - During sampling, MiniMax-H3 generates lip-synced video conditioned directly on the locked audio guide.
   - For non-terminal chained clips, continue checkpointing the **65-token latent audio tail** (`relay/clip_<tok>_tail_audio.latent`) unchanged so Clip `N+1`'s `MiniMaxH3LatentTailGuide` receives seamless latent-space A/V continuity!

### 6.3 Pristine 48 kHz Dialogue Substitution, Mixed-Episode Assembly & Music Ducking
1. **Audio Stream Substitution (Zero BigVGAN Vocoder Degradation):**
   - For every dialogue-locked clip (standalone or chained relay), encode the staged **pristine 48 kHz `clip_<tok>_master_48k.wav`** losslessly as that clip's elementary audio checkpoint (`relay/clip_<tok>_audio.flac` at `48,000 Hz` stereo, exact `T_aud * 1200` samples) — replacing MiniMax-H3's 32 kHz BigVGAN decoded audio stream completely.
   - For non-dialogue-locked clips in the **same episode** (e.g., silent/SFX action shots or legacy ambient clips), resample their lossless `LTXVAudioVAEDecode` FLAC cleanly from `32,000 Hz` to `48,000 Hz` stereo so **every clip in an episode shares one uniform `48,000 Hz` stereo timeline** prior to FS-042's `-filter_complex_script` / `> 32` hierarchical FFmpeg concatenation.
   - Raw summing of MiniMax-H3's decoded audio with the 48 kHz Voice Studio master on the same dialogue-locked clip is strictly forbidden (prevents comb-filtering).
2. **Speech-Aware Channel Background Music Ducking:**
   - When an episode attaches a channel `music_track` alongside one or more dialogue-locked clips, mix the music underneath the dialogue stream with deterministic speech-aware ducking (attenuating music by `10–14 dB` during active dialogue spans with smooth `150–300 ms` attack/release, never clipping speech) and finalize master loudness to `-16.0 LUFS` ± 1.0 LU, true peak `<= -1.5 dBFS`, preserving FS-038 lossless stereo integrity and `{Web Delivery Packaging}`.
3. **Checkpoint Invalidation & `REROLL_CLIP` Fidelity:**
   - Record `dialogue_track_hash` in each clip's relay checkpoint metadata (`relay_meta.json`).
   - When resuming an interrupted episode or running `REROLL_CLIP` after an operator edits a clip's dialogue lines or timing, any clip whose `dialogue_track_hash` changed MUST deterministically invalidate its cached checkpoint (and any subsequent chained clips in the same continuous chain) while preserving unaffected earlier clips and independent segments.

---

## 7. Local Studio UI & HTTP API Contract (`platodoom films`)

### 7.1 HTTP API Surface Additions & Evolutions
1. **`GET /api/voice-studio/dialogue-takes`:** Lists completed `voice_synthesize` takes across `{GCS Single Source of Truth}` with provenance metadata, filterable by `voice_id`, `character_ref`, `q`, and `limit`.
2. **`POST /api/voice-studio/jobs` (Extended):**
   - Accepts new job type `voice_transcribe` (`voice_id` or `source_gcs_path`, optional `apply_to_voice_meta`).
   - Enforces §2.2 `TRANSCRIPT_DURATION_MISMATCH` (`HTTP 400`) on `ultimate_clone` and `qwen3_voice_clone` (ICL mode) when speaking rate falls outside physically valid bounds.
   - Treats `target_clip_duration_sec` on `voice_synthesize` as a non-destructive fit indicator (defaults to `null` / unconstrained; never rejects or deletes completed synthesis audio on overflow).
3. **`POST /api/channels/<channel_id>/dialogue/assemble`:**
   - Accepts a clip's `dialogue_track` draft (`episode_id`, `clip_index`, `target_frame_count`, `chain_from_previous`, `lines[]`), validates character presence, audio existence, and duration budget, runs deterministic local FFmpeg assembly, uploads `master_48k.wav` and `guide_32k.wav` to GCS, and returns `{ok, dialogue_track, preview_url, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash}`.
   - Returns structured `HTTP 400` (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_AUDIO_MISSING`) with exact recommended clip frame tier on failure.
4. **Existing Episode Compile / Save / Launch / Batch Queue Endpoints:**
   - Accept and persist per-clip `dialogue_track` objects cleanly through compile, save, direct launch, and FIFO batch queue enqueue.
   - Automatically assemble/verify `master_48k.wav` & `guide_32k.wav` before publishing `episode.json` if dirty or unassembled (failing fast if any dialogue line overflows or references a missing asset — zero silent broken launches!).

### 7.2 Studio UI Ergonomics (`{Custom Clip Builder}` + Voice Studio)
1. **Voice Studio Tab:**
   - Default synthesis mode = `VoxCPM2 Controllable`; default Clip Window = `None (No clip gate)`.
   - Independent visual cards for **Quick Voice Clone (3–30s)** vs. **Optional Own-Voice LoRA Fine-Tuning (1–10 min)**.
   - Auto-populated `ref_text` after cleanup via Whisper ASR + live speaking-rate check + 1-click **"Auto-Transcribe"** on every voice card.
   - **"Send to Episode Clip"** button on every completed dialogue take in the Audition Deck.
2. **Episode Studio (`{Custom Clip Builder}`) Clip Card:**
   - Inline **Character Voice Badge & Quick-Assign Picker** on every attached character chip.
   - Collapsible **"Dialogue Track (Voice Studio)"** editor per clip featuring:
     - **"+ Add Line"** with Speaker dropdown (all attached clip characters + `Off-screen Narrator`), auto-bound Voice display (overridable), **Pick Existing Take** browser (with inline playback), and **Generate Line Inline** button (submits straight to live Voice Studio Colab worker and auto-attaches on completion, or displays clear offline status + launch shortcut if Voice Studio Colab is stopped).
     - Editable `start_offset_sec` (auto-sequenced cleanly by default, supports custom pauses or deliberate overlap), line reorder/delete, per-line gain trim (`-6..+6 dB`), and inline audio preview.
     - **Visual Timeline Fit Bar** showing color-coded speaker blocks against `clip_duration_sec`, plus a **1-click "Resize Clip to Fit"** button whenever dialogue exceeds the current clip length (selecting the smallest valid standalone or `51m` chained frame tier!).
     - **"Assemble & Preview Clip Dialogue"** button playing the exact mixed multi-character clip track directly in the browser prior to Colab video rendering.
     - Clear badge indicating **`Audio-Guided Dialogue Lock Active`** (confirming MiniMax-H3 will lip-sync to this exact Voice Studio audio and export pristine 48 kHz speech).

---

## 8. Operational Budgets, Scale Targets & Edge-Case Failure Matrix

### 8.1 Mandatory Operational & Performance Budgets

| Operation | Hardware / Location | Target Latency Budget | Memory / Disk / Payload Budget | Failure-Isolation Boundary |
|---|---|---:|---|---|
| **Whisper-small Auto-ASR** (`voice_cleanup` / `voice_transcribe`) | Colab GPU (`T4`/`L4`/`A100`), native `transformers==4.57.3` | `<= 2.5s` for 30s audio on L4 (`<= 5.0s` on T4) after weight cache warm | `~970 MB` NVMe cache; `~1.1 GB` VRAM (`bf16`/`fp16`), immediately unloaded on T4/L4 (`max_resident_models = 1`); **0** new pip packages | ASR failure surfaces explicit warning without corrupting `cleaned.wav` or crashing cleanup. |
| **Local Clip Dialogue Assembly** (`1..16` turns) | Local Mac Studio backend (FFmpeg) | `<= 500 ms` compute + `<= 1.5s` GCS upload per clip | Max `15.08s` clip = `~2.9 MB` (`48k` stereo) + `~1.9 MB` (`32k` stereo) = `~4.8 MB` total | Fails fast locally (`HTTP 400`) before touching Colab GPU or mutating `episode.json`. |
| **MiniMax-H3 Audio-Guided Render Overhead** (`MiniMaxH3AddGuide`) | Colab GPU (`L4`/`A100`) | `<= +5%` DiT step latency vs. unguided Ref2VA (`<= 1,206` audio cond tokens on 15s clip) | `<= +0.5 GB` VRAM overhead on L4 `24 GB` (strictly within FS-042 `--cache-none` envelope) | Sample-count / asset preflight aborts before `POST /prompt`; failed clip leaves prior GCS relay checkpoints intact. |
| **Episode Scale & Mixed-Clip Assembly** | Local / Colab FFmpeg (`1..100+` clips) | Inherits FS-042 `O(N)` `-filter_complex_script` + `> 32` batching (`<= 60s` for 100 clips) | Uniform `48 kHz` stereo FLAC elementary streams; zero RAM-buffering of decoded video | Per-clip `dialogue_track_hash` limits reroll invalidation strictly to modified clips and their downstream chained tails. |

### 8.2 Exhaustive Edge Cases & Deterministic Failure Modes

| Code | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior |
|---|---|---|
| **EC-01** | Operator submits `VoxCPM2 Ultimate` or `Qwen3-TTS Base` ICL with a partial/mismatched transcript (e.g., 6 words on a 28s clip) | Fail fast (`HTTP 400`, `TRANSCRIPT_DURATION_MISMATCH`) before GPU submission with computed speaking rate and actionable switch-to-Controllable / Auto-Transcribe guidance. |
| **EC-02** | CJK / Japanese / Korean transcript submitted to `VoxCPM2 Ultimate` or `Qwen3-TTS Base` | Character-rate bounds (`1.2–11.0 chars/sec`) applied instead of Latin whitespace word-count ratio so valid CJK transcripts are never falsely rejected. |
| **EC-03** | Uploaded raw audio is silent or music-only when `voice_cleanup` runs Whisper ASR | Cleanup completes with explicit `ASR_EMPTY_TRANSCRIPT` warning; `ref_text` remains blank (never fabricated or copied from stale UI state). |
| **EC-04** | Synthesized line in Voice Studio exceeds optional Clip Window indicator (e.g., `15.04s` vs `10s`) | Job completes (`status: "completed"`), WAV is saved and playable, and UI displays non-blocking `Overflow +5.19s` badge with recommended tier. |
| **EC-05** | Assembled clip dialogue track exceeds clip's video duration minus `0.15s` tail margin | Local assembly & episode launch fail fast (`HTTP 400`, `DIALOGUE_EXCEEDS_CLIP_WINDOW`) with exact overflow and 1-click "Resize Clip to Fit" recommendation; audio is NEVER silently truncated. |
| **EC-06** | Clip mixes a `24 kHz` Qwen3 take and a `48 kHz` VoxCPM2 take in the same `dialogue_track` | Assembler deterministically resamples both to `48 kHz` stereo master (`T_aud * 1200`) and `32 kHz` stereo guide (`T_aud * 800`) with zero pitch/speed drift. |
| **EC-07** | Two characters speak simultaneously (`line[2].start_offset_sec < line[1].end_offset_sec`) | Both lines mix cleanly at exact timestamps with true-peak limiting `<= -1.5 dBFS`, and compiler annotates overlapping speech with compound `(S1,S2)` speaker tags. |
| **EC-08** | Character referenced by a dialogue line is later removed from the clip's visual references | Immediate UI warning + preflight fail-fast (`DIALOGUE_SPEAKER_NOT_IN_CLIP`) before compilation or launch. |
| **EC-09** | Clip has `dialogue_track.mode == "voice_studio_locked"` AND legacy `<Audio 1..3>` voice references | Deterministic mutual exclusion: legacy `ref_audios` are omitted/blocked on dialogue-locked clips so `MiniMaxH3ReferenceToVideo` receives zero `ref_audios` and prompt contains zero `<Audio N>` tokens. |
| **EC-10** | FS-042 chained continuation clip (`chain_from_previous = true`, `51m`) has a locked dialogue track AND an `end_frame` visual guide | `MiniMaxH3LatentTailGuide` anchors `[0, 39)` (`[0, 65)` audio tokens), `MiniMaxH3AddGuide(audio, frame_idx=39)` anchors `[65, 65 + 85m)` audio tokens, and `MiniMaxH3AddGuide(image, frame_idx=-1)` anchors the final frame — zero guide-index collision and exact single-sample parity. |
| **EC-11** | Mixed episode contains dialogue-locked clips, non-verbal clips, and chained clips | Dialogue-locked clips substitute pristine `48 kHz` FLAC masters; non-dialogue clips upsample `LTXVAudioVAEDecode` FLAC cleanly to `48 kHz`; final episode concatenates cleanly with zero A/V drift. |
| **EC-12** | Operator edits a clip's dialogue line or timing and triggers `REROLL_CLIP` | Changed `dialogue_track_hash` re-assembles GCS WAVs, invalidates only that clip's relay checkpoint (plus downstream clips in the same continuous chain), and re-renders cleanly. |
| **EC-13** | Operator clicks "Generate Line Inline" in Episode Studio while Voice Studio Colab worker is offline | Immediate non-crashing UI prompt showing worker offline state + 1-click launch control; browsing and attaching already-synthesized takes from GCS continues working 100% offline. |
| **EC-14** | Stale/corrupted `guide_32k.wav` in GCS has wrong sample count (`!= T_aud * 800` or `% 800 != 0`) | Colab preflight fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` before ComfyUI submission (never silently passing cropped audio or falling back to unguided TTS). |
| **EC-15** | Channel defaults have Realism LoRA enabled when rendering a dialogue-locked clip | Colab unconditionally bypasses `r34l1sm` Realism LoRA on that clip and logs explicit telemetry (`DIALOGUE_LOCK_REALISM_LORA_BYPASSED`), preventing hallucinated speech. |
| **EC-16** | Operator locks a 28s cleaned voice for Voice Studio cloning and links it to a character | Voice links cleanly to the character and works seamlessly for generating dialogue lines of any length and attaching them via `dialogue_track`; if the user falls back to legacy `<Audio 1..3>` mode without `dialogue_track`, UI clearly explains the 15s legacy reference cap rather than silently skipping the voice. |

---

## 9. Verifiable Acceptance Criteria & `{correct required outputs}`

Implementation is `{sufficient}` ONLY when **all** automated unit/integration checks AND live runtime verifications pass without synthetic bypasses:

1. **Voice Studio Live Colab Verification (L4 GPU):**
   - `voice_cleanup` on a real raw recording (`20–30s`) completes with `cleaned.wav` (`48 kHz`, `-17 LUFS` ± 1 LU), populates non-empty accurate `detected_transcript` via `openai/whisper-small` without drifting `transformers==4.57.3`, and unloads Whisper VRAM cleanly.
   - `voice_transcribe` on an existing voice repairs `voice_meta.json` `ref_text` atomically and invalidates stale cached `.pt` prompts.
   - `VoxCPM2 Controllable` (default mode, zero transcript), `VoxCPM2 Ultimate` (with Whisper auto-transcript and non-fused boundary words), and `Qwen3-TTS 1.7B-Base` (`non_streaming_mode=True` on a `>15s` reference clip) all produce intelligible, on-prompt cloned speech verified by audio inspection.
   - Submitting a 6-word transcript against a 27.8s reference clip in Ultimate / Qwen3 ICL mode returns `HTTP 400` `TRANSCRIPT_DURATION_MISMATCH` before touching Colab GPU.
   - Standalone `voice_synthesize` exceeding an optional target window completes with `status: "completed"`, saved playable WAV, and structured `clip_fit.fits == false` warning metadata.
   - `VoxCPM2` LoRA synthesis hot-swaps cleanly without `RuntimeError` when `use_lora=true` and reverts cleanly when `use_lora=false`.
2. **Episode Studio Assembly & Compiler Verification:**
   - Assigning a character's voice from Episode Studio persists `default_character_ref` in GCS `voice_meta.json` and reflects immediately in Voice Studio.
   - Assembling a 2-character, 2-turn (and overlapping-turn) `dialogue_track` mixing `24 kHz` + `48 kHz` Voice Studio takes produces GCS `master_48k.wav` (`48000 Hz`, 2 ch, exact `T_aud * 1200` samples) and `guide_32k.wav` (`32000 Hz`, 2 ch, exact `T_aud * 800` samples, `% 800 == 0`).
   - Compiled MiniMax-H3 prompt contains `[reference generation]` (zero `+ audio reference`, zero `<Audio N>`), every line's verbatim `<d>[Language] ...</d>` attributed to the exact `<Subject N> (Sx)` or off-screen narrator, lip-closure beat cues, and zero negative `"no subtitles"` phrasing.
   - Overflowing dialogue tracks fail fast (`HTTP 400` `DIALOGUE_EXCEEDS_CLIP_WINDOW`) with exact recommended standalone/`51m` frame tier.
3. **Live Colab MiniMax-H3 End-to-End Verification (`{Direct Studio Notebook}` & `{FIFO Batch Notebook}` parity):**
   - **Standalone dialogue-locked clip (`10s / 243f`, 2 characters):** ComfyUI executes `MiniMaxH3ReferenceToVideo` (0 `ref_audios`) + `MiniMaxH3AddGuide(audio=guide_32k, frame_idx=0)` with Realism LoRA bypassed; final exported MP4 carries the exact pristine `48 kHz` Voice Studio dialogue track (verified via `ffprobe` sample rate/duration and listening audit confirming exact character voices + lip-synced video).
   - **FS-042 chained continuation dialogue-locked clip (`39f` overlap + `51m` extension):** ComfyUI executes `MiniMaxH3LatentTailGuide` + `MiniMaxH3AddGuide(audio=guide_32k, frame_idx=39)` with zero head-guide conflict, zero A/V drift across the chained seam, and exact `dialogue_track_hash` checkpoint invalidation on `REROLL_CLIP`.
   - **Mixed episode assembly (dialogue-locked clip + non-verbal clip + channel music):** Final archival MP4 and `{Web Delivery Packaging}` play smoothly at uniform `48 kHz` stereo with speech-ducked music, `-16 LUFS` ± 1 LU loudness, and zero BigVGAN voice artifacts on dialogue-locked clips.


## Discovery Artifact: `codebase-map.md`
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

