# Functional Specification 028: Official MiniMax-H3 Ref2VA Prompt Architecture, Style-Aware LLM Authoring, Reference Provenance, and Zero-Realism-LoRA Base Stylization Delivery in `platodoom films`

**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Supersedes / Refines:** [functional_specification_027.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_027.md) (incorporating all settled operator decisions and primary-source MiniMax-H3 prompt architecture findings)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio UI, Reference Library & `Styles` Category, Ref2VA Prompt-Drafting LLM Node, Thin 6-Section Structural Assembly Wrapper, and `{Direct Studio Notebook}` / `{FIFO Batch Notebook}` Rendering Pipeline)  
**Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Authoritative Primary-Source Model References (Verified Verbatim):**
- `MiniMaxAI/MiniMax-H3` — `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (Full-Reference Mode 6-Section Rewrite Format, `<Subject N>` Style/Entity Semantics, Official 4 Visual & 4 Audio Retention Markers, Pre-`[Shot 1]` Style Opening Contract) and `README.md`
- `Pika-Labs/Pika-H3-Flex` — `docs/prompt-guidance.md` (Example 7: CG Style and Identity Transfer via `<Subject S>` + `attribute_transfer`, and intent-marker semantics)
- `fal/MiniMax-H3-Realism-People-LoRA` — `README.md` (LoRA QKV attention weight dominance over trigger tokens)
- `Comfy-Org` MiniMax-H3 (`ModelSamplingMiniMaxH3` / `MiniMaxH3SigmaShift` default `shift_video = 12.0`, `shift_audio = 3.0`)

---

## 1. Executive Summary & Core Desired `{functionality}`

### 1.1 Business & Operator Objective
When an operator creates a Ref2VA video in `platodoom films`—either inside a channel with a saved default visual style, by overriding a channel's style for a specific episode, or by authoring custom clips inside `{Custom Clip Builder}`—and specifies a non-photorealistic visual style (such as `"low poly"`, early-2000s PlayStation 2 3D CG, claymation, stop-motion, anime, or any plain-English custom aesthetic), the entire chain from the `platodoom films` UI, reference handover, LLM prompt-writing node, structural 6-section formatter, and downstream Colab rendering notebooks MUST faithfully deliver that requested visual style on rendered video.

Simultaneously, whenever **no** visual style is specified (both on channels with default photorealism such as `knightcore` and on custom clips without a style override), the pipeline MUST default cleanly to photorealistic live-action Realism LoRA rendering with zero regression to existing `knightcore` visual look, 18-seed bank behavior, `aesthetics.md`, or direct prompt compilation.

### 1.2 Architectural Root Causes Resolved by This Specification
Empirical inspection of the live `platodoom films` pipeline against the official `MiniMaxAI/MiniMax-H3` prompt writing guide identified five architectural breakdowns preventing stylized delivery:

1. **The LLM Prompt Writer and Rigid "Mechanical Skeleton" Are Inverted:**
   - Currently, the LLM prompt-writing node only produces three partial fields (`summary`, `detailed_description` starting directly at `[Shot 1]`, and `overall_soundscape`) with zero awareness of MiniMax-H3's full 6-section Ref2VA format, the four official `retention_analysis` markers, or the pre-`[Shot 1]` style opening contract.
   - Meanwhile, the rigid mechanical formatter hardcodes generic `subject_definitions:` stubs (`<Subject 1> is the person in <Picture 1>.`) and bare `retention_analysis:` stubs (`<Subject 1> (appears in [Shot 1]): fully_preserved.`), silently overriding user intent and instructing MiniMax-H3 to copy raw photo skin and lighting literally into stylized scenes.
2. **Contradictory Live-Action Inputs Are Actively Fed to the LLM:**
   - Live-action visual lines from `aesthetics.md` (`"Live-action everyday realism with natural location lighting, raw exposure, subtle digital grain"`) and live-action camera presets (`"Handheld 3/4 angled view"`) are handed directly to the LLM even during stylized runs, causing the LLM to echo contradictory live-action vocabulary.
   - Additionally, the existing episode compiler hardcodes `768x1344 16:9` (and single-clip / re-roll omit aspect ratio entirely), causing horizontal staging mismatches against vertical `9:16` renders.
3. **Realism LoRA Is Unconditionally Loaded and Forced On in Production Renders:**
   - Both `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`) and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`) unconditionally download Realism LoRA, wire it into the ComfyUI graph, unconditionally inject `r34l1sm`, and silently coerce `0.0` LoRA strength back to `0.75`.
4. **No Provenance Distinction Between Raw Photos and Already-Stylized Uploads:**
   - Uploaded person/prop references carry no awareness of whether they are unstylized real-world photographs (requiring identity-only scoping and `partially_preserved` restyling) or already-stylized images uploaded by the operator in the target style (eligible for `fully_preserved` retention).
5. **No First-Class Support for MiniMax-H3's Official Style Reference Role (`<Picture S>`):**
   - Although MiniMax-H3's official guide explicitly supports `<Subject N>` representing a visual style sourced from `<Picture S>` via `attribute_transfer`, `platodoom films` currently has no `Styles` library category, no `style` reference role, and falls back to misclassifying unrecognized visual reference kinds as background `set` environments.

