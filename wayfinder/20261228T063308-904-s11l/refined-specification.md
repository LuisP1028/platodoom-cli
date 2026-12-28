# Refined Specification (Auto-Bridged Stage 1 for FS-046 Part 3 Run `20261228T063308-904-s11l`)

## Active FS-046 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T063308-904-s11l/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261228T063308-904-s11l/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all 3 MiniMax-H3 Episode notebooks, `platodoom/films_colab.py` & Part 3 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261228T063308-904-s11l` for human review, merge to `main`, and live Colab L4 A/B verification (§7.2).

## FS-046 PART 3 OF 3 Governance, ComfyUI Voice Swap & Hard Audio Lock Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). ZERO custom handrolled audio DSP filters or DiT sampler forks—wire exclusively from verified upstream ComfyUI core and community node packs (`diodiogod/TTS-Audio-Suite`, proven ComfyUI reverb/EQ, stock `AudioMerge`, stock `SetLatentNoiseMask`/`LTXVConcatAVLatent` or `T8mars/comfyui-minimax-h3-audio-T8`). Never silently publish an unswapped wrong voice on missing ref or empty vocal stem.
- **STRICT PART 3 SCOPE ONLY (`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `platodoom/films_colab.py` & Part 3 pytest suites):**
  - **IN SCOPE (§1.3 F-01..F-08, §2.2 #2, §3.2–§3.4, §4, §5.3, §6 EC-03, EC-04, EC-06, EC-07, EC-09, EC-10, EC-12..16, §7.1 #3):**
    1. **Fail-Fast ComfyUI `>= v0.49.1` & Required Node Preflight (All 3 Episode Notebooks — `F-08`, `EC-12`):**
       - Install/pin ComfyUI `>= v0.49.1` and required upstream node packs (`diodiogod/TTS-Audio-Suite`, proven ComfyUI reverb/EQ pack, and `T8mars/comfyui-minimax-h3-audio-T8` when Precision Override uses it) cleanly in setup cells.
       - Execute a `<= 5 s` fail-fast preflight check BEFORE downloading heavy model weights or rendering any clip: abort loudly with exact diagnostics if ComfyUI version `< 0.49.1` or any required stock / `TTS-Audio-Suite` / reverb / hard-lock node is missing from `/object_info`.
    2. **L4 `<= 1536 px` Reference Cap & Clean `8-Step Turbo` / `20-Step Stock Base` Profiles (All 3 Notebooks — `F-05`, `F-07`, `§2.2 #2`, `§5.3`, `EC-07`, `EC-13`):**
       - Downscale oversized character reference images cleanly to `<= 1536 px` longest edge (preserving aspect ratio, NEVER upscaling smaller uploads) prior to MiniMax-H3 encoding, defaulting to high-detail sizing (`max`).
       - Honor per-episode `render_profile`: **8-Step Turbo (default)** vs. **20-Step Stock Base** (`int8_convrot`, 20 steps, `res_multistep` + `simple`, `shift_video = 12.0`, `shift_audio = 3.0`, zero Turbo LoRA). Enforce **Realism LoRA (`r34l1sm`) strictly disabled** on every talking clip in both profiles.
    3. **Primary Default 4-Stage Proven ComfyUI Post-Render Voice Swap Pipeline (All 3 Notebooks — `§3.2`, `§3.3`, `§3.4`, `EC-03`, `EC-04`, `EC-06`, `EC-14`..`EC-16`):**
       - For `voice_mode == 'voice_swap'`: render MiniMax-H3 with **ZERO `ref_audios`**, **ZERO soft `MiniMaxH3AddGuide(audio=...)`**, and **ZERO Realism LoRA**; for silent / non-swapped clips bypass post-render voice swap completely (`0 s` overhead, `0` extra GPU memory, `EC-03`).
       - Verify the character's Voice Studio `master_ref.wav` exists in `{GCS Single Source of Truth}` (`MISSING_VOICE_STUDIO_REFERENCE` fail-fast, `EC-06`).
       - Explicitly offload/free MiniMax-H3 GPU memory (`POST /free` / `unload_models: true` + cache cleanup) BEFORE running voice swap so peak swap VRAM stays `<= 4.5 GB` on Colab L4 (24 GB).
       - Execute the deterministic 4-stage proven ComfyUI workflow (`<= 20 s` per 5–15s clip): (Stage 1) `Mel-Band RoFormer` / `BS-RoFormer` FP16 vocal isolation (`TTS-Audio-Suite`) -> fail fast if isolated vocal stem is near-silent below energy threshold (`VOICE_SWAP_EMPTY_VOCAL_STEM`, `EC-04`); (Stage 2) unified Voice Changer (`TTS-Audio-Suite` `Seed-VC v2` zero-shot from `master_ref.wav` + transcript, or `RVC v2` when trained model configured) with pitch/register adaptation (`EC-16`); (Stage 3) proven ComfyUI reverb/EQ room-acoustics glue (`subtle_room` ~5–15% wet + 80–120 Hz HPF + gentle distance HF roll-off, `hallway`, `outdoor`, `dry`); (Stage 4) stock ComfyUI `AudioMerge` mixing converted vocal stem back onto the **100% untouched native residual Foley/ambience stem** with `-1.0 dBFS` true-peak headroom limiting and exact A/V parity check (`|audio_dur - video_dur| <= 0.10 s`, fail fast on `AUDIO_VIDEO_PARITY_BREACH` or `AUDIO_CLIPPING_BREACH`).
       - Preserve full compatibility across FS-042 `39f`/`51m` chained continuations (swapping only talking clip visible segments with `0.000 ms` cumulative drift, `EC-14`) and FS-045 warm `{FIFO Batch Notebook}` cross-channel episode isolation (resetting voice refs, room presets, LoRAs, profiles, and audio masks cleanly between episodes, `EC-15`).
    4. **Secondary Opt-In Precision Override — Proven ComfyUI Hard Audio Latent Lock (All 3 Notebooks — `§4`, `EC-09`, `EC-10`):**
       - For `voice_mode == 'precision_override'`, replace weak soft-guide-only audio hints with true hard audio latent locking (`audio_denoise_mask = 0` strictly on speech spans `[start_i, end_i]`, `audio_denoise_mask = 1` on silent action beats) using stock ComfyUI `VAEEncodeAudio` (`crop_input = False`, exact `800`-sample 32 kHz alignment) + `(H=2, W=T_40)` `SetLatentNoiseMask` + `LTXVConcatAVLatent` OR proven `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`).
       - Pass locked dry speech through the same Stage 3 In-Room Acoustic Glue (subtle room reverb + distance EQ) blended with a continuous ambient room-tone bed (from unmasked silent beats or subtle matching ambient bed) so zero digital vacuum silence occurs (`EC-09`).
    5. **Colab Launcher / Staging Alignment (`platodoom/films_colab.py`):**
       - Ensure per-episode `render_profile` (`turbo_8step` vs. `base_20step`) and FS-046 Voice-Swap / Precision-Override manifest metadata pass cleanly during notebook staging/launch across Direct Studio and Batch modes.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/batch_queue.py`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{1,2}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks, `platodoom/films_colab.py`, and Part 3 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` verifying across ALL 3 notebooks (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) via valid JSON/AST parsing + executed graph-builder functions: (1) ComfyUI `>= v0.49.1` version check & required node preflight fails fast on `< 0.49.1` or missing `TTS-Audio-Suite`/reverb/hard-lock nodes (`EC-12`); (2) oversized `4096x4096` ref is capped to `<= 1536 px` preserving aspect ratio while `<= 1536 px` uploads are never upscaled (`EC-13`); (3) Voice-Swap graphs emit `0` `ref_audios`, `0` soft `MiniMaxH3AddGuide(audio=...)`, `0` Realism LoRA, offload MiniMax-H3 before swap, wire `Mel-Band RoFormer -> Seed-VC v2 / RVC v2 -> Reverb/EQ -> AudioMerge`, fail fast on `VOICE_SWAP_EMPTY_VOCAL_STEM`/`MISSING_VOICE_STUDIO_REFERENCE`/`AUDIO_VIDEO_PARITY_BREACH`/`AUDIO_CLIPPING_BREACH`, and skip swap completely (`0 s`) on silent clips; (4) Precision-Override graphs wire true `audio_denoise_mask = 0` hard audio latent lock with `crop_input=False` & `800`-sample alignment (`EC-09`, `EC-10`) + room reverb + continuous ambient floor (zero soft-guide-only fallback); (5) 20-step Stock Base config matches `res_multistep` + `simple` + `shift_video=12.0` + `shift_audio=3.0` with zero Turbo/Realism LoRA; (6) FS-042 chained continuations (`EC-14`), FS-045 cross-channel batch isolation (`EC-15`), and zero handrolled custom DSP files — plus keep `tests/test_fs042_part3_colab_relay_engine.py` and `tests/test_fs043_part4_colab_audio_guided_rendering.py` (updating legacy soft-audio-guide assertions to FS-046 Voice-Swap / Hard-Lock contracts) 100% green.

## Seed Specification (`functional_specification_046.md`)
# Functional Specification 046: Neutral Reference Fidelity, Proven ComfyUI Post-Render Voice Swap, In-Room Acoustic Blending & Simplified Dialogue Authoring

**Document ID:** `functional_specification_046`  
**Status:** Pure Functional Requirements Specification — Strictly Implementation-Free (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (Episode Prompt Compiler, Local `platodoom films` Episode Studio `{Custom Clip Builder}`, Voice Studio Library Integration, `{Direct Studio Notebook}` Turbo8 & Base Engine, and `{FIFO Batch Notebook}` Episode Batch)  
**Supersedes / Evolves:**
- [functional_specification_043.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_043.md) (Replaces soft audio-guide timing and post-compile regex prompt-patching as the default talking-character workflow with proven ComfyUI post-render voice swap, while upgrading exact pre-recorded dialogue locking to an opt-in precision override backed by proven hard audio latent locking)
- [functional_specification_042.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_042.md) (Full compatibility across unlimited clips and `39f`/`51m` chained continuations)
- [functional_specification_045.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_045.md) (Aligned cross-channel batch queue isolation and decluttered single-workflow Episode Studio voice UX)
- Grounded in verified primary-source research: [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voice_cloning_and_minimax_h3_research.md) and 2025–2026 upstream ComfyUI & AI filmmaking production audits.

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Core Desired `{functionality}` & Feasibility Alignment

### 1.1 Root-Cause Problem Statement (Observed Live Production Failures)
Live review of rendered talking-character episodes exposed six structural failures caused by handrolled shortcuts and fighting upstream MiniMax-H3 physics:

1. **Blind Human-Assumption Prompting Overpowering Non-Human References:** Text-only prompt compilation assumed every character stored in the `People` library was a human male, injecting fabricated anatomy and wardrobe prose (*"the person"*, *"hairstyle"*, *"skin"*, *"outfit"*, *"arms"*, *"right index finger"*, *"animated brows"*) while stylized channels simultaneously downgraded character references to loose partial adaptation and standard downscaled sizing — turning non-human characters (such as a tuxedo cat standing on hind legs) into generic humans.
2. **Weak Soft-Guide Audio Bridging:** Feeding a pre-synthesized Voice Studio WAV through a soft audio guide left MiniMax-H3 free to ignore the requested speech onset and drift mouth movement seconds away from the audio, after which final export blindly discarded MiniMax-H3's soundtrack and overlaid the Voice Studio WAV out of sync.
3. **Forced Manual Timestamp Micro-Management & Contradictory Prompt Surgery:** Requiring operators to compile scene prose before attaching pre-rendered audio forced manual `Start(s)` placement and post-compile regex text stripping that left mangled half-sentences and contradicted the scene's physical pacing.
4. **Dry "Pasted-On Podcast Overlay" Audio:** Discarding 100% of MiniMax-H3's generated soundtrack wiped out footsteps, clothing rustle, room hum, and hallway acoustics, leaving studio-dry voice audio floating over digital silence.
5. **Cluttered, Backwards Episode Studio Voice Interface:** Stacking three overlapping voice controls on clip cards made a simple character-voice assignment confusing and error-prone.
6. **Unnecessary Handrolled Workarounds Instead of Proven ComfyUI Ecosystems:** Reinventing fragile local audio-sync and text-patching logic instead of wiring battle-tested, actively maintained ComfyUI core and community nodes.

### 1.2 Core Desired `{functionality}`
Deliver a zero-handrolled-audio-hack, production-grade character & voice workflow grounded strictly in proven upstream ComfyUI ecosystems and 2025–2026 AI filmmaking best practices:

1. **Strictly Appearance-Neutral Prompting & High-Detail Strict Character Preservation:**
   - Prompts NEVER fabricate or assume species, human anatomy, hair, skin, facial features, or clothing for any attached reference image — relying 100% on the actual reference pixels handed to MiniMax-H3.
   - Uploaded character references default to strict identity preservation (`fully_preserved`) at high detail even on stylized channels (while retaining manual per-character override if an operator explicitly wants loose restyling), bounded by a Colab L4 attention-budget resolution ceiling.
2. **Primary Default Voice Pipeline — Native Zero-Ref MiniMax-H3 Acting → Proven ComfyUI Post-Render Voice Swap & In-Room Acoustic Blending (Zero Timestamps):**
   - Operators create or clean a character's voice **once** in Voice Studio and link that voice to the character directly on their chip in Episode Studio — **no pre-synthesizing every individual line, no `Start(s)` timestamps to pick, and no post-compile prompt patching**.
   - MiniMax-H3 renders talking clips with **zero `<Audio>` reference inputs** and zero Realism LoRA interference so MiniMax-H3 itself directs the acting, decides naturally when the character finishes moving and starts speaking, animates both human and non-human jaws (including animals/creatures where human face-detector lip-sync tools fail), and generates 100% synchronized footsteps, props, and room ambience.
   - Immediately after MiniMax-H3 finishes a talking clip on Colab (~5–15 seconds per clip), a strictly **proven ComfyUI node chain** (zero custom handrolled audio DSP code):
     1. Separates MiniMax-H3's soundtrack cleanly into **isolated vocals** vs. **100% untouched native footsteps, Foley, and room ambience** (using proven Mel-Band RoFormer / BS-RoFormer vocal separation inside ComfyUI).
     2. Converts **only the isolated vocal stem** into the character's locked Voice Studio voice (zero-shot directly from the character's cleaned 6–10s Voice Studio reference in `{GCS Single Source of Truth}`, or via a trained own-voice model when configured), preserving every syllable, breath, pause, and lip frame at the exact millisecond.
     3. Applies **subtle in-room acoustic glue** (light scene-matched room reverb and natural distance EQ roll-off via proven ComfyUI audio effect nodes) so the converted voice sits physically *inside* the scene space rather than floating on top as a dry studio overlay.
     4. Mixes the acoustically seated voice back onto the **100% untouched native footsteps and room-ambience stem** via stock ComfyUI audio merging and packages the final clip with exact A/V parity.
