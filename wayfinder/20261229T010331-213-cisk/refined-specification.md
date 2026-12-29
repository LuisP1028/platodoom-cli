# Refined Specification (Auto-Bridged Stage 1 for FS-047 Part 3 Run `20261229T010331-213-cisk`)

## Active FS-047 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261229T010331-213-cisk/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261229T010331-213-cisk/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all 3 MiniMax-H3 Episode notebooks, `platodoom/films_colab.py` & Part 3 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261229T010331-213-cisk` for human review, merge to `main`, and live Colab L4 A/B verification (§7.2).

## FS-047 PART 3 OF 3 Governance, Authentic Seed-VC v2.0 Speech Mode & Truthful Telemetry Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). ZERO custom handrolled audio DSP filters or DiT sampler forks; ZERO mislabeling v1.0 models as `seed_vc_v2`; ZERO hardcoded singing-mode `f0_condition=True` on spoken dialogue; ZERO pip dependency downgrades that break Colab PyTorch/ComfyUI/transformers; preserve exact cell counts (`Engine=7, Turbo8=6, Batch=6`), `"outputs": []`, valid AST, zero secrets, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone`.
- **STRICT PART 3 SCOPE ONLY (`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `platodoom/films_colab.py` & Part 3 pytest suites):**
  - **IN SCOPE (ERR-01, ERR-02, ERR-04 [Stage 3 reverb], ERR-06 [preflight & truthful telemetry], R-01..R-03, R-06, FM-01, FM-06):**
    1. **Replace Mislabeled `billwuhao/ComfyUI_Seed-VC` (v1.0) With Authentic `Plachtaa/seed-vc` v2.0 Speech Mode (All 3 Episode Notebooks — ERR-01, ERR-02, R-01..R-03, FM-01):**
       - Remove `billwuhao/ComfyUI_Seed-VC` cloning, `SeedVCRun` node wiring, v1.0 checkpoint downloads (`DiT_seed_v2_uvit_whisper_*`), and every hardcoded `"f0_condition": True` from ALL 3 episode notebooks.
       - Install official upstream `Plachtaa/seed-vc` (`https://github.com/Plachtaa/seed-vc.git`) cleanly in Cell 2 alongside minimal non-destructive runtime dependencies (`hydra-core`, `omegaconf`, `munch`, `librosa`, `soundfile`, `einops` — NEVER pinning old `torch==2.4.0` or `transformers==4.46.3` from Seed-VC's raw `requirements.txt`!), plus idempotent PyTorch >= 2.6 `weights_only=False` / `soundfile` compatibility patching where required.
       - Download/verify authentic Seed-VC v2.0 checkpoints (`Plachta/Seed-VC`: `v2/cfm_small.pth`, `v2/ar_base.pth`; `Plachta/ASTRAL-quantization`: `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`; `funasr/campplus`: `campplus_cn_common.bin`; plus vocoder/content models required by `configs/v2/vc_wrapper.yaml`).
       - Execute Voice Swap deterministically across ALL 3 notebooks: (Stage 1) ComfyUI `VocalRemovalNode` (Mel-Band RoFormer FP16) -> isolated vocal + 100% untouched residual Foley + EC-04 `assert_vocal_stem_audible` gate -> (Stage 2) for zero-shot voices, run authentic `Plachtaa/seed-vc` v2.0 (`configs/v2/vc_wrapper.yaml`, `f0_condition=False`, `convert_style=True`, `length_adjust=1.0`, `diffusion_steps=30`, `intelligibility_cfg_rate=0.7`, `similarity_cfg_rate=0.7` — immediately unloading & freeing CUDA cache afterward so peak swap VRAM stays `<= 4.5 GB`), OR for trained `RVC v2` voices, run `LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode` -> (Stage 3) ComfyUI `WASAudioReverb` (honoring Part 1's non-hallucinated `room_acoustics_resolved` preset with `tail=0.0`) -> (Stage 4) stock ComfyUI `AudioMerge(add)` onto the 100% untouched residual Foley + `AudioAdjustVolume(-1 dB)` + headroom limiter (`<= -1.0 dBFS`) & A/V parity check (`|audio_dur - video_dur| <= 0.10 s`).
       - Handle optional per-voice `pitch_shift_semitones` cleanly without enabling singing-mode `f0_condition=True`, and guarantee exact duration parity between Stage 1 isolated vocal and Stage 2 converted vocal before Stage 3–4 ComfyUI remix.
       - Preserve opt-in `Precision Override` (hard audio latent lock + Stage 3 reverb + ambient bed), FS-042 `39f`/`51m` chained continuations (`0.000 ms` drift), and FS-045 warm cross-channel batch isolation completely intact.
    2. **Fail-Fast Seed-VC v2.0 Preflight & Truthful Engine/Checkpoint Telemetry (All 3 Notebooks + `platodoom/films_colab.py` — ERR-01, ERR-06, FM-06):**
       - Cell 2 preflight (`verify_comfyui_and_node_packs_preflight`) verifies `Plachtaa/seed-vc` (`configs/v2/vc_wrapper.yaml` and `modules/v2/vc_wrapper.py`) on disk in `<= 5 s` before weight downloads; Cell 4 server preflight verifies required ComfyUI nodes (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`) without requiring removed `SeedVCRun`.
       - Persist truthful Stage 2 provenance in `relay_meta.json` and structured logs: `voice_swap_engine` (`'seed_vc_v2_official'` vs. `'rvc_v2'`), `voice_swap_checkpoints` (`['v2/cfm_small.pth', 'v2/ar_base.pth']` or RVC `.pth`), `f0_condition: False`, `convert_style: True`, `room_acoustics_preset`, `voice_ref_duration_sec`, and `voice_ref_cleanup_applied` — failing fast if authentic v2.0 checkpoints are absent rather than falling back to v1.0.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/batch_queue.py`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{1,2}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks, `platodoom/films_colab.py`, and Part 3 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py` verifying across ALL 3 notebooks (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) via valid JSON/AST parsing + executed helper/graph functions: (1) zero references to `billwuhao/ComfyUI_Seed-VC`, `DiT_seed_v2_uvit_whisper_`, `SeedVCRun`, or hardcoded `f0_condition=True` exist in any of the 3 notebooks; (2) authentic `Plachtaa/seed-vc` v2.0 repo, `configs/v2/vc_wrapper.yaml`, `v2/cfm_small.pth`, `v2/ar_base.pth`, `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`, `campplus_cn_common.bin`, `f0_condition=False`, and `convert_style=True` are wired cleanly with fail-fast preflight; (3) Stage 1 (`VocalRemovalNode`) -> Stage 2 (Seed-VC v2.0 OR trained RVC v2) -> Stage 3 (`WASAudioReverb`) -> Stage 4 (`AudioMerge` + `AudioAdjustVolume`) executes cleanly with mocked ComfyUI + Seed-VC v2 runner, exact VRAM offload/unload, A/V parity & headroom checks, and truthful `relay_meta.json` provenance fields; (4) exact cell counts `(Engine=7, Turbo8=6, Batch=6)`, `"outputs": []`, valid Python AST, zero secrets, and 5-notebook watermark parity remain intact — plus update `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` (evolving legacy `SeedVCRun` assertions to authentic Seed-VC v2.0) and keep `tests/test_fs042_part3_colab_relay_engine.py` and `tests/test_fs043_part4_colab_audio_guided_rendering.py` 100% green.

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
# Codebase & Dataflow Map — FS-047 Part 3 of 3 (Colab Episode Notebooks, Authentic Upstream `Plachtaa/seed-vc` v2.0 Speech Mode, Stage 3 Acoustics Parity & Truthful Telemetry/Preflight)

**Run ID:** `20261229T010331-213-cisk`  
**Branch:** `agent/codebase-mapper-20261229T010331-213-cisk`  
**Specification Anchors:** `functional_specification_047.md` (Part 3 scope: `ERR-01`, `ERR-02`, `ERR-04` [Stage 3 reverb & notebook acoustics parity], `ERR-06` [truthful telemetry & preflight], `R-01..R-03`, `R-06`, `FM-01`, `FM-06`), `functional_specification_046.md` (§1.3, §3.2–§3.4, §6, §7), `docs/voice_cloning_and_minimax_h3_research.md`, and `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`).

---

## 1. Partition Scope & Strict File Boundaries

### In-Scope Targets (FS-047 Part 3 of 3)
1. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` — 8-step Turbo default, 6 cells)
2. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}` — 20-step Stock Base / 30-step Realism, 7 cells)
3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}` — warm FIFO drainer, 6 cells)
4. `platodoom/films_colab.py` (Colab notebook stamping, staging preflight & staging summary)
5. `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` (evolve `ComfyUI_Seed-VC` / `SeedVCRun` / `REQUIRED_VOICE_SWAP_NODES` / `f0_condition` hooks for authentic `Plachtaa/seed-vc` v2.0 while preserving all non-conflicting FS-046 Part 3 invariants) + new dedicated FS-047 Part 3 verification test suite (e.g., `tests/test_fs047_part3_seed_vc_v2_and_telemetry.py`).

