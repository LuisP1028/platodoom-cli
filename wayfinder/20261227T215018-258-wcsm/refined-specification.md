# Refined Specification (Auto-Bridged Stage 1 for FS-043 Part 3 Run `20261227T215018-258-wcsm`)

## Active FS-043 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3, Scoped Playwright on Stage 3 Only)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T215018-258-wcsm/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261227T215018-258-wcsm/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 3 pytest API/UI suites & live Playwright verification).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261227T215018-258-wcsm` for human review and merge before running `scan-plan-implement-fs043-part4.mts`.

## FS-043 PART 3 OF 4 Governance, Studio API & Dialogue Bridge UI Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero console errors in headless Playwright; never silently swallow API failures or discard synthesized audio.
- **STRICT PART 3 SCOPE ONLY (`platodoom/films.py` + Part 3 pytest & Playwright verification suites):**
  - **IN SCOPE:**
    1. **New & Updated Studio HTTP API Routes (`platodoom/films.py` — §7.1, §3.1–§3.2):**
       - `GET /api/voice-studio/dialogue-takes` (query params `voice_id`, `character_ref`, `q`, `limit`) returning enriched take records with `preview_url` & `download_url`.
       - `POST /api/voice-studio/jobs` supporting `voice_transcribe`, non-destructive `clip_fit` (default `target_clip_duration_sec = None`), and `HTTP 400` `TRANSCRIPT_DURATION_MISMATCH` pass-through.
       - `POST /api/channels/<channel_id>/dialogue/assemble` validating speaker presence + clip duration, invoking Part 2's FFmpeg assembler + GCS upload, and returning `{ok, dialogue_track, preview_url, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash}` (or structured `HTTP 400` `DIALOGUE_EXCEEDS_CLIP_WINDOW` / `DIALOGUE_SPEAKER_NOT_IN_CLIP` / `DIALOGUE_AUDIO_MISSING` with exact recommended frame tier).
       - Voice metadata `PATCH` / lock endpoints supporting optional `trim_start_sec`/`trim_end_sec` and atomic one-to-one `default_character_ref` reassignment.
       - Episode compile, save, direct launch, and FIFO batch enqueue endpoints persisting `dialogue_track` and auto-assembling/verifying dirty `dialogue_track` clips before writing `episode.json` (failing fast on overflow or missing takes).
    2. **Voice Studio UI Upgrades (`platodoom/films.py` — §2.1–§2.2, §3.2, §7.2, EC-01..EC-04, EC-16):**
       - Default Synthesize mode to **`VoxCPM2 Controllable`** (`controllable_clone`, zero transcript required) and default Target Clip Window to **`None (No clip gate)`** (expanding dropdown with FS-042 `51m` continuation options; displaying non-blocking `Overflow +X.XXs` warning badge while keeping WAV playable).
       - Visually separate **Quick Voice Clone (1 clip, 3–30s; 5–12s recommended + optional trim on lock)** from **Optional Own-Voice LoRA Fine-Tuning (multiple 3–30s clips, 1–10 min)** — removing misleading sequential `1.`/`2.` numbering.
       - Auto-fill `ref_text` from `voice_cleanup` output `detected_transcript` (clearly labeled editable auto-transcript; surface `ASR_EMPTY_TRANSCRIPT`/`ASR_UNAVAILABLE` warning visibly), add live speaking-rate check beneath `ref_text` in Ultimate/Qwen3 ICL modes, and add 1-click **`Auto-Transcribe`** button on every Voice Library card & Edit modal.
       - On completed `voice_synthesize` Audition Deck takes: present **`Send to Episode Clip`** as primary button alongside `Download WAV` and clearly labeled secondary `Save Take as New Voice Ref`.
    3. **Episode Studio `{Custom Clip Builder}` Character↔Voice & Clip Dialogue Track UI (`platodoom/films.py` — §3.1, §7.2, EC-05..EC-09, EC-13, EC-16):**
       - On every attached character chip (`kind == 'person'`): display linked voice badge (`Voice: ...` or `No voice linked`) with inline quick-assign dropdown saving directly to `voice_meta.json` (plus clear non-blocking notice if `>15s` voice is used in legacy non-dialogue-locked `<Audio>` mode instead of silently skipping).
       - Inside every clip card: add collapsible **`Dialogue Track (Voice Studio)`** editor with `+ Add Line` (Speaker dropdown of attached clip characters + `Off-screen Narrator`, auto-bound overridable Voice), **Pick Existing Take** browser with inline playback, **Generate Line Inline** (submits to live Voice Studio Colab worker and auto-attaches on completion, or clearly shows offline state + Colab launch shortcut while keeping existing GCS takes usable 100% offline), editable `start_offset_sec`/reorder/delete/`gain_db`, color-coded **Visual Timeline Fit Bar** with 1-click **`Resize Clip to Fit`** (snapping to smallest fitting standalone or `51m` chained frame tier), **`Assemble & Preview Clip Dialogue`** player, and **`Audio-Guided Dialogue Lock Active`** badge (showing legacy `<Audio>` timbre slot is bypassed).
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/voice_studio.py`, `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, ANY `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{1,2,4}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all `platodoom/films.py` edits, pytest suites, `node --check` JS verification, and live Playwright headless browser E2E checks.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` covering `node --check` on extracted inline Studio JS, all new/updated HTTP endpoints against live `FilmsLocalServer`, real FFmpeg `/dialogue/assemble` roundtrip, AND live Playwright headless browser verification confirming default `VoxCPM2 Controllable` & `None` clip window, non-numbered Quick Clone vs Optional LoRA sections, Whisper `detected_transcript` prefill & speaking-rate indicator, `Send to Episode Clip`, inline Character↔Voice assignment, adding 2-character dialogue lines, Timeline Fit Bar overflow + 1-click `Resize Clip to Fit`, `Assemble & Preview`, offline inline-generation notice, and zero browser console errors — while keeping `tests/test_fs041_part3_voice_studio_api_and_ui.py` and `tests/test_fs042_part2_custom_clip_builder_ui.py` 100% green.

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
# Codebase & Runtime Dataflow Map — FS-043 Part 3 of 4
**Run ID:** `20261227T215018-258-wcsm`  
**Branch:** `agent/codebase-mapper-20261227T215018-258-wcsm`  
**Specification:** [functional_specification_043.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T215018-258-wcsm/functional_specification_043.md) (`§2.1–§2.2 [UI]`, `§3.1–§3.2 [API/UI]`, `§7.1–§7.2`, `EC-01..EC-09`, `EC-13`, `EC-16`)  
**Authoritative Glossary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T215018-258-wcsm/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Current Project Shape, Scope Boundaries & Entry Points