3. **Opt-In Precision Override — Proven ComfyUI Hard Audio Latent Lock (Secondary Mode):**
   - Tucked cleanly behind an opt-in override (never cluttering the default workflow), operators who specifically need **2+ speakers talking in one single take** or **exact word-for-word pre-recorded Voice Studio comedic delivery** can opt into **Precision Override (Exact Pre-Recorded Line)**.
   - Precision Override completely replaces the weak soft-guide hack with **proven ComfyUI hard audio latent locking** (`audio_denoise_mask = 0` on locked speech spans, `1` on silent beats via stock ComfyUI latent noise masking or the proven `T8mars` MiniMax-H3 audio-control pack), paired with the same subtle in-room acoustic reverb plus a continuous ambient room-tone bed so locked speech never sounds like a dry overlay over digital vacuum silence.
4. **Decluttered Episode Studio UI, Zero Regex Prompt Surgery & 8-Step Turbo Default:**
   - Default Episode Studio clip authoring shows **one** clean character-voice control right on the attached character chip; the old stacked Dialogue Track box and legacy `<Audio 1..3>` bar stay completely hidden behind opt-in advanced disclosures.
   - Post-compile regex prompt-patching is eliminated completely; editing dialogue or switching voice mode after compiling marks the clip cleanly for full re-compilation rather than mangling prompt prose.
   - **8-step Turbo** remains the default render profile everywhere, with a clean manual per-episode toggle to switch to **20-step Stock Base** whenever desired.

### 1.3 Feasibility Alignment & Active Pushback Decisions (First-Principles Constraints)

| # | Premise / Physical Constraint | Verified Empirical & Architectural Reality | Binding Functional Requirement |
|---|---|---|---|
| **F-01** | *"I should not have to decide when the character starts talking — MiniMax should decide"* | Official MiniMax-H3 only lets the model decide speech onset when audio is NOT hard-locked to a fixed timeline. Native `<Audio 1>` voice-reference cloning suffers severe gibberish/timing failure (`2/5` success vs `5/5` with zero audio refs in ComfyUI tests) and `0/20` multi-speaker slot control. Conversely, hard-locking a pre-rendered WAV mathematically requires choosing a start second. | Make **Zero-Ref Native MiniMax-H3 Acting → Proven ComfyUI Vocal Isolation → Voice Conversion → Subtle Room Acoustics → Untouched Foley Remix** the **primary default**. MiniMax-H3 owns 100% of acting timing and lip-sync (zero timestamps), while proven ComfyUI voice conversion locks the recurring character voice without losing native room sound. |
| **F-02** | Non-human / animal / stylized characters (e.g., upright tuxedo cat) | Dedicated human lip-sync tools (LatentSync, MuseTalk, Wav2Lip, Kling Lip-Sync, HeyGen) rely on human face/landmark detectors and fail or hallucinate human mouths onto animal muzzles. Joint AV diffusion (MiniMax-H3) animates animal jaws natively, and post-render voice conversion operates strictly on the audio waveform without touching pixels. | Never route talking clips through human-face-detector lip-sync models. Rely on MiniMax-H3's native joint AV mouth animation paired with appearance-neutral prompts, strict `fully_preserved` reference locking, and audio-only post-render voice conversion. |
| **F-03** | Zero handrolled audio-sync or custom DSP code | Battle-tested, actively maintained ComfyUI ecosystems already exist: stock ComfyUI (`MiniMaxH3ReferenceToVideo`, `AudioMerge`, `SetLatentNoiseMask`, `LTXVConcatAVLatent`), `diodiogod/TTS-Audio-Suite` (Mel-Band RoFormer vocal isolation + unified `Seed-VC v2` / `RVC v2` zero-shot & trained voice conversion), proven ComfyUI reverb/EQ nodes, and `T8mars/comfyui-minimax-h3-audio-T8` (for opt-in hard audio lock). | All audio separation, voice swapping, in-room reverb/EQ, audio merging, and opt-in hard audio locking MUST be wired exclusively from verified, pinned upstream ComfyUI core and community node packs — zero custom handrolled DSP filters, zero custom DiT sampler forks, and zero regex prompt-patching. |
| **F-04** | Multi-speaker vocal stem collision in Voice Swap vs. `1 Shot = 1 Beat` cinema cutting | Mel-Band RoFormer extracts all foreground voices into a single vocal stem. Swapping two *different* voices talking over each other in one shot cannot cleanly separate overlapping speakers. Top AI filmmakers enforce `1 shot = 1 beat` (~4–6s clips, 1 speaking character per shot) to preserve sharp lip-sync and deterministic voice identity. | Enforce a clear **1 speaking character per clip** contract for default Voice Swap mode (fail fast with an actionable advisory if 2+ distinct swapped voices are assigned as active speakers in one Voice-Swap clip), guiding operators either to split into sequential single-speaker clips or explicitly opt into **Precision Override (Hard Audio Lock)** for that shot. |
| **F-05** | Keeping **8-step Turbo** as the global default vs. lip-sync & hard-lock physics | Primary-source benchmarks confirm **Voice Swap (Workflow B)** works cleanly under **both** 8-step Turbo and 20-step Stock Base because MiniMax-H3 renders without fighting `<Audio>` refs or hard masks. In contrast, **Precision Override (Hard Audio Lock)** degrades significantly under 8-step Turbo LoRA and requires 20-step Stock Base for reliable lip-sync. | Preserve **8-step Turbo** as the default everywhere with a clean manual per-episode switch to **20-step Stock Base**. When an operator explicitly opts into Precision Override on an episode still set to 8-step Turbo, display a clear non-blocking quality advisory recommending 20-step Base for that episode (without silently overriding their choice). |
| **F-06** | Converted / studio voice audio sounds like a dry "podcast overlay" even when native footsteps exist | Both voice conversion (`Seed-VC v2` / `RVC v2`) and Voice Studio TTS output studio-dry (anechoic) vocals. Blending a dry close-mic vocal directly onto hallway footsteps creates audible acoustic detachment. | Every swapped vocal stem (and every Precision Override vocal track) MUST pass through a lightweight, proven in-room acoustic glue stage (subtle scene-appropriate short room reverb ~5–15% wet mix + gentle 80–120 Hz high-pass and distance high-frequency roll-off) before remixing onto untouched native Foley/ambience (or continuous room-tone bed in Precision Override). |
| **F-07** | Reference image resolution vs. Colab L4 (24 GB) VRAM & attention speed | Reference image tokens stay active in self-attention at every sampling step (`O(S^2)`). Unbounded `2048 px+` high-res mode can slow L4 runs `2–4×` and risk VRAM pressure, whereas aggressive downscaling (`match`) crushes fine non-human markings on wide/full-body sheets. | Default character references to high-detail sizing with a deterministic **L4 attention-budget ceiling (`<= 1536 px` longest edge, no upscaling)** so fine identity detail is preserved without multi-fold L4 latency spikes or OOM. |
| **F-08** | Upstream ComfyUI stability regressions (`v0.48.0` freeze & 12.5 ms AudioVAE crop) | ComfyUI `v0.48.0` contained a regression freezing Ref2VA onto raw reference-sheet layouts (fixed in `>= v0.49.1`), and stock `MiniMaxH3AudioVAE` drops up to 400 leading samples (`12.5 ms`) unless inputs are 800-sample aligned or cropping is disabled. | Require ComfyUI **`>= v0.49.1`** at startup (fail fast if older) and enforce exact `800`-sample (at 32 kHz) / `crop_input=False` audio alignment on every AudioVAE encoding path. |

---

## 2. Neutral Reference Prompting & Strict Character Identity Fidelity

### 2.1 Strictly Appearance-Neutral Prompt Compilation
1. **Zero Fabricated Species, Anatomy, Hair, or Wardrobe Assumptions:**
   - Regardless of which reference library folder a character image originates from (`People`, `Assets`, `Sets`, or future character categories), prompt compilation and default metadata builders MUST NEVER invent, assume, or inject human-specific or visual-appearance descriptors not explicitly written by the operator.
   - Strictly prohibited unrequested fabrications include (non-exhaustive): *"the person"*, *"man"*, *"woman"*, *"hairstyle"*, *"hair"*, *"skin"*, *"skin rendering"*, *"clothing"*, *"outfit"*, *"wardrobe"*, *"arms"*, *"hands"*, *"index finger"*, *"fingers"*, *"eyebrows"*, *"brows"*, or *"sneakers"*.
   - Reference definitions and retention descriptions MUST refer strictly neutrally to `<Subject N>` as the character or subject depicted in `<Picture K>`, letting the reference image pixels supplied to MiniMax-H3 carry 100% of species, body structure, face, markings, fur/skin, and attire identity.
2. **Action Fidelity Without Anatomical Expansion:**
   - When the operator writes a neutral or creature-specific action (e.g., *"`<Subject 1>` runs at the camera on his hind legs and begins lecturing and gesturing"*), prompt compilation preserves the operator's exact stated action and energy without expanding *"gesturing"* into human-only anatomy (*"raising his right index finger"*, *"sweeping his left hand"*).
3. **Positive Visual Style Framing Without Identity Drift:**
   - Channel visual style remains established cleanly in the dedicated positive style-opening lines immediately above `[Shot 1]`, directing lighting, atmosphere, color palette, lens treatment, and rendering medium of the world without instructing MiniMax-H3 to alter the character's underlying species, shape, or defining visual traits from `<Picture K>`.

### 2.2 Default Strict Identity Lock & High-Detail Reference Sizing
1. **Default `fully_preserved` for Character References Across All Channels (Including Stylized):**
   - Every uploaded character reference (`role = reference`) MUST default to **`fully_preserved`** (strict visual faithfulness to `<Picture K>`) on both photorealistic AND stylized channels so MiniMax-H3 preserves unusual, stylized, or non-human character designs intact rather than morphing them to satisfy text priors.
   - Operators retain an explicit per-character manual selector allowing them to downgrade any individual reference to `partially_preserved`, `attribute_transfer`, or `weak_reference` whenever they deliberately want heavy restyling or loose adaptation.
   - Non-character references preserve their natural defaults: pinned keyframes (`Start / Middle / End Frame`) default to `fully_preserved`, Style References default to `attribute_transfer`, and location/set backgrounds default to `partially_preserved` (or `fully_preserved` if manually locked).
2. **High-Detail Reference Sizing With L4 Compute Ceiling:**
   - Character-bearing episodes default to high-detail reference sizing (`max` mode capped cleanly at `<= 1536 px` on the longest edge, never upscaling smaller uploads) so fine character faces, eyes, and markings retain full token resolution without blowing up `O(S^2)` self-attention latency or VRAM on 24 GB Colab L4 runtimes.
   - Oversized character uploads (e.g., `4000×4000` raw photos) are cleanly downscaled to the `<= 1536 px` ceiling prior to encoding, preserving aspect ratio with zero distortion.