### Strictly Out-of-Scope (DO NOT EDIT — Part 1 Merged on `main`, Part 2 Disjoint)
- `platodoom/films.py` (FS-047 Part 2 — already merged at `af1b2f3`)
- `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py` (FS-047 Part 1 — already merged at `813706c`)
- `platodoom/dialogue_assembler.py`, `platodoom/batch_queue.py`
- `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
- `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`
- **Repo Hygiene Invariant:** Zero `*custom_nodes*` files may ever exist inside the git repository (`test_fs046_part3_colab_voice_swap_and_hard_lock.py:1283` and `test_fs042_part3_colab_relay_engine.py:427` assert `list(REPO_ROOT.rglob("*custom_nodes*")) == []`).

---

## 2. Current Project Shape, Notebook Layout & Entry Points

### Active Entry Points
- **Local Colab Stager (`platodoom/films_colab.py`):**
  - `build_configured_episode_notebook_dict(...)` (`L1015-L1181`) — loads `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`turbo_8step`) or `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`base_20step`, `base_30step`, `realism_30step`), stamps `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `SCHEDULER`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`), enforces zero hardcoded secrets.
  - `_align_manifest_for_target_profile(...)` (`L1229-L1300`) — aligns `render_profile`, strips `r34l1sm` on talking clips (`voice_swap`, `precision_override`, `dialogue_allowed`), clears legacy `voice_references` on `voice_swap`/`precision_override`.
  - `stage_episode_colab_notebook(...)` (`L1303-L1616`) — publishes or loads `episode.json` from `{GCS Single Source of Truth}`, validates GCS assets via `store.validate_episode_assets_on_gcs(...)` (fail-fast `MISSING_VOICE_STUDIO_REFERENCE`), writes `0o600` local `.ipynb` + GCS backup + optional Drive launcher shell, returns staging summary (`voice_modes_summary`, `ref_image_max_edge_px`, `precision_override_turbo_advisory`).
  - `build_configured_batch_notebook_dict(...)` (`L3369-L3519`) & `stage_batch_colab_notebook(...)` (`L3584-L3759`) — stamps and stages `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`).

### Exact 5-Notebook Cell Structure & Watermark Invariants
All 5 tracked MiniMax-H3 notebooks have hard cell-count and watermark-parity assertions across 6 existing regression test suites (`test_fs038_part2`, `test_fs038_part3`, `test_fs042_part3`, `test_fs042_part4`, `test_fs043_part4`, `test_fs046_part3`):

| Notebook | In Scope? | Exact Cells | Cell Roles | Watermark Cell (`_apply_platodoom_watermark_standalone`) |
|---|---:|---:|---|---|
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | **YES** | **6** | C0 Markdown, C1 GCS+GPU, C2 Install+Preflight+Precision, C3 HF Downloads, C4 ComfyUI Launch+Preflight, C5 Render+VoiceSwap+Watermark+Packaging | Cell 5 (L6279) |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | **YES** | **7** | C0 Markdown, C1 GCS+GPU, C2 Install+Preflight+Precision, C3 HF Downloads, C4 ComfyUI Launch+Preflight, C5 Render+VoiceSwap, C6 Stitch+Watermark+Packaging | Cell 6 (L301) |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | **YES** | **6** | C0 Markdown, C1 GCS+OCC Queue+Packaging+Watermark+GPU, C2 Install+Preflight+Precision, C3 HF Downloads, C4 ComfyUI Launch+Preflight, C5 FIFO Drain+Render+VoiceSwap+Stitch | Cell 1 (L1486) |
| `notebooks/MiniMax_H3_Character_Swap.ipynb` | NO | **6** | Character Swap Direct Studio | Cell 5 |
| `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | NO | **6** | Character Swap FIFO Batch | Cell 1 |