### 1.3 Strict Scope Boundaries & Preserved Invariants
- **Single-Stage LLM Compilation (Zero Added Writer/Critic Hops):** Strictly `1` LLM call per episode compile, single-clip compile, or single-clip re-roll. MUST NOT re-introduce upstream Action Writer LLMs, Location Writer LLMs, rolling writer histories, or post-compile critic/rewrite LLM loops.
- **Zero Hacky Post-Hoc Band-Aids & Zero Random Prose-Policing Failures:** Contradictions MUST be eliminated at the **input source** and through clean structured LLM authoring—NOT via brittle regex prose rejection gates or hidden post-hoc text-rewriting hacks that cause random compile failures.
- **Photorealistic Gemini Ortho Portrait Pipeline Untouched:** The existing local Gemini frontal orthographic portrait preview/approve tool (`people` upload preprocessing) MUST remain strictly photorealistic-only and untouched. Pre-stylized character/prop portraits enter the library exclusively via direct operator upload (Method 1: operator uploads an image already created in the target style).
- **`{Custom Clip Builder}` Stays Inside the Active Channel:** No separate standalone "no-channel" tab or workspace mode is added; `{Custom Clip Builder}` continues operating inside the active channel while allowing per-episode style override and defaulting cleanly to Realism whenever no style is active.
- **One Visual Style Per Whole Episode:** Visual style and render profile are uniform across an entire episode (either an all-live-action episode on Realism LoRA, or an all-stylized episode on Base Zero-LoRA / Turbo). Mixed live-action + stylized clips within a single episode are explicitly out of scope.
- **Zero New Style LoRAs & Zero New Notebooks:** Stylized production renders execute on MiniMax-H3's existing base `ref2va` UNET weights (zero Realism LoRA, zero Turbo LoRA) through the existing tracked `MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`) and `MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`), preserving the 3 `{Direct Studio Notebook}` and 2 `{FIFO Batch Notebook}` architecture.
- **Preserved Subsystems (Zero Regression):** Live-action `knightcore` (`aesthetics.md`, 18-seed bank, 30-step Realism LoRA), Seed Bank Montage, Single-Clip Re-Roll, Verbatim bypass, Character Swap, `{Public TikTok-Style Website}` (website UI, backend API, and photorealistic website submissions), `{GCS Single Source of Truth}`, Google Drive 1-click Colab notebook sync, `{Web Delivery Packaging}`, and multi-backend compiler parity (`agy-local`, warm `qwen3.8-27b`, `gemini`) with zero silent fallbacks.

---

## 2. Authoritative External Interface: Official MiniMax-H3 Ref2VA Prompt & Model Contract

All prompt drafting, structural assembly, reference handling, and Colab execution behaviors MUST satisfy these verified primary-source MiniMax-H3 contracts:

### 2.1 Physical Model Constraints
1. **Raw Text + Dual Visual Injection (`Qwen3-VL-32B` + `H3-VisualVAE`):** Reference media tokens (`<Picture 1..K>`, `<Audio 1..M>`) are concatenated ahead of the raw prompt text without a chat wrapper. Every `<Picture i>` enters both the semantic vision encoder and `H3-VisualVAE`, packing pixel-space latents directly into DiT self-attention. Unstylized raw photographs therefore inject real skin and photographic lighting unless counterbalanced by identity-only scoping, `partially_preserved` / `attribute_transfer` retention, pre-stylized uploaded references, optional Style Reference `<Picture S>`, and `ref_image_size = "match"`.
2. **Guidance-Distilled Positive-Only Conditioning (`CFG = 1.0`, Zero Negative Branch):** MiniMax-H3 runs `BasicGuider` at `CFG = 1.0` with no negative prompt branch. Prohibitive negative wording (e.g., `"no photorealism"`, `"no live-action"`, `"no realistic skin"`) injects photorealistic concepts positively with no subtraction path; all style prose MUST use concrete positive medium-native descriptors.
3. **Realism LoRA Weight Dominance:** `fal/MiniMax-H3-Realism-People-LoRA` enforces photorealistic skin, lighting, and documentary motion through attention weights regardless of whether `r34l1sm` appears in the prompt. Stylized runs MUST unload/omit the Realism LoRA completely.
4. **Base Model Production Schedule vs. 8-Step Turbo Tradeoff:** Base `ref2va` inference at `20` or `30` steps (`res_multistep`, `beta` scheduler, `CFG = 1.0`, canonical `shift_video = 12.0`, `shift_audio = 3.0`) preserves crisp stylized geometry, flat shading, pixelated textures, and multi-reference adherence, whereas 8-step Turbo LoRA smooths fine stylized edges and weakens reference adherence.

### 2.2 Official 6-Section Ref2VA Prompt Structure (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`)
Every compiled Ref2VA prompt MUST contain six canonical lowercase sections in exact order:

