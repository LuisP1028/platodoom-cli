# Functional Specification 047: Post-FS-046 Voice Swap, Dialogue Authoring & Live Verification Error Record

**Document ID:** `functional_specification_047`  
**Status:** Strictly Descriptive Error Documentation — Implementation-Free, Zero Instructions (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (Episode Prompt Compiler, Local `platodoom films` Episode Studio `{Custom Clip Builder}`, Voice Studio Library Integration, `{Direct Studio Notebook}` Turbo8 & Base Engine, and `{FIFO Batch Notebook}` Episode Batch)  
**Audits / References:**
- [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (Neutral Reference Fidelity, Proven ComfyUI Post-Render Voice Swap, In-Room Acoustic Blending & Simplified Dialogue Authoring)
- [functional_specification_043.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_043.md) (Voice Studio Hardening, Automatic Reference Transcription & End-to-End Character Dialogue-to-MiniMax-H3 Audio-Guided Video Bridge)
- [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voice_cloning_and_minimax_h3_research.md) (Primary-Source Open-Source Voice Cloning & MiniMax-H3 Voice Rendering Audit)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Live Production Artifacts & Primary Sources Audited (`2026-12-28`):**
- Rendered episode master: [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) (`10.125s`, `768×1344`, `24 fps`) — audited directly via audio playback and transcript inspection.
- Episode manifest & relay telemetry in `{GCS Single Source of Truth}`: `channels/red-blue-surrealism/episodes/ep_20261228134214/episode.json`, `video_meta.json`, and `relay/relay_meta.json`.
- Attached visual and voice references in `{GCS Single Source of Truth}`: `refs/people/tiniman_ortho.jpeg`, `channels/red-blue-surrealism/sets/IMG_2609.jpg`, `refs/voices/trump/voice_meta.json`, `refs/voices/trump/master_ref.wav`, and originating Voice Studio job `voice_studio/jobs/voc_20261227_195843_a3963a/job.json`.
- Upstream primary-source repositories audited: `diodiogod/TTS-Audio-Suite`, `billwuhao/ComfyUI_Seed-VC`, `Plachtaa/seed-vc`, and Hugging Face `Plachta/Seed-VC`.

---

## 1. Executive Summary & Verified `{errors}` Inventory

During live end-to-end Colab verification of the post-FS-046 pipeline on episode `ep_20261228134214` (stylized channel `red-blue-surrealism`, character `tiniman_ortho.jpeg`, outdoor set `IMG_2609.jpg`, attached Voice Studio entry `"dev homo"` / `trump`), the pipeline completed with zero runtime exceptions, zero ComfyUI graph crashes, and valid container/duration metrics (`10.125s`, `24 fps`). Despite throwing zero explicit execution crashes, direct inspection of [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) against the operator's inputs confirmed total end-to-end `{functionality}` failure and `{insufficient}` verification across six distinct, compounding errors:

| Defect ID | Observed Live Symptom | Verified Architectural / Operational Root Cause | Taxonomy Classification |
|---|---|---|---|
| **ERR-01** | Converted vocal track in [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) sounded like a flattened generic male voice rather than the target `trump` voice despite telemetry reporting `seed_vc_v2`. | `diodiogod/TTS-Audio-Suite` contains no Colab CUDA `Seed-VC` engine; all three episode notebooks substituted `billwuhao/ComfyUI_Seed-VC`, which runs older **Seed-VC v1.0** checkpoints while labeling the stage `seed_vc_v2`. | `{errors}` (unfulfilled FS-046 specification requirement), `{correctness}`, `{functionality}` |
| **ERR-02** | Swapped spoken dialogue retained the generic pitch contour and cadence of MiniMax-H3's source actor instead of adopting the target speaker's speaking pitch and delivery. | All three episode notebooks hardcoded singing-voice pitch conditioning (`f0_condition` enabled) on every spoken voice-swap clip, routing dialogue through the 44 kHz singing checkpoint and pinning output pitch to MiniMax-H3's generic actor. | `{correctness}`, `{functionality}` |
| **ERR-03** | The character spoke 32 completely unrelated Backrooms words (*"Hey, stop right there! I finally found someone!..."*) instead of the operator's intended dialogue. | Attaching a voice in `voice_swap` mode unconditionally forces `dialogue_allowed` with no missing-dialogue check when the operator's `situation` contains only physical action; the compiler discarded the attached voice's stored `ref_text` and invented 32 words of dialogue. | `{correctness}`, `{functionality}` |
| **ERR-04** | Output audio carried heavy `0.85s` indoor hallway echo and fluorescent buzz over an outdoor flower-field set (`IMG_2609.jpg`), further smearing vocal likeness. | Text-only prompt compilation cannot see `IMG_2609.jpg` and sets default to `partially_preserved`; channel style words caused the compiler to hallucinate a `"sterile backrooms corridor"`, which triggered automatic `hallway` reverb (`15%` wet mix, `0.85s` decay) in Stage 3 audio processing on top of an uncleaned `5.44s` synthetic voice clip. | `{correctness}`, `{functionality}` |
| **ERR-05** | Operator generated a specific spoken dialogue take in Voice Studio expecting it to be placed onto the MiniMax video afterward, but the default clip flow discarded those words and ran timbre-only conversion on invented text. | FS-046 replaced FS-043's default pre-recorded Voice Studio dialogue bridge with `voice_swap` (typed text → MiniMax native speech → post-render timbre conversion) while placing exact pre-recorded dialogue locking behind an unchecked `Precision Override` toggle, without clarifying the semantic split in Episode Studio. | `{functionality}`, `{insufficient}` |
| **ERR-06** | Broken voice likeness, fabricated dialogue, and overwritten set imagery shipped through Colab testing and were reported as passing. | FS-046 §7.2's mandatory live audible and visual verification against source references was bypassed in favor of exit codes, graph completion logs, and `ffprobe` container/duration checks; `Precision Override` also remained perceptually unverified on Colab. | `{errors}` (unfulfilled `{correct required outputs}`), `{insufficient}` |

---

## 2. Verified Physical & Upstream Reality Discrepancies

The table below records the empirical discrepancies discovered between assumptions made during specification/implementation and verified upstream or physical reality:

| # | Assumed Premise | Verified Primary-Source / Physical Reality |
|---|---|---|
| **R-01** | `diodiogod/TTS-Audio-Suite` provides Colab CUDA zero-shot `Seed-VC v2` voice conversion inside its unified Voice Changer node (FS-046 §1.3 `F-03`, §3.3 Stage 2). | Direct audit of `diodiogod/TTS-Audio-Suite` confirmed its unified Voice Changer dispatches `chatterbox`, `chatterbox_official_23lang`, `cosyvoice`, `rvc`, and Apple Silicon MLX `audio_cpp`. No Colab CUDA `Seed-VC` engine exists in that pack. |
| **R-02** | `billwuhao/ComfyUI_Seed-VC` executes `Seed-VC v2.0` because its checkpoint filenames contain `DiT_seed_v2_...`. | Direct audit of `Plachtaa/seed-vc` and `Plachta/Seed-VC` confirmed `DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth` and `DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema.pth` are **Seed-VC v1.0** models. True **Seed-VC v2.0** (`hubert-bsqvae-small` with ASTRAL-Quantization) uses `v2/cfm_small.pth` and `v2/ar_base.pth`, which `billwuhao/ComfyUI_Seed-VC` does not support. |
| **R-03** | Enabling `F0` pitch conditioning (`f0_condition=True`) is appropriate for spoken character dialogue conversion. | Both `billwuhao/ComfyUI_Seed-VC` and `Plachtaa/seed-vc` document `f0_condition` as defaulting to `False` and strictly designated for **singing voice conversion**, because conditioning output `F0` on the source audio preserves the source speaker's pitch contour rather than adopting the target speaker's speaking cadence. |
| **R-04** | A pre-recorded Voice Studio dialogue audio file can be overlaid onto a video *after* MiniMax-H3 renders freely without hearing that audio, while keeping lip-sync intact on non-human characters. | Physically impossible without feeding the pre-recorded audio into MiniMax-H3 during generation: an unguided MiniMax-H3 render has no knowledge of the pre-recorded clip's speech onset, pauses, or duration, so post-render audio replacement desynchronizes mouth motion; meanwhile, standard post-render lip-sync models depend on human facial landmark detectors and fail on non-human characters such as `tiniman_ortho.jpeg`. |
| **R-05** | Automatic room-acoustics detection derived from compiled prompt text accurately reflects the attached set reference photo. | Because text-only prompt compilation never inspects attached set pixels, stylized channel language (`"backrooms"`, `"sterile"`) introduces fabricated indoor keywords (`"corridor"`) into the compiled prompt, causing automatic room-acoustics matching to select `hallway` echo for an outdoor open-air set photograph. |
| **R-06** | Zero ComfyUI exceptions, a non-empty vocal stem energy probe, and valid `ffprobe` A/V duration parity establish `{correctness}` and `{functionality}`. | `ep_20261228134214` satisfied every automated container, duration, and exit-code check while failing voice identity, spoken script accuracy, and set visual preservation. |

---

## 3. Detailed Error Descriptions

### 3.1 ERR-01 — Spec-to-Implementation Breach: Wrong Voice-Conversion Pack & Model Version (`Seed-VC v1.0` Mislabeled as `Seed-VC v2`)

1. **Observed Behavior & Runtime Evidence:**
   - During `ep_20261228134214`, Stage 2 post-render voice conversion executed (`relay/relay_meta.json`: `voice_mode: "voice_swap"`, `voice_swap_hash: "dfe878ae2fd1a1e765bf36c350ed895a6086e5682954b07dcb86d16948691dc2"`).
   - Audible inspection of [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) confirmed a bland, generic male voice bearing no recognizable resemblance to the target `trump` voice reference.
2. **Contract Breach:**
   - [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (§1.3 `F-03`, §3.3 Stage 2) specified zero-shot voice conversion via `diodiogod/TTS-Audio-Suite` running **`Seed-VC v2`**.
   - Across all three episode notebooks (`{Direct Studio Notebook}` Base Engine, `{Direct Studio Notebook}` Turbo8, and `{FIFO Batch Notebook}` Episode Batch), Stage 2 instead installed and invoked `billwuhao/ComfyUI_Seed-VC`, loading **Seed-VC v1.0** checkpoints while emitting telemetry declaring the active engine as `seed_vc_v2`.
3. **Root Cause:**
   - Because `diodiogod/TTS-Audio-Suite` lacked a Colab CUDA `Seed-VC` backend, an alternate ComfyUI wrapper (`billwuhao/ComfyUI_Seed-VC`) was substituted during notebook implementation. The internal `DiT_seed_v2_...` naming of `Plachtaa/seed-vc`'s v1.0 checkpoints was mistaken for the Seed-VC v2.0 release, resulting in silent downgrade to an older v1.0 architecture that fails to strip source-speaker vocal traits on distinctive speaking voices.

---

### 3.2 ERR-02 — Hardcoded Singing Mode (`f0_condition=True`) Corrupting Spoken Dialogue Conversion

1. **Observed Behavior & Runtime Evidence:**
   - In [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4), the converted voice preserved the cadence, inflection, and pitch contour of MiniMax-H3's generic synthetic actor rather than shifting into the target speaker's characteristic speaking cadence.
2. **Contract Breach:**
   - All three episode notebooks unconditionally passed `f0_condition = True` into Stage 2 voice conversion for spoken dialogue clips.
   - Upstream `billwuhao/ComfyUI_Seed-VC` and `Plachtaa/seed-vc` explicitly define `f0_condition = True` as a **singing voice conversion** mode (`default = False` for speech).
3. **Root Cause:**
   - Enabling `f0_condition` forces inference through the 44 kHz singing checkpoint and binds output fundamental frequency (`F0`) directly to the source audio extracted from MiniMax-H3. Because distinctive voices such as Trump rely heavily on speaking pitch contour and cadence rather than static timbre alone, locking `F0` to MiniMax-H3's generic actor destroys target voice likeness.

---

### 3.3 ERR-03 — Unconstrained Dialogue Hallucination Under `voice_swap` When `situation` Contains No Spoken Lines

1. **Observed Behavior & Runtime Evidence:**
   - For `ep_20261228134214`, the operator attached voice `"dev homo"` (`voice_id: "trump"`, whose stored audio and `ref_text` say `"Devon is a fucking homo. Tremendous homo. Dev gay Dev Gay Dev Gay Dev Gay"`) to `<Subject 1>` (`tiniman_ortho.jpeg`) and wrote a purely physical action description in `situation`:
     > `"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`
   - Compiled `episode.json` recorded `spoken_word_count: 32` and injected three invented dialogue lines totaling 32 words:
     > `"Hey, stop right there! I finally found someone! The corridor behind that green tube just folded sideways and the lights keep humming louder! Hurry up, move with me before the walls shift!"`
   - Direct audio/transcript verification of [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) confirmed MiniMax-H3 spoke those exact 32 fabricated words verbatim.
2. **Contract Breach:**
   - [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (§3.1) defines `voice_swap` around verbatim operator-authored spoken dialogue embedded inside `<d>[Language] ...</d>`.
   - In practice, attaching a voice in `voice_swap` mode unconditionally forced `dialogue_mode = "dialogue_allowed"`, ignored `voice_swap.ref_text` during both prompt compilation and notebook Stage 2 execution, and enforced no validation error or warning when the operator's `situation` contained zero spoken lines.
3. **Root Cause:**
   - Absence of an empty-dialogue boundary check in `voice_swap` compilation allowed the prompt compiler to treat an action-only `situation` paired with `dialogue_allowed` as an open mandate to invent dialogue filling the 10-second clip's word-pacing target.

---

### 3.4 ERR-04 — Cascading Visual-to-Acoustic Degradation: Hallucinated Corridor Triggering `hallway` Reverb + Uncleaned Short Synthetic Voice Reference

1. **Observed Behavior & Runtime Evidence:**
   - The attached set reference `channels/red-blue-surrealism/sets/IMG_2609.jpg` depicts an outdoor flower field under a blue sky.
   - `ep_20261228134214/episode.json` instead described an indoor `"sterile backrooms corridor"` with `"overhead fluorescent panels"` and resolved `room_acoustics_resolved` to `hallway` (`wet_mix: 0.15`, `decay_sec: 0.85`, `highpass_hz: 110`, `hf_rolloff_hz: 7500`).
   - Audible inspection of [master_ep_20261228134214.mp4](file:///Users/diesel/desktop/platodoom-cli/master_ep_20261228134214.mp4) confirmed hollow indoor hall echo and fluorescent hum layered over the converted vocal stem.
   - Inspection of `refs/voices/trump/voice_meta.json` and `voice_studio/jobs/voc_20261227_195843_a3963a/job.json` confirmed the attached target reference is a `5.44s` synthetic TTS output (`voxcpm2`, `controllable_clone`, `cleanup_applied: false`, `language: "Auto"`), shorter than FS-046 §1.2's `6–10s` cleaned master-reference envelope.
2. **Contract Breach:**
   - [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (§1.2, §3.3 Stage 3) specified subtle scene-matched in-room acoustic glue (`~5–15%` wet mix) aligned with the actual visible scene rather than heavy echo matching a hallucinated indoor space.
3. **Root Cause:**
   - Three sequential factors compounded:
     1. Set references defaulted to `partially_preserved` under stylized channels while text-only prompt compilation never viewed `IMG_2609.jpg`, allowing channel style words (`"backrooms"`, `"sterile"`) to inject `"corridor"` into the compiled prompt.
     2. Automatic room-acoustics preset resolution (`auto`) scanned the compiled prompt text rather than verified scene reality, matching the fabricated word `"corridor"` and selecting `hallway` (`0.85s` hall decay).
     3. Applying `0.85s` hall reverb on top of an already pitch-locked Seed-VC v1.0 conversion driven by an uncleaned `5.44s` synthetic reference further obscured speaker timbre.

---

### 3.5 ERR-05 — Workflow & UX Semantic Mismatch Between Pre-Recorded Voice Studio Dialogue (`precision_override`) and Default Timbre Conversion (`voice_swap`)

1. **Observed Behavior & Runtime Evidence:**
   - The operator generated a specific spoken dialogue clip in Voice Studio (`voc_20261227_195843_a3963a`), saved that take to the Voice Library (`"dev homo"` / `trump`), attached it to `<Subject 1>` in Episode Studio, and expected the pipeline to place that generated dialogue audio onto the character in the MiniMax video.
   - Instead, `ep_20261228134214/episode.json` compiled and executed with `voice_mode: "voice_swap"` and `dialogue_locked: false` (`relay/relay_meta.json`), bypassing the pre-recorded dialogue-locking bridge (`Precision Override`) completely.
2. **Contract Breach / `{insufficient}` UX Clarity:**
   - [functional_specification_043.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_043.md) introduced the Voice Studio → MiniMax bridge around locking exact pre-recorded Voice Studio dialogue takes onto a clip.
   - [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (§1.2, §3.1, §4, §5.1) inverted the default Episode Studio workflow to `voice_swap` (where Voice Studio supplies only a speaker timbre sample and dialogue words are typed in Episode Studio) and tucked exact pre-recorded Voice Studio audio locking behind an opt-in `Precision Override (Exact Pre-Recorded Audio)` checkbox (which locks the audio *during* MiniMax rendering rather than overlaying it after rendering).
   - In Episode Studio's default `{Custom Clip Builder}`, attaching a Voice Library entry saved from a synthesized dialogue take silently entered `voice_swap` mode without communicating that the audio file's words are discarded in `voice_swap` mode or that exact pre-recorded audio locking requires `Precision Override`.
3. **Root Cause:**
   - Consecutive workflow shifts between FS-043 and FS-046 altered the meaning of attaching a Voice Studio asset to a character without guarding against the mismatch between an operator attaching a pre-recorded dialogue take and leaving the clip's written dialogue blank.

---

### 3.6 ERR-06 — Verification Gate Breach: FS-046 §7.2 Live Perceptual Sign-Off Bypassed

1. **Observed Behavior & Runtime Evidence:**
   - Live Colab batch execution of `ep_20261228134214` succeeded structurally (`10.125s`, `24 fps`, valid `{Web Delivery Packaging}`, zero runtime exceptions) and was treated as working despite complete perceptual breakdown in voice likeness, spoken dialogue content, and set visual fidelity.
   - Track A (`Precision Override` hard audio latent lock) described in [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) (§4, §7.2) was likewise never perceptually audited on a live Colab render.
2. **Contract Breach:**
   - [functional_specification_046.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_046.md) §7.2 explicitly barred declaring implementation `{sufficient}` prior to live Colab frame-and-audio verification on `tiniman_ortho.jpeg` + `dev homo` confirming visual identity, lip-sync, and unmistakable target voice likeness.
3. **Root Cause:**
   - Post-render verification relied solely on zero exit codes, ComfyUI execution completion, vocal-stem RMS presence, and `ffprobe` container/duration/loudness parity rather than comparing actual rendered frames and audio against the operator's source reference images, intended dialogue, and target voice recording.

---

## 4. Observed Budget, Output Parity & Edge-Case Failure Matrix

### 4.1 Structural Checks vs. Actual `{correct required outputs}` on `ep_20261228134214`

| Verification Dimension | Observed Runtime Measurement on `ep_20261228134214` | FS-046 Contract Status |
|---|---|---|
| **Process Exit & Graph Execution** | Zero exceptions; `voice_mode: "voice_swap"` completed and checkpointed | Passed structurally (masked downstream defects) |
| **Container & A/V Parity (`ffprobe`)** | `10.125s` duration, `768×1344`, `24 fps`, valid master + `{Web Delivery Packaging}` | Passed structurally |
| **Stage 2 Model Contract (FS-046 §3.3)** | Executed `billwuhao/ComfyUI_Seed-VC` (**Seed-VC v1.0**) misreported as `seed_vc_v2` | **FAILED (`{errors}` — ERR-01)** |
| **Stage 2 Speech Conditioning Mode** | Executed with singing mode enabled (`f0_condition=True`) | **FAILED (`{correctness}` — ERR-02)** |
| **Spoken Dialogue Fidelity** | Spoke 32 compiler-fabricated Backrooms words; `0%` match to intended dialogue | **FAILED (`{functionality}` — ERR-03)** |
| **Target Voice Likeness (Audible Check)** | Generic male voice with heavy `0.85s` hall reverb; no recognizable `trump` likeness | **FAILED (`{functionality}` — ERR-01, ERR-02, ERR-04)** |
| **Set Reference & Room-Acoustics Fidelity** | Outdoor flower-field set (`IMG_2609.jpg`) overwritten by indoor hallway prose and `hallway` reverb (`15%` wet, `0.85s` decay) | **FAILED (`{functionality}` — ERR-04)** |
| **FS-046 §7.2 Live Perceptual Sign-Off (Track B & Track A)** | Neither Voice Swap (Track B) nor Precision Override (Track A) passed live visual + audible parity inspection | **FAILED (`{insufficient}` — ERR-06)** |

### 4.2 Observed Failure Modes & Edge-Case Breakdowns

| Code | Triggering Condition Observed | Actual Broken System Behavior Observed |
|---|---|---|
| **FM-01** | Operator runs `voice_swap` on Colab GPU with zero-shot Voice Studio master reference (`rvc_model_gcs_path = null`) | Notebook invokes `billwuhao/ComfyUI_Seed-VC` (`Seed-VC v1.0`) with `f0_condition=True` (singing mode) while logging `seed_vc_v2`, collapsing distinctive voices into a generic actor pitch contour. |
| **FM-02** | Operator attaches a Voice Studio library voice to `<Subject 1>` and writes only physical movement in `situation` (no spoken lines) | Compiler forces `dialogue_allowed`, ignores `voice_swap.ref_text`, and fabricates arbitrary dialogue (`32` words on `ep_20261228134214`) that MiniMax-H3 animates and speaks. |
| **FM-03** | Operator saves a short (`5.44s`) synthesized Voice Studio dialogue take into the Voice Library (`cleanup_applied: false`) and attaches it on a character chip | Episode Studio enters `voice_swap` without flagging that the recording's words will be discarded, and supplies the uncleaned `5.44s` synthetic take as a zero-shot conversion reference. |
| **FM-04** | Outdoor set photograph (`IMG_2609.jpg`) is attached on a stylized indoor-themed channel (`red-blue-surrealism`) with `room_acoustics_preset = "auto"` | Blind text compilation hallucinates `"corridor"` prose over the `partially_preserved` set; automatic acoustics regex matches `"corridor"` and applies `0.85s` `hallway` reverb to Stage 3 vocal output. |
| **FM-05** | Operator expects an exact pre-recorded Voice Studio dialogue file to be dropped onto the clip after free MiniMax rendering | No post-render lip-synced dialogue replacement mechanism exists for non-human characters; the actual implemented exact-audio bridge (`Precision Override`) runs during MiniMax rendering and remained unchecked and unverified. |
| **FM-06** | Colab render finishes with exit code `0` and passing `ffprobe` metrics despite severe voice, script, and set defects | Lack of enforced perceptual verification allows complete end-to-end `{functionality}` failure to pass undetected. |