### Local Test Runner Environment (Verified Empirically)
- `/opt/homebrew/bin/python3` lacks `numpy` (`ModuleNotFoundError: No module named 'numpy'` when executing Cell 5 AST extractions).
- `/opt/anaconda3/bin/python3` (Python 3.12 with `numpy`, `Pillow`, `ffmpeg`/`ffprobe` on `PATH`) passes the current baseline `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` cleanly (`Ran 6 tests in 22.040s — OK`).

---

## 3. End-to-End Runtime Dataflow & Storage Schema

### Upstream Manifest & Asset Inputs in `{GCS Single Source of Truth}` (Produced by Part 1 & Part 2)
1. **Episode Manifest (`channels/<cid>/episodes/<ep_id>/episode.json`):**
   - Top-level: `channel_id`, `episode_id`, `render_profile`, `ref_image_size`, `ref_image_max_edge_px` (`<= 1536`), `video_spec`.
   - Per-clip (`clips[i]`):
     - `voice_mode`: `"voice_swap" | "precision_override" | "legacy_timbre" | "native"`
     - `situation`: operator-authored plain-English scene description (Part 1 authoritative source for `room_acoustics_preset="auto"`).
     - `room_acoustics_preset`: `"auto" | "subtle_room" | "hallway" | "outdoor" | "dry"`
     - `room_acoustics_resolved`: `{"requested_preset", "resolved_preset", "display_label", "wet_mix", "highpass_hz", "hf_rolloff_hz", "decay_sec"}`
     - `voice_swap` (validated by `platodoom/channels.py:3582-3931`):
       - `voice_id`, `master_ref_gcs_path` (`refs/voices/<voice_id>/master_ref.wav`), `character_ref`, `subject_slot`, `speaker_tag`, `language`, `ref_text`, `pitch_shift_semitones` (`float | None`, `[-12, +12]`), `rvc_model_gcs_path` (`str | None`), `voice_ref_advisories` (list of Part 1 hygiene advisory dicts: e.g., `VOICE_REF_TOO_SHORT`, `VOICE_REF_UNCLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`).
2. **Voice Library Assets (`refs/voices/<voice_id>/`):**
   - `master_ref.wav` — target voice reference WAV (verified via `head_object` at both local staging and Colab clip prep; fails fast `MISSING_VOICE_STUDIO_REFERENCE` if missing/empty).
   - `voice_meta.json` — optional metadata hydrated in Colab (`ref_text`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `duration_sec`, `cleanup_applied`, `origin`).
   - Optional trained RVC v2 checkpoint (`refs/voices/<voice_id>/<model>.pth`).

### Current Colab Voice-Swap Dataflow (Showing Exact Part 3 Defect Injection Points)
```
episode.json + refs/voices/<id>/{master_ref.wav, voice_meta.json}
  │
  ▼  Cell 2: Setup & Pre-Download Preflight (<= 5s)
  │   [DEFECT ERR-01] Clones SEED_VC_NODE_REPO = billwuhao/ComfyUI_Seed-VC into ComfyUI/custom_nodes/ComfyUI_Seed-VC
  │   [DEFECT ERR-01] patch_seed_vc_compat patches v1.0 files; verify_comfyui_and_node_packs_preflight checks custom_nodes/ComfyUI_Seed-VC
  │
  ▼  Cell 3: HF Weight Downloads (re-asserts Cell 2 preflight before hf_hub_download)
  │
  ▼  Cell 4: Launch ComfyUI (--cache-none) & Server Preflight (<= 5s)
  │   [DEFECT ERR-01] REQUIRED_VOICE_SWAP_NODES (8) requires "SeedVCRun" (v1.0 wrapper)
  │
  ▼  Cell 5: Per-Clip Asset Staging
  │   - resolve_room_acoustics_nb(seg_clip)
  │     [DEFECT ERR-04] Fallback when room_acoustics_resolved absent still scans `cl.get("prompt")` (compiled prose)
  │                     and lacks Part 1 expanded outdoor tokens (field|meadow|flowers?|garden|yard|lawn|...)
  │   - resolve_clip_voice_swap_spec -> verify_and_stage_voice_swap_assets
  │     [DEFECT ERR-06] Does not capture master_ref duration_sec / cleanup_applied / voice_ref_advisories into telemetry
  │     [GAP] compute_voice_swap_spec_hash has no stage2 backend version salt (stale broken v1.0 checkpoints could be reused!)
  │
  ▼  Cell 5: MiniMax-H3 Native Zero-Audio-Ref Acting Render (zero ref_audios, zero Realism LoRA on talking clips)
  │
  ▼  Cell 5: execute_post_render_voice_swap_clip(...)
  │   1. Extract lossless 32 kHz stereo FLAC from rendered MP4 (or copy relay FLAC) -> stage in ComfyUI/input/
  │   2. offload_minimax_vram_for_voice_swap(COMFY_URL) -> POST /free (evicts ~18-21 GB MiniMax-H3)
  │   3. Stage 1 (ComfyUI): build_voice_swap_stage1_separation_graph -> VocalRemovalNode (MelBandRoformer_fp16.safetensors)
  │      -> isolated vocal FLAC + untouched residual Foley FLAC
  │   4. EC-04 Energy Gate: assert_vocal_stem_audible(vocal_fp) -> fail fast VOICE_SWAP_EMPTY_VOCAL_STEM
  │   5. Stage 2 (Zero-Shot vs RVC v2):
  │      - If rvc_model_filename set: ComfyUI LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode (OK, RVC v2)
  │      - If rvc_model_filename is None (DEFAULT):
  │        [DEFECT ERR-01] ensure_seed_vc_weights_downloaded fetches 19 v1.0 files (DiT_seed_v2_uvit_whisper_*, rmvpe.pt, 44k BigVGAN)
  │        [DEFECT ERR-01] build_voice_swap_stage2_to_4_graph invokes SeedVCRun (v1.0) while labeling engine="seed_vc_v2"
  │        [DEFECT ERR-02] Hardcodes "f0_condition": True (singing voice pitch-lock mode!)
  │   6. Stage 3 (ComfyUI): build_room_acoustics_reverb_inputs -> WASAudioReverb (tail=0.0)
  │   7. Stage 4 (ComfyUI): AudioMerge(add, converted+reverb, residual_foley) -> AudioAdjustVolume(-1 dB) -> SaveAudioAdvanced(flac)
  │   8. Host FFmpeg limiter (alimiter=limit=0.851138:level=false) + exact sample trim/pad + verify_output_audio_quality_and_parity
  │
  ▼  Cell 5: Checkpoint Upload & Telemetry Persistence
      - GCS upload clip_NN.mp4 (standalone) or relay/clip_NN_{video.mp4,audio.flac,tail_*.safetensors} (chain)
      - record_clip_relay_meta(...) -> writes `relay/relay_meta.json` or `draft_relay/relay_meta.json`
        [DEFECT ERR-06] Omits Stage 2 authentic engine/repo/checkpoint list, f0_condition/convert_style/speech-mode params,
                        Stage 3 resolved room acoustics & WASAudioReverb params, voice reference hygiene/advisories,
                        elapsed/VRAM/audio metrics, and explicit live perceptual sign-off status!
```