1. **`subject_definitions:`**
   - Defines every reusable visible unit `<Subject 1..K>` (`1 <= K <= 9`) and audio reference `<Audio 1..M>` (`0 <= M <= 3`, `K + M <= 12`) on its own line, stating **what the label denotes, its reference role, and the main features to follow**, citing its source `<Picture N>` inside `<Subject N>` (never creating a standalone `<Picture N>` keyframe line for character, prop, set, or style references).
   - **Raw Photo Under Stylization:** Explicitly scopes `<Subject N>` to identity anchors only (recognizable face silhouette, hairstyle, build, outfit colors/distinctive traits) rather than photographic texture or camera quality.
   - **Already-Stylized Uploaded Character/Prop Reference:** Defines `<Subject N>` as the stylized character/prop from `<Picture N>`, preserving its appearance and existing stylized rendering treatment.
   - **Style Reference Image (`Styles` Tab):** Defines `<Subject S>` strictly as the visual rendering treatment of `<Picture S>` (form, shading, texture, color palette), explicitly noting that its depicted cast, objects, and layout are not target scene content (matching `Pika-H3-Flex` Example 7 and `VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §2.1–2.2).
   - **Voice Reference (`<Audio j>`):** Declares `<Audio j>` as the voice-timbre reference bound to `<Subject N> (Sx)` or the off-screen narrator `(Sx)` and its spoken language.

2. **`summary:`**
   - Single short English paragraph beginning with the exact bracketed task-type prefix (`[reference generation]`, or `[reference generation + audio reference]` when voice references are attached).
   - Includes `r34l1sm` **strictly and exclusively** when Realism LoRA is active (`realism_30step`); omits `r34l1sm` everywhere on all stylized Base runs and all Turbo runs.
   - Summarizes the main scene focus, participating `<Subject 1..K>` / `<Audio 1..M>` labels, and—for stylized runs—explicitly declares the target visual style (and `<Subject S>` visual-treatment relationship if a Style Reference image is attached).

3. **`retention_analysis:`**
   - One line per defined visual and audio label, strictly formatted as **`<label> (<scope>): <official_marker> - <concise explanation>`** (never bare marker stubs without an explanation, never speaker IDs `(Sx)`, never spoken dialogue).
   - Official fixed English visual markers (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §4.1), chosen strictly within the reference role established in `subject_definitions:`:
     - **`fully_preserved`**: Defined role and features are kept intact — used for live-action photorealistic subjects/props, and for **already-stylized** uploaded character/prop references matching the active target style. MUST NOT be applied to an unstylized raw photograph when a non-photorealistic style is active.
     - **`partially_preserved`**: Referenced content is retained while defined characteristics change — primary marker for a **raw photograph** of a person, prop, or set being transformed into a non-photorealistic style (explanation explicitly states what identity/silhouette/layout anchors are kept and how materiality/geometry/shading transform into the target medium).
     - **`attribute_transfer`**: Specific referenced characteristics are extracted and applied onto the target scene or another identifiable target subject — **mandatory marker for attached Style Reference images (`<Subject S>`)** (transferring stylized form, shading, texture, and color treatment without copying cast or layout), and available when the operator's prompt explicitly asks to transfer a specific trait (such as an outfit, texture, or identity) onto a distinct target.
     - **`weak_reference`**: Only broad similarity in style, category, composition, or atmosphere is retained — available when the operator's prompt explicitly asks to use a reference purely as loose atmospheric or compositional inspiration.
   - Official audio marker for voice references: **`reference - ...`** (never `fully_copy` for voice-timbre cloning).
   - Shot scope (`appears in [Shot 1]`, `appears in [Shot 1], [Shot 2]`, etc.) reflects the actual shots in `detailed_description:` where each subject appears.

4. **`detailed_description:`**
   - **Dedicated Pre-`[Shot 1]` Style Opening Line (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §5.2):** Establishes the target visual style in **1–2 plain English sentences on its own line immediately above `[Shot 1]`** (separated by a newline, never buried inside `[Shot 1]`). When a Style Reference `<Subject S>` is attached, explicitly binds the video's visual treatment to `<Subject S>` alongside the medium description.
   - **Medium-Native Shot Prose:** Begins with `[Shot 1]` (no timestamp; subsequent cuts `[Shot N] At MM:SS.mmm, ...` only if multi-shot cuts exist). Every visual descriptor—character surfaces/geometry, props, setting textures, lighting model, motion cadence, and camera perspective/movement—belongs natively to the requested visual medium using positive-only English.
   - **Zero Contradictory Live-Action Leakage:** When a non-photorealistic style is active, live-action visual aesthetics (`"Live-action everyday realism"`, `"natural location lighting"`, `"raw exposure"`, `"subtle digital grain"`) and live-action camera phrasing (`"Handheld"`) are absent.

5. **`overall_soundscape:`**
   - 1–4 sentences summarizing continuous environmental ambience and diegetic physical sound effects congruent with the scene and visual medium; zero spoken `<d>` dialogue duplication and zero `r34l1sm`.

6. **`non_diegetic_music:`**
   - Locked to `N/A` when `external_bed_only` music mode is active; describes concrete instrumentation, tempo, and dynamics when `native_music_allowed` is enabled.

---

## 3. Revisited Responsibility Split: LLM Prompt Writer vs. Thin Structural Wrapper

To honor MiniMax-H3's official semantics without brittle boilerplate or random compile failures, the prompt compilation pipeline MUST enforce a strict separation between **semantic authoring** (owned by the LLM) and **thin structural assembly & technical contract verification** (owned deterministically by the application):

### 3.1 Responsibilities of the LLM Prompt-Drafting Node (Semantic Owner)
Across **all three Ref2VA compilation entrypoints** (**Episode Compilation**, **`{Custom Clip Builder}` Single-Clip Compilation**, and **Single-Clip Re-Roll**) and **all three compiler backends** (`agy-local`, warm `qwen3.8-27b`, `gemini`):

1. **Contradiction-Free Prompt Inputs (Root-Cause Fix):**
   - **Active Visual Style Context:** Always supply the resolved visual style (photorealistic default vs. preset or custom plain-English style) explicitly to the LLM.
   - **Selective `aesthetics.md` Conditioning:** When a non-photorealistic visual style is active, withhold/supersede live-action visual look/lighting directives from `channels/<cid>/aesthetics.md` while retaining non-visual channel motion/physics and sound DNA. When photorealistic default is active, supply `aesthetics.md` untouched.
   - **Medium-Neutral Camera Intent:** When a non-photorealistic visual style is active, translate live-action camera presets (e.g., `"Handheld 3/4 angled view"`) into medium-neutral spatial framing/movement intent (e.g., `"3/4 angled view with natural depth across the scene"`) rather than passing literal `"Handheld"` phrasing to the LLM.
   - **Truthful Aspect Ratio:** Supply the actual target aspect ratio and dimensions (`9:16` `768×1344` / `544×960` or `16:9` `1344×768` / `960×544`) to the LLM across Episode Compilation, Single-Clip Compilation, and Single-Clip Re-Roll (eliminating the existing hardcoded `768x1344 16:9` mismatch).
   - **Explicit Per-Slot Role & Provenance Context:** For every attached visual slot `<Picture 1..K>` (`<Subject 1..K>`) and voice slot `<Audio 1..M>`, inform the LLM of:
     - Slot index and entity role (`person`, `prop`/`weapon`/`vehicle`, `set`, or `style`),
     - For `person` / `prop` / `weapon` / `vehicle` under a non-photorealistic style: whether the image is a **raw real-life photograph** (needs identity-only scoping + `partially_preserved` restyling) or an **already-stylized upload matching the target style** (eligible for `fully_preserved`),
     - For `style` (`<Picture S>`): strictly a **Style Reference** providing visual rendering treatment via `attribute_transfer` (cast/objects/layout excluded from target scene content).
2. **Official MiniMax-H3 Syntax Instruction & Full Semantic Authoring (1 Single Structured Call):**
   - The LLM system instructions MUST teach the official MiniMax-H3 Ref2VA 6-section specification directly: `<Subject N>` role scoping, all four official visual retention markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) + audio `reference` marker, mandatory `- <explanation>` phrasing, dedicated pre-`[Shot 1]` positive-only style opening, shot/camera/dialogue conventions, and soundscape separation.
   - In a **single structured JSON response** per request, the LLM authors the semantic content of:
     - **`subject_definitions`** (per-slot natural definitions matching role & provenance),
     - **`summary`** (scene focus, participating labels, and visual medium),
     - **`retention_analysis`** (per-slot shot scope, chosen official marker, and concise explanation aligned with user intent and reference provenance),
     - **`style_opening`** (1–2 positive sentences establishing the visual style to sit immediately above `[Shot 1]`),
     - **`detailed_description`** (chronological `[Shot 1]` ... medium-native positive-only prose),
     - **`overall_soundscape`**, and (when native music is enabled) **`non_diegetic_music`**.

### 3.2 Responsibilities of the Thin Structural Assembly Wrapper ("Mechanical Skeleton")
The deterministic formatting layer MUST stop overriding the LLM's semantic `subject_definitions` and `retention_analysis` with hardcoded generic stubs. Instead, it performs strictly mechanical assembly and hard technical invariant checks:

1. **Canonical 6-Section Header & Layout Assembly:**
   - Emits the exact 6 lowercase headers in strict MiniMax-H3 order: `subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`, `overall_soundscape:`, `non_diegetic_music:`.
   - Places `style_opening` cleanly on its **own dedicated line immediately above `[Shot 1]`** inside `detailed_description:` (separated by a newline; never prepending `[Shot 1]` ahead of the style opening).
   - Prepends the exact bracketed task-type prefix (`[reference generation]` or `[reference generation + audio reference]`) on `summary:`.
   - Inserts `r34l1sm` on `summary:` **strictly and exclusively** when Realism LoRA is active (`use_realism_lora == true`); guarantees zero `r34l1sm` anywhere in any section when `use_realism_lora == false`.
   - Locks `non_diegetic_music: N/A` whenever `external_bed_only` music mode is active.
2. **Deterministic Slot Integrity & Official Marker Hygiene (Zero Random Prose Rejections):**
   - Normalizes reference label formatting (`<Subject 1..K>`, `<Picture 1..K>`, `<Audio 1..M>`) and guarantees 100% slot bijection (`0` ghost references, `0` out-of-range slot indices).
   - Verifies each `retention_analysis:` line uses a valid official MiniMax-H3 marker (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference` for visuals; `reference` for voice-timbre audio), contains a non-empty `- <explanation>` clause, and contains zero speaker IDs `(Sx)`.
   - Verifies that an unstylized raw photograph under a non-photorealistic style is never emitted as `fully_preserved`, and that an attached Style Reference `<Subject S>` uses `attribute_transfer`.
   - **Zero Fragile Keyword-Blacklist Failures:** MUST NOT implement brittle regex bans over creative prose that cause random compile failures on valid LLM sentences. Contradictions are prevented cleanly at the LLM input boundary.
