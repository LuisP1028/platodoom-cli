# Refined Specification (Auto-Bridged Stage 1 for FS-043 Part 4 Run `20261227T223311-059-3o0c`)

## Active FS-043 Part 4 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T223311-059-3o0c/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 4 plan (`wayfinder/20261227T223311-059-3o0c/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all 3 Colab episode notebooks & Part 4 pytest/ffmpeg suites).
- **Stage 4 & 5 Disabled:** Finished Part 4 code stays cleanly on `agent/plan-20261227T223311-059-3o0c` for human review and merge for final merge to main (completing FS-043).

## FS-043 PART 4 OF 4 Governance, Colab Audio-Guided Video & Pristine 48 kHz Re-Mux Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`). Preserve all FS-038 & FS-042 Choice A relay invariants (`--cache-none`, zero `POST /free`, `39f`/`51m` grid, `seam_video_holdback_frames=5`, `LTXVAudioVAEDecode`, `-filter_complex_script`, `>32` batching). Never raw-blend MiniMax-H3 BigVGAN speech with the pristine 48 kHz Voice Studio master!
- **STRICT PART 4 SCOPE ONLY (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` & Part 4 pytest/ffmpeg suites):**
  - **IN SCOPE:**
    1. **Preflight Staging & Exact Sample Integrity Gate (§6.1, EC-14):**
       - When a clip has `dialogue_track.mode == 'voice_studio_locked'`, download `assembled_guide_32k_gcs_path` and `assembled_master_48k_gcs_path` from GCS and probe sample rate, channels, and exact sample count (`32000 Hz`, 2 ch, `T_aud * 800`, `% 800 == 0` for guide; `48000 Hz`, 2 ch, `T_aud * 1200` for master).
       - Fail fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` on any missing/corrupted/mismatched file before submitting to ComfyUI — never fall back to unguided synthesis.
    2. **ComfyUI Audio-Guided Graph Contract Across All 3 Episode Notebooks (§6.2, EC-09, EC-10, EC-15):**
       - Pass ZERO `ref_audios.ref_audio_*` inputs to `MiniMaxH3ReferenceToVideo` on dialogue-locked clips.
       - Unconditionally bypass `fal/MiniMax-H3-Realism-People-LoRA` (`r34l1sm`) on dialogue-locked clips even when channel defaults enable Realism LoRA, logging explicit diagnostic event `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
       - On stock Base 20-step dialogue-locked clips, enforce ComfyUI's official `'simple'` scheduler with `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)` (keeping Turbo 8-step compatibility on Turbo8 draft mode, also with zero Realism LoRA).
       - Wire core `LoadAudio` (staged 32 kHz guide WAV) -> core `MiniMaxH3AddGuide(positive=active_pos, latent=active_latent, audio_vae=['4', 0], audio=[guide_audio_id, 0], frame_idx=0 if standalone else 39)` chained cleanly with `MiniMaxH3LatentTailGuide` (for `chain_from_previous=True`) and any optional visual keyframe guides (`start_frame` on standalone; `end_frame` on standalone or chained).
    3. **Pristine 48 kHz Dialogue Substitution, Uniform Mixed-Episode Assembly & `dialogue_track_hash` Invalidation (§6.3, EC-11, EC-12):**
       - Preserve MiniMax-H3's 65-token latent audio tail (`relay/clip_<tok>_tail_audio.latent`) on non-terminal chained clips so Clip `N+1` receives seamless latent continuity.
       - For dialogue-locked clips, encode the pristine staged `48 kHz` `master_48k.wav` losslessly as that clip's elementary audio stream (`relay/clip_<tok>_audio.flac` at `48000 Hz` stereo, exact `T_aud * 1200` samples) — completely substituting H3's 32 kHz BigVGAN decoded speech (zero comb-filtering!).
       - For non-dialogue-locked clips in the same episode, upsample their lossless `LTXVAudioVAEDecode` FLAC cleanly from `32000 Hz` to uniform `48000 Hz` stereo so mixed episodes (dialogue-locked + non-verbal + chained relay) assemble smoothly through FS-042's `-filter_complex_script` & `>32` hierarchical FFmpeg stitcher with zero sample-rate mismatch or A/V drift.
       - Preserve/tune speech-aware channel background music ducking (`-10..-14 dB` under dialogue with smooth attack/release, `-16.0 LUFS` ± 1.0 LU master loudness, `<= -1.5 dBFS` true peak) and `{Web Delivery Packaging}` parity.
       - Persist `dialogue_track_hash` in per-clip relay checkpoint metadata (`relay_meta.json`); invalidate any clip (and its downstream chained relay clips) whose `dialogue_track_hash` changed during crash-resume or `REROLL_CLIP` while preserving unaffected earlier clips.
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT edit ANY `platodoom/*.py` files, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{1,2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks and Part 4 verification suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part4_colab_audio_guided_rendering.py` testing extracted notebook helpers across Engine, Turbo8 & Batch: (1) standalone (`frame_idx=0`) and FS-042 chained (`frame_idx=39` + `MiniMaxH3LatentTailGuide` + `end_frame`) graph construction with zero `ref_audios`, Realism LoRA bypassed (`DIALOGUE_LOCK_REALISM_LORA_BYPASSED`), and `'simple'` scheduler on Base 20-step; (2) `DIALOGUE_GUIDE_SAMPLE_MISMATCH` preflight fail-fast on bad sample count/rate; (3) `dialogue_track_hash` selective invalidation on `REROLL_CLIP`/resume; (4) real local `ffmpeg`/`ffprobe` mixed-episode stitching combining a pristine `48 kHz` dialogue-locked clip + a `32 kHz` non-verbal clip + a `39f`/`51m` chained dialogue-locked clip + channel music bed verifying uniform `48 kHz` stereo output, zero A/V drift, `-16 LUFS` ± 1.0 LU & `<= -1.5 dBFS` true peak; AND keep `tests/test_fs042_part3_colab_relay_engine.py`, `tests/test_fs042_part4_scalable_episode_assembly.py`, `tests/test_fs038_part3_audio_mastering.py`, and `tests/test_colab_drive_notebook_sync.py` 100% green.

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
# Codebase & Dataflow Map — FS-043 Part 4 of 4 (Colab MiniMax-H3 Audio-Guided Video Engine, Preflight Sample Gate, Realism LoRA Bypass, `dialogue_track_hash` Relay Invalidation & Pristine 48 kHz Re-Mux)

**Run ID:** `20261227T223311-059-3o0c`  
**Branch:** `agent/codebase-mapper-20261227T223311-059-3o0c`  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Scope Lock:** `functional_specification_043.md` §6.1–§6.3, §8.1 (Colab & assembly budgets), EC-09..EC-12, EC-14..EC-15, §9 #3 ONLY — building directly on merged Parts 1, 2 & 3 (`bb1fbd3`).

> **STRICT PART 4 EDIT BOUNDARY:**
> - **IN SCOPE (ONLY editable production files):**
>   1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cells 3 [optional boot-skip optimization], 4 [verified already compliant — read-only], 5, 6)
>   2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cells 4 [verified already compliant — read-only], 5)
>   3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cells 4 [verified already compliant — read-only], 5)
>   4. New dedicated FS-043 Part 4 verification suite under `tests/` (Stage 3/4).
> - **STRICTLY OUT OF SCOPE (ZERO EDITS ALLOWED):**
>   - ALL `platodoom/*.py` files (`channels.py`, `dialogue_assembler.py`, `episode_compiler.py`, `films.py`, `films_colab.py`, `voice_studio.py`, `watermark.py`, `batch_queue.py`, etc.)
>   - `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`
>   - `notebooks/MiniMax_H3_Character_Swap.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
>   - `notebooks/Qwen_Image_2_1_Studio.ipynb`
>   - `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Colab Notebook Entry Points (Part 4 Targets)
All three MiniMax-H3 episode rendering notebooks are self-contained, headless-GCS-native Jupyter notebooks (zero Drive OAuth popups, zero hardcoded secrets, empty code-cell outputs, `@param`-stamped at launch by `platodoom/films_colab.py:build_configured_episode_notebook_dict` and `build_configured_batch_notebook_dict`):

| Notebook | Domain Role (`LANGUAGE.md`) | Total Cells (LOCKED) | Target Cells for Part 4 | ComfyUI Server / Mode |
|---|---|---:|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (30-Step Realism / Base 20-or-30-Step Zero-LoRA Production) | **7** (Cells 0–6) | Cell 5 (staging, graph builders, relay loop, `relay_meta.json`), Cell 6 (`stitch_episode_with_music_bed`); Cell 3 optional Realism-skip when all clips dialogue-locked; Cell 4 already compliant | `--cache-none`, 29 verified official nodes |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-Step Turbo v1.1 Draft Renderer) | **6** (Cells 0–5) | Cell 5 (staging, graph builders, relay loop, `relay_meta.json`, uniform 48 kHz draft concat); Cell 4 already compliant | `--cache-none`, 29 verified official nodes |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (Warm Multi-Job FIFO Drainer on `queue/episodes/`) | **6** (Cells 0–5) | Cell 5 (staging, 3-way graph builders, fenced relay loop, `relay_meta.json`, `stitch_episode_with_music_bed`); Cell 4 already compliant | `--cache-none`, 29 verified official nodes |

### 1.2 Cell 4 ComfyUI Server Launch & 29-Node Probe Audit (Already Compliant!)
Across all three notebooks (`Engine Cell[4]`, `Turbo8 Cell[4]`, `Batch Cell[4]`, 87 lines each, differing only in `COMFY_LOG` path and ready banner):
- Launches `ComfyUI/main.py` with `--listen 127.0.0.1 --port 8188 --disable-auto-launch --cache-none`.
- Probes `/object_info/<node_name>` for **exact 29 official nodes (`REQUIRED_EPISODE_NODES`)**, which **ALREADY INCLUDE**:
  - `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`
  - `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`
  - `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`
- **INVARIANT:** `tests/test_fs042_part3_colab_relay_engine.py:T1` and `tests/test_fs038_part2_colab_graphs.py:test_02` assert `len(REQUIRED_EPISODE_NODES) == 29` and exact set equality. **Do NOT alter Cell 4.**

### 1.3 Upstream Producer Contract (Merged Parts 1–3 — Read-Only Anchors)
Upstream `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, and `platodoom/films.py` already assemble, validate, and publish per-clip `dialogue_track` payloads into `{GCS Single Source of Truth}` `channels/<channel_id>/episodes/<episode_id>/episode.json`:

- **Exact §4.1 Timeline Grid (`platodoom/channels.py` L163–194, `resolve_dialogue_timeline_spec` L2729–2786):**
  - `AUDIO_LATENT_HZ = 40` (`1 token = 25 ms`)
  - `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`
  - `DIALOGUE_MASTER_SAMPLE_RATE = 48000`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`
  - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}` (`guide_frame_idx = 0`)
    - `124f` -> `207` tok -> `165,600` @ 32 kHz / `248,400` @ 48 kHz
    - `243f` -> `405` tok -> `324,000` @ 32 kHz / `486,000` @ 48 kHz
    - `362f` -> `603` tok -> `482,400` @ 32 kHz / `723,600` @ 48 kHz
  - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` (`guide_frame_idx = 39`, `window_frames = 39 + ext`)
    - `102f` (`m=2`, window `141f`) -> `170` tok -> `136,000` @ 32 kHz / `204,000` @ 48 kHz
    - `153f` (`m=3`, window `192f`) -> `255` tok -> `204,000` @ 32 kHz / `306,000` @ 48 kHz
    - `204f` (`m=4`, window `243f`) -> `340` tok -> `272,000` @ 32 kHz / `408,000` @ 48 kHz
    - `255f` (`m=5`, window `294f`) -> `425` tok -> `340,000` @ 32 kHz / `510,000` @ 48 kHz
    - `306f` (`m=6`, window `345f`) -> `510` tok -> `408,000` @ 32 kHz / `612,000` @ 48 kHz
- **Published Per-Clip `dialogue_track` Shape (`platodoom/channels.py:validate_dialogue_track` L3796–3810):**
  ```json
  {
    "schema_version": "1.0",
    "mode": "voice_studio_locked",
    "audio_policy": "studio_dialogue_only",
    "target_frame_count": 243,
    "target_audio_tokens": 405,
    "clip_duration_sec": 10.125,
    "lines": [ ... ],
    "assembled_master_48k_gcs_path": "channels/<cid>/episodes/<eid>/dialogue/clip_01_master_48k.wav",
    "assembled_guide_32k_gcs_path": "channels/<cid>/episodes/<eid>/dialogue/clip_01_guide_32k.wav",
    "assembled_guide_sample_count": 324000,
    "assembled_master_sample_count": 486000,
    "dialogue_track_hash": "<64-char lowercase sha256 hex>"
  }
  ```
- **Produced WAV Audio Spec (`platodoom/dialogue_assembler.py` L57–70, L382–688):**
  - Both WAVs are 16-bit PCM stereo RIFF WAVs (`pcm_s16le`, `2 ch`), loudness-normalized to **`-17.0 LUFS` ± 1.0 LU** with true-peak ceiling `<= -1.5 dBFS` (`DIALOGUE_LIMITER_CEILING_LINEAR = 0.812831`).
  - Uploaded with GCS custom metadata: `dialogue_track_hash`, `expected_sample_count`, `sample_rate`, `channels="2"`.
  - Upstream resampling strictly uses built-in `swr` (`aresample=48000` / `aresample=32000` — **NEVER `resampler=soxr`**) for guaranteed FFmpeg 6.1.1 (Colab) + FFmpeg 9.0.1 (local) portability.

---

## 2. End-to-End Current Runtime Dataflow & Storage

### 2.1 GCS & Local NVMe Layout
- **GCS Episode Root:** `gs://<bucket>/channels/<channel_id>/episodes/<episode_id>/`
  - `episode.json` — manifest with `clips[]`, optional `clips[i].dialogue_track`, `video_spec`, `render_profile`, `assets.music`, `watermark` / `post_processing.watermark`
  - `dialogue/clip_<tok>_master_48k.wav` & `dialogue/clip_<tok>_guide_32k.wav` — pre-assembled by Part 2/3 before launch
  - `clip_<tok>.mp4` (or `draft_clip_<tok>.mp4`) — standalone (`single`) segment checkpoints
  - `chain_<start_tok>_to_<end_tok>.mp4` (or `draft_chain_<start_tok>_to_<end_tok>.mp4`) — assembled chained segment checkpoints
  - `relay/relay_<tok>_{video.mp4,audio.flac,tail_video.latent,tail_audio.latent}` (or `draft_relay/...`) — FS-042 Choice A elementary per-clip checkpoints (note: `relay_checkpoint_paths` uses `relay/relay_<tok>_audio.flac` / `draft_relay/relay_<tok>_audio.flac`)
  - **MISSING (Part 4 addition):** `relay/relay_meta.json` (and `draft_relay/relay_meta.json`) recording per-clip `dialogue_track_hash`, `dialogue_locked`, and `audio_sample_rate` for deterministic checkpoint invalidation.
  - `master_<ep_id>.mp4` (or `draft_master_<ep_id>.mp4`), `web_<ep_id>.mp4`, `poster_<ep_id>.jpg`, `video_meta.json`, and `feeds/catalog.json` — produced by `stitch_episode_with_music_bed` + `package_and_publish_web_delivery`.
- **Local Colab NVMe:**
  - `LOCAL_GCS_CACHE_DIR` (`/content/gcs_cache`)
  - `LOCAL_WORK_ROOT` (`/content/work/<channel_id>/<episode_id>`) or Batch `job_work_dir`
  - `COMFY_DIR/input` (`/content/ComfyUI/input`) — per-clip staged images/audio/latents (cleaned in `finally:`)
  - `COMFY_DIR/output` (`/content/ComfyUI/output`) — raw ComfyUI outputs (cleaned in `finally:`).

### 2.2 Current Execution Dataflow (Per Notebook)
1. **Cell 1:** Initializes `HeadlessGCSColabClient`, verifies GPU VRAM (`>= 21 GiB`), sets `VRAM_GB` / `RAM_GB`, defines `resolve_manifest_asset_gcs_path`, `package_and_publish_web_delivery` (already encodes web MP4 audio at `48000 Hz` stereo AAC!), and (Engine) `resolve_episode_render_flags`, (Batch) OCC FIFO queue engine (`StructuralJobError`, `JobAbortedByFenceOrCancel`, `BatchLeaseHeartbeat`, watermark block).
2. **Cell 2:** Installs ComfyUI + `ComfyUI-Minimax-H3-Continuation` + Pillow, probes quant kernels, resolves `ACTIVE_PRECISION` & `ACTIVE_VIDEO_VAE_FILE` (`ContextWindows=OFF`).
3. **Cell 3:** Downloads weights to NVMe. Engine discovers `ACTIVE_EPISODE` first and conditionally skips Realism LoRA when `BOOT_RENDER_FLAGS["use_realism_lora"] == False`; Batch scans `QUEUED_PROFILES_AT_BOOT` for `NEED_REALISM_AT_BOOT` / `NEED_TURBO_AT_BOOT`; Turbo8 downloads base + Turbo8 LoRA.
4. **Cell 4:** Starts ComfyUI with `--cache-none`, verifies all 29 nodes.
5. **Cell 5 (Render Engine):**
   - `ACTIVE_VRAM_GB = require_probed_vram_gb()` executes BEFORE discovery / FIFO loop (asserted by `test_fs038_part2:test_03`).
   - Discovers `episode.json`, validates `video_spec`, partitions `clips` into `EPISODE_SEGMENTS` (`single` vs `chain`) via `partition_episode_render_segments`, runs `check_host_ram_preflight` (`>= 12.0 GiB`).
   - For each `single` segment:
     - Currently checks `REROLL_CLIP` / `is_valid_rendered_clip` (NO `dialogue_track_hash` check yet!).
     - Calls `_stage_{engine|turbo8|batch}_clip_assets` -> currently ignores `dialogue_track` completely and stages legacy `voice_references`!
     - Calls `build_*_relay_clip_graph(..., relay_role="unchained")` -> currently delegates to standalone builder with NO `MiniMaxH3AddGuide(audio=...)`, NO Realism bypass, NO `"simple"` scheduler switch!
     - Submits via `submit_comfyui_clip[_fenced]`, copies ComfyUI's 32 kHz BigVGAN MP4 directly to `clip_<tok>.mp4` (NO pristine 48 kHz master substitution, NO elementary FLAC checkpoint, NO `relay_meta.json` write!).
   - For each `chain` segment:
     - Calls `resolve_relay_chain_execution_plan` -> currently checks `chain_<SS>_to_<EE>.mp4` and elementary 32 kHz FLAC / video / `.latent` checkpoints (NO `relay_meta.json` `dialogue_track_hash` check yet!).
     - Loops `pos` from `plan["resume_pos"]` to `len(plan_clips) - 1`:
       - Stages clip assets + prior clip's `tail_video.latent` / `tail_audio.latent`.
       - Builds `chain_root` / `chain_interior` / `chain_terminal` graph via `build_*_relay_clip_graph` (currently NO `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, NO Realism bypass, NO `"simple"` scheduler switch!).
       - Submits via `submit_comfyui_relay_pass[_fenced]`.
       - Copies ComfyUI's 32 kHz `LTXVAudioVAEDecode` FLAC directly to `relay/relay_<tok>_audio.flac` (NO pristine 48 kHz substitution, NO 32 kHz -> 48 kHz upsampling for non-dialogue clips in mixed episodes, NO `relay_meta.json` update!).
     - Calls `assemble_relay_chain_segment` -> currently hardcodes `RELAY_AUDIO_SAMPLE_RATE = 32000`, `800` samples/token, `-ar 32000`.
   - **Turbo8 Cell 5 end (L2708–2769):** Concatenates `draft_clip_paths` via `ffmpeg -f concat -safe 0 -i turbo8_concat_list.txt -c copy` (WILL FAIL on mixed 48 kHz / 32 kHz draft clips!), optionally runs `_apply_platodoom_watermark_standalone`, publishes `draft_master_<ep_id>.mp4` via `package_and_publish_web_delivery`.
   - **Batch Cell 5 end (L2968–3012):** Runs `stitch_episode_with_music_bed`, then `package_and_publish_web_delivery`, then `mark_job_completed_fenced`.
6. **Engine Cell 6:** Runs `stitch_episode_with_music_bed`, then `package_and_publish_web_delivery`.

---

## 3. Existing Modules & Functions to Reuse / Extend (Exact Anchors)

### 3.1 `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells)
- **Cell 1 (`HeadlessGCSColabClient`, L161–460):**
  - `head_object(object_path)` (L286), `get_json(object_path, default=None)` (L307), `put_json(object_path, payload)` (L316), `download_to_path(object_path, dest_path)` (L369), `download_cached(object_path)` (L407), `download_many_parallel(object_paths, max_workers=8)` (L411), `upload_file(object_path, local_path, content_type=None, custom_metadata=None)` (L418).
  - **CRITICAL CACHE HAZARD IN `download_to_path` (L375–376):**
    ```python
    if dst.is_file() and expected_size > 0 and dst.stat().st_size == expected_size:
        return str(dst)
    ```
    Two edited dialogue WAVs for the same clip frame tier (`T_aud * 800 * 4 + 44` bytes for 32 kHz guide; `T_aud * 1200 * 4 + 44` bytes for 48 kHz master) have **BIT-IDENTICAL byte sizes**! Never fetch dialogue WAVs to an unhashed path via `download_cached` — always download to a **`dialogue_track_hash`-scoped path** (or unlink/use `_download_atomic` to `.part` temp file) so edited dialogue audio is NEVER masked by a same-size warm-session cache hit!
  - `resolve_episode_render_flags(ep_manifest, ...)` (L527–566) — keep untouched (tested by `test_fs028`).
- **Cell 3 (`BOOT_RENDER_FLAGS`, L113–133):**
  - Optional optimization: skip `REALISM_LORA_REPO` boot download if every clip in `ACTIVE_EPISODE["clips"]` has `dialogue_track.mode == "voice_studio_locked"` (preserve `discover_episode_on_gcs` before `files_to_fetch.append((REALISM_LORA_REPO` per `test_fs028`).
- **Cell 5 (2408 lines):**
  - `format_clip_index_token(clip_index: int) -> str` (L76–80) — reuse verbatim.
  - `relay_checkpoint_paths(clip_index: int, *, is_terminal: bool = False, draft: bool = False) -> dict[str, str | None]` (L83–97) — **DO NOT CHANGE RETURN KEYS** (`test_fs042_part3:T2` asserts exact equality with `platodoom.channels.relay_checkpoint_paths`!). Add a separate helper `relay_meta_checkpoint_path(draft: bool = False) -> str` returning `"draft_relay/relay_meta.json" if draft else "relay/relay_meta.json"`.
  - `expected_relay_clip_counts(*, relay_role: str, num_frames: int, extension_frames: int | None = None) -> dict[str, int]` (L100–132) — extend with optional `audio_sample_rate: int | None = None` (default `None` -> existing `32000`/`800` for 100% backward compatibility; when `48000` -> `1200` samples/token!).
  - `resolve_clip_continuation_nb(...)` (L135–285), `partition_episode_render_segments(...)` (L288–365), `extract_clip_ref_guides(...)` (L433–476), `stage_reference_image_for_comfy(...)` (L488–588) — reuse untouched.
  - `strip_realism_trigger_from_prompt(prompt: str) -> str` (L644–648), `ensure_realism_trigger_in_prompt(prompt: str, *, has_audio_refs: bool = False) -> str` (L651–664) — reuse.
  - `build_realism_production_graph(...)` (L695–842) — extend with optional `dialogue_guide_audio_name`, `dialogue_guide_frame_idx=0`, `clip_index=None`.
  - `build_realism_relay_clip_graph(...)` (L845–1189) — extend to wire `MiniMaxH3AddGuide(audio=...)`, enforce Realism LoRA bypass + `"simple"` scheduler + zero `ref_audios`.
  - `verify_relay_video_part(...)` (L1397–1462) — reuse untouched.
  - `verify_relay_audio_part(path, *, expected_samples, sample_rate=32000, channels=2, sample_tolerance=2)` (L1465–1527) — ALREADY parameterized by `sample_rate` and `sample_tolerance`! Reuse directly for both 32 kHz and 48 kHz FLAC verification!
  - `assemble_relay_chain_segment(parts, output_path, *, expected_width, expected_height, expected_total_frames, video_crf=14.0)` (L1530–1689) — extend with optional `audio_sample_rate: int | None = None` (auto-detect 48 kHz if passed or if any part declares `sample_rate == 48000` / `dialogue_locked == True`; default 32 kHz when omitted on legacy 32 kHz parts to preserve `test_fs042_part3:T6`).
  - `resolve_relay_chain_execution_plan(...)` (L1692–1980) — extend with `relay_meta.json` `dialogue_track_hash` validation & invalidation + uniform 48 kHz sample-rate awareness (`audio_sample_rate: int | None = None`).
  - `_stage_engine_clip_assets(...)` (L2043–2117) — extend with §6.1 dialogue WAV download (hash-scoped), pure-Python RIFF + `ffprobe` exact sample-count preflight gate (`DIALOGUE_GUIDE_SAMPLE_MISMATCH`), ComfyUI input staging, and EC-09 `voice_references` mutual exclusion.
  - Single-clip render loop (L2120–2216) & chain relay loop (L2218–2408) — wire `relay_meta.json` check/write, pristine 48 kHz master substitution (standalone + relay), and mixed-episode 32 kHz -> 48 kHz resampling for non-dialogue clips.
- **Cell 6 (1001 lines):**
  - `_apply_platodoom_watermark_standalone` (L301–425) — **DO NOT TOUCH** (`test_fs038_part3:T1` & `test_fs042_part4:T1` require 100% byte-for-byte identity across all 5 notebooks!).
  - `_probe_media_info` (L428–468), `_resolve_episode_segment_paths` (L471–525) — reuse.
  - `stitch_episode_with_music_bed(episode_dir, episode, *, music_path=None, studio_root=None)` (L528–961) — extend for dialogue-locked episodes (`has_dialogue_locked_clips`) with speech-aware `10–14 dB` ducking (`150–300 ms` attack/release) and `-16.0 LUFS` ± 1.0 LU / `TP <= -1.5 dBFS` (`alimiter=limit=0.812831:level=false`) loudness mastering, while preserving the exact untouched FS-038/FS-042 filtergraph path when `not has_dialogue_locked_clips`.

### 3.2 `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells)
- **Cell 1:** Identical `HeadlessGCSColabClient` (same `download_to_path` size-only cache hazard at L367!) & `package_and_publish_web_delivery` (48 kHz stereo AAC). No edits needed.
- **Cell 4:** Exact 29 nodes + `--cache-none`. No edits needed.
- **Cell 5 (2769 lines):**
  - Same relay helpers as Engine: `format_clip_index_token` (L76), `relay_checkpoint_paths` (L83 — keep return keys exact!), `expected_relay_clip_counts` (L100), `verify_relay_audio_part` (L1380), `assemble_relay_chain_segment` (L1445–1604), `resolve_relay_chain_execution_plan` (L1607–1882).
  - `build_turbo8_clip_graph(...)` (L653–781) & `build_turbo8_relay_clip_graph(...)` (L784–1105) — extend with `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, EC-09 zero `ref_audios`, preserving Turbo 8-step LoRA (`"5"`) + `MiniMaxH3SigmaShift` + `"simple"` scheduler + zero Realism LoRA.
  - `_stage_turbo8_clip_assets(...)` (L1937–2010) — mirror Engine §6.1 dialogue preflight staging & sample gate.
  - Single-clip loop (L2013–2100) & chain relay loop (L2101–2300) — mirror `relay_meta.json` hash invalidation, pristine 48 kHz substitution, and mixed-episode uniform 48 kHz normalization.
  - `_apply_platodoom_watermark_standalone` (L2581–2705) — **DO NOT TOUCH** (5-notebook byte-identity invariant!).
  - Draft master concat tail (L2708–2733) — handle uniform 48 kHz stereo across mixed dialogue + non-dialogue draft clips (avoid `-c copy` audio stream-rate mismatch crash when cached 32 kHz draft clips meet 48 kHz dialogue-locked draft clips!).

### 3.3 `notebooks/MiniMax_H3_Episode_Batch.ipynb` (6 cells)
- **Cell 1:** `StructuralJobError(code, message)` (L66–71), `JobAbortedByFenceOrCancel` (L74–79), `HeadlessGCSColabClient` (L226–542, same `download_to_path` size-only check at L439!), `_apply_platodoom_watermark_standalone` (L1330–1454 — **DO NOT TOUCH**!), `package_and_publish_web_delivery` (L1457–1821). No edits needed.
- **Cell 4:** Exact 29 nodes + `--cache-none`. No edits needed.
- **Cell 5 (3192 lines):**
  - Same relay helpers: `format_clip_index_token` (L64), `relay_checkpoint_paths` (L74 — keep return keys exact!), `expected_relay_clip_counts` (L91), `verify_relay_audio_part` (L1512), `assemble_relay_chain_segment` (L1577–1736), `resolve_relay_chain_execution_plan` (L1739–2014).
  - `build_episode_clip_graph(...)` (L698–852) & `build_episode_relay_clip_graph(...)` (L855–1223) — 3-way (`use_turbo` / `use_realism_lora` / base zero-LoRA): extend with `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, EC-09 zero `ref_audios`, EC-15 unconditional Realism LoRA bypass + `"simple"` scheduler for non-Turbo dialogue-locked clips (preserving Turbo8 compatibility when `use_turbo=True`!).
  - `stitch_episode_with_music_bed(...)` (L2062–2496) — keep 100% logic parity with Engine Cell 6 `stitch_episode_with_music_bed` (speech-aware ducking + `-16.0 LUFS` ± 1.0 LU / `TP <= -1.5 dBFS` on dialogue-locked episodes; untouched FS-038/FS-042 path on non-dialogue episodes).
  - `_stage_batch_clip_assets(...)` (L2618–2700) — mirror Engine §6.1 dialogue preflight staging & sample gate, raising `StructuralJobError("DIALOGUE_GUIDE_SAMPLE_MISMATCH", ...)` on missing/corrupt/mismatched dialogue WAVs so Batch fails fast without futile retries!
  - Single-clip loop (L2709–2790) & chain relay loop (L2792–2966) — wire `relay_meta.json` hash invalidation, pristine 48 kHz substitution, mixed-episode 32 kHz -> 48 kHz resampling, and `staged_comfy_files` cleanup.

---

## 4. Exact ComfyUI `MiniMaxH3AddGuide` Wiring Contract (Primary-Source Verified)

Verified directly from `Comfy-Org/ComfyUI` `comfy_extras/nodes_minimax_h3.py` (`class MiniMaxH3AddGuide(io.ComfyNode)`):
```python
inputs = [
    io.Conditioning.Input("positive"),
    io.Vae.Input("vae", optional=True),        # Video VAE (only needed when image connected)
    io.Vae.Input("audio_vae", optional=True),  # Audio VAE (needed when audio connected -> ["4", 0])
    io.Latent.Input("latent"),                 # Target AV latent (["6", 1] standalone; [win_id, 0] chained)
    io.Image.Input("image", optional=True),    # Visual guide image
    io.Audio.Input("audio", optional=True),    # Audio guide from LoadAudio
    io.Int.Input("frame_idx", default=0, min=-9999, max=9999),
]
```
- **Standalone (`unchained` / `chain_root`):**
  - `LoadAudio` node loads staged `32 kHz` stereo `guide_32k.wav` (exact `T_aud * 800` samples, `% 800 == 0` -> zero ComfyUI `#15972` center-crop).
  - `MiniMaxH3AddGuide` wired with `{"positive": active_pos, "latent": active_latent, "frame_idx": 0, "audio_vae": ["4", 0], "audio": [dlg_aud_load_id, 0]}`.
  - Chained onto `positive` alongside any visual `MiniMaxH3AddGuide(image=..., frame_idx=0/-1/mid)` nodes.
- **FS-042 Chained Continuation (`chain_interior` / `chain_terminal`, EC-10):**
  - `MiniMaxH3AddGuide` wired with `{"positive": active_pos, "latent": [win_id, 0], "frame_idx": 39, "audio_vae": ["4", 0], "audio": [dlg_aud_load_id, 0]}` **BEFORE** `MiniMaxH3LatentTailGuide`.
  - Why this order is critical:
    1. `MiniMaxH3LatentTailGuide._reject_conflicting_head_guides` checks `0 <= position < 39`; `frame_idx = 39` sits strictly outside `[0, 39)` and lands on exact audio token `65` (`(5/3) * 39 = 65.0`).
    2. Visual `end_frame` (`frame_idx=-1`) and `middle_frame` (`frame_idx=39+rel`) coexist on `[win_id, 0]` with zero index collision.
    3. `BasicGuider["conditioning"]` remains `[tail_guide_id, 0]` (preserving `test_fs036` & `test_fs042_part3` topology invariants!).
  - Non-terminal chained clips (`chain_root`, `chain_interior`) KEEP `LTXVSeparateAVLatent` -> `LatentCut(dim="x", index=-65, amount=65)` -> `SaveLatent(..._tail_audio)` **100% unchanged** (§6.2 #4) so Clip `N+1`'s `MiniMaxH3LatentTailGuide` receives seamless latent-space continuity.

---

## 5. Required Code Edits, Additions & Regression Constraints (Zero-Regression Checklist)

### 5.1 New Helper Functions to Add Consistently Across Engine Cell 5, Turbo8 Cell 5, and Batch Cell 5
1. **§4.1 Constants (mirroring `platodoom/channels.py`):**
   - `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`
   - `DIALOGUE_MASTER_SAMPLE_RATE = 48000`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`
   - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}`
   - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}`
2. **`is_dialogue_track_locked(dialogue_track: dict | None) -> bool` & `resolve_clip_dialogue_spec(clip: dict, *, num_frames: int, chain_from_previous: bool, continuation: dict | None = None) -> dict | None`:**
   - Returns `None` when clip has no locked `dialogue_track`.
   - When `mode == "voice_studio_locked"`, resolves exact `(target_frame_count, target_audio_tokens, expected_guide_samples, expected_master_samples, guide_frame_idx, guide_gcs_path, master_gcs_path, dialogue_track_hash)` and fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (`StructuralJobError` in Batch, `RuntimeError` in Engine/Turbo8) if fields are missing or misaligned with `(num_frames, chain_from_previous, continuation)`.
3. **`probe_wav_exact_samples(path: str | Path) -> dict` & `verify_dialogue_wav_pair(guide_path, master_path, *, expected_audio_tokens: int) -> dict`:**
   - Pure-Python streaming RIFF WAV parser (mirroring `platodoom/dialogue_assembler.py:probe_audio_file_exact`) with `ffprobe` fallback.
   - Verifies Guide: `sample_rate == 32000`, `channels == 2`, `sample_count == T_aud * 800`, `sample_count % 800 == 0`.
   - Verifies Master: `sample_rate == 48000`, `channels == 2`, `sample_count == T_aud * 1200`.
   - Raises `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (`StructuralJobError` in Batch) on ANY discrepancy (EC-14).
4. **`relay_meta_checkpoint_path(draft: bool = False) -> str`, `load_relay_meta(...)`, `save_relay_meta(...)`, `clip_dialogue_hash(clip: dict) -> str | None`:**
   - Stored at `{ep_gcs_prefix}/relay/relay_meta.json` (or `draft_relay/relay_meta.json`).
   - **CRITICAL TEST COMPATIBILITY:** Must read/write using ONLY `gcs_client.head_object` + `download_to_path` (atomic via `.dl.part` temp file) + `upload_file(..., content_type="application/json")` — **NEVER require `gcs_client.get_json` / `put_json` inside `resolve_relay_chain_execution_plan`**, because `tests/test_fs042_part3_colab_relay_engine.py`'s `_InMemoryGCSClient` ONLY implements `head_object`, `download_to_path`, and `upload_file`!
   - Legacy rule: when `relay_meta.json` is absent AND a clip is NOT dialogue-locked (`desired_hash is None`), treat as matching (preserves FS-042 T5). When a clip IS dialogue-locked (`desired_hash` set) OR stored hash differs from desired hash, deterministically invalidate that clip and all subsequent clips in the same continuous chain (EC-12).
5. **Pristine 48 kHz Audio Helpers:**
   - `encode_master_wav_to_relay_flac(master_wav_path, out_flac_path, *, expected_samples: int)` -> lossless `ffmpeg -i master_48k.wav -c:a flac -ar 48000 -ac 2` + `verify_relay_audio_part(..., sample_rate=48000, channels=2, sample_tolerance=0)`.
   - `resample_relay_flac_to_48k(src_32k_flac, out_48k_flac, *, expected_samples_48k: int)` -> built-in `swr` (`aresample=48000,aformat=sample_fmts=s16:sample_rates=48000:channel_layouts=stereo,apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS`) + `-c:a flac -ar 48000 -ac 2` + `verify_relay_audio_part(..., sample_rate=48000, channels=2)` (**NEVER `resampler=soxr`**).
   - `remux_standalone_clip_with_master_audio(video_mp4_path, master_wav_path, out_mp4_path, *, expected_audio_samples: int)` -> `-map 0:v:0 -c:v copy -map 1:a:0 -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart` + A/V duration parity check (`<= 0.10s`) + `48000 Hz / 2 ch` verification — 100% replacing ComfyUI's 32 kHz BigVGAN audio (zero blending, P-02!).

### 5.2 Graph Builders, Relay Planner & Stitcher Modifications
1. **All 6 Graph Builders (`Engine`, `Turbo8`, `Batch` — standalone + relay):**
   - Accept optional `dialogue_guide_audio_name` (and `dialogue_guide_frame_idx` / `clip_index`).
   - Enforce **EC-09**: zero `ref_audios.ref_audio_*` wired on `MiniMaxH3ReferenceToVideo` whenever `dialogue_guide_audio_name` is active.
   - Enforce **EC-15** (Engine & Batch): unconditionally bypass Realism LoRA (`LoraLoaderModelOnly` node `"17"` omitted, zero Realism download, `r34l1sm` stripped from prompt), wire `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)` (or Turbo8 when `use_turbo=True`), set `BasicScheduler` `"scheduler": "simple"` for dialogue-locked clips, and log `[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED: Realism LoRA bypassed on Clip <N> to prevent hallucinated speech`.
   - Wire `LoadAudio` + `MiniMaxH3AddGuide(positive=active_pos, latent=active_latent, frame_idx=0|39, audio_vae=["4", 0], audio=[load_id, 0])` before `MiniMaxH3LatentTailGuide`.
2. **`resolve_relay_chain_execution_plan` & `assemble_relay_chain_segment` (`Engine`, `Turbo8`, `Batch`):**
   - `resolve_relay_chain_execution_plan`: inspect `relay_meta.json` BEFORE returning `skip_assembled` (Step 2) and during `REROLL_CLIP` (Step 4) / crash-resume (Step 5) to detect `dialogue_track_hash` changes; accept optional `audio_sample_rate: int | None = None` (auto-upgrade to `48000` whenever any clip in the segment is dialogue-locked or caller specifies `48000`, keeping `32000` default for pure legacy FS-042 chains).
   - `assemble_relay_chain_segment`: accept optional `audio_sample_rate: int | None = None` (auto-detect `48000` if any part declares `sample_rate == 48000` / `dialogue_locked == True`; default `32000` on legacy FS-042 parts); verify exact `T_aud * 1200` FLAC samples at `48000 Hz` (resampling any mixed 32 kHz non-dialogue part to temp 48 kHz FLAC if passed directly) and mux `chain_<SS>_to_<EE>.mp4` at `-ar 48000 -ac 2`!
3. **`stitch_episode_with_music_bed` (`Engine Cell[6]` & `Batch Cell[5]`):**
   - Detect `has_dialogue_locked_clips = any(is_dialogue_track_locked(c.get("dialogue_track")) for c in (episode.get("clips") or []))`.
   - **When `not has_dialogue_locked_clips`:** execute the **EXACT EXISTING** FS-038 / FS-042 path (`sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250`, strictly one `alimiter=limit=0.95:level=false`, zero loudness gain shift without music) -> **100% zero regression on `test_fs038_part3` and `test_fs042_part4`!**
   - **When `has_dialogue_locked_clips`:**
     - Uniform `48,000 Hz` stereo timeline (all segment MP4s already 48 kHz or resampled via built-in `swr` `aresample=48000`).
     - When `has_music and ducking_enabled`: apply speech-aware ducking targeting **`10–14 dB` attenuation during active `-17 LUFS` speech with `150–300 ms` attack/release** (e.g., `sidechaincompress=threshold=0.02:ratio=4.5:attack=160:release=280:knee=2.82843`, followed by mandatory `aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur=...,atrim=0:...,asetpts=PTS-STARTPTS[mduck]`), mixed via `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`.
     - Finalize master loudness to **`-16.0 LUFS` ± 1.0 LU, true peak `<= -1.5 dBFS`**: run a file-backed (`filter_script_flag`, NEVER inline `"-filter_complex"`!) `ebur128=peak=true` measurement pass on the pre-limited `[apre_loud]` stream (or full mixed audio), compute bounded linear scalar gain `delta_db = clamp(-16.0 - measured_lufs, -18.0, +12.0)` (0 dB on digital silence `<= -60 LUFS`), and apply `volume={delta_db:.3f}dB,alimiter=limit=0.812831:level=false` in the final pass!
     - Preserves `> 32` segment hierarchical batching (`24`-segment lossless 48 kHz FLAC intermediates), CRT watermark overlay, A/V parity gate (`<= 0.10s`), and `{Web Delivery Packaging}`.
4. **Turbo8 Draft Master Concat (`Turbo8 Cell[5]` L2708–2733):**
   - For mixed episodes (`episode_has_dialogue_lock == True`), resample non-dialogue standalone draft clips cleanly to `48,000 Hz` stereo AAC (video `-c:v copy`) so every `draft_clip_*.mp4` and `draft_chain_*.mp4` is uniform `48,000 Hz` stereo; also probe audio stream compatibility before `-f concat -c copy` and fall back to `-c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2` if mixed cached sample rates occur.

### 5.3 Hard Regression Invariants Verified Across Existing Test Suites (MUST NEVER BREAK)
Every downstream edit MUST keep all existing suites green:
1. `tests/test_fs042_part3_colab_relay_engine.py`:
   - Exact cell counts (`engine=7`, `turbo8=6`, `batch=6`), empty code-cell outputs, valid AST, zero secrets.
   - Cell 4 exact 29 nodes + `--cache-none`; zero forbidden tokens (`/free`, `free_memory`, `unload_models`, `VAEDecodeAudio`, `MiniMaxH3ContextWindows`, `MAX_CHAIN_RUN_FRAMES`, `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`, `or 80.0`, `1..24`, `amix` — **even in comments!**).
   - `relay_checkpoint_paths(...)` exact dict equality with `platodoom.channels.relay_checkpoint_paths`.
   - `resolve_relay_chain_execution_plan` works with `_InMemoryGCSClient` (which lacks `get_json`/`put_json`).
   - `assemble_relay_chain_segment` legacy 32 kHz calls in T6 still emit `32000 Hz / 2 ch` when no 48 kHz/dialogue flag is set.
   - `platodoom/films_colab.py` `@param` stamping (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `REROLL_CLIP`, `USE_REALISM_LORA`, `PRODUCTION_STEPS`) stays intact.
2. `tests/test_fs042_part4_scalable_episode_assembly.py`:
   - Zero raw inline `"-filter_complex"` string literal ANYWHERE inside `stitch_episode_with_music_bed` AST!
   - Local `import tempfile` and `import shutil` inside `stitch_episode_with_music_bed` (AST-extracted without module globals).
   - Zero `amix`; every `alimiter=` includes `:level=false`; 100% byte-identical `_apply_platodoom_watermark_standalone` across all 5 notebooks.
   - Direct (`<= 32`), hierarchical (`> 32`, batch size `24`, lossless FLAC intermediates), 49-seg singleton, 105-clip shuffled integer order, and FFmpeg 6.1.1 `-threads 13` parity all pass with zero temp leaks.
3. `tests/test_fs038_part3_audio_mastering.py`:
   - Literal `"sidechaincompress=threshold=0.05"` and exact 3-line post-`sidechaincompress` `aresample=48000` / `apad` source regex MUST remain intact in `stitch_episode_with_music_bed` (non-dialogue branch)!
   - Non-dialogue episodes with `has_music=False` MUST have `<= 0.10 dB` RMS shift and strictly ONE `alimiter=limit=0.95:level=false`!
4. `tests/test_fs038_part2_colab_graphs.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs035_social_full_parity.py`:
   - Non-dialogue `build_realism_production_graph` / `build_episode_clip_graph` keep `"scheduler": "beta"` (asserted by `test_fs028` L1196 & L1323!).
   - `ACTIVE_VRAM_GB = require_probed_vram_gb()` remains before discovery / FIFO claim loop.
   - Shared `chain_root_seed`, shared `LoadImage` node IDs, and `[tail_guide_id, 0]` feeding `BasicGuider` remain intact.

---

## 6. Upstream Callers & Downstream Consumers Touching Part 4
- **Upstream Callers (Read-Only):**
  - `platodoom/films_colab.py` (`build_configured_episode_notebook_dict`, `build_configured_batch_notebook_dict`) — stamps `@param` values into all 3 notebooks at launch; requires all `#@param` headers (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`) to remain syntactically valid.
  - `platodoom/channels.py` (`validate_dialogue_track`, `resolve_dialogue_timeline_spec`, `compute_dialogue_track_hash`, `relay_checkpoint_paths`) — defines canonical `episode.json` `dialogue_track` schema and relay path naming.
  - `platodoom/dialogue_assembler.py` (`assemble_clip_dialogue_track`, `ensure_episode_dialogue_tracks_assembled`, `probe_audio_file_exact`, `mix_dialogue_wavs_local`) — produces `clip_<tok>_master_48k.wav` (`48 kHz`, `-17 LUFS`, `T_aud * 1200`) and `clip_<tok>_guide_32k.wav` (`32 kHz`, `T_aud * 800`) on GCS prior to notebook launch.
  - `platodoom/episode_compiler.py` — ensures zero `<Audio N>` tokens and verbatim `<d>[Language] ...</d>` lines in prompts for dialogue-locked clips.
  - `platodoom/batch_queue.py` — enqueues `queue/episodes/<job_id>.json` jobs consumed by `MiniMax_H3_Episode_Batch.ipynb`.
- **Downstream Consumers:**
  - ComfyUI server on Colab (`MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3SigmaShift`, `LoadAudio`, `BasicScheduler`, `LTXVAudioVAEDecode`, `SaveAudioAdvanced`).
  - `{GCS Single Source of Truth}` (`relay/relay_meta.json`, `relay/relay_<tok>_audio.flac`, `clip_<tok>.mp4`, `chain_<SS>_to_<EE>.mp4`, `master_<ep_id>.mp4`, `web_<ep_id>.mp4`, `poster_<ep_id>.jpg`, `video_meta.json`, `feeds/catalog.json`).
  - Local `platodoom films` Studio UI & `{Public TikTok-Style Website}` (reads published `master_*.mp4`, `web_*.mp4`, `feeds/catalog.json`).