### 1.1 Partition Context & Hard File Boundaries
FS-043 is split into 4 sequential parts. **Part 1** (`bb87f96`) and **Part 2** (`edc064e`) are already merged on `main` and present in this worktree. **Part 3** owns the local `platodoom films` Studio HTTP API & UI bridge + live Playwright E2E verification. **Part 4** (Colab Episode/Batch notebooks) is strictly deferred.

| Zone | Files | Part 3 Ownership |
|---|---|---|
| **Primary Part 3 Edit Targets** | `platodoom/films.py` (28,263 lines — local loopback HTTP server `FilmsLocalServer`, embedded Studio HTML/CSS/single `<script>` UI), `platodoom/films_colab.py` (minimal targeted fix in `_align_manifest_for_target_profile` & `stage_episode_colab_notebook` to stop injecting `r34l1sm` / `+ audio reference` on `voice_studio_locked` clips), new `tests/test_fs043_part3_*.py` | **IN SCOPE** |
| **Merged Part 1 & Part 2 Domain Modules (Reuse Only — Do NOT Re-Architect)** | `platodoom/voice_studio.py` (5,740 lines), `platodoom/dialogue_assembler.py` (1,274 lines), `platodoom/channels.py` (13,115 lines), `platodoom/episode_compiler.py` (5,854 lines), `platodoom/batch_queue.py` (2,597 lines) | **READ / REUSE ONLY** |
| **Strictly Forbidden / Out of Scope** | `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle` | **DO NOT TOUCH** |

### 1.2 Active Entry Points & Runtime Environment
- **Local Studio Server:** `platodoom/films.py::FilmsLocalServer` (`L23326-L27610`), launched via `platodoom films` (`bin/platodoom.mjs` -> `platodoom/cli.py` -> `platodoom/films.py::run_films_cli`).
  - Serves single-page Studio HTML via `_render_studio_html(csrf_token, port)` (`platodoom/films.py`, embedded HTML `L5950-L8195`, embedded single `<script>` `L8195-L22760`).
  - Loopback security: `Host` allowlist (`127.0.0.1`/`localhost`), `Origin` check, `HttpOnly` session cookie (`_has_valid_session_cookie`), and `X-Platodoom-CSRF` header check (`_has_valid_csrf`) on all mutating `/api/*` requests.
- **Verified Local Verification Tooling (Empirical Check):**
  - Default `python3`: `/opt/homebrew/bin/python3` (**no `playwright` installed**).
  - Playwright-enabled Python: **`/opt/anaconda3/bin/python3`** (`playwright` verified at `/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`). Downstream verification MUST run Playwright E2E tests with `/opt/anaconda3/bin/python3` so `Test*PlaywrightE2E` executes live against Chromium instead of being skipped!
  - Node.js JS syntax/parity checker: `/opt/homebrew/bin/node` (`v24.9.0`, used for `node --check` and Node-vs-Python parity harnesses).
  - Local audio mastering tools: `/opt/homebrew/bin/ffmpeg` and `/opt/homebrew/bin/ffprobe` (used by `platodoom/dialogue_assembler.py` and `platodoom/voice_studio.py::trim_wav_bytes_excerpt`).

---

## 2. End-to-End Runtime Dataflow & Storage (`{GCS Single Source of Truth}`)

### 2.1 `{GCS Single Source of Truth}` Object Layout
All persisted Studio state lives under `gs://<bucket>/`:
- **Voice Studio Control Plane & Takes:**
  - `voice_studio/session/active.json` (Colab worker heartbeat: `state`, `gpu_name`, `gpu_vram_gib`, `gpu_tier`, `active_engine`, `active_job_id`, `details.allow_lora`; stale after `45.0s`)
  - `voice_studio/session/control.json` (shutdown request)
  - `voice_studio/uploads/<upload_id>_<filename>` (raw uploaded recordings)
  - `voice_studio/inbox/<job_id>.json` (FIFO job pointer)
  - `voice_studio/jobs/<job_id>/job.json` (authoritative job record: `job_type`, `engine`, `synthesis_mode`, `voice_id`, `target_clip_duration_sec`, `target_num_frames`, `params`, `outputs[]` with `duration_sec`, `sample_rate`, `clip_fit`, `detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id`, `asr_warning_code`, `asr_warning_message`)
  - `voice_studio/jobs/<job_id>/outputs/take_NN.wav` / `cleaned.wav`
- **Voice Library (`refs/voices/`):**
  - Structured: `refs/voices/<voice_id>/master_ref.wav`, `voice_meta.json` (authoritative `default_character_ref`, `ref_text`, `duration_sec`, `language`, `display_name`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `updated_at`), optional `qwen_prompt_{1b7,0b6}.pt`, `lora/{lora_weights.safetensors,lora_config.json}`.
  - Legacy flat: `refs/voices/<filename>.<ext>` (backward compatible).
- **Character References (`refs/people/`):**
  - `refs/people/<filename>` — linked to voices via `voice_meta.json["default_character_ref"]`.
