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