3. **Verbatim Mode (Zero-LLM) Envelope Assembly:**
   - When Verbatim mode is active (`0` LLM calls, `<= 10 ms`), the thin structural wrapper constructs truthful, role- and provenance-aware `subject_definitions:` and `retention_analysis:` lines (with explicit `- <explanation>` clauses rather than bare stubs), places the active style opening cleanly **above** `[Shot 1]` (never burying it behind a forced leading `[Shot 1]` prefix), wraps the operator's verbatim scene prose at `[Shot 1]`, and enforces strict `r34l1sm` hygiene.

---

## 4. Desired Operator Flows & UI Behavior in `platodoom films`

### 4.1 Visual Style Definition (Channel Default + Per-Episode Override)
1. **Channel Default Visual Style:**
   - Each Ref2VA channel persists an optional default visual style in its channel settings (`channel.json` and local channel preferences).
   - `knightcore` defaults to **Photorealistic (Default — Realism LoRA)**. Any newly created or updated channel may save a default style (or leave blank to default to Photorealistic Realism).
2. **Per-Episode Style Override (Whole-Episode Scope):**
   - Inside the Ref2VA Episode Studio (covering both **Episode / Montage Composer** and **`{Custom Clip Builder}`** inside the active channel), the operator sees a clean Visual Style selector applying to the **entire episode**:
     - **Built-in Starter Dropdown:** Includes starter presets such as `Photorealistic (Default)`, `Low-Poly PS2 3D CG`, and `Claymation Stop-Motion` (plus a `Custom...` selection).
     - **Freeform Plain-English Style Text Box:** Allows typing any custom visual style description (e.g., `"early-2000s PS2 low-poly 3D cutscene with flat vertex shading and crunchy textures"`, `"1990s hand-inked 2D cel anime"`). Leaving the style empty / selecting `Photorealistic (Default)` resolves cleanly to standard photorealistic live-action Realism LoRA.
     - **Explicitly No Custom Preset Saving UI:** No "Save Preset" CRUD workflow is required.
   - **Re-Roll Continuity:** Re-rolling a single clip inherits the episode's active visual style so re-rolling a stylized clip never silently reverts it to live-action prose.
