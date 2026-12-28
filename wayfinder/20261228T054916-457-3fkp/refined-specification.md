# Refined Specification (Auto-Bridged Stage 1 for FS-046 Part 2 Run `20261228T054916-457-3fkp`)

## Active FS-046 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Playwright MCP on Stage 3 ONLY, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T054916-457-3fkp/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261228T054916-457-3fkp/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 2 pytest API/UI suites & live Playwright verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261228T054916-457-3fkp` for human review and merge.

## FS-046 PART 2 OF 3 Governance, Episode Studio Voice-Swap UI & Zero Regex Surgery Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; permanently eliminate post-compile regex prompt surgery; never weaken FS-042/FS-043/FS-045 Episode Studio or Voice Studio capabilities.
- **STRICT PART 2 SCOPE ONLY (`platodoom/films.py` + Part 2 pytest & Playwright browser verification suites):**
  - **IN SCOPE (§2.2 manual lock UI, §3.1 #2, §4 #1 & #4, §5.1, §5.2 UI/JS, §5.3, §6 EC-01, EC-02, EC-05, EC-06, EC-08, EC-11, §7.1 #2 & #4):**
    1. **Decluttered Default Clip Authoring — Single Character-Chip `Voice:` Control (`platodoom/films.py` — §3.1 #2, §5.1 #1–#2):**
       - Show strictly **one** clean `Voice:` selector right on each attached character chip (both in the top clip builder and on compiled clip cards), pre-filled with that character's linked Voice Studio voice or `None / Native`.
       - By default (**Voice Swap** mode), keep the heavy `Dialogue Track (Voice Studio)` box, `Start(s)` timers, `Assemble & Preview` button, and old legacy `<Audio 1..3>` (`+ Attach Voice` / `Attach Voice & Re-Compact`) bars **completely hidden** from clip cards.
       - Show per-character retention lock control defaulting to `fully_preserved` on uploaded character references across all channels (including stylized) while preserving manual selection of `partially_preserved` / `attribute_transfer` / `weak_reference` (`EC-01`, `EC-02`).
    2. **Opt-In Advanced Disclosures & Room Acoustics Preset (`platodoom/films.py` — §4 #1 & #4, §5.1 #2–#4):**
       - **Precision Override (Exact Pre-Recorded Line):** Tucked behind a discreet opt-in toggle per clip. Enabling it reveals pre-recorded Voice Studio take selection, timeline fit bar, Assemble & Preview, and start timing cleanly BEFORE compiling — and if the episode is still set to `8-Step Turbo`, surfaces a clear non-blocking plain-English advisory recommending `20-Step Stock Base` with a 1-click button to switch that episode to `20-Step Base` (`EC-08`).
       - **Legacy MiniMax Native Timbre (`<Audio 1..3>`):** Tucked strictly behind a collapsed advanced toggle for backward compatibility, never shown alongside Voice Swap or Precision Override.
       - **Single-Speaker Voice-Swap Guard (`EC-05`):** When 2+ distinct Voice Studio voices are assigned as active speakers in one clip in Voice Swap mode, immediately display a clear plain-English warning explaining Voice Swap handles 1 speaking voice per clip and offering `1 shot = 1 beat` split guidance OR 1-click switch to Precision Override.
       - **Room Acoustics Preset Control:** Expose a simple optional per-clip selector (`Auto / Subtle Room` default, `Hallway / Echo`, `Outdoor`, `Dry`) on Voice-Swap and Precision-Override clips.
    3. **Zero Regex Prompt Surgery & Deterministic `Needs Re-Compile` State Machine (`platodoom/films.py` — §5.2, EC-11):**
       - Permanently remove `sync-dialogue-prompt` and all frontend regex stripping/gluing of `<d>...</d>` lines onto compiled prompt text.
       - Whenever the operator edits a clip's spoken wording, linked voice, voice mode (`Voice Swap` <-> `Precision Override`), or Precision-Override timing AFTER compiling, transition the clip deterministically to **`Needs Re-Compile`**, show a clear single **`Re-Compile Clip`** action that regenerates the full 6-section prompt cleanly, and block publish / immediate render / batch enqueue on stale `Needs Re-Compile` clips.
    4. **Per-Episode Render Profile Toggle (`platodoom/films.py` — §5.3):**
       - Preserve **8-Step Turbo (Default)** everywhere and expose one clean per-episode toggle (**`8-Step Turbo (Default)`** <-> **`20-Step Base (Max Detail)`**) that persists accurately across Direct Studio launch and Batch Queueing, without relaxing `{Public TikTok-Style Website}` `<= 15s` bounds.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{1,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 2 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs046_part2_studio_voice_swap_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus inspecting live rendered UI via `playwright` MCP screenshots/snapshots/console checks) asserting: (1) default clip builder & clip cards show strictly `1` character-chip `Voice:` control with stacked Dialogue Track & legacy `<Audio 1..3>` bars completely hidden (`is_visible() == False`); (2) assigning 2 distinct swapped voices inside one Voice-Swap clip triggers the multi-speaker advisory clearly; (3) toggling Precision Override reveals exact pre-recorded controls + non-blocking 20-step Base advisory on 8-step Turbo with working 1-click switch; (4) editing spoken wording or voice mode post-compile marks the clip `Needs Re-Compile`, blocks stale publish/render, and cleanly re-compiles with zero regex surgery; (5) per-episode `8-Step Turbo <-> 20-Step Base` toggle and Room Acoustics preset persist accurately with `0` browser console errors — plus keep `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (updating legacy assertions that expected Dialogue Track to be expanded by default or `sync-dialogue-prompt` regex patching to match FS-046 §5), and `tests/test_batch_architecture_and_ui.py` 100% green.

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
# Codebase & Dataflow Map — FS-046 Part 2 of 3 (`platodoom films` Episode Studio Simplified Voice-Swap UI, Opt-In Precision Override, Zero Regex Prompt Surgery, `Needs Re-Compile` State Machine & Per-Episode `8-Step Turbo <-> 20-Step Base` Toggle)

**Run ID:** `20261228T054916-457-3fkp`  
**Target Spec:** `functional_specification_046.md` (§2.2 [manual lock UI], §3.1 #2, §4 #1 & #4, §5.1, §5.2 [UI/JS], §5.3, §6 [EC-01, EC-02, EC-05, EC-06, EC-08, EC-11], §7.1 #2 & #4)  
**Prerequisite Commit Merged on `main`:** `5187d66` (*Merge FS-046 Part 1: Neutral prompt compiler, fully_preserved locks, Voice-Swap schemas, and 800-sample audio alignment*)  
**Authoritative Glossary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape, Entry Points & Strict Part Boundaries

### 1.1 Active Entry Points & Runtime Configuration
- **Local Studio Server & UI Monolith:** `platodoom/films.py` (`32,881` lines)
  - Entry point: `run_films_cli(...)` (L32524) → `ensure_films_server(...)` (L32327) → `FilmsLocalServer` (L27440) serving `127.0.0.1:<port>` with session-cookie + CSRF (`X-Platodoom-CSRF`) + Host/Origin validation.
  - Embedded SPA HTML/CSS/JS renderer: `_render_studio_html(csrf_token: str, port: int) -> str` (L4308–26631; single `<script>` block verified via `node --check`).
  - HTTP API router: `FilmsLocalServer._build_handler_class()` (L28447–32238).
  - Body limits: `MAX_JSON_BODY_BYTES = 256 * 1024`, `MAX_EPISODE_JSON_BODY_BYTES = 16 * 1024 * 1024`.
- **Storage & Configuration Backbone:**
  - Local user config (`0o600`): `~/.platodoom/config.json` (overridable via `PLATODOOM_CONFIG_PATH` / `PLATODOOM_HOME`), storing `films.active_channel_id` and `films.channels.<channel_id>` preferences (`render_profile`, `base_steps`, `dialogue_mode`, `music_mode`, `episode_mode`, `aspect_ratio`, `default_visual_style`, `excluded_*`, `seed_bank`).
  - `{GCS Single Source of Truth}` (`gs://<bucket>/`, GCP project `986841091516`):
    - `refs/people/<file>`, `refs/scenes/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/styles/<file>`, `refs/videos/<file>`
    - `refs/voices/<voice_id>/{master_ref.wav,voice_meta.json,<optional_rvc>.pth|.zip}` (and legacy flat `refs/voices/<file>.<ext>`)
    - `voice_studio/jobs/<job_id>/job.json` + synthesized takes (`outputs/*.wav`)
    - `channels/<channel_id>/channel.json`
    - `channels/<channel_id>/episodes/<episode_id>/episode.json` (+ `dialogue/clip_<NN>/{master_48k.wav,guide_32k.wav}`)
    - `queue/episodes/<batch_job_id>.json` & `queue/swap/<batch_job_id>.json`
    - `feeds/catalog.json`

### 1.2 Strict Part 1 / Part 2 / Part 3 Scope Boundaries
- **IN SCOPE (Part 2 — Edit Targets):**
  - `platodoom/films.py` (Episode Studio `{Custom Clip Builder}` + Clip-List Review HTML/CSS/JS, render-profile controls, character chip voice/retention controls, opt-in Precision Override disclosure, `Needs Re-Compile` state machine, and local HTTP route forwarding).
  - New Part 2 test suite (`tests/test_fs046_part2_*.py`) plus surgical test-expectation alignment where older FS-043/FS-044/FS-038 UI tests explicitly asserted pre-FS-046 regex patching (`sync-dialogue-prompt`), unhidden default `Dialogue Track` panels, or pre-FS-046 `person` `partially_preserved` / `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisories.
- **STRICTLY OUT OF SCOPE (Read-Only / Do NOT Edit):**
  - Part 1 merged contracts: `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`
  - Part 3 deferred Colab engine: `platodoom/films_colab.py`, all `notebooks/*.ipynb`
  - Unrelated subsystems: `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`

---

## 2. End-to-End Current Dataflow & Storage

### 2.1 Channel Load & Render-Profile Resolution
1. Browser enters Channels Studio (`setStudioWorkspace("knightcore")`, L12184) → calls `loadKnightcoreChannel(cid)` (L17930) → `GET /api/channels/<cid>` (L29116).
2. Server calls `ChannelGCSStore.list_channel_assets(cid)` (`platodoom/channels.py` L14270), which returns:
   - `sticky_render_profile` (from `get_channel_preferences` → defaults to `turbo_8step` and `base_steps=20` on fresh workspaces after Part 1!),
   - `render_profiles` (`[turbo_8step, base_20step, base_30step, realism_30step]` via `list_render_profiles()`),
   - `people`, `assets`, `sets`, `styles`, `voices` (enriched via `_enrich_voice_studio_voice` at `films.py` L27241), `music`, `episodes`, `preferences`, `channel_manifest`.
3. **Current Disconnect in `films.py` JS:**
   - `kcState.profileId` initializes to `"realism_30step"` (L11919), `kcState.baseSteps` initializes to `30` (L11942), `normalizeKcProfileId` defaults to `"realism_30step"` (L10973), `normalizeBaseStepsJS` defaults to `30` (L10401), and `#kcProfileGrid` renders `[30-Step Realism LoRA | 8-Step Turbo]` (L6909–6923).
   - `syncVisualStyleAndAutoProfileUI` (L13232–13266) forcibly overrides `base_20step` / `base_30step` back to `realism_30step` whenever the episode is photorealistic (L13250–13252), violating FS-046 §5.3 & EC-07!
   - Switching profile cards calls `POST /api/channels/<cid>/settings` (L29374), which persists to `~/.platodoom/config.json` + GCS `channel.json` (currently with stale `30` fallbacks at L29402 & L29424).

### 2.2 Custom Clip Authoring & Compilation (`{Custom Clip Builder}`)
1. Operator opens Custom Clip Builder (`#kcCustomClipComposer`, L7230–7295; rendered by `renderCustomClipComposer`, L12434–12915).
2. Clicking a `People` chip (L12817–12868):
   - Appends visual ref to `kcState.customClip.visualRefs` with `retention_mode: "auto"`.
   - **Current Legacy Behavior (To Replace):** Lines 12841–12868 look up `resolveDefaultVoiceForCharacterJS(it.object_path)` and **auto-push the voice into legacy `cc.voiceRefs` (`<Audio 1..3>`)**, emitting `cc.ec16Notice` if `duration_sec > 15.0`.
   - Inline chip badge (`createInlineCharVoiceBadgeJS`, L11472) renders `Voice:` `<select class="kc-char-voice-select">`, whose `change` calls `assignVoiceToCharacterInlineJS` (L11417) → `PATCH /api/voice-studio/voices/<voice_id>` updating `default_character_ref` in `voice_meta.json`, **without** stamping `vr.voice_id` onto the clip ref or managing clip-level `voice_mode`.
3. Clicking `Compile & Add Clip` (`compileAndAddCustomClip`, L13070–13230) → `POST /api/channels/<cid>/clips/compile` (`films.py` L29567–29646) → `compile_single_custom_clip(...)` (`episode_compiler.py` L5795).
   - **Current Route Gap:** `films.py` L29608–29645 does **NOT** forward `voice_mode`, `voice_swap`, `room_acoustics_preset`, or `ref_image_max_edge_px` to `compile_single_custom_clip(...)`, nor does it clear `voice_references` when `voice_mode == "voice_swap"`.
   - **Current JS Gap:** `compileAndAddCustomClip` does **NOT** send `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track` (when Precision Override is opted-in pre-compile), or `ref_image_max_edge_px`, and does not capture `ref_image_max_edge_px` onto `kcState.draft`.

### 2.3 Compiled Clip Review, Post-Compile Edits & Regex Prompt Patching (To Replace)
1. Compiled clips render via `renderKcDraft()` (L17097–17924).
2. **Current Cluttered Stacking on Every Clip Card:**
   - Character chip shows `createRetentionModeSelectJS` + `createInlineCharVoiceBadgeJS` (`Voice:`), AND
   - `renderClipDialogueTrackEditorJS` (L16389–17095) unconditionally appends a `<details class="kc-dialogue-track-box" data-clip-dialogue-editor="N">` titled `"Dialogue Track (Voice Studio)"` (with `Start(s)` inputs, `Assemble & Preview Clip Dialogue`, and `Sync Prompt to Dialogue`), AND
   - Lines 17654–17816 append `<details class="kc-legacy-timbre-disclosure" data-legacy-timbre-disclosure="N">` (`"Legacy Timbre Reference (Advanced)"` with `"Attach Voice & Re-Compact"`) on every non-dialogue-locked clip.
3. **Current Post-Compile Regex Prompt Surgery (To Eliminate Permanently):**
   - `syncClipPromptToDialogueTrackJS(clip)` (L11636–11745) strips `<d>...</d>` and splices timestamped cues directly into compiled `clip.prompt` via regexes.
   - Invoked from 9 call sites: `attachTakeToClipDialogueTrackJS` (L11796), reorder up/down/delete/text/language/start-offset handlers in `renderClipDialogueTrackEditorJS` (L16771, L16789, L16804, L16825, L16847, L16865), post-`dialogue/assemble` handler (L17000), and the `"Sync Prompt to Dialogue"` button (`data-action="sync-dialogue-prompt"`, L17039–17045).
   - `Voice Studio` modal `confirmVocSendToClip()` (L25270–25291) calls `attachTakeToClipDialogueTrackJS` → triggers regex surgery instead of opting into `precision_override` and marking `needs_recompile = true`.

### 2.4 Publish, Colab Launch & Cross-Channel Batch Enqueue
1. **Publish to GCS:** `#kcPublishBtn` (L19363) → `POST /api/channels/<cid>/episodes/publish` (L30115) → `ChannelGCSStore.publish_episode_manifest(cid, manifest_obj)` (`channels.py` L13726).
   - Part 1 ALREADY enforces `validate_episode_manifest(..., reject_stale_clips=True)` (`CLIP_NEEDS_RECOMPILE`), `validate_clip_voice_swap` (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`), `ensure_episode_dialogue_tracks_assembled`, and `validate_episode_assets_on_gcs` → `verify_voice_studio_reference_on_gcs` (`MISSING_VOICE_STUDIO_REFERENCE`).
2. **Publish & Open / Auto-Run Colab:** `launchKcColabRun` (L14660) → `POST /api/channels/<cid>/colab/launch` (L30349) → `launch_episode_on_colab` (`films_colab.py` L2323) → `stage_episode_colab_notebook` → `store.publish_episode_manifest` (when `publish_first=True`).
3. **Publish & Add to Batch Queue:** `publishAndEnqueueEpisode` (L26247) → `POST /api/channels/<cid>/batch/enqueue` (L30420) / `POST /api/batch/enqueue` (L30901) → `enqueue_studio_episode_job` (`batch_queue.py` L1408) → `store.publish_episode_manifest`.
   - **Current Route Bug in `films.py` (L30470–30493 & L30957–30980):** Both enqueue routes call raw `resolve_render_profile(...)` + `_align_manifest_for_target_profile(...)` instead of `resolve_effective_render_profile_for_style(...)` — if a caller submits `render_profile="realism_30step"` on a talking episode, raw `resolve_render_profile` leaves `use_realism_lora=True`, `_align_manifest_for_target_profile` injects `r34l1sm`, and `validate_episode_manifest` fails instead of routing talking clips cleanly off Realism LoRA!

---

## 3. Existing Merged FS-046 Part 1 Modules & Functions to Reuse (DO NOT Re-Implement or Modify)

### 3.1 `platodoom/visual_styles.py`
| Export / Function | Location | Exact Contract / Return Shape |
|---|---|---|
| `DEFAULT_BASE_STEPS` | L14 (top constants) | `20` (20-Step Stock Base default) |
| `REF_IMAGE_MAX_EDGE_PX` | L15 (top constants) | `1536` (L4 attention-budget longest-edge cap) |
| `resolve_effective_clip_provenance(ref, visual_style)` | L1073–1140 | Returns `{provenance, stored_provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`. **Key FS-046 change:** `recommended_marker == "fully_preserved"` for `kind == "person"` on BOTH photorealistic AND stylized channels (`"partially_preserved"` for `set` / raw non-person stylized refs, `"attribute_transfer"` for `style`). |
| `resolve_effective_visual_retention(ref, visual_style=None)` | L883–944 | Returns `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, stored_provenance, provenance_override, already_in_target_style, high_conflict_advisory, advisory_message}`. **Key FS-046 change (L918):** `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory only fires when `kind != "person"`. |
| `build_default_retention_explanation(kind, marker, prov_info=None, is_stylized=False, *, frame_role="reference")` | L947–1070 | Strictly appearance-neutral clauses for `kind == "person"` (zero *"person"*, *"hair"*, *"skin"*, *"clothing"*, *"outfit"*, *"wardrobe"*). |
| `validate_ref_image_max_edge_px(raw_val, *, default=1536)` | L1143–1183 | Validates integer in `[1, 1536]`, raises `ValueError` otherwise. |
| `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None)` | L1212–1278 | Returns `"max"` automatically whenever any ref has `kind == "person"`. |

### 3.2 `platodoom/channels.py`
| Export / Function | Location | Exact Contract / Return Shape |
|---|---|---|
| `DEFAULT_RENDER_PROFILE_ID` | L296 | `"turbo_8step"` |
| `RENDER_PROFILE_REGISTRY` | L303–395 | Includes `"turbo_8step"` (`is_default=True`, `display_label="8-Step Turbo (Default)"`, `steps=8`, `sampler="euler"`, `scheduler="simple"`), `"base_20step"` (`display_label="20-Step Base (Max Detail)"`, `quantization="int8_convrot"`, `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`), `"base_30step"`, `"realism_30step"`. |
| `list_render_profiles(channel_kind=None)` | L7200–7213 | Returns `[turbo_8step, base_20step, base_30step, realism_30step]` for Ref2VA. |
| `VALID_CLIP_VOICE_MODES` | L204 | `("voice_swap", "precision_override", "legacy_timbre", "native")` |
| `VALID_ROOM_ACOUSTICS_PRESETS` | L205 | `("auto", "subtle_room", "hallway", "outdoor", "dry")` |
| `ROOM_ACOUSTICS_PRESET_SPECS` | L206–240 | Dict mapping `subtle_room`, `hallway`, `outdoor`, `dry` → `{resolved_preset, display_label, wet_mix, highpass_hz, hf_rolloff_hz, decay_sec}`. |
| `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` | L249–267 | 17 prohibited anatomy/species/wardrobe regexes (`skin rendering`, `index finger`, `the person`, `hairstyle`, `eyebrows`, `clothing`, `wardrobe`, `sneakers`, `fingers`, `outfit`, `woman`, `hands`, `brows`, `hair`, `skin`, `arms`, `man`). |
| `validate_room_acoustics_preset(raw, *, default="auto")` | L3353–3373 | Returns normalized preset string or raises `FilmsValidationError("INVALID_ROOM_ACOUSTICS_PRESET", 400)`. |
| `resolve_room_acoustics_preset(raw, *, scene_text="")` | L3376–3395 | Resolves `"auto"` via hallway/outdoor keywords → `{requested_preset, resolved_preset, display_label, wet_mix, highpass_hz, hf_rolloff_hz, decay_sec}`. |
| `validate_clip_voice_mode(raw, *, allow_none=False, default="native")` | L3398–3423 | Validates against `VALID_CLIP_VOICE_MODES` or raises `INVALID_VOICE_MODE`. |
| `resolve_clip_voice_mode(clip_or_mode=None, *, visual_references=(), voice_references=(), dialogue_track=None, voice_swap=None)` | L3426–3476 | Deterministic precedence: explicit `voice_mode` → `precision_override` (locked `dialogue_track`) → `voice_swap` (explicit `voice_swap` or `person` ref with `voice_id` and `speaking != False`) → `legacy_timbre` (`voice_references`) → `native`. |
| `validate_clip_voice_swap(raw_voice_swap, *, visual_references, voice_mode, clip_index=None)` | L3479–3735 | Raises `MISSING_VOICE_STUDIO_REFERENCE` (400) if 0 voices in `voice_swap` mode; raises `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (400, details: `{clip_index, voice_ids, recommended_actions}`) if `>= 2` distinct speaking voices (EC-05). Returns normalized `{voice_id, master_ref_gcs_path, character_ref, subject_slot, speaker_tag, language, ref_text, pitch_shift_semitones, rvc_model_gcs_path}`. |
| `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=...)` | L3738–3806 | Returns list of `{section, term, matched}` violations (exempts `<d>...</d>` and operator-authored terms). |
| `compute_clip_compile_fingerprint(clip)` | L3809–3906 | 64-char SHA-256 over `{situation, dialogue_mode, voice_mode, voice_swap, dialogue_track[lines], voice_references, references, num_frames, chain_from_previous, style_signature}`. Excludes `prompt`, `seed`, `room_acoustics_preset`, `assembled_*`, `audio_gcs_path`, `gain_db`, `needs_recompile`. |
| `mark_clip_needs_recompile(clip, *, reason="clip_inputs_modified")` | L3909–3918 | Deep-copies clip setting `needs_recompile=True`, `recompile_reason=reason` without touching `prompt`. |
| `apply_clip_post_compile_edit(clip, patch, *, reason="")` | L3936–4019 | Raises `REGEX_PROMPT_SURGERY_FORBIDDEN` if `"prompt" in patch`; updates allowed structured keys, resolves `room_acoustics_preset`, flips `needs_recompile=True` with deterministic reason (`voice_mode_changed`, `spoken_wording_edited`, `dialogue_timing_modified`, `voice_binding_changed`, `clip_duration_changed`, `references_modified`, `dialogue_mode_changed`) when fingerprint changes. |
| `evaluate_clip_recompile_status(clip)` | L4022–4039 | Returns `{needs_recompile, reason, compiled_input_hash, current_input_hash, hash_drifted}`. |
| `resolve_effective_render_profile_for_style(requested_profile=None, *, visual_style=None, steps=None, channel_id=..., env=None, strict=True, has_precision_override=False, has_talking_clips=False)` | L7496–7622 | Keeps `turbo_8step` default everywhere; attaches `precision_override_turbo_advisory=True` & `precision_override_advisory_message` when `turbo_8step` + `has_precision_override=True` (EC-08); disables Realism LoRA on stylized or talking clips; never overrides explicit `base_20step`/`base_30step` back to `realism_30step` or `turbo_8step` (EC-07). |
| `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` | L13580–13724 | Calls `verify_voice_studio_reference_on_gcs` on every `voice_swap` clip and every `dialogue_track` line `voice_id` (EC-06 fail-fast `MISSING_VOICE_STUDIO_REFERENCE`). |
| `ChannelGCSStore.publish_episode_manifest(channel_id, manifest, *, gcs_output_prefix=None)` | L13726–13795 | Enforces `validate_episode_manifest(..., reject_stale_clips=True)` (`CLIP_NEEDS_RECOMPILE`), auto-assembles Precision Override dialogue tracks, verifies GCS assets & Voice Studio refs (`MISSING_VOICE_STUDIO_REFERENCE`), writes `episode.json`. |

### 3.3 `platodoom/episode_compiler.py`
| Function | Location | Relevant FS-046 Part 1 Parameters & Outputs |
|---|---|---|
| `compile_single_custom_clip(...)` | L5795–6438 | Accepts `voice_mode=None`, `voice_swap=None`, `room_acoustics_preset="auto"`, `ref_image_max_edge_px=None`, `dialogue_track=None`. Returns `{ok, clip, visual_style, render_profile, ref_image_size, ref_image_max_edge_px, ...}` where `clip` includes `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, `needs_recompile=False`, `recompile_reason=""`, `compiled_input_hash`. |
| `compile_episode_prompts(request, ...)` | L4503–4745 | Accepts `clip_voice_modes`, `clip_voice_swaps`, `clip_room_acoustics_presets`, `ref_image_max_edge_px`; resolves `has_precision_override` & `has_talking_clips`. |
| `reroll_single_clip(request, ...)` | L4748–5600 | Accepts `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track`, `instruction`, `prompt`; automatically relaxes dirty outgoing `needs_recompile=True` target clip during pre-validation; returns refreshed clip with `needs_recompile=False`, `recompile_reason=""`, fresh `compiled_input_hash`. |

### 3.4 `platodoom/dialogue_assembler.py` & `platodoom/voice_studio.py`
- `assemble_clip_dialogue_track(...)` (`dialogue_assembler.py` L1035–1470): Accepts `room_acoustics_preset: str = "auto"` and `scene_text: str = ""`; stamps `audio_vae_crop_input="false"`, `speech_spans`, `speech_token_spans`, `room_acoustics_preset`, `room_acoustics_resolved` onto GCS `guide_32k.wav` custom metadata and returns updated `dialogue_track`.
- `resolve_voice_master_ref_gcs_path(voice_id_or_path)` & `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path, *, rvc_model_gcs_path=None, clip_index=None)` (`voice_studio.py` L540–790): Fail-fast `MISSING_VOICE_STUDIO_REFERENCE` (HTTP 400) verifier.

---

## 4. Required Code Edits, Additions & Callers (FS-046 Part 2 Scope)

All application edits are strictly localized to **`platodoom/films.py`**, plus tests under **`tests/`**.

### 4.1 `platodoom/films.py` — Backend Python Routes (`FilmsLocalServer._build_handler_class`)
1. **`GET /api/channels/<cid>` (L29116–29202):**
   - Include `room_acoustics_presets` (`ROOM_ACOUSTICS_PRESET_SPECS` + `"auto"` metadata) and `valid_voice_modes` (`list(VALID_CLIP_VOICE_MODES)`) in both GCS-ready and non-GCS Ref2VA payloads so Studio JS reads canonical presets cleanly.
2. **`POST /api/channels/<cid>/profile` and `POST /api/channels/<cid>/settings` (L29374–29449):**
   - Replace stale `30` defaults at L29402 (`prefs.get("base_steps", DEFAULT_BASE_STEPS)`) and L29424 (`srp.get("steps", DEFAULT_BASE_STEPS)`).
3. **`POST /api/channels/<cid>/dialogue/assemble` (L29450–29566):**
   - Forward `room_acoustics_preset=str(body.get("room_acoustics_preset") or "auto")` and `scene_text=str(body.get("scene_text") or body.get("situation") or "")` to `assemble_clip_dialogue_track(...)` (L29500–29513).
4. **`POST /api/channels/<cid>/clips/compile` (L29567–29646):**
   - Import `resolve_clip_voice_mode` from `platodoom.channels`.
   - Resolve `req_voice_mode = resolve_clip_voice_mode(body.get("voice_mode"), visual_references=body.get("visual_references") or body.get("references") or [], voice_references=() if req_dt_locked else (body.get("voice_references") or []), dialogue_track=raw_dialogue_track, voice_swap=body.get("voice_swap"))`.
   - Set `eff_voice_refs = [] if (req_dt_locked or req_voice_mode == "voice_swap") else (body.get("voice_references") or [])` and `raw_req_dm = "dialogue_allowed" if (req_dt_locked or req_voice_mode == "voice_swap") else (...)`.
   - Forward `voice_mode=body.get("voice_mode")`, `voice_swap=body.get("voice_swap")`, `room_acoustics_preset=str(body.get("room_acoustics_preset") or "auto")`, `ref_image_max_edge_px=body.get("ref_image_max_edge_px")` to `compile_single_custom_clip(...)`.
   - Note: If GCS is ready and `req_voice_mode == "voice_swap"`, optionally verify the Voice Studio reference exists on GCS (or let publish/enqueue verify — verifying via `verify_voice_studio_reference_on_gcs` before publish/enqueue is already enforced in `publish_episode_manifest`, and pre-checking on compile when GCS is ready gives instant feedback on EC-06 too — ensure unit tests that compile without seeded voice WAVs are checked carefully before deciding whether compile vs publish performs GCS `head_object`!). Specifically: `test_fs046_part1` runs `compile_single_custom_clip` offline without GCS, while `publish_episode_manifest` runs `verify_voice_studio_reference_on_gcs` against GCS; therefore keep GCS `head_object` verification on **publish / colab-launch / batch-enqueue** (matching FS-046 EC-06: *"Fails fast locally before publish/enqueue AND at Colab preflight"*).
5. **`POST /api/channels/<cid>/reroll-clip` (L30004–30114):**
   - Sync `voice_mode`, `voice_swap`, `room_acoustics_preset`, and `situation` from `body` onto `target_clip_obj` when provided.
   - When `target_voice_mode == "voice_swap"`, clear `target_clip_obj["voice_references"] = []`, set `target_clip_obj["dialogue_mode"] = "dialogue_allowed"`, and skip auto-hydrating legacy `voices` from GCS at L30088.
6. **`POST /api/channels/<cid>/colab/launch` (L30349–30396):**
   - Fail fast with `CLIP_NEEDS_RECOMPILE` (HTTP 400) if an inline `episode`/`draft` manifest is supplied containing any clip where `evaluate_clip_recompile_status(c)["needs_recompile"]` is `True` (even when `publish_first=False`, guaranteeing zero stale-clip launch bypass).
7. **`POST /api/channels/<cid>/batch/enqueue` (L30420–30507) and `POST /api/batch/enqueue` (L30901–30993):**
   - Replace raw `resolve_render_profile(...)` at L30471–30493 and L30958–30980 with `resolve_effective_render_profile_for_style(...)` (passing `visual_style=ep_manifest.get("visual_style")`, `has_precision_override=...`, `has_talking_clips=...`) so talking episodes never have `r34l1sm` injected by `_align_manifest_for_target_profile` and `precision_override_turbo_advisory` is preserved cleanly.

### 4.2 `platodoom/films.py` — Studio HTML & CSS (`_render_studio_html`, L4308–9800)
1. **Per-Episode Render Profile Toggle (`#kcProfileGrid`, L6909–6923 & `#kcBaseStepsGroup`, L6990–6996):**
   - Update `#kcProfileGrid` primary two-card toggle to:
     - Card 1 (default `active`): `data-profile="turbo_8step"` — **`8-Step Turbo (Default)`** (`~45s/clip`)
     - Card 2: `data-profile="base_20step"` — **`20-Step Base (Max Detail)`** (`~5.5-6m/clip`)
   - Keep `#kcProfileGrid` and `#kcBaseStepsGroup` IDs intact (required by `test_fs034_studio_declutter_and_previews.py` L492–493); update `#kcBaseStepsGroup` default active button to `data-bsteps="20"` (`20 steps (Default)`).
   - Add a dedicated non-blocking **Precision Override 20-Step Base Advisory Banner** (e.g., `#kcPrecisionOverrideTurboAdvisory` inside `#kcVisualStyleBar` or Episode Studio hero) with plain-English copy recommending **20-Step Base (Max Detail)** for tight hard-locked lip-sync and a 1-click **`Switch to 20-Step Base`** button (`#kcSwitchToBaseFromPrecisionBtn`) (FS-046 §4 #4, EC-08, §7.1 #4).
   - Add CSS active border styling for `.profile-card.active[data-profile="base_20step"]` (around L4729).
2. **Decluttered Custom Clip Composer (`#kcCustomClipComposer`, L7230–7295):**
   - Keep visual picker tabs (`People`, `Assets`, `Sets`, `Styles`) primary; remove/hide the default `Voices` `<Audio 1..3>` picker tab (`data-cctab="voices"`) and `#ccVoiceCapPill` unless the operator explicitly expands the collapsed advanced legacy-timbre disclosure.
   - Add clean, compact controls in `#kcCustomClipComposer`:
     - **Multi-Speaker Voice-Swap Conflict Advisory Strip** (`#ccMultiSpeakerVoiceSwapWarn`) — hidden by default; shown immediately when `>= 2` distinct speaking swapped voices are bound in Voice-Swap mode, offering `1 shot = 1 beat` split guidance + 1-click **`Switch to Precision Override`** button (EC-05).
     - **Room Acoustics Preset Selector** (`#ccRoomAcousticsSelect`: `Auto / Subtle Room` [default `"auto"`], `Subtle Room`, `Hallway / Echo`, `Outdoor`, `Dry`) — shown when Voice Swap or Precision Override is active.
     - **Discreet Opt-In Precision Override Toggle** (`#ccPrecisionOverrideCheck` / `#ccPrecisionOverrideWrap`) — unchecked by default. When checked pre-compile, reveals the clean pre-compile Precision Override Dialogue Track builder (take picker, speaker binding, `Start(s)`, visual timeline fit bar, `Assemble & Preview`) BEFORE compiling the clip (FS-046 §5.1 #2).
     - **Collapsed Legacy Timbre Reference (`<Audio 1..3>`) Disclosure** (`#ccLegacyTimbreDisclosure`) — strictly collapsed by default and hidden whenever Voice Swap or Precision Override is active.
3. **CSS Additions (near L6150–6325):**
   - Styles for `.kc-needs-recompile-badge`, `.kc-recompile-bar`, `.kc-voice-swap-conflict-banner`, `.kc-precision-turbo-advisory`, `.kc-voice-mode-bar`, `.kc-room-acoustics-select`, `.kc-clip-situation-input` (for editable spoken wording / situation on compiled clip cards so operators can cleanly trigger `Needs Re-Compile` → `Re-Compile Clip`).

### 4.3 `platodoom/films.py` — Embedded JS Logic (`_render_studio_html`, L10300–26630)
1. **Render Profile Defaults & Sticky Per-Episode Switching:**
   - `KC_PROFILES` (L10312–10361): update `turbo_8step.name` / `shortLabel` (`"8-Step Turbo (Default)"`), `base_20step.name` / `shortLabel` (`"20-Step Base (Max Detail)"`).
   - `normalizeBaseStepsJS` (L10401): default to `20` (only `30` when explicitly `30`).
   - `normalizeKcProfileId` (L10973): default fallback to `"turbo_8step"` (NOT `"realism_30step"`).
   - `kcState` init (L11919, L11942): `profileId: "turbo_8step"`, `baseSteps: 20`.
   - `loadKnightcoreChannel` (L18054, L18096): fallback `baseSteps` → `20`, `profileId` → `"turbo_8step"`.
   - `syncVisualStyleAndAutoProfileUI` (L13232–13266): **REMOVE** the photorealistic override that flipped `base_20step`/`base_30step` back to `realism_30step` (L13250–13252)! Preserve operator choice of `turbo_8step` OR `base_20step` across both photorealistic and stylized channels (EC-07).
   - `applyKcProfileUI` (L13268–13326): highlight active card cleanly (`turbo_8step` vs `base_20step`), evaluate Precision Override + Turbo advisory across composer & draft clips (`updatePrecisionOverrideTurboAdvisoryJS()`), and keep `syncDraftPromptsForProfile` strictly stripping `r34l1sm` on `turbo_8step`, `base_20step`, `base_30step`, and all talking clips (`voice_swap`, `precision_override`, `dialogue_allowed`).
   - `#kcProfileGrid .profile-card` click handler (L19081–19109): persist `turbo_8step` or `base_20step` cleanly to `POST /api/channels/<cid>/settings` and update `kcState.draft.render_profile` immediately without dropping `base_20step`!
2. **Character Reference Default `fully_preserved` + Appearance-Neutral JS Mirrors (§2.2, EC-01, EC-02):**
   - `resolveEffectiveVisualRetentionJS` (L10692–10735):
     - Match `platodoom/visual_styles.py` L883–944: `kind === "person"` auto-resolves to `"fully_preserved"` on BOTH photorealistic AND stylized channels (`else if (kind === "person") autoMarker = "fully_preserved";` BEFORE `else if (isStylized)`!).
     - Match `platodoom/visual_styles.py` L918: guard `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` with `kind !== "person"` so character references locked to `fully_preserved` under stylized channels do NOT trigger false physics conflict warnings.
   - `buildDefaultRetentionExplanationJS` (L10737–10803):
     - Replace all fabricated human anatomy terms (*"the person"*, *"hair"*, *"hairstyle"*, *"skin"*, *"clothing"*, *"outfit"*, *"wardrobe"*) with Part 1's strictly appearance-neutral strings from `platodoom/visual_styles.py` L993–1040.
   - `recompactClipReferencesAndPrompt` (L16141):
     - Replace `<Subject ${subjSlot}> is the person in <Picture ${picSlot}>.` with `<Subject ${subjSlot}> is the character in <Picture ${picSlot}>.`.
   - Manual per-character retention lock selector (`createRetentionModeSelectJS`, L10841) remains right on every attached character chip (both composer & clip card), defaulting to `Auto · Full` (`fully_preserved`) and allowing manual downgrade to `Partial (partially_preserved)`, `Transfer (attribute_transfer)`, or `Weak (weak_reference)` (EC-02).
3. **Single Visible Character-Chip `Voice:` Control & Multi-Speaker Voice-Swap Guard (§3.1 #2, §5.1, EC-05):**
   - Add JS helpers mirroring Part 1:
     - `VALID_ROOM_ACOUSTICS_PRESETS_JS = ["auto", "subtle_room", "hallway", "outdoor", "dry"]`
     - `resolveClipVoiceModeJS(clipOrCc)`: mirrors `resolve_clip_voice_mode` (`precision_override` → `voice_swap` → `legacy_timbre` → `native`).
     - `analyzeClipVoiceSwapJS(visualRefs, voiceMode)`: collects distinct active Voice Studio `voice_id`s on speaking `person` refs; returns `{ activeCount, distinctVoiceIds, conflict: activeCount >= 2 && voiceMode === "voice_swap", primaryBinding }`.
     - `computeClipCompileFingerprintJS(clip)` / `markClipNeedsRecompileJS(clip, reason)` / `hasAnyStaleClipInDraftJS()`: deterministic `Needs Re-Compile` state machine (zero mutation of `clip.prompt`).
   - Update `createInlineCharVoiceBadgeJS(personRef, opts = {})` (L11472):
     - Dropdown label `Voice:`, default option `"None / Native"` (value `""`), listing all Voice Studio voices (without blocking `>15s` voices — Voice Swap uses `master_ref.wav` directly!).
     - Accepts `opts.onSelect(nextVoiceId, prevVoiceId)` so:
       - In **Custom Clip Composer**: sets `personRef.voice_id = nextVoiceId || null`, updates `default_character_ref` in `voice_meta.json` (when `opts.persistDefault !== false`), updates composer `voice_mode` (`voice_swap` when `>= 1` character voice assigned and Precision Override is OFF), and re-evaluates multi-speaker conflict immediately.
       - On **Compiled Clip Card**: updates `personRef.voice_id = nextVoiceId || null` and `clip.voice_swap` / `clip.voice_mode` cleanly, persists optional default, and calls `markClipNeedsRecompileJS(clip, "voice_binding_changed")` (ZERO regex prompt surgery!).
   - Update `renderCustomClipComposer` (L12434–12915):
     - Clicking a `People` chip (L12817–12868) pre-fills `vr.voice_id = linkedVoice.voice_id` (if character has a linked default Voice Studio voice) on the visual ref itself — **NEVER** auto-attaches to legacy `cc.voiceRefs` (`<Audio 1..3>`) and removes the legacy auto-attach EC-16 noise!
     - Evaluates `analyzeClipVoiceSwapJS(cc.visualRefs, effVoiceMode)`: if `conflict === true`, shows `#ccMultiSpeakerVoiceSwapWarn` with `1 shot = 1 beat` split guidance + 1-click **`Switch to Precision Override`** button and disables `#ccCompileAddBtn` until resolved!
     - Shows `#ccRoomAcousticsSelect` when `effVoiceMode` is `voice_swap` or `precision_override`.
     - Shows pre-compile Precision Override take picker / `Start(s)` / timeline bar ONLY when `#ccPrecisionOverrideCheck` is checked ON!
     - Hides legacy `Voices` `<Audio 1..3>` controls behind a collapsed advanced toggle, completely hidden when Voice Swap or Precision Override is active.
   - Update `compileAndAddCustomClip` (L13070–13230):
     - Sends `voice_mode`, `voice_swap` (when `voice_mode === "voice_swap"`), `dialogue_track` (when `voice_mode === "precision_override"`), `voice_references` (ONLY when `voice_mode === "legacy_timbre"`), `room_acoustics_preset`, `ref_image_max_edge_px: 1536`.
     - Resets `cc.voiceMode`, `cc.precisionOverride`, `cc.dialogueTrack`, `cc.roomAcousticsPreset`, `cc.legacyTimbreOpen` cleanly after adding clip.
4. **Decluttered Clip Card, Zero Regex Prompt Surgery & `Needs Re-Compile` Flow (§5.1, §5.2, EC-11, §7.1 #2 & #4):**
   - **PERMANENTLY DELETE:**
     - `function syncClipPromptToDialogueTrackJS(clip)` (L11636–11745) and every call site (9 sites).
     - `data-action="sync-dialogue-prompt"` button (`"Sync Prompt to Dialogue"`, L17039–17045).
   - **Update `attachTakeToClipDialogueTrackJS` (L11747–11800) & `confirmVocSendToClip` (L25270–25291):**
     - Sets `clip.voice_mode = "precision_override"`, `clip.voice_swap = null`, `clip.voice_references = []`, appends line to `clip.dialogue_track`, calls `invalidateDialogueTrackAssemblyJS(clip)`, and (if `clip` is already compiled) calls `markClipNeedsRecompileJS(clip, "voice_mode_changed")` or `"dialogue_timing_modified"` — ZERO mutation of `clip.prompt`!
   - **Update `renderClipDialogueTrackEditorJS` (L16389–17095) & `renderKcDraft` (L17200–17924):**
     - On default **Voice Swap** or **Native** clips:
       - Do **NOT** render the stacked `Dialogue Track (Voice Studio)` box, `Start(s)` inputs, or `Assemble & Preview` button!
       - Render ONLY:
         1. Attached visual reference chips (with single inline `Voice:` selector + manual retention lock on character chips).
         2. Compact voice-mode & acoustics bar showing: mode badge (`Voice Swap · Auto Timing` or `Native Audio`), optional `Room Acoustics` `<select>` (`auto`, `subtle_room`, `hallway`, `outdoor`, `dry`) when Voice Swap is active, and a discreet opt-in **`Precision Override (Exact Pre-Recorded Audio)`** toggle (`data-action="toggle-precision-override"`, `data-clip-index="<N>"`).
         3. Multi-Speaker Voice-Swap Conflict banner (EC-05) if `>= 2` distinct swapped voices are active on the card in `voice_swap` mode, with 1-click **`Switch to Precision Override`**.
         4. Collapsed `Legacy Timbre Reference (Advanced)` `<details data-legacy-timbre-disclosure="<N>">` ONLY when `voice_mode` is `"native"` or `"legacy_timbre"` (NEVER shown alongside `voice_swap` or `precision_override` — satisfying both FS-046 §5.1 #2 and FS-044 EC-15/EC-16!).
     - When **`Precision Override`** is toggled ON (`clip.voice_mode === "precision_override"`):
       - Reveals the Precision Override Dialogue Track editor (`data-clip-dialogue-editor="<N>"`) with speaker/take picker, `Start(s)` inputs, visual timeline fit bar + 1-click resize, `Assemble & Preview`, and Room Acoustics preset (with ZERO `sync-dialogue-prompt` button!).
       - Any edit to lines (add/remove/reorder/spoken_text/language/start_offset_sec) calls `invalidateDialogueTrackAssemblyJS(clip)` + `markClipNeedsRecompileJS(clip, ...)` (zero regex prompt patching!).
       - Clicking `Assemble & Preview` updates assembled GCS paths & audio player ONLY (does NOT mutate `clip.prompt` and does NOT falsely dirty a clean compiled clip!).
       - Shows non-blocking 20-Step Base advisory when `kcState.profileId === "turbo_8step"` (EC-08).
     - **Editable Clip Situation / Spoken Wording + `Needs Re-Compile` State Machine on Clip Card:**
       - Expose a compact editable **Clip Scene & Spoken Wording** input (`data-clip-situation-input="<N>"`) bound to `clip.situation` (when present or added). Editing it calls `markClipNeedsRecompileJS(clip, "spoken_wording_edited")` WITHOUT mutating `clip.prompt`.
       - When `clip.needs_recompile` is true:
         - Render prominent **`Needs Re-Compile`** badge (`data-needs-recompile-badge="<N>"`) with reason text.
         - Render prominent **`Re-Compile Clip`** button (`data-action="recompile-clip"`, `data-clip-index="<N>"`) wired to `recompileKcClip(clipIndex, btnEl)`:
           - For Custom Clip Builder clips (`draft.episode_mode === "custom_clip_builder"` or `clip.situation`), posts to `POST /api/channels/<cid>/clips/compile` with the clip's updated `situation`, `visual_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `voice_references`, `room_acoustics_preset`, `num_frames`, `chain_from_previous`, `previous_clip`, `continuation`, `seed`, `verbatim: !kcState.level2Enabled || Boolean(clip._verbatim)`, `clip_index`, `render_profile`, `visual_style` — cleanly regenerating the full 6-section prompt and resetting `needs_recompile = false` + fresh `compiled_input_hash`!
           - For Montage clips, posts to `POST /api/channels/<cid>/reroll-clip` with `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track`, `instruction` (if wording changed) — cleanly regenerating the full 6-section prompt and clearing `needs_recompile`!
     - **Approve Bar Guard (`updateKcApproveBar`, L13389, plus publish / launch / enqueue click handlers):**
       - When ANY clip has `needs_recompile === true` or a multi-speaker Voice-Swap conflict, show a clear status notice in the approve bar and disable `#kcPublishBtn`, `#kcPublishQueueBtn`, `#kcOpenColabTabBtn`, `#kcAutorunColabBtn` until stale clips are re-compiled / conflicts resolved (backed by server-side HTTP 400 `CLIP_NEEDS_RECOMPILE` / `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` / `MISSING_VOICE_STUDIO_REFERENCE`).
   - **Update `checkRef2vaTechnicalGuards` (L15460–15900):**
     - Ensure `voice_swap` clips guard against `<Audio N>` tokens and `r34l1sm`, and surface `Needs Re-Compile` / `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` guard chips clearly.

---

## 5. Downstream Consumers, Callers & Test Impact Matrix

### 5.1 Proven Verification Patterns to Reuse (`tests/`)
- **`tests/test_fs043_part3_studio_dialogue_bridge_ui.py`** & **`tests/test_fs042_part2_custom_clip_builder_ui.py`** & **`tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py`**:
  - **Static V8 syntax & DOM check:** Extract single `<script>` from `_render_studio_html("tok", 8765)` and run `node --check <tmp.js>`.
  - **Node-vs-Python JS mirror parity:** Extract JS constants/functions via regex and execute in `node -e` comparing outputs against Python Part 1 SSOT functions (`resolve_effective_visual_retention`, `resolve_clip_voice_mode`, `resolve_room_acoustics_preset`, `validate_clip_voice_swap`).
  - **Loopback HTTP API + Fake GCS:** Local HTTP fake GCS server (`_FS043GCSState` + `_start_gcs_server` + `FilmsLocalServer(env=..., gcs_store=...)`) using real `urllib` cookie-jar + CSRF headers and real `ffmpeg`/`ffprobe` WAV assembly.
  - **Live Headless Playwright Chromium E2E:** `sync_playwright()` (`_launch_playwright_chromium(pw)`), navigating to `server.build_launch_url(workspace="channels")`, asserting zero `console` errors and zero `pageerror` exceptions.

### 5.2 Existing Test Suites Requiring Compatibility Preservation vs. Explicit FS-046 Alignment
| Test File | Assertions Impacted by FS-046 Part 2 | Required Handling |
|---|---|---|
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | Single `<script>`, `node --check`, zero stale 24-clip tokens, CSS containment, Node-vs-Python math & guard parity, Playwright Custom Clip Builder. | Keep 100% passing (update Node harness stub only if `checkRef2vaTechnicalGuards` adds new helper deps). |
| `tests/test_fs034_studio_declutter_and_previews.py` | Checks retained IDs (`kcProfileGrid`, `kcBaseStepsGroup`, `ccDialogueCheck`, `kcOpenColabTabBtn`, `kcAutorunColabBtn`, etc.). | Keep all required DOM IDs intact; stays 100% passing. |
| `tests/test_fs030_visual_retention_controls.py` | Checks `ret-mode-select`, `updateClipRetentionLineInPlaceJS`, `recompactClipReferencesAndPrompt`, `retention-advisory-strip`, `retention-reroll-hint`, `node --check`, no retention select in `renderKcVoices`. | Keep all symbols/classes intact; stays 100% passing. |
| `tests/test_fs038_part1_compiler_and_studio.py` | L1044–1053 (Python) & L1157/L1255 (JS Node parity) test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using `kind="person"`. Part 1 (`visual_styles.py` L918) restricted that advisory to `kind != "person"` (EC-01/§2.2). | Verify/align test fixture to `kind="set"` for `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` while verifying `kind="person"` defaults to `fully_preserved` with `advisory_code=None` (matching Part 1 SSOT). |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | L1751–1760 tests legacy >15s auto-attach notice; L1776 clicks `details[data-clip-dialogue-editor="1"]` without opting into Precision Override; L1838–1880 tests deleted `button[data-action="sync-dialogue-prompt"]`; L1883 publishes without clicking `Re-Compile Clip`. | Update Playwright E2E flow to match FS-046 superseding contract: opt into Precision Override first, verify zero `sync-dialogue-prompt` regex patching, click `Re-Compile Clip` before publishing. |
| `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` | L839 checks `"Legacy Timbre Reference (Advanced)"`; L1392–1422 opens `details[data-clip-dialogue-editor="1"]` directly and publishes without re-compiling. | Keep collapsed `"Legacy Timbre Reference (Advanced)"` on unlocked Native clips; update L1392–1422 to toggle Precision Override ON and click `Re-Compile Clip` before publish & enqueue. |
| **NEW** `tests/test_fs046_part2_studio_voice_swap_ui.py` | Full Part 2 verification (§7.1 #2 & #4): `node --check`, zero `syncClipPromptToDialogueTrackJS` / `sync-dialogue-prompt`, JS-vs-Python parity for `fully_preserved` character default & neutral explanations & `voice_mode` & `room_acoustics_preset`, HTTP API tests (`clips/compile`, `reroll-clip`, `dialogue/assemble`, `episodes/publish`, `colab/launch`, `batch/enqueue` enforcing EC-05 `MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, EC-06 `MISSING_VOICE_STUDIO_REFERENCE`, EC-11 `CLIP_NEEDS_RECOMPILE`, EC-08 advisory), and Live Headless Playwright Chromium E2E covering default single `Voice:` control, hidden `Dialogue Track` & legacy `<Audio>` bars, manual `fully_preserved <-> partially_preserved` lock, multi-speaker EC-05 warning + 1-click Precision Override switch, opt-in Precision Override + 20-step Base EC-08 advisory, `Needs Re-Compile` -> `Re-Compile Clip` flow, Room Acoustics preset selection, and per-episode `8-Step Turbo <-> 20-Step Base` persistence with zero console/page errors. | Author as dedicated Part 2 verification suite. |