---

## 3. Primary Voice Pipeline: Native MiniMax-H3 Acting + Proven ComfyUI Post-Render Voice Swap & In-Room Acoustics

### 3.1 Authoring & Asset Contract (Zero Timestamps, Zero Pre-Synthesized Lines Required)
1. **Create or Clean Master Character Voice Once in Voice Studio:**
   - Voice Studio continues serving as the single voice creation and hygiene workspace: operators design fictional voices from text, clean raw voice recordings (dereverb + denoise + normalization), or optionally train a dedicated own-voice model, saving each reusable voice profile in `{GCS Single Source of Truth}`.
   - Operators do **not** need to synthesize individual episode dialogue lines ahead of time or configure per-line timestamps for default Voice Swap clips.
2. **One-Step Voice Binding in Episode Studio:**
   - To make a character speak with their recurring Voice Studio voice in a clip, the operator simply:
     1. Attaches the character reference (`<Subject N>`) to the clip.
     2. Selects that character's Voice Studio voice on the character's chip (automatically pre-filled if the character already has a linked default voice).
     3. Writes what happens **and** what the character says directly in the clip's plain-English scene description (e.g., *"`<Subject 1>` runs at the camera on his hind legs and says, '...'"*).
   - Clip compilation generates a clean, valid MiniMax-H3 prompt embedding the verbatim spoken dialogue inside `<d>[Language] ...</d>` attributed to `<Subject N> (S1)`, with **zero `<Audio>` reference definitions** and **zero artificial timestamp constraints** fighting MiniMax-H3's acting rhythm.

### 3.2 Zero-Audio-Ref MiniMax-H3 Execution Contract
1. **Clean Native Acting Pass:**
   - When a clip uses **Voice Swap** (the default whenever a speaking character has a linked Voice Studio voice and Precision Override is not enabled), Colab executes MiniMax-H3 Ref2VA with:
     - **Zero standalone `ref_audios` attached** (preventing the verified `2/5` lexical/acoustic bleed and gibberish degradation).
     - **Zero soft audio guides attached** (MiniMax-H3 decides 100% naturally when the character finishes physical movement, opens its mouth, speaks, pauses, and closes its mouth).
     - **Realism LoRA (`r34l1sm`) strictly disabled** on talking clips (preventing verified gibberish-speech and trigger-word leakage), while honoring the operator's chosen render profile (**8-step Turbo default** or **20-step Stock Base**).
2. **Zero Overhead on Silent / Non-Swapped Clips:**
   - Clips with no dialogue or no character voice assigned for swapping skip the post-render voice-swap stage completely (`0 s` added latency, `0` extra GPU memory), preserving MiniMax-H3's native audio untouched.

### 3.3 Proven ComfyUI Post-Render Voice Swap & In-Room Acoustic Pipeline (Zero Handrolled Code)
Immediately after MiniMax-H3 renders a Voice-Swap clip (and after MiniMax-H3 weights offload/yield VRAM cleanly so peak GPU memory stays strictly within Colab L4 limits), the Colab workflow executes a deterministic, 4-stage **proven ComfyUI node pipeline**:

1. **Stage 1 — Proven Vocal vs. Scene-Sound Separation:**
   - Input: MiniMax-H3's rendered clip stereo audio (`32 kHz` lossless).
   - Proven ComfyUI Node: Vocal isolation node from `diodiogod/TTS-Audio-Suite` (defaulting to `Mel-Band RoFormer` / `BS-RoFormer` FP16).
   - Output: Two perfectly time-aligned stems of identical duration:
     - **Isolated Vocal Stem:** Only the character's spoken performance.
     - **Residual Scene Stem:** **100% untouched** footsteps, clothing rustle, object Foley, hallway/room reflections, and background ambience.
2. **Stage 2 — Proven Voice Conversion to Character's Voice Studio Voice:**
   - Input: The **Isolated Vocal Stem** + the character's locked Voice Studio master reference WAV (and verbatim transcript when available) from `{GCS Single Source of Truth}` (or the character's trained `RVC v2` voice model if configured for that character).
   - Proven ComfyUI Node: Unified Voice Changer node from `diodiogod/TTS-Audio-Suite` running **`Seed-VC v2`** for zero-shot conversion from any 6–10s Voice Studio master voice reference (or **`RVC v2`** when a trained character model is bound).
   - Output: **Converted Vocal Stem** preserving **100% frame-accurate timing, syllables, breaths, pacing, and lip synchronization** from MiniMax-H3's native performance (works identically on non-human animals, stylized creatures, and humans because video pixels are never touched), now unmistakably speaking in the character's recurring Voice Studio voice.
   - **Pitch / Register Adaptation:** Supports automatic or per-voice pitch-shift calibration when converting across wide vocal registers (e.g., high/stylized source acting to deep target voice) without robotic artifacts.
3. **Stage 3 — Proven In-Room Acoustic Glue (Eliminating the "Dry Overlay" Sound):**
   - Input: The studio-dry **Converted Vocal Stem**.
   - Proven ComfyUI Node: Proven ComfyUI audio reverb and tonal-shaping node (such as WAS Suite `AudioReverb` / `AudioTools` reverb & EQ) configured via clean room-acoustic presets (`Subtle Room` default, `Hallway / Large Space`, `Outdoor / Open`, or `Dry / Off`) derived from the clip's acoustic setting (or manually selectable per clip).
   - Behavior: Applies a gentle high-pass filter (`80–120 Hz` removing unnatural close-mic boom), subtle distance high-frequency softening, and light short-decay room reflection (**~5–15% wet mix**) so the voice sits physically inside the visible environment alongside the original footsteps and room reflections.
4. **Stage 4 — Proven Native Stem Remix & Parity Packaging:**
   - Proven ComfyUI Node: Stock ComfyUI `AudioMerge` (with level balance and headroom limiting preventing clipping above `-1.0 dBFS` true peak).
   - Output: Final clip soundtrack combining the **Acoustically Seated Converted Vocal Stem** + **100% Untouched Residual Scene Stem**, packaged cleanly with the rendered video at exact A/V duration parity (`|audio_dur - video_dur| <= 0.10 s`, zero dropped or shifted frames).

### 3.4 Chained Multi-Clip Continuations & Cross-Channel Batch Compatibility
1. **FS-042 Chained Runs (`39f` / `51m` Relay):**
   - Within a continuous chained run, every speaking clip's visible output segment passes through the same 4-stage ComfyUI voice-swap pipeline while preserving exact sample counts (`0.000 ms` cumulative A/V drift) and smooth room-tone continuity across clip boundaries.
   - Non-speaking action clips inside the same chain run skip voice swap cleanly while keeping uninterrupted native Foley continuity.
2. **FS-045 Multi-Channel `{FIFO Batch Notebook}` Isolation:**
   - Warm batch sessions switch seamlessly between Voice-Swap episodes, Precision-Override episodes, and non-verbal episodes across different channels with zero leftover character voice references, room-acoustic presets, or LoRAs leaking between episodes.

---

## 4. Secondary Opt-In Mode: Precision Override (Exact Pre-Recorded Line via Proven ComfyUI Hard Audio Lock)

To preserve 100% capability for multi-speaker single-shot dialogue or exact pre-recorded Voice Studio comedic timing — **without** cluttering the default workflow or relying on weak soft audio guides:

1. **Explicit Opt-In Per Clip:**
   - Each clip defaults cleanly to **Voice Swap (Auto Timing)**. An explicit opt-in toggle tucked under a discreet secondary control lets the operator switch a specific clip to **Precision Override (Exact Pre-Recorded Audio)** when needed.
2. **Proven ComfyUI Hard Audio Latent Lock (Replacing Weak Soft Guides):**
   - When Precision Override is active on a clip, Colab MUST NOT use the weak soft `MiniMaxH3AddGuide` hint alone. Instead, it wires **proven ComfyUI hard audio latent locking**:
     - Freezes the assembled Voice Studio speech spans directly in MiniMax-H3's audio latent space (`audio_denoise_mask = 0` during active speech intervals `[start_i, end_i]`, `audio_denoise_mask = 1` during silent action beats so MiniMax-H3 generates real footsteps and ambient sound outside speech) using stock ComfyUI `VAEEncodeAudio` + exact-width `(H=2, W=T_40)` noise mask + `SetLatentNoiseMask` + `LTXVConcatAVLatent` OR the proven `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`) nodes.
     - Enforces `crop_input = False` / exact `800`-sample (32 kHz) framing so zero leading milliseconds are clipped.
     - Supplies the verbatim `<d>[Language] ...</d>` script with speaker attribution so MiniMax-H3 maps locked speech cleanly onto the right character's mouth.
