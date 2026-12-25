# Functional Specification 036: 15-Second Native MiniMax-H3 Clips, Per-Image Keyframe Bridging & Seamless Latent-Tail Clip Chaining

**Document ID:** `functional_specification_036`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio `{Custom Clip Builder}`, Ref2VA Prompt Compilers & Manifest Validators, `{Public TikTok-Style Website}` `+ Create` & SSH Server Mac Web API, `{GCS Single Source of Truth}` Episode/Checkpoint Storage, `{Direct Studio Notebook}`, and `{FIFO Batch Notebook}`)  
**Builds On:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture, Visual Styles & Base Zero-LoRA Routing)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_033.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_033.md) (Clean `Creator`, `Title`, `Description` Metadata)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Studio UI Utility-Only Layout)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (Platodoom Social `+ Create` Full Films Control Parity, Personal Gemini API & On-Demand Colab Rendering)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Authoritative Primary Sources:**
- `MiniMaxAI/MiniMax-H3` (Official Hugging Face Repository):
  - `README.md` (Output duration `4–15 seconds` at `24 FPS`, `32 kHz` stereo audio at `40 Hz` latent rate, `768p` short edge, Ref2VA caps `<= 9` images / `<= 3` videos / `<= 3` audios / `<= 12` combined)
  - `Ref2VA/video_vae/config.json` (`vae_clip_length: 17`, `vae_token_drop: 3`)
  - `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (§1–§7: 6-section `Ref2VA` schema, standalone `<Picture N>`, `<Video N>`, `[keyframe completion]`, `[video continuation]`, `[Shot N] At MM:SS.mmm`, anchor phrasing)
  - `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` (§4.2 shots/cuts, §4.4 dialogue/continuity markers)
  - `MiniMax-AI/MiniMax-H3` (`skills/h3-prompt-writing/SKILL.md`: strict timeline-to-duration matching across `4–15s`)
- `Comfy-Org/ComfyUI` & `Comfy-Org/MiniMax-H3` (Official Open-Weights ComfyUI Integration):
  - `comfy_extras/nodes_minimax_h3.py` (`17k + 5` grid, `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, trained range `124–362` frames)
  - `comfy/model_base.py` (`MiniMaxH3._window_payload` verifying native keyframe/AV-tail + reference preservation under `MiniMaxH3ContextWindows`)
  - `docs.comfy.org/tutorials/video/minimax/minimax-h3` & `workflow_templates/templates/video_minimax_h3_r2v.json` / `video_minimax_h3_multiframe_reference.json` (official checkpoint precision tiers `pruned_w6a8` / `pruned_int8_convrot` / `pruned_fp8_scaled` / `pruned_bf16` and built-in `MiniMaxH3ContextWindows` for limited VRAM)
