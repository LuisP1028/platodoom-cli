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