---

## 4. Verified Primary-Source Upstream `Plachtaa/seed-vc` v2.0 Runtime Contract

Directly verified from `https://github.com/Plachtaa/seed-vc` (`main`) and Hugging Face API (`Plachta/Seed-VC`, `Plachta/ASTRAL-quantization`, `funasr/campplus`, `facebook/hubert-large-ll60k`, `nvidia/bigvgan_v2_22khz_80band_256x`):

### 4.1 Exact Official Repository & Architecture (`configs/v2/vc_wrapper.yaml`, `modules/v2/vc_wrapper.py`)
- **Upstream Repository:** `https://github.com/Plachtaa/seed-vc.git` (cloned outside ComfyUI custom nodes, e.g., `/content/seed-vc`, NOT inside `ComfyUI/custom_nodes/`).
- **Config File:** `configs/v2/vc_wrapper.yaml` (`_target_: modules.v2.vc_wrapper.VoiceConversionWrapper`).
  - `sr: 22050`, `hop_size: 256`, `num_mels: 80`.
  - **`cfm_length_regulator.f0_condition: false`** and **`ar_length_regulator.f0_condition: false`** (authentic speech mode — zero singing pitch lock!).
  - `cfm`: `modules.v2.cfm.CFM` with `DiT` (`depth: 13`, `hidden_dim: 512`, 67M params).
  - `ar`: `modules.v2.ar.NaiveWrapper` (`NaiveTransformer`, `dim: 768`, `n_layer: 12`, 90M params).
  - `style_encoder`: `modules.campplus.DTDNN.CAMPPlus` (`feat_dim: 80`, `embedding_size: 192`).
  - `content_extractor_narrow`: `AstralQuantizer` (`codebook_size: 32`, `ssl_model_name: "facebook/hubert-large-ll60k"`, `ssl_output_layer: 18`, `skip_ssl: true`, `tokenizer_name: "openai/whisper-small"`).
  - `content_extractor_wide`: `AstralQuantizer` (`codebook_size: 2048`, `ssl_model_name: "facebook/hubert-large-ll60k"`, `ssl_output_layer: 18`, `tokenizer_name: "openai/whisper-small"`).
  - `vocoder`: `modules.bigvgan.bigvgan.BigVGAN.from_pretrained` (`pretrained_model_name_or_path: "nvidia/bigvgan_v2_22khz_80band_256x"`, `use_cuda_kernel: false`).

### 4.2 Exact Verified Hugging Face Weights Required for Seed-VC v2.0 (Total ~2.60 GB)
Unlike v1.0's 19-file list (which downloaded `DiT_seed_v2_uvit_whisper_*`, `rmvpe.pt`, and `bigvgan_v2_44khz_128band_512x`), authentic Seed-VC v2.0 requires:

| HF Repo | Remote Filename(s) | Verified Size | Role in v2.0 |
|---|---|---:|---|
| `Plachta/Seed-VC` | `v2/cfm_small.pth` | 353.3 MB | CFM DiT speech mel generator (67M) |
| `Plachta/Seed-VC` | `v2/ar_base.pth` | 358.8 MB | AR style/prosody/accent model (90M) |
| `Plachta/ASTRAL-quantization` | `bsq32/bsq32_light.pth` | 78.2 MB | Narrow BSQ-32 discrete content quantizer |
| `Plachta/ASTRAL-quantization` | `bsq2048/bsq2048_light.pth` | 78.2 MB | Wide BSQ-2048 speaker-invariant content quantizer |
| `funasr/campplus` | `campplus_cn_common.bin` | 28.0 MB | CAM++ speaker style encoder |
| `nvidia/bigvgan_v2_22khz_80band_256x` | `bigvgan_generator.pt`, `config.json` | 449.2 MB | 22.05 kHz BigVGAN v2 neural vocoder |
| `facebook/hubert-large-ll60k` | `pytorch_model.bin`, `config.json`, `preprocessor_config.json` | 1,261.9 MB | HuBERT-Large SSL backbone (truncated to layer 18) |
| `openai/whisper-small` | tokenizer metadata (`tokenizer_config.json`, `vocab.json`, `merges.txt`, `tokenizer.json`, `normalizer.json`, `special_tokens_map.json`, `added_tokens.json`) — **NO `model.safetensors` needed!** | ~3.5 MB | Only `AutoTokenizer.from_pretrained("openai/whisper-small")` is called in `AstralQuantizer.__init__` (never loads Whisper weights!) |

*(Zero `DiT_seed_v2_uvit_whisper_*`, zero `rmvpe.pt`, zero `bigvgan_v2_44khz_128band_512x`, zero `openai/whisper-small/model.safetensors`!)*

### 4.3 Critical Upstream Bugs & Colab Python 3.12/3.13 / PyTorch >= 2.6 / `huggingface_hub >= 1.0` Compatibility Contract
Every single incompatibility below was directly verified in upstream `Plachtaa/seed-vc` source code and MUST be handled cleanly by our compatibility patcher + pip constraints without downgrading Colab's preinstalled packages:

