# Refined Specification (Auto-Bridged Stage 1 for FS-046 Part 1 Run `20261228T050301-318-7msf`)

## Active FS-046 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T050301-318-7msf/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261228T050301-318-7msf/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261228T050301-318-7msf` for human review and merge before running Parts 2 & 3.

## FS-046 PART 1 OF 3 Governance, Neutral Compiler & Voice-Swap Schema Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Never fabricate human species/anatomy/clothing terms for attached references; never silently fall back to unswapped voices when a Voice Studio reference is missing; never write custom audio DSP code or regex prompt surgery.
- **STRICT PART 1 SCOPE ONLY (`platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites):**
  - **IN SCOPE (§2, §3.1 contracts, §4 alignment/schema, §5.2 backend, §5.3 profile schema, §6 EC-01..03, EC-05, EC-06, EC-10, EC-11, EC-13, §7.1 #1–#2):**
    1. **Strictly Appearance-Neutral Prompt Compilation (`platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`):**
       - Eliminate all human-assumption instructions and fallback wording from prompt-compiler system prompts, subject definition templates, and retention-marker phrasing (never injecting unrequested *'the person'*, *'man'*, *'woman'*, *'hairstyle'*, *'hair'*, *'skin'*, *'skin rendering'*, *'clothing'*, *'outfit'*, *'wardrobe'*, *'arms'*, *'hands'*, *'index finger'*, *'fingers'*, *'eyebrows'*, *'brows'*, or *'sneakers'*).
       - Refer strictly neutrally to `<Subject N>` as the character or subject depicted in `<Picture K>` and preserve the operator's exact stated action without expanding verbs like *'gesturing'* into human-only anatomy.
       - Add a deterministic prompt neutrality validator that fails fast locally before publish/render if unrequested fabricated human-anatomy/wardrobe terms (absent from the operator's input premise/description) appear in compiled subject/retention prose.
    2. **Default `fully_preserved` Character Identity Lock & `<= 1536 px` Sizing Contract (`platodoom/visual_styles.py`, `platodoom/channels.py`):**
       - Default all uploaded character references (`role='reference'` from `People` or character slots) to **`fully_preserved`** on BOTH photorealistic AND stylized channels while keeping explicit manual per-character override (`partially_preserved`, `attribute_transfer`, `weak_reference`) fully respected (`EC-01`, `EC-02`). Keep pinned keyframes `fully_preserved`, Style References `attribute_transfer`, and set/location backgrounds `partially_preserved` (or `fully_preserved` if manually locked).
       - Default character-bearing episodes to high-detail reference sizing (`max` mode) with a deterministic L4 compute-budget ceiling **`<= 1536 px` longest edge** (never upscaling smaller uploads, `EC-13`), persisted cleanly in episode/clip render metadata for Part 3 notebooks.
    3. **Voice-Swap (Default) vs. Precision-Override (Opt-In) Schema, Room Acoustics, Validation & Render Profiles (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py`):**
       - Standardize per-clip voice-mode schema: `voice_mode` in `('voice_swap', 'precision_override', 'legacy_timbre', 'native')`, defaulting to `'voice_swap'` whenever a speaking character has a linked Voice Studio voice (and `'native'` for silent / non-swapped clips).
       - Standardize per-clip `room_acoustics_preset` in `('auto', 'subtle_room', 'hallway', 'outdoor', 'dry')` (default `'auto'` resolving cleanly to `'subtle_room'` / setting-matched preset) and optional per-voice metadata fields in `platodoom/voice_studio.py` (`pitch_shift_semitones`, `rvc_model_gcs_path`).
       - In `'voice_swap'` mode: compile clean `<d>[Language] ...</d>` attributed to `<Subject N> (S1)` with **zero `<Audio>` reference definitions**, **zero artificial timestamp constraints**, and **zero `r34l1sm` trigger token** on talking clips (`§3.1`, `§3.2`).
       - Enforce **1 speaking swapped voice per clip** validation in `'voice_swap'` mode (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `EC-05`) guiding operators to split into single-speaker clips (`1 shot = 1 beat`) or switch that clip to `'precision_override'`.
       - Enforce fail-fast `MISSING_VOICE_STUDIO_REFERENCE` validation (`EC-06`) before publish/enqueue whenever a Voice-Swap or Precision-Override clip references a Voice Studio voice whose `master_ref.wav` is missing/unreadable in `{GCS Single Source of Truth}`.
       - Preserve **`turbo_8step`** as the default render profile everywhere with clean per-episode support for **`base_20step`** (`int8_convrot`, 20 steps, `res_multistep` + `simple`, `shift_video=12.0`, `shift_audio=3.0`, zero Turbo LoRA, zero Realism LoRA on talking clips; never relaxing FS-035 public website `<= 15s` bounds).
    4. **Zero Regex Prompt Surgery & Deterministic `needs_recompile` State (`platodoom/channels.py`, `platodoom/episode_compiler.py`):**
       - Remove any backend regex prompt-patching helpers that strip/glue `<d>...</d>` onto compiled prose. Add deterministic `needs_recompile` tracking/validation so editing spoken wording, voice mode, or Precision-Override timing marks the clip stale and blocks publish/render (`CLIP_NEEDS_RECOMPILE`) until cleanly re-compiled (`EC-11`).
    5. **Exact 800-Sample (32 kHz) Precision-Override Alignment & Speech-Span Metadata (`platodoom/dialogue_assembler.py`):**
       - Align/pad every assembled Precision-Override `32 kHz` guide WAV deterministically to an exact multiple of **`800` samples** (`crop_input=False` AudioVAE parity, eliminating the upstream `12.5 ms` leading-sample crop, `EC-10`) and persist exact active speech-span intervals (`speech_spans: [{start_sec, end_sec, speaker_id, voice_id}, ...]`) plus room-acoustics metadata so Part 3 notebooks wire true `audio_denoise_mask = 0` hard audio latent locks cleanly.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` verifying: (1) appearance-neutral compilation across `People`/`Assets`/`Sets` on photorealistic & stylized channels contains `0` unrequested fabricated human terms (and validator catches/rejects fabricated anatomy prose); (2) character references default to `fully_preserved` even on stylized channels while respecting manual `partially_preserved` override and `<= 1536 px` ref ceiling; (3) Voice-Swap default compilation emits verbatim `<d>[Language] ...</d>` with `0` `<Audio>` refs and `0` `r34l1sm`, rejects 2+ swapped speakers in one clip (`EC-05`), and fails fast on missing `master_ref.wav` (`EC-06`); (4) `needs_recompile` blocks stale publish/render (`EC-11`) with zero regex prompt-patching; (5) `dialogue_assembler.py` produces exact `800`-sample-multiple 32 kHz WAVs (`samples % 800 == 0`) with accurate `speech_spans` metadata (`EC-10`); (6) `turbo_8step` default <-> `base_20step` profile validation — plus keep `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` (updating any legacy assertions that expected stylized channels to auto-downgrade character refs to `partially_preserved`) 100% green.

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
# Codebase & Dataflow Map — FS-046 Part 1 of 3

**Run ID:** `20261228T050301-318-7msf`  
**Branch:** `agent/codebase-mapper-20261228T050301-318-7msf`  
**Target Spec:** `functional_specification_046.md` (Part 1 of 3 Scope Override per Blackboard `[seq=#1]`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Research Anchor:** `docs/voice_cloning_and_minimax_h3_research.md`

---

## 1. Part 1 Scope Boundaries & Deferred Surfaces

Per Blackboard `[seq=#1]`, this discovery pass covers **FS-046 Part 1 of 3 ONLY**:
- **In-Scope Spec Sections:** `functional_specification_046.md` §2, §3.1 (contracts), §4 (alignment & schema), §5.2 (backend state machine & zero regex patching), §5.3 (render-profile schema & defaults), §6 (`EC-01`..`EC-03`, `EC-05`, `EC-06`, `EC-10`, `EC-11`, `EC-13`), and §7.1 `#1`–`#2`.
- **In-Scope Backend Modules:**
  1. `platodoom/visual_styles.py` — visual style resolution, retention markers & explanations, high-detail reference sizing & `<= 1536 px` cap.
  2. `platodoom/channels.py` — Ref2VA prompt formatting/validation, clip voice-mode / room-acoustics / `needs_recompile` schemas, `dialogue_track` speech-span intervals, render-profile registry (`turbo_8step` default <-> `base_20step` official Stock Base), `ChannelGCSStore` voice hydration and `MISSING_VOICE_STUDIO_REFERENCE` pre-publish validation.
  3. `platodoom/episode_compiler.py` — `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, appearance-neutral reference & dialogue prompt builders, prohibited fabricated-anatomy checks, Voice-Swap zero-`<Audio>` compilation, and `needs_recompile` / `compiled_input_hash` stamping.
  4. `platodoom/dialogue_assembler.py` — 32 kHz / 48 kHz local FFmpeg assembly, exact `800`-sample alignment/padding (`crop_input=False`), and speech-span `[start_i, end_i]` / 40 Hz token-span metadata export.
  5. `platodoom/voice_studio.py` — `master_ref.wav` GCS path resolution + fail-fast `MISSING_VOICE_STUDIO_REFERENCE` verification, and `voice_meta.json` optional `pitch_shift_semitones` / `rvc_model_gcs_path` fields.
  6. *(Config default alignment note)* `platodoom/config.py` (`DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]["render_profile"]` at L115 currently hardcodes `"realism_30step"` and `"base_steps": 30`, which overrides `DEFAULT_RENDER_PROFILE_ID` for fresh `knightcore` configs unless aligned).
- **Strictly Deferred (DO NOT EDIT in Part 1):**
  - **Part 2 (Studio UI & HTTP API):** `platodoom/films.py` (Note: legacy JS regex prompt surgery `syncClipPromptToDialogueTrackJS` at `platodoom/films.py:11636` and `recompactClipReferencesAndPrompt` at `platodoom/films.py:16006` live here and will be removed in Part 2; Part 1 supplies the backend `needs_recompile` contract and validation gates).
  - **Part 3 (Colab Execution & Notebooks):** `platodoom/films_colab.py`, all `notebooks/*.ipynb`.
  - **Out of Scope:** `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape & Entry Points

### 2.1 Relevant Repository Layout
```text
platodoom-cli/
├── LANGUAGE.md                           # Authoritative domain & evaluation glossary
├── functional_specification_046.md       # Target specification
├── docs/
│   ├── voice_cloning_and_minimax_h3_research.md  # Primary-source audio/H3 research
│   └── films_pipeline_problem_audit.md           # Historical render audit context
├── platodoom/
│   ├── visual_styles.py       (1,202 L)  # Pure-stdlib (<2 ms) style, retention & ref-size logic
│   ├── channels.py           (13,115 L)  # Domain schemas, Ref2VA formatter/validator, render profiles, GCS store
│   ├── episode_compiler.py    (5,932 L)  # Headless agy / Gemini / warm-Qwen / verbatim compilers
│   ├── dialogue_assembler.py  (1,274 L)  # Local 2-pass FFmpeg mixer, RIFF exact verifier & GCS cache
│   ├── voice_studio.py        (5,740 L)  # Voice Studio contracts, voice_meta.json schema & GCS store
│   ├── config.py              (1,075 L)  # ~/.platodoom/config.json schema & persistence
│   ├── gcs_storage.py                    # FilmsGCSStore (HTTP+JSON GCS client & OCC CAS)
│   ├── gemini_compiler.py     (1,475 L)  # Website Gemini single-clip caller (calls compile_single_custom_clip)
│   ├── films.py              (32,881 L)  # [DEFERRED Part 2] Local Studio HTTP server + embedded HTML/JS
│   ├── films_colab.py         (7,852 L)  # [DEFERRED Part 3] Colab notebook staging & launch orchestration
│   ├── batch_queue.py         (3,661 L)  # [DEFERRED] GCS FIFO batch queue manager
│   └── web_api.py             (4,098 L)  # [DEFERRED] Public TikTok-Style Website API
└── tests/
    ├── test_fs028_visual_styles_and_zero_lora.py
    ├── test_fs030_visual_retention_controls.py
    ├── test_fs031_per_clip_dialogue_controls.py
    ├── test_fs041_part1_voice_studio_contracts_and_store.py
    ├── test_fs043_part1_voice_studio_hardening_and_asr.py
    └── test_fs043_part2_dialogue_timeline_and_compiler.py
```

### 2.2 Active Entry Points & Hot-Path Invariants
- **Pure-stdlib hot-path constraints:**
  - `platodoom/visual_styles.py` (L4): Pure stdlib, `< 2 ms` cold import; imported on startup by `channels.py`, `episode_compiler.py`, `films.py`.
  - `platodoom/voice_studio.py` (L8–12): Pure stdlib + lightweight `platodoom.{channels,films,gcs_storage}` ONLY; zero eager `torch`, `numpy`, `scipy`, `PIL`, `librosa`, `soundfile`, `yaml`, or `google.*` imports (`<= 500 ms` cold import, `<= 200 MiB` RSS).
  - `platodoom/dialogue_assembler.py`: Pure stdlib + local `ffmpeg`/`ffprobe` subprocesses + pure-Python streaming RIFF WAV parser.
- **Primary Backend Entry Points (invoked by `films.py`, `gemini_compiler.py`, `films_colab.py`, and tests):**
  - `platodoom/episode_compiler.py`:
    - `compile_single_custom_clip(...)` (L5360) — `{Custom Clip Builder}` single-clip compiler (`POST /api/channels/<cid>/clips/compile` in `films.py:29570`, plus `gemini_compiler.py:808`).
    - `compile_episode_prompts(...)` (L4150+) — multi-clip montage compiler (`POST /api/channels/<cid>/compile` in `films.py:29982`).
    - `compile_verbatim_episode(...)` (L3755) — zero-LLM `< 200 ms` verbatim compiler.
    - `reroll_single_clip(...)` (L4410) — single-clip re-roll (`POST /api/channels/<cid>/reroll-clip` in `films.py:30105`).
    - `reindex_custom_clips(...)` (L5142) — clip renumbering & FS-042 chain integrity helper.
  - `platodoom/dialogue_assembler.py`:
    - `assemble_clip_dialogue_track(...)` (L830) — single-clip 48 kHz master + 32 kHz guide assembly (`POST /api/channels/<cid>/dialogue/assemble` in `films.py:29508`).
    - `ensure_episode_dialogue_tracks_assembled(...)` (L1220) — episode-wide pre-publish/pre-launch assembler (called by `channels.py:12475` and `films_colab.py:1400`).
  - `platodoom/channels.py`:
    - `validate_episode_manifest(...)` (L7958) — authoritative manifest normalizer/validator.
    - `ChannelGCSStore.publish_episode_manifest(...)` (L12434) — pre-publish assembly, GCS `head_object` asset check, and atomic `episode.json` upload (`POST /api/channels/<cid>/episodes/publish` in `films.py:30125`).
    - `ChannelGCSStore.list_reference_files(...)` (L11600) — single-pass GCS `refs/` listing + `voice_meta.json` hydration.
  - `platodoom/voice_studio.py`:
    - `validate_voice_meta(...)` (L3075), `VoiceStudioGCSStore.{lock_voice_from_job, save_structured_voice, list_voices, get_voice, update_voice_meta, delete_voice}` (L5134–5732).

---

## 3. End-to-End Dataflow & Storage

### 3.1 Storage Schemas & `{GCS Single Source of Truth}` Paths
1. **Local User Preferences (`~/.platodoom/config.json` via `platodoom/config.py` + `platodoom/channels.py:6641-7160`):**
   - Stores `films.active_channel_id` and per-channel `films.channels.<cid>.{render_profile, base_steps, default_visual_style, aspect_ratio, dialogue_mode, music_mode, episode_mode, compiler_backend, ...}`.
   - Default seed in `platodoom/config.py:115` currently sets `knightcore.render_profile = "realism_30step"` and `base_steps = 30`.
2. **Shared Reference Libraries (`gs://<bucket>/refs/`):**
   - Visual refs: `refs/people/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/scenes/<file>`, `refs/styles/<file>`, channel-scoped `channels/<cid>/sets/<file>`.
   - Structured Voice Studio library: `refs/voices/<voice_id>/`:
     - `master_ref.wav` (written FIRST; 24 kHz or 48 kHz, `3.0–30.0 s`)
     - `voice_meta.json` (committed LAST; currently 15 validated fields — missing optional `pitch_shift_semitones` and `rvc_model_gcs_path`)
     - Optional sidecars: `raw_upload.<ext>`, `qwen_prompt_{1b7,0b6}.pt`, `lora/{lora_weights.safetensors, lora_config.json}`
   - Legacy flat voices: `refs/voices/<filename>.{wav,mp3,m4a,flac,ogg}` (backward compatible).
3. **Episode Manifest & Dialogue Artifacts (`gs://<bucket>/channels/<cid>/episodes/<eid>/`):**
   - `episode.json` (schema v2): holds `visual_style`, `ref_image_size` (currently missing `ref_image_max_edge_px`), `render_profile`, `dialogue_mode`, `assets`, `clips[]`, `compiler_telemetry`.
   - Per-clip assembled Precision-Override audio (when `dialogue_track.mode == "voice_studio_locked"`):
     - `dialogue/clip_<tok>_master_48k.wav` (`T_aud * 1200` samples, 48 kHz 16-bit stereo PCM, `-17.0 LUFS`, `TP <= -1.5 dBFS`)
     - `dialogue/clip_<tok>_guide_32k.wav` (`T_aud * 800` samples, 32 kHz 16-bit stereo PCM, exact multiple of `800` samples)
     - GCS custom metadata on both WAVs: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`, `measured_lufs`, `measured_true_peak_dbfs` (currently missing `speech_spans` / `crop_input=false` metadata).

### 3.2 Current Runtime Dataflow (Compile → Validate → Assemble → Publish)
1. **Input Normalization & Layout (`episode_compiler.py` + `channels.py`):**
   - Selected visual references are normalized into `1..9` `<Picture 1..K>` slots (`_normalize_single_clip_visual_references` / `_preassign_clip_references`).
   - `compute_visual_slot_layout(refs)` (`channels.py:1332`) maps normal references (`frame_role == "reference"`) to independent sequential `<Subject 1..S>` and leaves pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) as standalone `<Picture k>`.
   - `resolve_visual_style(...)` + `resolve_effective_visual_retention(ref, visual_style)` (`visual_styles.py:424,884`) lock each visual slot's MiniMax-H3 retention marker BEFORE the LLM call.
   - `resolve_effective_render_profile_for_style(...)` (`channels.py:6513`) resolves `render_profile` (currently defaulting to `realism_30step` for photorealistic, auto-switching to `base_30step` for stylized unless `turbo_8step` was explicitly chosen).
2. **Prompt Construction & LLM Compilation (`episode_compiler.py`):**
   - `_format_ref_slot_for_llm(...)` (L1288) injects each slot's role, provenance, and locked retention marker into the compiler prompt.
   - `_build_dialogue_instructions(...)` (L1850) emits dialogue instructions across 4 branches: `voice_studio_locked` (Branch 0), legacy `<Audio 1..M>` (Branch 1), voice-ref-free `dialogue_allowed` (Branch 2), or `non_verbal_only` (Branch 3).
   - LLM returns structured JSON (`subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`).
3. **Structural Assembly & Fail-Fast Validation (`channels.py`):**
   - `_build_clip_ref2va_prompt(...)` (`episode_compiler.py:3050`) invokes `format_ref2va_prompt(...)` (`channels.py:4572`) and `validate_ref2va_prompt(...)` (`channels.py:5416`).
   - `resolve_ref_image_size(...)` (`visual_styles.py:1144`) computes `ref_image_size` (`"match"` or `"max"`).
   - `validate_episode_manifest(...)` (`channels.py:7958`) validates every clip, frame tier, FS-042 `39f`/`51m` continuation, `dialogue_track`, prompt schema, and render profile.
4. **Dialogue Assembly & Pre-Publish Verification (`dialogue_assembler.py` + `channels.py`):**
   - `ChannelGCSStore.publish_episode_manifest(...)` (`channels.py:12434`) calls `ensure_episode_dialogue_tracks_assembled(...)` for `voice_studio_locked` clips (checking 6-invariant GCS cache, else running 2-pass FFmpeg `mix_dialogue_wavs_local` + RIFF sample-count verification), re-validates with `require_assembled_dialogue=True`, runs `validate_episode_assets_on_gcs(...)` (`head_object` on every referenced visual/voice/music/dialogue object), and writes `episode.json`.

---

## 4. Existing Modules & Functions to Reuse

Downstream stages MUST reuse and extend these existing authoritative helpers rather than creating shadow duplicates:

### 4.1 `platodoom/visual_styles.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `VALID_VISUAL_RETENTION_MARKERS`, `VALID_VISUAL_RETENTION_MODES`, `FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS` (L24–40) | Official 4 visual markers + `"auto"` + forbidden audio markers | Reuse unchanged; add `REF_IMAGE_MAX_EDGE_PX = 1536` constant here |
| `DEFAULT_BASE_STEPS` (L20) | Currently `30` | Update to `20` (aligned with FS-046 §5.3 `base_20step`) |
| `resolve_visual_style(...)` (L424) | Deterministic precedence: episode > channel default > photorealistic; upgrades on Style Reference | Reuse unchanged |
| `build_default_style_opening(...)` (L480) | Guaranteed positive-only 1–2 sentence style opening above `[Shot 1]` | Reuse unchanged |
| `condition_aesthetics_markdown_for_style(...)` (L530) & `condition_aesthetics_markdown_for_dialogue(...)` (L618) | Strips live-action look / non-verbal conflicts cleanly | Reuse unchanged |
| `normalize_visual_retention_mode(...)` (L837) | Validates `"auto"` or 4 official visual markers; rejects audio-only markers | Reuse unchanged |
| `resolve_effective_visual_retention(ref, visual_style=None)` (L884) | Single source of truth for `locked_marker`, `auto_marker`, `is_manual_override`, `high_conflict_advisory` | **Extend/Update** (see §5.2) |
| `build_default_retention_explanation(kind, marker, prov_info=None, is_stylized=False, *, frame_role="reference")` (L945) | Generates `retention_analysis:` explanation text | **Refactor to appearance-neutral** (see §5.1) |
| `resolve_effective_clip_provenance(ref, visual_style)` (L1066) | Resolves provenance and `recommended_marker` | **Update `person` default to `fully_preserved`** (see §5.2) |
| `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None)` (L1144) | Returns `"match"` or `"max"` | **Update character-bearing default to `"max"` + add `compute_capped_ref_dimensions`** (see §5.2) |

### 4.2 `platodoom/channels.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `STANDALONE_AUDIO_TOKENS_BY_FRAMES` (L182), `CHAINED_AUDIO_TOKENS_BY_FRAMES` (L187), `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800` (L170) | Exact 40 Hz audio-token grids (`124→207`, `243→405`, `362→603`; chained `102→170..306→510`) | Reuse directly for 800-sample alignment & speech-span token mapping |
| `DEFAULT_RENDER_PROFILE_ID` (L232) & `RENDER_PROFILE_REGISTRY` (L239–328) | Currently defaults to `"realism_30step"`; `base_20step` has `"scheduler": "beta"` | **Update default to `"turbo_8step"` and `base_20step` to official `"simple"` + `"int8_convrot"`** (see §5.7) |
| `compute_visual_slot_layout(references)` (L1332) | Authoritative `<Picture 1..K>` vs `<Subject 1..S>` bijection | Reuse unchanged |
| `is_dialogue_track_locked(dialogue_track)` (L2721) | True iff `dialogue_track.mode == "voice_studio_locked"` | Reuse directly for Precision Override checks |
| `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)` (L2729) | Computes `T_aud`, `guide_sample_count = T_aud * 800`, `master_sample_count = T_aud * 1200`, `max_spoken_end_sec` | Reuse directly |
| `canonicalize_dialogue_spoken_text(text)` (L2824) & `compute_dialogue_track_hash(...)` (L2846) | Canonical text & SHA-256 track hash | Reuse directly |
| `resolve_dialogue_track_speakers(lines, visual_references)` (L2907) | Binds `character_ref` -> `subject_slot`, assigns `S1..SK`, computes overlaps | Reuse directly |
| `validate_dialogue_track(...)` (L3185) | Full Precision-Override `dialogue_track` normalizer/validator | **Extend** with `speech_spans`, `speech_token_spans`, `audio_vae_crop_input=False`, `room_acoustics_preset`, `ambient_bed_enabled` (see §5.3 & §5.5) |
| `find_negative_subtitle_phrasing(...)` (L3813) & `validate_dialogue_locked_prompt_integrity(...)` (L3845) | ComfyUI `#18311` clean-frame check & verbatim `<d>` alignment | Reuse directly; mirror pattern for new `find_fabricated_anatomy_terms(...)` |
| `resolve_effective_clip_dialogue_mode(clip, *, episode_dialogue_mode="non_verbal_only")` (L3960) | 4-tier per-clip `dialogue_mode` resolver | **Extend** tier 0/1 to account for `voice_mode == "voice_swap"` |
| `format_ref2va_prompt(...)` (L4572) & `validate_ref2va_prompt(...)` (L5416) | 6-section Ref2VA assembler & fail-fast validator | **Update** appearance-neutral defaults, allow stylized `fully_preserved` on characters, forbid `r34l1sm` on talking/voice-swap clips, enforce fabricated-anatomy check (see §5.1, §5.2, §5.3) |
| `resolve_render_profile(...)` (L6319) & `resolve_effective_render_profile_for_style(...)` (L6513) | Render profile resolution & safety guards | **Update** for `turbo_8step` default, `base_20step` `simple` scheduler, talking-clip Realism LoRA disable, and non-blocking `precision_override_turbo_advisory` (see §5.7) |
| `validate_episode_manifest(...)` (L7958) | Full episode manifest validator | **Extend** with clip `voice_mode`, `voice_swap`, `room_acoustics_preset`, single-speaker EC-05 validation, `needs_recompile` / `compiled_input_hash` gate, `ref_image_max_edge_px <= 1536` |
| `ChannelGCSStore._item_from_gcs_ref_meta(...)` (L11434) | Hydrates `voice_meta.json` onto listed voice items | **Extend** to surface `pitch_shift_semitones` & `rvc_model_gcs_path` |
| `ChannelGCSStore.validate_episode_assets_on_gcs(...)` (L12317) & `publish_episode_manifest(...)` (L12434) | Pre-publish GCS `head_object` verification & atomic manifest write | **Extend** to reject `needs_recompile=True` clips and fail fast with `MISSING_VOICE_STUDIO_REFERENCE` on missing Voice-Swap `master_ref.wav` (EC-06, EC-11) |

### 4.3 `platodoom/episode_compiler.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L136–194) | System prompt for `agy-local`, `gemini`, and `qwen3.8-27b` | **Update** to enforce strict appearance-neutrality & non-human action fidelity (see §5.1) |
| `_format_ref_slot_for_llm(...)` (L1288) | Formats visual reference slots for LLM prompt | **Update** `person` wording to appearance-neutral character/subject guidance (see §5.1) |
| `_build_dialogue_instructions(...)` (L1850) | Builds per-clip dialogue instructions across modes | **Extend** with Voice-Swap branch (zero `<Audio N>`, clean `<d>[Language] ...</d>`, neutral voice description, zero `r34l1sm`) |
| `_build_clip_ref2va_prompt(...)` (L3050) | Thin wrapper invoking `format_ref2va_prompt` + `validate_ref2va_prompt` | **Update** to pass `voice_mode`, `operator_text` (for fabricated-anatomy allowlist), and suppress `r34l1sm` on talking clips |
| `_validate_and_hydrate_compiled_clips(...)` (L3338), `compile_verbatim_episode(...)` (L3755), `compile_episode_prompts(...)` (L4150+), `reroll_single_clip(...)` (L4410), `compile_single_custom_clip(...)` (L5360) | All compilation entry points | **Extend** to accept/preserve `voice_mode`, `voice_swap`, `room_acoustics_preset`, stamp `needs_recompile=False` + `compiled_input_hash`, and emit `ref_image_max_edge_px=1536` |
| `reindex_custom_clips(...)` (L5142) | Re-indexes clip sequence & invalidates stale assembled dialogue | **Extend** to preserve `voice_mode`/`voice_swap`/`room_acoustics_preset` & recompute/preserve recompile state cleanly |

### 4.4 `platodoom/dialogue_assembler.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `probe_audio_file_exact(path, *, ffprobe_bin=None)` (L122) | Pure-Python streaming RIFF WAV parser + `ffprobe` fallback | Reuse directly |
| `mix_dialogue_wavs_local(...)` (L553) | Deterministic 2-pass FFmpeg mixer locking `guide_32k.wav` to `T_aud * 800` (`% 800 == 0`) & RIFF-verifying exact sample counts | Reuse directly; add standalone 800-sample WAV alignment helper for EC-10 |
| `_check_gcs_dialogue_cache(...)` (L712) | 6-invariant GCS `head_object` cache check | Reuse; ensure cache metadata carries `speech_spans` / `audio_vae_crop_input` |
| `assemble_clip_dialogue_track(...)` (L830) & `ensure_episode_dialogue_tracks_assembled(...)` (L1220) | End-to-end clip/episode Precision-Override assembly & GCS upload | **Extend** to populate `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input=False` on returned `dialogue_track` and GCS guide custom metadata |

### 4.5 `platodoom/voice_studio.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `build_structured_voice_paths(voice_id)` (L394) | Returns canonical `refs/voices/<voice_id>/{master_ref.wav, voice_meta.json, ...}` dict | Reuse directly for Voice-Swap `master_ref.wav` GCS resolution |
| `validate_voice_id(voice_id)` (L378) & `validate_voice_media_proxy_path(object_path)` (L410) | Strict slug & GCS path traversal/prefix validators | Reuse directly |
| `validate_voice_meta(meta, *, require_timestamps=False)` (L3075) | Validates canonical `voice_meta.json` | **Extend** with optional `pitch_shift_semitones` & `rvc_model_gcs_path` (see §5.6) |
| `resolve_default_voice_for_character(voices, character_ref)` (L3644) | Deterministic `default_character_ref` -> voice resolver | Reuse directly |
| `VoiceStudioGCSStore.{lock_voice_from_job, save_structured_voice, get_voice, update_voice_meta}` (L5134–5650) | Atomic GCS voice persistence & OCC CAS metadata updates | **Extend** to accept/preserve `pitch_shift_semitones` & `rvc_model_gcs_path`; add fail-fast `resolve_voice_master_ref_on_gcs` (`MISSING_VOICE_STUDIO_REFERENCE`) |

---

## 5. Required Code Edits, Additions & Callers (Mapped to FS-046 Part 1 Invariants)

### 5.1 Strictly Appearance-Neutral Prompting & Prohibited Anatomy Validator (§2.1, EC-01, EC-02, §7.1 #1)

**Current Root-Cause Leaks Found (must be eliminated):**
1. `platodoom/visual_styles.py:996, 1002, 1007, 1017, 1023, 1028, 1040` (`build_default_retention_explanation`):
   - Hardcodes `"the person's facial likeness, hair, build, and clothing"` (L996), `"outfit"` (L1002, L1023, L1028), `"the person's full facial likeness, hair, clothing"` (L1007), `"the person's recognizable facial identity... wardrobe"` (L1017), `"hairstyle... outfit color cues... skin, clothing surfaces"` (L1028), `"wardrobe palette"` (L1040).
   - **Edit:** Replace all `norm_kind == "person"` branches with 100% appearance-neutral language referencing strictly *"the character's / subject's visual identity, silhouette, proportions, markings, and surface traits depicted in the reference image"* — zero `"person"`, `"hair"`, `"hairstyle"`, `"skin"`, `"clothing"`, `"outfit"`, `"wardrobe"`.
2. `platodoom/channels.py:5112-5113, 5161, 5165, 5173-5175` (`format_ref2va_prompt` default `subject_definitions`) & `L4651, 4657`:
   - Hardcodes `"the person in <Picture ...>, preserving facial likeness, build, hair, and outfit details"` (L5161), `"the person in <Picture ...>, retaining recognizable facial identity... wardrobe"` (L5165), `"hairstyle, build, and outfit color cues"` (L5174), `"from the person... wardrobe palette"` (L5112-5113), and fallback `"the other person"` (L4651, L4657).
   - **Edit:** Replace with strictly appearance-neutral definitions (`"<Subject {s_slot}> is the character depicted in <Picture {pic_slot}>, preserving its exact appearance, silhouette, markings, and defining visual traits directly from the reference pixels."`, and fallback `"another character"`).
3. `platodoom/episode_compiler.py`:
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L136–194):
     - Remove L151's `"hairstyle, build, and outfit color cues... skin texture"`, L162's `"(e.g. outfit...)"`, L186's `"character type/age/gender"` / `"casual young male voice"`, and L190's `"while his lips remain completely closed"`.
     - Add an explicit **STRICT APPEARANCE-NEUTRALITY RULE** forbidding invented species, gender, human anatomy, hair, skin, facial features, or clothing (*"the person"*, *"man"*, *"woman"*, *"hairstyle"*, *"hair"*, *"skin"*, *"skin rendering"*, *"clothing"*, *"outfit"*, *"wardrobe"*, *"arms"*, *"hands"*, *"index finger"*, *"fingers"*, *"eyebrows"*, *"brows"*, *"sneakers"*) unless explicitly written by the operator, and forbidding anatomical expansion of neutral actions (e.g., never expanding *"gesturing"* into *"raising his right index finger"*).
   - `_format_ref_slot_for_llm` (L1366–1375): Replace `: person` with `: character/subject [APPEARANCE-NEUTRAL — rely 100% on <Picture {slot}> pixels; NEVER assume human species, gender, hair, skin, hands, fingers, eyebrows, or clothing]`.
   - `_build_dialogue_instructions` (L1959): Replace `"gruff adult male voice"` with an appearance-neutral vocal delivery example (e.g., `"says in a clear, expressive voice with a natural conversational pace"`).
   - `_adapt_scenario_for_attached_refs` (L2001, L2006, L2010): Replace `"the other person"` with `"the other character"`.

**New Component Needed (Prohibited Fabricated-Anatomy Validator):**
- Add `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` + `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="")` in `platodoom/channels.py` (modeled directly on `find_negative_subtitle_phrasing` at L3813):
  - Strips `<d>...</d>` spoken dialogue spans first (characters may say `"hands"` or `"man"` inside dialogue!).
  - Checks `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape` against word-bounded regexes for the FS-046 §2.1 / §7.1 #1 prohibited term list (`the person`, `man`, `woman`, `hairstyle`, `hair`, `skin`, `skin rendering`, `clothing`, `outfit`, `wardrobe`, `arms`, `hands`, `index finger`, `fingers`, `eyebrows`, `brows`, `sneakers`).
  - Exempts any specific term that appears verbatim in `allowed_source_text` (the operator's `situation` / `premise` / `instruction` / `raw_prompt` when explicitly authored by the operator!).
  - Wire into `validate_ref2va_prompt(..., enforce_appearance_neutrality=..., operator_text=...)` and `_build_clip_ref2va_prompt` so fabricated human-anatomy terms fail fast with `FABRICATED_ANATOMY_TERM` (HTTP 400) before publish/render. *(Careful: only enforce when `enforce_appearance_neutrality=True` or on compiled/published clips with `situation`/`premise` context, or verify impact on existing hand-crafted test prompts in legacy suites — see §5.8!)*

### 5.2 Default Strict `fully_preserved` Character Locks & `<= 1536 px` High-Detail Reference Sizing (§2.2, F-07, EC-01, EC-02, EC-13, §7.1 #1)

**Exact Edits Needed:**
1. **`platodoom/visual_styles.py:1066–1142` (`resolve_effective_clip_provenance`):**
   - For `kind == "person"` (`frame_role == "reference"`):
     - Default (`raw_override` empty and `keep_as_is is None`): ALWAYS return `"recommended_marker": "fully_preserved"` on **both** photorealistic AND stylized channels (even when `stored_prov == "raw_photo"`!).
     - Preserve explicit manual downgrade: if `raw_override in ("raw_photo", "restyle", "raw")` or `keep_as_is is False`, return `"recommended_marker": "partially_preserved"` (and explicit `retention_mode = "partially_preserved" | "attribute_transfer" | "weak_reference"` continues to override `auto` in `resolve_effective_visual_retention` per EC-02).
   - Non-character references preserve natural defaults per §2.2:
     - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) -> `fully_preserved`
     - `kind == "style"` -> `attribute_transfer`
     - `kind == "set"` -> `partially_preserved` (unless `already_in_target_style` or manually locked to `fully_preserved`)
     - `kind in ("prop", "weapon", "vehicle")` -> photorealistic `fully_preserved`; stylized retains `partially_preserved` for raw photos unless already stylized or manually locked.
2. **`platodoom/visual_styles.py:884–942` (`resolve_effective_visual_retention`):**
   - Remove/suppress `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` high-conflict warning for `kind == "person"` (since `fully_preserved` is now the intended default on stylized channels, and its old text mentioned `"live-action skin"`). Keep `STYLE_REF_FULLY_PRESERVED` warning for `kind == "style"`.
3. **`platodoom/channels.py:5699–5708` (`validate_ref2va_prompt`):**
   - **Critical unblocker:** Currently rejects `marker == "fully_preserved"` whenever `is_stylized and kind != "style" and ret_info["provenance"] != "stylized"` in `auto` mode! Update so `kind == "person"` is unconditionally permitted (and required when `locked_marker == "fully_preserved"`) to use `fully_preserved` under stylized channels.
4. **`platodoom/visual_styles.py:1144–1202` (`resolve_ref_image_size`) + `<= 1536 px` Cap Helper:**
   - Add `REF_IMAGE_MAX_EDGE_PX: int = 1536` and pure-stdlib `compute_capped_ref_dimensions(width: int, height: int, *, max_edge_px: int = REF_IMAGE_MAX_EDGE_PX) -> Tuple[int, int]` (preserves aspect ratio cleanly, scales down if `max(w, h) > max_edge_px`, NEVER upscales when `max(w, h) <= max_edge_px`; validates positive ints and `max_edge_px <= 1536`).
   - Update `resolve_ref_image_size(...)`: when any attached reference is a character (`_infer_ref_kind(r) == "person"`), default to **`"max"`** (unless `requested_ref_image_size == "match"` is explicitly passed!), regardless of whether `is_stylized` is True or False!
   - Add `validate_ref_image_max_edge_px(raw_val, *, default=REF_IMAGE_MAX_EDGE_PX) -> int` rejecting values `> 1536` or `<= 0` with `INVALID_REF_IMAGE_RESOLUTION`, and persist `"ref_image_max_edge_px": eff_max_edge` (default `1536`) in `episode_compiler.py` (`_validate_and_hydrate_compiled_clips` L3713, `compile_single_custom_clip` L5689/L5921) and `channels.py` (`validate_episode_manifest` L8729).

### 5.3 Voice-Swap Default vs. Precision-Override Clip Schema, Single-Speaker Guard, Room Acoustics & `MISSING_VOICE_STUDIO_REFERENCE` (§3.1, §3.2, §4, §5.1, EC-03, EC-05, EC-06)

**New Canonical Clip-Level Schema Contracts (`platodoom/channels.py` + `platodoom/episode_compiler.py`):**
1. **`voice_mode` Enum (`channels.py`):**
   - `VALID_CLIP_VOICE_MODES = ("none", "voice_swap", "precision_override", "legacy_audio_ref")`
   - Backward-compatible inference when omitted on legacy manifests:
     - `is_dialogue_track_locked(clip.get("dialogue_track"))` -> `"precision_override"`
     - `bool(clip.get("voice_swap"))` or any character ref with `voice_id` while not `precision_override` -> `"voice_swap"`
     - `bool(clip.get("voice_references"))` -> `"legacy_audio_ref"`
     - Otherwise -> `"none"`
   - Mutual-exclusion invariants:
     - `voice_mode == "voice_swap"` -> `voice_references` MUST be `[]` (0 `<Audio N>` tokens in prompt), `dialogue_track` must be `None` or `mode="none"`, `dialogue_mode = "dialogue_allowed"`, `r34l1sm` strictly forbidden!
     - `voice_mode == "precision_override"` -> `dialogue_track.mode == "voice_studio_locked"` required, `voice_references` MUST be `[]` (0 `<Audio N>` tokens), `dialogue_mode = "dialogue_allowed"`, `r34l1sm` strictly forbidden!
     - `voice_mode == "none"` (EC-03) -> silent / native audio untouched (`voice_swap` is `None`).
2. **Voice-Swap Assignment Schema & Single-Speaker Collision Guard (EC-05):**
   - Define `validate_clip_voice_swap(clip_or_voice_swap, *, visual_references, clip_index=None)` in `channels.py`:
     - Supports binding via explicit clip-level `voice_swap` object (`{voice_id, master_ref_gcs_path, character_ref, subject_slot, ref_text, language, pitch_shift_semitones, rvc_model_gcs_path}`) AND/OR per-character-ref `voice_id` / `speaking` assignments on `references[]`.
     - **EC-05 Fail-Fast Single-Speaker Guard:** Collects distinct active speaking `voice_id`s assigned on the clip in `voice_mode == "voice_swap"`. If `len(distinct_voice_ids) >= 2`, immediately raises `FilmsValidationError("VOICE_SWAP_MULTI_SPEAKER_CONFLICT", ..., status_code=400, details={"clip_index": ..., "voice_ids": ..., "recommended_actions": ["split_into_single_speaker_clips", "switch_to_precision_override"]})`.
     - Normalizes canonical `master_ref_gcs_path` via `resolve_voice_master_ref_gcs_path(voice_id)` (e.g., `refs/voices/<voice_id>/master_ref.wav`).
     - Validates `character_ref` / `subject_slot` belongs to an attached character reference when specified.
3. **Room-Acoustics Preset Contract (§3.3 Stage 3, §4 #3, §5.1 #4):**
   - `VALID_ROOM_ACOUSTICS_PRESETS = ("auto", "subtle_room", "hallway", "outdoor", "dry")`
   - `ROOM_ACOUSTICS_PRESET_SPECS`: deterministic acoustic parameter dictionary (e.g., `subtle_room`: `wet_mix=0.10`, `highpass_hz=100`, `hf_rolloff_hz=8500`, `decay_sec=0.35`; `hallway`: `wet_mix=0.15`, `highpass_hz=110`, `hf_rolloff_hz=7500`, `decay_sec=0.85`; `outdoor`: `wet_mix=0.05`, `highpass_hz=90`, `hf_rolloff_hz=9500`, `decay_sec=0.18`; `dry`: `wet_mix=0.0`, `highpass_hz=80`, `hf_rolloff_hz=None`, `decay_sec=0.0`).
   - `resolve_room_acoustics_preset(raw_preset, *, scene_text="")` normalizes `"auto"` deterministically from scene text (hallway/corridor/gym/warehouse -> `"hallway"`, street/park/beach/alley/outdoor -> `"outdoor"`, default -> `"subtle_room"`) and rejects invalid preset strings with `INVALID_ROOM_ACOUSTICS_PRESET` (HTTP 400).
   - Stored on clips (`clip["room_acoustics_preset"]`) and on Precision-Override `dialogue_track` (`room_acoustics_preset`, `ambient_bed_enabled=True`).
4. **Zero Realism LoRA (`r34l1sm`) on Talking Clips (§3.2):**
   - Currently `channels.py:4634`, `5893`, `8506` and `episode_compiler.py:3089` only strip/forbid `r34l1sm` on `dialogue_locked`, `turbo_8step`, and `final_base_zero_lora`.
   - **Edit:** Extend the guard so **every talking clip** (`voice_mode in ("voice_swap", "precision_override")` OR `dialogue_mode == "dialogue_allowed"`) unconditionally disables `use_realism_lora` for that clip and forbids `r34l1sm` in its prompt!
5. **`MISSING_VOICE_STUDIO_REFERENCE` Fail-Fast Verification (EC-06):**
   - Extend `ChannelGCSStore.validate_episode_assets_on_gcs` (`platodoom/channels.py:12317-12432`):
     - For every clip with `voice_mode == "voice_swap"` (and its `voice_swap` target / character-linked `voice_id`), resolve `master_ref_gcs_path` (`refs/voices/<voice_id>/master_ref.wav` or flat `refs/voices/<file>`) and verify via `gcs.head_object(...)` that it exists and `size_bytes > 0` (and verify `rvc_model_gcs_path` if configured).
     - On missing, deleted, or 0-byte reference, raise `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"clip_index": ..., "voice_id": ..., "object_path": ...})` — NEVER silently fall back to unswapped native MiniMax-H3 voice!

### 5.4 Zero Post-Compile Regex Prompt Surgery & Backend `needs_recompile` State Machine (§5.2, EC-11, §7.1 #2)

**Audit Finding on Existing Regex Surgery:**
- **Python backend (`episode_compiler.py`, `channels.py`, `dialogue_assembler.py`):** ZERO post-compile dialogue regex-patching helpers exist.
  - Note: `episode_compiler.py:2565` (`_strip_dialogue_tags`) is a compile-time sanitizer for `non_verbal_only` clips; `episode_compiler.py:3155/3282` appends `build_locked_dialogue_prose_lines` ONLY in zero-LLM Verbatim mode when no `<d>` tags exist yet. Do NOT introduce any post-compile regex patcher in Python.
- **UI JavaScript (`platodoom/films.py:11636` `syncClipPromptToDialogueTrackJS` and `L16006` `recompactClipReferencesAndPrompt`):** This is where post-compile regex stripping/gluing of `<d>...</d>` lines currently lives. Per Blackboard `[seq=#1]`, `platodoom/films.py` is **strictly deferred to Part 2**, which will delete `syncClipPromptToDialogueTrackJS` and wire the UI to the Part 1 backend `needs_recompile` contract below.

**New Backend State Machine Required in Part 1 (`platodoom/channels.py` + `platodoom/episode_compiler.py`):**
1. **`compute_clip_compile_fingerprint(clip: Mapping[str, Any]) -> str` (`channels.py`):**
   - Deterministic SHA-256 hex digest over the clip's compilation-driving inputs: normalized `situation`, `dialogue_mode`, `voice_mode`, `voice_swap` (`voice_id`, `character_ref`, `subject_slot`), `dialogue_track` (`mode`, `dialogue_track_hash`, lines `spoken_text`/`start_offset_sec`/`language`/`speaker_type`/`character_ref`), `voice_references` identities, `references` (`object_path`, `kind`, `frame_role`, `retention_mode`, `keyframe_time_sec`), `num_frames`, `chain_from_previous`, `style_signature`.
2. **`mark_clip_needs_recompile(clip, *, reason="")` & `apply_clip_post_compile_edit(clip, patch)` (`channels.py`):**
   - Mutates/returns a deep copy of `clip` applying dialogue wording, voice binding, `voice_mode`, or `dialogue_track` edits WITHOUT touching `clip["prompt"]` (zero regex surgery!).
   - Sets `clip["needs_recompile"] = True` and `clip["recompile_reason"] = reason` whenever the new `compute_clip_compile_fingerprint(clip)` differs from `clip.get("compiled_input_hash")` (or when explicitly flagged).
3. **`evaluate_clip_recompile_status(clip)` (`channels.py`):**
   - Returns `{"needs_recompile": bool, "reason": str, "compiled_input_hash": ..., "current_input_hash": ...}` — detects BOTH explicit `clip["needs_recompile"] is True` AND silent drift where `compiled_input_hash` was stamped at compile time and later invalidated by an edit.
4. **Stamp on Compile & Reset on Re-Compile (`episode_compiler.py`):**
   - `compile_single_custom_clip`, `_validate_and_hydrate_compiled_clips` (used by `compile_episode_prompts` and `compile_verbatim_episode`), and `reroll_single_clip` all stamp:
     - `clip["needs_recompile"] = False`
     - `clip["recompile_reason"] = ""`
     - `clip["compiled_input_hash"] = compute_clip_compile_fingerprint(clip)`
   - In `reroll_single_clip` (L4451–4483): also relax stale pre-reroll validation when `raw_target_clip.get("needs_recompile")` is True so re-compiling a dirty clip always succeeds cleanly!
5. **Publish / Render Fail-Fast Gate (`channels.py`):**
   - In `validate_episode_manifest(..., reject_stale_clips: bool = False)` (default `False` for draft inspection/reroll, `True` in `ChannelGCSStore.publish_episode_manifest` and explicit publish checks):
     - If ANY clip has `needs_recompile == True` OR (`compiled_input_hash` is present and `!= compute_clip_compile_fingerprint(clip)`), raise `FilmsValidationError("CLIP_NEEDS_RECOMPILE", ..., status_code=400, details={"stale_clip_indices": [...], "reasons": {...}})` — blocking stale publish/render deterministically!

### 5.5 Exact 800-Sample 32 kHz Audio Alignment & Speech-Span `[start_i, end_i]` Metadata Export (`platodoom/dialogue_assembler.py` + `platodoom/channels.py`, §4, EC-09, EC-10)

**Already Present (Reuse):**
- `mix_dialogue_wavs_local` (`dialogue_assembler.py:553–702`) already pads/trims `guide_32k.wav` to exact `T_aud * 800` samples and verifies `sample_count % 800 == 0` via pure-Python RIFF probing.

**Gaps to Add in Part 1:**
1. **Speech-Span & 40 Hz Latent-Token Mask Interval Export (`channels.py` + `dialogue_assembler.py`, §4 #2, EC-09):**
   - Add `compute_dialogue_speech_spans(lines, *, target_audio_tokens, clip_duration_sec)` in `channels.py` (re-exported in `dialogue_assembler.py`):
     - Extracts every line's `[start_offset_sec, end_offset_sec]` (clamped to `[0.0, clip_duration_sec]`), merges overlapping/adjacent intervals (`start_next <= end_prev + 1e-4`), and computes exact 40 Hz token spans:
       - `speech_spans`: `[[round(s, 6), round(e, 6)], ...]` (seconds, e.g., `[[2.5, 7.9]]` for EC-09)
       - `speech_token_spans`: `[[max(0, math.floor(s * 40)), min(T_aud, math.ceil(e * 40))], ...]` (exact `audio_denoise_mask = 0` columns in `(H=2, W=T_40)`)
       - `silent_spans`: complementary intervals in `[0.0, clip_duration_sec]` (`audio_denoise_mask = 1` for native footsteps/room tone!)
       - `audio_vae_crop_input`: `False` (explicitly enforcing ComfyUI `#15972` guard)
   - Emit `speech_spans`, `speech_token_spans`, `silent_spans`, and `audio_vae_crop_input: False` on every validated/assembled `voice_studio_locked` `dialogue_track`, AND persist serialized `speech_spans` + `speech_token_spans` + `audio_vae_crop_input: "false"` in `guide_custom_meta` on GCS (`dialogue_assembler.py:1174-1182`).
2. **Standalone Arbitrary-WAV 800-Sample Alignment Helper (`dialogue_assembler.py`, EC-10):**
   - Add `align_sample_count_800(sample_count: int) -> int` (`((n + 799) // 800) * 800` for `n > 0`) and `align_wav_32k_to_800_samples(input_wav_path, output_wav_path)` (pure-stdlib PCM16/PCM24/PCM32 RIFF reader/padder — zero external deps — that deterministically zero-pads the tail of any 32 kHz WAV whose sample count is not a multiple of `800` samples and verifies `out_samples % 800 == 0` with zero leading samples dropped / `crop_input=False`).

### 5.6 `voice_studio.py` — `master_ref.wav` GCS Path Resolution & `voice_meta.json` Schema Extension (EC-06, EC-16)

**Exact Edits Needed:**
1. **`validate_voice_meta` (`platodoom/voice_studio.py:3075–3257`):**
   - Add optional field `pitch_shift_semitones`:
     - Accepts `None` (default) or finite `int`/`float` (not `bool`) within `[-12.0, +12.0]` (rounded to 3 decimals). Rejects invalid types/bounds with `FilmsValidationError("INVALID_VOICE_META", ..., status_code=400)`.
   - Add optional field `rvc_model_gcs_path`:
     - Accepts `None` / `""` (normalized to `None`) or a validated canonical GCS object path under `refs/voices/<voice_id>/` or `voice_studio/` (using `validate_voice_media_proxy_path`, rejecting traversal/`gs://`/control chars and enforcing `.pth` or `.zip` suffix). Rejects invalid paths with `FilmsValidationError("INVALID_VOICE_META", ..., status_code=400)`.
   - Include both fields in the returned normalized dict (preserving 100% backward compatibility for existing 15-field `voice_meta.json` docs — both default cleanly to `None`).
2. **Persistence & Hydration Call Sites:**
   - `VoiceStudioGCSStore.lock_voice_from_job` (L5134, L5276) & `save_structured_voice` (L5396, L5426): accept optional `pitch_shift_semitones: Optional[float] = None` and `rvc_model_gcs_path: Optional[str] = None` kwargs and pass into `validate_voice_meta`.
   - `VoiceStudioGCSStore.update_voice_meta` (L5609): automatically supports OCC CAS patching of both fields via `validate_voice_meta`.
   - `ChannelGCSStore._item_from_gcs_ref_meta` (`platodoom/channels.py:11545–11595`): hydrate `item["pitch_shift_semitones"]` and `item["rvc_model_gcs_path"]` from `vmeta` so listed voices expose them to Studio & Colab.
3. **`master_ref.wav` GCS Path Resolution & Fail-Fast Verifier (`voice_studio.py`):**
   - Add `resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]`:
     - Structured slug (`voice_id`) -> `{"voice_id": vid, "structured": True, "master_ref_gcs_path": f"refs/voices/{vid}/master_ref.wav", "voice_meta_gcs_path": f"refs/voices/{vid}/voice_meta.json"}`.
     - Explicit `refs/voices/<vid>/master_ref.wav` -> structured resolution.
     - Explicit legacy flat `refs/voices/<file>.<ext>` -> `{"voice_id": None, "structured": False, "master_ref_gcs_path": valid_path, "voice_meta_gcs_path": None}`.
   - Add `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path: str) -> Dict[str, Any]` (and thin wrapper on `VoiceStudioGCSStore`):
     - Resolves canonical path, runs `gcs_store.head_object(master_ref_gcs_path)` (verifying non-null & `size_bytes > 0`), optionally hydrates `voice_meta.json` (and verifies `rvc_model_gcs_path` via `head_object` if configured).
     - Fails fast with `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"voice_id": ..., "object_path": ...})` if missing, deleted, or empty!

### 5.7 Per-Episode Render Profile Default (`turbo_8step` Default <-> `base_20step` Official Stock Base) (§5.3, EC-07, EC-08)

**Exact Edits Needed:**
1. **`platodoom/channels.py:232–328`:**
   - Change `DEFAULT_RENDER_PROFILE_ID: str = "turbo_8step"` (was `"realism_30step"`).
   - In `RENDER_PROFILE_REGISTRY`:
     - `"turbo_8step"`: set `"is_default": True`, `"display_label": "8-Step Turbo (Default)"`.
     - `"base_20step"`: update to official Stock MiniMax-H3 settings per §5.3:
       - `"display_label": "20-Step Base (Max Detail)"`
       - `"steps": 20`
       - `"sampler": "res_multistep"`
       - `"scheduler": "simple"` (**CRITICAL:** was `"beta"` at L299!)
       - `"shift_video": 12.0`, `"shift_audio": 3.0`
       - `"quantization": "int8_convrot"`
       - `"use_realism_lora": False`, `"realism_lora_strength": 0.0`, `"realism_trigger_token": ""`
       - `"is_default": False`
     - `"realism_30step"`: set `"is_default": False` (keep registered for backward compatibility).
   - In `list_render_profiles()` (L6217): put `"turbo_8step"` first, `"base_20step"` second, followed by `"base_30step"` and `"realism_30step"`.
2. **`platodoom/channels.py:6513–6605` (`resolve_effective_render_profile_for_style`):**
   - Preserve `turbo_8step` as the default across BOTH photorealistic AND stylized channels (never force-switch `turbo_8step` to `base_30step` or `realism_30step`!).
   - Keep `base_20step` cleanly honored whenever explicitly requested (`20-Step Base` toggle).
   - Add optional `has_precision_override: bool = False` and `has_talking_clips: bool = False` kwargs (or compute in `validate_episode_manifest`):
     - When `has_precision_override=True` and resolved profile is `turbo_8step`, attach non-blocking advisory flags `precision_override_turbo_advisory = True` and `precision_override_advisory_message = "..."` recommending `base_20step` WITHOUT silently switching the operator's profile (EC-08).
     - When `has_talking_clips=True` and resolved profile has `use_realism_lora=True`, disable Realism LoRA (`use_realism_lora=False` / route to Base Zero-LoRA) per §3.2 so talking clips NEVER run with `r34l1sm`.
3. **`platodoom/visual_styles.py:20` & `platodoom/config.py:115-117`:**
   - Update `DEFAULT_BASE_STEPS: int = 20` (was `30`).
   - Align `platodoom/config.py:115-117` (`DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`): `"render_profile": "turbo_8step"` and `"base_steps": 20`. *(Verify whether `config.py` edits are in-scope or if `get_channel_preferences` should also respect the new default — `config.py` is NOT in the deferred list in Blackboard `[seq=#1]`, so aligning `config.py:115-117` prevents fresh `knightcore` configs from silently overriding `DEFAULT_RENDER_PROFILE_ID` back to `realism_30step`!)*

---

## 5.8 Upstream Callers, Downstream Consumers & Impacted Existing Tests

### Callers & Consumers That Must Stay Contract-Compatible
| Caller / Consumer File | Status in Part 1 | Touched Part 1 Interfaces | Compatibility Notes |
|---|---|---|---|
| `platodoom/films.py` | **DEFERRED (Part 2)** | Calls `compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`, `assemble_clip_dialogue_track`, `publish_episode_manifest`, `get_channel_preferences`, `validate_voice_meta` | Keep all new parameters on Part 1 functions **optional with sensible defaults** so `films.py` continues importing and executing cleanly until Part 2 updates the UI/routes! |
| `platodoom/gemini_compiler.py` | Unchanged | Calls `compile_single_custom_clip` (L808), `validate_episode_manifest`, `resolve_effective_render_profile_for_style` | Public website (`{Public TikTok-Style Website}`) passes explicit `render_profile` (`realism_30step` / `base_30step` / `turbo_8step`) and `ref_image_size`; keep `compile_single_custom_clip` backward-compatible with its existing kwargs (FS-046 §5.3 #3). |
| `platodoom/films_colab.py` | **DEFERRED (Part 3)** | Imports `DEFAULT_RENDER_PROFILE_ID`, `is_dialogue_track_locked`, calls `ensure_episode_dialogue_tracks_assembled`, reads `episode["render_profile"]`, `episode["ref_image_size"]` | Exporting `"ref_image_max_edge_px"`, `"voice_mode"`, `"voice_swap"`, `"room_acoustics_preset"`, and `dialogue_track["speech_spans"]` as additive fields on `episode.json` gives Part 3 clean typed inputs without breaking existing readers. |
| `platodoom/batch_queue.py` & `platodoom/web_api.py` | **DEFERRED** | Read `episode.json` and `render_profile` | Keep `realism_30step` and `base_30step` registered in `RENDER_PROFILE_REGISTRY` so legacy queued episodes continue validating cleanly. |

### Existing Test Suites With Pre-FS-046 Assertions Requiring Intentional Reconciliation
The following existing unit tests assert pre-FS-046 behaviors that are **explicitly superseded** by FS-046 Part 1 and will need targeted updates alongside the new FS-046 Part 1 test suite:
1. **`tests/test_fs028_visual_styles_and_zero_lora.py`:**
   - L483–493, L635, L710, L984–1016: asserted raw `person` refs under stylized channels defaulted to `partially_preserved` and rejected `fully_preserved` (superseded by FS-046 §2.2 — `person` now defaults to `fully_preserved`; `set` / `prop` raw refs remain `partially_preserved`).
   - L1365–1380: asserted `resolve_ref_image_size` returned `"match"` for raw refs under stylized channels (superseded by FS-046 §2.2 — character-bearing episodes default to `"max"` capped at `<= 1536 px`).
   - Note: L1203, L1324 test Colab notebook graph generation (`scheduler == "beta"`) in `films_colab.py` — do NOT touch `films_colab.py` in Part 1; verify whether those tests read `RENDER_PROFILE_REGISTRY["base_20step"]["scheduler"]` or hardcoded notebook JSON.
2. **`tests/test_fs030_visual_retention_controls.py`:**
   - L196, L205: asserted raw `person` under stylized PS2 resolved `locked_marker == "partially_preserved"` and emitted `high_conflict_advisory == "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` (superseded by FS-046 §2.2).
   - Check hardcoded test fixture prompts containing `"hair"`, `"outfit"`, `"face"` if the fabricated-anatomy validator runs globally vs. strictly when `enforce_appearance_neutrality=True` or on `compile_*` outputs! **Design recommendation:** Make `find_fabricated_anatomy_terms` enforced unconditionally in `episode_compiler.py` (`_build_clip_ref2va_prompt` for all compiled prompts, exempting terms explicitly present in operator `situation`/`premise`/`raw_prompt`), and opt-in (`enforce_appearance_neutrality: bool = False` default on low-level `validate_ref2va_prompt` for legacy hand-crafted test prompts, `True` on `compile_*` and when `operator_text` is provided) OR update legacy fixtures cleanly — planner should lock this boundary carefully!
3. **`tests/test_fs041_part1_voice_studio_contracts_and_store.py`:**
   - Confirm `validate_voice_meta` optional fields (`pitch_shift_semitones=None`, `rvc_model_gcs_path=None`) do not break any exact-key-count assertions on `voice_meta.json`.
4. **`tests/test_fs043_part2_dialogue_timeline_and_compiler.py`:**
   - Verify additive `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input=False` on `dialogue_track` remain 100% compatible with existing `dialogue_track_hash` tests (do NOT change the existing `compute_dialogue_track_hash` tuple so cached GCS WAVs stay valid!).
5. **Any test asserting `DEFAULT_RENDER_PROFILE_ID == "realism_30step"` or default `knightcore` profile:**
   - Check `tests/test_fs028*`, `tests/test_batch_storage_and_compiler.py`, `tests/test_fs043_part3*`, `tests/test_fs035*` when switching `DEFAULT_RENDER_PROFILE_ID` to `"turbo_8step"` and `config.py:115` to `"turbo_8step"`.

