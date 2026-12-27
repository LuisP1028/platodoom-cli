# Refined Specification (Auto-Bridged Stage 1 for FS-043 Part 2 Run `20261227T211014-077-wiyc`)

## Active FS-043 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T211014-077-wiyc/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261227T211014-077-wiyc/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py` & Part 2 pytest/ffmpeg suites).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261227T211014-077-wiyc` for human review and merge before running `scan-plan-implement-fs043-part3.mts`.

## FS-043 PART 2 OF 4 Governance, Multi-Character Dialogue Timeline & Compiler Sync Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Ground every sample-count and loudness claim in real `ffmpeg`/`ffprobe` execution — zero mocked FFmpeg binaries.
- **STRICT PART 2 SCOPE ONLY (`platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py` & Part 2 pytest suites):**
  - **IN SCOPE:**
    1. **Per-Clip `dialogue_track` Schema, Validation & Exact `T_aud` Grid (`platodoom/channels.py` — §4.1, §4.2, EC-05, EC-08, EC-09):**
       - Define exact `T_aud` resolver for standalone `{124: 207, 243: 405, 362: 603}` and FS-042 chained `{102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` segments (`clip_duration_sec = T_aud / 40.0`, `N_guide_32k = T_aud * 800`, `N_master_48k = T_aud * 1200`).
       - Validate optional `dialogue_track` (`mode='voice_studio_locked'`, `audio_policy='studio_dialogue_only'`, `1..16` chronologically sorted turns, `speaker_type` in `{'character', 'off_screen_narrator'}`, `character_ref` verified against clip's attached visual references -> fail fast `DIALOGUE_SPEAKER_NOT_IN_CLIP`, deterministic `subject_slot` & `speaker_tag` `S1..SK`, `start_offset_sec >= 0`, `gain_db in [-6.0, +6.0]`, max spoken end `<= clip_duration_sec - 0.15` -> fail fast `DIALOGUE_EXCEEDS_CLIP_WINDOW` with smallest fitting standalone or `51m` chained frame tier recommendation, and deterministic SHA-256 `dialogue_track_hash`).
       - Enforce mutual exclusion (EC-09): whenever `dialogue_track.mode == 'voice_studio_locked'`, suppress/reject legacy `<Audio 1..3>` `voice_references` on that clip so MiniMax-H3 never receives contradictory standalone `ref_audios`, while keeping clips without `dialogue_track` 100% backward-compatible.
       - Update `validate_episode_manifest`, `resolve_effective_clip_dialogue_mode` (dialogue-locked clip -> `'dialogue_allowed'`), and `validate_episode_assets_on_gcs` to preserve & verify `dialogue_track` and its assembled GCS WAVs.
    2. **Deterministic Local FFmpeg Multi-Line Clip Audio Assembler (`platodoom/dialogue_assembler.py` — §4.3, §8.1, EC-05, EC-06, EC-07, EC-12):**
       - Download source turn WAVs from `{GCS Single Source of Truth}` (verifying duration within `<= 50 ms` tolerance -> fail fast `DIALOGUE_AUDIO_MISSING` / duration mismatch).
       - Resample heterogeneous inputs (e.g., `24 kHz` Qwen3 + `48 kHz` VoxCPM2 in the same clip) cleanly to `48,000 Hz` stereo float, apply per-line `gain_db` and `10 ms` edge fades, place at exact millisecond `start_offset_sec` onto silence canvas (supporting deliberate simultaneous overlap cleanly without unwanted attenuation), normalize spoken loudness to `-17.0 LUFS` ± 1.0 LU with true-peak limiting `<= -1.5 dBFS`, and emit bit-exact `clip_<tok>_master_48k.wav` (`48000 Hz`, 2 ch, exact `T_aud * 1200` samples) and `clip_<tok>_guide_32k.wav` (`32000 Hz`, 2 ch, exact `T_aud * 800` samples, `% 800 == 0`).
       - Upload both artifacts to `channels/<channel_id>/episodes/<episode_id>/dialogue/` in GCS, skipping redundant re-assembly/re-upload when existing GCS artifacts match `dialogue_track_hash` and verified exact sample counts.
    3. **Episode Compiler Prompt Synchronization & Verbatim Gate (`platodoom/episode_compiler.py` — §5, EC-07, EC-09):**
       - When compiling/rerolling a clip with `dialogue_track.mode == 'voice_studio_locked'`: force `dialogue_mode='dialogue_allowed'`, enforce `[reference generation]` header (ZERO `+ audio reference` and ZERO `<Audio N>` tokens across all 6 sections).
       - Inject every line's exact chronological timestamp `[t=start..end]`, speaker attribution (`<Subject N> (Sx)` / `off-screen narrator (Sx)` / compound `(S1,S2)` overlaps), verbatim `<d>[Language] {spoken_text}</d>`, opening-silence/gap/tail lip-closure cues, and positive clean-frame wording (prohibiting negative `'no subtitles'` / `'without subtitles'` phrases per ComfyUI `#18311`).
       - Enforce a deterministic post-compile verbatim integrity gate confirming every `dialogue_track` line's exact `spoken_text` survives inside `<d>[Language] ...</d>` in order and zero `<Audio N>` tokens leaked.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/voice_studio.py`, `platodoom/films.py`, ANY `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{1,3,4}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and pytest/ffmpeg suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` using REAL local `ffmpeg` & `ffprobe` to verify: (1) all 8 standalone & FS-042 chained `T_aud` tiers produce exact `T_aud * 800` (`% 800 == 0`) 32 kHz guides and exact `T_aud * 1200` 48 kHz masters in `<= 500 ms` local compute; (2) heterogeneous `24 kHz` + `48 kHz` 2-character turns AND overlapping simultaneous turns mix cleanly with true peak `<= -1.5 dBFS` and `-17 LUFS` ± 1.0 LU; (3) `DIALOGUE_EXCEEDS_CLIP_WINDOW` (with exact recommended tier), `DIALOGUE_SPEAKER_NOT_IN_CLIP`, mutual exclusion against `<Audio 1..3>`, and `dialogue_track_hash` determinism/cache-hit skipping; (4) compiler output emits `[reference generation]`, zero `<Audio N>`, zero `'no subtitles'`, verbatim chronological `<d>` lines with `(S1,S2)` overlaps & lip-closure cues; AND keep `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs031_per_clip_dialogue_controls.py` 100% green.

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
# Codebase & Dataflow Map — FS-043 Part 2 of 4

**Run ID:** `20261227T211014-077-wiyc`  
**Branch:** `agent/codebase-mapper-20261227T211014-077-wiyc`  
**Specification Scope:** `functional_specification_043.md` — **PART 2 OF 4 ONLY** (§4.1–§4.3, §5, §8.1 [local assembly budget], EC-05..EC-09, EC-12, §9 #2)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`) and `RULE[user_global]`.

---

## 1. Scope & Strict Partition Boundaries (FS-043 Part 2 of 4)

### In Scope (Part 2 of 4)
1. **Per-Clip Multi-Character `dialogue_track` Schema & Manifest Integration (`platodoom/channels.py`):**
   - Exact §4.1 `T_aud` timeline table (standalone `124/243/362` and FS-042 `51m` chained `102/153/204/255/306`), `0.15s` tail margin, `N_guide_32k = T_aud * 800`, `N_master_48k = T_aud * 1200`.
   - Per-clip `dialogue_track` normalization, speaker resolution against visual references (`DIALOGUE_SPEAKER_NOT_IN_CLIP`, EC-08), chronological global speaker IDs `(S1, S2, ...)`, hard fit gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, EC-05), mutual exclusion with legacy `<Audio 1..3>` (`voice_references: []`, EC-09), ComfyUI `#18311` positive clean-frame wording validation, verbatim `<d>[Language] ...</d>` integrity validation, and 100% backward compatibility when `dialogue_track` is omitted or `mode == "none"`.
   - `ChannelGCSStore.validate_episode_assets_on_gcs` and `ChannelGCSStore.publish_episode_manifest` integration (verifying/auto-assembling `master_48k.wav` and `guide_32k.wav` before writing `episode.json`).
2. **Deterministic Exact-Sample Local FFmpeg Dialogue Assembler (`platodoom/dialogue_assembler.py` — NEW):**
   - Local FFmpeg mixer/resampler homogenizing mixed-rate takes (e.g. `24 kHz` Qwen3 + `48 kHz` VoxCPM2, EC-06), per-line gain trim (`[-6.0, +6.0] dB`), `10 ms` click-free fades, exact millisecond placement with non-attenuated overlapping speech (`amix=...:normalize=0`, EC-07), `-17.0 LUFS ± 1.0 LU` normalization + `<= -1.5 dBFS` true-peak limiting, emitting bit-exact `clip_<tok>_master_48k.wav` (`48 kHz`, 2 ch, `T_aud * 1200` samples) and `clip_<tok>_guide_32k.wav` (`32 kHz`, 2 ch, `T_aud * 800` samples, `% 800 == 0`).
   - Deterministic SHA-256 `dialogue_track_hash` and GCS custom-metadata cache check (`head_object`) skipping redundant re-assembly/re-upload when hash + exact sample counts match, and invalidating deterministically on any line/timing/generation edit (EC-12).
3. **Episode Compiler & Prompt Synchronization (`platodoom/episode_compiler.py`):**
   - Synchronize `_build_dialogue_instructions`, `_build_clip_ref2va_prompt`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `_validate_and_hydrate_compiled_clips`, and `reindex_custom_clips` with `dialogue_track.mode == "voice_studio_locked"`.
   - Enforce zero `<Audio N>`, zero `+ audio reference`, exact chronological verbatim `<d>[Language] ...</d>` lines attributed to `<Subject N> (Sx)` / off-screen narrator / compound `(Sx,Sy)` overlap tags, opening-silence & lip-closure beat cues, ComfyUI `#18311` clean-frame wording, and post-compile verbatim integrity verification (§5 #4).
4. **Hermetic Bundle Lockstep Parity (for new module `platodoom/dialogue_assembler.py`):**
   - Register `"platodoom/dialogue_assembler.py"` in both `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs` (`const RUNTIME_BUNDLE_MANIFEST`) in exact lockstep (`182 -> 183` entries) and update the 8 existing tests asserting exact length `182`.

### Strictly Out of Scope — DO NOT EDIT
- **Part 1 (Already Merged at `bb87f96`):** `platodoom/voice_studio.py` (read-only reference only)
- **Part 3 (Deferred):** `platodoom/films.py` (HTTP API `/api/channels/<cid>/dialogue/assemble` and Studio UI)
- **Part 4 (Deferred):** ALL `notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, etc.)
- **Protected Surfaces:** `platodoom/gcs_storage.py` (read-only), `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/films_colab.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape & Entry Points

### Repository Layout (Relevant Subsystems)
```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative domain & evaluation glossary
├── functional_specification_043.md      # Target spec (351 lines)
├── docs/
│   ├── voice_cloning_and_minimax_h3_research.md          # Primary-source H3 AddGuide & #18311 audit
│   └── voxcpm2_and_qwen3_tts_official_contracts_research.md
├── package.json                         # npm packaging ("platodoom/" directory glob)
├── bin/platodoom.mjs                    # Node launcher + mirrored RUNTIME_BUNDLE_MANIFEST (182 entries)
├── platodoom/
│   ├── bundle.py                        # Python RUNTIME_BUNDLE_MANIFEST (182 entries — lockstep with .mjs)
│   ├── gcs_storage.py        (4,072 L)  # Pure-stdlib GCS JSON API v1 client (FilmsGCSStore) [READ-ONLY]
│   ├── channels.py          (11,699 L)  # Episode manifest schema, Ref2VA prompt formatter/validator, ChannelGCSStore
│   ├── episode_compiler.py   (5,293 L)  # Single-clip, full-episode, verbatim & reroll compilers
│   ├── visual_styles.py                 # Visual style & aesthetics.md dialogue conditioning helpers
│   ├── voice_studio.py       (5,740 L)  # Part 1 merged: Voice Studio domain, Whisper ASR, takes library [READ-ONLY]
│   ├── films.py             (28,263 L)  # Local HTTP server & Studio UI [DO NOT EDIT — Part 3]
│   ├── batch_queue.py                   # FIFO batch queue enqueue/claim calling publish_episode_manifest
│   ├── films_colab.py                   # Colab staging calling publish_episode_manifest / validate_episode_assets_on_gcs
│   └── gemini_compiler.py               # Public website compiler calling compile_single_custom_clip [DO NOT EDIT]
└── tests/
    ├── test_fs031_per_clip_dialogue_controls.py
    ├── test_fs041_part1_voice_studio_contracts_and_store.py  # Contains reusable _LoopbackGCSState & _make_wav_bytes
    ├── test_fs042_part1_relay_grid_and_caps.py               # FS-042 unlimited clips & 39f/51m relay test suite
    └── test_fs043_part1_voice_studio_hardening_and_asr.py    # Part 1 verification suite
```

### Runtime Environment & Empirical Tooling Verification
- **OS & Media Binaries:** macOS with Homebrew `ffmpeg 9.0.1` and `ffprobe` installed at `/opt/homebrew/bin/ffmpeg` and `/opt/homebrew/bin/ffprobe`.
- **Verified Local FFmpeg Filters (`ffmpeg -hide_banner -filters` & `-h filter=...`):**
  - `aresample` (supports both `swr` default and `soxr` with `precision`), `aformat`, `volume`, `afade`, `adelay`, `amix` (supports `normalize=0`), `apad`, `atrim`, `asetpts`, `asplit`, `anullsrc`, `ebur128`, `loudnorm`, `alimiter` (supports `limit`, `level=false`, `latency=true`).
- **Import Performance & Pure-Stdlib Invariant:**
  - `platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, and `platodoom/voice_studio.py` strictly use Python stdlib only at import time (zero eager `numpy`, `scipy`, `soundfile`, `torch`, `PIL`, or `google.*`), maintaining `<= 500 ms` localhost cold-boot latency.
  - **Import DAG (Must Stay Acyclic):**
    - `gcs_storage.py` → `config.py`
    - `channels.py` → `config.py`, `films.py` (errors/constants), `visual_styles.py` (lazy-imports `gcs_storage.py` inside functions/methods)
    - `episode_compiler.py` → `channels.py`, `films.py`, `visual_styles.py`
    - `voice_studio.py` → `channels.py`, `films.py`, `gcs_storage.py`
    - **`dialogue_assembler.py` (NEW):** imports `channels.py`, `films.py`, `gcs_storage.py` (pure stdlib + subprocess `ffmpeg`/`ffprobe` + `wave`/`struct` RIFF parsing). `channels.py` and `episode_compiler.py` can either host the pure schema/timeline constants in `channels.py` (imported by `dialogue_assembler.py`) or lazy-import `dialogue_assembler.py` inside functions/methods so zero circular imports occur.

---

## 3. End-to-End Dataflow & Storage

### Current Runtime Dataflow (Pre-FS-043 Part 2)
```text
[Studio UI / Caller (films.py, batch_queue.py, films_colab.py, gemini_compiler.py)]
   │
   ├─► Single Clip:  episode_compiler.compile_single_custom_clip(...)
   │      ├─ validate_clip_num_frames + resolve_clip_continuation (39f/51m)
   │      ├─ validate_clip_reference_caps (1..9 visual, 0..3 voice, <=12 total)
   │      ├─ _normalize_single_clip_visual_references + compute_visual_slot_layout
   │      ├─ normalize_voice_references (legacy <Audio 1..3>)
   │      ├─ _build_dialogue_instructions(eff_dialogue, bound_voices, ...)
   │      ├─ LLM (agy-local / gemini / qwen3.8-27b) OR Verbatim fast path
   │      └─ _build_clip_ref2va_prompt ─► format_ref2va_prompt ─► validate_ref2va_prompt
   │
   ├─► Full Episode: episode_compiler.compile_episode_prompts(...) / compile_verbatim_episode(...)
   │      ├─ _build_episode_compiler_prompt ─► LLM
   │      └─ _validate_and_hydrate_compiled_clips ─► _build_clip_ref2va_prompt ─► validate_episode_manifest
   │
   ├─► Clip Re-Roll: episode_compiler.reroll_single_clip(...)
   │      ├─ validate_episode_manifest(draft_for_validation, strict_profile=True)
   │      ├─ _build_reroll_compiler_prompt ─► LLM (or verbatim)
   │      ├─ _build_clip_ref2va_prompt
   │      └─ validate_episode_manifest(updated_draft, strict_profile=True)
   │
   └─► Publish:      ChannelGCSStore.publish_episode_manifest(channel_id, manifest)
          ├─ validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)
          ├─ validate_episode_assets_on_gcs(normalized)  [head_object on every ref/voice/music]
          ├─ gcs.put_json("channels/<cid>/episodes/<ep_id>/episode.json", normalized, custom_metadata=...)
          └─ sync_watermark_logo_to_gcs()
```

### Target Part 2 Dataflow Additions
1. **Voice Studio Dialogue Take Inputs (from Part 1 `{GCS Single Source of Truth}`):**
   - Synthesized takes live at `voice_studio/jobs/<job_id>/outputs/take_<NN>.wav` (returned by `VoiceStudioGCSStore.list_dialogue_takes()` at `platodoom/voice_studio.py:4809`), or episode-scoped custom dialogue uploads at `channels/<channel_id>/episodes/<episode_id>/dialogue/<file>.wav`.
   - Note: `VoiceStudioGCSStore` takes may be `48,000 Hz` (`VoxCPM2`) or `24,000 Hz` (`Qwen3-TTS`) mono or stereo WAVs.
2. **Local Assembly & GCS Cache (`platodoom/dialogue_assembler.py`):**
   - Inputs: `channel_id`, `episode_id`, `clip_index`, `target_frame_count` (or `num_frames` + `chain_from_previous` + `continuation`), `visual_references`, `lines[]`, `audio_policy="studio_dialogue_only"`, `gcs_store`.
   - Validates speaker binding (`character_ref` in `visual_references` with valid `subject_slot`), GCS existence (`head_object` capturing `audio_generation`), exact probed duration (within `<= 50 ms` of declared `duration_sec`), hard duration gate (`max_end <= max_spoken_end_sec`), and computes SHA-256 `dialogue_track_hash`.
   - Checks GCS cache via `head_object` on:
     - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_master_48k.wav`
     - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_guide_32k.wav`
     (using `format_clip_index_token(clip_index)` → `"01".."99"`, `"100"`, etc.)
   - On cache hit (both exist, custom metadata `dialogue_track_hash` matches, expected sample counts match, byte size valid): returns cached metadata without re-running FFmpeg or re-uploading.
   - On cache miss: downloads line WAVs to a `0o700` temp directory, runs deterministic local FFmpeg mastering, verifies exact RIFF PCM sample counts (`T_aud * 1200` and `T_aud * 800`), uploads both WAVs with custom metadata (`dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`), cleans up temp dir in `try/finally`.
3. **Manifest Publication (`ChannelGCSStore.publish_episode_manifest`):**
   - When any clip has `dialogue_track.mode == "voice_studio_locked"`:
     - If assembled artifacts are missing or `dialogue_track_hash` is absent/stale, runs `assemble_clip_dialogue_track(...)` (using the store's `FilmsGCSStore`) BEFORE `validate_episode_manifest` / `validate_episode_assets_on_gcs` / `put_json`, failing fast on any overflow, missing speaker, or missing audio before mutating `episode.json`.
   - `validate_episode_assets_on_gcs` verifies `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and every `line["audio_gcs_path"]` via `head_object` (`size_bytes > 0`).

---

## 4. Exact Mathematical Timeline Grid & Local FFmpeg DSP Invariants

### 4.1 Exact §4.1 Timeline Grid (Verified First-Principles Math)
Constants: `CLIP_FPS = 24`, `AUDIO_LATENT_HZ = 40` (`FRAME_RESCALE = 5/3`), `GUIDE_SAMPLE_RATE = 32000` (`800` samples/token), `MASTER_SAMPLE_RATE = 48000` (`1200` samples/token), `DIALOGUE_TAIL_SAFETY_MARGIN_SEC = 0.15`.

| Clip Mode | `target_frame_count` (`F`) | Video Dur (`F / 24`) | `T_aud` | `clip_duration_sec` (`T_aud / 40`) | `N_guide_32k` (`T_aud * 800`, `% 800 == 0`) | `N_master_48k` (`T_aud * 1200`) | `max_spoken_end_sec` (`min(F/24, T_aud/40) - 0.15`) | `frame_idx` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standalone 5s | `124` | `5.1667s` | `207` | `5.175s` | `165,600` | `248,400` | `5.0167s` | `0` |
| Standalone 10s | `243` | `10.1250s` | `405` | `10.125s` | `324,000` | `486,000` | `9.9750s` | `0` |
| Standalone 15s | `362` | `15.0833s` | `603` | `15.075s` | `482,400` | `723,600` | `14.9250s` | `0` |
| Chained `m=2` | `102` (win `141`) | `4.2500s` | `170` | `4.250s` | `136,000` | `204,000` | `4.1000s` | `39` |
| Chained `m=3` | `153` (win `192`) | `6.3750s` | `255` | `6.375s` | `204,000` | `306,000` | `6.2250s` | `39` |
| Chained `m=4` | `204` (win `243`) | `8.5000s` | `340` | `8.500s` | `272,000` | `408,000` | `8.3500s` | `39` |
| Chained `m=5` | `255` (win `294`) | `10.6250s` | `425` | `10.625s` | `340,000` | `510,000` | `10.4750s` | `39` |
| Chained `m=6` | `306` (win `345`) | `12.7500s` | `510` | `12.750s` | `408,000` | `612,000` | `12.6000s` | `39` |

**Critical Formula Reconciliation:**
- `max_spoken_end_sec = round(min(F / 24.0, T_aud / 40.0) - 0.15, 4)` matches **all 8 rows** of FS-043 §4.1 to 4 decimal places (specifically `5.0167s` for `124f` where `F/24 < T_aud/40`, and `14.9250s` for `362f` where `T_aud/40 < F/24`, while all `243f` and `51m` chained tiers satisfy `F/24 == T_aud/40` identically).
- `target_frame_count` matches `effective_clip_visible_frames(num_frames, chain_from_previous=..., continuation=...)` in `platodoom/channels.py:1038`: standalone clips map `num_frames -> {124, 243, 362}` and chained clips map `continuation["extension_frames"] -> {102, 153, 204, 255, 306}`. Legacy montage frames `(56, 73, 90, 107)` are NOT in the §4.1 grid and must fail fast when `dialogue_track.mode == "voice_studio_locked"`.

### 4.2 Local FFmpeg DSP & Budget Traps (Verified Against Local `ffmpeg 9.0.1`)
1. **Never use default `amix` attenuation:** FFmpeg `amix` defaults to `normalize=1` (dividing amplitude by `inputs`). MUST pass `amix=inputs=<K>:duration=first:dropout_transition=0:normalize=0` onto an `anullsrc` canvas of exact `N_master_48k` samples so overlapping lines (EC-07) sum without unintended attenuation.
2. **Prevent `alimiter` lookahead time shift:** Local `ffmpeg -h filter=alimiter` confirms `latency` (`compensate delay`) defaults to **`false`** and `level` (`auto level`) defaults to **`true`**. MUST pass `alimiter=limit=0.841395:level=false:latency=true:attack=5:release=50` (`-1.5 dBFS = 10^(-1.5/20) ≈ 0.841395`) ONLY when needed (or always with `level=false:latency=true`) so zero 5 ms lookahead drift is introduced and peaks never exceed `-1.5 dBFS`.
3. **Linear 2-Pass Loudness Normalization on Sparse Dialogue (`-17.0 LUFS ± 1.0 LU`):**
   - Pass 1: Mix all lines (`aresample=48000`, `aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo`, `volume={gain_db}dB`, `afade=t=in:st=0:d=0.01`, `afade=t=out:st={max(0,dur-0.01)}:d=0.01`, `adelay={delay_ms}|{delay_ms}`, summed via `amix=...:normalize=0` onto `N_master_48k` silent canvas, trimmed to exact `end_sample={N_master_48k}`) into a 48 kHz float temp WAV while measuring integrated loudness (`loudnorm=I=-17:TP=-1.5:LRA=11:print_format=json` or `ebur128`).
   - Pass 2: Apply linear scalar gain (`delta_db = -17.0 - measured_i`, guarded for near-silent inputs where `measured_i <= -60.0` so silence doesn't amplify noise) + `alimiter=limit=0.841395:level=false:latency=true` + exact sample lock (`apad=whole_len={N_master_48k},atrim=end_sample={N_master_48k},asetpts=PTS-STARTPTS`) → `pcm_s16le` `48,000 Hz` stereo `master_48k.wav`; and derive `guide_32k.wav` directly from that mastered 48k stream via `asplit` (or direct resample from `master_48k.wav`) using `aresample=32000,aformat=sample_rates=32000:channel_layouts=stereo,apad=whole_len={N_guide_32k},atrim=end_sample={N_guide_32k},asetpts=PTS-STARTPTS` → `pcm_s16le` `32,000 Hz` stereo `guide_32k.wav`.
   - Post-verify BOTH WAV files via pure-Python RIFF header inspection (`sample_rate`, `channels == 2`, exact `sample_count`, `guide_samples % 800 == 0`).
   - **Budget Check (§8.1):** Max `15.08s` clip = `723,600 * 4 = 2.89 MB` (`48k` 16-bit stereo) + `482,400 * 4 = 1.93 MB` (`32k` 16-bit stereo) = `~4.82 MB` total (fits single multipart upload `<= 5 MiB` threshold in `FilmsGCSStore`!). Local 2-pass FFmpeg on Apple Silicon executes in `~100–250 ms` (well inside `<= 500 ms` compute budget).

---

## 5. Existing Modules & Functions to Reuse

### 5.1 `platodoom/channels.py`
| Symbol | Location | Exact Signature & Behavior | Reuse / Extension Role |
|---|---|---|---|
| `CANONICAL_CLIP_NUM_FRAMES`, `VALID_CHAIN_EXTENSION_FRAMES`, `CLIP_FPS`, `SUPPORTED_VOICE_LANGUAGES` | `L97–L151` | `(124, 243, 362)`, `(102, 153, 204, 255, 306)`, `24`, 11 official H3 languages | Reuse directly as authoritative frame/language enums |
| `resolve_clip_continuation` | `L842–L1035` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation: Optional[Mapping] = None) -> Optional[Dict[str, int]]` | Reuse for FS-042 `39f`/`51m` grid validation (`overlap_frames=39`, `extension_frames`, `window_frames`) |
| `effective_clip_visible_frames` | `L1038–L1053` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping] = None) -> int` | Reuse to map any clip to its exact `target_frame_count` (`124/243/362` standalone or `102/153/204/255/306` chained) |
| `compute_visual_slot_layout` | `L1297–L1353` | `(references: Sequence[Mapping]) -> Dict[str, Any]` (`entries`, `pic_count`, `subject_count`, `pic_to_subject`, `subject_to_pic`, `keyframe_slots_set`, `style_subject_slots`) | Reuse as single source of truth to resolve `character_ref` (`refs/people/<file>`) to `1`-based `<Subject N>` (`subject_slot`), rejecting pinned keyframes (`subject_slot is None`) |
| `build_expected_summary_task_tags` | `L1356–L1374` | `(*, chain_from_previous: bool, has_normal_references: bool, has_keyframes: bool, has_voices: bool) -> List[str]` | Reuse with `has_voices=False` on dialogue-locked clips so `summary:` produces `[reference generation]` (or `[video continuation + reference generation]`), NEVER `+ audio reference` |
| `format_clip_index_token` | `L1566–L1578` | `(clip_index: int) -> str` (`"01".."99"`, `"100"`, ...) | Reuse for deterministic `dialogue/clip_<tok>_master_48k.wav` and `clip_<tok>_guide_32k.wav` paths (FS-042 `1..N` unlimited clips) |
| `resolve_effective_clip_dialogue_mode` | `L2707–L2732` | `(clip: Mapping, *, episode_dialogue_mode: str = "non_verbal_only") -> str` | **Extend** Tier 0: `dialogue_track.mode == "voice_studio_locked"` → unconditionally `"dialogue_allowed"` |
| `extract_dialogue_blocks` / `validate_dialogue_tags_syntax` | `L2735–L2861` | Extracts/validates `<d>[Language] ...</d>` blocks | Reuse for post-compile verbatim `<d>` verification |
| `normalize_voice_language` | `L2864–L2872` | `(raw_lang: Any) -> str` | Reuse for language normalization (validate strict membership in `SUPPORTED_VOICE_LANGUAGES` for `dialogue_track.lines`) |
| `normalize_voice_references` | `L2913–L3068` | `(raw_voices, *, visual_references=()) -> List[Dict]` | Keep untouched for non-locked legacy `<Audio 1..3>` clips; bypassed/empty (`[]`) when `dialogue_track.mode == "voice_studio_locked"` |
| `format_ref2va_prompt` / `validate_ref2va_prompt` | `L3316–L4650` | 6-section Ref2VA assembler & strict validator | **Extend** for dialogue-locked clips: ComfyUI `#18311` clean-frame check, verbatim line integrity check, optional `r34l1sm` suppression when dialogue-locked |
| `validate_episode_manifest` | `L6638–L7399` | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict` | **Extend** to validate/normalize/persist `clip["dialogue_track"]`, enforce EC-05/EC-08/EC-09, and preserve backward compatibility when absent |
| `ChannelGCSStore.validate_episode_assets_on_gcs` | `L10941–L11042` | `(self, manifest: Mapping) -> Dict` | **Extend** to `head_object`-verify `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and each `line["audio_gcs_path"]` |
| `ChannelGCSStore.publish_episode_manifest` | `L11044–L11102` | `(self, channel_id, manifest, *, gcs_output_prefix=None) -> Dict` | **Extend** to auto-assemble/verify dirty or unassembled `voice_studio_locked` clips before `validate_episode_manifest` + `validate_episode_assets_on_gcs` + `put_json` |

### 5.2 `platodoom/gcs_storage.py` (READ-ONLY)
| Symbol | Location | Exact Signature & Return Shape | Reuse Role in `dialogue_assembler.py` |
|---|---|---|---|
| `FilmsGCSStore.head_object` | `L1494–L1503` | `(object_path: str) -> Optional[Dict]` returning `{object_path, gcs_uri, size, size_bytes, generation, etag, content_type, metadata: Dict[str, str], ...}` or `None` on 404 | Verify line audio exists & read `generation`; check cached `master_48k.wav` / `guide_32k.wav` custom `metadata["dialogue_track_hash"]` and `size_bytes` |
| `FilmsGCSStore.download_to_path` | `L1668–L1735` | `(object_path: str, dest_path: Path, *, chunk_bytes=262144) -> Dict` (returns meta) | Stream source Voice Studio line WAVs to `0o700` temp dir safely (`<= 16 MiB` RAM) |
| `FilmsGCSStore.put_file_streaming` | `L2153–L2189` | `(object_path: str, source_path: Path, *, content_type="", conflict_policy="unique_suffix", if_generation_match=None, custom_metadata=None) -> Dict` | Upload `master_48k.wav` & `guide_32k.wav` with `conflict_policy="replace"`, `content_type="audio/wav"`, and `custom_metadata={"dialogue_track_hash": ..., ...}` |
| `FilmsGCSStore.put_bytes` | `L2122–L2151` | `(object_path, data, *, content_type="", custom_metadata=None, conflict_policy="replace") -> Dict` | Alternative upload for small WAVs (`<= 5 MiB`) with `custom_metadata` |
| `validate_gcs_object_path` | `L217–L253` | `(object_path: str, *, allowed_prefixes=CANONICAL_GCS_PREFIXES) -> str` | Reuse for strict path validation (`voice_studio/` and `channels/` are both in `CANONICAL_GCS_PREFIXES` at `L53–L63`) |
| `GCSStorageError` | `L175–L200` | `(code, message, *, status_code=400, details=None)` | Catch & wrap or propagate cleanly with actionable fail-fast errors |

### 5.3 `platodoom/voice_studio.py` (READ-ONLY — Part 1 Baseline)
| Symbol | Location | Behavior | Reuse Role |
|---|---|---|---|
| `measure_wav_duration_exact` | `L3319–L3429` | Exact unrounded RIFF WAV / `ffprobe` parser returning `{duration_sec, sample_count, sample_rate, channels, bits_per_sample, source}` | Reuse directly (or mirror pure-stdlib RIFF logic) in `dialogue_assembler.py` for exact sample-count verification and duration probing |
| `MINIMAX_H3_ALL_CLIP_TIERS` / `MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC` | `L219–L288` | Reference tier labels and `0.15s` margin constant | Align tier recommendation labels across Voice Studio and Episode Studio (noting §4.1 exact `min(F/24, T_aud/40) - 0.15` ceiling) |
| `VOICE_JOBS_PREFIX` (`"voice_studio/jobs/"`) | `L74` | Canonical prefix for Voice Studio take WAVs (`voice_studio/jobs/<job_id>/outputs/take_NN.wav`) | Validate `line["audio_gcs_path"]` provenance |
| `VoiceStudioGCSStore.list_dialogue_takes` | `L4809–L4971` | Returns take dicts with `take_id` (`<job_id>:take_<NN>`), `gcs_object_path`, `voice_id`, `spoken_text`, `language`, `duration_sec`, `sample_rate` | Exact producer schema feeding `dialogue_track.lines[]` |

### 5.4 `platodoom/episode_compiler.py`
| Symbol | Location | Current Gap vs FS-043 §5 |
|---|---|---|
| `_build_dialogue_instructions` | `L1564–L1621` | Only handles `<Audio 1..M>`, unguided `dialogue_allowed`, and `non_verbal_only`; lacks Branch 0 for `dialogue_track.mode == "voice_studio_locked"` (chronological `[t=start..end]` line manifest, `<Subject N> (Sx)` / narrator / `(Sx,Sy)` overlap tags, opening silence & `>= 0.40s` lip-closure cues, zero `<Audio N>`, ComfyUI `#18311` clean-frame rule). |
| `_build_episode_compiler_prompt` | `L1737–L1929` | Lacks `clip_dialogue_tracks` parameter; needs per-clip locked-dialogue injection + mutual exclusion of `c_voices`. |
| `_build_reroll_compiler_prompt` | `L1932–L2175` | Reads `target_prev["voice_references"]` only; ignores `dialogue_track` and does not pass it to `_build_dialogue_instructions`. |
| `_build_clip_ref2va_prompt` | `L2667–L2919` | Lacks `dialogue_track` param; needs mutual exclusion (`norm_voices = []`), ComfyUI `#18311` negative-subtitle check, and §5 #4 post-compile verbatim `<d>[Language] ...</d>` integrity gate. |
| `_validate_and_hydrate_compiled_clips` | `L2922–L3306` | Drops `dialogue_track` when constructing `clip_entry` (`L3214–L3238`); needs `clip_dialogue_tracks` passthrough and persistence. |
| `compile_verbatim_episode` | `L3311–L3553` | Needs per-clip `dialogue_track` passthrough (and verbatim `<d>` injection with zero `<Audio N>` when locked). |
| `compile_episode_prompts` | `L3647–L3924` | Needs per-clip `dialogue_track` extraction from `request["clip_dialogue_tracks"]` / `request["clips"]`, mutual exclusion with `clip_voices_plan`, and forwarding into `_build_episode_compiler_prompt` + `_validate_and_hydrate_compiled_clips`. |
| `reroll_single_clip` | `L3927–L4546` | Accepts neither `request["dialogue_track"]` nor preserves `existing_clip["dialogue_track"]` when rebuilding `new_clip` (`L4476–L4506`). Needs override/inheritance, EC-12 hash preservation, and pre-reroll validation tolerance if lines changed relative to old prompt. |
| `reindex_custom_clips` | `L4552–L4601` | Deep-copies `dialogue_track` but does not handle clip-index path drift (`clip_03_*` -> `clip_02_*`) or Clip #1 unchaining (`target_frame_count` shift). |
| `compile_single_custom_clip` | `L4747–L5293` | Lacks `dialogue_track: Optional[Mapping[str, Any]] = None` parameter; needs pre-LLM fail-fast validation, EC-09 mutual exclusion (`bound_voices = []`), verbatim `<d>` auto-composition, LLM prompt synchronization, and persistence onto `clip_dict["dialogue_track"]`. |

---

## 6. Required Code Edits, Additions, Edge Cases & Callers

### 6.1 New Module: `platodoom/dialogue_assembler.py`
1. **Timeline & Schema Constants / Pure Helpers:**
   - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}`
   - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}`
   - `AUDIO_LATENT_HZ = 40`, `GUIDE_SAMPLE_RATE = 32000`, `MASTER_SAMPLE_RATE = 48000`, `GUIDE_SAMPLES_PER_TOKEN = 800`, `MASTER_SAMPLES_PER_TOKEN = 1200`, `DIALOGUE_TAIL_SAFETY_MARGIN_SEC = 0.15`, `MAX_DIALOGUE_LINES_PER_CLIP = 16`, `DURATION_PROBE_TOLERANCE_SEC = 0.050`.
   - `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)`
   - `recommend_fitting_frame_tier(required_end_sec, *, chain_from_previous=False)`
   - `resolve_dialogue_track_speakers(lines, visual_references)` (resolves `character_ref` against `compute_visual_slot_layout` normal `kind == "person"` slots, fails fast `DIALOGUE_SPEAKER_NOT_IN_CLIP`, sorts by `(start_offset_sec, orig_idx)`, assigns deterministic `"S1"`, `"S2"`, ... in chronological order of first vocal appearance, flags overlapping pairs `(Sx,Sy)`).
   - `compute_dialogue_track_hash(target_frame_count, target_audio_tokens, audio_policy, ordered_lines_with_generations)` — canonical SHA-256 hex digest matching §4.2 exact tuple.
   - `validate_dialogue_track_schema(raw_track, *, visual_references, num_frames, chain_from_previous, continuation, channel_id, episode_id, clip_index, require_assembled=False)` — shared by `channels.py` (`validate_episode_manifest`) and `episode_compiler.py`.