1. **DO NOT run `pip install -r /content/seed-vc/requirements.txt`!**
   - Upstream `requirements.txt` hard-pins `torch==2.4.0`, `torchvision==0.19.0`, `torchaudio==2.4.0`, `transformers==4.46.3`, `numpy==1.26.4`, `gradio==5.23.0`, `FreeSimpleGUI`, `sounddevice`, `funasr`, `modelscope`. Installing it directly will corrupt Colab's CUDA PyTorch / ComfyUI / `comfy-kitchen` / `transformers` environment.
   - **Verified minimal Python dependencies actually imported by `modules/v2/*`, `modules/astral_quantization/*`, `modules/bigvgan/*`, `modules/campplus/*`, `modules/commons.py`, `modules/audio.py`:**
     - `hydra-core`, `omegaconf`, `munch`, `einops`, `librosa`, `soundfile`, `scipy`, `pyyaml`, `tqdm` (plus Colab's existing `torch`, `torchaudio`, `transformers`, `numpy`, `huggingface_hub` pinned via `-c platodoom_colab_torch_constraints.txt`!).
   - **CRITICAL:** Add `transformers` and `numpy` (alongside `torch`, `torchaudio`, `torchvision`) to `_constraints_path` in Cell 2 so neither `TTS-Audio-Suite` nor Seed-VC v2 minimal pip installs ever downgrade Colab's `torch` or `transformers`!
2. **PyTorch >= 2.6 `weights_only=False` Compatibility (7 Exact Call Sites):**
   - `modules/v2/vc_wrapper.py` (5 calls in `load_checkpoints`: `cfm_checkpoint_path`, `ar_checkpoint_path`, `content_extractor_narrow_checkpoint_path`, `content_extractor_wide_checkpoint_path`, `style_encoder_checkpoint_path`): all call `torch.load(..., map_location="cpu")` without `weights_only=False`.
   - `modules/bigvgan/bigvgan.py` (`L481`): `torch.load(model_file, map_location=map_location)` omits `weights_only=False`.
   - `modules/commons.py` (`L231`) & `modules/astral_quantization/default_model.py` (`L33`): `torch.load(..., map_location="cpu")` omits `weights_only=False`.
3. **`huggingface_hub >= 1.0` Break in `modules/bigvgan/bigvgan.py` (`L414-L479`):**
   - `_from_pretrained` requires `proxies: Optional[Dict]` and `resume_download: bool` without defaults AND forwards `proxies=proxies, resume_download=resume_download` to `hf_hub_download(...)`, which raises `TypeError` under `huggingface_hub >= 1.0` when loading by repo ID.
   - Fix: give both defaults (`= None`, `= False`) AND strip `proxies=proxies,` / `resume_download=resume_download,` from `hf_hub_download` calls (and prefer passing the pre-downloaded local directory path for `nvidia/bigvgan_v2_22khz_80band_256x` since `os.path.isdir(model_id)` bypasses `hf_hub_download` completely).
4. **`pydub` / Python 3.13 `audioop` Removal + `stream_output=False` Upstream Generator Bug (`modules/v2/vc_wrapper.py`):**
   - `vc_wrapper.py:5` unconditionally executes `from pydub import AudioSegment` — crashes on Colab if `pydub` is absent OR on Python 3.13 where stdlib `audioop` was removed!
   - `vc_wrapper.py:623-626, 660-663`: `convert_voice_with_streaming` is a Python generator (`yield`), so passing `stream_output=False` skips `yield` and exits with `StopIteration` returning ZERO output! Meanwhile `stream_output=True` forces lossy MP3 encoding via `pydub.AudioSegment` on every chunk.
   - Fix in `patch_seed_vc_v2_compat`: guard `from pydub import AudioSegment` (`try: ... except Exception: AudioSegment = None`) AND patch `convert_voice_with_streaming` (or yield `(None, (self.sr, full_audio))` when `not stream_output and full_audio is not None`) so `stream_output=False` returns lossless `(22050, float32_ndarray)` with zero `pydub` / MP3 dependency, written directly via `soundfile.write(...)` (zero `torchaudio.save` / `torchcodec` dependency!).
5. **`hf_utils.py` Hardcoded Relative `./checkpoints` Cache & Local Pre-Downloaded Weights:**
   - `hf_utils.py` hardcodes `cache_dir="./checkpoints"` without `token=` or local file lookup. Patching `hf_utils.py` (or routing `vc_wrapper.load_checkpoints` via local pre-downloaded paths under `{COMFY_DIR}/models/TTS/Seed-VC-v2/` + `HF_TOKEN`) guarantees deterministic pre-downloaded checkpoint verification with zero surprise runtime network downloads.
6. **Exact `VoiceConversionWrapper.convert_voice_with_streaming` Parameter Contract:**
   - **Upstream spelling typo:** parameter is literally named **`intelligebility_cfg_rate`** (with an `e`, NOT `intelligibility_cfg_rate`!) at `modules/v2/vc_wrapper.py:475`.
   - **`convert_style=False` vs `convert_style=True` Physics & Lip-Sync Trade-Off:**
     - `convert_style=False`: Runs ASTRAL-Quantization BSQ-2048 (`content_extractor_wide`) + CAM++ (`style_encoder`) + CFM (`v2/cfm_small.pth`) + BigVGAN 22k with **`f0_condition: false`** (zero pitch lock to source actor!). Preserves **exact `source_mel_len` (0 ms lip-sync drift)** and executes fast (~4–8s on L4).
     - `convert_style=True`: Additionally runs AR (`v2/ar_base.pth`) on BSQ-32 tokens (`content_extractor_narrow`) to convert accent/cadence/prosody, where `chunkar_out_mel_len` varies dynamically with `chunk_ar_out.size(-1)` (risking >0.10 s A/V duration drift or lip-sync shift if unconstrained, and slower without `torch.compile`).
     - Therefore: Stage 2 speech mode MUST default to **`f0_condition=False`**, expose explicit speech-mode telemetry (`convert_style`, `diffusion_steps`, `intelligibility_cfg_rate`, `similarity_cfg_rate`), and verify/guard output audio duration parity against the source vocal stem before entering Stage 3 (`WASAudioReverb`) + Stage 4 (`AudioMerge`).
7. **Stage 2 → Stage 3 Channel & Sample-Rate Alignment (Empirically Verified Against `WASAudioReverb` & `AudioMerge`):**
   - Seed-VC v2 outputs `22050 Hz` **mono** float32 audio (`configs/v2/vc_wrapper.yaml:2`).
   - `WASAudioReverb` (`nodes/audio/audio_reverb.py`) preserves mono inputs as mono (`A mono clip stays mono`), disabling stereo `width` spread; `AudioMerge` (`comfy_extras/nodes_audio.py:720-735`) resamples sample rates automatically and trims/pads `audio2` (residual Foley) to `audio1`'s length.
   - Converting Stage 2's 22.05 kHz mono output to **stereo 32 kHz (matching source vocal stem exact duration/sample count)** before staging into ComfyUI Stage 3 (`WASAudioReverb`) preserves stereo room width AND guarantees `AudioMerge` never truncates or drifts residual Foley!
8. **L4 24 GB VRAM Budget (`<= 4.5 GB` hard ceiling, FS-046 §6.1):**
   - Running authentic Seed-VC v2.0 in an **isolated Python subprocess** (after `POST /free` offloads MiniMax-H3 and Stage 1 RoFormer) bounds peak Stage 2 VRAM to **~2.5–3.5 GB** (`hubert-large` 18-layer fp16 ~0.5 GB + `bsq32`/`bsq2048` ~0.3 GB + `cfm_small` ~0.35 GB + `ar_base` ~0.4 GB + `campplus` ~0.05 GB + `bigvgan_22k` ~0.5 GB + activations ~0.8–1.2 GB) and guarantees **0.00 MB** residual CUDA memory held in the notebook kernel once the subprocess exits!

---

## 5. Existing Modules, Notebook Functions & Exact Line Anchors to Reuse

### 5.1 Identical Cell 2 / Cell 4 / Cell 5 Symbols Across All 3 Episode Notebooks
Byte-parity audit confirmed that **all 14 core Voice-Swap / Room-Acoustics / `record_clip_relay_meta` functions in Cell 5 are 100% identical across `Turbo8`, `Engine`, and `Batch`**, and Cell 2 / Cell 4 differ only in titles/log paths:

| Symbol | Cell | Turbo8 Lines | Engine Lines | Batch Lines | Current Role & Reuse / Evolution Plan |
|---|---|---:|---:|---:|---|
| `SEED_VC_NODE_REPO` / `SEED_VC_NODE_DIR` | C2 | L16, L21 | L16, L21 | L16, L21 | **REPLACE** `billwuhao/ComfyUI_Seed-VC` with authentic `SEED_VC_V2_REPO = "https://github.com/Plachtaa/seed-vc.git"` and `SEED_VC_V2_DIR = "/content/seed-vc"` (outside `ComfyUI/custom_nodes/`). |
| `verify_comfyui_and_node_packs_preflight` | C2 | L71–150 | L71–150 | L71–150 | **EVOLVE** — keep ComfyUI `>= (0, 49, 1)` + 5 ComfyUI packs (`nodes_minimax_h3`, `nodes_audio`, `Continuation`, `TTS-Audio-Suite`, `was-node-suite`); replace `custom_nodes/ComfyUI_Seed-VC` check with authentic `Plachtaa/seed-vc` v2.0 check (`configs/v2/vc_wrapper.yaml` asserting `f0_condition: false`, `modules/v2/vc_wrapper.py` asserting `v2/cfm_small.pth` & `v2/ar_base.pth` & `Plachta/ASTRAL-quantization` & `funasr/campplus`, rejecting stale v1.0 `ComfyUI_Seed-VC` pack!). |
| `patch_seed_vc_compat` | C2 | L153–220 | L153–220 | L153–220 | **EVOLVE** (keep or alias name cleanly for test hooks if desired, or add `patch_seed_vc_v2_compat`) to idempotently patch authentic `Plachtaa/seed-vc` v2.0 (`vc_wrapper.py`, `bigvgan.py`, `commons.py`, `default_model.py`, `hf_utils.py`) for PyTorch >= 2.6 `weights_only=False`, `huggingface_hub >= 1.0`, zero-`pydub` `stream_output=False`, and local cache paths; pin `torch`/`torchaudio`/`torchvision`/`transformers`/`numpy` in `_constraints_path` and install minimal v2 deps (`hydra-core`, `omegaconf`, `munch`, `einops`, `librosa`, `soundfile`, `scipy`, `pyyaml`) without ever running `pip install -r seed-vc/requirements.txt`. |
| `REQUIRED_EPISODE_NODES` (29) & `REQUIRED_HARD_AUDIO_LOCK_NODES` (3) | C4 | L15–48, L61–65 | L15–48, L61–65 | L15–48, L61–65 | **REUSE UNCHANGED** (strictly asserted == 29 and == 3 by FS-038, FS-042, FS-043, FS-046 suites). |
| `REQUIRED_VOICE_SWAP_NODES` | C4 | L50–59 | L50–59 | L50–59 | **EVOLVE** — remove `"SeedVCRun"` (v1.0 `billwuhao/ComfyUI_Seed-VC` node), leaving the **7** authentic ComfyUI voice-swap nodes (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`). |
| `verify_comfyui_server_preflight` | C4 | L77–177 | L77–177 | L77–177 | **EXTEND** — verify 29 core + 7 ComfyUI voice-swap + 3 hard-lock nodes AND authentic `Plachtaa/seed-vc` v2.0 runtime preflight (`verify_seed_vc_v2_runtime_preflight` / disk+import contract). |
| `record_clip_relay_meta` | C5 | L616–659 | L617–660 | L610–653 | **EXTEND** (backwards-compatible optional kwargs!) to persist truthful Stage 2 + Stage 3 + reference hygiene + runtime metrics + `perceptual_verification_status` telemetry in `relay/relay_meta.json` & `draft_relay/relay_meta.json`. |
| `ROOM_ACOUSTICS_PRESET_SPECS` & `_OUTDOOR_SCENE_ACOUSTICS_RE` | C5 | L1897–1934 | L1663–1700 | L1677–1714 | **SYNC WITH PART 1** — add Part 1 outdoor regex tokens (`field\|meadow\|flowers?\|garden\|yard\|lawn\|hill\|mountain\|valley\|desert\|trail\|open\s+air\|sky`). |
| `resolve_room_acoustics_nb` | C5 | L1993–2027 | L1759–1793 | L1773–1807 | **FIX ERR-04 FALLBACK** — when `room_acoustics_resolved` is absent and `req == "auto"`, scan operator-authored `cl.get("situation")` / `cl.get("scene_description")` / `dt.get("scene_description")` — **NEVER** compiled `cl.get("prompt")`! |
| `resolve_clip_voice_swap_spec` & `verify_and_stage_voice_swap_assets` | C5 | L2030–2247 | L1796–2013 | L1810–2027 | **EXTEND** — capture `voice_ref_advisories`, `duration_sec`, `cleanup_applied`, `origin` from `voice_swap` + `voice_meta.json` for Stage 2 logging and `relay_meta.json` telemetry; add backend version salt (`seed_vc_v2_authentic` / `rvc_v2`) to `compute_voice_swap_spec_hash` so broken v1.0 checkpoints auto-invalidate! |
| `offload_minimax_vram_for_voice_swap` | C5 | L2535–2574 | L2301–2340 | L2315–2354 | **REUSE UNCHANGED** (NOTE: `test_fs042_part3` strictly forbids `/free`, `free_memory`, `unload_models` anywhere in Cell 4 or Cell 5 *outside* this exact single function!). |
| `SEED_VC_REQUIRED_WEIGHTS` & `ensure_seed_vc_weights_downloaded` | C5 | L2577–2636 | L2343–2402 | L2357–2416 | **REPLACE** 19 v1.0 files with authentic Seed-VC v2.0 weight table (`Plachta/Seed-VC` `v2/cfm_small.pth` & `v2/ar_base.pth`, `Plachta/ASTRAL-quantization` `bsq32/bsq32_light.pth` & `bsq2048/bsq2048_light.pth`, `funasr/campplus` `campplus_cn_common.bin`, `nvidia/bigvgan_v2_22khz_80band_256x`, `facebook/hubert-large-ll60k`, `openai/whisper-small` tokenizer metadata) stored cleanly under `{COMFY_DIR}/models/TTS/Seed-VC-v2/` + fail-fast rejection if v1.0 checkpoint paths appear. |
| `build_room_acoustics_reverb_inputs` | C5 | L2639–2677 | L2405–2443 | L2419–2457 | **REUSE & RECORD TELEMETRY** — exact `WASAudioReverb` parameter mapping (`tail=0.0`, `mix=0.0` for `dry`, `0.05` for `outdoor`, `0.10` for `subtle_room`, `0.15` for `hallway`); return/surface applied `reverb_inputs` into `execute_post_render_voice_swap_clip` & `relay_meta.json`. |
| `build_voice_swap_stage1_separation_graph` & `assert_vocal_stem_audible` | C5 | L2680–2809 | L2446–2575 | L2460–2589 | **REUSE UNCHANGED** (Mel-Band RoFormer FP16 + EC-04 energy gate). |
| `build_voice_swap_stage2_to_4_graph` | C5 | L2812–2909 | L2578–2675 | L2592–2689 | **REFACTOR** — remove `SeedVCRun` & `f0_condition: True` completely! Keep RVC v2 path (`LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode -> WASAudioReverb -> AudioMerge -> AudioAdjustVolume -> SaveAudioAdvanced`), and for pre-converted Seed-VC v2.0 vocals wire clean Stages 3–4 ComfyUI graph (`LoadAudio(converted_vocal) -> WASAudioReverb -> AudioMerge(residual_foley) -> AudioAdjustVolume(-1) -> SaveAudioAdvanced(flac)`), or provide dedicated `build_voice_swap_stage3_to_4_graph` alongside `build_voice_swap_stage2_to_4_graph`. |
| `execute_post_render_voice_swap_clip` | C5 | L3243–3381 | L3009–3147 | L3023–3161 | **REFACTOR** — execute Stage 1 (RoFormer) -> EC-04 gate -> Stage 2 (`run_seed_vc_v2_subprocess` with authentic `Plachtaa/seed-vc` v2.0 `f0_condition=False` speech mode + optional `convert_style` & stereo/duration parity normalization, OR ComfyUI RVC v2) -> Stage 3–4 (ComfyUI `WASAudioReverb` + `AudioMerge`) -> host FFmpeg limiter + parity gate, returning complete truthful telemetry dict (`engine`, `backend_repo`, `checkpoints`, `f0_condition=False`, `convert_style`, `room_acoustics_resolved`, `reverb_inputs`, `voice_ref_hygiene`, `stage2_elapsed_sec`, `elapsed_sec`, `peak_vram_gb`, `true_peak_dbfs`, `av_delta_sec`, `vocal_rms_dbfs`). |
| Standalone & Chained Call Sites | C5 | L5622–5684, L5837–5930 | L5535–5595, L5752–5848 | L6333–6395, L6602–6700 | **UPDATE** — pass returned `vs_res` / `po_res` truthful telemetry into `record_clip_relay_meta(...)` and log truthful Stage 2 checkpoint/mode/reverb + voice-ref advisory banner (plus explicit reminder that automated structural parity != FS-046 §7.2 perceptual sign-off!). |

### 5.2 `platodoom/films_colab.py` Anchors
- `build_configured_episode_notebook_dict` (`L1015-L1181`) — already stamps all episode `@param` fields without mentioning `SeedVC`.
- `_align_manifest_for_target_profile` (`L1229-L1300`) — already strips `r34l1sm` and clears `voice_references` on `voice_swap`/`precision_override`.
- `stage_episode_colab_notebook` (`L1303-L1616`) — currently returns `voice_modes_summary`, `ref_image_max_edge_px`, `precision_override_turbo_advisory`. **Gap to address:** surface truthful staging telemetry/preflight summary for Voice-Swap clips (`room_acoustics_summary`, `voice_ref_advisories`, `stage2_voice_swap_backends`: `seed_vc_v2` / `rvc_v2`, and `perceptual_verification_required: True` when voice-swap or precision-override clips are present) and validate that `voice_swap` clips have non-empty spoken dialogue / valid `room_acoustics_resolved` when staging already-published manifests (`publish_first=False`).
- `build_configured_batch_notebook_dict` (`L3369-L3519`) & `stage_batch_colab_notebook` (`L3584-L3759`) — stamps `MiniMax_H3_Episode_Batch.ipynb`; zero stale v1.0 references, keep all existing `@param` stamps intact.

---

## 6. Cross-Suite Regression Constraints & Hard Invariants (Must Never Break)

Every downstream implementer & verifier MUST preserve these verified assertions across the repository's existing test suites:

1. **Exact Cell Counts (`test_fs038_part2`, `test_fs038_part3`, `test_fs042_part3`, `test_fs042_part4`, `test_fs043_part4`, `test_fs046_part3`):**
   - `MiniMax_H3_Episode_Engine.ipynb`: **7** cells; `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`: **6** cells; `MiniMax_H3_Episode_Batch.ipynb`: **6** cells.
   - All code cells MUST have `"outputs": []` and parse cleanly with `ast.parse`.
2. **Forbidden Tokens Across Notebooks:**
   - Zero `amix` (case-insensitive) and zero `resampler=soxr` anywhere in any notebook (`test_fs043_part4`, `test_fs046_part3`).
   - Every `alimiter=` MUST include `:level=false` (`test_fs043_part4:710`).
   - Zero `"/free"`, `"free_memory"`, or `"unload_models"` anywhere in Cell 4 or Cell 5 **outside** the single `def offload_minimax_vram_for_voice_swap` function (`test_fs042_part3:462-484`).
   - Zero `"or 0.0"` in Cell 2 (`test_fs038_part2:504`).
   - Zero secret-like tokens (`AIza...`, `hf_...`, `ya29...`, etc.) and zero `1..24` stale cap strings in Cell 0/4/5.
   - Cell 2 MUST retain `"Pillow"` install and exact `[precision-ready]` banner (`test_fs038_part2:405-409`).
   - Cell 3 MUST call `verify_comfyui_and_node_packs_preflight(COMFY_DIR)` strictly BEFORE `hf_hub_download` (`test_fs046_part3:512-513`).
   - Cell 4 MUST retain `--cache-none` and **exact 29** `REQUIRED_EPISODE_NODES` (`test_fs038_part2`, `test_fs042_part3`, `test_fs043_part4`, `test_fs046_part3`).
3. **5-Notebook Watermarker Byte-Identity:**
   - `_apply_platodoom_watermark_standalone` in `Engine` C6, `Turbo8` C5, `Batch` C1 MUST remain SHA-256 identical to untouched `Swap` C5 and `Swap Batch` C1 (`test_fs043_part4:721`, `test_fs046_part3:1295`).
4. **Backwards-Compatible Function Signatures for Existing Tests:**
   - `record_clip_relay_meta` is called by `tests/test_fs043_part4_colab_audio_guided_rendering.py` (`L1142`, `L1262`) without new kwargs and stubbed in `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` (`L1903`). All new telemetry parameters MUST be optional keyword arguments with `None` defaults.
   - `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` currently asserts `custom_nodes/ComfyUI_Seed-VC` (`L454`, `L464`, `L504`), `len(REQUIRED_VOICE_SWAP_NODES) == 8` (`L528`), `SeedVCRun` (`L585-L589`, `L959-L971`), and `events == ["POST /free", "STAGE1_ROFORMER", "STAGE2_4_CONVERT_GLUE_MERGE"]` (`L1106`). Those exact assertions in `test_fs046_part3_colab_voice_swap_and_hard_lock.py` MUST be cleanly evolved alongside the new FS-047 Part 3 test suite to enforce authentic `Plachtaa/seed-vc` v2.0 (`f0_condition=False`, 7 ComfyUI voice-swap nodes, zero `billwuhao/ComfyUI_Seed-VC`, zero `SeedVCRun`, truthful telemetry).

---

## 7. Summary of Required Code Edits & Additions (Part 3 Roadmap)

| Defect / Req | Target File(s) | Required Modification |
|---|---|---|
| **ERR-01, R-01, R-02, FM-01** | All 3 episode notebooks (C0, C2, C4, C5) | Remove `billwuhao/ComfyUI_Seed-VC`, `SeedVCRun`, and all 19 v1.0 weights (`DiT_seed_v2_uvit_whisper_*`, `rmvpe.pt`, 44 kHz BigVGAN). Clone official `Plachtaa/seed-vc` into `/content/seed-vc`, install minimal non-downgrading deps (`hydra-core`, `omegaconf`, `munch`, `einops`, `librosa`, `soundfile`, `scipy`, `pyyaml`) under pinned `torch`/`torchaudio`/`torchvision`/`transformers`/`numpy` constraints, patch v2 compatibility (`weights_only=False`, `huggingface_hub >= 1.0`, zero-`pydub` lossless `stream_output=False`, local weight lookup), and execute authentic Seed-VC v2.0 (`v2/cfm_small.pth`, `v2/ar_base.pth`, `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`, `campplus_cn_common.bin`, `hubert-large-ll60k`, `bigvgan_v2_22khz_80band_256x`) in an isolated subprocess (guaranteeing `<= 4.5 GB` peak VRAM and `0 MB` leak) followed by ComfyUI Stages 3–4 (`WASAudioReverb` + `AudioMerge`). |
| **ERR-02, R-03, FM-01** | All 3 episode notebooks (C2, C4, C5) | Eliminate hardcoded `f0_condition=True` singing mode completely. Assert `f0_condition: false` in `configs/v2/vc_wrapper.yaml` during preflight, execute speech-mode Seed-VC v2.0 with `f0_condition=False` (default `convert_style=False` for exact lip-sync timing, optional bounded `convert_style` support), resample/stereo-align Stage 2 output cleanly before `WASAudioReverb` + `AudioMerge`, and bump `compute_voice_swap_spec_hash` with v2 backend version so old broken v1.0 checkpoints auto-invalidate. |
| **ERR-04 [Stage 3]** | All 3 episode notebooks (C5) | Sync `_OUTDOOR_SCENE_ACOUSTICS_RE` with Part 1 (`platodoom/channels.py:244-248`), fix `resolve_room_acoustics_nb` fallback to read `situation`/`scene_description` (NEVER compiled `prompt`), convert mono Stage 2 vocal to stereo prior to `WASAudioReverb` so stereo room width works, and record exact applied `room_acoustics_resolved` + `WASAudioReverb` parameters in `relay_meta.json`. |
| **ERR-06, R-06, FM-06** | All 3 episode notebooks (C2, C4, C5) & `platodoom/films_colab.py` | Upgrade Cell 2/4 preflights to validate authentic `Plachtaa/seed-vc` v2.0 files, YAML `f0_condition: false`, Python deps, and 7 ComfyUI voice-swap nodes (failing fast if v1.0 pack/checkpoints are present). Upgrade `record_clip_relay_meta` (backwards-compatible) to record truthful Stage 2 engine/repo/checkpoints/speech-mode params, Stage 3 reverb params, voice reference hygiene/advisories, runtime latency/VRAM/audio metrics, and explicit `perceptual_verification_status="pending_live_operator_audit"`. Enrich `stage_episode_colab_notebook` summary with `room_acoustics_summary`, `voice_ref_advisories`, `stage2_voice_swap_backends`, and `perceptual_verification_required`. |
| **Test Parity & Verification** | `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py`, new `tests/test_fs047_part3_seed_vc_v2_and_telemetry.py` | Evolve FS-046 Part 3 test assertions off `billwuhao/ComfyUI_Seed-VC` & `SeedVCRun` onto authentic `Plachtaa/seed-vc` v2.0; add comprehensive Part 3 tests covering v1.0 rejection, `f0_condition=False` enforcement, minimal non-downgrading pip constraints, v2 patcher idempotency, Stage 2 subprocess + Stage 3–4 ComfyUI loopback execution, Stage 3 acoustics parity, `compute_voice_swap_spec_hash` v2 cache invalidation, truthful `relay_meta.json` telemetry, and `films_colab.py` staging summary; verify zero regressions across FS-038/042/043/044/046 test suites using `/opt/anaconda3/bin/python3`. |