- **Episode Manifests & Assembled Clip Dialogue Tracks:**
  - `channels/<channel_id>/episodes/<episode_id>/episode.json` (contains `clips[]`, each optionally carrying `dialogue_track` per §4.2)
  - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_master_48k.wav` (`48,000 Hz`, 2 ch, exact `T_aud * 1200` samples, custom GCS metadata: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`, `measured_lufs`, `measured_true_peak_dbfs`)
  - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_guide_32k.wav` (`32,000 Hz`, 2 ch, exact `T_aud * 800` samples, `% 800 == 0`)

### 2.2 Voice Studio Runtime Dataflow
1. **Cleanup & Auto-ASR:** Browser uploads raw recording -> `POST /api/voice-studio/uploads` -> submits `POST /api/voice-studio/jobs` (`voice_cleanup`) -> Colab worker produces `cleaned.wav` + Whisper `detected_transcript` (or explicit `asr_warning_code: ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`) -> UI polls `GET /api/voice-studio/jobs/<job_id>` -> auto-populates `#vocCleanupRefTextInput` -> operator optionally trims (`trim_start_sec`, `trim_end_sec`) and locks via `POST /api/voice-studio/voices/<voice_id>/lock` (or `/jobs/<job_id>/lock-voice`) -> `VoiceStudioGCSStore.lock_voice_from_job(...)`.
2. **On-Demand Repair ASR:** Operator clicks `Auto-Transcribe` on a Voice Library card or Edit Voice modal -> `POST /api/voice-studio/jobs` (`job_type: "voice_transcribe"`, `voice_id`, `apply_to_voice_meta: true`) -> Colab updates `voice_meta.json["ref_text"]` atomically & invalidates stale Qwen3 `.pt` cache -> UI refreshes voices.
3. **Synthesis & Takes Library:** Default mode `VoxCPM2 Controllable` (`controllable_clone`, zero transcript required), default clip window `None` (`null`). When `VoxCPM2 Ultimate` or `Qwen3-TTS 1.7B-Base` ICL is selected, live speaking-rate pill & backend `validate_transcript_duration_sanity` enforce `0.75..5.5 wps` (Latin) / `1.2..11.0 cps` (CJK) on clips `>= 6.0s` (`HTTP 400 TRANSCRIPT_DURATION_MISMATCH`). Completed `voice_synthesize` jobs preserve WAVs regardless of optional target window overflow (`clip_fit.fits == false`, non-blocking badge), appear in Audition Deck with primary **`Send to Episode Clip`** + secondary **`Save Take as New Voice Ref`**, and are queryable via `GET /api/voice-studio/dialogue-takes`.

### 2.3 Episode Studio (`{Custom Clip Builder}`) Dialogue-to-Publish Dataflow
1. **Character ↔ Voice Binding:** `GET /api/channels/<cid>` loads `people[]` and `voices[]`. Attached `person` chips in both the Custom Clip Composer (`#ccSelectedSlotsStrip`) and clip cards (`.ref-pills`) resolve their bound voice via `default_character_ref`, display an inline badge (`Voice: <Name>` / `No voice linked`), and allow inline assignment via `PATCH /api/voice-studio/voices/<voice_id>` (`{default_character_ref, clear_previous_owner: true}`).
2. **Per-Clip Dialogue Timeline Authoring:** Inside each clip card's collapsible `Dialogue Track (Voice Studio)` editor:
   - Operator attaches lines via **Pick Existing Take** (`GET /api/voice-studio/dialogue-takes`, works 100% offline) or **Generate Line Inline** (`GET /api/voice-studio/status` live check -> `POST /api/voice-studio/jobs` -> poll `GET /api/voice-studio/jobs/<job_id>` -> attach take; shows non-crashing offline prompt + launch shortcut when Colab worker is stopped).
   - Lines bind to an attached clip character (`speaker_type: "character"`, `character_ref: "refs/people/..."`) or `Off-screen Narrator` (`speaker_type: "off_screen_narrator"`, `character_ref: null`), with auto-sequenced `start_offset_sec` (`0.25s` first line, `prev.end + 0.30s` subsequent; editable for deliberate overlap), `gain_db` (`-6..+6 dB`), language enum, reorder/delete, and visual Timeline Fit Bar + 1-click **Resize Clip to Fit** across standalone (`124f/243f/362f`) and FS-042 `51m` chained (`102f/153f/204f/255f/306f`) tiers.
3. **Local FFmpeg Assembly & Browser Preview:** `POST /api/channels/<cid>/dialogue/assemble` invokes `platodoom.dialogue_assembler.assemble_clip_dialogue_track(...)` -> writes `master_48k.wav` & `guide_32k.wav` to GCS -> returns canonical `dialogue_track` + `preview_url` (`/api/channels/<cid>/assets/<encoded_master_id>/media?v=<gen>`, streamed via range-capable `_stream_gcs_media_to_handler`).
4. **Prompt Compilation / Re-Roll:**
   - `POST /api/channels/<cid>/clips/compile` passes `dialogue_track` to `compile_single_custom_clip(...)` (Part 2).
   - `POST /api/channels/<cid>/reroll-clip` passes `draft` (and optional `dialogue_track`) to `reroll_single_clip(...)` (Part 2).
   - Both force `dialogue_mode="dialogue_allowed"`, `voice_references=[]`, `[reference generation]` without `+ audio reference`, zero `r34l1sm`, zero negative `"no subtitles"` phrasing, and exact chronological `<d>[Language] ...</d>`.
5. **Publish / Colab Launch / Batch Enqueue:**
   - `POST /api/channels/<cid>/episodes/publish` -> `ChannelGCSStore.publish_episode_manifest(cid, manifest)`
   - `POST /api/channels/<cid>/colab/launch` -> `launch_episode_on_colab` -> `stage_episode_colab_notebook` -> `_align_manifest_for_target_profile` -> `publish_episode_manifest`
   - `POST /api/channels/<cid>/batch/enqueue` & `POST /api/batch/enqueue` -> `_align_manifest_for_target_profile` -> `enqueue_studio_episode_job` -> `publish_episode_manifest`
   - `publish_episode_manifest` (`platodoom/channels.py:12465-12488`) **already** calls `ensure_episode_dialogue_tracks_assembled(...)` for every dirty/unassembled `voice_studio_locked` clip, re-validates with `require_assembled_dialogue=True`, and fails fast before writing `episode.json`!

---

## 3. Existing Merged Modules & Functions to Reuse (Zero Duplication)

### 3.1 `platodoom/voice_studio.py` (Merged Part 1 — Reuse Directly)
- **Constants (`L197-L271`):**
  - `MINIMAX_H3_ALL_CLIP_TIERS` (8 dicts: standalone `5s/124f`, `10s/243f`, `15s/362f`; continuation `4.25s/102f`, `6.375s[6.38s]/153f`, `8.5s/204f`, `10.625s[10.63s]/255f`, `12.75s/306f`, each with `mode`, `duration_sec`, `num_frames`, `max_audio_sec`, `label`, `aliases_sec`)
  - `LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC = 15.0`
  - `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0`, `TRANSCRIPT_LATIN_MIN_WPS = 0.75`, `TRANSCRIPT_LATIN_MAX_WPS = 5.5`, `TRANSCRIPT_CJK_MIN_CPS = 1.2`, `TRANSCRIPT_CJK_MAX_CPS = 11.0`
  - `VALID_VOICE_JOB_TYPES` (includes `"voice_transcribe"`), `LIVE_VOICE_SESSION_STATES` (includes `"transcribing"`)