- `ttulttul/ComfyUI-Minimax-H3-Continuation` (Validated Native Latent-Tail Continuation Nodes built directly on ComfyUI's arbitrary-frame H3 AV guide API: `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `docs/LEARNINGS.md`)

---

## 1. Non-Negotiable Mandate, Scope Boundaries & Preserved Invariants

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements:** This specification exhaustively defines desired `{functionality}`, external model/node contracts, data/manifest schemas, state transitions, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper signatures, regex implementations, and mechanical diffs.
> 2. **Zero Wheel-Reinvention Mandate:** Rendering on Colab MUST reuse official, maintained ComfyUI & community building blocks directly — specifically ComfyUI's built-in `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, and `MiniMaxH3ContextWindows` nodes, Comfy-Org's official pruned precision checkpoints (`pruned_bf16`, `pruned_int8_convrot`/`pruned_fp8_scaled`, `pruned_w6a8`), and the existing `ComfyUI-Minimax-H3-Continuation` node package (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`). Zero custom diffusion math, zero model monkey-patching, zero custom `> 60s` latent-flush/tail-slicing workarounds, zero custom mid-chain latent serialization/reload plumbing, and zero `vLLM`/`llama.cpp` runtime replacement.
> 3. **Hard Temporal Envelopes:**
>    - **Single-Pass Trained Ceiling (`<= 362f` / `15.08s`):** MiniMax-H3's trained temporal ceiling is **362 frames (`15.08s` at `24 FPS`)** on its native `17k + 5` grid. Every single generation pass — **including the total sampled window of a chained continuation clip (`overlap_frames + extension_frames`)** — MUST strictly satisfy `<= 362` frames.
>    - **Continuous Chain-Run Ceiling (`<= 1,440f` / `60.0s`):** Any single continuous chain run (consecutive clips linked with `chain_from_previous = true`) MUST strictly satisfy `<= 1,440` cumulative visible frames (`<= 60.0s` at `24 FPS`) so ComfyUI decodes the entire chain run natively in one pass inside Colab host RAM with zero custom splitting logic. Longer episodes (up to `24` clips) simply place a normal unchained cut (`chain_from_previous = false`) between chain runs.
>    - Any request breaching either ceiling MUST fail fast with an actionable HTTP `400` validation error.
> 4. **Fail Fast, Never Mask Failures:** Exceeding the `362f` clip ceiling or `1,440f` chain-run ceiling, out-of-range cut timestamps, conflicting `Chain ON + Start Frame` configurations, or insufficient GPU VRAM (`< 21 GiB`) MUST fail loudly or recover deterministically per §6–§7 — NEVER silently degrade a chained clip into an unchained cut, silently drop a pinned keyframe, or silently clamp an invalid duration without explicit contract compliance.

### 1.1 Exact Feature Surface Matrix

| Surface | `5s / 10s / 15s` Presets | Per-Image Bridging Roles (`Reference` / `Start` / `Middle` / `End`) | Clip Chaining (`Chain from previous clip` ON/OFF) |
|---|---|---|---|
| **Local `platodoom films` → `{Custom Clip Builder}` (`1–24` clips)** | **YES** (`5s`, `10s`, `15s`) | **YES** (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) | **YES** (Clips `2..24`, default **OFF**, native 22-frame AV overlap, max **`<= 60s` / `<= 1,440f`** per continuous chain run) |
| **Local `platodoom films` → `Seed Bank Montage`** | **UNTOUCHED** (preserved as-is) | **UNTOUCHED** (preserved as-is) | **UNTOUCHED** (preserved as-is) |
| **`{Public TikTok-Style Website}` → `+ Create` (Single Native Clip)** | **YES** (`5s`, `10s`, `15s`) | **YES** (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) | **NO** (single native clip up to `15s` only — protects shared Colab queue) |
| **Character Swap Mode (Local Studio & Public Website)** | **UNTOUCHED** (existing `<= 15.0s` source-video swap cap preserved) | **UNTOUCHED** | **UNTOUCHED** |

### 1.2 Explicit Non-Goals & Preserved Subsystems
- **Out of Scope:** Modifying `Seed Bank Montage` UI/prompting/clip generation; adding multi-clip chaining to `{Public TikTok-Style Website}` `+ Create`; supporting single unbroken chains longer than `60s` (`1,440` frames) or building custom latent-flush/tail-slicing workarounds; adding mid-chain raw AV latent `.safetensors` serialization/reload plumbing between ComfyUI runs; adding an automatic Gemini "Generate Matching Bridge Image" button inside the clip composer; adding nagging stale-chain warning badges or forced cascade re-rolls when editing Clip #1; switching inference engines away from ComfyUI; downloading a separate 40 GB `FL2VA` base checkpoint (all features execute natively on the existing `Ref2VA` checkpoint).
- **Backward Compatibility Preserved (Zero Regression):**
  - Existing published `episode.json` manifests (including legacy `56`/`73`/`90`/`107`/`124` frame counts from `Seed Bank Montage` or prior runs, and clips lacking chaining or image-role fields) MUST continue to validate, load, render, and stitch without breaking.
  - Existing FS-028 visual styles / Base Zero-LoRA routing / `Styles` references, FS-030 per-image retention mode controls, FS-031 per-clip dialogue controls, FS-033 metadata (`Creator`, `Title`, `Description`), FS-034 decluttered Studio UI, FS-035 `+ Create` parity + on-demand Server Mac Colab orchestration, `{Web Delivery Packaging}`, and all three compiler backends (`agy-local`, warm `qwen3.8-27b`, `gemini`) MUST remain fully intact.

---

## 2. Authoritative MiniMax-H3 Temporal Grid, Prompt Syntax & Continuation Contracts

### 2.1 Native `17k + 5` Temporal Grid & Exact Preset Table
MiniMax-H3's Visual VAE (`vae_clip_length = 17`, `vae_token_drop = 3`, `FRAME_PER_TOKEN = (1, 4, 4, 4, 4)`) and 40 Hz stereo Audio VAE mandate exact temporal alignment at `24 FPS`:

$$\text{frames}(k) = 17k + 5, \qquad T_{\text{video\_latent}}(k) = 5k + 2, \qquad T_{\text{audio\_latent}}(\text{frames}) = \text{round}\!\left(\frac{\text{frames}}{24} \times 40\right)$$

#### Canonical User-Facing Clip Length Presets (`{Custom Clip Builder}` & Public `+ Create`)

| Preset Label | Unchained Sampled Frames | Unchained Visible Duration (`@24fps`) | Video Latents (`T`) | Audio Latents (`T_40`) | Chained (`overlap = 22f`) Extension Frames (`17m`) | Chained Total Sampled Window (`22 + ext`) | Chained Net Added Visible Duration |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`5s`** *(default)* | **`124f`** (`k=7`) | `5.17s` (display `5.0s`) | `37` | `207` | **`119f`** (`17×7`) | **`141f`** (`5.88s`) | `4.96s` |
| **`10s`** | **`243f`** (`k=14`) | `10.12s` (display `10.0s`) | `72` | `405` | **`238f`** (`17×14`) | **`260f`** (`10.83s`) | `9.92s` |
| **`15s`** *(hard max)* | **`362f`** (`k=21`) | `15.08s` (display `15.0s`) | `107` | `603` | **`340f`** (`17×20`) | **`362f`** (`15.08s`) | `14.17s` |

**Critical Mathematical Invariant (Trained Ceiling Protection on Chained 15s Clips):**
- Because `MiniMaxH3GuidedContinuationWindow` allocates a fresh sampled window of `window_length = overlap_frames + extension_frames` (where `overlap_frames = 22` and `extension_frames` MUST be a multiple of `17`), requesting `extension_frames = 357` (`17×21`) on a chained 15s clip would produce `window_length = 22 + 357 = 379f` (`15.79s`), **breaching MiniMax-H3's `362f` trained ceiling**.
- Therefore, for a chained `15s` clip, the continuation extension MUST be **`340f` (`17×20`, `14.17s` net visible)** so the total sampled window is **`22 + 340 = 362f` (`15.08s`) — strictly within the trained ceiling**.
- Any unchained `num_frames > 362` OR any chained `window_length > 362` MUST be hard-rejected as an explicit `{errors}` violation (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
- **Legacy Compatibility Note:** Internal manifest validation MUST continue accepting legacy Seed Bank Montage frame counts `(56, 73, 90, 107)` alongside the canonical preset set `(124, 243, 362)` so untouched Seed Bank Montage episodes and historical GCS manifests continue functioning identically. `{Custom Clip Builder}` and `{Public TikTok-Style Website}` `+ Create` expose ONLY the three clean presets: **`5s` (`124f`)**, **`10s` (`243f`)**, and **`15s` (`362f`)**.

### 2.2 Verbatim Official MiniMax-H3 `Ref2VA` Prompt Rules & Canonical Templates (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`)
All prompt compilers (local headless `agy`, warm `qwen3.8-27b`, personal Gemini API for `+ Create`, and Verbatim wrapper) and technical prompt validators MUST conform strictly to the following official `MiniMaxAI/MiniMax-H3` `Ref2VA` grammar (`docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §1–§7):

1. **Six Canonical Lowercase Sections in Strict Order:**
   `subject_definitions:` → `summary:` → `retention_analysis:` → `detailed_description:` → `overall_soundscape:` → `non_diegetic_music:`.
2. **Independent Label Semantics & Numbering in `subject_definitions:` (Official §2.1–§2.5):**
   - **`<Picture 1..K>` (Strict 1-Based Attachment Order):** Every attached visual image (whether `reference` or pinned keyframe) receives its exact 1-based `<Picture k>` ordinal matching `MiniMaxH3ReferenceToVideo`'s `ref_images` connection order so the Qwen3-VL text encoder sees every referenced picture. Total visual slots MUST obey `1 <= K <= 9`, voice slots `0 <= M <= 3` (`total <= 15.0s`), and combined `K + M <= 12`.
   - **`<Subject 1..S>` (Independent Sequential Subject Numbering for `role = "reference"` ONLY):** Normal visual references (characters, animals, props, weapons, vehicles, sets, styles) receive **sequential `<Subject 1>`, `<Subject 2>`, ..., `<Subject S>`** labels citing their source `<Picture k>` (e.g., `<Subject 1> is the armored knight in <Picture 2>, ...`). `<Subject s>` is numbered independently of `<Picture k>` — its number does **NOT** need to equal `k` when pinned keyframes precede or interleave with references. Normal references MUST NOT create a separate standalone `<Picture k>` line.
   - **Standalone `<Picture k>` Entries (Pinned Keyframes `role` in `{"start_frame", "middle_frame", "end_frame"}` ONLY):** Each pinned keyframe creates a **standalone `<Picture k>` line** stating its exact timeline role (e.g., `<Picture 1> is the first frame of [Shot 1], showing ...`, `<Picture 3> is the keyframe of [Shot 1], showing ...`, or `<Picture 4> is the last frame of [Shot N], showing ...`) and MUST NOT be wrapped in an artificial `<Subject>` label.
   - **Voice Reference (`<Audio 1..M>`):** Unchanged from FS-031 (`<Audio j> is the voice-timbre reference for <Subject s> (Sx)...`), citing the bound speaker's sequential `<Subject s>` label and global `(Sx)` speaker ID.
   - **Exact Bijection Contract for Validators:** Every `<Picture 1..K>` attached to the clip MUST be bound once: every `reference` slot `k` MUST be cited inside its corresponding `<Subject s>` definition, and every pinned keyframe slot `k` MUST appear as a standalone `<Picture k>` entry. Zero unreferenced ghost slots and zero out-of-range `<Picture>`, `<Subject>`, or `<Audio>` indices are permitted.
3. **Dynamic Task-Type Prefix in `summary:` (Official §3):**
   - Constructed deterministically with ` + ` separators and zero duplicate tags based on the clip's active capabilities:
     - Include `video continuation` whenever `chain_from_previous` is `true` (Clip `i >= 2`).
     - Include `keyframe completion` whenever `>= 1` visual reference has role `start_frame`, `middle_frame`, or `end_frame`.
     - Include `reference generation` whenever `>= 1` visual reference has role `reference` (or if neither continuation nor keyframe completion is active).
     - Include `audio reference` whenever `>= 1` voice reference (`<Audio 1..M>`) is attached.
   - Examples:
     - Unchained standard clip with only `reference` images: `[reference generation]` (100% backward-compatible).
     - Single clip bridging Start Frame → End Frame with character ref: `[reference generation + keyframe completion]`.
     - Chained Clip 2 continuing from Clip 1 into Scene Y End Frame with character ref + voice: `[video continuation + reference generation + keyframe completion + audio reference]`.
4. **Retention Analysis Entries (`retention_analysis:`, Official §4.1–§4.2):**
   - One line per defined label, strictly preserving the exact labels established in `subject_definitions:`:
     - For every defined normal reference `<Subject s>` (`1 <= s <= S`): `<Subject s> (appears in [Shot ...]): <official_visual_marker> - <explanation>` (preserving FS-030 manual/auto retention markers: `fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`).
     - For every standalone pinned keyframe `<Picture k>`: `<Picture k> ([Shot ...] first frame | keyframe | last frame): <official_visual_marker> - <explanation>` (defaults to `fully_preserved` unless overridden via FS-030 manual retention control).
     - For every `<Audio j>` (`1 <= j <= M`): `<Audio j>: reference - <explanation>` (unchanged).
   - Zero `(Sx)` speaker IDs permitted anywhere in `retention_analysis:`.
5. **Detailed Description (`detailed_description:`, Official §5.1–§5.4):**
   - Begins with 1–2 positive plain-English visual-style opening sentences **before** `[Shot 1]`.
   - `[Shot 1]` has **NO timestamp**.
   - **Multi-Shot Timed Cuts (Allowed on `10s` / `15s` — and `5s` if warranted):** Subsequent shots MUST use exact notation `[Shot N] At MM:SS.mmm, ...` where:
     - Shot indices are strictly sequential (`[Shot 2]`, `[Shot 3]`, ...).
     - Timestamps are strictly monotonically increasing (`t_2 < t_3 < ...`).
     - **Every cut timestamp MUST be strictly less than the clip's effective visible duration** (`t_k < clip_visible_duration_sec`, with at least `0.50s` remaining before clip end so no zero-length shot is authored — using `continuation.extension_frames / 24.0` when `chain_from_previous == true`, e.g., `14.17s` for chained `15s`).
     - Single continuous scenes and smooth Start → End motion bridges default to `[Shot 1]` only; timed cuts are inserted when the user's situation describes distinct shots/angles/beats.
   - **Official Keyframe Anchor Phrasing (Official §5.3):**
     - `start_frame` (`<Picture s>`): explicitly state `the shot begins from <Picture s>` near the start of `[Shot 1]`.
     - `middle_frame` (`<Picture m>` at `T.TT`s): explicitly state `the shot's keyframe corresponds to <Picture m>` at the matching beat in the timeline.
     - `end_frame` (`<Picture e>`): explicitly state `the shot ends on <Picture e>` at the conclusion of the final shot.
   - **Continuation Opening (`chain_from_previous = true`):** Explicitly open `[Shot 1]` by continuing directly from the preceding clip's ending pose, camera motion, lighting, and spatial position before progressing into the new beat/location.
   - **Duration-Matched Word & Dialogue Pacing (`h3-prompt-writing/SKILL.md`):**
     - Narrative detail distributes proportionally across the requested `5s`, `10s`, or `15s` timeline (target `~350–500` English words for multi-beat `10s`/`15s` clips without padding).
     - Spoken dialogue word pacing hint (when Dialogue is ON) scales linearly with visible duration:
       - `5s` (`119–124f`): `~12–18` spoken words (1–2 crisp lines).
       - `10s` (`238–243f`): `~22–34` spoken words (2–4 natural lines/exchanges).
       - `15s` (`340–362f`): `~32–50` spoken words (3–6 natural lines/exchanges).
   - **Positive-Only CFG = 1.0 Rule & Realism Trigger Hygiene:** Unchanged from FS-028 (zero negative phrasing; `r34l1sm` injected ONLY when Realism LoRA is active, stripped when Base Zero-LoRA or Turbo is active).

#### Official MiniMax-H3 `Ref2VA` Canonical Templates (Authoritative Reference for All Compilers & Validators)

**Template A — Mixed Interleaved Keyframes + Normal Reference** *(e.g., Slot 1 = `Start Frame` `<Picture 1>`, Slot 2 = Character `Reference` `<Picture 2>`, Slot 3 = `Middle Frame` `<Picture 3>`, Slot 4 = `End Frame` `<Picture 4>` — illustrating independent `<Subject 1>` numbering)*:

```text
subject_definitions:
<Picture 1> is the first frame of [Shot 1], showing <Subject 1> standing at the opening location and framing.
<Subject 1> is the [character/object] in <Picture 2>, featuring [concrete facial, wardrobe, and material details].
<Picture 3> is the keyframe of [Shot 1], showing <Subject 1> reaching the mid-clip pose and spatial composition.
<Picture 4> is the last frame of [Shot 1], showing the final destination framing and concluding pose.

summary:
[reference generation + keyframe completion] The target video follows <Subject 1> moving continuously from the opening frame <Picture 1>, passing through the midpoint state of <Picture 3>, and arriving cleanly at the final composition of <Picture 4>.

retention_analysis:
<Picture 1> ([Shot 1] first frame): fully_preserved - the opening framing, lighting, and initial subject posture match <Picture 1> exactly.
<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1>'s facial identity, hair, and wardrobe from <Picture 2> remain consistent throughout the motion.
<Picture 3> ([Shot 1] keyframe): fully_preserved - the mid-clip spatial layout, subject action, and framing match <Picture 3>.
<Picture 4> ([Shot 1] last frame): fully_preserved - the concluding framing, environment, and final posture resolve cleanly onto <Picture 4>.

detailed_description:
The target video uses a grounded live-action photographic style with natural depth of field and consistent practical lighting.
[Shot 1] A continuous tracking shot; the shot begins from <Picture 1> as <Subject 1> pushes forward into motion... Midway through the move, the shot's keyframe corresponds to <Picture 3> as <Subject 1> turns and crosses the threshold... Camera motion settles cleanly as the shot ends on <Picture 4>.

overall_soundscape:
Continuous natural ambience, footsteps, and physical contact sounds synchronized with the movement across the space.

non_diegetic_music:
N/A
```

**Template B — Chained Continuation Clip (`chain_from_previous = true`) Bridging into a Target End Frame + Voice Reference** *(e.g., Slot 1 = Character `Reference` `<Picture 1>`, Slot 2 = Scene Y `End Frame` `<Picture 2>`, Audio 1 = `<Audio 1>`)*:

```text
subject_definitions:
<Subject 1> is the [character] in <Picture 1>, featuring [concrete appearance details].
<Picture 2> is the last frame of [Shot 1], showing the destination Scene Y framing and lighting.
<Audio 1> is the voice-timbre reference for <Subject 1> (S1), providing a clear spoken vocal timbre.

summary:
[video continuation + reference generation + keyframe completion + audio reference] Continuing seamlessly from the preceding clip's ending motion and atmosphere, <Subject 1> transitions into the new environment, delivers one brief line guided by <Audio 1>, and resolves onto <Picture 2>.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1>'s identity and wardrobe from <Picture 1> remain consistent across the continuation.
<Picture 2> ([Shot 1] last frame): fully_preserved - the concluding camera framing and environment resolve cleanly onto <Picture 2>.
<Audio 1>: reference - its vocal timbre and pacing guide <Subject 1>'s speech without copying the original recording.

detailed_description:
The target video maintains the realistic live-action cinematography and natural lighting established in the preceding clip.
[Shot 1] Continuing directly from the previous clip's ending pose and forward camera momentum, <Subject 1> (S1) steps cleanly into the adjoining space and says, <d>[English] We made it inside.</d> The camera glides smoothly forward until the shot ends on <Picture 2>.

overall_soundscape:
Room tone and footsteps transition organically from the previous environment into the reverberant interior ambience.

non_diegetic_music:
N/A
```

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Feature A — Per-Image Bridging Roles (`Reference` / `Start Frame` / `Middle Frame` / `End Frame`)
Available in **both** local `platodoom films` `{Custom Clip Builder}` (and Draft Clip Cards) **and** `{Public TikTok-Style Website}` `+ Create` Custom Scene mode:

1. **Role Selection Control:**
   - Every visual reference chip attached to a clip displays a compact **Role** selector offering exactly four values:
     - `Reference` (`"reference"`, **default** — identical behavior to today for characters, props, weapons, vehicles, styles, and empty location/set photos)
     - `Start Frame` (`"start_frame"` — pins the image as the clip's opening frame at visible `0.00s`)
     - `Middle Frame` (`"middle_frame"` — pins the image at a chosen timestamp inside the clip)
     - `End Frame` (`"end_frame"` — pins the image as the clip's final frame)
   - **Style References (`kind = "style"`):** Style references are global visual-treatment anchors (`attribute_transfer`) and remain `Reference` only (cannot be assigned as pixel `Start`/`Middle`/`End` frames).
2. **Cardinality & Mutual-Exclusion Rules (Enforced in UI and Backend Validation):**
   - At most **1** `Start Frame`, at most **1** `Middle Frame`, and at most **1** `End Frame` per clip.
   - Selecting `Start Frame` (or `Middle Frame`, or `End Frame`) on a second image while another image already holds that role either cleanly swaps the prior image back to `Reference` in the UI OR fails fast with HTTP `400` (`DUPLICATE_KEYFRAME_ROLE`) if submitted raw via API.
   - When `chain_from_previous = true` on a clip, `Start Frame` is disabled/unavailable in the UI and rejected via API (`CHAIN_START_FRAME_CONFLICT`), because the previous clip's 22-frame raw latent tail occupies the opening of the clip.
3. **Middle Frame Timestamp Control:**
   - When a visual chip is assigned `Middle Frame`, a compact numeric timestamp input (seconds, step `0.5s`, 1 decimal precision) appears alongside it.
   - **Default Value:** Automatically initializes to the exact midpoint of the active clip's visible duration (`2.5s` for `5s`, `5.0s` for `10s`, `7.5s` for `15s`). Changing the clip's duration preset (`5s` ↔ `10s` ↔ `15s`) updates an unedited default midpoint automatically and clamps any custom timestamp strictly inside the valid interior window `[0.5s, visible_duration_sec - 0.5s]`.
   - API/manifest validation rejects any `middle_frame_sec` outside `[0.5, visible_duration_sec - 0.5]` with HTTP `400` (`INVALID_KEYFRAME_TIMESTAMP`).
4. **Aspect-Ratio Mismatch Handling:**
   - Any pinned `Start Frame`, `Middle Frame`, or `End Frame` image whose aspect ratio differs from the target video canvas (`9:16` or `16:9`) MUST be **automatically center-cropped** to fill the target dimensions cleanly with zero stretching, squishing, or letterboxing (matching `MiniMaxH3AddGuide`'s native center-crop resize contract).
5. **Combined Reference Cap Accounting:**
   - All attached visual images on a clip — `Reference`, `Start Frame`, `Middle Frame`, and `End Frame` combined — count toward MiniMax-H3's hard **`<= 9` visual images** and **`<= 12` combined visual + voice references** limits, and are passed into `MiniMaxH3ReferenceToVideo` in deterministic slot order `1..K` so the Qwen3-VL text encoder sees every `<Picture N>` referenced in the prompt, while pinned frames are *additionally* wired through `MiniMaxH3AddGuide` at their exact frame index.

### 3.2 Feature B — Clip Chaining (`Chain from previous clip`) in Local `{Custom Clip Builder}`
Available **exclusively** inside local `platodoom films` `{Custom Clip Builder}` (`1–24` clips); `Seed Bank Montage` and public `+ Create` do NOT expose multi-clip chaining:

1. **Per-Clip Chain Switch & 60-Second Continuous Chain Cap:**
   - When authoring Clip `2..24` in `{Custom Clip Builder}` (and editable on Draft Clip Cards for Clips `2..24`), expose a clean **Chain from previous clip** toggle (`chain_from_previous: boolean`).
   - **Default State:** **`false` (OFF)** by default whenever adding a new clip, so clips behave as independent cuts unless the operator intentionally enables chaining.
   - **Clip #1 Invariant:** Clip #1 can never be chained (`chain_from_previous` is hidden/disabled in the UI and unconditionally `false` on Clip #1; API rejects `chain_from_previous: true` on Clip #1 with HTTP `400` `INVALID_CHAIN_ON_FIRST_CLIP`).
   - **Hard 60-Second (`<= 1,440` Frames) Cap Per Continuous Chain Run:** Any single unbroken chain run (`first_clip_frames + sum(extension_frames)`) MUST NOT exceed **`1,440` cumulative visible frames (`60.0s` at `24 FPS`)** — e.g. up to four chained `15s` clips (`362 + 3×340 = 1,382f`), six chained `10s` clips (`243 + 5×238 = 1,433f`), or twelve chained `5s` clips (`124 + 11×119 = 1,433f`). When enabling Chain would exceed `1,440` frames for the active chain run, the UI disables the Chain toggle with a clear 60-second limit note (the operator simply leaves Chain OFF to start a fresh cut for longer episodes), and raw API / manifest validation fails fast with HTTP `400` (`CHAIN_RUN_DURATION_EXCEEDED`).
   - **Reset After Add:** After **Compile & Add Clip** succeeds, the composer's Chain toggle resets back to **OFF** for the next clip (preventing accidental unintended chaining).
2. **Minimal Reorder & Delete Cleanup (Zero Overengineering):**
   - If a chained clip is moved up into position #1 (via Move Up) or becomes position #1 after Clip #1 is deleted, its `chain_from_previous` flag automatically flips to **`false`** cleanly.
   - If reordering clips or changing a clip's duration preset would push an existing chain run past `1,440` frames, the UI cleanly resets `chain_from_previous` to `false` on the clip that crosses the 60-second boundary (or blocks the toggle), and manifest validation always enforces `<= 1,440` frames per chain run (`CHAIN_RUN_DURATION_EXCEEDED`).
   - Do **NOT** add nagging stale-chain banners, warning badges, or automatic downstream re-roll popups when an operator edits or re-rolls an earlier clip.
3. **Cross-Clip Continuity Compilation:**
   - When compiling Clip `i` (`i >= 2`) with `chain_from_previous = true`, the compile request includes the immediately preceding clip (`Clip i-1`)'s compiled `detailed_description`, `overall_soundscape`, visual references summary, and duration.
   - The compiler LLM authors Clip `i`'s 6-section `Ref2VA` prompt with:
     - `[video continuation ...]` in `summary:`
     - Seamless opening continuity in `[Shot 1]` picking up directly from Clip `i-1`'s ending character position, motion direction, lighting, and ambience (e.g., walking out of Scene X's doorway and stepping into Scene Y's interior)
     - Full Master Reference fidelity for Clip `i`'s attached `<Subject N>` references (preventing identity/wardrobe drift across multi-clip chains)
     - Aligned anchor phrasing if Clip `i` also pins a `Middle Frame` or `End Frame` (e.g., bridging smoothly from Clip `i-1`'s tail into Scene Y's `End Frame`).
   - In **Verbatim mode**, when `chain_from_previous = true`, the thin structural wrapper still emits `[video continuation ...]` in `summary:` and preserves the operator's exact text cleanly without calling the LLM (`<= 200 ms`).
4. **100% Native Single-Graph Chain Execution on Colab (Zero Custom Latent Save/Load or Flush Workarounds):**
   - All three episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) install `ttulttul/ComfyUI-Minimax-H3-Continuation` (zero external dependencies) alongside ComfyUI and verify all required continuation + guide + context-window nodes at ComfyUI startup before rendering.
   - Consecutive clips in the episode manifest are partitioned deterministically into ordered **render segments**:
     - An **unchained segment** is a single clip `[C_i]` (checkpointed to GCS as `clip_<NN>.mp4`, identical to existing behavior).
     - A **chained segment** is a maximal consecutive chain run `[C_start → ... → C_end]` where `C_start` has `chain_from_previous = false`, every subsequent clip `C_start+1 .. C_end` has `chain_from_previous = true`, and the cumulative visible span is strictly `<= 1,440` frames (`<= 60.0s`).
   - Each **chained segment** executes as **one continuous native ComfyUI workflow graph** matching `ComfyUI-Minimax-H3-Continuation`'s official validated topology (zero intermediate latent file export/re-import, zero custom splitting):
     - **First clip (`C_start`):** Samples `num_frames` (`124` / `243` / `362`) via `MiniMaxH3ReferenceToVideo` + optional `MiniMaxH3AddGuide` nodes (`Start Frame` at `frame_idx = 0`, `Middle Frame` at `frame_idx = round(middle_frame_sec * 24)`, `End Frame` at `frame_idx = -1`) → `SamplerCustomAdvanced`, producing the initial cumulative AV latent in memory.
     - **Each chained follow-up clip (`C_i`, `C_start < C_i <= C_end`):**
       - Feeds the preceding cumulative AV latent directly into `MiniMaxH3GuidedContinuationWindow` with **`overlap_frames = 22`** and `extension_frames` from §2.1 (`119` for `5s`, `238` for `10s`, `340` for `15s` → `window_length` strictly `141` / `260` / `362 <= 362`).
       - Builds `MiniMaxH3ReferenceToVideo` positive conditioning carrying **all of Clip `C_i`'s Master References + voice refs + pinned Middle/End `<Picture N>`** at `length = window_length` (ignoring its empty latent output and using the continuation window's fresh latent).
       - Wires any pinned `Middle Frame` at **`frame_idx = 22 + round(middle_frame_sec * 24)`** (strictly `>= 22` and `< window_length - 1`) and any pinned `End Frame` at **`frame_idx = -1`** via `MiniMaxH3AddGuide`, passing **`MiniMaxH3GuidedContinuationWindow`'s fresh target latent** (NOT `MiniMaxH3ReferenceToVideo`'s empty latent) into `MiniMaxH3AddGuide`'s `latent` input so guide bounds match the exact global 40 Hz audio timeline.
       - Routes that positive conditioning through **`MiniMaxH3LatentTailGuide`** on the active conditioning edge into `BasicGuider` (never bypassed or disconnected), passing the preceding cumulative AV latent and `overlap_video_tokens` / `overlap_audio_tokens`.
       - Samples the bounded window, then appends ONLY the newly generated suffix via **`MiniMaxH3AppendContinuation`** (discarding the 22-frame hidden overlap cleanly with exact global 40 Hz audio boundary math — zero audio/video rounding drift).
     - **Single Native Decode & Write-Ahead Segment Checkpoint:** Once `C_end` is appended, ComfyUI's built-in `VAEDecode` + `VAEDecodeAudio` → `CreateVideo` → `SaveVideo` (resolved via the graph's dynamic terminal output node ID rather than a hardcoded node ID) decodes the complete cumulative AV latent (`<= 1,440` frames) once into a single seamless segment MP4 (`chain_<SS>_to_<EE>.mp4`, zero internal cuts or audio clicks) and uploads it immediately to `{GCS Single Source of Truth}` as a durable write-ahead checkpoint.
   - **Simple Segment-Level Crash-Resume & FFmpeg Assembly:**
     - On Colab restart, every already-checkpointed segment MP4 (`clip_<NN>.mp4` for unchained clips, `chain_<SS>_to_<EE>.mp4` for completed chain runs) present in GCS and passing `ffprobe` validation is skipped automatically. If Colab disconnects mid-way through an unfinished chain run, that unfinished chain run restarts cleanly from `C_start` (never silently degrading a chained clip into an unchained cut). No custom mid-chain partial re-roll logic is added; re-rendering a chained run re-runs the whole episode/chain cleanly.
     - FFmpeg episode assembly (`stitch_episode_with_music_bed`) operates on the ordered list of rendered **segment MP4s** (rather than assuming 1 MP4 per clip index), applying FFmpeg concatenation and `0.15s` audio crossfading strictly across **unchained segment boundaries** (zero cuts/crossfades inside any chained run), mixing any external music bed with sidechain ducking, applying the optional CRT watermark, and generating full `{Web Delivery Packaging}` (`web_<id>.mp4`, non-black `poster_<id>.jpg`, `video_meta.json`, atomic `feeds/catalog.json` update).

### 3.3 Feature C — 15-Second Native Clips (`5s` / `10s` / `15s`) Across Studio & Public `+ Create`
1. **Local `{Custom Clip Builder}` & Draft Clip Cards:**
   - Frame/duration dropdown replaces the legacy 5-option `<= 5s` ladder with three crisp presets:
     - `5s (124f)` *(default)*
     - `10s (243f)`
     - `15s (362f)`
   - Timeline arc bar, clip timecodes (`0.00s → 15.08s`, etc.), and runtime estimate banner reflect exact durations (using net visible duration for chained clips and quadratic-aware Colab time estimates for `10s` / `15s`).
   - Draft clip cards allow changing a clip's preset (`5s` / `10s` / `15s`), toggling `Chain from previous clip` (on Clips `2..24`), and editing image roles before publishing or re-rolling.
2. **`{Public TikTok-Style Website}` (`+ Create` Custom Scene Mode):**
   - Adds a compact **`5s / 10s / 15s`** duration pill selector (default **`5s`**, hard-capped at `15s` / `362f`; single native clip only — zero multi-clip UI).
   - Adds the per-image **Role** selector (`Reference`, `Start Frame`, `Middle Frame` + timestamp input, `End Frame`) on attached visual reference chips in the Create Deck (respecting all cardinality rules in §3.1 and `<= 9` visual / `<= 12` combined caps).
   - SSH Server Mac Web API (`POST /api/submissions/scene`) validates `num_frames` in `{124, 243, 362}` (default `124`), validates per-image roles & `middle_frame_sec`, forwards them to the personal Gemini API prompt compiler (which generates the official 6-section `Ref2VA` prompt with duration-matched pacing, timed cuts if warranted, and `[keyframe completion]` `<Picture N>` anchors), writes the validated 1-clip `episode.json` to `platodoomsocial/<YYYY-MM-DD>/<episode_id>/`, and enqueues it on `{GCS Single Source of Truth}` under FS-035's **`platodoomsocial/queue/`** namespace for on-demand Colab rendering via `{FIFO Batch Notebook}` (which drains both `platodoomsocial/queue/` and studio `queue/episodes/`).

### 3.4 Official Colab GPU Precision Tiering & Built-In Context Windows Matrix
All three episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) MUST adopt this exact official Comfy-Org VRAM sizing matrix — fixing the existing root-cause bug where `vram_gb >= 38.0` loads a `40.2 GB` `bf16` checkpoint onto a `40 GB` A100:

