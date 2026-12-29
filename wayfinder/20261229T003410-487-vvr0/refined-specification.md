# Refined Specification (Auto-Bridged Stage 1 for FS-047 Part 2 Run `20261229T003410-487-vvr0`)

## Active FS-047 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Playwright MCP on Stage 3 ONLY, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261229T003410-487-vvr0/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261229T003410-487-vvr0/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 2 pytest API/UI suites & live Playwright verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261229T003410-487-vvr0` for human review and merge.

## FS-047 PART 2 OF 3 Governance, Studio Voice-Mode Clarity & Empty-Dialogue UI Guard Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; keep default Episode Studio decluttered (FS-046 §5.1) while making the difference between Voice Swap and Precision Override unmistakable.
- **STRICT PART 2 SCOPE ONLY (`platodoom/films.py` + Part 2 pytest & Playwright browser verification suites):**
  - **IN SCOPE (ERR-03 UI guard, ERR-04 set lock UI & voice-ref advisory, ERR-05 UX clarity, FM-02, FM-03, FM-05):**
    1. **Clear Plain-English Voice-Mode Semantics (`platodoom/films.py` — ERR-05, FM-05):**
       - On the Episode Studio `{Custom Clip Builder}` voice-mode bar and character-chip context, display concise plain-English copy clearly distinguishing **Voice Swap (Default)** (uses only the voice's sound/timbre — type the character's spoken words in the clip situation box; the voice sample's original words are not played) from **Precision Override** (locks an exact pre-recorded Voice Studio audio take directly into MiniMax during rendering so both exact words and voice are preserved).
       - Keep heavy `Dialogue Track (Voice Studio)` panels and legacy `<Audio 1..3>` bars hidden by default in Voice Swap mode (preserving FS-046 §5.1 decluttering).
    2. **Proactive Empty-Dialogue Warning & 1-Click Precision-Override Switch (`platodoom/films.py` — ERR-03, FM-02):**
       - When a character has a Voice Studio voice attached in `voice_swap` mode and `ccSituationInput` (or a compiled clip card's situation) contains non-empty action text with NO spoken dialogue, display an inline non-intrusive warning banner explaining that Voice Swap needs spoken dialogue typed in the situation box (or use Precision Override for a pre-recorded Voice Studio recording) with a working 1-click **'Switch to Precision Override'** button.
       - When compile returns `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` from Part 1, render that exact actionable recovery banner (never a raw opaque error string).
    3. **Short/Uncleaned Voice-Reference Hygiene Badge & Default `fully_preserved` Set Lock Chip (`platodoom/films.py` — ERR-04, FM-03):**
       - Surface a subtle non-blocking advisory badge when an attached `voice_swap` voice has `cleanup_applied === false` or `duration_sec < 6.0` (consuming Part 1 `voice_ref_advisories` / voice metadata).
       - Update attached `set` chip auto-retention badge/label rendering to reflect Part 1's `fully_preserved` default (`Auto · Full`) across photorealistic and stylized channels while preserving manual override to `partially_preserved` / `attribute_transfer` / `weak_reference`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{1,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 2 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus inspecting live rendered UI via `playwright` MCP screenshots/snapshots/console checks) verifying: (1) plain-English Voice-Swap vs. Precision-Override distinction is clearly visible while keeping Dialogue Track / legacy `<Audio 1..3>` hidden by default; (2) attaching a Voice Studio voice (`trump`, `5.44s`, `cleanup_applied=False`) to `<Subject 1>` with action-only `situation` surfaces the empty-dialogue warning banner + working 1-click switch to Precision Override AND displays the short/uncleaned voice-ref advisory badge; (3) typing spoken dialogue in `situation` clears the empty-dialogue warning cleanly; (4) attached `set` chips show `Auto · Full` (`fully_preserved`) by default on stylized channels with working manual override; (5) `0` browser console errors — plus keep `tests/test_fs046_part2_studio_voice_swap_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`, and `tests/test_batch_architecture_and_ui.py` 100% green.

## Seed Specification (`functional_specification_047.md`)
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


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-047 Part 2 of 3 (`platodoom films` Episode Studio UX & Guardrails)

**Run ID:** `20261229T003410-487-vvr0`  
**Branch:** `agent/codebase-mapper-20261229T003410-487-vvr0`  
**Target Spec:** `functional_specification_047.md` (building on `functional_specification_046.md` and merged FS-047 Part 1 commit `813706ca` / `184d2d1e`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Strict Part 2 Scope & Partition Boundaries

Per Blackboard `[seq=#1]` Discovery Scope Override, **FS-047 Part 2 of 3** owns ONLY the local `platodoom films` Episode Studio UI/UX, client-side JS SSOT mirrors, minimal `platodoom/films.py` route/enrichment hooks, and Studio UI/Playwright verification covering:

- **`ERR-03` (UI guard) & `FM-02`:** Live Empty-Dialogue Warning Banner + 1-click Precision-Override switch (plus 1-click mute/unlink voice guidance) in `{Custom Clip Builder}` composer and compiled clip cards, backed by a deterministic JS mirror of Part 1's `has_explicit_spoken_dialogue_input`, plus actionable client recovery on HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` across `/clips/compile` and `/reroll-clip`.
- **`ERR-04` (set lock chip & voice-ref advisory) & `FM-03`:**
  1. Attached `set` chip display and JS retention resolver parity with Part 1 (`set` defaults to **`Auto · Full`** / `fully_preserved` on both photorealistic and stylized channels with **zero** false `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory; environment-neutral JS retention explanations with zero `"architectural"` prose; operator-only room acoustics JS mirror matching Part 1's expanded outdoor keywords).
  2. Non-blocking Short (`< 6.0s`) / Uncleaned (`cleanup_applied=false`) / Synthetic (`designed_voxcpm2`, `designed_qwen3`) Voice-Ref Advisory Badge on character chips, composer/card advisory strips, Voice Studio library cards, and Reference Library voice cards, plus forwarding voice hygiene metadata inside `buildVoiceSwapPayloadFromBindingJS` so Part 1's compile-time `voice_ref_advisories` hydrates end-to-end.
- **`ERR-05` & `FM-05` (UX contract):** Clear plain-English mode distinction between **Voice Swap (Auto Timing)** (timbre-only conversion of spoken words typed in `Clip Situation`, ignoring attached audio's original `ref_text`) and **Precision Override (Exact Pre-Recorded Audio)** (hard audio latent lock *during* MiniMax-H3 rendering; 20-Step Base recommended; no post-render lip-synced audio drop onto freely rendered non-human clips).
- **Live Playwright Verification:** Real `FilmsLocalServer` + fake loopback GCS + `node --check` V8 syntax + Node-vs-Python SSOT parity + headless Chromium Playwright E2E with 0 console/page errors, plus updating legacy tests broken by Part 1/Part 2 contracts.

### Hard Partition Boundary (DO NOT EDIT in Part 2)
- **Part 1 (Already Merged — Read-Only SSOT):** `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`.
- **Part 3 (Deferred to `scan-plan-implement-fs047-part3.mts`):** `platodoom/films_colab.py`, ALL `notebooks/*.ipynb`.
- **Out-of-Scope Subsystems:** `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape, Entry Points & Verified Test Runtime

### Active Application & Test Files Relevant to Part 2
- `platodoom/films.py` (`34,398` lines, `1.68 MB`): Monolithic local HTTP server (`FilmsLocalServer`) + single-file HTML/CSS/JS Studio renderer (`_render_studio_html(csrf_token, port)` starting at `L4308`, emitting strictly **one** `<script>` block verified by `node --check`).
- `platodoom/channels.py` (`14,857` lines): Read-only Part 1 SSOT for spoken-dialogue detection (`has_explicit_spoken_dialogue_input`, `validate_voice_swap_dialogue_present`), set architecture guard (`PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS`, `find_fabricated_set_architecture_terms`), expanded `_OUTDOOR_SCENE_ACOUSTICS_RE`, `validate_clip_voice_swap` (computing `voice_ref_advisories`), `ChannelGCSStore.list_reference_files` (hydrating `voice_ref_advisories` with 0 `head_object` calls), and `ChannelGCSStore.publish_episode_manifest` (returning `voice_ref_advisories`).
- `platodoom/episode_compiler.py`: Read-only Part 1 SSOT for `compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, and `reroll_single_clip` (all enforcing `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` pre-LLM and returning `voice_ref_advisories`).
- `platodoom/visual_styles.py` (`1,278` lines): Read-only Part 1 SSOT for `resolve_effective_clip_provenance` (`L1057-1144`), `resolve_effective_visual_retention` (`L885-942`), and environment-neutral `build_default_retention_explanation` (`L945-1055`).
- `platodoom/voice_studio.py` (`6,187` lines): Read-only Part 1 SSOT for `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC = 6.0`, `SYNTHETIC_VOICE_ORIGINS = ("designed_voxcpm2", "designed_qwen3")`, `evaluate_voice_reference_hygiene` (`L639-733`), `verify_voice_studio_reference_on_gcs` (`L736-888`), and `VoiceStudioGCSStore.list_voices` (`L5941-5973`).
- `tests/test_fs046_part2_studio_voice_swap_ui.py` (`1,232` lines): Proven 4-group Studio UI verification harness (`node --check`, Node-vs-Python SSOT parity, live loopback `FilmsLocalServer` + `_FakeGCSState`, and headless Playwright Chromium E2E).
- `tests/test_fs038_part1_compiler_and_studio.py` (`1,291` lines): Contains a Node JS-mirror test (`L1140-1290`) asserting `resolveEffectiveVisualRetentionJS` behavior.
- `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` (`1,317` lines): Merged Part 1 verification suite defining exact Part 1 test matrices (`false_cases` / `true_cases`, `ep_20261228134214` repro, hygiene advisories).

### Verified Local Python / Playwright / Node Execution Environment
Empirical probe results on this host:
- **`node`:** `/opt/homebrew/bin/node` (used for `node --check` V8 syntax checks and `node -e` SSOT parity harnesses).
- **Homebrew Python (`/opt/homebrew/bin/python3`, Python 3.14):** Has zero site-packages collision on `tests.*` (`python3 -m unittest tests/test_...` works), but does **NOT** have `playwright` installed (skips Group 4 Playwright tests).
- **Anaconda Python (`/opt/anaconda3/bin/python3`, Python 3.12 + `/opt/anaconda3/bin/pytest` 9.1.1):** **HAS `playwright` installed** (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and runs headless Chromium live E2E cleanly (~7s for full FS-046 Part 2 suite!).
  - **Gotcha discovered:** Anaconda site-packages contains an unrelated `tests` package, so `python3 -m unittest tests.test_...` fails with `ModuleNotFoundError`; invoke via `PYTHONPATH=. /opt/anaconda3/bin/python3 tests/<test_file>.py -v` or `/opt/anaconda3/bin/pytest tests/<test_file>.py -v`.

---

## 3. End-to-End Runtime Dataflow & Storage

### 3.1 Voice Library & Channel Hydration Dataflow (`{GCS Single Source of Truth}` -> Episode Studio)
1. **GCS Storage Layout:**
   - Structured voices: `refs/voices/<voice_id>/master_ref.wav` + `refs/voices/<voice_id>/voice_meta.json` (fields include `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `duration_sec`, `sample_rate`, `cleanup_applied`, `default_character_ref`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `updated_at`).
   - Synthesized dialogue takes (for Precision Override): `voice_studio/jobs/<job_id>/job.json` + `outputs/take_XX.wav`.
   - Channel assets & sets: `channels/<cid>/channel.json`, `channels/<cid>/sets/*`, shared `refs/people/*`, `refs/assets/{props,weapons,vehicles}/*`, `refs/styles/*`, `refs/scenes/*`.
2. **Backend Hydration Routes in `platodoom/films.py`:**
   - `GET /api/channels/<cid>` (`L30550-30638`): Calls `ChannelGCSStore.list_channel_assets(cid)` -> `list_reference_files(..., include_voices=True)` (`platodoom/channels.py:13199-13260`) which ALREADY populates `duration_sec`, `cleanup_applied`, `origin`, `ref_text`, `default_character_ref`, `rvc_model_gcs_path`, and **`voice_ref_advisories`** (computed via `evaluate_voice_reference_hygiene` with 0 `head_object` calls). Then `films.py:30562` maps `_enrich_voice_studio_voice(v)` (`L28551-28576`), which deep-clones all fields (preserving `voice_ref_advisories`) and attaches `preview_url`, `download_url`, `display_label`, `exceeds_legacy_h3_voice_ref_cap`.
   - `GET /api/voice-studio/voices` (`L33589-33606`): Calls `VoiceStudioGCSStore.list_voices()` (`platodoom/voice_studio.py:5941-5973`) -> `list_reference_files(category="voices", include_voices=True)` -> `_enrich_voice_studio_voice(v)`. Also already preserves `voice_ref_advisories`.
   - `GET /api/files` (`L30367-30378`): Calls `ChannelGCSStore.list_reference_files(...)` directly -> includes `voice_ref_advisories` on structured voice items when `include_voices=1`.
3. **Frontend Hydration in `platodoom/films.py`:**
   - `loadKnightcoreChannel(cid)` (`L19267-19276`) stores `kcState.voices = data.voices`, `kcState.people = data.people`, `kcState.sets = data.sets`, `kcState.roomAcousticsPresets = data.room_acoustics_presets`.
   - `loadVoiceStudioVoices()` (`L25836-25845`) stores `vocState.voices = res.voices` and syncs `kcState.voices = vocState.voices.slice()`.

### 3.2 `{Custom Clip Builder}` Compile, Re-Compile, Reroll & Publish Dataflow
1. **Composer Authoring (`#kcCustomClipComposer`, `L7326-7435`):**
   - Operator clicks character/set/asset chips in `#ccRefPickerGrid` -> appended to `kcState.customClip.visualRefs`.
   - For `kind === "person"`, `renderCustomClipComposer()` (`L13517-13525`) auto-binds `vr.voice_id = linkedVoice.voice_id` and `vr.speaking = true` via `resolveDefaultVoiceForCharacterJS(it.object_path)`.
   - `resolveClipVoiceModeJS(...)` (`L11200-11244`) resolves mode:
     - `precisionOverride === true` or `dialogue_track.mode === "voice_studio_locked"` -> `"precision_override"`
     - `voice_swap` present OR any `person` ref with truthy `voice_id` and `speaking !== false` -> `"voice_swap"`
     - `voice_references.length > 0` -> `"legacy_timbre"`
     - otherwise -> `"native"`
   - `analyzeClipVoiceSwapJS(...)` (`L11246-11304`) computes `distinctVoiceIds`, `bindings`, `activeCount`, `conflict` (EC-05 when `>= 2` distinct voices in `voice_swap`), and `primaryBinding`.
   - `buildVoiceSwapPayloadFromBindingJS(binding)` (`L11306-11326`) builds the `voice_swap` object sent to `/clips/compile` and `/reroll-clip`.
2. **Compile & Re-Compile HTTP Roundtrips:**
   - `compileAndAddCustomClip()` (`L13756-13965`) -> `POST /api/channels/<cid>/clips/compile` (`L31018-31111`) -> `compile_single_custom_clip(...)` (`platodoom/episode_compiler.py:5949+`).
   - `recompileKcClip(clipIndex, btnEl)` (`L19012-19144`) -> `POST /api/channels/<cid>/clips/compile` (for `custom_clip_builder` drafts) or `POST /api/channels/<cid>/reroll-clip` (for montage drafts).
   - `rerollKcClip(clipIndex, btnEl)` (`L19850-19898`) -> `POST /api/channels/<cid>/reroll-clip` (`L31470-31607`) -> `reroll_single_clip(...)`.
   - **Error Serialization (`L33710-33711` & `apiFetch` `L9083-9108`):** `FilmsValidationError` (such as `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` or `FABRICATED_SET_ARCHITECTURE_TERM`) returns HTTP 400 JSON `{ok: false, error: code, code, message, details}`, which `apiFetch` throws as `Error` with `err.status`, `err.code`, and `err.payload`.
3. **Publish / Colab Launch / Batch Enqueue:**
   - `POST /api/channels/<cid>/episodes/publish` (`L31610-31622`) -> `ChannelGCSStore.publish_episode_manifest(cid, manifest)` -> returns `{..., voice_ref_advisories: [...]}` (non-blocking).
   - `POST /api/channels/<cid>/colab/launch` and `POST /api/channels/<cid>/batch/enqueue` (`L31955-32037`) / `POST /api/batch/enqueue` (`L32427-32515`) -> enforce `_inspect_episode_voice_and_staleness(..., reject_stale=True)` (`L28661-28710`) and call `publish_episode_manifest`.

---

## 4. Merged Part 1 Contracts to Reuse & Mirror Exactly (Zero Drift)

### 4.1 Spoken-Dialogue Detector (`platodoom/channels.py:290-367`, `3934-4037`)
- **Python SSOT:** `has_explicit_spoken_dialogue_input(text: str) -> bool` and `validate_voice_swap_dialogue_present(operator_text, *, voice_swap=None, clip_index=None) -> None`.
- **6 Detection Rules (O(N), deterministic):**
  1. Non-empty `<d>...</d>` block containing `\w` after stripping leading `[Language]`.
  2. Double/curly/angle/corner-quoted text (`"..."`, `“...”`, `«...»`, `「...」`, `『...』`) with at least one `\w` (after stripping `<d>...</d>` / `<d>` tags).
  3. Standalone single-quoted speech (`(?<!\w)['‘](?!\s|\d{2}s\b)([^'’\n]*?\w[^'’\n]*?)(?<!\s)['’](?!\w)`) whose inner text has `>= 2` `\w` chars or `[.!?]` (avoiding contractions/possessives and `'90s`).
  4. Explicit colon directive (`say|says|...|speak|speaks|spoken|dialogue|line|voiceover|vo` + `[^.\n]{0,48}:\s*(?=\S*\w)`).
  5. Explicit speech verb + comma + spoken clause (excluding `, and|but|then|while|as|before|after`).
  6. Direct speech verb + tail (`says|say|said|yells|...|chants|chant` + `[^.;\n]+`), stripping leading `<Subject N>`/`<Picture N>`/`<Audio N>`/`(S1)` tokens, rejecting if first word is in `_NON_SPEECH_VERB_TAIL_STARTERS` (50 words: prepositions `to/at/in/...`, manner adverbs `softly/quietly/loudly/...`, indefinite pronouns `nothing/something/anything/everything`, conjunctions `and/but/or/while/as/before/after/then`).
- **HTTP 400 Error Contract:** `code = "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"`, `status_code = 400`, `details = {clip_index, voice_id, voice_mode: "voice_swap", has_stored_ref_text: bool, recommended_actions: ["add_spoken_dialogue_in_situation", "switch_to_precision_override", "mute_or_unlink_voice_for_silent_clip"]}`.
- **Priority Ordering Invariant:** `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (EC-05) MUST fire BEFORE `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (`test_fs047_part1` L339).

### 4.2 Default `fully_preserved` Set Retention & Set-Neutrality (`platodoom/visual_styles.py:885-1144`)
- **Python SSOT:** `resolve_effective_clip_provenance(ref, visual_style)` & `resolve_effective_visual_retention(ref, visual_style)`:
  - `kind == "style"` -> `auto_marker = "attribute_transfer"`.
  - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) -> `auto_marker = "fully_preserved"`.
  - Photorealistic (`!is_stylized`) -> `auto_marker = "fully_preserved"` for ALL non-style kinds (including `set`!).
  - Stylized (`is_stylized`):
    - Explicit `provenance_override == "stylized"` or `keep_as_is == True` -> `"fully_preserved"`.
    - Explicit `provenance_override == "raw_photo"` or `keep_as_is == False` -> `"partially_preserved"` (honors explicit Restyle override on both `person` and `set`).
    - Matched pre-stylized -> `"fully_preserved"`.
    - Default raw/unmatched -> **`"fully_preserved"` for `kind in ("person", "set")`**, `"partially_preserved"` for `prop`/`weapon`/`vehicle`.
  - High-conflict advisory `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`: ONLY fires when `kind not in ("person", "set") and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized")`. **NEVER fires for `set` or `person`!**
- **Environment-Neutral Retention Explanations (`platodoom/visual_styles.py:998-1035`):** Zero `"architectural"` / `"architectur*"` words on `kind == "set"` across all 4 markers.

### 4.3 Operator-Only Room Acoustics (`platodoom/channels.py:240-248`, `4329-4335`)
- **Expanded `_OUTDOOR_SCENE_ACOUSTICS_RE`:** Includes `street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza|field|meadow|flowers?|garden|yard|lawn|hill|mountain|valley|desert|trail|open\s+air|sky`.
- **Operator-Only Text:** `room_acoustics_preset == "auto"` scans ONLY operator-authored `situation` (and `premise`), NEVER compiled `clip.prompt`.

### 4.4 Non-Blocking Voice-Reference Hygiene Advisories (`platodoom/voice_studio.py:275-276`, `639-733`; `platodoom/channels.py:3864-3931`)
- **Constants:** `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC = 6.0`; `SYNTHETIC_VOICE_ORIGINS = ("designed_voxcpm2", "designed_qwen3")`.
- **Codes & Rules (`evaluate_voice_reference_hygiene`):**
  - `VOICE_REF_SHORT_DURATION`: `duration_sec < 6.0` (strictly `< 6.0`, finite positive float).
  - `VOICE_REF_NOT_CLEANED`: `"cleanup_applied" in voice_meta` and `cleanup_applied is False`.
  - `VOICE_REF_SYNTHETIC_ORIGIN`: `origin in ("designed_voxcpm2", "designed_qwen3")`.
  - `severity`: `"info"` if `rvc_model_gcs_path` is non-empty, else `"warning"`.
  - **Strictly non-blocking:** Never raises or disables compile/publish/enqueue.
- **Compile-Time Hydration Hook (`platodoom/channels.py:3895-3918`):** `validate_clip_voice_swap` reads `duration_sec`, `cleanup_applied`, `origin` (or `voice_meta` / `voice_ref_advisories`) directly from the incoming `voice_swap` dict and computes `clip.voice_swap.voice_ref_advisories` and top-level `compile_single_custom_clip()["voice_ref_advisories"]` with zero extra GCS reads.

---

## 5. Detailed Audit of `platodoom/films.py` — Existing Anchors & Verified Gaps

| Gap ID | Spec Mapping | Exact Location(s) in `platodoom/films.py` | Current Broken / Missing Behavior | Required Part 2 Fix |
|---|---|---|---|---|
| **G-01** | `ERR-04` (set chip), `FM-04` | `resolveEffectiveVisualRetentionJS` (`L10843-10885`) | (a) `else if (kind === "set") autoMarker = "partially_preserved"` and stylized fallback force `set` chips to **`Auto · Partial`** instead of **`Auto · Full`** (`fully_preserved`); (b) ignores explicit `provenance_override === "raw_photo"` on `person`/`set` under stylization; (c) `L10870` `kind !== "person"` still emits false `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory for `kind === "set"`. | Align 1:1 with `platodoom/visual_styles.py:885-1144`: `set` defaults to `"fully_preserved"` (`Auto · Full`) on photorealistic & stylized channels; honor explicit `prov.provenance_override === "raw_photo"` -> `"partially_preserved"`; exclude BOTH `"person"` and `"set"` from `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. Also update stylized `pBtn` tooltip (`L13257-13262`, `L14669-14672`) so raw `person`/`set` tooltips don't claim Auto is `partially_preserved`. |
| **G-02** | `ERR-04` (set-neutrality) | `buildDefaultRetentionExplanationJS` (`L10887-10961`) | Lines `L10918`, `L10927`, `L10935`, `L10941` still inject `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"` on `kind === "set"` during in-place retention edits (`updateClipRetentionLineInPlaceJS`). | Sync all 4 `set` clauses verbatim with `platodoom/visual_styles.py:1001-1030` (zero `"architectur*"` words). |
| **G-03** | `ERR-04` (acoustics parity) | `OUTDOOR_SCENE_ACOUSTICS_RE_JS` (`L11180`), `renderKcDraft` acoustics handler (`L18622`) | (a) `OUTDOOR_SCENE_ACOUSTICS_RE_JS` misses Part 1's 14 new outdoor keywords (`field`, `meadow`, `flowers?`, `garden`, `yard`, `lawn`, `hill`, `mountain`, `valley`, `desert`, `trail`, `open\s+air`, `sky`); (b) `L18622` passes `clip.situation \|\| clip.prompt \|\| ""` instead of operator-only `clip.situation \|\| ""`. | Sync regex with `platodoom/channels.py:244-246` and change `L18622` to `resolveRoomAcousticsPresetJS(nextAc, clip.situation \|\| "")`. |
| **G-04** | `ERR-03` (UI guard), `ERR-05`, `FM-02` | Composer HTML (`L7340-7398`), CSS (`L6340-6395`), `renderCustomClipComposer` (`L13339-13605`), `compileAndAddCustomClip` (`L13756-13965`), clip cards (`L18678-18745`), `recompileKcClip` (`L19012-19144`), `rerollKcClip` (`L19850-19898`) | (a) Zero JS spoken-dialogue detector (`hasExplicitSpokenDialogueInputJS`); (b) No Empty-Dialogue Warning Banner in Composer when `effVoiceMode === "voice_swap"` and `ccSituationInput` has no spoken words (only action prose like `ep_20261228134214`); (c) `#ccCompileAddBtn` remains enabled for action-only Voice-Swap input; (d) No 1-click **"Switch to Precision Override"** (or 1-click **"Mute / Unlink Voice"**) button on the empty-dialogue warning banner in composer or compiled clip card; (e) `compileAndAddCustomClip`, `recompileKcClip`, and `rerollKcClip` catch blocks only show plain text alert on `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` without 1-click Precision Override recovery. | Add deterministic `hasExplicitSpokenDialogueInputJS(text)` mirroring Part 1's 6 rules verbatim; add composer banner `#ccEmptyDialogueVoiceSwapWarn` (`data-empty-dialogue-voice-swap-warn="composer"`) + 1-click `#ccEmptyDialSwitchPrecisionBtn` + 1-click unlink/mute option (strictly below EC-05 multi-speaker priority); disable `#ccCompileAddBtn` when Voice Swap lacks spoken dialogue (or if server returns `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`, surface inline recovery + action button); add matching inline empty-dialogue warning + 1-click Precision-Override switch on compiled Voice-Swap clip cards (`[data-empty-dialogue-voice-swap-warn="<clip_index>"]`, live-updated on `sitInp` `input` event). |
| **G-05** | `ERR-05`, `FM-05` (UX clarity) | `#ccVoiceModeBar` (`L7345-7363`), `#ccPrecisionOverrideWrap` (`L7359-7362`), `#ccSituationInput` label/placeholder (`L7389-7396`), clip card `[data-clip-voice-bar]` (`L18588-18677`) | (a) `#ccVoiceModeBar` shows only a terse badge (`Voice Swap · Auto Timing`) and a bare checkbox (`Precision Override (Exact Pre-Recorded Audio)`) with zero explanation that Voice Swap converts **typed words in Clip Situation** and **ignores the attached audio's original words (`ref_text`)**, whereas Precision Override hard-locks an exact pre-recorded Voice Studio take **during** MiniMax-H3 rendering (20-Step Base recommended; post-render overlay on freely rendered non-human video is physically impossible); (b) `#ccSituationInput` placeholder shows an action-only example even while Voice Swap is active. | Add a concise, high-clarity contextual mode explainer line (`#ccVoiceModeExplain` / `[data-clip-voice-mode-explain]`) inside/under `#ccVoiceModeBar` and clip voice bar reflecting active mode (`voice_swap` vs `precision_override` vs `native`), clear tooltip/copy on `#ccPrecisionOverrideWrap`, and dynamic `#ccSituationInput` placeholder + label cue when `effVoiceMode === "voice_swap"` (showing quoted speech example and noting that stored `ref_text` is ignored in Voice Swap mode). |
| **G-06** | `ERR-04` (voice-ref advisory), `FM-03` | `createInlineCharVoiceBadgeJS` (`L11894-11951`), `buildVoiceSwapPayloadFromBindingJS` (`L11306-11326`), `renderCustomClipComposer` (`L13280-13335`), `renderKcDraft` (`L18503-18545`), `renderVocVoicesList` (`L25750-25782`), Reference Library (`L9460-9486`), `_enrich_voice_studio_voice` (`L28551-28576`) | (a) `buildVoiceSwapPayloadFromBindingJS` omits `duration_sec`, `cleanup_applied`, `origin`, and `voice_ref_advisories` from `vDoc`, causing `POST /clips/compile` (`validate_clip_voice_swap`) to receive zero hygiene metadata and return `voice_ref_advisories: []` even for short/uncleaned/synthetic voices like `trump` (`5.44s`, `cleanup_applied: false`, `designed_voxcpm2`); (b) `createInlineCharVoiceBadgeJS` renders no advisory badge for short/uncleaned/synthetic voices on composer or clip card character chips; (c) Composer and clip cards display no non-blocking voice-ref advisory strip/tooltip; (d) `renderVocVoicesList` and Reference Library only show `Cleaned` when `cleanup_applied=true`, showing nothing for `VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, or `VOICE_REF_SYNTHETIC_ORIGIN`; (e) `_enrich_voice_studio_voice` does not backfill `voice_ref_advisories` if a structured voice dict lacks the key. | (1) Forward `duration_sec`, `cleanup_applied`, `origin`, and `voice_ref_advisories` in `buildVoiceSwapPayloadFromBindingJS` (strictly non-blocking; matches Part 1 `channels.py:3895-3918`); (2) Add `evaluateVoiceRefAdvisoriesJS(voiceDoc)` reading hydrated `voiceDoc.voice_ref_advisories` or computing exact Part 1 rules; (3) Render compact non-blocking advisory badge (`.kc-voice-ref-advisory-badge`, `data-voice-ref-advisory-badge="<vid>"`, `data-advisory-severity="warning\|info"`, `data-advisory-codes="..."`) inside `createInlineCharVoiceBadgeJS` (both composer & clip cards) + non-blocking advisory detail strip (`#ccVoiceRefAdvisoryStrip` / `[data-clip-voice-ref-advisory]`); (4) Render non-blocking hygiene badges in `renderVocVoicesList` and Reference Library voice cards; (5) In `_enrich_voice_studio_voice` (`L28551`), preserve existing `voice_ref_advisories` or backfill via `evaluate_voice_reference_hygiene` for structured voices. |

### Callers / Downstream Surfaces Verified Clean (No Extra Changes Needed)
- `GET /api/channels/<cid>` (`L30550-30563`): Already calls `list_channel_assets` -> `list_reference_files(..., include_voices=True)` (Part 1 already attaches `voice_ref_advisories`, `duration_sec`, `cleanup_applied`, `origin`, `ref_text`) -> `_enrich_voice_studio_voice`.
- `GET /api/voice-studio/voices` (`L33589-33606`): Already returns Part 1 `voice_ref_advisories` through `_enrich_voice_studio_voice`.
- `POST /api/channels/<cid>/clips/compile` (`L31018-31111`): Passes `voice_swap`, `voice_mode`, `situation`, `room_acoustics_preset` straight to Part 1 `compile_single_custom_clip` and returns full JSON (`clip`, `voice_ref_advisories`) or HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`.
- `POST /api/channels/<cid>/reroll-clip` (`L31470-31607`): Passes `voice_mode`, `voice_swap`, `situation`, `room_acoustics_preset` to Part 1 `reroll_single_clip`.
- `POST /api/channels/<cid>/episodes/publish` (`L31610-31622`): Already returns Part 1 `voice_ref_advisories` from `publish_episode_manifest`.
- Left-rail `renderKcSets` (`L14686`) & `renderKcCast` (`L14337`) & `renderKcDraft` (`L18481`) & `renderCustomClipComposer` (`L13269`): ALL call `createRetentionModeSelectJS` -> `resolveEffectiveVisualRetentionJS`, so fixing `resolveEffectiveVisualRetentionJS` fixes `Auto · Full` display across **every** set chip in the entire Studio automatically!

---

## 6. Legacy Test Suite Audit (Verified Failing / Stale Assertions)

Running the existing suites against the post-Part-1 tree empirically confirmed TWO legacy test files with assertions that now conflict with FS-047 Part 1 & Part 2:

1. **`tests/test_fs046_part2_studio_voice_swap_ui.py`** (empirically ran under `/opt/anaconda3/bin/python3` — 5/6 passed including live Playwright, 1/6 FAILED immediately):
   - **ALREADY FAILING (`L905-924`, `test_02`):** `POST /api/channels/knightcore/reroll-clip` sends `"voice_mode": "voice_swap"` with `"situation": "Updated rooftop speech for clean re-compile!"` (no quoted speech or speech verb), which Part 1 now properly rejects with HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`. Fix: update test situation to include explicit spoken dialogue (e.g., `'<Subject 1> says, "Updated rooftop speech for clean re-compile!"'`).
   - **WILL BREAK UPON G-01 FIX (`L690-691`, `TestGroup2NodeVsPythonSSOTParity`):**
     - `self.assertEqual(res["setAutoStylized"]["locked_marker"], "partially_preserved")` -> MUST update to `"fully_preserved"` (matching Part 1 `resolve_effective_visual_retention`!).
     - `self.assertEqual(res["setManualFullStylized"]["advisory_code"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")` -> MUST assert `is None` for `set`, and assert `"RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` on a raw `prop` instead (matching Part 1 `test_fs047_part1` `L539-541`).
   - **Playwright Fixture (`L288-334`, `_seed_fs046_studio_fixture`):** Seeds `dev_homo` (`duration_sec: 3.0`, no `cleanup_applied` key) and `hallway_set.png`. Note that `3.0s < 6.0s` will now surface a non-blocking `VOICE_REF_SHORT_DURATION` advisory badge on `dev_homo` (which MUST remain strictly non-blocking so all existing FS-046 Part 2 Playwright steps continue passing with 0 console errors!).
2. **`tests/test_fs038_part1_compiler_and_studio.py`** (`L1180-1272`):
   - **WILL BREAK UPON G-01 FIX:** `L1180` constructs `rawKeepRef = { ..., kind: 'set', provenance: 'raw_photo', provenance_override: 'stylized', retention_mode: 'auto' }` and `L1271` asserts `self.assertEqual(res["advisoryCode"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")`. Part 1 ALREADY updated the Python half of this exact test (`L1036-1065`) to use `kind="prop"` (`chair.jpg`) because sets no longer trigger `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. Update `L1180` to `kind: 'prop'` (and optionally verify `set` has `advisory_code === null`).
3. **New Verification Suite (`tests/test_fs047_part2_studio_voice_swap_ux.py`):**
   - Reuse the proven `_FakeGCSState` + `_start_fake_gcs_server` + `FilmsLocalServer` + `_StudioClient` + `_launch_playwright_chromium` pattern from `tests/test_fs046_part2_studio_voice_swap_ui.py` to test:
     1. Static V8 `node --check` + single `<script>` block + DOM/CSS anchor assertions.
     2. Exhaustive Node-vs-Python SSOT parity for `hasExplicitSpokenDialogueInputJS` (all Part 1 `false_cases` + `true_cases`), `resolveEffectiveVisualRetentionJS` (sets/people/props/styles across photorealistic & stylized, manual overrides, Restyle override), `buildDefaultRetentionExplanationJS` (zero `"architectur*"`), `resolveRoomAcousticsPresetJS` (expanded outdoor keywords including `flower field`, `meadow`, `sky`), and `evaluateVoiceRefAdvisoriesJS` (short `<6s`, uncleaned `false`, synthetic origin, clean `>=6s`, RVC `"info"` downgrade).
     3. Loopback HTTP API & fake GCS tests verifying `GET /api/channels/<cid>` + `GET /api/voice-studio/voices` voice hygiene hydration, `POST /clips/compile` returning HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` on action-only `ep_20261228134214` repro, and returning `voice_ref_advisories` when voice metadata is forwarded.
     4. Live Headless Playwright Chromium E2E (`PYTHONPATH=. /opt/anaconda3/bin/python3` / `/opt/anaconda3/bin/pytest`) exercising the exact `ep_20261228134214` scenario (`red-blue-surrealism` stylized channel, `tiniman_ortho.jpeg`, outdoor `IMG_2609.jpg` set showing **`Auto · Full`** with 0 false advisory, short/uncleaned/synthetic `trump` voice showing non-blocking advisory badge, action-only situation triggering Empty-Dialogue Warning Banner + disabled Compile + **1-click Switch to Precision Override** revealing take picker & 20-Step Base advisory, returning to Voice Swap + typing explicit spoken dialogue clearing the banner & compiling cleanly, and editing compiled clip card situation to remove dialogue triggering inline clip warning + 1-click Precision-Override switch — all with **0 console errors and 0 page errors**).

---

## 7. Required Code Edits Summary (Files Allowed to Change in Part 2)

1. **`platodoom/films.py`:**
   - HTML (`_render_studio_html`, `#kcCustomClipComposer` around `L7340-7398`): add `#ccEmptyDialogueVoiceSwapWarn` banner + `#ccEmptyDialSwitchPrecisionBtn` + optional 1-click unlink/mute button, `#ccVoiceModeExplain` UX explainer, `#ccVoiceRefAdvisoryStrip` non-blocking voice-ref hygiene strip, improved `#ccPrecisionOverrideWrap` title/copy.
   - CSS (`_render_studio_html`, around `L6300-6405`): styles for `.kc-voice-mode-explain`, `.kc-empty-dialogue-warn-banner`, `.kc-voice-ref-advisory-badge` (`warning` / `info` variants), and `.kc-voice-ref-advisory-strip`.
   - JS SSOT helpers (`L10843-11330`): fix `resolveEffectiveVisualRetentionJS`, `buildDefaultRetentionExplanationJS`, `OUTDOOR_SCENE_ACOUSTICS_RE_JS`, `buildVoiceSwapPayloadFromBindingJS`; add `hasExplicitSpokenDialogueInputJS` and `evaluateVoiceRefAdvisoriesJS`.
   - JS UI renderers & handlers (`L9460-9486`, `L11894-11951`, `L13250-13605`, `L13756-13965`, `L14665-14675`, `L18503-18745`, `L19012-19144`, `L19850-19898`, `L20070-20110`, `L25750-25782`): wire Voice-Swap vs. Precision-Override UX clarity, empty-dialogue banners + 1-click Precision-Override switch (composer + clip cards + server 400 recovery), non-blocking voice-ref advisory badges/strips, and operator-only `clip.situation || ""` at `L18622`.
   - Python helper (`_enrich_voice_studio_voice`, `L28551-28576`): ensure `voice_ref_advisories` is always populated (preserving existing list or evaluating via `evaluate_voice_reference_hygiene` for structured voices).
2. **`tests/test_fs046_part2_studio_voice_swap_ui.py`:** Update legacy assertions at `L690-691` (`setAutoStylized`, `setManualFullStylized`) and `L911` (explicit spoken dialogue for Voice-Swap `/reroll-clip`).
3. **`tests/test_fs038_part1_compiler_and_studio.py`:** Update legacy JS-mirror assertion at `L1180` (`kind: 'set'` -> `kind: 'prop'`) matching Part 1's Python update at `L1036-1065`.
4. **`tests/test_fs047_part2_studio_voice_swap_ux.py` (new):** Full 4-group FS-047 Part 2 verification suite including live headless Playwright Chromium E2E.