3. **Automatic Base-Model Routing & `20` vs `30` Step Selection:**
   - **Auto-Switch With Visible Badge:** Whenever a non-photorealistic visual style is active—even if the channel's sticky profile is `30-Step Realism LoRA`—the UI automatically switches the active episode's production render path to **Base Model (Zero Realism LoRA)** and displays a clear, unmistakable badge (e.g., `Base Model · Zero Realism LoRA · Stylized`).
   - **Direct `20` vs `30` Step Control in UI:** When the Base (Zero Realism LoRA) production profile is active, the UI provides a direct **`20` steps vs. `30` steps** selector (defaulting to `30` steps for maximum crispness, with `20` steps available for faster rendering). The chosen step count is persisted in the episode manifest and honored verbatim by both Colab notebooks.
   - **Fast Draft Turbo Option:** The operator may still choose `8-Step Turbo LoRA` for rapid stylized drafts (Realism LoRA OFF, zero `r34l1sm`); when combined with a non-photorealistic style, the UI displays a clear non-blocking advisory noting that 8-step Turbo softens fine stylized geometry/textures compared to 20–30 step Base rendering.
   - **Photorealistic Default Unchanged:** When `Photorealistic (Default)` is active (or no style is specified), the run executes on `30-Step Realism LoRA` (at `0.75` strength + `r34l1sm`) or operator-selected `8-Step Turbo LoRA` identically to today.