| Detected GPU VRAM (`vram_gb`) | Typical Colab Tier | Official `Comfy-Org/MiniMax-H3` Ref2VA Diffusion Checkpoint | Video VAE | `5s` Clips (`<= 141f` window) | `10s` & `15s` Clips (`> 141f` window, up to `362f`) |
|---|---|---|---|---|---|
| **`< 21.0 GiB`** | T4 (16 GB) / unsupported | **HARD FAIL FAST** (abort immediately with clear GPU requirement error) | — | Blocked | Blocked |
| **`21.0 – 34.9 GiB`** | **L4 (24 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors` (~16 GB; `pruned_fp8_scaled` fallback if CUDA/PyTorch lacks INT8/W6A8 kernel) | `vae/minimax_h3_video_vae_int8_convrot.safetensors` *(or `fp16` fallback)* | Context Windows **OFF** | **`MiniMaxH3ContextWindows` ON** (`context_length = 124`, `context_overlap = 39`, `fuse_method = "pyramid"`, `freenoise = True`) |
| **`35.0 – 69.9 GiB`** | **A100 (40 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors` (~21 GB; `pruned_fp8_scaled` fallback if CUDA/PyTorch lacks INT8 convrot kernel) | `vae/minimax_h3_video_vae_int8_convrot.safetensors` *(or `fp16` fallback)* | Context Windows **OFF** | **`MiniMaxH3ContextWindows` ON** (`context_length = 124`, `context_overlap = 39`, `fuse_method = "pyramid"`, `freenoise = True`) |
| **`>= 70.0 GiB`** | **A100 (80 GB) / H100 (80 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors` (~40 GB) | `vae/minimax_h3_video_vae_fp16.safetensors` | Context Windows **OFF** | Context Windows **OFF** (full native global attention across all `243f–362f`) |

**Additional Official Compatibility Rules:**
- **Deterministic Kernel Probe & LoRA Compatibility:** Verified against `docs.comfy.org/tutorials/video/minimax/minimax-h3` — Realism People LoRA (`fal/MiniMax-H3-Realism-People-LoRA`) and LightX2V Ref2V 8-Step Turbo LoRA target attention projections and work across pruned builds. All three episode notebooks MUST run an expanded deterministic `comfy-kitchen` + `comfy.quant_ops` + CUDA compute-capability (`sm >= 8.0`) startup probe (extending `MiniMax_H3_Character_Swap.ipynb` Cell 2's INT8 check to probe **both `int8_convrot` AND `w6a8` quantized kernel support independently**) before downloading weights — deterministically selecting `pruned_fp8_scaled` (and `video_vae_fp16`) whenever the target quantized format is unsupported by the active Colab PyTorch/CUDA build, and logging exact probe and selection telemetry.
- **No Unsolicited Context Windows on `<= 141f` Clips:** When a `5s` clip (unchained `124f` or chained `141f` window) runs, `MiniMaxH3ContextWindows` MUST remain **OFF** so 5s renders experience zero regression in latency or quality.
- **No Silent Resolution Downgrades:** Production profiles retain `768×1344` / `1344×768`; 8-Step Turbo retains `544×960` / `960×544` (matching FS-028).

---

## 4. Data & Interface Contract Changes (External Schemas Only)

### 4.1 Per-Reference Visual Entry (`clip.references[i]`)
Extend each visual reference entry in `episode.json`, `POST /api/channels/<cid>/clips/compile`, `POST /api/channels/<cid>/reroll-clip`, and `POST /api/submissions/scene` with two optional backward-compatible fields:
- **`frame_role`** *(string, optional, default `"reference"`)*: Enum `{"reference", "start_frame", "middle_frame", "end_frame"}`. Missing or null defaults to `"reference"`.
- **`keyframe_time_sec`** *(number | null, optional, default `null`)*: Required (or auto-defaulted to clip midpoint) ONLY when `frame_role == "middle_frame"`; MUST be `null` / omitted for all other roles. Bounded strictly to `[0.5, visible_duration_sec - 0.5]`, where `visible_duration_sec` is derived from `continuation.extension_frames / 24.0` when `chain_from_previous == true` (e.g., `14.17s` for chained `15s`) and `num_frames / 24.0` when unchained.

### 4.2 Per-Clip Entry (`episode.json -> clips[i]`)
Extend each clip entry with optional backward-compatible chaining fields:
- **`num_frames`** *(integer)*: Canonical presets `{124, 243, 362}` for `{Custom Clip Builder}` & Public `+ Create` (legacy `{56, 73, 90, 107}` preserved for Seed Bank Montage & existing manifests). Hard ceiling `<= 362`; any request or manifest supplying `> 362` (or an invalid non-preset value on strict API endpoints) MUST fail fast with HTTP `400` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` / `INVALID_NUM_FRAMES`) rather than being silently snapped/clamped.
- **`duration_sec`** *(number)*: Effective visible clip duration (`5.0` / `10.12` / `15.08` unchained, or `4.96` / `9.92` / `14.17` chained — exact `visible_frames / 24.0` rounded to 2 decimals, with legacy `5.0` preserved for unchained `124f`). Manifest validation MUST compare `duration_sec` against the clip's effective visible duration (`continuation.extension_frames / 24.0` when chained, so chained `15s` validates cleanly at `14.17s` rather than failing against unchained `15.08s`).
- **`chain_from_previous`** *(boolean, optional, default `false`)*: `true` only permitted for `clip_index >= 2` in `custom_clip_builder` mode; unconditionally `false` on Clip #1 and on public single-clip submissions.
- **`continuation`** *(object | null, derived deterministically when `chain_from_previous == true`)*:
  - `overlap_frames`: `22`
  - `extension_frames`: `119` (`5s`) | `238` (`10s`) | `340` (`15s`)
  - `window_frames`: `141` (`5s`) | `260` (`10s`) | `362` (`15s`) — strictly `<= 362`.

### 4.3 GCS Segment Checkpoints (`{GCS Single Source of Truth}`)
Each completed render segment uploads a single durable write-ahead MP4 checkpoint under the episode's GCS prefix (`channels/<cid>/episodes/<ep_id>/` or `platodoomsocial/<date>/<ep_id>/`), with **zero** raw AV latent `.safetensors` sidecar files:
- **Unchained clip `c_idx`:** `clip_<NN>.mp4` (unchanged from existing behavior).
- **Chained run spanning `c_start..c_end` (`<= 1,440` cumulative visible frames):** `chain_<SS>_to_<EE>.mp4` (e.g., `chain_01_to_02.mp4`), decoded natively in one pass by ComfyUI at the end of the chained graph.

---

## 5. Operational & Performance Budgets

### 5.1 Local Studio & Web API Latency Budgets
- **Local Verbatim Compile (unchained or chained, any duration):** `<= 200 ms` per clip (zero LLM calls, zero network roundtrips).
- **Single-Clip LLM Compile (`agy-local` / warm `qwen3.8-27b` / personal Gemini API):** Strictly `1` LLM call per clip compile (`<= 95s` hard timeout local; `<= 45s` hard timeout on Server Mac Gemini compiler for `+ Create`). Zero multi-hop critic loops.
- **Manifest & Prompt Structural Validation (including cut-timestamp bounds, slot bijection, `<= 1,440f` chain-run ceiling, and chain/keyframe conflict checks):** `<= 20 ms` for a 24-clip episode.
- **Public `+ Create` Queue Protection:** Single native clip (`<= 362f` / `15.08s`) maximum per public submission; no multi-clip chains permitted on the public endpoint.

### 5.2 Colab GPU VRAM, Host RAM & Runtime Budgets
- **DiT Sequence Length & Attention Scaling (Empirically Modeled for `768×1344` Production / `544×960` Turbo):**
  - `124f` (`5s`): `37,296` target video tokens (`768×1344`) / `18,870` (`544×960`) → baseline `1.00×`.
  - `243f` (`10s`): `72,576` target video tokens (`768×1344`) / `36,720` (`544×960`) → `3.47×` full-attention compute.
  - `362f` (`15s`): `107,856` target video tokens (`768×1344`) / `54,570` (`544×960`) → `7.43×` full-attention compute.
  - On `< 70 GiB` GPUs (L4 24 GB / A100 40 GB), enabling `MiniMaxH3ContextWindows` (`context_length = 124`, `context_overlap = 39`) bounds peak attention memory per step to the `124f` window (`~1.0×` VRAM footprint) regardless of `10s` or `15s` duration.
- **Host-RAM Bounded Native Chain Decoding Budget (Empirically Verified 3-Channel Float32 RGB):**
  - ComfyUI's `MiniMaxH3VideoVAE` streams 17-frame temporal chunks out of VRAM (`handles_tiling = True`) into a single CPU `float32` RGB output buffer, and `SaveVideo` encodes frame-by-frame without duplicating the full tensor.
  - Exact 3-channel `float32` RGB host-RAM footprint (`W × H × 3 × 4` bytes):
    - **Production `768×1344` / `1344×768`:** `12.39 MB/frame` (`11.81 MiB/frame`) → **`17.84 GB` (`16.61 GiB`)** at the `1,440`-frame (`60.0s`) continuous chain cap (`8.31 GiB` at `720f` / `30.0s`).
    - **8-Step Turbo `544×960` / `960×544`:** `6.27 MB/frame` (`5.98 MiB/frame`) → **`9.03 GB` (`8.41 GiB`)** at `1,440` frames (`60.0s`).
  - **Runtime Host-RAM Pre-Flight Gate:**
    - On `>= 64 GiB` host-RAM machines (Colab A100 40 GB `83.5 GiB` / A100-H100 80 GB `167 GiB`), full `<= 1,440f` (`60.0s`) chains decode natively in one pass at `768p` with comfortable headroom alongside CPU-offloaded weights (`~37–45 GiB`).
    - On `< 64 GiB` host-RAM machines (e.g., standard Colab L4 `53 GiB`), `544×960` Turbo chains decode up to `60.0s` (`~8.41 GiB`), whereas **full-resolution `768p` continuous chains exceeding `720` cumulative visible frames (`30.0s`)** MUST fail fast at pre-flight startup (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`) advising either an A100 / High-RAM Colab runtime or splitting into `<= 30s` chain runs — preventing multi-hour runs from being OOM-killed at final decode.
- **Batch Lease Heartbeat, Poll Resilience & Watchdog Continuity (`{FIFO Batch Notebook}` & `{Direct Studio Notebook}`):**
  - Because a single `15s` 30-step hero clip (`~30–45m`) or a `60s` (`4×15s`) chained run (`~2–3h`) on Colab executes inside one ComfyUI `/prompt` invocation, the `{FIFO Batch Notebook}` background lease heartbeat thread (`BatchLeaseHeartbeat`, 60s interval / 900s TTL) MUST continue renewing the GCS queue lease continuously while polling ComfyUI, MUST NOT impose a premature short per-clip poll timeout, and all episode notebooks MUST apply bounded retry (e.g., up to 5 consecutive transient localhost HTTP/socket errors with short backoff) on `/history/{prompt_id}` polling so a brief transient socket hiccup never aborts an active multi-hour render.
  - Local Studio runtime advisory banner MUST reflect duration-weighted estimates (scaling nonlinearly for `10s` and `15s` clips rather than flat `clips × 11m`).

---

## 6. Edge Cases, Failure Modes & Deterministic Recovery Requirements

| # | Edge Case / Failure Mode | Required Deterministic Behavior (`{correctness}` / Fail-Fast) |
|---|---|---|
| 1 | Raw API / manifest supplies `num_frames > 362` (e.g., `379`, `480`) | **Hard reject** with HTTP `400` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) citing MiniMax-H3's `362f` (`15.08s`) trained maximum. Never silently snap/clamp `> 362` down to `362` or pass `> 362` to ComfyUI. |
| 2 | Chained `15s` clip attempts `22 + 357 = 379f` | **Prevented by canonical table (§2.1):** Chained `15s` resolves strictly to `overlap = 22f`, `extension = 340f`, `window = 362f` (`15.08s`). Any raw manifest with `overlap + extension > 362` fails fast (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`). |
| 3 | Continuous chain run exceeds `1,440` cumulative visible frames (`> 60.0s`, e.g., a 5th chained `15s` clip = `1,722f`) | UI disables the Chain toggle (with clear 60-second limit note) or resets `chain_from_previous` to `false` on the overflowing clip after a reorder/duration edit. Raw API / manifest validation **hard rejects** with HTTP `400` (`CHAIN_RUN_DURATION_EXCEEDED`). |
| 4 | Clip #1 sets `chain_from_previous: true` | UI disables/hides chaining on Clip #1; moving a chained clip to Clip #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`. Raw API submission fails fast with HTTP `400` (`INVALID_CHAIN_ON_FIRST_CLIP`). |
| 5 | Clip has BOTH `chain_from_previous: true` AND an image with `frame_role: "start_frame"` | UI disables `Start Frame` option when Chain is ON (and resets any existing `Start Frame` on that clip back to `Reference` if Chain is toggled ON). Raw API / manifest fails fast with HTTP `400` (`CHAIN_START_FRAME_CONFLICT`). |
| 6 | Clip assigns `> 1` `Start Frame`, `> 1` `Middle Frame`, or `> 1` `End Frame` | UI atomically swaps the prior holder of that role back to `Reference`. Raw API / manifest fails fast with HTTP `400` (`DUPLICATE_KEYFRAME_ROLE`). |
| 7 | `Middle Frame` timestamp outside `[0.5s, visible_duration_sec - 0.5s]` (or colliding with the 22-frame hidden overlap on a chained clip) | UI clamps input within `[0.5, visible_duration_sec - 0.5]`. Raw API / manifest fails fast with HTTP `400` (`INVALID_KEYFRAME_TIMESTAMP`). On chained clips, Colab offsets `frame_idx` by `+22` so the guide always lands inside `[22 + 12, window_length - 12]` and never inside `[0, 22)`. |
| 8 | `Style` reference (`kind = "style"`) assigned `start_frame` / `middle_frame` / `end_frame` | UI restricts style chips to `Reference` only. Raw API / manifest fails fast with HTTP `400` (`INVALID_STYLE_FRAME_ROLE`). |
| 9 | Compiled 6-section prompt contains `[Shot N] At MM:SS.mmm` with timestamp `>= visible_duration_sec`, non-increasing timestamps, or `[Shot 1]` with a timestamp | Prompt validator fails fast with `INVALID_SHOT_TIMECODE` (HTTP `400` / compile retry/rejection). Never allows an out-of-bounds shot cut to reach Colab. |
| 10 | Pinned `Start` / `Middle` / `End` image has mismatched aspect ratio (e.g., `1:1` or `16:9` photo on `9:16` clip) | Automatically center-cropped cleanly to match target canvas (`768×1344` / `1344×768` / draft equivalents) with zero stretching. |
| 11 | Colab disconnects mid-episode during an episode containing chained segments | On restart, every completed segment checkpoint MP4 in GCS (`clip_<NN>.mp4` for unchained clips, `chain_<SS>_to_<EE>.mp4` for completed chain runs) that passes `ffprobe` validation is skipped automatically. Any unfinished chain run restarts cleanly from its first clip (`C_start`) — NEVER silently degrading a chained clip into an unchained hard cut. |
| 12 | `ComfyUI-Minimax-H3-Continuation` or `MiniMaxH3AddGuide` / `MiniMaxH3ContextWindows` node fails to register at ComfyUI startup | Notebook Cell 4 startup probe fails fast immediately with an actionable error listing the missing node ID(s) before downloading/rendering clips. |
| 13 | Colab GPU has `< 21.0 GiB` VRAM, OR CUDA runtime lacks `int8_convrot` or `w6a8` kernel support | `< 21.0 GiB` fails fast immediately at Cell 1. On `21.0–69.9 GiB`, the deterministic startup probe verifies `int8_convrot` and `w6a8` kernel support independently (`comfy-kitchen` + `comfy.quant_ops` + `sm >= 8.0`) and deterministically falls back to `pruned_fp8_scaled` + `video_vae_fp16` when the target quantized format is unsupported, printing explicit telemetry. |
| 14 | Public `+ Create` submission attempts multi-clip array or `chain_from_previous: true` | SSH Server Mac Web API fails fast with HTTP `400` (`PUBLIC_CHAINING_NOT_SUPPORTED`), keeping public submissions strictly single-clip `<= 15s`. |
| 15 | Existing Seed Bank Montage episodes or pre-FS-036 `episode.json` manifests (with `56/73/90/107/124` frames, no `frame_role`, no `chain_from_previous`) | All default seamlessly (`frame_role = "reference"`, `chain_from_previous = false`) with 100% backward compatibility and zero visual or behavioral change to Seed Bank Montage. |
| 16 | Pinned keyframe precedes or interleaves with normal references (e.g., Slot 1 = `Start Frame` `<Picture 1>`, Slot 2 = Character `Reference` `<Picture 2>`, Slot 3 = `End Frame` `<Picture 3>`) | Compilers and validators strictly follow official MiniMax-H3 independent numbering (§2.2 Template A): `<Picture 1>` and `<Picture 3>` stand alone as keyframe anchors, while Slot 2 is `<Subject 1>` citing `<Picture 2>` (never falsely rejected for lacking `<Subject 1>` on `<Picture 1>`). |
| 17 | Full-resolution `768p` continuous chain `> 720f` (`> 30.0s`) scheduled on a `< 64 GiB` host-RAM machine (e.g., standard Colab L4 `53 GiB`) | Pre-flight startup gate fails fast (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`) before rendering begins, directing the operator to an A100 / High-RAM runtime (`>= 64 GiB`) or `<= 30s` L4 chain runs instead of OOM-killing at final VAE decode. |

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared complete until **all** of the following live, end-to-end verifiable `{correct required outputs}` pass with zero `{errors}`:

1. **Trained-Ceiling, Chain-Cap & Frame-Grid Contract Verification:**
   - Local `{Custom Clip Builder}` and `{Public TikTok-Style Website}` `+ Create` present exactly three clip-length presets: **`5s` (`124f`)**, **`10s` (`243f`)**, and **`15s` (`362f`)**.
   - Submitting `num_frames = 379` (or any value `> 362`) to local compile, manifest validation, or `POST /api/submissions/scene` returns HTTP `400` with error code `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
   - A chained `15s` clip deterministically resolves `continuation = {overlap_frames: 22, extension_frames: 340, window_frames: 362}` (`<= 362f`), while chained `5s` resolves `{22, 119, 141}` and chained `10s` resolves `{22, 238, 260}`.
   - A continuous chain run totaling `<= 1,440` visible frames (e.g., four chained `15s` clips = `1,382f`) validates cleanly, while a 5th chained `15s` clip (`1,722f > 1,440f`) returns HTTP `400` with error code `CHAIN_RUN_DURATION_EXCEEDED`.

2. **Official MiniMax-H3 Prompt Syntax Verification (All 4 Compilers: `agy-local`, `qwen3.8-27b`, `gemini`, Verbatim):**
   - Compiling a `15s` (`362f`) clip with a multi-beat situation produces a valid 6-section `Ref2VA` prompt whose `[Shot N] At MM:SS.mmm` timestamps are strictly increasing and strictly `< 15.08s`, and fails validation (`INVALID_SHOT_TIMECODE`) if an out-of-bounds timestamp (e.g., `At 00:16.000`) is injected.
   - Compiling a clip with **interleaved** roles — e.g., Slot 1 = `Start Frame` (`<Picture 1>`), Slot 2 = Character `Reference` (`<Picture 2>`), Slot 3 = `End Frame` (`<Picture 3>`) — strictly matches the official MiniMax-H3 template (§2.2 Template A):
     - `subject_definitions:` contains standalone `<Picture 1>` (first frame), `<Subject 1>` citing `<Picture 2>`, and standalone `<Picture 3>` (last frame) with zero artificial `<Subject>` wrappers on pinned frames.
     - `summary:` is prefixed with `[reference generation + keyframe completion]`.
     - `retention_analysis:` has valid visual markers for `<Picture 1>`, `<Subject 1>`, and `<Picture 3>` and zero `(Sx)` speaker IDs.
     - `detailed_description:` cites `the shot begins from <Picture 1>` and `the shot ends on <Picture 3>`.
   - Compiling Clip #2 with `chain_from_previous: true` (including a chained `15s` clip validating cleanly at its `14.17s` visible duration) matches §2.2 Template B with `[video continuation ...]` in `summary:` and continuity prose in `[Shot 1]` aligned with Clip #1's ending state.

3. **UI & API State-Transition Verification:**
   - Local `platodoom films` `{Custom Clip Builder}`:
     - Clip #1 hides/disables `Chain from previous clip`; Clip #2 defaults it to **OFF**.
     - Toggling `Chain ON` on Clip #2 disables `Start Frame` (resetting any prior `Start Frame` to `Reference`) while keeping `Reference`, `Middle Frame`, and `End Frame` selectable.
     - Moving chained Clip #2 up to position #1 (or deleting Clip #1) automatically resets its `chain_from_previous` to `false`; attempting to chain past `1,440` cumulative frames (`60s`) disables the toggle cleanly with a 60s limit note.
     - Selecting `Middle Frame` defaults the timestamp to `2.5s` (`5s`), `5.0s` (`10s`), or `7.5s` (`15s`) and accepts nudges within `[0.5s, visible_duration_sec - 0.5s]`.
     - `Seed Bank Montage` tab renders and compiles identically to pre-FS-036 behavior (zero regressions).
   - Public `{Public TikTok-Style Website}` `+ Create` + SSH Server Mac Web API:
     - Shows `5s / 10s / 15s` selector and per-image Role selector (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) with zero chaining controls.
     - Validating and submitting a `15s` scene with a pinned `End Frame` creates a valid `episode.json` in `gs://<bucket>/platodoomsocial/<date>/<episode_id>/` and enqueues a valid FIFO batch job under `platodoomsocial/queue/` (preserving FS-035 routing).
     - Rejecting `chain_from_previous: true` on `POST /api/submissions/scene` returns HTTP `400` (`PUBLIC_CHAINING_NOT_SUPPORTED`).

4. **Live Colab End-to-End Runtime Verification (Across `{Direct Studio Notebook}` & `{FIFO Batch Notebook}`):**
   - **Startup Verification:** All three episode notebooks clone/install `ComfyUI` + `ComfyUI-Minimax-H3-Continuation` and verify HTTP 200 `/object_info/<node>` for `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, and `MiniMaxH3AppendContinuation`.
   - **GPU Sizing, Kernel Probe & Host-RAM Gate Telemetry:** Startup logs confirm independent `int8_convrot` and `w6a8` kernel probe results, exact precision selection, Context Windows policy (`>= 70 GiB` → `pruned_bf16` + Windows OFF; `35–69.9 GiB` → 21 GB `int8_convrot`/`fp8_scaled` + Windows ON for `> 141f`; `21–34.9 GiB` → 16 GB `pruned_w6a8`/`fp8_scaled` + Windows ON for `> 141f`), and the `< 64 GiB` host-RAM pre-flight guard for `> 720f` `768p` chains.
   - **Live 15s Render Proof:** A `15s` (`362f`) clip renders cleanly without OOM and passes `ffprobe` validation showing `~15.08s` (`362` frames @ `24 fps`) with synchronized stereo audio (`32/48 kHz`).
   - **Live Native Chained + Bridged Render Proof (Scene X → Scene Y + Unchained Cut):**
     - Clips #1–#2 form a single chained run (`Clip #1`: `5s` / `124f`, Character `Reference` + Scene X `Start Frame` or `Reference`; `Clip #2`: `5s` chained, `chain_from_previous = true`, `overlap = 22f`, `extension = 119f`, `window = 141f`, Character `Reference` + Scene Y `End Frame` via `MiniMaxH3AddGuide` at `frame_idx = -1`) executed in **one native ComfyUI graph** with `MiniMaxH3LatentTailGuide` on the active conditioning edge and decoded once into `chain_01_to_02.mp4` (`124 + 119 = 243` frames ≈ `10.12s`, zero duplicated 22-frame overlap, zero internal FFmpeg cuts/crossfades).
     - An optional unchained Clip #3 (`clip_03.mp4`) stitches cleanly after `chain_01_to_02.mp4` via segment-aware `stitch_episode_with_music_bed`, producing the final archival master MP4, non-black poster, faststart web MP4, and atomic `feeds/catalog.json` entry.
   - **Live Segment Crash-Resume Proof:** Simulating a restart after `chain_01_to_02.mp4` is uploaded to GCS verifies that Colab skips the already-completed chained segment (`chain_01_to_02.mp4`) and renders only remaining uncompleted segments (e.g., `clip_03.mp4`) cleanly, while an interrupted run without a completed `chain_01_to_02.mp4` restarts that chain cleanly from Clip #1.