- **Pure Validators & Evaluators:**
  - `evaluate_transcript_duration_sanity(transcript: str, reference_duration_sec: Optional[float]) -> Dict[str, Any]` (`L889-L1011`): returns `{ok, enforced, code, direction, reference_duration_sec, script_class, unit, count, rate, min_rate, max_rate, message}`.
  - `validate_transcript_duration_sanity(transcript, reference_duration_sec)` (`L1014-L1027`): raises `FilmsValidationError("TRANSCRIPT_DURATION_MISMATCH", ..., status_code=400, details=res)`.
  - `validate_voice_transcribe_request(payload)` (`L2700-L2763`): validates `voice_id` / `source_gcs_path`, `apply_to_voice_meta`, `language`.
  - `validate_voice_studio_job_request(payload)` (`L2851-L3076`): unified validator already supporting `voice_transcribe`, all 8 clip tiers (defaulting to `None, None`), and `TRANSCRIPT_DURATION_MISMATCH`.
  - `evaluate_clip_duration_compatibility(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None) -> Dict[str, Any]` (`L3432-L3566`): **non-throwing** evaluator returning `{ok, gated, fits, audio_duration_sec, target_clip_duration_sec, target_num_frames, target_tier_mode, target_tier_label, max_allowed_sec, safety_margin_sec, excess_sec, headroom_sec, recommended_clip_duration_sec, recommended_num_frames, recommended_tier_label, warning_code, message}`.
  - `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (`L3569-L3641`): strict throwing gate (keep wired to `/api/voice-studio/check-clip-duration` for FS-041 Part 3 test compatibility).
  - `resolve_default_voice_for_character(voices, character_ref)` (`L3644-L3697`): resolves single winning default voice + conflict metadata.
- **`VoiceStudioGCSStore` Methods:**
  - `create_job(payload)` (`L4401-L4671`): already supports `voice_transcribe`, hydrates `voice_meta.json` `duration_sec` unconditionally (BUG-03), and enforces `TRANSCRIPT_DURATION_MISMATCH` for both structured and flat voices.
  - `list_dialogue_takes(*, voice_id=None, character_ref=None, q=None, limit=50)` (`L4809-L4971`): single `list_voices()` + `list_jobs()` pass (zero `head_object()` fan-out), returns `{ok, takes, count, total_matched, limit}` with all §3.2 fields (`take_id`, `job_id`, `take_index`, `gcs_object_path`, `preview_url`, `download_url`, `voice_id`, `voice_display_name`, `default_character_ref`, `engine`, `synthesis_mode`, `spoken_text`, `language`, `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `clip_fit`, `created_at`).
  - `lock_voice_from_job(job_id, *, voice_id, display_name, output_index=0, ref_text=None, language=None, default_character_ref=None, raw_upload_gcs_path=None, overwrite=False, trim_start_sec=None, trim_end_sec=None, clear_previous_owner=False, ffmpeg_bin=None)` (`L5119-L5392`).
  - `list_voices()` (`L5509-L5544`): attaches `exceeds_legacy_h3_voice_ref_cap` and `valid_for_voice_studio_dialogue`.
  - `update_voice_meta(voice_id, updates, *, clear_previous_owner=None)` (`L5563-L5651`): OCC CAS update popping `clear_previous_owner` from `updates`, invalidating stale Qwen3 `.pt` cache on `ref_text` edits, and returning `cleared_previous_owner_voice_ids`, `ref_text_changed`, `invalidated_qwen_prompt_paths`.

### 3.2 `platodoom/dialogue_assembler.py` (Merged Part 2 — Reuse Directly)
- `assemble_clip_dialogue_track(gcs_store, *, channel_id, episode_id, clip_index, visual_references, lines, target_frame_count=None, num_frames=None, chain_from_previous=False, continuation=None, audio_policy="studio_dialogue_only", force_reassemble=False, gcs_output_prefix=None, ffmpeg_bin=None, ffprobe_bin=None) -> Dict[str, Any]` (`L826-L1217`):
  - Returns `{ok, dialogue_track, cache_hit, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash, master_meta, guide_meta, measured_lufs, measured_true_peak_dbfs, assembly_ms}`.
  - Raises `FilmsValidationError` (`HTTP 400`) for `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_AUDIO_MISSING`, `DIALOGUE_DURATION_MISMATCH`, `DIALOGUE_EXCEEDS_CLIP_WINDOW` (including exact overflow & recommended frame tier in `details`).
- `ensure_episode_dialogue_tracks_assembled(gcs_store, manifest, *, gcs_output_prefix=None, ffmpeg_bin=None, ffprobe_bin=None) -> Dict[str, Any]` (`L1220-L1274`).

### 3.3 `platodoom/channels.py` & `platodoom/episode_compiler.py` (Merged Part 2 — Reuse Directly)
- `platodoom/channels.py`:
  - `is_dialogue_track_locked(dialogue_track) -> bool` (`L2721-L2726`)
  - `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)` (`L2729-L2785`)
  - `recommend_fitting_frame_tier(required_end_sec, *, chain_from_previous=False)` (`L2788-L2821`)
  - `validate_dialogue_track(...)` (`L3185-L3810`)
  - `validate_ref2va_prompt(..., dialogue_track=None)` (`L5416-L5969`): **strictly rejects `r34l1sm` (`FORBIDDEN_PROFILE_COMBO`, `L5894-L5900`), `<Audio N>` (`INVALID_AUDIO_SLOT`), negative subtitle phrasing (`FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING`), and paraphrased/dropped `<d>` lines on `voice_studio_locked` clips!**
  - `ChannelGCSStore.publish_episode_manifest(channel_id, manifest, *, gcs_output_prefix=None)` (`L12434-L12518`): **already auto-assembles dirty `dialogue_track` clips** via `ensure_episode_dialogue_tracks_assembled` and validates with `require_assembled_dialogue=True`.
  - `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` (`L12317-L12432`): already verifies assembled `master_48k.wav` and `guide_32k.wav` exist in GCS for locked clips (`L12376`).