### 4.2 Reference Image Handover (Way A + Way B Within `1..9` Visual Cap)
1. **Way A — Uploaded Pre-Stylized Character & Prop References (Method 1 Only):**
   - **Existing Gemini Ortho Portrait Generator Untouched:** Uploading a real photo to `People` with orthographic preprocessing ON continues running the existing photorealistic full-color frontal portrait preview/approve flow unchanged.
   - **Upload-Time Provenance Tagging (`Already stylized`):** When uploading an image directly as-is to `People` or `Assets`, the operator can optionally check **"Already stylized"** (and optionally enter a short style label, e.g., `"low poly"`). This provenance (`raw_photo` default vs. `stylized` + optional style label) is stored in GCS custom object metadata on the uploaded file and returned in Reference Library listings with zero additional GCS roundtrips.
   - **Per-Clip Provenance Toggle:** On every attached person/prop reference chip inside a stylized clip/episode, the UI displays its resolved provenance (`Raw photo → restyle` vs. `Already in target style → keep as-is`, automatically defaulting to `Raw photo → restyle` if the saved style label doesn't match the active episode style or is unset) and lets the operator flip it in one click before compiling.
2. **Way B — Dedicated `Styles` Tab (`refs/styles/`) for Style Reference Images (`<Picture S>`):**
   - **Reference Library `Styles` Tab:** Add a dedicated **`Styles`** tab alongside `People`, `Scenes`, `Assets`, `Videos`, and `Voices`, backed by `refs/styles/` in `{GCS Single Source of Truth}` (supporting upload, list, thumbnail/media preview, and delete with existing image magic-byte validation and size caps).
   - **Clip/Episode Picker `Styles` Tab:** Add a **`Styles`** tab in the visual reference picker alongside `People`, `Assets`, and `Sets`.
   - **Fixed Strong Style Transfer (`attribute_transfer`):** Every attached Style Reference image consumes `1` slot of MiniMax-H3's hard `1..9` visual reference ceiling (`<= 12` combined visual + voice), is bound as `<Subject S>` strictly for visual rendering treatment, and always uses `attribute_transfer` (no Strong vs. Loose UI toggle).

### 4.3 Colab Rendering Truthfulness (`{Direct Studio Notebook}` & `{FIFO Batch Notebook}`)
1. **Unified Zero-LoRA Base Production Path:**
   - Both `MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`) and `MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`) MUST honor the Base Zero-LoRA production profile (`use_realism_lora == false`, `steps == 20` or `30`, `res_multistep`, `beta` scheduler, `CFG = 1.0`, canonical `shift_video = 12.0`, `shift_audio = 3.0`):
     - **No `LoraLoaderModelOnly` node** attached to the ComfyUI graph (neither Realism LoRA nor Turbo LoRA).
     - **Zero `r34l1sm` trigger injection** into the clip prompt (and defense-in-depth stripping if ever absent Realism LoRA).
     - **Zero `0.0 -> 0.75` strength coercion:** Explicit boolean `use_realism_lora` governs LoRA attachment; `realism_lora_strength == 0.0` is never coerced to `0.75` during staging or notebook execution.
     - **Truthful `ref_image_size`:** Uses `"match"` whenever any raw photo is being restyled (preventing high-res raw pixel dominance); allows `"max"` when all attached character/prop references are already in the target style and high detail fidelity is selected.
     - **Style Reference Asset Resolution:** Both notebooks' GCS asset path resolvers MUST resolve `refs/styles/<filename>` cleanly without falling back to `channels/<cid>/sets/`.
2. **Zero Realism LoRA Bytes Downloaded When Unused:**
   - In `MiniMax_H3_Episode_Engine.ipynb`, the notebook MUST resolve the target `episode.json` manifest (or stamped profile requirement) **before** downloading Realism LoRA weights so stylized Base episodes download **`0` Realism LoRA bytes**.
   - In `MiniMax_H3_Episode_Batch.ipynb`, the warm FIFO drainer MUST NOT unconditionally download Realism LoRA at boot if queued jobs do not require Realism LoRA; if a photorealistic `realism_30step` job arrives later during the same warm session, it downloads Realism LoRA on-demand right before rendering that job (consistent with existing conditional Turbo LoRA download behavior).
3. **Preserved Photorealistic & Website Jobs:**
   - Standard live-action episodes (`use_realism_lora == true`) continue executing identically on `realism_30step` (`0.75` strength + `r34l1sm`), and website Custom Scene batch jobs continue rendering untouched.

---

## 5. Operational & Performance Budgets

All operational budgets are grounded in empirical measurement of the live `platodoom-cli` runtime (`365.5 ms` measured local import cold boot) and Colab GPU physics:

| Subsystem / Operation | Mandatory Operational Budget | Enforcement / Isolation Boundary |
|---|---|---|
| **Local `platodoom films` Cold Boot** | `<= 500 ms` total (current baseline `365.5 ms`; style presets, schema, and `Styles` category overhead `<= 10 ms`) | Pure stdlib on hot startup path; zero eager ML, Pillow, or cloud SDK imports. |
| **Ref2VA Prompt-Drafting LLM Call Count** | Strictly **`1` LLM call** per episode compile / single-clip compile / re-roll (`0` extra writer, critic, or hidden retry hops) | Must complete inside existing wall-clock timeouts (`<= 95 s` episode, `<= 55 s` single clip / re-roll, `<= 45 s` Gemini direct compile). |
| **Verbatim Envelope & Style Preset Resolution** | `<= 10 ms`, `0` LLM calls, `0` network roundtrips | Deterministic local resolution prior to preview or publish. |
| **Reference Provenance Listing Overhead** | `0` extra GCS `head_object` roundtrips per reference item | Provenance (`raw_photo` / `stylized` + optional style label) stored in GCS object custom metadata and returned directly by bucket listing. |
| **MiniMax-H3 Hard Reference Caps (Per Clip)** | `1..9` visual refs (including `Styles` `<Picture S>`), `0..3` voice refs (`<= 15.0 s` total duration), `<= 12` combined total | Hard HTTP `400` fail-fast prior to LLM invocation or Colab staging. |
| **Colab Zero-LoRA Base Production Execution** | `0` Realism LoRA bytes downloaded when unused; `~5.5–6 min/clip` at `20` steps or `~8–9 min/clip` at `30` steps on A100 bf16; `<= 3.0 s` parallel GCS ref fetch | Existing per-clip write-ahead GCS checkpointing, `ifGenerationMatch` CAS catalog updates, and zero-idle `runtime.unassign()` preserved untouched. |
| **Multi-Backend Parity** | Identical official 6-section Ref2VA contract across `agy-local`, warm `qwen3.8-27b`, and `gemini` | Zero silent backend fallbacks; unavailable/unauthenticated backend fails fast with actionable error. |