3. **Mandatory In-Room Acoustic Blending & Room-Tone Floor:**
   - Locked dry Voice Studio speech passes through the exact same **Stage 3 In-Room Acoustic Glue** (subtle room reverb + distance EQ) and blends with a continuous low-level ambient room-tone bed (derived from MiniMax-H3's unmasked silent spans when present, or a subtle matching ambient bed) so audio never drops into artificial "digital vacuum" silence when speech starts or stops.
4. **Honest Render-Profile Advisory:**
   - If an operator activates Precision Override while the episode is set to **8-step Turbo**, Studio surfaces a clear, non-blocking plain-English advisory noting that hard audio lock tracks lips most reliably on **20-step Stock Base** (with a 1-click button to switch that episode to 20-step Base if desired).

---

## 5. Simplified Episode Studio UX, Zero Regex Prompt Surgery & Render-Profile Controls

### 5.1 Decluttered Default Clip Authoring
1. **Single Visible Voice Control Per Character:**
   - Inside the top clip builder and on compiled clip cards, the operator sees **one** clean `Voice:` selector right on each attached character chip (displaying the character's linked Voice Studio voice or `None / Native`).
   - By default (Voice Swap mode), the heavy `Dialogue Track (Voice Studio)` box, `Start(s)` timers, `Assemble & Preview` button, and old legacy `<Audio 1..3>` (`Attach Voice & Re-Compact`) bars are **completely hidden**, leaving one clean, obvious workflow.
2. **Opt-In Advanced Disclosures Only:**
   - **Precision Override (Exact Pre-Recorded Line):** Accessible strictly when explicitly toggled on for a clip (revealing pre-recorded take selection, timeline fit bar, and start timing cleanly **before** compiling the clip).
   - **Legacy MiniMax Native Timbre (`<Audio 1..3>`):** Tucked strictly behind a collapsed advanced toggle for backward compatibility, never shown alongside Voice Swap or Precision Override.
3. **Single-Speaker Voice-Swap Integrity & `1 Shot = 1 Beat` Guard:**
   - If an operator assigns **two or more different Voice Studio voices** to speak inside a single clip while in **Voice Swap** mode, Studio immediately displays a clear plain-English warning explaining that Voice Swap converts one voice per clip and offering two clean choices:
     - **Recommended:** Split the dialogue into separate single-speaker clips (`1 shot = 1 beat`, matching top AI filmmaking practice).
     - **Alternative:** Switch that single clip to **Precision Override (Exact Pre-Recorded Audio)** so both voices lock independently on a shared track.
   - Blocking or confirming before render prevents silent multi-speaker voice blending bugs.
4. **Room Acoustics Preset Control:**
   - Each Voice-Swap (or Precision-Override) clip exposes a simple, optional room-sound preset (`Auto / Subtle Room` default, `Hallway / Echo`, `Outdoor`, `Dry`) defaulting intelligently from the clip's setting without requiring extra clicks.

### 5.2 Complete Elimination of Post-Compile Regex Prompt Patching
1. **Zero Regex Surgery on Compiled Prose:**
   - Post-compile regex stripping or gluing of `<d>...</d>` lines onto compiled scene prose is permanently removed — eliminating mangled half-sentences and prompt/audio timeline contradictions at the root.
2. **Clean Re-Compile State Machine:**
   - If the operator changes a clip's spoken wording, swaps its linked character voice mode (e.g., switching between Voice Swap and Precision Override), or modifies Precision Override timing *after* compiling, Studio deterministically marks the clip **`Needs Re-Compile`** and provides a single **`Re-Compile Clip`** action that cleanly regenerates the full 6-section prompt around the updated state (refusing to publish/render an out-of-sync clip silently).

### 5.3 Render-Profile Default & Manual Control
1. **8-Step Turbo Default Everywhere:**
   - Both single-episode rendering (`{Direct Studio Notebook}`) and batch queueing (`{FIFO Batch Notebook}`) continue defaulting to **8-step Turbo** everywhere per operator preference.
2. **Clean Manual Per-Episode Switch to 20-Step Stock Base:**
   - Every episode exposes one clear per-episode toggle (**`8-Step Turbo (Default)`** ↔ **`20-Step Base (Max Detail)`**), where 20-step Base uses official Stock MiniMax-H3 settings (`int8_convrot`, 20 steps, `res_multistep` + `simple`, `shift_video = 12.0`, `shift_audio = 3.0`, zero Turbo LoRA, zero Realism LoRA on talking clips).
3. **`{Public TikTok-Style Website}` Isolation:**
   - Public website single-clip (`<= 15s`) limits and safety boundaries remain strictly unchanged.

---

## 6. Operational Budgets, Hardware Ceilings & Exhaustive Edge-Case Failure Matrix

### 6.1 Mandatory Operational & Performance Budgets

| Operation / Surface | Mandatory Budget | Failure-Isolation Boundary |
|---|---|---|
| **Startup Dependency & ComfyUI Floor Check (All 3 Episode Notebooks)** | Fail-fast preflight completes in `<= 5 s` **before** downloading model weights or starting clip renders | Immediately aborts with exact missing node/version diagnostics if ComfyUI `< v0.49.1` or any required stock / `TTS-Audio-Suite` / reverb / (when needed) `T8mars` node is absent. |
| **Post-Render Voice Swap Latency (Colab L4 24 GB)** | **`<= 20 s` hard ceiling** per 5–15s talking clip (expected `5–15 s`: Mel-Band RoFormer `~2–4 s` + `Seed-VC v2` `~5–12 s` or `RVC v2` `~1–3 s` + reverb & `AudioMerge` `< 1 s`) | Silent/non-swapped clips incur **`0 s`** overhead; a Voice-Swap error fails the clip loudly with diagnostic context rather than silently publishing an unswapped wrong voice. |
| **Peak GPU VRAM During Voice Swap (Colab L4 24 GB)** | **`<= 4.5 GB` peak VRAM** during separation + conversion (executed strictly sequentially after MiniMax-H3 unloads/offloads) | Zero CUDA OOM on 24 GB L4 runtimes; deterministic GPU cache cleanup between MiniMax-H3 and Voice-Swap stages. |
| **Reference Image Resolution Cap on L4** | High-detail sizing capped deterministically at **`<= 1536 px`** longest edge (never upscaled) | Prevents `O(S^2)` self-attention latency blowups (`2–4×` slowdowns) and VRAM spikes from raw 4K character uploads while retaining fine non-human identity markings. |
| **Output Audio Quality & A/V Parity** | `|audio_dur - video_dur| <= 0.10 s`; true peak `<= -1.0 dBFS` (zero digital clipping); exact frame count preserved across standalone and FS-042 chained clips | Fails fast (`AUDIO_VIDEO_PARITY_BREACH` or `AUDIO_CLIPPING_BREACH`) if duration diverges or output waveform is empty/corrupt. |
| **Studio Prompt Compilation & UI Responsiveness** | Local Studio UI interaction `< 100 ms`; prompt compilation outputs strictly appearance-neutral valid 6-section prompts with zero regex post-patching | Validator fails fast locally before publish/render if prohibited fabricated anatomy terms or broken prompt fragments appear. |

### 6.2 Exhaustive Edge Cases & Deterministic Failure Modes

| Code | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior |
|---|---|---|
| **EC-01** | Operator uploads a non-human character (e.g., upright tuxedo cat, robot, alien) into `People` on a stylized channel | Prompt compilation stays 100% appearance-neutral (zero *"person"*, *"hairstyle"*, *"skin"*, *"outfit"*, *"hands"*, *"index finger"* words); character defaults to `fully_preserved` at high-detail capped sizing (`<= 1536 px`). |
| **EC-02** | Operator explicitly wants heavy restyling of a raw character photo on a stylized channel | Operator switches that character's lock control manually to `partially_preserved`; system honors the manual choice cleanly without re-introducing invented human anatomy words. |
| **EC-03** | Clip has **no** dialogue or no character voice assigned for swapping | Post-render voice swap is bypassed completely (`0 s` extra runtime); MiniMax-H3 native audio and Foley are exported untouched. |
| **EC-04** | Voice-Swap clip renders in MiniMax-H3, but MiniMax-H3 produced almost no detectable speech (near-silent isolated vocal stem below energy threshold) | Fail fast with a clear, actionable diagnostic (`VOICE_SWAP_EMPTY_VOCAL_STEM` — explaining that MiniMax-H3 did not speak audibly on this seed and suggesting a re-roll) instead of silently exporting silence or an unswapped clip. |
| **EC-05** | Operator assigns **2 different speaking characters** with different Voice Studio voices inside one clip while in **Voice Swap** mode | Studio immediately detects multi-speaker Voice-Swap collision before publish/render, explaining that Voice Swap handles 1 speaking voice per clip and offering 1-click split guidance (`1 shot = 1 beat`) or switching that clip to **Precision Override (Exact Pre-Recorded Audio)**. |
| **EC-06** | Character has a linked Voice Studio voice whose master reference WAV is missing, deleted, or unreadable in `{GCS Single Source of Truth}` | Fails fast locally before publish/enqueue AND at Colab preflight (`MISSING_VOICE_STUDIO_REFERENCE`) with the exact voice ID — never silently falls back to MiniMax-H3's generic unswapped voice. |
| **EC-07** | Voice-Swap clip uses **8-step Turbo** (default) vs **20-step Stock Base** | Both execute the exact same zero-ref MiniMax-H3 + ComfyUI post-render voice-swap chain cleanly with zero Realism LoRA on talking clips; neither silently switches the operator's chosen render profile. |
| **EC-08** | Operator opts into **Precision Override (Hard Audio Lock)** while episode is still on **8-step Turbo** | Studio surfaces a clear, non-blocking advisory recommending **20-step Stock Base** for tight hard-locked lip-sync (with 1-click switch), while still respecting the operator's choice if they proceed. |
| **EC-09** | Precision Override audio has silent gaps before or after speech (e.g., `0.0–2.5s` run-up, `2.5–7.9s` speech) | Hard audio latent lock freezes `audio_denoise_mask = 0` strictly across `[2.5s, 7.9s]` and leaves `audio_denoise_mask = 1` across silent beats for native footsteps/room tone, then blends subtle room reverb + continuous ambient room-tone floor across the full clip so there is zero silence pumping. |
| **EC-10** | Precision Override input WAV length is not a multiple of `800` samples at `32 kHz` | Aligned/padded deterministically to exact `800`-sample boundary with `crop_input = False`, eliminating the upstream `12.5 ms` leading-sample cut. |
| **EC-11** | Operator edits a clip's spoken wording, linked voice, or voice mode *after* compiling | Zero regex patching runs; clip transitions cleanly to `Needs Re-Compile`, blocking publish/render until the operator clicks `Re-Compile Clip` (generating a clean, contradiction-free 6-section prompt). |
| **EC-12** | Colab ComfyUI build is `< v0.49.1` OR `TTS-Audio-Suite` / required nodes fail to load at runtime | Startup node probe fails fast immediately before downloading model weights or burning GPU minutes, naming the exact missing version or node(s). |
| **EC-13** | Oversized raw character reference (e.g., `4096×4096` PNG) is attached on Colab L4 | Automatically resized cleanly to `<= 1536 px` longest edge (preserving aspect ratio) before MiniMax-H3 encoding, preventing `2–4×` L4 slowdown and OOM. |
| **EC-14** | FS-042 chained multi-clip continuation contains a mix of silent action clips and Voice-Swap talking clips | Silent clips bypass voice swap cleanly; talking clips swap only their visible output window's vocal stem while preserving exact sample counts (`0.000 ms` A/V drift) and consistent room acoustics across the chain. |
| **EC-15** | FS-045 warm `{FIFO Batch Notebook}` drains consecutive episodes across different channels (Episode 1: stylized Voice-Swap cat → Episode 2: silent action → Episode 3: 20-step Base Precision Override) | Complete per-episode state isolation: voice refs, room presets, LoRAs, render profiles, and audio masks reset cleanly per episode with zero leakage across episodes. |
| **EC-16** | Extreme vocal register shift during voice conversion (e.g., high-pitched native MiniMax voice converted to a deep bass character voice) | Pitch-adaptation handling in the proven ComfyUI Voice Changer node preserves natural timbre and intelligibility without chipmunk or metallic distortion; operator can adjust optional per-voice pitch bias if desired. |

---

## 7. Objectively Measurable `{correct required outputs}` & Mandatory Live Verification Criteria

Implementation MUST NOT be declared `{sufficient}` or complete until **all** of the following objectively measurable `{correct required outputs}` pass with zero `{errors}`:

### 7.1 Automated Prompt, Contract & UI Verification
1. **Appearance-Neutrality & Strict Lock Verification:**
   - Compiling clips with character references from `People`, `Assets`, and `Sets` across both photorealistic and stylized channels produces valid 6-section prompts containing **zero** unrequested fabricated human terms (*"the person"*, *"hairstyle"*, *"skin"*, *"clothing"*, *"outfit"*, *"arms"*, *"hands"*, *"index finger"*, *"eyebrows"*), defaults character references to `fully_preserved`, caps reference resolution at `<= 1536 px`, and preserves manual override to `partially_preserved`.
2. **Zero Regex Prompt-Patching & Re-Compile State Verification:**
   - Post-compile regex prompt surgery is absent; modifying clip dialogue or voice mode transitions the clip cleanly to `Needs Re-Compile`, blocks stale publish/render, and cleanly regenerates valid prose on re-compile with zero mutilated fragments.
3. **Notebook ComfyUI Graph & Startup Probe Contract Assertions (All 3 Episode Notebooks):**
   - Startup preflight enforces ComfyUI `>= v0.49.1` and verifies presence of all required stock ComfyUI, `TTS-Audio-Suite` (Mel-Band RoFormer vocal separation + unified Voice Changer), reverb/EQ, and (for Precision Override) hard audio latent lock nodes.
   - Default Voice-Swap graphs verify: **zero** `ref_audios`, **zero** soft `MiniMaxH3AddGuide(audio=...)`, **zero** Realism LoRA on talking clips, and deterministic wiring of `Vocal Isolation → Voice Conversion → In-Room Acoustic Glue → Stock AudioMerge`.
   - Opt-in Precision-Override graphs verify: true hard audio latent lock (`audio_denoise_mask = 0` on speech spans, `1` on silent spans), exact `800`-sample alignment / `crop_input = False`, subtle room reverb + continuous ambient bed, and **zero** soft-guide-only fallback.
   - Zero custom handrolled audio DSP or DiT sampler code files exist anywhere in the repository or notebooks.
4. **Live Headless Browser E2E Verification (`platodoom films` Episode Studio):**
   - Default Episode Studio clip builder and clip cards show strictly **one** clean character-voice control on the character chip; legacy `<Audio 1..3>` bars and stacked Dialogue Track panels are hidden by default.
   - Assigning 2 distinct swapped voices inside one Voice-Swap clip triggers the multi-speaker advisory clearly.
   - Toggling Precision Override reveals exact pre-recorded audio controls cleanly (plus the non-blocking 20-step Base advisory when on 8-step Turbo), and toggling **8-Step Turbo ↔ 20-Step Base** persists accurately per episode with zero console errors.

### 7.2 Mandatory Live Colab End-to-End Runtime Reality Proof (A/B Verification Spike)
Before final sign-off, execute a real **5–10 second tuxedo cat (`tiniman_ortho.jpeg`) + Voice Studio voice (`dev homo`)** end-to-end validation directly on a live **Colab L4 (24 GB)** GPU runtime comparing both modes side-by-side:

1. **Track B (Primary Default — Voice Swap):**
   - Render `tiniman_ortho.jpeg` on a stylized channel with zero `<Audio>` references → ComfyUI `TTS-Audio-Suite` Mel-Band RoFormer vocal split → `Seed-VC v2` voice conversion using `dev homo`'s cleaned Voice Studio master reference from `{GCS Single Source of Truth}` → subtle room reverb & distance EQ → stock ComfyUI `AudioMerge` onto untouched native footsteps & hallway ambience.
2. **Track A (Secondary Opt-In — Precision Override Hard Audio Lock):**
   - Render the same character using an assembled Voice Studio WAV hard-locked via proven ComfyUI `audio_denoise_mask = 0` (20-step Base) + subtle room reverb + ambient room-tone floor.
3. **Required Measurable Passing Telemetry & Media Inspection:**
   - **Visual Identity Proof:** Direct frame inspection confirms the rendered character is faithfully the black-and-white tuxedo cat from `tiniman_ortho.jpeg` (zero human-man morphing).
   - **Lip-Sync & Timing Proof:** Direct audio-video inspection confirms the cat's muzzle opens and closes tightly in sync with every spoken syllable (zero premature voiceover during silent running, zero silent mouth movement after speech ends).
   - **Voice Identity & In-Room Realism Proof:** Audible verification confirms unmistakable `dev homo` voice likeness seated naturally inside the scene alongside unbroken, audible native footsteps and hallway ambience (zero dry podcast-overlay effect, zero digital silence dropout).
   - **Live Compute & Parity Telemetry Proof:** Live Colab telemetry confirms post-render voice swap completes in **`<= 20 s`** (target `5–15 s`) with peak swap VRAM **`<= 4.5 GB`** (zero L4 OOM), `ffprobe` confirms exact expected frame count, `|audio_dur - video_dur| <= 0.10 s`, and true peak `<= -1.0 dBFS`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-046 Part 3 of 3 (All 3 Colab Episode Notebooks & Colab Staging)

**Run ID:** `20261228T063308-904-s11l`  
**Branch:** `agent/codebase-mapper-20261228T063308-904-s11l`  
**Target Specification:** [functional_specification_046.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/functional_specification_046.md) (§1.3 `[F-01..F-08]`, §2.2 #2, §3.2, §3.3, §3.4, §4, §5.3, §6 `[EC-03, EC-04, EC-06, EC-07, EC-09, EC-10, EC-12..16]`, §7.1 #3 ONLY)  
**Primary Research Reference:** [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/docs/voice_cloning_and_minimax_h3_research.md)  
**Glossary Alignment:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Scope Boundaries & Current Project Shape

### 1.1 Strict Part 1 / Part 2 / Part 3 Ownership Boundaries
- **Merged on `main` (READ-ONLY — DO NOT EDIT in Part 3):**
  - **Part 1 (`5187d66`):** `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`
  - **Part 2 (`b1a0c0c`):** `platodoom/films.py`
  - **Disjoint / Out of Scope (DO NOT EDIT):** `platodoom/batch_queue.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.
- **In-Scope Part 3 Writable Surfaces:**
  1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}` for `base_20step`, `base_30step`, `realism_30step` — **7 cells**)
  2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` for `turbo_8step` default — **6 cells**)
  3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}` warm multi-channel drainer for `queue/episodes/` — **6 cells**)
  4. `platodoom/films_colab.py` (Direct Studio & Batch notebook `@param` stamping, manifest profile alignment, staging)
  5. Test suites: new dedicated `tests/test_fs046_part3_*.py` plus targeted evolution of existing Colab notebook contract assertions in `tests/test_fs042_part3_colab_relay_engine.py`, `tests/test_fs043_part4_colab_audio_guided_rendering.py`, and (if needed) `tests/test_fs038_part2_colab_graphs.py`.
- **Bundle & Repo Hygiene Invariants:**
  - `platodoom/bundle.py` (`L194-L196`) and `bin/platodoom.mjs` already include all 3 episode notebooks and `platodoom/films_colab.py` in the exact 183-entry `RUNTIME_BUNDLE_MANIFEST` (verified by `test_fs046_part1_neutral_compiler_and_voice_contracts.py:L1264`). Adding zero new runtime `.py` files keeps bundle parity intact.
  - Zero custom ComfyUI node files may exist in the repository (`tests/test_fs042_part3_colab_relay_engine.py:L321` enforces `list(REPO_ROOT.rglob("*custom_nodes*")) == []`; FS-046 §7.1 #3 forbids custom handrolled audio DSP or DiT sampler code). All ComfyUI custom nodes are installed on Colab from pinned upstream repositories.
  - Cell counts `(engine=7, turbo8=6, batch=6)`, empty `outputs: []` on all code cells, zero secret tokens, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone` are strictly enforced across existing tests.

### 1.2 Active Entry Points & Notebook Cell Architecture

| Entry Point / Artifact | Cells | Role & Active Runtime Flow |
| :--- | :---: | :--- |
| `platodoom/films_colab.py` | — | Stamps tracked `.ipynb` templates in memory (`build_configured_episode_notebook_dict`, `build_configured_batch_notebook_dict`), aligns manifests (`_align_manifest_for_target_profile`), stages to local `0o600` cache + GCS + optional Drive launcher shell (`stage_episode_colab_notebook`, `stage_batch_colab_notebook`), and launches `open_tab` or Selenium `autorun` (`launch_episode_on_colab`, `start_batch_colab_autorun`). |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | 7 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + `resolve_episode_render_flags` + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation node install + `probe_minimax_quant_kernels` + `resolve_minimax_precision_and_vae` · **C3** HF weights download (+ early `discover_episode_on_gcs` boot-skip for Realism LoRA) · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Render loop (single + FS-042 Choice A relay chains + FS-043 dialogue staging/remux) · **C6** Watermark + `stitch_episode_with_music_bed` + web delivery publish. |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | 6 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation install + precision matrix · **C3** HF weights + 8-step Turbo v1.1 LoRA download · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Render loop (single + Choice A relay chains) + `concat_draft_clips_uniform` + watermark + web delivery publish. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | 6 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + FIFO lease/fencing/heartbeat + `emit_batch_receipt_and_unassign` + watermark + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation install + precision matrix · **C3** HF weights + conditional Realism/Turbo LoRA boot preload · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Strict FIFO drain loop (`queue/episodes/` + `platodoomsocial/queue/`), per-episode profile switching, Choice A relay checkpointing, `stitch_episode_with_music_bed`, web delivery publish, `runtime.unassign()`. |

---

## 2. End-to-End Dataflow & Storage Contracts (Merged Part 1 & Part 2 -> Colab Part 3)

### 2.1 `{GCS Single Source of Truth}` Object Layout
1. **Episode Manifest:** `channels/<channel_id>/episodes/<episode_id>/episode.json` (or `job_doc["manifest_object_path"]` under `platodoomsocial/` for website submissions).
2. **Voice Studio Master Library (`platodoom/voice_studio.py:L478-L680`):**
   - Master reference WAV: `refs/voices/<voice_id>/master_ref.wav` (or flat `refs/voices/<file>.<ext>`).
   - Metadata: `refs/voices/<voice_id>/voice_meta.json` containing `voice_id`, `display_name`, `language`, `ref_text`, `duration_sec`, `sample_rate`, optional `pitch_shift_semitones` (`float | None` in `[-12.0, +12.0]`), optional `rvc_model_gcs_path` (`str | None`, relative GCS path under `refs/voices/<voice_id>/...` ending in `VALID_RVC_MODEL_EXTENSIONS`, e.g. `.pth` / `.zip`).
3. **Precision-Override Assembled Dialogue Artifacts (`platodoom/dialogue_assembler.py:L970-L1430`):**
   - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<tok>_master_48k.wav` (48 kHz 16-bit stereo, exact `T_aud * 1200` samples, `-17 LUFS`, `TP <= -1.5 dBFS`).
   - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<tok>_guide_32k.wav` (32 kHz 16-bit stereo, exact `T_aud * 800` samples, `% 800 == 0`).
   - Custom GCS metadata on `guide_32k.wav`: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate="32000"`, `channels="2"`, `audio_vae_crop_input="false"`, `speech_spans` (compact JSON), `speech_token_spans` (JSON `[[s_tok, e_tok], ...]`), `room_acoustics_preset`, `room_acoustics_resolved`.
4. **Colab Render Checkpoints & Relay Batons (`platodoom/channels.py` / Notebook Cell 5):**
   - Standalone clip: `<ep_gcs_prefix>/(draft_)?clip_<tok>.mp4`
   - Assembled chain: `<ep_gcs_prefix>/(draft_)?chain_<start>_to_<end>.mp4`
   - Per-clip relay checkpoints (`relay_checkpoint_paths`): `<ep_gcs_prefix>/relay/(draft_)?clip_<tok>_{video.mp4, audio.flac, tail_video.latent, tail_audio.latent}`
   - Checkpoint metadata: `<ep_gcs_prefix>/relay/(draft_)?relay_meta.json` (schema v1.0, keyed by natural-width `clip_token`: `"01"`, `"02"`, ..., `"100"`, storing `dialogue_track_hash`, `audio_sample_rate`, `target_audio_tokens`, `segment_kind`, `relay_role`).
5. **FIFO Batch Queue Jobs:** `queue/episodes/<batch_job_id>.json` (`manifest_object_path`, `render_profile_id`, `channel_id`, `target_id`, `gcs_output_prefix`, `watermark_enabled`, `lease`).

### 2.2 Merged Part 1 `episode.json` & Per-Clip Schema Contracts (Read-Only Producers)
Produced and validated by `platodoom/channels.py:validate_episode_manifest` (`L9620-L10050`), `platodoom/channels.py:ChannelGCSStore.validate_episode_assets_on_gcs` (`L13550-L13720`), `platodoom/dialogue_assembler.py`, and `platodoom/visual_styles.py`:

- **Episode-Level Fields:**
  - `ref_image_size`: `"max"` (default for character-bearing episodes on both photorealistic & stylized channels) or `"match"`.
  - `ref_image_max_edge_px`: `1536` (`REF_IMAGE_MAX_EDGE_PX = 1536`, strictly validated `1..1536`).
  - `render_profile`:
    ```json
    {
      "profile_id": "turbo_8step | base_20step | base_30step | realism_30step",
      "workflow_mode": "draft_turbo_8step | final_base_zero_lora | final_30step_realism",
      "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb | notebooks/MiniMax_H3_Episode_Engine.ipynb",
      "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb | MiniMax_H3_Episode_Engine.ipynb",
      "use_realism_lora": false,
      "realism_lora_strength": 0.0,
      "realism_trigger_token": "",
      "steps": 8 | 20 | 30,
      "sampler": "euler | res_multistep",
      "scheduler": "simple | beta",
      "shift_video": 6.0 | 12.0,
      "shift_audio": 3.0,
      "quantization": "int8_convrot",
      "precision_override_turbo_advisory": true
    }
    ```
    Specifically, `RENDER_PROFILE_REGISTRY["base_20step"]` (`platodoom/channels.py:L350-L370`) locks: `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `quantization="int8_convrot"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `backing_notebook="notebooks/MiniMax_H3_Episode_Engine.ipynb"`.
- **Per-Clip Fields (`episode["clips"][i]`):**
  - `voice_mode`: one of `("voice_swap", "precision_override", "legacy_timbre", "native")` (`VALID_CLIP_VOICE_MODES`, `channels.py:L204`).
  - `dialogue_mode`: `"dialogue_allowed"` | `"non_verbal_only"`.
  - `voice_swap`: `None` unless `voice_mode == "voice_swap"`, otherwise (`channels.py:L3760-L3772`):
    ```json
    {
      "voice_id": "dev_homo",
      "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
      "character_ref": "refs/people/tiniman_ortho.jpeg",
      "subject_slot": 1,
      "speaker_tag": "S1",
      "language": "English",
      "ref_text": "...",
      "pitch_shift_semitones": null,
      "rvc_model_gcs_path": null
    }
    ```
  - `room_acoustics_preset`: `"auto" | "subtle_room" | "hallway" | "outdoor" | "dry"` (`VALID_ROOM_ACOUSTICS_PRESETS`, `channels.py:L205`).
  - `room_acoustics_resolved`: resolved DSP contract from `ROOM_ACOUSTICS_PRESET_SPECS` (`channels.py:L206-L241`):
    - `subtle_room`: `wet_mix=0.10`, `highpass_hz=100`, `hf_rolloff_hz=8500`, `decay_sec=0.35`
    - `hallway`: `wet_mix=0.15`, `highpass_hz=110`, `hf_rolloff_hz=7500`, `decay_sec=0.85`
    - `outdoor`: `wet_mix=0.05`, `highpass_hz=90`, `hf_rolloff_hz=9500`, `decay_sec=0.18`
    - `dry`: `wet_mix=0.0`, `highpass_hz=80`, `hf_rolloff_hz=None`, `decay_sec=0.0`
  - `dialogue_track` (when `voice_mode == "precision_override"`):
    - `mode="voice_studio_locked"`, `target_frame_count`, `target_audio_tokens` (`207/405/603` standalone; `170/255/340/425/510` chained), `assembled_guide_32k_gcs_path`, `assembled_master_48k_gcs_path`, `assembled_guide_sample_count`, `assembled_master_sample_count`, `dialogue_track_hash` (64-hex SHA-256), `audio_vae_crop_input=False`, `ambient_bed_enabled=True`, `speech_spans` (`[{line_id, start_sec, end_sec, speaker_id, voice_id, character_ref, subject_slot, start_token, end_token}]`), `speech_token_spans` (`[[s_tok, e_tok], ...]`), `silent_spans` (`[{start_sec, end_sec, start_token, end_token}]`), `room_acoustics_preset`, `room_acoustics_resolved`.

### 2.3 Current Runtime Dataflow (Before Part 3)
1. **Launch (`platodoom/films_colab.py`):**
   - Direct Studio: `launch_episode_on_colab` (`L2324`) -> `stage_episode_colab_notebook` (`L1283`) -> `_align_manifest_for_target_profile` (`L1236`) -> `store.publish_episode_manifest` / `ensure_episode_dialogue_tracks_assembled` + `validate_episode_assets_on_gcs` -> `build_configured_episode_notebook_dict` (`L1010`) -> writes local `0o600` `.ipynb` + GCS backup + Drive launcher (`open_tab`) or Selenium upload (`autorun`).
   - Batch: `start_batch_colab_autorun` (`L5100+`) / `batch_orchestrator.py` (`L955`) -> `_queue_requires_turbo_preload` (`L4255`) -> `stage_batch_colab_notebook` (`L3521`) -> `build_configured_batch_notebook_dict` (`L3311`) -> Selenium supervisor drains `queue/episodes/`.
2. **Colab Boot & Preflight (All 3 Notebooks Cells 1–4):**
   - Cell 1 authenticates GCS via service account secret and probes `VRAM_GB` (`>= 21.0 GiB`).
   - Cell 2 clones `ComfyUI` (`--depth 1`, **no version check**) + `ttulttul/ComfyUI-Minimax-H3-Continuation`, runs `probe_minimax_quant_kernels` + `resolve_minimax_precision_and_vae` (`>= 70 GiB -> bf16`, `>= 35 GiB -> int8_convrot`, `21–34.9 GiB L4 -> w6a8`, fallback `fp8_scaled`).
   - Cell 3 downloads Qwen3-VL, Video VAE, Audio VAE, Diffusion model (+ Realism LoRA on Engine unless Base/all dialogue-locked; + Turbo LoRA on Turbo8; conditional LoRAs on Batch).
   - Cell 4 launches ComfyUI with `--cache-none` and polls `/object_info/<node>` for the 29 nodes in `REQUIRED_EPISODE_NODES`.
3. **Colab Clip Render & Muxing (Cell 5, plus Engine Cell 6):**
   - Stages visual refs via `stage_reference_image_for_comfy` (copies unpinned refs verbatim; center-crops pinned keyframes without resolution cap).
   - For `dialogue_track.mode == "voice_studio_locked"`: downloads hash-scoped `guide_32k.wav` + `master_48k.wav`, verifies exact RIFF sample counts, wires **soft** `MiniMaxH3AddGuide(audio=..., frame_idx=0|39)`, disables Realism LoRA, forces `scheduler="simple"`, renders, and **discards 100% of MiniMax-H3 audio** via `remux_standalone_clip_with_master_audio` (standalone) or `encode_master_wav_to_relay_flac` (chained) with zero room acoustics and zero ambient bed.
   - For non-dialogue-locked clips: ignores `voice_mode`, `voice_swap`, and `room_acoustics_preset`; executes MiniMax-H3 (with `scheduler="beta"` on Engine/Batch even for `base_20step`, and with Realism LoRA active even on talking `voice_swap` clips if `use_realism_lora=True`); exports raw MiniMax-H3 audio untouched.
   - Stitches episode via `stitch_episode_with_music_bed` (Engine Cell 6, Batch Cell 5) or `concat_draft_clips_uniform` (Turbo8 Cell 5), applies watermark, and calls `package_and_publish_web_delivery`.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 Merged Read-Only Domain Contracts (Reference Parity Anchors)
- `platodoom/channels.py`:
  - `RENDER_PROFILE_REGISTRY["base_20step"]` (`L350-L370`), `DEFAULT_RENDER_PROFILE_ID` (`L299`), `resolve_render_profile` (`L7305-L7505`)
  - `VALID_CLIP_VOICE_MODES` (`L204`), `VALID_ROOM_ACOUSTICS_PRESETS` (`L205`), `ROOM_ACOUSTICS_PRESET_SPECS` (`L206-L241`), `resolve_room_acoustics_preset` (`L3375-L3396`), `resolve_clip_voice_mode` (`L3426-L3477`), `compute_dialogue_speech_spans` (`L3252-L3347`)
  - `ChannelGCSStore.validate_episode_assets_on_gcs` (`L13550-L13720`) — already verifies `voice_swap` `master_ref.wav` (+ optional `rvc_model_gcs_path`) locally at publish/stage time.
- `platodoom/dialogue_assembler.py`:
  - `align_sample_count_800(sample_count: int) -> int` (`L132-L144`)
  - `align_wav_32k_to_800_samples(input_wav_path, output_wav_path) -> Dict[str, Any]` (`L147-L315`) — pure-stdlib RIFF tail-padder (`crop_input=False`, 0 leading samples dropped); mirror this exact logic in notebook Cell 5 helpers for Colab self-containment.
- `platodoom/visual_styles.py`:
  - `REF_IMAGE_MAX_EDGE_PX = 1536`, `compute_capped_ref_dimensions(w, h, max_edge_px=1536)`, `validate_ref_image_max_edge_px(raw, default=1536)`.
- `platodoom/voice_studio.py`:
  - `build_structured_voice_paths(voice_id)` (`L478`), `resolve_voice_master_ref_gcs_path(voice_id_or_path)` (`L539`), `verify_voice_studio_reference_on_gcs(...)` (`L637`).

### 3.2 `platodoom/films_colab.py` (In-Scope Reusable Functions)
- `build_configured_episode_notebook_dict(*, channel_id, episode_id, gcs_bucket, gcs_project_id, aspect_ratio, render_profile, reroll_clip, repo_dir, env, ...)` (`L1010-L1180`) -> returns `(nb, resolved_profile, nb_name, template_path_str)`. Stamps `#@param` lines in-memory via `_stamp_param_line` (`L966-L977`).
- `_align_manifest_for_target_profile(manifest, target_profile)` (`L1236-L1292`) -> aligns `manifest["render_profile"]` and `r34l1sm` trigger state before publish.
- `stage_episode_colab_notebook(store, channel_id, *, episode_id, manifest, render_profile, reroll_clip, publish_first, sync_to_drive, ...)` (`L1283-L1555`) -> publishes/verifies GCS episode, auto-assembles locked dialogue tracks, calls `validate_episode_assets_on_gcs`, configures & caches notebook.
- `build_configured_batch_notebook_dict(*, queue_kind, gcs_bucket, gcs_project_id, worker_id, preload_turbo_lora, lease_ttl_sec, heartbeat_interval_sec, session_soft_limit_sec, nvme_min_free_gb, precision, ...)` (`L3311-L3457`).
- `stage_batch_colab_notebook(...)` (`L3521-L3685`), `_queue_requires_turbo_preload(queue_kind, queue_demand_info)` (`L4255-L4260`), `_queue_requires_realism_preload(queue_kind, queue_demand_info)` (`L4263-L4269`).

### 3.3 Shared Functions Across All 3 Episode Notebooks (Cell 1–6)
All 3 notebooks share a nearly identical set of Cell 2, Cell 4, and Cell 5 primitives (must be evolved in strict parity across Engine, Turbo8, and Batch):
- **Cell 1:** `HeadlessGCSColabClient` (`head_object`, `get_json`, `download_cached`, `download_to_path`, `download_many_parallel`, `upload_file`), `resolve_manifest_asset_gcs_path`, `discover_episode_on_gcs`, Engine's `resolve_episode_render_flags` (`Engine C1:L527-L566`).
- **Cell 2:** `probe_minimax_quant_kernels(comfy_dir)` (`L53-L125`), `resolve_minimax_precision_and_vae(requested_precision, vram_gb, kernel_probe)` (`L128-L223`).
- **Cell 3:** `download_hf_weight(repo_id, remote_name, rel_path, min_bytes)` (used both at boot and lazily inside graph builders).
- **Cell 4:** `REQUIRED_EPISODE_NODES` (29 official Choice A relay nodes) + ComfyUI server subprocess (`--cache-none`) + `/object_info/<node>` startup polling loop.
- **Cell 5:**
  - Relay & dialogue contracts: `format_clip_index_token`, `relay_checkpoint_paths`, `expected_relay_clip_counts`, `is_dialogue_track_locked`, `clip_dialogue_hash`, `resolve_clip_dialogue_spec`, `probe_wav_exact_samples`, `verify_dialogue_wav_pair`, `download_dialogue_wav_pair_hash_scoped`, `load_relay_meta`, `save_relay_meta`, `check_clip_dialogue_hash_match`, `record_clip_relay_meta`.
  - Audio & muxing helpers: `encode_master_wav_to_relay_flac`, `resample_relay_flac_to_48k`, `remux_standalone_clip_with_master_audio`, `resample_standalone_clip_audio_to_48k`, `should_reuse_standalone_clip_checkpoint`, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan` (+ Turbo8 `concat_draft_clips_uniform`).
  - Asset staging: `stage_reference_image_for_comfy(src_path, dst_path, *, frame_role, target_width, target_height, ar_tolerance)` (`Engine C5:L1449-L1549`, `Turbo8 C5:L1684-L1784`, `Batch C5:L1464-L1564`), plus per-notebook asset stagers (`_stage_engine_clip_assets` `Engine C5:L3358`, `_stage_turbo8_clip_assets` `Turbo8 C5:L3480`, `_stage_batch_clip_assets` `Batch C5:L4117`).
  - ComfyUI graph builders:
    - Engine: `build_realism_production_graph` (`L1656-L1835`), `build_realism_relay_clip_graph` (`L1838-L2223`)
    - Turbo8: `build_turbo8_clip_graph` (`L1855-L2010`), `build_turbo8_relay_clip_graph` (`L2013-L2370`)
    - Batch: `build_episode_clip_graph` (`L1662-L1848`), `build_episode_relay_clip_graph` (`L1851-L2259`)
  - ComfyUI execution & polling: `submit_comfyui_clip` / `submit_comfyui_relay_pass` (Engine/Turbo8), `submit_comfyui_clip_fenced` / `submit_comfyui_relay_pass_fenced` (Batch), `_clear_comfy_execution_cache` (Batch `L3968-L3971`).
  - Final stitching: `stitch_episode_with_music_bed` (`Engine C6:L528-L1105`, `Batch C5:L3372-L3950`) and byte-identical `_apply_platodoom_watermark_standalone`.

---

## 4. Required Code Edits, Gaps & Upstream/Downstream Callers

### 4.1 Gap-by-Gap Map Across All 3 Episode Notebooks

#### Gap 1 — ComfyUI `>= v0.49.1` Version Floor, Proven Node Pack Installation & `<= 5 s` Pre-Download Preflight (`F-03`, `F-08`, `EC-12`, `§6.1`, `§7.1 #3`)
- **Affected Cells:** Cell 2, Cell 3, and Cell 4 of **all 3 episode notebooks** (`Engine`, `Turbo8`, `Batch`).
- **Root-Cause Gaps:**
  1. Cell 2 clones `ComfyUI` (`--depth 1`) and `ComfyUI-Minimax-H3-Continuation` ONLY — zero ComfyUI version floor verification (`>= v0.49.1`, needed to avoid `v0.48.0` Ref2VA reference-sheet freeze), and zero installation of:
     - `diodiogod/TTS-Audio-Suite` (Mel-Band RoFormer / BS-RoFormer vocal isolation + unified `Seed-VC v2` / `RVC v2` Voice Changer)
     - Proven ComfyUI audio reverb/EQ node pack (for Stage 3 In-Room Acoustic Glue)
     - Proven `T8mars/comfyui-minimax-h3-audio-T8` pack (if selected for Precision Override hard audio latent lock, alongside stock `VAEEncodeAudio` + `SetLatentNoiseMask` + `LTXVConcatAVLatent` + `AudioMerge`).
  2. **Pre-weight-download preflight ordering (`§6.1`, `EC-12`):** Currently, Cell 3 downloads ~30–60 GB of HF weights *before* Cell 4 checks `/object_info/<node>`. To satisfy `§6.1` ("Fail-fast preflight completes in `<= 5 s` **before** downloading model weights or starting clip renders"), Cell 2 (end of Cell 2 / start of Cell 3) MUST run a fast `<= 5 s` version + installed-node-pack gate (verifying ComfyUI `>= v0.49.1` via `comfyui_version.py` / git tag / pyproject and verifying required custom-node pack files/entrypoints exist) BEFORE Cell 3 downloads any HF weights, AND Cell 4 MUST verify live `/system_stats` ComfyUI version `>= v0.49.1` plus live `/object_info/<node>` presence of all stock + `TTS-Audio-Suite` + reverb/EQ + hard-audio-lock nodes before Cell 5 starts any render!
  3. **Existing Test Contract Constraint:** `tests/test_fs038_part2_colab_graphs.py:L507-L508`, `tests/test_fs042_part3_colab_relay_engine.py:L337-L338`, and `tests/test_fs043_part4_colab_audio_guided_rendering.py:L725-L726` assert `len(REQUIRED_EPISODE_NODES) == 29` matching `EXPECTED_29_OFFICIAL_NODES`. **Design recommendation:** Keep `REQUIRED_EPISODE_NODES` as the 29 core relay nodes and introduce separate additive constants in Cell 4 (e.g., `MIN_COMFYUI_VERSION = (0, 49, 1)`, `REQUIRED_VOICE_SWAP_NODES`, `REQUIRED_HARD_AUDIO_LOCK_NODES`) probed in the same Cell 4 preflight loop — preserving 100% compatibility with FS-038/FS-042/FS-043 core 29-node assertions while strictly enforcing every FS-046 node!

#### Gap 2 — L4 `<= 1536 px` Reference Image Resolution Cap (`F-07`, `§2.2 #2`, `EC-13`, `§6.1`)
- **Affected Functions:** `stage_reference_image_for_comfy` in Engine `C5:L1449-L1549`, Turbo8 `C5:L1684-L1784`, Batch `C5:L1464-L1564`, plus callers `_stage_engine_clip_assets` (`Engine C5:L3397`), `_stage_turbo8_clip_assets` (`Turbo8 C5:L3518`), `_stage_batch_clip_assets` (`Batch C5:L4154`), and `resolve_episode_render_flags` (`Engine C1:L555`).
- **Root-Cause Gaps:**
  1. Unpinned `reference` images (`role not in ("start_frame", "middle_frame", "end_frame")`) currently do raw `shutil.copy2` regardless of pixel dimensions (`4096×4096` passes straight into ComfyUI unresized).
  2. Pinned keyframes center-crop for aspect ratio but never downscale if longest edge `> 1536 px`.
  3. None of the 3 notebooks reads `episode.get("ref_image_max_edge_px", 1536)` (must validate `1..1536`, default `1536`, fail fast if invalid/exceeds `1536`).
- **Exact Backward-Compatible Behavior (`test_fs038_part2_colab_graphs.py:L768-L860`):**
  - Add optional keyword `max_edge_px: int = 1536` to `stage_reference_image_for_comfy`.
  - For unpinned `reference` images: inspect dimensions (EXIF-aware); if `max(src_w, src_h) <= max_edge_px` (e.g. FS-038's `1170×1511` fixture), copy verbatim (`shutil.copy2`, `cropped=False`, `resized=False`, `reason="unpinned_reference"`, preserving exact SHA-256!). If `max(src_w, src_h) > max_edge_px` (e.g. `4096×4096` -> `1536×1536`, `3000×2000` -> `1536×1024`), EXIF-transpose and LANCZOS downscale strictly preserving aspect ratio (never upscaling, `resized=True`).
  - For pinned keyframes: EXIF-transpose -> aspect-ratio center-crop if `rel_diff > ar_tolerance` -> if post-crop `max(w, h) > max_edge_px`, LANCZOS downscale to `<= max_edge_px` preserving aspect ratio.

#### Gap 3 — 20-Step Stock Base Parity (`base_20step`) & Talking-Clip Realism LoRA Guard (`F-05`, `§3.2`, `§5.3`, `EC-07`)
- **Affected Locations:**
  - `Engine C1:L527-L566` (`resolve_episode_render_flags`), `Engine C3:L117-L141`, `Engine C5:L1656-L2110` (`build_realism_production_graph`, `build_realism_relay_clip_graph`), `Engine C5:L3314-L3326`.
  - `Batch C5:L1662-L2145` (`build_episode_clip_graph`, `build_episode_relay_clip_graph`), `Batch C5:L4041-L4071`.
- **Root-Cause Gaps:**
  1. **Scheduler bug on `base_20step`:** Engine `C5:L1809` & `L2099` and Batch `C5:L1777` & `L1993` hardcode `scheduler = "simple" if eff_dlg_audio is not None else "beta"`. When rendering `base_20step` (`RENDER_PROFILE_REGISTRY["base_20step"]["scheduler"] == "simple"`, `steps == 20`, `sampler == "res_multistep"`, `shift_video == 12.0`, `shift_audio == 3.0`, `use_realism_lora == False`, `quantization == "int8_convrot"`), non-dialogue-locked and Voice-Swap clips erroneously run with `"beta"` instead of `"simple"`!
     - Fix: pass `scheduler: str | None = None` from `RENDER_FLAGS` / `episode_doc["render_profile"]["scheduler"]` (defaulting to `"simple"` for `base_20step` and talking/precision-override clips, `"beta"` only when legacy `realism_30step`/`base_30step` explicitly specifies `"beta"`).
  2. **Talking-clip Realism LoRA bypass (`§3.2`):** Engine `C3:L118-L136`, Engine `C5:L1737`/`L1939`, and Batch `C5:L1738`/`L1947` currently bypass Realism LoRA ONLY when `eff_dlg_audio is not None` (`precision_override`). They MUST ALSO strictly disable Realism LoRA (`node "17"` absent, `MiniMaxH3SigmaShift` active, `r34l1sm` stripped from prompt) whenever `voice_mode == "voice_swap"` OR `dialogue_mode == "dialogue_allowed"`, AND Engine Cell 3 must skip Realism LoRA boot download whenever all clips are talking/voice-swap/dialogue-locked!
  3. **Quantization / `int8_convrot` awareness (`§5.3 #2`):** `base_20step` specifies `quantization="int8_convrot"`. In Cell 2 `resolve_minimax_precision_and_vae`: A100-40GB already resolves `auto -> int8_convrot`, whereas L4-24GB resolves `auto -> w6a8` (or explicit `PRECISION="int8_convrot"` uses `int8_convrot` if `int8_convrot_ok`). Planner must account for L4-24GB VRAM budget when choosing `PRECISION="auto"` vs `"int8_convrot"` (avoiding L4 OOM if `int8_convrot` + VAEs exceeds 24 GB while honoring `int8_convrot` wherever supported).

#### Gap 4 — Primary Default Voice Pipeline: Zero-Ref Native MiniMax-H3 Acting -> 4-Stage Proven ComfyUI Post-Render Voice Swap & In-Room Acoustics (`F-01..F-06`, `§3.2`, `§3.3`, `§3.4`, `EC-03`, `EC-04`, `EC-06`, `EC-07`, `EC-14`, `EC-15`, `EC-16`, `§6.1`, `§7.1 #3`)
- **Affected Locations:** Cell 5 of **all 3 episode notebooks** (`Engine`, `Turbo8`, `Batch`) + `Engine C6:L583-L588` / `Batch C5:L3427-L3432` (`stitch_episode_with_music_bed`).
- **Root-Cause Gaps (Completely Missing Today):**
  1. **Clip Voice-Mode & Voice-Swap Spec Resolution + EC-06 Preflight:**
     - Add notebook helpers mirroring Part 1's contract: `resolve_clip_voice_mode_nb(clip)`, `resolve_clip_voice_swap_spec(clip)`, `resolve_room_acoustics_nb(clip)`.
     - For `voice_mode == "voice_swap"`:
       - Verify `voice_swap["master_ref_gcs_path"]` (and optional `rvc_model_gcs_path` from `voice_swap` or `refs/voices/<voice_id>/voice_meta.json`) exists & is non-empty on GCS via `head_object`, failing fast with `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`) before rendering (never falling back to unswapped MiniMax-H3 voice!).
       - Stage `master_ref.wav` (and optional `rvc_model_gcs_path`) hash-/generation-scoped into `comfy_input/`, hydrate `ref_text` & `pitch_shift_semitones` from `voice_swap` / `voice_meta.json` (`EC-16`).
       - Enforce **zero `ref_audios`**, **zero soft `MiniMaxH3AddGuide(audio=...)`**, and **zero Realism LoRA** on MiniMax-H3 graph (`§3.2`).
     - For `voice_mode == "native"` (no dialogue or no swapped voice, `EC-03`): bypass Voice Swap completely (`0 s` added latency, `0` extra GPU memory).
  2. **4-Stage Proven ComfyUI Post-Render Voice-Swap Graph (`§3.3`, zero custom DSP):**
     - Runs as a dedicated sequential ComfyUI graph submitted after MiniMax-H3 completes the clip:
       - **Stage 1:** `LoadAudio` (MiniMax-H3 rendered clip lossless audio) -> `TTS-Audio-Suite` vocal separation (`Mel-Band RoFormer` / `BS-RoFormer` FP16) -> emits **(a) Isolated Vocal Stem** + **(b) Untouched Residual Scene/Foley Stem**.
       - **EC-04 Empty-Vocal-Stem Gate:** Measure isolated vocal stem RMS/energy (via deterministic check on saved isolated vocal stem before or alongside Stage 2); fail fast with `VOICE_SWAP_EMPTY_VOCAL_STEM` if MiniMax-H3 produced near-silent/inaudible speech on that seed rather than exporting silence or unswapped voice.
       - **Stage 2:** `TTS-Audio-Suite` Unified Voice Changer running **`Seed-VC v2`** (zero-shot from staged `master_ref.wav` + optional `ref_text`) OR **`RVC v2`** (when `rvc_model_gcs_path` is bound), applying optional `pitch_shift_semitones` (`EC-16`).
       - **Stage 3:** Proven ComfyUI audio reverb + high-pass/HF-roll-off EQ node(s) parameterized by `room_acoustics_resolved` (`subtle_room` / `hallway` / `outdoor` / `dry`; ~5–15% wet mix, 80–110 Hz high-pass, distance HF roll-off).
       - **Stage 4:** Stock ComfyUI `AudioMerge` mixing Acoustically Seated Converted Vocal Stem + 100% Untouched Residual Scene Stem -> `SaveAudioAdvanced` (FLAC lossless) -> verify true peak `<= -1.0 dBFS` (fail fast `AUDIO_CLIPPING_BREACH`) and exact A/V duration parity `|audio_dur - video_dur| <= 0.10 s` (`AUDIO_VIDEO_PARITY_BREACH`) -> lossless video-copy mux onto clip MP4 (standalone) or exact-sample FLAC checkpoint (chained relay).
  3. **FS-042 Chained Relay (`39f`/`51m`) Integration (`§3.4 #1`, `EC-14`):**
     - In a relay chain, MiniMax-H3's per-clip pass already outputs the visible-window lossless FLAC (`SaveAudioAdvanced`, `32 kHz`, exact `T_aud * 800` samples) separately from `tail_video.latent` / `tail_audio.latent`.
     - For `voice_mode == "voice_swap"` clips inside a chain: feed ONLY that visible-window FLAC into the 4-stage ComfyUI Voice-Swap graph (leaving `tail_video.latent` & `tail_audio.latent` batons untouched for the next continuation pass), verify exact expected sample count (`0.000 ms` drift) + peak `<= -1.0 dBFS`, and persist as the clip's relay `audio` FLAC checkpoint.
     - Extend `relay_meta.json` per-clip metadata with a `voice_swap_hash` (SHA-256 over `voice_mode`, `voice_id`, `master_ref_gcs_path`, master GCS generation, `rvc_model_gcs_path`, `pitch_shift_semitones`, `room_acoustics_resolved`) so editing a character's voice or room preset deterministically invalidates cached standalone/relay checkpoints without silent stale reuse!
  4. **VRAM Offload & `<= 4.5 GB` Peak Swap VRAM Budget (`§3.3`, `§6.1`) — CRITICAL TEST INTERACTION:**
     - On Colab L4 (24 GB), MiniMax-H3 weights (`w6a8` / `int8_convrot` + Qwen3-VL + VAEs) hold ~18–21 GB in VRAM. Voice Swap (`TTS-Audio-Suite` Mel-Band RoFormer + `Seed-VC v2`) must execute sequentially after MiniMax-H3 offloads cleanly so peak swap VRAM stays `<= 4.5 GB` and total L4 VRAM never OOMs.
     - **Important Constraint:** `tests/test_fs042_part3_colab_relay_engine.py:L344-L354` currently scans Cells 4 & 5 for forbidden tokens `"/free"`, `"free_memory"`, `"unload_models"` (added in FS-042 to prevent wasteful `/free` between consecutive MiniMax-H3 relay passes). Planner must decide explicitly whether ComfyUI's automatic VRAM eviction suffices or whether a targeted post-MiniMax-H3/pre-Voice-Swap offload hook is required (and if so, evolve `test_fs042_part3_colab_relay_engine.py:L345-L347` cleanly to distinguish between MiniMax-H3 relay passes vs. cross-model Voice-Swap stage handoff!).
  5. **Episode Stitching Music Ducking (`Engine C6:L583-L588`, `Batch C5:L3427-L3432`):**
     - Currently `has_dialogue_locked_clips` triggers speech-aware `10–14 dB` music ducking ONLY when `dialogue_track.mode == "voice_studio_locked"`. Should also recognize `voice_mode == "voice_swap"` clips (or `dialogue_mode == "dialogue_allowed"`) so talking Voice-Swap episodes duck channel music beds cleanly instead of burying speech.

#### Gap 5 — Secondary Opt-In Mode: Precision Override Hard Audio Latent Lock + Room Acoustics & Ambient Bed (`F-03`, `F-08`, `§4`, `EC-09`, `EC-10`, `§7.1 #3`)
- **Affected Locations:** Cell 5 of **all 3 episode notebooks**:
  - Graph builders: `Engine C5:L1795-L1808, L2057-L2084`; `Turbo8 C5:L1976-L1989, L2208-L2236`; `Batch C5:L1815-L1828, L2097-L2121`.
  - Preflight & post-render audio mux: `resolve_clip_dialogue_spec`, `verify_dialogue_wav_pair`, `remux_standalone_clip_with_master_audio`, `encode_master_wav_to_relay_flac`, and the post-render standalone/relay execution loops.
- **Root-Cause Gaps:**
  1. **Replaces Weak Soft `MiniMaxH3AddGuide(audio=...)` With Proven Hard Audio Latent Lock:**
     - Currently all 3 notebooks wire soft `MiniMaxH3AddGuide(audio=..., audio_vae=["4", 0], frame_idx=0|39)`.
     - FS-046 §4 #2 & §7.1 #3 mandate **proven ComfyUI hard audio latent locking** (`audio_denoise_mask = 0` during `speech_spans`/`speech_token_spans`, `audio_denoise_mask = 1` during `silent_spans` so MiniMax-H3 generates native footsteps/room tone outside speech) via stock ComfyUI `VAEEncodeAudio` + `(H=2, W=T_40)` mask + `SetLatentNoiseMask` + `LTXVConcatAVLatent` **OR** proven `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`) — with **zero soft-guide-only fallback**!
     - Note for chained continuations (`chain_interior` / `chain_terminal`): the locked audio mask operates strictly over the extension window `[ov_a_tok, ov_a_tok + target_audio_tokens)` (`ov_a_tok = 65` for `39f` overlap) while preserving `MiniMaxH3LatentTailGuide` on `[0, 65)` and 65-token `tail_audio.latent` baton export!
  2. **Exact 800-Sample 32 kHz Alignment & `crop_input = False` (`F-08`, `EC-10`):**
     - Mirror `align_wav_32k_to_800_samples` in Cell 5 so any unaligned 32 kHz Precision Override input WAV is deterministically tail-padded to `% 800 == 0` samples with zero leading-sample crop (`crop_input = False`) prior to `VAEEncodeAudio` / `MiniMaxH3AudioSpansT8`, eliminating ComfyUI's upstream `12.5 ms` leading-sample drop.
  3. **In-Room Acoustic Glue + Continuous Ambient Room-Tone Bed (`§4 #3`, `EC-09`):**
     - Currently, Precision Override blindly overwrites MiniMax-H3's entire audio with dry `master_48k.wav` (leaving studio-dry speech over digital vacuum silence).
     - Must route locked dry speech through the exact same **Stage 3 Proven ComfyUI In-Room Acoustic Glue** (`room_acoustics_resolved`) AND merge via stock `AudioMerge` with a continuous low-level ambient room-tone bed (extracted from MiniMax-H3's unmasked `audio_denoise_mask = 1` silent spans when present, or a subtle matching ambient bed) — preserving `ambient_bed_enabled` and `<= -1.0 dBFS` true peak + `<= 0.10 s` A/V parity!

#### Gap 6 — Cross-Channel Batch Session Isolation (`§3.4 #2`, `EC-15`)
- **Affected Location:** `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 5 (`L3974-L4814`).
- **Root-Cause Gaps:**
  - Must reset per episode (zero cross-episode leakage): `ref_image_max_edge_px`, `scheduler`, `voice_mode`, `voice_swap` (`voice_id`, `master_ref.wav`, `rvc_model_gcs_path`, `pitch_shift_semitones`), `room_acoustics_preset`/`room_acoustics_resolved`, Precision Override `speech_spans`/`speech_token_spans`, LoRAs, and delete all staged voice/RVC/temp WAV files from `comfy_input/` and `job_work_dir/` in `finally`.
  - Default fallback profile on `Batch C5:L4042` when manifest & job omit `profile_id` should align cleanly with `DEFAULT_RENDER_PROFILE_ID` (`"turbo_8step"`) when neither specifies a profile (while strictly honoring explicit `realism_30step`, `base_20step`, `base_30step`, `turbo_8step`).

### 4.2 Required Edits & Callers in `platodoom/films_colab.py`

| Location in `platodoom/films_colab.py` | Current Behavior | Required Part 3 Edit | Upstream Callers / Downstream Consumers |
| :--- | :--- | :--- | :--- |
| Module docstring (`L13-L16`) | Lists only `realism_30step` and `turbo_8step` | Document `base_20step` and `base_30step` -> `MiniMax_H3_Episode_Engine.ipynb` alongside `turbo_8step` (default) -> `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`. | Documentation / maintainers |
| `build_configured_episode_notebook_dict` (`L1010-L1180`) | Stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`. Does **not** stamp `SCHEDULER` (or optional `RENDER_PROFILE_ID` / `REF_IMAGE_MAX_EDGE_PX`) and does not document `base_20step` `simple` scheduler parity. | Keep `base_20step` routing to `MiniMax_H3_Episode_Engine.ipynb` (`USE_REALISM_LORA=False`, `PRODUCTION_STEPS=20`, `REALISM_LORA_STRENGTH=0`) and `turbo_8step` routing to `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`STEPS=8`); optionally stamp `SCHEDULER` (if exposed as `@param` in Engine) and verify `resolved_profile` carries `scheduler="simple"` & `quantization="int8_convrot"` cleanly without breaking `PRECISION="auto"` on L4. | Called by `stage_episode_colab_notebook` (`L1442`), `tests/test_fs038_part2_colab_graphs.py:L425`, `tests/test_fs042_part3_colab_relay_engine.py:L367`, `tests/test_batch_architecture_and_ui.py` |
| `_align_manifest_for_target_profile` (`L1236-L1292`) | **BUG:** Only checks `clip_locked = is_dialogue_track_locked(clip.get("dialogue_track"))`. For `voice_mode == "voice_swap"` or `dialogue_mode == "dialogue_allowed"` clips under `realism_30step`, it **injects `r34l1sm`** into `clip["prompt"]`, causing `validate_episode_manifest` to fail with `FORBIDDEN_PROFILE_COMBO`! | Treat talking clips (`clip_voice_mode in ("voice_swap", "precision_override") or clip.get("dialogue_mode") == "dialogue_allowed"`) as `clip_use_realism = False` (strip `r34l1sm`, keep `voice_references = []` for `voice_swap`/`precision_override`, never inject `r34l1sm`, zero regex surgery on `<d>...</d>`). | Called by `stage_episode_colab_notebook` (`L1360`) whenever launching a draft manifest from Studio (`platodoom/films.py`) |
| `stage_episode_colab_notebook` (`L1283-L1555`) | When loading an existing GCS episode, auto-assembles locked dialogue tracks and calls `store.validate_episode_assets_on_gcs(loaded_ep)` (which already enforces EC-06 `MISSING_VOICE_STUDIO_REFERENCE`). | Verify EC-06 + `base_20step`/`turbo_8step` staging paths work cleanly for both `manifest` and `episode_id` launches (never silently switching operator's chosen render profile, `EC-07`). | Called by `launch_episode_on_colab` (`L2362`), which is invoked by Studio HTTP API endpoints in `platodoom/films.py` |
| `_queue_requires_turbo_preload` (`L4255-L4260`) & `stage_batch_colab_notebook` (`L3521-L3685`) | `_queue_requires_turbo_preload` checks `"turbo_8step" in profiles` (missing `"draft_turbo_8step"` alias from `batch_queue.py:L927`); `build_configured_batch_notebook_dict` stamps 9 `@param` fields. | Include `"draft_turbo_8step"` in `_queue_requires_turbo_preload("episodes", ...)` for parity with `platodoom/batch_queue.py:L927`; ensure `base_20step` jobs do NOT trigger Realism LoRA preload (`_queue_requires_realism_preload` already returns `False`). | Called by `_run_single_queue_supervisor` (`L4526`), `start_batch_colab_autorun` (`L5178`), `platodoom/batch_orchestrator.py:L954-L955` |

---

## 5. Existing Notebook Test Contracts to Preserve or Cleanly Evolve

| Test File | Key Existing Assertions Touching Part 3 | Required Part 3 Coordination |
| :--- | :--- | :--- |
| `tests/test_fs038_part2_colab_graphs.py` | Cell 2 `"Pillow"` + `"ContextWindows=OFF (native single-pass <= 362f)"` + no `"or 0.0"`; Cell 4 `len(REQUIRED_EPISODE_NODES) == 29`; Cell 5 `stage_reference_image_for_comfy` with `1170×1511` (`<= 1536`) verbatim copy for unpinned ref + `768×1344` `within_tolerance`; `build_configured_episode_notebook_dict` for `realism_30step`, `base_20step`, `turbo_8step`. | **100% preservable without regression** if: (a) `REQUIRED_EPISODE_NODES` stays the 29 core relay nodes and new FS-046 audio nodes live in companion constants probed alongside it in Cell 4, and (b) `stage_reference_image_for_comfy` copies `<= 1536 px` unpinned refs verbatim while downscaling `> 1536 px`. |
| `tests/test_fs042_part3_colab_relay_engine.py` | Exact cell counts `(7, 6, 6)`; zero `*custom_nodes*` files in repo; `len(REQUIRED_EPISODE_NODES) == 29`; `--cache-none`; zero `amix`; zero `"/free"`, `"free_memory"`, `"unload_models"` in Cells 4 & 5; Choice A 4-role relay graphs & 10/30-clip assembly. | Preserve cell counts `(7, 6, 6)`, zero in-repo `custom_nodes`, `--cache-none`, zero `amix`, and 29-node `REQUIRED_EPISODE_NODES`. **Note:** If sequential MiniMax-H3 -> Voice-Swap VRAM offload on L4 uses an explicit ComfyUI offload call, `L345-L347` must be narrowly updated so zero `/free` between MiniMax-H3 relay passes remains enforced while allowing Voice-Swap stage handoff. |
| `tests/test_fs042_part4_scalable_episode_assembly.py` | Exact cell counts `(7, 6, 6)` across episode notebooks; scalable FFmpeg filter-script assembly. | Preserve exact cell counts `(7, 6, 6)` and filter-script stitchers. |
| `tests/test_fs043_part4_colab_audio_guided_rendering.py` | 5-notebook byte-identical `_apply_platodoom_watermark_standalone`; zero `amix` / `resampler=soxr`; `alimiter=...:level=false`; Engine C3 `all_clips_dialogue_locked` & `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`; **T3 (`L957-L1097`) asserts soft `MiniMaxH3AddGuide(audio=...)`**; T5/T6 test pure `remux_standalone_clip_with_master_audio` + `stitch_episode_with_music_bed`. | Keep watermarker byte-identical, keep pure muxing helpers (`remux_standalone_clip_with_master_audio`) clean (apply ComfyUI Stage 3 reverb + ambient bed before muxing), and **cleanly evolve T3** to assert FS-046's upgraded proven hard audio latent lock (`audio_denoise_mask = 0` / `T8mars`) superseding FS-043's soft audio guide. |
| `tests/test_batch_architecture_and_ui.py` | Stamps `MiniMax_H3_Episode_Batch.ipynb` via `build_configured_batch_notebook_dict` / `stage_batch_colab_notebook` and validates metadata + 9 required `@param` fields. | Preserve all 9 batch `@param` fields and staging return keys. |

---

## 6. Key Technical Questions for Downstream Researcher & Architecture Planner

1. **Exact Upstream Node Class Names & Pinned Commits (`F-03`, `EC-12`):** Confirm exact ComfyUI class names, input parameter schemas, and pinned git revisions for:
   - `diodiogod/TTS-Audio-Suite` (Mel-Band RoFormer vocal isolation node + Unified Voice Changer node supporting both `Seed-VC v2` zero-shot and `RVC v2` `.pth` + pitch shift)
   - Proven ComfyUI Stage 3 reverb + high-pass/HF-roll-off EQ node(s) (zero custom DSP)
   - Stock ComfyUI `AudioMerge` input schema & true-peak headroom behavior
   - Proven hard audio latent lock node(s): stock ComfyUI `VAEEncodeAudio` + `SetLatentNoiseMask` + `LTXVConcatAVLatent` (and exact tensor mask shape `(1, 2, T_40)` / `audio_denoise_mask`) vs. `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`), including chained continuation `[ov_a_tok=65, ...]` compatibility.
2. **Colab L4 (24 GB) VRAM Handoff Between MiniMax-H3 & Voice Swap (`§3.3`, `§6.1`):** Verify empirically whether ComfyUI `--cache-none` automatic VRAM eviction keeps peak Voice-Swap VRAM `<= 4.5 GB` without OOM after MiniMax-H3, or whether explicit model offload is needed (and coordinate with `test_fs042_part3_colab_relay_engine.py:L345-L347`).
3. **`base_20step` Precision on L4 (24 GB) vs. A100 (40 GB) (`§5.3 #2`):** Verify whether `minimax_h3_ref2va_pruned_int8_convrot.safetensors` fits inside L4 24 GB VRAM alongside Qwen3-VL NVFP4 + VAEs, or whether `PRECISION="auto"` (`w6a8` on L4, `int8_convrot` on A100-40GB) vs. explicit `int8_convrot` should be used on L4.