- `platodoom/episode_compiler.py`:
  - `compile_single_custom_clip(..., dialogue_track=None, ...)` (`L5288-L5854`): already validates `dialogue_track`, enforces `voice_references=[]` & `dialogue_mode="dialogue_allowed"`, formats verbatim `<d>` lines without `r34l1sm` or `<Audio N>`, and checks prompt integrity.
  - `compile_episode_prompts(request, ...)` (`L4034-L4344`) & `reroll_single_clip(request, ...)` (`L4347-L5059`): already support `dialogue_track` / `clip_dialogue_tracks`.

### 3.4 Existing Media Streaming & Server Utilities in `platodoom/films.py`
- `GET /api/channels/<cid>/assets/<encoded_id>/media` (`L25505-L25517`) & `GET /api/files/<encoded_id>/media` (`L24887-L24897`) -> `owner._stream_gcs_media_to_handler(...)` (`L23908-L23968`): already supports HTTP `GET`/`HEAD` + `Range`/`If-Range` (`206 Partial Content` / `416`) for ANY GCS object encoded via `platodoom.gcs_storage.encode_object_id(gcs_object_path)` — reuse directly for `preview_url` returned by `POST /api/channels/<cid>/dialogue/assemble` (`master_48k.wav` under `channels/<cid>/episodes/<ep_id>/dialogue/`), keeping `/api/voice-studio/media` strictly scoped to `voice_studio/` & `refs/voices/` (preserving HTTP 403 security invariant!).

---

## 4. Required Code Edits, Additions, Callers & Regression Hazards

### 4.1 Backend HTTP API & Server Fixes (`platodoom/films.py` + `platodoom/films_colab.py`)