---

## 6. Edge Cases, Invalid Inputs & Deterministic Failure Modes

1. **Blank / Whitespace Style Override on Channel With Saved Default Style vs. Photorealistic Channel:**
   - If the operator explicitly chooses `Photorealistic (Default)` to override a stylized channel for one episode, the episode compiles and renders as photorealistic live-action (`realism_30step` + `r34l1sm`).
   - If no style is configured on the channel and no style is entered on the run, the system cleanly defaults to photorealistic live-action (`realism_30step` + `r34l1sm`) and emits a photorealistic style opening (never a blank line above `[Shot 1]`).
2. **Visual Reference Cap Overflow When Adding a Style Reference (`9` Visuals + `1` Style Ref = `10`):**
   - Fails fast with HTTP `400` (`CLIP_LIMIT_EXCEEDED` / `REF_CONTEXT_OVERFLOW`) before calling the LLM or staging Colab, explicitly stating that Style Reference images count toward MiniMax-H3's `9`-visual ceiling.
3. **Style Reference Attached Without Any Character/Prop/Set (`1` Visual Ref Total):**
   - Valid in `{Custom Clip Builder}` (`1 <= K <= 9`): `<Subject 1>` is bound to `<Picture 1>` strictly as a visual-treatment style exemplar via `attribute_transfer`, and the compiler MUST NOT hallucinate `<Subject 2>`.
4. **Style Reference Attached While Episode Style Is Photorealistic:**
   - If the operator attaches a Style Reference image from `Styles` while leaving the text style blank/default, attaching a Style Reference image itself signals a stylized run (automatically switching off Realism LoRA with a clear UI badge and binding `<Subject S>` via `attribute_transfer`), rather than silently fighting the Style Reference with Realism LoRA weights.
5. **Reusing an Already-Stylized Upload Under a Different Target Style:**
   - If `alice_lowpoly.png` is tagged `stylized (low poly)` in GCS metadata and the operator selects it inside a `Claymation` episode, the UI defaults its per-clip provenance to `Raw photo / different style → restyle` (`partially_preserved`) rather than `fully_preserved`, while allowing the operator to override the toggle explicitly.
6. **Invalid Step Count for Base Zero-LoRA Profile:**
   - API accepts strictly valid integer steps (`20` or `30` via UI selector; bounded integer validation on API) and fails fast with HTTP `400` (`INVALID_RENDER_PROFILE`) on invalid/non-positive values.
7. **Changing Episode Visual Style After Drafting Clips in `{Custom Clip Builder}`:**
   - Because visual style is uniform across a whole episode, if the operator changes the episode visual style after clips have already been compiled under a different style, the UI clearly flags stale clips that need re-compilation/re-roll (or confirms before clearing/re-aligning) rather than silently publishing clips with mismatched `r34l1sm` triggers or contradictory prompts.
8. **Legacy `episode.json` Manifests & Unmigrated Channels:**
   - Existing published `episode.json` manifests and `channel.json` documents lacking visual-style, step-count, or provenance fields MUST deserialize seamlessly as standard photorealistic live-action (`realism_30step` / `turbo_8step`, `raw_photo`, `ref_image_size = "match"`) with zero backwards-compatibility breakage.
9. **Genuine Upstream / Backend Failures (Deterministic Fail-Fast):**
   - Missing `agy` binary, unauthenticated/invalid Gemini API key (`401`/`402`/`403`), offline warm `qwen3.8-27b`, network timeout, or empty/unparseable JSON response fails fast with an explicit structured HTTP `4xx`/`5xx` diagnostic envelope and zero silent fallback to another backend or corrupted prompt.

---

## 7. Feasibility Alignment & Active Pushback Record

All architectural tensions uncovered during pre-specification codebase audit and operator review are resolved cleanly in this specification:

1. **LLM vs. Mechanical Skeleton Split Re-Architected:** Hardcoding `subject_definitions:` and bare `retention_analysis:` markers in Python contradicted MiniMax-H3's official prompt semantics (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`). Shifting semantic ownership to the single-call LLM (with clean contradiction-free inputs) while shrinking Python to thin structural formatting eliminates both robotic `fully_preserved.` overrides and fragile regex-policing compile failures.
2. **Whole-Episode Style Uniformity Eliminates Mixed-LoRA Complexity:** Locking visual style at the whole-episode level keeps manifest validation, Colab launch staging, and both Colab notebooks cleanly deterministic with zero mixed-profile conflict traps.
3. **Method-1-Only Pre-Stylized Portraits Protects Gemini Ortho Gates:** Leaving the existing Gemini frontal portrait tool photorealistic-only avoids clashing with its strict full-color chroma and single-island topology gates while still delivering Way A via direct stylized uploads + GCS provenance metadata.
4. **ComfyUI Base Shift Schedule Confirmed:** Primary-source verification of ComfyUI's `ModelSamplingMiniMaxH3` / `MiniMaxH3SigmaShift` confirmed its native defaults are `shift_video = 12.0` and `shift_audio = 3.0`, aligning cleanly with zero-LoRA base production graphs.
5. **Conditional Realism LoRA Download Solves Both Direct & Warm Batch Lifecycles:** Discovering the episode manifest before downloading Realism LoRA in `{Direct Studio Notebook}` and downloading Realism LoRA lazily on-demand in `{FIFO Batch Notebook}` satisfies the `0`-byte unused download budget without breaking warm batch sessions that later claim photorealistic jobs.

