# Refined Specification (Auto-Bridged Stage 1 for FS-047 Part 1 Run `20261229T000523-902-h5bd`)

## Active FS-047 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261229T000523-902-h5bd/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261229T000523-902-h5bd/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261229T000523-902-h5bd` for human review and merge before running Parts 2 & 3.

## FS-047 PART 1 OF 3 Governance, Dialogue Guard, Set Fidelity & Acoustics Hygiene Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Fail fast with actionable diagnostic context; never silently invent dialogue, never overwrite an outdoor set with hallucinated hallway architecture/reverb, and add ZERO new runtime `.py` modules under `platodoom/` (preserving exact `RUNTIME_BUNDLE_MANIFEST` parity with `bin/platodoom.mjs`).
- **STRICT PART 1 SCOPE ONLY (`platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites):**
  - **IN SCOPE (ERR-03, ERR-04 [compiler/set/acoustics/voice-ref], ERR-05 [backend validation], R-05, FM-02..FM-04):**
    1. **Fail-Fast Empty-Dialogue Guard Under `voice_swap` (ERR-03, FM-02 — `platodoom/episode_compiler.py`, `platodoom/channels.py`):**
       - Add a deterministic spoken-dialogue detector for operator-authored `situation` text (detecting quoted dialogue, explicit speech verbs with spoken content like `says, ...` / `yells: ...` / `whispers ...`, or explicit `<d>...</d>` tags; pure physical-action text like `'<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs'` MUST be classified as having NO authored spoken dialogue!).
       - When `voice_mode == 'voice_swap'` during clip compilation (single-clip compile, full episode compile, or clip re-roll) AND `situation` contains NO authored spoken dialogue, fail fast with `FilmsValidationError('VOICE_SWAP_MISSING_SPOKEN_DIALOGUE', ..., status_code=400)` clearly explaining: (a) Voice Swap converts words typed in the clip situation box and ignores the reference audio's original words; (b) either type what the character should say in `situation`, OR switch the clip to **Precision Override** to lock an exact pre-recorded Voice Studio audio clip.
       - Tighten `_build_dialogue_instructions` for `voice_swap` so the compiler preserves ONLY the operator's authored spoken lines verbatim inside `<d>[Language] ...</d>` and is strictly forbidden from inventing extra/filler spoken sentences.
       - Keep existing `voice_swap` clips that ALREADY include authored spoken dialogue in `situation` (and all `precision_override` / `native` / `legacy_timbre` clips) working cleanly with zero regressions.
    2. **Default `fully_preserved` for Set References & Neutral Set Prompting (ERR-04, R-05, FM-04 — `platodoom/visual_styles.py`, `platodoom/episode_compiler.py`, `platodoom/channels.py`):**
       - Default uploaded `set` references (`kind == 'set'`, `role == 'reference'`) to **`fully_preserved`** on BOTH photorealistic AND stylized channels (matching `person`), while preserving explicit manual per-set override to `partially_preserved`, `attribute_transfer`, or `weak_reference` and keeping `style` references on `attribute_transfer` and pinned keyframes on `fully_preserved`.
       - Extend prompt-compiler system instructions and deterministic neutrality validation so whenever a `set` reference (`<Subject K>`) is attached as `fully_preserved`, the compiler refers strictly neutrally to the environment/location depicted in `<Picture K>` and NEVER fabricates unrequested indoor/corridor/hallway/fluorescent-ceiling/sterile-wall architecture from channel style adjectives (such as `'backrooms'` or `'sterile'`) unless those environment words were explicitly written by the operator.
    3. **Non-Hallucinated Room-Acoustics Auto-Classification (ERR-04, R-05, FM-04 — `platodoom/channels.py`, `platodoom/episode_compiler.py`):**
       - Audit EVERY caller of `resolve_room_acoustics_preset` across `platodoom/channels.py` and `platodoom/episode_compiler.py` (including episode manifest normalization where `clip_scene_hint` currently concatenates `prompt_text`!).
       - When `room_acoustics_preset == 'auto'`, pass ONLY operator-authored scene text (`situation` and `premise`) — NEVER LLM-generated `prompt_text` or `sfx_notes` — so compiler-hallucinated words like `'corridor'` can NEVER flip an outdoor or neutral scene into `hallway` (`0.85s` decay, `15%` wet) reverb. Explicit manual presets (`hallway`, `outdoor`, `subtle_room`, `dry`) and explicit operator keywords in `situation` (`'Walking down a school hallway'`) continue resolving deterministically.
    4. **Non-Blocking Voice-Reference Hygiene Advisories (ERR-04, FM-03 — `platodoom/voice_studio.py`, `platodoom/channels.py`):**
       - Add a deterministic helper evaluating voice-reference quality metadata (`duration_sec < 6.0` or `cleanup_applied is False` or synthetic-take origin) and surfacing structured non-blocking `voice_ref_advisories` in voice metadata / `voice_swap` resolution responses (so Part 2 UI and Part 3 telemetry can display them without rejecting valid existing voices).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/dialogue_assembler.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` verifying: (1) `ep_20261228134214`-style action-only `situation` (`'<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs'`) with `voice_mode='voice_swap'` fails fast with `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (HTTP 400) while explicit spoken dialogue in `situation` compiles cleanly with zero invented lines; (2) `set` references default to `fully_preserved` on both photorealistic and stylized channels while manual `partially_preserved` override works, and fabricated indoor/corridor/fluorescent prose over a `fully_preserved` set is rejected when absent from operator text; (3) episode manifest normalization & `resolve_room_acoustics_preset('auto', ...)` ignores hallucinated `'corridor'` words in `prompt_text` (resolving to `subtle_room` when `situation` has no hallway/outdoor words, while honoring explicit hallway/outdoor words in `situation`); (4) short (`5.44s`) or uncleaned (`cleanup_applied=False`) voice refs emit structured non-blocking `voice_ref_advisories`; (5) `RUNTIME_BUNDLE_MANIFEST` parity with `bin/platodoom.mjs` remains 100% green — plus update any legacy assertions in `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` that expected `set -> partially_preserved` or `voice_swap` without spoken lines so the entire test suite runs 100% green.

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
# Codebase & Dataflow Map — FS-047 Part 1 of 3

**Run ID:** `20261229T000523-902-h5bd`  
**Branch:** `agent/codebase-mapper-20261229T000523-902-h5bd`  
**Target Specification:** `functional_specification_047.md` — **Part 1 of 3 Scope Override** (`ERR-03`, `ERR-04` [compiler / set retention & prompting / room acoustics / voice-ref hygiene], `ERR-05` [backend validation], `R-05`, `FM-02`, `FM-03`, `FM-04`)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Deferred Scopes (STRICTLY DO NOT EDIT IN PART 1):**
- **Part 2 (Studio UI / Local HTTP Server):** `platodoom/films.py` (including JS mirrors `resolveEffectiveVisualRetentionJS`, `resolveRoomAcousticsPresetJS`, `analyzeClipVoiceSwapJS`, and Studio HTTP routes), `tests/test_fs046_part2_studio_voice_swap_ui.py` (noted below for cross-part awareness only).
- **Part 3 (Colab Notebooks & Launchers):** `notebooks/*.ipynb`, `platodoom/films_colab.py`, `platodoom/dialogue_assembler.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`.
- **Out-of-Scope Subsystems:** `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.
- **Hermetic Bundle Invariant:** **ZERO new runtime `.py` files under `platodoom/`**. `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (183 entries) and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` MUST stay in 100% lockstep parity, and cold-import of `platodoom.visual_styles`, `platodoom.dialogue_assembler`, `platodoom.voice_studio` must remain `<= 500 ms` with zero eager ML/DSP imports (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, `google`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Part 1 Runtime Modules (Pure-Stdlib Python, Zero Eager ML/DSP Imports)

| Module | Size / Lines | Responsibility in Part 1 Scope |
|---|---|---|
| `platodoom/visual_styles.py` | 1,278 lines | Visual style presets, reference provenance normalization, **deterministic visual retention resolver** (`resolve_effective_clip_provenance`, `resolve_effective_visual_retention`), default retention explanations (`build_default_retention_explanation`), reference image resolution ceiling (`REF_IMAGE_MAX_EDGE_PX = 1536`, `resolve_ref_image_size`). |
| `platodoom/channels.py` | 14,412 lines | Authoritative schemas, constants (`PROHIBITED_FABRICATED_ANATOMY_PATTERNS`, `ROOM_ACOUSTICS_PRESET_SPECS`, `_HALLWAY_SCENE_ACOUSTICS_RE`, `_OUTDOOR_SCENE_ACOUSTICS_RE`), `resolve_room_acoustics_preset`, `resolve_clip_voice_mode`, `validate_clip_voice_swap`, `resolve_effective_clip_dialogue_mode`, `find_fabricated_anatomy_terms`, `format_ref2va_prompt`, `validate_ref2va_prompt`, `apply_clip_post_compile_edit`, `validate_dialogue_track`, `validate_episode_manifest`, and `ChannelGCSStore` (`_item_from_gcs_ref_meta`, `list_reference_files`, `validate_episode_assets_on_gcs`, `publish_episode_manifest`). |
| `platodoom/episode_compiler.py` | 6,438 lines | `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `_format_ref_slot_for_llm`, `_build_dialogue_instructions`, `_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`, `_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`, and all 4 public compilation entrypoints: `compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`. |
| `platodoom/voice_studio.py` | 6,076 lines | Voice Studio constants (`VALID_VOICE_ORIGINS`, `MIN_VOICE_REF_DURATION_SEC = 3.0`, `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0`, `MAX_VOICE_REF_DURATION_SEC = 30.0`), `resolve_voice_master_ref_gcs_path`, `verify_voice_studio_reference_on_gcs`, `validate_voice_meta`, and `VoiceStudioGCSStore` (`lock_voice_from_job`, `save_structured_voice`, `list_voices`, `get_voice`, `update_voice_meta`, `verify_voice_reference`). |
| `platodoom/bundle.py` + `bin/platodoom.mjs` | 538 lines | Hermetic `RUNTIME_BUNDLE_MANIFEST` (183 entries) checked in lockstep by `test_fs046_part1_neutral_compiler_and_voice_contracts.py:1292` and `test_fs030_visual_retention_controls.py:143`. **No new runtime files allowed.** |

### 1.2 Upstream Entry Points Calling Part 1 Modules (Read-Only Inventory)

| Caller | Location | Invokes | Notes |
|---|---|---|---|
| `FilmsLocalServer` (`POST /api/channels/<cid>/clips/compile`) | `platodoom/films.py:31016-31115` | `resolve_clip_voice_mode`, `compile_single_custom_clip` | Deferred to Part 2. Passes `situation`, `raw_prompt`, `visual_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `room_acoustics_preset`. Returns JSON directly (including any `FilmsValidationError` code/details as HTTP 400). |
| `FilmsLocalServer` (`POST /api/channels/<cid>/episodes/compile`) | `platodoom/films.py:31386-31465` | `compile_episode_prompts`, `publish_episode_manifest` | Deferred to Part 2. |
| `FilmsLocalServer` (`POST /api/channels/<cid>/reroll-clip`) | `platodoom/films.py:31480-31610` | `resolve_clip_voice_mode`, `reroll_single_clip` | Deferred to Part 2. **Important quirk (`films.py:31523-31529`):** copies `body["situation"]` into `target_clip_obj["situation"]`, `body["instruction"]`, and (when `level2_enabled=False`) `body["prompt"]` before calling `reroll_single_clip`. |
| `FilmsLocalServer` (`POST /api/channels/<cid>/episodes/publish`) | `platodoom/films.py:31611-31622` | `ChannelGCSStore.publish_episode_manifest` | Deferred to Part 2. Returns the dict from `publish_episode_manifest` directly (so top-level `voice_ref_advisories` returned by `publish_episode_manifest` passes through cleanly!). |
| `platodoom/gemini_compiler.py` (`compile_website_submission`) | `platodoom/gemini_compiler.py:611, 807` | `compile_single_custom_clip` | Public `+ Create` single-clip website path (`voice_mode="native"` or `legacy_timbre`, never `voice_swap`). Unaffected by `voice_swap` empty-dialogue guard; benefits automatically from `set -> fully_preserved` and neutral set prompting. |
| `platodoom/dialogue_assembler.py` (`ensure_episode_dialogue_tracks_assembled`) | `platodoom/dialogue_assembler.py:1475-1530` | `assemble_clip_dialogue_track` -> `validate_dialogue_track` -> `resolve_room_acoustics_preset` | Deferred to Part 3. Only runs on `precision_override` (`voice_studio_locked`) clips. Line 1504 passes `str(clip.get("situation") or clip.get("prompt") or "")`. |

### 1.3 Reference & Channel Storage Schema (`{GCS Single Source of Truth}`)

- **Visual References:** `refs/people/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/styles/<file>`, `refs/scenes/<file>`, `channels/<cid>/sets/<file>`.
- **Structured Voice Library:** `refs/voices/<voice_id>/master_ref.wav` + `refs/voices/<voice_id>/voice_meta.json` (15 core fields + 2 FS-046 optional fields: `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `duration_sec`, `sample_rate`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `created_at`, `updated_at`), plus optional sidecars (`raw_upload.<ext>`, `qwen_prompt_{1b7,0b6}.pt`, `lora/*`, `rvc/*`).
- **Channel Aesthetics:** `channels/<cid>/aesthetics.md` (local template in `channels/knightcore/aesthetics.md`, GCS override per channel in `channels/<cid>/channel.json`).
- **Episode Manifest:** `channels/<cid>/episodes/<episode_id>/episode.json` (normalized and validated by `validate_episode_manifest`, verified by `ChannelGCSStore.validate_episode_assets_on_gcs`, persisted by `ChannelGCSStore.publish_episode_manifest`).

---

## 2. End-to-End Runtime Dataflow & Verified Part 1 Root Causes

Below is the exact runtime trace of `ep_20261228134214` (channel `red-blue-surrealism`, character `refs/people/tiniman_ortho.jpeg`, outdoor flower-field set `channels/red-blue-surrealism/sets/IMG_2609.jpg`, attached Voice Studio voice `trump` / `"dev homo"` from job `voc_20261227_195843_a3963a` with `duration_sec=5.44`, `cleanup_applied=false`, `origin=cloned_recording` / synthetic `voxcpm2` `controllable_clone`, action-only `situation="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`) showing **every exact line where Part 1 defects occurred**:

### 2.1 Root Cause Trace A — ERR-03 & ERR-05 (Unconstrained Dialogue Hallucination Under `voice_swap`)

1. **Voice Mode Inference (`channels.py:3426-3477` `resolve_clip_voice_mode`):** Because `<Subject 1>` (`tiniman_ortho.jpeg`) carries `voice_id="trump"` with `speaking=True`, `resolve_clip_voice_mode` resolves `eff_voice_mode = "voice_swap"`.
2. **Voice Swap Validation (`channels.py:3480-3771` `validate_clip_voice_swap`):** Checks single-speaker conflict (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`) and resolves `voice_swap = {"voice_id": "trump", "master_ref_gcs_path": "refs/voices/trump/master_ref.wav", ..., "ref_text": "..."}`. **Does NOT verify that the operator supplied spoken dialogue.**
3. **Unconditional `dialogue_allowed` Promotion:**
   - `episode_compiler.py:5988` (`compile_single_custom_clip`): `eff_dialogue = "dialogue_allowed" if (bound_voices or clip_dialogue_locked or eff_voice_mode == "voice_swap") else validated_dialogue`
   - `episode_compiler.py:4574` (`compile_episode_prompts`), `episode_compiler.py:4910` (`reroll_single_clip`), `episode_compiler.py:3212` (`_build_clip_ref2va_prompt`), `channels.py:4893` (`resolve_effective_clip_dialogue_mode`): ALL unconditionally force `dialogue_mode = "dialogue_allowed"` whenever `voice_mode == "voice_swap"` or `voice_swap` is present — with **ZERO empty-dialogue check** on `situation` / `premise` / `raw_prompt`!
4. **LLM Prompt Mandates Dialogue Without Banning Fabrication (`episode_compiler.py:1990-2004` `_build_dialogue_instructions`):**
   - Branch 0.5 (`eff_vmode == "voice_swap"`) injects: `VOICE-SWAP MODE ACTIVE ... Pace spoken dialogue naturally for this clip (~22-34 spoken words (2-4 natural lines/exchanges))` for a 10s (`243f`) clip.
   - `voice_swap.ref_text` is never passed to the LLM (by design in `voice_swap`, Voice Studio supplies timbre only), and the prompt lacks a hard prohibition against inventing dialogue lines not authored by the operator.
   - Result on `ep_20261228134214`: LLM fabricated 32 words of Backrooms corridor dialogue (`"Hey, stop right there! I finally found someone! The corridor behind that green tube just folded sideways..."`) to satisfy the `22-34` word pacing target.
5. **Semantic Boundary Failure (ERR-05):** Operator expected the pre-recorded Voice Studio dialogue take (`trump` / `"dev homo"`) to be spoken verbatim (`precision_override`), left `situation` action-only, and received zero backend validation error distinguishing `voice_swap` (timbre-only; write spoken lines in `situation`) from `precision_override` (exact pre-recorded Voice Studio audio via `dialogue_track.mode='voice_studio_locked'`).

### 2.2 Root Cause Trace B — ERR-04 Part (i) (`set` Defaulting to `partially_preserved` & Blind Indoor Corridor Hallucination)

1. **Set Retention Default (`visual_styles.py:1057-1160` `resolve_effective_clip_provenance`):**
   - Line 1103 (photorealistic): `"recommended_marker": "partially_preserved" if kind == "set" else "fully_preserved"`
   - Line 1157 (stylized + raw photo): `"recommended_marker": "fully_preserved" if kind == "person" else "partially_preserved"`
   - Result: `IMG_2609.jpg` (`kind == "set"`) auto-locked to `partially_preserved`, giving the LLM license to *"rebuild surfaces, geometry, and lighting in the target visual style"* (literally instructed by `visual_styles.py:1034` and `channels.py:6159`: *"rebuilt with geometry, surfaces, and lighting native to the active target visual style"*!).
2. **Validator Actively Blocked Auto-Mode `fully_preserved` on Raw Sets (`channels.py:6644-6653` `validate_ref2va_prompt`):**
   - Line 6644: `if is_stylized and kind not in ("style", "person"): if ret_info["provenance"] != "stylized" and marker == "fully_preserved": raise FilmsValidationError("INVALID_REF2VA_SCHEMA", ...)`.
   - Must be updated alongside `visual_styles.py` to `kind not in ("style", "person", "set")` so auto-mode `fully_preserved` on raw sets is valid!
3. **False-Positive High-Conflict Advisory on Raw Sets (`visual_styles.py:920-926` `resolve_effective_visual_retention`):**
   - Line 920: `elif kind != "person" and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized"):` emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
   - Once `kind == "set"` defaults to `fully_preserved` in auto mode, leaving `kind != "person"` unchanged would fire `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on **every** auto-mode stylized episode with a set reference! Must exclude `set` (i.e., `kind not in ("person", "set")`, preserving the advisory for raw `prop`/`weapon`/`vehicle` items) just as FS-046 excluded `person`.
4. **Architecture-Biased Set Prompting & Zero Set-Neutrality Guard:**
   - `episode_compiler.py:147-153` (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`): `STRICT APPEARANCE-NEUTRALITY RULE` forbids fabricated human anatomy/wardrobe but says **nothing** about forbidding fabricated indoor architecture (`corridor`, `hallway`, `backrooms`, `fluorescent panels`, `dropped ceiling`, `walls`, `linoleum`, `drywall`, `office ceiling`) over attached `set` references whose pixels the text-only compiler cannot see!
   - `episode_compiler.py:1393-1405` (`_format_ref_slot_for_llm`): formats `raw_k == "set"` as bare `set (location environment)` with zero neutrality warning (unlike `person` at lines 1407-1410).
   - `visual_styles.py:1001, 1012, 1022, 1028` (`build_default_retention_explanation`) and `channels.py:6148, 6152` (`format_ref2va_prompt`): hardcode `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"`, `"architectural context"` on `set` defaults — biasing non-architectural outdoor sets (like flower fields) toward indoor buildings!
   - `channels.py:248-266` (`PROHIBITED_FABRICATED_ANATOMY_PATTERNS`), `channels.py:3774-3835` (`find_fabricated_anatomy_terms`), and `channels.py:6934-6951` (`validate_ref2va_prompt`): only scan the 17 human-anatomy terms and do NOT reject fabricated indoor-architecture terms over attached `set` references when absent from operator `situation`/`premise`.

### 2.3 Root Cause Trace C — ERR-04 Part (ii) & R-05 (Hallucinated `room_acoustics_preset="auto"` Scanning Compiled `prompt_text`)

1. **`compile_single_custom_clip` (`episode_compiler.py:5952-5953`):**
   - `clip_scene_hint = " ".join(p for p in (situation_text, raw_prompt_text) if p)` -> clean at single-clip compile time (`subtle_room` for `ep_20261228134214`).
2. **SMOKING GUN #1 — `validate_episode_manifest` (`channels.py:9544-9559`):**
   ```python
   clip_scene_hint = " ".join(
       part
       for part in (
           str(raw_clip.get("situation") or "").strip(),
           str(manifest.get("premise") or "").strip(),
           prompt_text,  # <--- SCANS LLM-GENERATED PROMPT!
       )
       if part
   )
   clip_acoustics_resolved = resolve_room_acoustics_preset(raw_acoustics, scene_text=clip_scene_hint)
   ```
   When publishing `ep_20261228134214`, `prompt_text` contained the compiler-hallucinated `"sterile backrooms corridor"`, matching `_HALLWAY_SCENE_ACOUSTICS_RE` (`\b(?:hallway|corridor|...)\b`) and **overwriting** `room_acoustics_resolved` from `subtle_room` (`0.10` wet, `0.35s` decay) to `hallway` (`0.15` wet, `0.85s` decay)!
3. **SMOKING GUN #2 — `_validate_and_hydrate_compiled_clips` (`episode_compiler.py:3703-3706`):**
   ```python
   clip_scene_text = " ".join(
       p for p in (c_premise, str(rc.get("situation") or "").strip(), str(rc.get("detailed_description") or rc.get("prompt") or "").strip()) if p
   )
   clip_acoustics_res = resolve_room_acoustics_preset(raw_clip_acoustics, scene_text=clip_scene_text)
   ```
   Concatenates LLM-generated `rc["detailed_description"]` / `rc["prompt"]` into `clip_scene_text` during episode compilation (even when `level2_enabled=True`)!
4. **SMOKING GUN #3 — `apply_clip_post_compile_edit` (`channels.py:3994-3997`):**
   ```python
   ac_res = resolve_room_acoustics_preset(
       updated.get("room_acoustics_preset"),
       scene_text=str(updated.get("situation") or updated.get("prompt") or ""),
   )
   ```
   Falls back to compiled `updated.get("prompt")` when `situation` is absent/empty, AND does not re-resolve `"auto"` when `situation` changes in `patch` without `"room_acoustics_preset"` in `patch`.
5. **Narrow Outdoor Regex (`channels.py:244-247`):**
   `_OUTDOOR_SCENE_ACOUSTICS_RE` only matches `street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza`, missing common outdoor words like `field`, `meadow`, `flower`, `garden`, `sky`, `yard`, `lawn`, `trail`, `mountain`, `hill`, `valley`, `desert`, `open air`.

### 2.4 Root Cause Trace D — ERR-04 Part (iii) & FM-03 (Uncleaned Short Synthetic Voice Reference With Zero Hygiene Advisories)

1. In `ep_20261228134214`, `refs/voices/trump/voice_meta.json` had `duration_sec: 5.44` (`< 6.0s` FS-046 §1.2 `6–10s` target envelope), `cleanup_applied: false`, and originated from synthetic TTS (`voxcpm2` `controllable_clone`).
2. `voice_studio.py:3329-3572` (`validate_voice_meta`) enforces only the hard floor `MIN_VOICE_REF_DURATION_SEC = 3.0`, accepting `5.44s` and `cleanup_applied: false` silently.
3. `voice_studio.py:637-790` (`verify_voice_studio_reference_on_gcs`) ALREADY fetches `refs/voices/<voice_id>/voice_meta.json` into `voice_meta`, and `channels.py:12770-12826` (`_item_from_gcs_ref_meta`) ALREADY hydrates `cleanup_applied`, `duration_sec`, `origin` onto listed voice entries — yet **neither** evaluates or surfaces non-blocking `voice_ref_advisories` when a `voice_swap` reference is `< 6.0s`, `cleanup_applied is False`, or synthetic origin (`designed_voxcpm2` / `designed_qwen3`, or uncleaned synthetic clone)!
4. `channels.py:13626-13680` (`ChannelGCSStore.validate_episode_assets_on_gcs`) already calls `verify_voice_studio_reference_on_gcs` for every `voice_swap` clip during `publish_episode_manifest`, discarding `v_res["voice_meta"]` after verifying existence (`head_object`).

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

Downstream planners and implementers MUST extend these existing single-source-of-truth functions rather than writing duplicate helpers or new runtime `.py` files:

### 3.1 `platodoom/visual_styles.py`
- `resolve_effective_clip_provenance(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]]) -> Dict[str, Any]` (`L1057-1160`)
  - Returns `{provenance, stored_provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`.
  - Current `kind == "set"` branches: `L1103` (photorealistic) and `L1157` (stylized raw photo).
- `resolve_effective_visual_retention(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` (`L887-946`)
  - Returns `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, stored_provenance, provenance_override, already_in_target_style, high_conflict_advisory, advisory_message}`.
  - High-conflict advisory check at `L920`.
- `build_default_retention_explanation(kind: str, marker: str, prov_info: Optional[Mapping[str, Any]] = None, is_stylized: bool = False, *, frame_role: str = "reference") -> str` (`L949-1054`)
  - Set prose lines at `L1001, L1006, L1012, L1022, L1028, L1034, L1045, L1054`.
- `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None) -> str` (`L1224-1278`)
  - Keep `set`-only stylized episodes at `"match"` (preserves L4 VRAM budget and `test_fs046_part1:402`).

### 3.2 `platodoom/channels.py`
- Constants (`L203-266`):
  - `VALID_ROOM_ACOUSTICS_PRESETS = ("auto", "subtle_room", "hallway", "outdoor", "dry")`
  - `ROOM_ACOUSTICS_PRESET_SPECS` (`subtle_room`, `hallway`, `outdoor`, `dry`)
  - `_HALLWAY_SCENE_ACOUSTICS_RE` (`L239-242`) & `_OUTDOOR_SCENE_ACOUSTICS_RE` (`L244-247`)
  - `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L248-266`, 17 tuples — **NOTE:** `test_fs046_part1_neutral_compiler_and_voice_contracts.py:251` explicitly asserts `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`! Keep `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` at length 17 and define a separate dedicated tuple `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` so existing test assertion `L251` never breaks!)
- `resolve_room_acoustics_preset(raw: Any, *, scene_text: str = "") -> Dict[str, Any]` (`L3375-3396`)
  - Returns `{"requested_preset": req, "resolved_preset": ..., "display_label": ..., "wet_mix": ..., "highpass_hz": ..., "hf_rolloff_hz": ..., "decay_sec": ...}`.
- `resolve_clip_voice_mode(clip_or_mode=None, *, visual_references=(), voice_references=(), dialogue_track=None, voice_swap=None) -> str` (`L3426-3477`)
- `validate_clip_voice_swap(raw_voice_swap, *, visual_references, voice_mode, clip_index=None) -> Optional[Dict[str, Any]]` (`L3480-3771`)
  - Enforces `MISSING_VOICE_STUDIO_REFERENCE` and `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (`EC-05`).
- `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=(...)) -> List[Dict[str, str]]` (`L3774-3835`)
  - Model pattern for a companion `find_fabricated_set_architecture_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=(...)) -> List[Dict[str, str]]` (strip `<d>...</d>` first, exempt terms present in `allowed_source_text`, word-bounded regexes, zero substring false positives).
- `apply_clip_post_compile_edit(clip, patch, *, reason="") -> Dict[str, Any]` (`L3963-4048`)
- `resolve_effective_clip_dialogue_mode(clip, *, episode_dialogue_mode="non_verbal_only") -> str` (`L4872-4912`)
- `extract_dialogue_blocks(text: str) -> List[str]` (`L4915-4925`)
- `format_ref2va_prompt(...) -> str` (`L5496-6305`) — set default lines at `L6142-6161`.
- `validate_ref2va_prompt(...) -> Dict[str, str]` (`L6358-6954`) — auto raw-photo stylized check at `L6644-6653`; appearance-neutrality gate at `L6934-6951`.
- `validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None, require_assembled_dialogue=False, reject_stale_clips=False, enforce_appearance_neutrality=False) -> Dict[str, Any]` (`L9044-10075`) — acoustics resolution at `L9544-9574`.
- `ChannelGCSStore._item_from_gcs_ref_meta(...) -> Dict[str, Any]` (`L12700-12833`) — hydrates structured `voice_meta` onto every listed voice item (`L12770-12826`).
- `ChannelGCSStore.validate_episode_assets_on_gcs(self, manifest) -> Dict[str, Any]` (`L13552-13723`) — invokes `verify_voice_studio_reference_on_gcs` at `L13647` & `L13667`.
- `ChannelGCSStore.publish_episode_manifest(self, channel_id, manifest, *, gcs_output_prefix=None) -> Dict[str, Any]` (`L13725-13825`).

### 3.3 `platodoom/episode_compiler.py`
- `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L145-210`)
- `_format_ref_slot_for_llm(slot, r, *, visual_style=None, subject_slot=None) -> str` (`L1315-1420`)
- `_build_dialogue_instructions(dialogue_mode, voice_items=(), *, num_frames=CLIP_NUM_FRAMES, chain_from_previous=False, continuation=None, dialogue_track=None, voice_mode="native", voice_swap=None) -> str` (`L1900-2039`)
- `_build_clip_ref2va_prompt(...) -> Tuple[str, str, str, int, List[Dict[str, Any]]]` (`L3166-3476`)
- `_validate_and_hydrate_compiled_clips(...) -> Dict[str, Any]` (`L3478-3965`)
- `compile_verbatim_episode(request, *, channel_manifest=None, env=None) -> Dict[str, Any]` (`L3969-4251`)
- `compile_episode_prompts(request, *, channel_manifest=None, env=None, agy_runner_fn=None, qwen_client_fn=None, mcp_probe_fn=None) -> Dict[str, Any]` (`L4343-4726`)
- `reroll_single_clip(request, *, channel_manifest=None, env=None, agy_runner_fn=None, qwen_client_fn=None, mcp_probe_fn=None) -> Dict[str, Any]` (`L4729-5550`)
- `compile_single_custom_clip(...) -> Dict[str, Any]` (`L5787-6438`)

### 3.4 `platodoom/voice_studio.py`
- Constants: `VALID_VOICE_ORIGINS` (`L184-189`: `"designed_voxcpm2"`, `"designed_qwen3"`, `"cloned_recording"`, `"lora_trained"`), `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0` (`L274`), `MIN_VOICE_REF_DURATION_SEC = 3.0` (`L299`), `MAX_VOICE_REF_DURATION_SEC = 30.0` (`L300`).
- `resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]` (`L539-634`)
- `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path, *, rvc_model_gcs_path=None, clip_index=None) -> Dict[str, Any]` (`L637-790`)
- `validate_voice_meta(meta, *, require_timestamps=False) -> Dict[str, Any]` (`L3329-3572`)
- `VoiceStudioGCSStore.list_voices(self) -> Dict[str, Any]` (`L5830-5865`) and `VoiceStudioGCSStore.verify_voice_reference(...)` (`L6053-6065`).

---

## 4. Required Code Edits, Additions & Callers (Part 1 Scope Only)

### 4.1 Workstream 1 — Core Compiler Empty-Dialogue Guard under `voice_swap` (`ERR-03`, `ERR-05`, `FM-02`)

1. **Add Pure Shared Helper in `platodoom/channels.py`:**
   - `has_explicit_spoken_dialogue_input(text: str) -> bool` (and optional `validate_voice_swap_dialogue_present(operator_text: str, *, voice_swap: Optional[Mapping[str, Any]] = None, clip_index: Optional[int] = None) -> None`):
     - Returns `True` when `operator_text` contains:
       1. A non-empty `<d>...</d>` tag (`_DIALOGUE_BLOCK_RE`), OR
       2. Quoted speech (`"..."`, `“...”`, or standalone `'...'` containing at least 1 word character, strictly avoiding English contractions/possessives like `he's`, `don't`, `cat's`, `o'clock`), OR
       3. Explicit dialogue-directive phrasing followed by spoken text (e.g., `says:`, `shouts:`, `whispers:`, `asks:`, `replies:`, `yells:`, `dialogue:`, `line:`).
     - Returns `False` on purely physical action prose such as `"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"` or `"Character greets viewers enthusiastically."`.
     - On `False` under `voice_mode == "voice_swap"`, raises `FilmsValidationError("VOICE_SWAP_MISSING_DIALOGUE", ..., status_code=400, details={...})` containing:
       - `clip_index`, `voice_id`, `has_stored_ref_text` (bool indicating if `voice_swap.get("ref_text")` was non-empty — explicitly calling out ERR-03/ERR-05 that `voice_swap` ignores stored voice-clip words!), and
       - `recommended_actions`: `["add_spoken_dialogue_in_situation", "switch_to_precision_override", "mute_or_unlink_voice_for_silent_clip"]`.
   - **Critical Ordering Constraint:** MUST execute **AFTER** `validate_clip_voice_swap` (so `EC-05` `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` still triggers first when 2+ voices are attached, preserving `test_fs046_part1:588` and `test_fs046_part2:832`) and **BEFORE** any LLM invocation (`0` wasted `agy`/`gemini`/`qwen` calls!).
2. **Wire Across All 4 Entrypoints in `platodoom/episode_compiler.py`:**
   - `compile_single_custom_clip` (`L5946-5960`, after `validate_clip_voice_swap`): guard `clip_scene_hint` (`situation_text` + `raw_prompt_text`) when `eff_voice_mode == "voice_swap"` (covers BOTH LLM and `verbatim=True` paths).
   - `compile_episode_prompts` (`L4522-4549`, per clip after `validate_clip_voice_swap`): guard each clip's scenario text (`clip_seeds[idx-1]["text"]` or `request["clips"][idx-1]["situation"]` or `premise`) when `c_vm_i == "voice_swap"`.
   - `_validate_and_hydrate_compiled_clips` (`L3715-3725`, covering `compile_verbatim_episode` too): when `clip_voice_mode == "voice_swap"` and `not level2_enabled` (verbatim episode), guard operator's `c_premise` / `rc.get("situation")` / `rc.get("detailed_description")` / `rc.get("prompt")`.
   - `reroll_single_clip` (`L4897-4906`, after `validate_clip_voice_swap`): also honor `request.get("situation")` if passed directly; when `target_voice_mode == "voice_swap"`, guard operator text (`request.get("situation")`, `instruction`, `existing_clip.get("situation")`, `request.get("prompt")` if verbatim, `validated_draft.get("premise")`, or `existing_clip.get("prompt")` ONLY when `not level2_enabled` AND no new `situation` replaced it — wait: be careful with `test_fs046_part2:908-923` where `/reroll-clip` passes `situation: "Updated rooftop speech for clean re-compile!"` in verbatim mode; see Section 5 below!).
3. **Tighten LLM Voice-Swap Dialogue Instruction (`episode_compiler.py:1990-2004`, `_build_dialogue_instructions` Branch 0.5):**
   - Explicitly command: *"NEVER invent, fabricate, or pad extra spoken lines beyond the operator's authored dialogue in SITUATION; transcribe the operator's spoken words verbatim inside `<d>[Language] ...</d>` (do not fill word-count targets with unrequested speech)."*

### 4.2 Workstream 2 — Default `fully_preserved` Set Retention & Neutral Set Prompting (`ERR-04`, `FM-04`)

1. **`platodoom/visual_styles.py`:**
   - `resolve_effective_clip_provenance` (`L1103`): change photorealistic `"recommended_marker"` for `kind == "set"` from `"partially_preserved"` to `"fully_preserved"` (all non-style content refs default to `"fully_preserved"`).
   - `resolve_effective_clip_provenance` (`L1157`): change stylized raw-photo default from `"fully_preserved" if kind == "person" else "partially_preserved"` to `"fully_preserved" if kind in ("person", "set") else "partially_preserved"`. (Explicit `provenance_override="raw_photo"` / `keep_as_is=False` and manual `retention_mode="partially_preserved"` remain honored cleanly!)
   - `resolve_effective_visual_retention` (`L920`): change `elif kind != "person" and ...` to `elif kind not in ("person", "set") and ...` so auto-mode raw `set` photos default to `fully_preserved` with `high_conflict_advisory = None` (zero false alarm), while raw `prop`/`weapon`/`vehicle` overrides still emit `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
   - `build_default_retention_explanation` (`L1001, L1012, L1022, L1028`): replace `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"` with strictly environment-neutral phrasing (`"spatial layout, ground/sky/surface details, and lighting"`, `"spatial layout, visual elements, and lighting"`, `"spatial layout and framing"`).
2. **`platodoom/channels.py`:**
   - `validate_ref2va_prompt` (`L6644`): change `if is_stylized and kind not in ("style", "person"):` to `if is_stylized and kind not in ("style", "person", "set"):` so auto-mode raw `set` references with `fully_preserved` pass validation on stylized channels!
   - `format_ref2va_prompt` (`L6148, L6152`): remove `"architectural surfaces"` / `"architectural context"` from default set `subject_definitions` lines; use environment-neutral phrasing (`"preserving its full spatial layout, visual elements, surface details, and lighting"` / `"supplying spatial layout and environmental context"`).
   - Add `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` + `find_fabricated_set_architecture_terms(...)` (keeping `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` untouched at exact length 17!). Candidate unrequested fabricated indoor/backrooms terms (exempted whenever explicitly authored in `operator_text` OR inside `<d>...</d>`):
     - e.g. `backrooms`, `fluorescent panels`, `fluorescent lights`, `fluorescent lighting`, `fluorescent hum`, `fluorescent buzz`, `fluorescent`, `dropped ceiling`, `drop ceiling`, `ceiling tiles`, `office ceiling`, `linoleum`, `drywall`, `corridor`, `hallway`, `stairwell`, `sterile corridor`, `sterile hallway`.
     - **CRITICAL GUARD SCOPE:** Only enforce `find_fabricated_set_architecture_terms` inside `validate_ref2va_prompt` (and flat fallback in `validate_episode_manifest`) when `enforce_appearance_neutrality=True` **AND** the clip has at least one attached `set` reference (`any(e["kind"] == "set" for e in layout["entries"])`)! That prevents false positives on clips WITHOUT a set ref (e.g., `test_fs028` / `test_fs046_part1` clips that only attach a `person` ref).
     - Also double-check `test_fs046_part1` (`_make_cat_refs()` includes `living_room.png` as a `set`, and uses `"room"` / `"indoor"` in `_neutral_llm` soundscape `"quiet indoor room tone"` — so do NOT include generic `"room"` or `"indoor"` in the fabricated-corridor list; target specifically fabricated corridor/hallway/backrooms/fluorescent/ceiling/drywall/linoleum architecture!).
3. **`platodoom/episode_compiler.py`:**
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L147-153` & `L195`): extend `STRICT APPEARANCE-NEUTRALITY RULE` with a mandatory **ENVIRONMENT/SET NEUTRALITY** clause: attached `set` references (`<Picture k>`) may depict outdoor fields, nature, beaches, streets, or indoor spaces; never fabricate unrequested indoor architecture (`corridor`, `hallway`, `backrooms`, `fluorescent panels`, `ceiling tiles`, `walls`, `fluorescent hum`) from channel style prose when a `set` reference is attached; rely 100% on `<Picture k>` pixels.
   - `_format_ref_slot_for_llm` (`L1393-1405`): update `raw_k == "set"` formatter to include `[ENVIRONMENT-NEUTRAL — rely 100% on <Picture {slot}> pixels; NEVER fabricate indoor corridors, hallways, fluorescent panels, ceilings, or walls unless explicitly written by the operator]`.

### 4.3 Workstream 3 — Non-Hallucinated `room_acoustics_preset="auto"` Resolution (`ERR-04`, `R-05`, `FM-04`)

Audit of **ALL 7 call sites** of `resolve_room_acoustics_preset` across the codebase:

| # | File & Line | Function | Current `scene_text` Passed | Defect / Required Part 1 Edit |
|---|---|---|---|---|
| 1 | `platodoom/channels.py:9544-9558` | `validate_episode_manifest` | `" ".join(situation, premise, prompt_text)` | **BUG (PRIMARY ROOT CAUSE):** Remove `prompt_text` from `clip_scene_hint`! Scan ONLY operator-authored `raw_clip.get("situation")` and `manifest.get("premise")`. Also pass that clean operator-only `clip_scene_hint` into `validate_dialogue_track(..., scene_text=clip_scene_hint)` at `L9573`! |
| 2 | `platodoom/episode_compiler.py:3703-3706` | `_validate_and_hydrate_compiled_clips` | `" ".join(c_premise, rc.situation, rc.detailed_description/prompt)` | **BUG:** When `level2_enabled=True` (LLM-compiled), do NOT include LLM-generated `rc.get("detailed_description")` or `rc.get("prompt")`! Use ONLY operator-authored `c_premise` and `rc.get("situation")` (include `rc.get("detailed_description")`/`prompt` ONLY when `not level2_enabled` i.e. verbatim operator-written text, and even then only if `situation`/`c_premise` is empty). Pass the same clean `clip_scene_text` to `validate_dialogue_track` at `L3733`. |
| 3 | `platodoom/channels.py:3994-3997` | `apply_clip_post_compile_edit` | `str(updated.get("situation") or updated.get("prompt") or "")` | **BUG:** Never fall back to compiled Ref2VA `updated.get("prompt")` when `situation` is empty (use `str(updated.get("situation") or "")`, or only fall back if `not is_ref2va_prompt(prompt)`). Also re-resolve `room_acoustics_resolved` when `"situation" in patch` and current `room_acoustics_preset == "auto"`. |
| 4 | `platodoom/episode_compiler.py:4903-4906` | `reroll_single_clip` | `" ".join(instruction, existing_clip.situation, validated_draft.premise)` | Clean (operator-only); also include `request.get("situation")` if present. Downstream `validate_episode_manifest` (`L5539`) will stop corrupting it once #1 is fixed. |
| 5 | `platodoom/episode_compiler.py:5952-5953` | `compile_single_custom_clip` | `" ".join(situation_text, raw_prompt_text)` | Clean (operator-only). Note: if `raw_prompt_text` is empty (normal LLM path), scans strictly `situation_text`. |
| 6 | `platodoom/channels.py:4690` | `validate_dialogue_track` | caller's `scene_text` | Clean once callers #1 & #2 pass operator-only text. |
| 7 | `platodoom/dialogue_assembler.py:1504` | `ensure_episode_dialogue_tracks_assembled` | `str(clip.get("situation") or clip.get("prompt") or "")` | **DEFERRED (Part 3 / out-of-scope file)** — document for follow-up; safe whenever `clip["situation"]` is populated. |

Additionally in `platodoom/channels.py:244-247` (`_OUTDOOR_SCENE_ACOUSTICS_RE`) and `resolve_room_acoustics_preset` (`L3375-3396`):
- Expand `_OUTDOOR_SCENE_ACOUSTICS_RE` to cover open-air natural settings (`field`, `meadow`, `flower`, `garden`, `yard`, `lawn`, `hill`, `mountain`, `valley`, `desert`, `open\s+air`, `sky`, `trail`) while preserving all existing matches (`street`, `alley`, `park`, `beach`, `forest`, `outdoor`, `outdoors`, `outside`, `rooftop`, `courtyard`, `plaza`) and ensuring `auto` with no explicit keyword in operator text ALWAYS resolves deterministically to `subtle_room` (`wet_mix=0.10, decay_sec=0.35`), never `hallway` (`0.85s`).
- Preserve exact backward-compatible signature `resolve_room_acoustics_preset(raw: Any, *, scene_text: str = "") -> Dict[str, Any]` (optional extra kwargs like `has_set_ref` must default cleanly if added).

### 4.4 Workstream 4 — Voice-Reference Hygiene Advisories (`ERR-04`, `FM-03`)

1. **Add Pure Shared Helper in `platodoom/voice_studio.py`:**
   - Constant: `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC: float = 6.0` (matching FS-046 §1.2 `6–10s` cleaned master-reference envelope and `TRANSCRIPT_SANITY_MIN_DURATION_SEC`).
   - Function: `evaluate_voice_reference_hygiene(voice_meta: Optional[Mapping[str, Any]], *, voice_id: Optional[str] = None, rvc_model_gcs_path: Optional[str] = None, clip_index: Optional[int] = None) -> List[Dict[str, Any]]`:
     - Strictly **non-blocking** (never raises!).
     - When `rvc_model_gcs_path` (explicit or from `voice_meta`) is present, zero-shot master-ref warnings can either be skipped or labeled informational since a trained RVC model is bound (verify desired policy in planning; flagging `< 6.0s` / uncleaned on zero-shot refs is the primary ERR-04 case!).
     - Inspects `voice_meta`:
       1. **`VOICE_REF_SHORT_DURATION`**: `duration_sec` is a finite number `< 6.0` (`RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC`) — explains zero-shot voice conversion performs best with a `6–10s` master reference (current: `{duration_sec:.2f}s`).
       2. **`VOICE_REF_NOT_CLEANED`**: `cleanup_applied is False` — recommends running Voice Studio Audio Hygiene (`voice_cleanup`: dereverb + denoise + normalize) on the master voice reference before zero-shot voice swap.
       3. **`VOICE_REF_SYNTHETIC_ORIGIN`** (optional / when `origin in ("designed_voxcpm2", "designed_qwen3")` or uncleaned synthetic take): informs operator that synthetic TTS master references without Audio Hygiene cleanup or `< 6.0s` duration may lower zero-shot conversion likeness.
     - Each advisory item carries structured fields: `{"code": ..., "severity": "warning", "voice_id": ..., "clip_index": ..., "message": ..., "details": {"duration_sec": ..., "cleanup_applied": ..., "origin": ...}}`.
2. **Surface Cleanly Across Storage & Publish Paths (`platodoom/voice_studio.py` & `platodoom/channels.py`):**
   - `verify_voice_studio_reference_on_gcs` (`voice_studio.py:775-790`): compute and attach `"voice_ref_advisories": evaluate_voice_reference_hygiene(voice_meta, voice_id=vid, rvc_model_gcs_path=eff_rvc_path, clip_index=clip_index)` in the returned dict!
   - `ChannelGCSStore._item_from_gcs_ref_meta` (`channels.py:12770-12826`): for structured voices (`structured_voice_id`), attach `"voice_ref_advisories": evaluate_voice_reference_hygiene(vmeta, voice_id=structured_voice_id, rvc_model_gcs_path=vmeta.get("rvc_model_gcs_path"))` onto each voice dict returned by `list_reference_files(include_voices=True)` (which ALSO automatically populates `VoiceStudioGCSStore.list_voices()` and `get_voice()` AND Episode Studio's `/api/channels/<cid>/references`!).
   - `ChannelGCSStore.validate_episode_assets_on_gcs` (`channels.py:13626-13723`): collect all non-blocking `voice_ref_advisories` returned by `verify_voice_studio_reference_on_gcs` for `voice_swap` clips (tagging `clip_index`) and include `"voice_ref_advisories": collected_advisories` in the return dict (`{"ok": True, "verified_count": ..., "assets": ..., "voice_ref_advisories": ...}`).
   - `ChannelGCSStore.publish_episode_manifest` (`channels.py:13805-13825`): include `"voice_ref_advisories": list(verified_assets.get("voice_ref_advisories") or [])` in the return dict (additive key, 100% backward compatible with all existing callers!).
   - Optional compiler-level surfacing (`episode_compiler.py:compile_single_custom_clip`): if the caller passes voice metadata (e.g. `voice_swap` includes optional `duration_sec`/`cleanup_applied`/`origin` metadata or `voice_ref_meta`), surface `"voice_ref_advisories": [...]` on the compile response without requiring GCS I/O during compilation!

---

## 5. Legacy Test Impact Matrix (Exact Files & Line Numbers)

Changing (a) `kind == "set"` default from `partially_preserved` -> `fully_preserved` (with `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` scoped to non-person/non-set raw photos) and (b) enforcing the `voice_swap` empty-dialogue guard directly affects these **exact** existing test assertions:

### 5.1 Part 1 & Core Test Files (Update Cleanly in Part 1)

| Test File | Exact Lines | Legacy Expectation | Required Alignment |
|---|---|---|---|
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L214** (`_neutral_llm`) | Hardcodes `<Subject 3> (appears in [Shot 1]): partially_preserved` for `set` ref (`retention_mode` omitted -> `auto`). | Update `<Subject 3>` mock line to `fully_preserved`. |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L384-392** (`TestGroup2`) | Asserts `resolve_effective_visual_retention(set_ref, ps2)["locked_marker"] == "partially_preserved"` and `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on `set_ref` locked to `fully_preserved`. | Update `set_ref` default assertion to `"fully_preserved"` with `high_conflict_advisory is None`; test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on a raw `prop` (`cat_tower.png`) locked to `fully_preserved` instead, AND assert manual `set_ref` downgrade to `partially_preserved` works cleanly! |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L511** (`TestGroup3`) | Calls `compile_single_custom_clip` with `cat_with_voice` (`voice_mode="voice_swap"`) and action-only `situation="Character greets viewers enthusiastically."` (no explicit spoken words!). | Update `situation` to include explicit spoken words (e.g. `'Character greets viewers and says, "Welcome back to the studio."'`) AND add dedicated new FS-047 tests proving action-only `situation` under `voice_swap` fails fast with `VOICE_SWAP_MISSING_DIALOGUE`! |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L251** (`TestGroup1`) | Asserts `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`. | **DO NOT modify length of `PROHIBITED_FABRICATED_ANATOMY_PATTERNS`**; add a separate `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` constant. |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L1292-1315** (`TestGroup6`) | Enforces exact 183-entry `RUNTIME_BUNDLE_MANIFEST` parity and `<= 500 ms` cold import with zero eager ML/DSP imports. | Must continue passing untouched (**ZERO new runtime `.py` files**). |
| `tests/test_fs030_visual_retention_controls.py` | **L189, L191, L200, L204-209** (`test_02`) | Asserts `kind="set"` auto-locks to `partially_preserved` (both `photo_vs` and `ps2_vs`) and `raw_set_forced` triggers `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. | Update `set` auto assertions to `fully_preserved` (with `high_conflict_advisory is None`) and test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using a raw `weapon`/`prop` (`sword.png`, `provenance="raw_photo", retention_mode="fully_preserved"`). |
| `tests/test_fs030_visual_retention_controls.py` | **L376-389** (`test_03`) | Uses `kind="set", provenance="raw_photo", retention_mode="auto"` to verify `validate_ref2va_prompt` rejects auto-mode raw photo `fully_preserved` under stylization. | Switch fixture to `kind="prop"` or `kind="weapon"` (`sword.png`, `provenance="raw_photo", retention_mode="auto"`), which still auto-locks to `partially_preserved` under stylization! |
| `tests/test_fs038_part1_compiler_and_studio.py` | **L759, L787** | Hardcodes `<Subject 3>` (`kind="set"`) as auto-locking to `partially_preserved` (L759 expects `fully_preserved` on set to be WRONG; L787 `_dropping_llm` returns `partially_preserved` for set). | Update L759 to use `partially_preserved` as the WRONG marker for `set` (since set now auto-locks to `fully_preserved`) and L787 to `fully_preserved`. |
| `tests/test_fs038_part1_compiler_and_studio.py` | **L1045-1059** | Tests `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using `kind="set"` (`IMG_2608.jpg`). | Update test fixture to raw `prop`/`weapon` (e.g. `kind="prop"`) for `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`, and add assertion that raw `set` auto-locks to `fully_preserved` with `None` advisory (note: `L1173, L1266` test JS in `films.py` — deferred to Part 2!). |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | **L1322, L1586** | Mock LLM returns `<Subject 3>: partially_preserved` for courtyard `set` ref (`self.refs[2]`, `retention_mode` omitted -> `auto`). | Update `<Subject 3>` mock lines to `fully_preserved`. |
| `tests/test_scenes_sets_unification.py` | **L128** | Hardcoded prompt writes `<Subject 1>: partially_preserved` for `refs/scenes/dyckman.png` (`kind="set"`, `retention_mode` omitted -> `auto`). | Update L128 to `fully_preserved` (or explicitly set `retention_mode="partially_preserved"` on the ref). |

### 5.2 Cross-Part Handoff Awareness (Deferred to Part 2 — DO NOT EDIT `platodoom/films.py` in Part 1!)

- `platodoom/films.py:10843-10875` (`resolveEffectiveVisualRetentionJS`): still has `else if (kind === "set") autoMarker = "partially_preserved";` and `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` for `set`. Part 2 will sync this JS mirror (along with `tests/test_fs046_part2_studio_voice_swap_ui.py:690-691` and `tests/test_fs038_part1_compiler_and_studio.py:1173, 1266`).
- `platodoom/films.py:11187-11200` (`resolveRoomAcousticsPresetJS`): JS mirror of `_OUTDOOR_SCENE_ACOUSTICS_RE` & `resolve_room_acoustics_preset`. Note `tests/test_fs046_part2_studio_voice_swap_ui.py:714-717` compares JS vs Python on `"Two characters chat in a bedroom."`, `"Walking down a concrete hallway."`, `"Standing in a rainy street alley."`, and `"Echoing cathedral"` (dry) — all 4 continue matching 100% identically!
- `tests/test_fs046_part2_studio_voice_swap_ui.py:908-923`: calls `/api/channels/knightcore/reroll-clip` with `voice_mode: "voice_swap"`, `level2_enabled: False` (`verbatim`), and `situation: "Updated rooftop speech for clean re-compile!"` (no quotes / no `<d>`). **Be aware:** `films.py:31523-31529` overwrites `body["prompt"] = sit_str` when `level2_enabled=False`! If Part 1 enforces `VOICE_SWAP_MISSING_DIALOGUE` on verbatim `reroll_single_clip` when `situation` has no quotes/`<d>`, Part 2's `test_fs046_part2:914` will need updating in Part 2 (or should be flagged explicitly to Part 2).
- `platodoom/dialogue_assembler.py:1504` (`ensure_episode_dialogue_tracks_assembled`): still falls back to `clip.get("prompt")` if `clip.get("situation")` is empty. Deferred to Part 3.

---

## 6. Verification Checklist for Downstream Part 1 Implementer

1. **Unit & Integration Suites:**
   - `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` (existing + new FS-047 Part 1 tests covering `VOICE_SWAP_MISSING_DIALOGUE`, `set -> fully_preserved`, fabricated indoor corridor/fluorescent rejection over attached `set` refs, non-hallucinated `room_acoustics_preset='auto'` across `validate_episode_manifest` / `_validate_and_hydrate_compiled_clips` / `apply_clip_post_compile_edit`, and `voice_ref_advisories` for `< 6.0s` / `cleanup_applied=False` / synthetic origin).
   - `tests/test_fs030_visual_retention_controls.py`
   - `tests/test_fs038_part1_compiler_and_studio.py` (Python backend tests; note JS harness test at `L1266` depends on `films.py` which is Part 2)
   - `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`
   - `tests/test_scenes_sets_unification.py`
   - `tests/test_fs028_visual_styles_and_zero_lora.py`
   - `tests/test_fs031_per_clip_dialogue_controls.py`
2. **Exact Repro Regression Test (`ep_20261228134214` Mirror):**
   - Channel `red-blue-surrealism` (stylized), `<Subject 1>` = `tiniman_ortho.jpeg` (`voice_id="trump"`), `<Subject 2>` = `IMG_2609.jpg` (`kind="set"`, raw outdoor photo), action-only `situation="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`:
     1. `compile_single_custom_clip` fails fast BEFORE LLM call with `VOICE_SWAP_MISSING_DIALOGUE` (`0` LLM calls), guiding operator to write spoken lines OR switch to `precision_override` OR mute/unlink voice.
     2. Adding explicit spoken dialogue (e.g. `says, "Tremendous flower field!"`) compiles cleanly: `<Subject 2>` (`IMG_2609.jpg`) locks to `fully_preserved` with zero false advisory; any rogue LLM output injecting `"sterile backrooms corridor"` or `"overhead fluorescent panels"` over the attached `set` ref fails fast; `validate_episode_manifest` resolves `room_acoustics_preset="auto"` to `outdoor` / `subtle_room` (NEVER `hallway`!); and `publish_episode_manifest` surfaces non-blocking `voice_ref_advisories` when `refs/voices/trump/voice_meta.json` has `duration_sec=5.44` (`< 6.0s`) and `cleanup_applied=False`.
3. **Scope & Hygiene Gates:**
   - `git diff --name-only` touches ONLY Part 1 files (`platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, and Part 1 tests).
   - Zero new runtime `.py` files; 183-entry `RUNTIME_BUNDLE_MANIFEST` parity passes; cold import `<= 500 ms` with zero eager third-party imports.