| # | File & Location | Required Change | Upstream Callers / Downstream Consumers |
|---|---|---|---|
| **B-01** | `platodoom/films.py` (`~L27454`, Voice Studio routes) | **Add `GET /api/voice-studio/dialogue-takes`:** Parse `voice_id`, `character_ref`, `q`, `limit` (`1..200`, default `50`). When GCS unconfigured return `{ok: True, configured: False, takes: [], count: 0, total_matched: 0, limit}`. Otherwise call `owner._get_voice_studio_store().list_dialogue_takes(...)`. | Voice Studio Audition Deck / Episode Studio `{Custom Clip Builder}` "Pick Existing Take" modal/drawer (§3.2, §7.1 #1, EC-13). |
| **B-02** | `platodoom/films.py` (`L23166`, `L23185-L23254`, `L27113-L27150`) | **Harden Voice Studio status, job enrichment & `/validate`:** (a) Add `"transcribing"` to `is_busy` in `_normalize_voice_studio_gpu_status`; export `minimax_all_clip_tiers` (all 8 tiers from `MINIMAX_H3_ALL_CLIP_TIERS`), `transcript_sanity` thresholds, and `legacy_h3_max_voice_ref_sec: 15.0` inside `contracts` (keep `minimax_clip_tiers` intact for FS-041 tests). (b) Update `_enrich_voice_studio_job` to use non-throwing `evaluate_clip_duration_compatibility(...)` (preserving worker `out["clip_fit"]` when present and populating both `clip_fit` and `clip_duration_check` without throwing on overflow — EC-04). (c) In `POST /api/voice-studio/validate`, if `voice_id` is supplied and `reference_duration_sec`/`prompt_duration_sec` are omitted while GCS is configured, hydrate `duration_sec` from `voice_meta.json` so `/validate` catches `TRANSCRIPT_DURATION_MISMATCH` identically to `POST /api/voice-studio/jobs` (EC-01, EC-02); keep `POST /api/voice-studio/check-clip-duration` strict 400 contract intact! | Voice Studio UI polling (`loadVoiceStudioStatus`, `loadVoiceStudioJobs`, `pollActiveVoiceStudioJob`), live speaking-rate validation, FS-041 Part 3 tests. |
| **B-03** | `platodoom/films.py` (`L24105-L24161`, `_lock_voice_from_job_enriched`) | **Forward optional trim & one-to-one owner params:** Parse/validate optional `trim_start_sec`, `trim_end_sec` (numbers or `None`), and `clear_previous_owner` (bool, default `False`) and pass them to `store.lock_voice_from_job(...)`. (Note: `PATCH /api/voice-studio/voices/<voice_id>` at `L27504` already passes `body` including `clear_previous_owner` into `store.update_voice_meta(key, body)`!) | `POST /api/voice-studio/jobs/<job_id>/lock-voice`, `POST /api/voice-studio/voices/<voice_id>/lock`, Lock Voice UI modal & Quick Clone lock flow (§2.1 #3, §3.1). |
| **B-04** | `platodoom/films.py` (inside `ch_route_m` `L24931-L26188`) | **Add `POST /api/channels/<channel_id>/dialogue/assemble`:** Reject Character Swap (`CHANNEL_KIND_MISMATCH`). Parse `episode_id`, `clip_index` (`_parse_strict_clip_index`), `visual_references` (or `references`), `lines`, `target_frame_count`, `num_frames`, `chain_from_previous`, `continuation`, `audio_policy`, `force_reassemble`, `gcs_output_prefix`. Call `assemble_clip_dialogue_track(owner._get_gcs_store(), channel_id=cid, ...)`. Attach `preview_url` (`/api/channels/{cid}/assets/{encode_object_id(master_path)}/media?v={master_gen}`), `download_url`, and `guide_preview_url`. Return HTTP 200 payload per §7.1 #3, or propagate structured HTTP 400 (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_AUDIO_MISSING`, `DIALOGUE_DURATION_MISMATCH`) with recommended frame tier `details`. | Episode Studio `{Custom Clip Builder}` "Assemble & Preview Clip Dialogue" button (§4.3, §7.1 #3, EC-05..EC-09). |
| **B-05** | `platodoom/films.py` (`L25352-L25403`, `POST /api/channels/<cid>/clips/compile`) | **Forward `dialogue_track` into `compile_single_custom_clip`:** Pass `dialogue_track=body.get("dialogue_track")` (and `voice_references=[]` if `is_dialogue_track_locked(body.get("dialogue_track"))`). | Episode Studio `compileAndAddCustomClip()` (§5, §7.1 #4, EC-09). |
| **B-06** | `platodoom/films.py` (`L24956-L24964`, `GET /api/channels/<cid>`) | **Enrich channel `voices[]` with EC-16 metadata:** Ensure every voice item returned by `GET /api/channels/<cid>` includes `exceeds_legacy_h3_voice_ref_cap` (`duration_sec > 15.0`), `valid_for_voice_studio_dialogue: True`, and `preview_url`/`download_url` via `_enrich_voice_studio_voice`, without modifying `platodoom/channels.py`. | Episode Studio `loadKnightcoreChannel()`, character voice badges, legacy `<Audio>` picker warnings (EC-16). |
| **B-07** | `platodoom/films_colab.py` (`L1211-L1265`, `_align_manifest_for_target_profile` & `L1358-L1375`, `stage_episode_colab_notebook`) | **CRITICAL ROOT-CAUSE FIX — Stop injecting `r34l1sm` / `+ audio reference` on dialogue-locked clips!** Currently, launching (`POST /api/channels/<cid>/colab/launch`) or batch-enqueuing (`POST /api/channels/<cid>/batch/enqueue`, `POST /api/batch/enqueue`) under default `realism_30step` (`use_realism_lora=True`) injects `r34l1sm` into EVERY clip, causing `publish_episode_manifest -> validate_ref2va_prompt` (`channels.py:5894`) to crash with `HTTP 400 FORBIDDEN_PROFILE_COMBO`! Fix `_align_manifest_for_target_profile` to check `clip_locked = is_dialogue_track_locked(clip.get("dialogue_track"))`; when locked, set `clip_use_realism = False` (strip `r34l1sm`), `has_voices = False`, and `clip["voice_references"] = []`. Also in `stage_episode_colab_notebook` (`publish_first=False` path `L1358-L1375`), if `loaded_ep` contains any locked `dialogue_track` clip that is dirty/unassembled, assemble & re-publish or fail fast via `validate_episode_manifest(..., require_assembled_dialogue=True)` before staging! | `POST /api/channels/<cid>/colab/launch`, `POST /api/channels/<cid>/batch/enqueue`, `POST /api/batch/enqueue`, `launch_episode_on_colab` (§7.1 #4, EC-09, EC-15). |
| **B-08** | `platodoom/films.py` (`L25781-L25797`, `POST /api/channels/<cid>/reroll-clip`) | **Minor hygiene guard:** Skip auto-injecting fallback `voices` list when `is_dialogue_track_locked(target_clip_obj.get("dialogue_track"))` (defense-in-depth alongside `reroll_single_clip`'s existing `dialogue_track` handling). | `rerollKcClip()` in Episode Studio. |

### 4.2 Voice Studio UI Hardening Edits (`platodoom/films.py` HTML `L7535-L8195`, CSS `L5970-L6110`, JS `L20940-L22760`)
1. **Default Cloning Mode = `VoxCPM2 Controllable` (§2.1 #1):**
   - Switch default `.active` button in `#vocPanelSynthesize` (`L7711-L7713`) from `vocSynthModeUltimateBtn` to `vocSynthModeControllableBtn`, and default `vocState.synthMode` (`L20969`) from `"ultimate_clone"` to `"controllable_clone"`.
   - Preserve exact DOM IDs (`vocSynthModeUltimateBtn`, `vocSynthModeControllableBtn`, `vocSynthModeQwenBaseBtn`).
   - Show clear mode copy: Controllable = audio-only (no transcript required); Ultimate / Qwen3-TTS 1.7B-Base ICL = requires exact word-for-word transcript (`0.0s` to end).
2. **Default Clip Window = `None (No clip gate)` + All 8 Tiers + Non-Destructive Fit UI (§2.1 #2, EC-04):**
   - Set `<option value="" selected>None (No clip gate)</option>` on `#vocSynthClipTierSelect` (`L7764-L7769`) and add `<optgroup label="Standalone">` (`5s/124f`, `10s/243f`, `15s/362f`) + `<optgroup label="Chained Continuation (FS-042 51m)">` (`4.25s/102f`, `6.38s/153f`, `8.50s/204f`, `10.63s/255f`, `12.75s/306f`).
   - Update `VOC_CLIP_LIMITS` (`L20952`), `renderVocClipFitPreview` (`L21520`), `submitVocSynthJob` (`L22284`, sending `target_clip_duration_sec` / `target_num_frames` only when non-empty), and take badges in `renderVocJobsList` (`L21765-L21779`) to read `out.clip_fit || out.clip_duration_check` and show non-blocking `Overflow +X.XXs · Recommend <tier>` while keeping WAV audio fully playable.
3. **Clear Workflow Separation in `#vocPanelCleanLora` + Optional Lock Trim (§2.1 #3):**
   - Remove sequential `1.` / `2.` headings (`L7785`, `L7807`) and split `#vocPanelCleanLora` into two distinct visual cards/sections: **Quick Voice Clone (1 clip, 3–30s; 5–12s recommended — no LoRA needed)** and **Optional Own-Voice LoRA Fine-Tuning (multiple 3–30s clips >= 60s, recommended 5–10 min)** (preserve all existing DOM IDs: `vocCleanupUploadZone`, `vocCleanupRunBtn`, `vocCleanupResultWrap`, `vocCleanupRefTextInput`, `vocCleanupLockBtn`, `vocLoraT4GuardBanner`, `vocLoraClipUploadZone`, `vocLoraDurationMeter`, `vocLoraSubmitBtn`).
   - Add optional **Trim Excerpt** inputs (`trim_start_sec`, `trim_end_sec`, `3.0–30.0s`, highlighting `5–12s` optimal) in `#vocCleanupResultWrap` and/or `#vocLockModal` and send them in `submitVocLockVoice()` (`L22449`) alongside `clear_previous_owner`.
4. **Auto-ASR Pre-Population, Live Speaking-Rate Pill & 1-Click Auto-Transcribe (§2.2, EC-01..EC-03, EC-16):**
   - Add deterministic JS helper `evaluateTranscriptSanityJS(text, durationSec)` mirroring Part 1's `evaluate_transcript_duration_sanity` (`>= 6.0s`: Latin `0.75–5.5 wps`, CJK `1.2–11.0 cps`) and render a live status pill under `#vocSynthRefTextInput`, `#vocCleanupRefTextInput`, `#vocLockRefTextInput`, and `#vocEditRefTextInput`.
   - In `renderVocCleanLoraPanel` (`L21576`) & `pollActiveVoiceStudioJob` (`L21955`): when a `voice_cleanup` job completes, auto-populate `#vocCleanupRefTextInput` once per `job_id` from `out0.detected_transcript` (clearing stale text if empty!), display `Auto-transcribed (Whisper)` chip, and display explicit non-silent warning banner if `out0.asr_warning_code` (`ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`) is present (EC-03).
   - Add `transcribing` state label in `formatVocSessionLabel` (`L21107`).
   - Add 1-click **"Auto-Transcribe"** button on every structured voice card in `renderVocVoicesList` (`L21825`) AND inside `#vocEditVoiceModal` (`L8142`), submitting `POST /api/voice-studio/jobs` with `{job_type: "voice_transcribe", voice_id, apply_to_voice_meta: true}`, polling completion, refreshing voices, and syncing `#vocEditRefTextInput`!
   - Render non-blocking EC-16 badge on `>15.0s` voices in `renderVocVoicesList` (`>15s · Voice Studio / Dialogue Lock OK; exceeds legacy 15s <Audio> cap`).
   - Render `voice_transcribe` job cards cleanly in `renderVocJobsList` (showing `detected_transcript`, `detected_language`, `detected_word_count`, or `asr_warning_code`).
5. **Audition Deck Take Actions (`renderVocJobsList` `L21782-L21796`, §3.2, §7.2 #1):**
   - For completed `voice_synthesize` jobs: primary button **`Send to Episode Clip`** (opens compact picker modal listing active Episode Studio draft clips & character slots + `Off-screen Narrator`, attaches take directly into that clip's `dialogue_track`, switches/scrolls to Episode Studio or offers to create/open Custom Clip Builder if no clips exist yet), secondary **`Download WAV`**, and secondary **`Save Take as New Voice Ref`** (opens `#vocLockModal`).
   - For `voice_design` & `voice_cleanup` jobs: preserve **`Lock Voice to Character`** + **`Download WAV`**.

### 4.3 Episode Studio `{Custom Clip Builder}` UI Edits (`platodoom/films.py` HTML `L6825-L7020`, JS `L10530-L17300`)
1. **Inline Character ↔ Voice Badge & Quick-Assign Picker (§3.1, §7.2 #2, EC-16):**
   - Add `resolveDefaultVoiceForCharacterJS(characterRef)` (deterministically matching most recently updated voice in `kcState.voices` where `default_character_ref === characterRef`).
   - On every attached `person` chip in `#ccSelectedSlotsStrip` (`renderCustomClipComposer`, `L11270-L11400`) and every clip card `.ref-pills` (`renderKcDraft`, `L15155-L15295`), render an interactive voice badge (`Voice: <DisplayName>` or `No voice linked`) that opens an inline dropdown of all structured `refs/voices/` voices + `Unlink`. Selecting a voice calls `PATCH /api/voice-studio/voices/<voice_id>` with `{default_character_ref: charRef, clear_previous_owner: true}` (or `null` when unlinking), updates `kcState.voices` & `vocState.voices`, and re-renders badges immediately.
   - In `renderCustomClipComposer()` Voices picker (`L11460-L11567`) and `renderKcVoices()` (`L12870-L12960`): for any voice with `duration_sec > 15.0`, show clear EC-16 tooltip/badge explaining it works for Voice Studio & Audio-Guided Dialogue Lock of any length while legacy `<Audio 1..3>` mode is capped at `<= 15.0s`, and avoid silently dropping it without explanation.
2. **Per-Clip Collapsible `Dialogue Track (Voice Studio)` Editor (`renderKcDraft`, `L14980-L15650` — §4.1–§4.3, §7.2 #2, EC-05..EC-09, EC-13):**
   - Add exact §4.1 timeline math constants in JS (`KC_DIALOGUE_TIMELINE_BY_FRAMES` for standalone `124/243/362` and chained `102/153/204/255/306`, `T_aud`, `clip_duration_sec = T_aud / 40.0`, `max_spoken_end_sec = clip_duration_sec - 0.15`) + `recommendFittingFrameTierJS(requiredEndSec, isChained)` mirroring `platodoom/channels.py::recommend_fitting_frame_tier`.
   - Render a collapsible `<details>` (or expandable section) `"Dialogue Track (Voice Studio)"` on every clip card in `renderKcDraft()`, containing:
     - **`Audio-Guided Dialogue Lock Active` badge** when `dialogue_track.mode === "voice_studio_locked"` (`lines.length > 0`).
     - **"+ Add Line"** bar: Speaker select (all attached `person` refs `<Subject N>` + `Off-screen Narrator`), auto-bound/overridable Voice select, **`Pick Existing Take`** button (opens searchable modal backed by `GET /api/voice-studio/dialogue-takes` with inline `<audio>` preview — works 100% offline, EC-13), and **`Generate Line Inline`** drawer/controls (dialogue text, language from official 11-language MiniMax-H3 enum, optional Controllable mood cue; checks `GET /api/voice-studio/status` first -> if offline shows non-crashing offline status + 1-click Boot/Open Voice Studio shortcut [EC-13]; if live submits `POST /api/voice-studio/jobs`, polls to completion, and auto-attaches take to `clip.dialogue_track.lines`).
     - **Ordered Line Rows:** Speaker badge (`<Subject N> (Sx)` / `Off-screen Narrator (Sx)`), removed-character warning badge (EC-08), voice name, editable verbatim `spoken_text`, MiniMax-H3 `language` select (`Arabic..Spanish`), editable `start_offset_sec` (auto-sequenced `0.25s`, then `prev.end + 0.30s`; allows overlap with explicit `OVERLAP` pill for EC-07), `duration_sec` / `end_offset_sec` display, `gain_db` (`-6..+6 dB`), inline `<audio>` source preview, move up/down, delete.
     - **Visual Timeline Fit Bar:** Color-coded speaker blocks scaled to `clip_duration_sec` with `0.15s` safety-margin line; when overflowing (`maxEnd > clip_duration_sec - 0.15`), displays overflow readout + **1-click `"Resize Clip to Fit (<tier>)"`** button updating `clip.num_frames` & `clip.continuation` (including all 5 `51m` chained tiers `102f/153f/204f/255f/306f`!) + reindexing!
     - **`Assemble & Preview Clip Dialogue` button:** Calls `POST /api/channels/<cid>/dialogue/assemble`, persists returned `dialogue_track` onto `clip`, displays status (`48 kHz master · 32 kHz guide · LUFS · headroom` or actionable HTTP 400 error + resize button), and wires `res.preview_url` to an inline `<audio controls>` clip dialogue player.
   - **Frontend Guard & Profile Synchronization (`platodoom/films.py` JS):**
     - `effectiveKcDialogueMode(clip)` (`L10796`): return `"dialogue_allowed"` when `dialogue_track.mode === "voice_studio_locked"`.
     - `kcExpectedSummaryTaskTags(clip)` (`L10564`): force `hasVoices = false` when `dialogue_track.mode === "voice_studio_locked"` (EC-09).
     - `syncDraftPromptsForProfile(pid)` (`L11074`): strip `r34l1sm` (never inject it!) on `voice_studio_locked` clips even when `realism_30step` is active!
     - `checkRef2vaTechnicalGuards(clip)` (`L14232`) & `updateClipGuardChips` (`L14511`): enforce locked-clip checks — zero `<Audio N>`, zero `r34l1sm`, `DIALOGUE_SPEAKER_NOT_IN_CLIP` (EC-08), `DIALOGUE_EXCEEDS_CLIP_WINDOW` (EC-05), and negative `"no subtitles"` check (ComfyUI `#18311`).
     - Clip header & `+ Attach Voice` mutual exclusion (EC-09): when `dialogue_track` is locked, clear `clip.voice_references = []`, disable legacy `+ Attach Voice`, lock `Dialogue ON (Audio-Guided)`, and forward `dialogue_track` in `rerollKcClip(clipIndex)` (`L16358`) and `compileAndAddCustomClip()` (`L11820`).

### 4.4 Critical Existing-Test Regression Invariants (Must Preserve!)
1. **Isolated Node Extractor Harness (`tests/test_fs042_part2_custom_clip_builder_ui.py::test_02`, `L345-L420`):**
   - Extracts `kcExpectedSummaryTaskTags`, `checkRef2vaTechnicalGuards`, `reindexKcDraftClips`, etc. **in isolation** via regex `function <name>(...) { ... \n  }` and executes them in Node WITHOUT other new helper functions!
   - **Mandatory Rule:** Any edits inside `kcExpectedSummaryTaskTags`, `checkRef2vaTechnicalGuards`, or `reindexKcDraftClips` MUST use **self-contained inline checks** (e.g., `const _dtLocked = Boolean(clip && clip.dialogue_track && typeof clip.dialogue_track === "object" && String(clip.dialogue_track.mode || "").trim().toLowerCase() === "voice_studio_locked");`) rather than calling an unextracted external top-level function — otherwise `test_fs042_part2_custom_clip_builder_ui.py::test_02` will throw a `ReferenceError`!
2. **FS-041 Part 3 Static DOM & Strict Endpoint Invariants (`tests/test_fs041_part3_voice_studio_api_and_ui.py`):**
   - Single `<script>` tag in `_render_studio_html` must pass `node --check`.
   - All 43 required Voice Studio DOM IDs (`L1301-L1343`) must remain present in HTML.
   - Zero occurrences of `"sft_12hz"` or `"train qwen"` in HTML.
   - `POST /api/voice-studio/check-clip-duration` (`test_03`, `L895-L916`) must continue returning `HTTP 400` `DIALOGUE_EXCEEDS_CLIP_DURATION` when `4.854s > 4.85s` for `5.0s`.
   - `GET /api/voice-studio/media` must remain strictly scoped to `voice_studio/` and `refs/voices/` (`HTTP 403 FORBIDDEN_MEDIA_PATH` for all other prefixes).
3. **FS-042 Part 2 Static Copy Invariants (`tests/test_fs042_part2_custom_clip_builder_ui.py::test_01`):**
   - Never introduce stale `"1–24"`, `"1-24"`, `"/24 Clips"`, `"Max 24 Clips Reached"`, or `"Chain limit 60s"` copy.

### 4.5 Proven Verification Harnesses to Reuse for FS-043 Part 3 Tests
- **Range-Capable Fake GCS + `FilmsLocalServer` API Harness:** Copy/import patterns from `tests/test_fs041_part3_voice_studio_api_and_ui.py` (`_start_range_capable_gcs_server`, `_http_req`, `_bootstrap_films_session`) + `tests/test_fs042_part2_custom_clip_builder_ui.py` (`_launch_playwright_chromium`, `_make_valid_ref2va_prompt`, `TestFS042Part2PlaywrightE2E`).
- **Required Live Verification Coverage (using `/opt/anaconda3/bin/python3` for Playwright + real `ffmpeg`/`ffprobe` + `node --check`):**
  1. HTTP API suite: `GET /api/voice-studio/dialogue-takes` (filters + empty/unconfigured), `POST /api/voice-studio/jobs` (`voice_transcribe`, `TRANSCRIPT_DURATION_MISMATCH` Latin EC-01 & CJK EC-02, non-destructive `clip_fit` overflow EC-04), `lock-voice` with `trim_start_sec`/`trim_end_sec`/`clear_previous_owner`, `POST /api/channels/<cid>/dialogue/assemble` (real 2-character 24kHz+48kHz FFmpeg mix EC-06, overlap EC-07, overflow 400 EC-05, removed character 400 EC-08, Range-playable `preview_url`), `POST /api/channels/<cid>/clips/compile` with `dialogue_track` (EC-09), and `episodes/publish` + `colab/launch` + `batch/enqueue` auto-assembly under `realism_30step` (verifying zero `r34l1sm` injection!).
  2. Static JS syntax (`node --check`) + regression runs of `tests/test_fs041_part3_voice_studio_api_and_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part1_voice_studio_hardening_and_asr.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`.
  3. Live Headless Chromium Playwright E2E against real `FilmsLocalServer`: Voice Studio defaults (`VoxCPM2 Controllable`, `None` clip window, separated Quick Clone vs Optional LoRA, auto-ASR pre-fill + EC-03 empty warning, live speaking-rate pill, Auto-Transcribe button, Audition Deck `Send to Episode Clip` + `Save Take as New Voice Ref`) AND Episode Studio `{Custom Clip Builder}` (inline character↔voice quick-assign persisting to GCS `voice_meta.json`, EC-16 `>15s` badge clarity, collapsible `Dialogue Track` editor, offline `Generate Line Inline` prompt EC-13, `Pick Existing Take`, timeline fit bar + 1-click `Resize Clip to Fit` EC-05, `Assemble & Preview` audio playback, `Audio-Guided Dialogue Lock Active` badge, and Publish with zero console/page errors).