---

## 8. Measurable `{correct required outputs}` & `{sufficient}` Verification Criteria

The implementation shall be judged `{sufficient}` and meeting `{correctness}` + `{functionality}` under [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) ONLY when ALL of the following observable outputs are empirically verified:

1. **Official 6-Section Stylized Prompt Output (All 3 Compilers & Entrypoints):**
   - Compiling a stylized clip/episode (e.g., `"low poly"` PS2 3D CG) with a raw person photo `<Picture 1>` and an optional Style Reference `<Picture 2>` across Episode Compile, `{Custom Clip Builder}`, and Single-Clip Re-Roll produces:
     - Exact 6 lowercase headers in canonical order (`subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`, `overall_soundscape:`, `non_diegetic_music:`).
     - Semantic, LLM-authored `subject_definitions:` scoping `<Subject 1>` to identity anchors from `<Picture 1>` and `<Subject 2>` strictly to the visual rendering treatment of `<Picture 2>` (excluding its cast/layout).
     - `summary:` beginning with `[reference generation]` (or `[reference generation + audio reference]`), containing **zero** `r34l1sm`, and explicitly stating the target style (and `<Subject 2>` link).
     - Semantic, LLM-authored `retention_analysis:` using official markers with explicit `- <explanation>` clauses: `<Subject 1> (appears in [Shot 1]): partially_preserved - ...` (or `fully_preserved - ...` ONLY when `<Picture 1>` is marked already in target style) and `<Subject 2> (appears in [Shot 1]): attribute_transfer - ...`, with zero bare marker stubs and zero `(Sx)` speaker IDs.
     - `detailed_description:` placing a 1–2 sentence positive-only visual style opening on its **own dedicated line immediately above `[Shot 1]`**, followed by medium-native positive prose inside `[Shot 1]` with zero live-action `aesthetics.md` / `"Handheld"` leakage and true `9:16` / `16:9` aspect framing.
     - Verbatim mode places the active style opening cleanly above `[Shot 1]` with role- and provenance-aware `subject_definitions:` and `retention_analysis:` lines and zero `r34l1sm`.
2. **Zero-Regression Live-Action `knightcore` & Photorealistic Default:**
   - Compiling a `knightcore` episode (or any run with no style set) produces `r34l1sm` in `summary:`, `fully_preserved - ...` person retention, live-action `aesthetics.md` look/camera prose, 18-seed bank behavior, and `realism_30step` execution (`0.75` strength).
   - Existing Gemini photorealistic frontal ortho preview/approve flow, Character Swap, and `{Public TikTok-Style Website}` operate identically with zero regressions.
3. **Reference Library `Styles` Tab & Provenance Persistence:**
   - Uploading an image to `Styles` stores it under `refs/styles/` in GCS, renders it in the `Styles` library tab and clip picker, passes GCS preflight validation, and resolves cleanly in both Colab notebooks.
   - Uploading an as-is image to `People` / `Assets` with **"Already stylized"** checked persists provenance metadata on the GCS object, displays truthfully on reload with `0` extra `head_object` calls, and supports per-clip toggling in the UI.
4. **Colab Zero-LoRA Base Execution & `20`/`30` Step Fidelity:**
   - Selecting a non-photorealistic style auto-switches to Base Model (Zero Realism LoRA) with visible UI badge and selectable `20` vs `30` steps.
   - Both `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` generate a ComfyUI workflow with **zero** `LoraLoaderModelOnly` node, **zero** `r34l1sm` in the submitted prompt, exact `20` or `30` steps (`res_multistep`, `beta`, `CFG = 1.0`, `shift_video = 12.0`, `shift_audio = 3.0`), truthful `ref_image_size`, and **`0` Realism LoRA bytes downloaded** when no Realism LoRA clip is rendered.
5. **Live End-to-End Visual Verification & Hard Cap Enforcement:**
   - Live Colab render of a `"low poly"` test episode on Base (Zero Realism LoRA) visibly renders unmistakably in low-poly 3D CG (both with already-stylized upload and with raw photo + `partially_preserved` / optional Style Reference), while a live control `knightcore` episode retains its gritty Realism LoRA look.
   - Cold boot remains `<= 500 ms`; submitting `> 9` visual refs (including `Styles`), `> 3` voice refs (`> 15.0s`), `> 12` combined refs, or unavailable backends returns explicit HTTP `4xx`/`5xx` diagnostic errors with zero silent fallback.