2. **Local FFmpeg Exact-Sample Assembler & GCS Cache:**
   - `assemble_clip_dialogue_track(gcs_store, *, channel_id, episode_id, clip_index, target_frame_count=None, num_frames=None, chain_from_previous=False, continuation=None, visual_references, lines, audio_policy="studio_dialogue_only", force_reassemble=False, output_prefix=None) -> Dict[str, Any]`
   - Probes GCS `head_object` on each `line["audio_gcs_path"]` (fail fast `DIALOGUE_AUDIO_MISSING`), captures `audio_generation`, checks hash-verified GCS cache on `clip_<tok>_master_48k.wav` & `clip_<tok>_guide_32k.wav` before downloading/assembling; on miss, downloads to `0o700` temp dir, verifies probed duration within `<= 50 ms` of declared `duration_sec`, enforces hard duration gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW` with exact overflow + smallest valid tier), runs deterministic 2-pass FFmpeg mixing/loudness/limiting (`-17.0 LUFS ± 1.0 LU`, `<= -1.5 dBFS`, `amix=...:normalize=0`, `alimiter=...:level=false:latency=true`, `10 ms` fades), verifies exact sample counts (`T_aud * 1200` @ `48 kHz` 2 ch; `T_aud * 800` @ `32 kHz` 2 ch, `% 800 == 0`), uploads both with `custom_metadata` (`dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`), and returns `{ok, dialogue_track, cache_hit, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash, master_meta, guide_meta, measured_lufs, measured_true_peak_dbfs, assembly_ms}`.
   - `ensure_episode_dialogue_tracks_assembled(gcs_store, manifest, *, gcs_output_prefix=None) -> Dict[str, Any]` — invoked by `ChannelGCSStore.publish_episode_manifest` to auto-assemble/verify every `voice_studio_locked` clip before persisting `episode.json`.

### 6.2 Edits in `platodoom/channels.py`
1. `resolve_effective_clip_dialogue_mode` (`L2707`): Add Tier 0 check: active `dialogue_track.mode == "voice_studio_locked"` unconditionally returns `"dialogue_allowed"`.
2. `format_ref2va_prompt` (`L3316`):
   - Add optional `dialogue_track: Optional[Mapping[str, Any]] = None` (or `dialogue_locked: bool = False`).
   - When dialogue-locked: force `voices_list = []` (`has_voices = False`), suppress `r34l1sm` trigger token (since Colab unconditionally bypasses `r34l1sm` Realism LoRA on dialogue-locked clips per P-06 / §6.2 #2, avoiding stray `r34l1sm` speech artifacts), and strip/avoid any negative subtitle wording.
3. `validate_ref2va_prompt` (`L4131`):
   - Add optional `dialogue_track: Optional[Mapping[str, Any]] = None`.
   - When `dialogue_track.mode == "voice_studio_locked"`:
     - Enforce `voice_count == 0` (zero `<Audio N>` tokens; `summary:` never contains `+ audio reference`).
     - Reject negative subtitle phrasing (`no subtitles`, `without subtitles`, `no captions`, `without captions` — ComfyUI `#18311` guard, `INVALID_DIALOGUE_CLEAN_FRAME_PHRASING` / `INVALID_REF2VA_SCHEMA`).
     - Run verbatim chronological `<d>[Language] ...</d>` integrity check across `detailed_description` matching every line in `dialogue_track["lines"]` (accounting for `_normalize_valid_dialogue_block`'s trailing-`.` rule at `L3471`!).
4. `validate_episode_manifest` (`L6638`):
   - Validate & normalize `raw_clip.get("dialogue_track")` via `validate_dialogue_track_schema(...)`.
   - Enforce mutual exclusion (EC-09): when `dialogue_track.mode == "voice_studio_locked"`, emit `norm_voice_refs = []` (or fail fast if caller explicitly attempts to pass incompatible `<Audio N>` prompts; note exact handling in §6.5 below).
   - Pass `dialogue_track` into `resolve_effective_clip_dialogue_mode` and `validate_ref2va_prompt`.
   - Persist `clip_out["dialogue_track"] = norm_dialogue_track` whenever present (`mode == "voice_studio_locked"` or explicit `mode == "none"`), while omitting the key when absent in input for 100% backward compatibility.
5. `ChannelGCSStore.validate_episode_assets_on_gcs` (`L10941`):
   - For each clip with `dialogue_track.mode == "voice_studio_locked"`, enqueue `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and every `line["audio_gcs_path"]` into `refs_to_verify` so missing/0-byte dialogue WAVs fail fast before launch.
6. `ChannelGCSStore.publish_episode_manifest` (`L11044`):
   - Before final validation & `put_json`, if any clip has `dialogue_track.mode == "voice_studio_locked"` and needs assembly/verification (missing assembled paths, missing/mismatched `dialogue_track_hash`, or absent GCS artifacts), run `ensure_episode_dialogue_tracks_assembled(gcs, working_manifest, gcs_output_prefix=clean_output_prefix)` so publish always fails fast locally on overflow/missing assets and writes fully assembled GCS coordinates into `episode.json`.

### 6.3 Edits in `platodoom/episode_compiler.py`
1. `_build_dialogue_instructions` (`L1564`): Add `dialogue_track: Optional[Mapping[str, Any]] = None` and Branch 0 emitting §5 #1–#3 instructions (zero `<Audio N>`, chronological `[t=start..end]` speaker/narrator/overlap `(Sx,Sy)` lines, opening silence `>= 0.50s` closed-mouth cue, `>= 0.40s` gap / tail lip-closure cues, ComfyUI `#18311` positive clean-frame wording, verbatim `<d>[Language] ...</d>` lock).
2. `_build_clip_ref2va_prompt` (`L2667`): Add `dialogue_track: Optional[Mapping[str, Any]] = None`, enforce EC-09 (`norm_voices = []`), pass `dialogue_track` to `format_ref2va_prompt` and `validate_ref2va_prompt`, and run §5 #4 post-compile verbatim integrity verification (plus deterministic clean-frame/verbatim guard).
3. `compile_single_custom_clip` (`L4747`): Add `dialogue_track: Optional[Mapping[str, Any]] = None` (pre-LLM fail-fast validation against `bound_refs` + `c_frames`/`c_continuation`, EC-09 `bound_voices = []`, verbatim `<d>` composition, LLM instruction sync, persist `clip_dict["dialogue_track"]`).
4. `reroll_single_clip` (`L3927`) & `_build_reroll_compiler_prompt` (`L1932`): Support `request.get("dialogue_track")` override or inheritance from `existing_clip.get("dialogue_track")`, tolerate edited `dialogue_track` during pre-reroll validation of outgoing prompt, enforce EC-09, persist updated `dialogue_track` & `dialogue_track_hash` (EC-12).
5. `compile_episode_prompts` (`L3647`), `_build_episode_compiler_prompt` (`L1737`), `compile_verbatim_episode` (`L3311`), `_validate_and_hydrate_compiled_clips` (`L2922`): Thread per-clip `dialogue_track` cleanly end-to-end and persist onto `clip_entry["dialogue_track"]`.
6. `reindex_custom_clips` (`L4552`): When `clip_index` changes or Clip #1 unchains (`chain_from_previous: True -> False`), update/invalidate stale clip-index-bound assembled GCS paths (`assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, `dialogue_track_hash`) cleanly so downstream publish re-assembles to the new `clip_<new_tok>_*` paths without stale collisions.

### 6.4 Hermetic Bundle Packaging Lockstep (`182 -> 183` Entries)
Adding `platodoom/dialogue_assembler.py` requires lockstep registration across:
- `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, insert `"platodoom/dialogue_assembler.py"` in alphabetical position between `platodoom/config.py` and `platodoom/discovery.py`)
- `bin/platodoom.mjs` (`const RUNTIME_BUNDLE_MANIFEST = [...]`, identical position & order — verified by 12+ test files!)
- Note: `package.json` already uses `"platodoom/"` glob (zero edit needed).
- **8 Existing Tests Hardcoding `len(RUNTIME_BUNDLE_MANIFEST) == 182`** (must be bumped `182 -> 183` to keep full regression suite green):
  1. `tests/test_fs015_local_control_plane.py:130`
  2. `tests/test_fs026_part1_afk_foundation.py:1432`
  3. `tests/test_fs026_part2_afk_factory_e2e.py:704`
  4. `tests/test_fs032_part1_manual_colab_launch.py:440`
  5. `tests/test_fs032_part2_engine_native_sizing.py:310`
  6. `tests/test_fs037_part1_image_studio_engine.py:1562`
  7. `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1595`
  8. `tests/test_fs041_part2_colab_voice_notebook.py:2117`

### 6.5 Upstream Callers & Subtle Traps to Account For
- **Upstream Callers (Zero Breaking Changes — All Optional Kwargs / Backward-Compatible):**
  - `platodoom/films.py` (`L25319`, `L25687`, `L25796`, `L25815`) — Part 3 will wire `dialogue_track` into these routes and add `POST /api/channels/<cid>/dialogue/assemble` delegating directly to `platodoom.dialogue_assembler.assemble_clip_dialogue_track`.
  - `platodoom/batch_queue.py` (`L1021`, `L1402`) — calls `store.publish_episode_manifest`; automatically inherits `dialogue_track` validation + auto-assembly + GCS asset checks.
  - `platodoom/films_colab.py` (`L1348`, `L1373`) — calls `store.publish_episode_manifest` and `store.validate_episode_assets_on_gcs`; note `_align_manifest_for_target_profile` (`L1220`) currently injects `r34l1sm` into `summary:` if `use_realism=True` — Part 4 handles Colab Realism LoRA bypass independently.
  - `platodoom/gemini_compiler.py` (`L807`, `L917`, `L928`) — never supplies `dialogue_track`; remains 100% unaffected.
- **Subtle Traps Flagged for Architecture Planner:**
  1. **Punctuation Normalization vs. Verbatim Gate (`platodoom/channels.py:3471`):** `format_ref2va_prompt._normalize_valid_dialogue_block` appends `.` to any `<d>[Language] body</d>` lacking terminal `.!?…`. The §5 #4 post-compile verbatim checker MUST compare canonicalized spoken text (e.g. matching exact `spoken_text` or `spoken_text + "."` when input omitted terminal punctuation) so valid lines like `"Watch out"` don't false-fail.
  2. **EC-09 Mutual Exclusion Precedence:** Both compilers (`compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`, `compile_verbatim_episode`) AND `validate_episode_manifest` must guarantee `voice_references == []` on any `voice_studio_locked` clip (zero `<Audio N>`, zero `+ audio reference`). Verify whether passing non-empty `voice_references` alongside a locked `dialogue_track` into `validate_episode_manifest` should strip to `[]` (per §4.3 #1 *"MUST emit `voice_references: []`"* / EC-09 *"omitted/blocked"*) while ALWAYS rejecting any `<Audio N>` in the prompt via `INVALID_AUDIO_SLOT`.
  3. **Character Reference Matching (`refs/people/<file>`):** Match `line["character_ref"]` against attached visual references using canonical `object_path` (plus normalized `id` / `gcs_uri` fallback via `_extract_canonical_ref_coords`), requiring `kind == "person"` AND `frame_role == "reference"` (`subject_slot is not None`), so removing a character OR converting it into a pinned keyframe triggers `DIALOGUE_SPEAKER_NOT_IN_CLIP` (EC-08).
  4. **Overlapping Lines & Speaker Tagging (EC-07):** Sort lines stably by `(start_offset_sec, original_index)`, assign `"S1"`, `"S2"` by first chronological appearance per speaker identity, detect overlap intervals (`line[k].start_offset_sec < max_prev_end`), and annotate overlapping turns with compound `(Sx,Sy)` instructions while verifying all lines' `<d>` blocks appear in chronological order.
  5. **Test Harness Reuse:** `tests/test_fs041_part1_voice_studio_contracts_and_store.py` already provides `_LoopbackGCSState` (full linearizable loopback GCS server supporting `HEAD`, `GET`, `PUT`, `custom_metadata`, `generation`) and `_make_wav_bytes` (pure-stdlib PCM WAV generator) — ideal for testing real local `ffmpeg` execution + real `FilmsGCSStore` roundtrips in `tests/test_fs043_part2_dialogue_assembler_and_compiler.py` with zero mocks of FFmpeg!

