# Refined Specification (Auto-Bridged Stage 1 for Run `20261223T152642-466-xr1p`)

## Active FS-028 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261223T152642-466-xr1p/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261223T152642-466-xr1p/architecture-and-dag.md`) across all sections of `functional_specification_028.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-028 backend/UI/notebook edits, `RUNTIME_BUNDLE_MANIFEST` sync, live browser verification of `platodoom films`, and isolated unit/integration tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261223T152642-466-xr1p` for human review and live Colab visual verification before merging.

## FS-028 Governance, Official MiniMax-H3 Prompt Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain terms (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`). Fix architectural root causes directly; reject band-aid regex prose rejectors, silent `0.0 -> 0.75` fallbacks, or silent backend switches.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-028 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/batch_queue.py`, `platodoom/gcs_storage.py`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, any new helper module under `platodoom/` kept synced in `RUNTIME_BUNDLE_MANIFEST` across `platodoom/bundle.py`, `bin/platodoom.mjs`, and `tests/test_fs015_local_control_plane.py`, plus focused tests).
- **Mandatory FS-028 Functional & Operational Contracts (Sections 2–8):**
  1. **Revisited LLM vs. Thin 6-Section Structural Wrapper Split (§2–§3):** Teach the single-call LLM prompt-writing node MiniMax-H3's official Ref2VA 6-section specification (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` + `Pika-H3-Flex` Example 7) so it authors the semantic content of `subject_definitions`, `summary`, `retention_analysis` (all 4 official visual markers `fully_preserved`/`partially_preserved`/`attribute_transfer`/`weak_reference` + audio `reference` + mandatory `- <explanation>` clauses + accurate shot scopes), dedicated pre-`[Shot 1]` `style_opening` (1–2 positive plain-English sentences), `detailed_description`, `overall_soundscape`, and (when native music is enabled) `non_diegetic_music` in strictly **`1` LLM call** (`0` extra writer/critic/hidden-retry hops). Shrink the deterministic wrapper (`format_ref2va_prompt`) to canonical 6-header assembly, placing `style_opening` on its own dedicated line immediately above `[Shot 1]` (including Verbatim mode — fix Verbatim's leading `[Shot 1]` collision), `[reference generation]` / `+ audio reference` prefix, strict `r34l1sm` inclusion ONLY when `use_realism_lora=True`, locking `non_diegetic_music: N/A` when external bed is active, and deterministic slot/marker integrity. STOP overwriting LLM-authored `subject_definitions` and `retention_analysis` with hardcoded stubs. Zero fragile prose-blacklist rejection hacks that cause random compile failures.
  2. **Contradiction-Free Inputs at the Source (§3.1):** When a non-photorealistic style is active, withhold/supersede live-action visual `Look & Lighting` lines from `aesthetics.md` (preserving motion/physics and sound DNA), translate `"Handheld"` camera presets into medium-neutral framing/angle intent, pass explicit per-slot role + provenance (`raw_photo` vs `stylized` vs `style`), and pass the true active aspect ratio (`9:16` or `16:9`) across Episode Compile, Custom Clip Builder, and Single-Clip Re-Roll (fixing the live hardcoded `768x1344 16:9` defect).
  3. **Whole-Episode Visual Style, Channel Default & UI Controls (§4.1):** Keep `{Custom Clip Builder}` inside the active channel (no standalone tab). Persist optional channel default visual style in channel settings (`knightcore` stays Photorealistic default); allow whole-episode visual style override via a **starter dropdown** (`Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + **freeform plain-English style box** (explicitly NO Save Custom Preset CRUD UI). Whenever no style is set, default cleanly to Photorealistic Realism LoRA. Auto-switch stylized episodes to the **Base Model (Zero Realism LoRA)** production profile with a prominent visible UI badge and an in-UI **`20` vs `30` steps** selector (default `30`). Allow `8-Step Turbo LoRA` stylized drafts (zero Realism LoRA, zero `r34l1sm`) with a clear non-blocking advisory. Preserve style across Single-Clip Re-Roll and flag stale clips cleanly if the user changes episode style mid-draft.
  4. **Way A (Uploaded Pre-Stylized Provenance) + Way B (Dedicated `Styles` Tab) (§4.2):**
     - **Way A (Method 1 Only):** Leave `platodoom/person_ortho.py` and the Gemini photorealistic ortho preview flow **100% untouched**. On direct as-is uploads to `People` / `Assets`, allow marking `Already stylized` (+ optional style label), persisted in GCS custom object metadata (returned by bucket listings with `0` extra `head_object` calls), plus a 1-click per-clip toggle (`Raw photo -> restyle` vs `Already in target style -> keep as-is`, automatically falling back to restyle when saved style label differs from active episode style).
     - **Way B (`Styles` Tab):** Add a dedicated `Styles` tab in both Reference Library and visual reference picker backed by `refs/styles/` in GCS (upload, list, thumbnail/media, delete, manifest validation, GCS preflight, and notebook asset resolution). Every attached Style Reference counts toward MiniMax-H3's hard `1..9` visual (`<= 12` mixed total) ceiling, is bound as `<Subject S>` strictly for visual treatment (never cast/layout), and always uses `attribute_transfer` (no Strong vs. Loose toggle). Attaching a Style Reference while text style is blank also triggers Base Zero-LoRA mode cleanly.
  5. **Colab Zero-LoRA Truthfulness & `0`-Byte Unused Realism LoRA Download (§4.3):** Reuse tracked `notebooks/MiniMax_H3_Episode_Engine.ipynb` and `notebooks/MiniMax_H3_Episode_Batch.ipynb` (zero extra notebooks). For stylized Base episodes (`use_realism_lora=False`), omit `LoraLoaderModelOnly` completely, never inject `r34l1sm`, honor exact `20` or `30` steps (`res_multistep`, `beta`, `CFG=1.0`, canonical `shift_video=12.0`, `shift_audio=3.0`), fix ALL `realism_lora_strength or 0.75` / `<= 0.0 -> 0.75` falsy coercions across `platodoom/films_colab.py` and both notebooks, support `ref_image_size` (`match` for raw photos being restyled; `max` when all character/prop refs are already stylized), and resolve `refs/styles/<name>` cleanly. Discover the episode manifest BEFORE downloading Realism LoRA in `MiniMax_H3_Episode_Engine.ipynb`, and download Realism LoRA lazily on-demand in `MiniMax_H3_Episode_Batch.ipynb` so stylized runs download **`0` Realism LoRA bytes**.
- **Runtime Verification Hygiene:** Measure cold boot (`<= 500 ms` across `platodoom.films`, `platodoom.channels`, `platodoom.episode_compiler`), run real isolated unit/integration tests covering all 3 compiler entrypoints, Verbatim mode, Re-Roll, `Styles` CRUD + cap enforcement, GCS provenance metadata, legacy manifest deserialization, and both notebooks' generated ComfyUI graph + download-order logic, AND boot the real local `platodoom films` HTTP server in an isolated temp home and verify the new UI controls via scoped `playwright` MCP (`0` JS console errors, live DOM interaction). Close the browser and stop any temp server cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/rsi/`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, or stock `.sandcastle/*.md` files.

## Seed Specification (`functional_specification_028.md`)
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


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 028

**Run ID:** `20261223T152642-466-xr1p`  
**Branch:** `agent/codebase-mapper-20261223T152642-466-xr1p`  
**Target Specification:** `functional_specification_028.md` (Official MiniMax-H3 Ref2VA Prompt Architecture, Style-Aware LLM Authoring, Reference Provenance, `Styles` Tab & Zero-Realism-LoRA Base Delivery in `platodoom films`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape, Entry Points & Runtime Configuration

### 1.1 Active Workspace Layout (In-Scope Surfaces)

```text
platodoom-cli/
├── bin/platodoom.mjs                         # Node CLI wrapper, hermetic .platodoom/runtime bootstrapper & RUNTIME_BUNDLE_MANIFEST copy
├── channels/
│   └── knightcore/aesthetics.md              # Built-in knightcore visual/motion/sound aesthetics markdown
├── notebooks/
│   ├── MiniMax_H3_Episode_Engine.ipynb       # {Direct Studio Notebook} (Production 30-Step Realism -> extend for Base Zero-LoRA 20/30-step)
│   ├── MiniMax_H3_Episode_Batch.ipynb        # {FIFO Batch Notebook} (Warm queue/episodes/ drainer -> extend for Base Zero-LoRA + lazy Realism LoRA)
│   └── MiniMax_H3_Prompt_Lab_Turbo8.ipynb    # {Direct Studio Notebook} (8-Step Turbo fast draft -> add refs/styles/ resolution + ref_image_size)
├── platodoom/
│   ├── cli.py                                # Main Python CLI dispatcher (`platodoom films` -> platodoom.films.run_films_cli)
│   ├── config.py                             # DEFAULT_USER_CONFIG_SCHEMA & ~/.platodoom/config.json atomic persistence
│   ├── bundle.py                             # Authoritative Python RUNTIME_BUNDLE_MANIFEST & digest verification
│   ├── gcs_storage.py                        # Pure-stdlib GCS JSON API v1 client (FilmsGCSStore), OCC CAS, custom metadata, web packaging
│   ├── channels.py                           # Render profile registry, Ref2VA formatter/validator, manifest validator, ChannelGCSStore
│   ├── episode_compiler.py                   # Single-stage Ref2VA prompt compiler (Episode/Montage, Custom Clip, Re-Roll, Verbatim)
│   ├── gemini_compiler.py                    # Direct Gemini API structured JSON client (`gemini` backend + website batch sweep)
│   ├── films.py                              # Local HTTP studio server (FilmsLocalServer), REST APIs, and embedded HTML/CSS/JS UI
│   ├── films_colab.py                        # Notebook @param stamping, manifest alignment, Drive sync, Colab autorun & batch launcher
│   ├── batch_queue.py                        # GCS sharded FIFO queue engine, bj_* covering metadata index, OCC claim/fencing
│   └── batch_orchestrator.py                 # Headless cron batch orchestrator calling _queue_requires_turbo_preload & stage_batch_colab_notebook
├── package.json                              # npm package manifest (`files` includes platodoom/, channels/, notebooks/MiniMax_H3_*.ipynb)
└── tests/
    ├── test_batch_architecture_and_ui.py     # Cold-boot <=500ms probe, batch staging, conditional launch, UI & RUNTIME_BUNDLE_MANIFEST parity
    ├── test_batch_storage_and_compiler.py    # GCS queue OCC, notebook Cell 1 live interop, Gemini REST wire test
    ├── test_colab_drive_notebook_sync.py     # Drive launcher sync & Episode Engine staging tests
    └── test_fs015_local_control_plane.py     # Control plane & RUNTIME_BUNDLE_MANIFEST parity checks
```

### 1.2 Explicitly Preserved / Out-of-Scope Subsystems (Verified)
- **`platodoom/person_ortho.py`** — Local Gemini frontal orthographic portrait synthesis (`build_person_ortho_prompts`, `audit_2d_single_person_orthographic`, `synthesize_frontal_person_ortho`). Verified callers: `platodoom/films.py:1040-1066` (`OrthoPreviewStagingStore.create_staged_preview`, `/api/ortho/preview`), `platodoom/web_api.py:815-857`, and error classification import in `platodoom/gemini_compiler.py:53` (`FatalGeminiAuthOrBillingError`, `_classify_gemini_fatal_error`). **MUST remain strictly photorealistic-only and untouched.**
- **Skipped out-of-scope modules:** `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/rsi/`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.

### 1.3 Active Entry Points & Measured Cold-Boot Baseline
1. **CLI Launch:** `bin/platodoom.mjs` verifies SHA-256 digest of `RUNTIME_BUNDLE_MANIFEST`, syncs `.platodoom/runtime/`, initializes `.platodoom/config.json` (if missing), and spawns `python3 -m platodoom.cli <argv>`.
2. **Films Studio Subcommand:** `platodoom/cli.py:734-737` and `platodoom/cli.py:833-836` lazy-import `platodoom.films.run_films_cli`.
3. **Localhost Studio Control Plane:** `platodoom/films.py:FilmsLocalServer` binds `127.0.0.1:<ephemeral>` (session cookie + `X-Platodoom-CSRF` + Host/Origin/Sec-Fetch-Site guards), serving the single-file SPA `_render_studio_html()` (`films.py:4256-14688`) and REST routes under `/api/*`.
4. **Empirical Cold-Boot Telemetry (Measured Live in Workspace):**
   - `import platodoom.cli`: **`69.1 ms`**
   - `import platodoom.films`: **`219.5 ms`** (`cli + films = 288.6 ms` vs. `<= 500 ms` budget)
   - `import platodoom.channels`: **`68.8 ms`**
   - `import platodoom.episode_compiler`: **`23.9 ms`**
   - Combined sequential import: **`381.3 ms`** (`<= 500 ms`; zero eager `selenium`, `PIL`, `numpy`, or `google.genai` imports).

---

## 2. End-to-End Runtime Dataflow & Storage

```text
[1. Reference Library Upload & Provenance]
  UI Upload Panel (#uploadCategoryGroup, #uploadAsIsToggle)
    --> POST /api/files/upload (films.py:16230)
    --> FilmsLocalServer._upload_reference_to_gcs (films.py:15255)
    --> FilmsGCSStore.put_file_streaming(..., custom_metadata={...}) (gcs_storage.py:2131)
    --> GCS: gs://<bucket>/refs/{people,scenes,assets/{props,weapons,vehicles},styles*,videos,voices}/<file>
    --> List: GET /api/files --> ChannelGCSStore.list_reference_files (channels.py:6908)
         --> Single FilmsGCSStore.list_objects("refs/") -> _item_from_gcs_ref_meta() parses `meta["metadata"]`
             (0 extra head_object roundtrips!)

[2. Channel Settings & Visual Style Persistence]
  UI Channel Settings (#chAestheticEditorDrawer / #newChannelModal)
    --> POST /api/channels/<cid>/settings (films.py:16640) | POST /api/channels (films.py:16358)
    --> save_channel_preferences() -> ~/.platodoom/config.json (`films.channels.<cid>`)
    --> ChannelGCSStore.write_channel_manifest() -> gs://<bucket>/channels/<cid>/channel.json
    --> Repo aesthetics fallback: channels/<cid>/aesthetics.md via load_channel_aesthetics_markdown()

[3. Ref2VA Prompt Compilation (1 LLM Call or 0-LLM Verbatim)]
  (a) Montage / Episode:  POST /api/channels/<cid>/compile       --> compile_episode_prompts()
  (b) Custom Clip Builder: POST /api/channels/<cid>/clips/compile --> compile_single_custom_clip()
  (c) Single-Clip Re-Roll: POST /api/channels/<cid>/reroll-clip   --> reroll_single_clip()
  (d) Verbatim Bypass:    level2_enabled=False / verbatim=True    --> compile_verbatim_episode() / verbatim branch
        |
        +--> 3 LLM Backends (exact schema parity, zero silent fallback):
        |      * agy-local   : _invoke_headless_agy() (--json-schema, timeout 95s/55s)
        |      * qwen3.8-27b : _compile_via_warm_qwen() (warm Colab only + lease)
        |      * gemini      : platodoom.gemini_compiler.invoke_gemini_structured_json() (<= 45s)
        |
        +--> _build_clip_ref2va_prompt() (episode_compiler.py:1697)
               --> format_ref2va_prompt() (channels.py:1745)   [CURRENTLY OVERWRITES subject_definitions & retention_analysis!]
               --> validate_ref2va_prompt() (channels.py:1977)
               --> validate_episode_manifest() (channels.py:3798)

[4. Publish, Preflight & Colab / Batch Staging]
  (a) Direct Studio Run:
        POST /api/channels/<cid>/colab/launch (films.py:17379)
          --> launch_episode_on_colab() -> stage_episode_colab_notebook() (films_colab.py:1228)
          --> _align_manifest_for_target_profile() -> publish_episode_manifest()
          --> validate_episode_manifest() + validate_episode_assets_on_gcs() (channels.py:7364)
          --> gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json
          --> build_configured_episode_notebook_dict() (films_colab.py:997) [0.0->0.75 TRAP AT L1083!]
          --> 0o600 local .ipynb + GCS backup + optional Drive shell sync
  (b) FIFO Batch Enqueue & Conditional Launch:
        POST /api/channels/<cid>/batch/enqueue (films.py:17447) | POST /api/batch/enqueue (films.py:17769)
          --> enqueue_studio_episode_job() (batch_queue.py:841)
          --> publish_episode_manifest() -> gs://<bucket>/queue/episodes/<batch_job_id>.json + bj_* metadata
        Launch: launch_conditional_batch_on_colab() (films_colab.py:3754) / batch_orchestrator.py
          --> inspect_queues_demand() (O(1) list_objects delimiter="/", 0 get_json) -> stage_batch_colab_notebook()

[5. Colab Execution & Web Delivery Packaging]
  (a) {Direct Studio Notebook}: notebooks/MiniMax_H3_Episode_Engine.ipynb
        Cell 1: GCS client + resolve_manifest_asset_gcs_path()
        Cell 3: Downloads base weights + UNCONDITIONALLY downloads Realism LoRA [BUG: before Cell 5 manifest load!]
        Cell 5: discover_episode_on_gcs() -> build_realism_production_graph() [ALWAYS wires Node 17 LoRA + r34l1sm + 0.0->0.75 trap!]
        Cell 6: FFmpeg stitch + CRT watermark + package_and_publish_web_delivery() -> feeds/catalog.json (OCC CAS)
  (b) {FIFO Batch Notebook}: notebooks/MiniMax_H3_Episode_Batch.ipynb
        Cell 1: GCS client + resolve_manifest_asset_gcs_path() + QUEUED_PROFILES_AT_BOOT = scan_queued_profiles()
        Cell 3: Downloads base weights + UNCONDITIONALLY downloads Realism LoRA + conditional Turbo LoRA
        Cell 5: claim_next_fifo_job() -> build_episode_clip_graph() [2-way turbo vs realism only + 0.0->0.75 trap!]
                -> per-clip GCS checkpoints -> stitch -> web packaging -> runtime.unassign()
  (c) {Direct Studio Notebook} (Turbo Fast Draft): notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb
        Cell 1: resolve_manifest_asset_gcs_path() [missing refs/styles/ branch!]
        Cell 5: 8-step Turbo LoRA (shift 6.0/3.0, strips r34l1sm, hardcoded ref_image_size="match")
```

### 2.1 Storage Schema & Persistence Locations

| Store / Path | Owner Module | Current Schema / Keys | FS-028 Extensions Needed |
|---|---|---|---|
| `gs://<bucket>/refs/people/<file>` | `films.py` + `channels.py` | Custom metadata: `category`, `width`, `height` | Add `provenance` (`raw_photo` \| `stylized`), `style_label` (optional string) on as-is uploads |
| `gs://<bucket>/refs/assets/{props,weapons,vehicles}/<file>` | `films.py` + `channels.py` | Custom metadata: `category`, `asset_subfolder`, `width`, `height` | Add `provenance` (`raw_photo` \| `stylized`), `style_label` |
| `gs://<bucket>/refs/styles/<file>` | **Missing** (allowed by `gcs_storage.py` `refs/` prefix!) | Not yet wired in `films.py`, `channels.py`, or notebooks | New first-class `styles` category (`kind="style"`, image magic-byte validation, `<= 25 MiB`) |
| `~/.platodoom/config.json` (`films.channels.<cid>`) | `config.py`, `channels.py`, `bin/platodoom.mjs` | `render_profile`, `aesthetic_vibe`, `aspect_ratio`, `dialogue_mode`, `music_mode`, `episode_mode`, `seed_bank`, etc. | Persist optional channel default visual style (`visual_style_preset`, `visual_style_prompt` / `default_visual_style`) & base `steps` (`20` \| `30`) |
| `gs://<bucket>/channels/<cid>/channel.json` | `channels.py:ChannelGCSStore` | `sticky_render_profile`, `style_bible`, `aesthetics_markdown`, `camera_styles`, `seed_bank`, etc. | Persist optional channel default visual style (`default_visual_style` / `visual_style`) |
| `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json` | `channels.py:validate_episode_manifest` | `render_profile`, `video_spec`, `assets.{subjects,items,sets,voices,music}`, `clips[].{prompt,references,voice_references,num_frames,seed}` | Add whole-episode `visual_style` (preset/text/is_stylized), `ref_image_size` (`match` \| `max`), `render_profile.{steps,shift_video,shift_audio,use_realism_lora}`, `assets.styles`, per-ref `provenance` / `style_label` / `kind="style"` |
| `gs://<bucket>/queue/episodes/<batch_job_id>.json` + GCS custom metadata `bj_*` | `batch_queue.py` | `render_profile_id` projected to `bj_profile` covering metadata | Distinct Base Zero-LoRA `profile_id` (e.g., `base_30step` / `base_20step` or `stylized_base`) projected to `bj_profile` so `inspect_queues_demand` and `scan_queued_profiles` compute `needs_realism_lora` in `O(1)` with `0` `get_json` reads |

---

## 3. Existing Modules & Functions to Reuse

Downstream stages MUST reuse and extend these existing components rather than writing parallel shadow implementations:

### 3.1 `platodoom/gcs_storage.py` (Already Ready — Minimal/Zero Edits Needed)
- `CANONICAL_GCS_PREFIXES` (`L47-54`): Already contains `"refs/"`, so `refs/styles/<filename>` passes `validate_gcs_object_path()` (`L198-235`) out of the box.
- `FilmsGCSStore.put_file_streaming(object_path, source_path, *, content_type="", conflict_policy="unique_suffix", if_generation_match=None, custom_metadata=None)` (`L2131-2164`) and `put_bytes(..., custom_metadata=None)` (`L2102-2129`): Already write custom object metadata atomically to GCS on both multipart (`<= 5 MiB`) and resumable (`> 5 MiB`) uploads.
- `FilmsGCSStore._format_object_meta(raw, ...)` (`L904-953`): Already parses `raw.get("metadata")` into `item["metadata"]` (a `Dict[str, str]`) on every item returned by `list_objects()` (`L1372-1415`) and `head_object()` (`L1361-1370`). **Zero extra `head_object` calls are required to read reference provenance on listing.**

### 3.2 `platodoom/channels.py`
- `RENDER_PROFILE_REGISTRY` (`L139-180`), `_RENDER_PROFILE_ALIASES` (`L182-201`), `_WORKFLOW_MODE_TO_PROFILE_ID` (`L203-210`), `list_render_profiles()` (`L2391-2396`), `resolve_render_profile(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None)` (`L2459-2580`): Single source of truth for Ref2VA render profiles. Extend to register Base Zero-LoRA production profile(s), `steps` (`20` | `30`), and canonical `shift_video=12.0` / `shift_audio=3.0`.
- `load_channel_aesthetics_markdown(channel_id, *, channel_manifest=None, repo_dir=None) -> str` (`L274-313`) and `KNIGHTCORE_DEFAULT_CAMERA_STYLES` (`L240-271`): Reuse and extend with selective visual-line filtering (preserving Motion & Physics + Sound DNA when stylized) and medium-neutral camera phrasing helpers.
- `is_ref2va_prompt(prompt) -> bool` (`L1655-1663`) & `parse_ref2va_sections(prompt) -> Dict[str, str]` (`L1666-1742`): Canonical 6-header parser enforcing exact lowercase order (`REF2VA_SECTION_HEADERS`, `L121-128`). Reuse directly.
- `format_ref2va_prompt(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A") -> str` (`L1745-1974`): Refactor in place from rigid stub generator into the thin structural 6-section assembler accepting LLM-authored `subject_definitions`, `retention_analysis`, and `style_opening` (with truthful provenance/role-aware fallback for Verbatim mode).
- `validate_ref2va_prompt(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only") -> Dict[str, str]` (`L1977-2159`): Extend in place for official visual retention markers + `- <explanation>` clause, zero `(Sx)` speaker IDs globally in `retention_analysis:`, no `fully_preserved` on unstylized raw photos under stylized mode, mandatory `attribute_transfer` for `kind == "style"`, and pre-`[Shot 1]` style opening check.
- `validate_clip_reference_caps(visual_references, voice_references=())` (`L770-872`): Already enforces `1..9` visuals, `0..3` voices (`<= 15.0s`), `<= 12` combined total -> HTTP `400`. Reuse directly (Style References included in `visual_references`).
- `resolve_aspect_ratio_dimensions(raw_aspect_ratio, *, render_profile=None, strict=True)` (`L636-696`): Reuse to supply truthful `9:16`/`16:9` dimensions to all 3 LLM prompt builders.
- `get_channel_preferences()` (`L2615-2817`), `save_channel_preferences()` (`L2820-3052`), `build_default_channel_manifest()` (`L3094-3296`), `validate_episode_manifest()` (`L3798-4299`), and `ChannelGCSStore` (`L6352-7962`: `_item_from_gcs_ref_meta`, `list_reference_files`, `validate_episode_assets_on_gcs`, `list_channel_assets`, `create_channel`, `list_channels`, `read_or_init_channel_manifest`, `publish_episode_manifest`).

### 3.3 `platodoom/episode_compiler.py` & `platodoom/gemini_compiler.py`
- `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L95-103`) & `_CLIP_ITEM_SCHEMA` / `EPISODE_COMPILE_JSON_SCHEMA` / `CLIP_REROLL_JSON_SCHEMA` / `SINGLE_CLIP_COMPILE_JSON_SCHEMA` (`L107-147`): Single system prompt & JSON schema family shared by all 3 backends (`agy-local`, warm `qwen3.8-27b`, `gemini`).
- `_build_episode_compiler_prompt()` (`L1044-1149`), `_build_reroll_compiler_prompt()` (`L1152-1244`), `compile_single_custom_clip()` (`L2968-3301`), `compile_verbatim_episode()` (`L2055-2214`), `compile_episode_prompts()` (`L2337-2573`), `reroll_single_clip()` (`L2576-2836`), `_build_clip_ref2va_prompt()` (`L1697-1823`).
- `platodoom/gemini_compiler.py:invoke_gemini_structured_json()` (`L213-360`) and `_sanitize_schema_for_legacy_genai()` (`L137-149`): Reuse for the `gemini` compiler backend; keep new `_CLIP_ITEM_SCHEMA` properties clean OpenAPI-subset JSON Schema (strings/arrays/objects without unsupported JSON Schema keywords) so Gemini SDK + REST fallback parse reliably.
- `platodoom/gemini_compiler.py:compile_website_custom_scene_submission()` (`L557-745`): Calls `compile_single_custom_clip(..., render_profile="realism_30step", compiler_backend="gemini")` — MUST keep functioning identically for photorealistic website submissions.

### 3.4 `platodoom/films.py`
- `inspect_image_payload(data, filename)` (`L800-926`): Pure-stdlib PNG/JPEG/WebP magic-byte & dimension validator. Reuse for `styles` uploads (`refs/styles/`).
- `FilmsLocalServer._upload_reference_to_gcs()` (`L15255-15472`), `_get_gcs_thumbnail()` (`L15474-15517`), `_stream_gcs_media_to_handler()` (`L15519-15575`), `_move_gcs_reference()` (`L15577-15605`), `_delete_gcs_reference()` (`L15607-15614`): Thumbnail/media/delete endpoints already work for ANY valid `refs/*` GCS path via `decode_object_id()`; only category whitelists and upload custom metadata need extension.
- `_render_studio_html()` (`L4256-14688`): Extend existing Reference Library tabs, Upload Panel, Channel Settings drawer, New Channel modal, Profile Grid, Custom Clip Builder (`#kcCustomClipComposer`), Montage Composer (`#kcMontageComposerWrap`), and Draft Clip Cards (`renderKcDraft`).

### 3.5 `platodoom/films_colab.py`, `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py`
- `build_configured_episode_notebook_dict()` (`films_colab.py:997-1138`), `_align_manifest_for_target_profile()` (`L1185-1226`), `stage_episode_colab_notebook()` (`L1228-1471`), `build_configured_batch_notebook_dict()` (`L2815-2960`), `stage_batch_colab_notebook()` (`L3025-3200`), `_queue_requires_turbo_preload()` (`L3746-3751`), `launch_conditional_batch_on_colab()` (`L3754-4081`).
- `batch_queue.py`: `build_job_custom_metadata()` (`L420-446`), `_summarize_single_queue_demand()` (`L503-568`), `inspect_queues_demand()` (`L571-600`), `enqueue_studio_episode_job()` (`L841-927`).
- `batch_orchestrator.py`: Calls `_queue_requires_turbo_preload` (`L554, 621, 686`) and `stage_batch_colab_notebook` (`L687`).

---

## 4. Required Code Edits, Additions & Full Caller Matrix

### 4.1 Live Defects & Required Edits by File

#### A. `platodoom/channels.py`
1. **Visual Style Presets & Resolution Helpers (New shared domain primitives in `channels.py` or a pure-stdlib helper module synced to `RUNTIME_BUNDLE_MANIFEST`):**
   - Define built-in starter presets: `photorealistic` (`Photorealistic (Default)`), `low_poly_ps2` (`Low-Poly PS2 3D CG`), `claymation` (`Claymation Stop-Motion`), plus `custom` freeform plain-English style resolution.
   - Define helper to resolve effective episode visual style (channel default -> per-episode override -> attached `style` reference auto-triggers stylized mode when text style is blank).
   - Define selective `aesthetics.md` conditioning helper (`load_channel_aesthetics_markdown` + stylized filter) that withholds live-action `- **Look & Lighting:**` while preserving `- **Motion & Physics:**` and `- **Sound:**` whenever a non-photorealistic style is active; photorealistic runs keep full `aesthetics.md` untouched.
   - Define medium-neutral camera intent helper translating live-action `"Handheld ..."` strings in `KNIGHTCORE_DEFAULT_CAMERA_STYLES` (`L240-271`) into spatial framing/movement intent when stylized.
2. **Render Profile Registry & `20`/`30` Step Selection (`L139-210`, `L2391-2580`):**
   - Add Base Zero-LoRA production profile(s) to `RENDER_PROFILE_REGISTRY` (e.g., `base_30step` / `base_20step` or `stylized_base` with `use_realism_lora: False`, `realism_lora_strength: 0.0`, `realism_trigger_token: ""`, `lora_repo: ""`, `lora_filename: ""`, `steps: 30` / `20`, `sampler: "res_multistep"`, `scheduler: "beta"`, `shift_video: 12.0`, `shift_audio: 3.0`, `backing_notebook: "notebooks/MiniMax_H3_Episode_Engine.ipynb"`, `notebook_name: "MiniMax_H3_Episode_Engine.ipynb"`).
   - Update `resolve_render_profile()` (`L2459-2580`) to accept optional `steps: Optional[int] = None` with strict bounded validation (`INVALID_RENDER_PROFILE` HTTP `400` on invalid/non-positive steps, supporting `20` and `30` on Base Zero-LoRA), preserve `shift_video=12.0` / `shift_audio=3.0`, and never silently override `use_realism_lora=False`.
   - Fix `list_render_profiles()` (`L2391-2396`) to accept optional `channel_kind` (fixing pre-existing latent `TypeError` call at `platodoom/films.py:16454`) and include Base Zero-LoRA profile metadata without breaking existing `realism_30step` / `turbo_8step` callers.
   - Also align `VALID_COMPILER_BACKENDS` (`L135`) with `episode_compiler.COMPILER_BACKENDS` (`("agy-local", "qwen3.8-27b", "gemini")`).
3. **Thin Structural 6-Section Assembler (`format_ref2va_prompt`, `L1745-1974`):**
   - Accept optional LLM-authored `subject_definitions` (list/dict/str), `retention_analysis` (list/dict/str), `style_opening` (str), and `visual_style` context.
   - Fix `_norm_kind()` (`L1777-1787`) so `kind == "style"` / `category == "styles"` / `refs/styles/` resolves to `"style"` instead of falling back to `"set"`.
   - Stop overwriting LLM-authored `subject_definitions:` and `retention_analysis:` with hardcoded generic stubs (`L1905-1916`); preserve LLM semantic lines while normalizing `<Subject 1..K>`, `<Picture 1..K>`, `<Audio 1..M>`, and slot bijection.
   - For Verbatim mode (when LLM did not author `subject_definitions:` / `retention_analysis:` / `style_opening`), synthesize truthful role- and provenance-aware `subject_definitions:` and `retention_analysis:` lines WITH mandatory `- <explanation>` clauses (e.g., raw photo + stylized -> identity-only scoping + `partially_preserved - ...`; already-stylized matching target style -> `fully_preserved - ...`; style ref -> visual-treatment-only scoping + `attribute_transfer - ...`; photorealistic person/prop -> `fully_preserved - ...`).
   - Place `style_opening` cleanly on its **own dedicated line immediately above `[Shot 1]`** inside `detailed_description:` (`f"{style_opening}\n{desc_body}"`), ensuring `[Shot 1]` is never prepended ahead of `style_opening` (fixing `L1855-1856`).
   - Enforce `r34l1sm` on `summary:` strictly and exclusively when `use_realism_lora == True`; strip `r34l1sm` everywhere when `use_realism_lora == False`.
4. **Technical Contract Validator (`validate_ref2va_prompt`, `L1977-2159`):**
   - Accept optional `visual_style` / `is_stylized` context.
   - Forbid `(S1..S9)` speaker IDs anywhere in `retention_analysis:` unconditionally (currently only checked inside `if voice_count > 0:` at `L2086`).
   - Validate every visual slot `1..K` appears in `retention_analysis:` with one of the 4 official markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) AND a non-empty `- <explanation>` clause (no bare marker stubs).
   - Enforce: if a visual slot has `kind == "style"`, its marker MUST be `attribute_transfer`; if a non-photorealistic style is active and a visual slot is an unstylized raw photo (`provenance != "stylized"`), its marker MUST NOT be `fully_preserved`.
   - Verify `detailed_description:` contains a non-empty pre-`[Shot 1]` style opening line above `[Shot 1]` (never `[Shot 1]` on line 1 with zero style opening on new compiled prompts, while staying backwards-compatible with legacy published `episode.json` manifests!).
   - Zero brittle creative-prose regex keyword blacklists (per FS-028 §1.3 & §3.2).
5. **Episode Manifest Validation (`validate_episode_manifest`, `L3798-4299`):**
   - **Fix `kind` fallback bug (`L4079-4100`):** Add explicit `elif raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint:` branch setting `kind = "style"`, `category = "styles"`, `default_gcs_prefix = "refs/styles"`, `style_id = f"style_{style_ord}"`.
   - Preserve per-reference `provenance` (`"raw_photo"` | `"stylized"`), `style_label` (optional str), and `already_stylized` (bool) on `norm_refs`.
   - Pass `steps` into `resolve_render_profile(...)` (`L3874-3884`) and preserve `steps`, `shift_video`, `shift_audio` in `out_ep["render_profile"]` (`L4271-4287`).
   - Add `assets_out["styles"]` (`L4170-4176`), whole-episode `visual_style` metadata, and `ref_image_size` (`"match"` default; `"max"` allowed only when explicitly requested and all char/prop refs are already stylized).
   - Preserve backwards compatibility for legacy `episode.json` manifests lacking `visual_style`, `provenance`, `styles`, `steps`, or `ref_image_size`.
6. **Channel Preferences, Manifests & GCS Store (`L2615-3296`, `L6480-7962`):**
   - `get_channel_preferences`, `save_channel_preferences`, `build_default_channel_manifest`, `ChannelGCSStore.create_channel`, `list_channels`, `read_or_init_channel_manifest`: persist channel default visual style (`visual_style_preset`, `visual_style_prompt` / `default_visual_style`), defaulting `knightcore` to photorealistic.
   - `ChannelGCSStore._item_from_gcs_ref_meta()` (`L6824-6906`): add `category == "styles"` (`kind = "style"`), and project `provenance` (`custom_md.get("provenance") or "raw_photo"`), `already_stylized` (`provenance == "stylized"`), and `style_label` (`custom_md.get("style_label") or ""`) directly from `meta["metadata"]`.
   - `ChannelGCSStore.list_reference_files()` (`L6908-6974`): include `"styles"` in `cat_filter` whitelist and `categories` dict (`refs/styles/`).
   - `ChannelGCSStore.validate_episode_assets_on_gcs()` (`L7364-7452`): verify `assets.get("styles")` and add `elif rk == "style": def_pref = "refs/styles"` in the per-clip reference loop (`L7395-7407`) so `style` refs do not fall through to `channels/{cid}/sets`!
   - `ChannelGCSStore.list_channel_assets()` (`L7780-7950`): include `"styles": list((refs.get("categories") or {}).get("styles") or [])` in returned payload.

#### B. `platodoom/episode_compiler.py` (and `platodoom/gemini_compiler.py` parity)
1. **Official 6-Section System Prompt (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `L95-103`):**
   - Rewrite to teach MiniMax-H3's official full-reference 6-section specification verbatim: `<Subject 1..K>` role/provenance scoping (raw photo identity-only vs. already-stylized vs. Style Reference `<Subject S>` visual treatment only), all 4 official visual retention markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) + audio `reference` marker with mandatory `- <explanation>` clauses and zero `(Sx)` speaker IDs, positive-only conditioning (zero negative/prohibitive wording because `CFG = 1.0`), dedicated 1–2 sentence `style_opening` above `[Shot 1]`, chronological medium-native `[Shot 1]` prose, soundscape separation, and non-diegetic music rules.
2. **Structured JSON Output Schema (`_CLIP_ITEM_SCHEMA`, `L107-123`):**
   - Extend `_CLIP_ITEM_SCHEMA` (shared by `EPISODE_COMPILE_JSON_SCHEMA`, `CLIP_REROLL_JSON_SCHEMA`, `SINGLE_CLIP_COMPILE_JSON_SCHEMA`) to author all semantic sections in **1 single LLM call**:
     - `subject_definitions` (array of strings or structured slot entries)
     - `summary` (string)
     - `retention_analysis` (array of strings or structured slot entries)
     - `style_opening` (string — 1–2 positive English sentences sitting immediately above `[Shot 1]`)
     - `detailed_description` (string — chronological `[Shot 1] ...`)
     - `overall_soundscape` (string)
     - optional `non_diegetic_music` (string)
   - Keep schema clean OpenAPI-subset JSON Schema compatible with `agy --json-schema`, `qwen3.8-27b`, and `platodoom/gemini_compiler.py:invoke_gemini_structured_json`.
3. **Contradiction-Free Prompt Builders (All 3 Entrypoints):**
   - **`_build_episode_compiler_prompt` (`L1044-1149`):**
     - **Fix live `768x1344 16:9` defect at `L1094`:** Use resolved `aspect_ratio` (`"9:16"` or `"16:9"`) and exact dimensions from `resolve_aspect_ratio_dimensions()`.
     - Inject active visual style context; apply selective `aesthetics.md` conditioning (withhold live-action Look & Lighting when stylized); translate camera style presets to medium-neutral framing when stylized.
     - Update `_format_ref_slot_for_llm()` (`L956-963`) to declare role (`person`, `prop`/`weapon`/`vehicle`, `set`, `style`) AND provenance (`raw real-life photograph -> identity anchors only, partially_preserved restyle` vs `already stylized matching target style -> fully_preserved` vs `Style Reference -> visual rendering treatment only via attribute_transfer, exclude cast/layout`).
   - **`_build_reroll_compiler_prompt` (`L1152-1244`):**
     - Add truthful aspect ratio & dimensions from `draft["video_spec"]` / `draft["aspect_ratio"]`.
     - Inherit active episode `visual_style` from `draft`, apply selective `aesthetics.md` + medium-neutral camera translation, and include per-slot role & provenance context so re-rolling a stylized clip never reverts to live-action.
   - **`compile_single_custom_clip` (`L2968-3301`):**
     - Update `_normalize_single_clip_visual_references()` (`L2860-2924`) to add explicit `style` (`category="styles"`, `refs/styles/`) branch and preserve `provenance` / `already_stylized` / `style_label` on every slot!
     - **Fix Verbatim leading `[Shot 1]` collision (`L3125-3136`):** Do NOT prepend `[Shot 1]` ahead of the active `style_opening`; pass `style_opening` separately to `format_ref2va_prompt` so `style_opening` always lands on its own line immediately above `[Shot 1]`.
     - Add truthful `aspect_ratio` + dimensions, active `visual_style`, selective `aesthetics.md`, medium-neutral default camera phrasing (replace hardcoded `"Candid handheld view..."` at `L3190` when stylized), and per-slot provenance in LLM `user_prompt` (`L3179-3217`).
     - Support auto-switching to Base Zero-LoRA when a non-photorealistic style or Style Reference image is active (unless explicit `turbo_8step` draft selected), and pass `steps` (`20` | `30`) into `resolve_render_profile()`.
   - **`compile_verbatim_episode` (`L2055-2214`):**
     - Support `styles` visual references (`refs/styles/`), provenance preservation, whole-episode `visual_style`, `steps`, medium-neutral fallback text (instead of hardcoded `"candid handheld physical scene"` when stylized), and `style_opening` above `[Shot 1]`.
   - **Reference Normalization & Slot Compaction (`_normalize_*_inputs`, `_preassign_clip_references`, `_assign_clip_references`, `_remap_episode_slots_to_clip_slots`, `_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`):**
     - Add `_normalize_style_inputs()` and include `styles` in slot order (`person` -> `weapon`/`prop`/`vehicle` -> `set` -> `style`), preserving `1..9` visual / `<= 12` combined cap enforcement via `validate_clip_reference_caps`.
     - Preserve `provenance` / `style_label` across normalization, pre-assignment, hydration, and re-roll.
     - Forward LLM-authored `subject_definitions`, `retention_analysis`, `style_opening`, and `visual_style` from `rc` through `_build_clip_ref2va_prompt()` (`L1697-1823`) into `format_ref2va_prompt()` and `validate_ref2va_prompt()`.

#### C. `platodoom/films.py` (Backend API + Embedded Studio UI)
1. **Category Constants & GCS Reference Endpoints:**
   - Update `VALID_REF_CATEGORIES = ("people", "scenes", "assets", "styles")` (`L46`) and `VALID_STUDIO_CATEGORIES = ("people", "scenes", "assets", "styles", "videos", "voices")` (`L49`).
   - Update `FilmsLocalServer._upload_reference_to_gcs()` (`L15255-15472`):
     - Allow `cat == "styles"` -> `refs/styles/{clean_name}` (`kind = "style"`, image validation, `<= 25 MiB`, ortho bypassed).
     - Accept optional `provenance` / `already_stylized` and `style_label` parameters; when uploading directly as-is to `people` or `assets`, store `custom_md["provenance"] = "stylized"` (or `"raw_photo"`) and `custom_md["style_label"]` on the GCS object and return them on `item`.
     - Keep `people` ortho flow (`/api/ortho/preview`, `/api/ortho/approve`, `/api/ortho/cancel`) strictly photorealistic-only and untouched.
   - Update `POST /api/files/upload` (`L16230-16306`) to parse `provenance`/`already_stylized` and `style_label` from multipart form fields or `X-Platodoom-*` headers.
   - Update `_move_gcs_reference()` (`L15577-15605`) to allow `"styles"`.
   - Update `GET /api/channels/<cid>` offline fallback (`L16454`): fix `list_render_profiles` call and include `"styles": []`.
   - Update `POST /api/channels/<cid>/settings` (`L16640-16714`), `POST /api/channels/<cid>/clips/compile` (`L16716-16756`), `POST /api/channels/<cid>/compile` (`L16991-17076`), `POST /api/channels/<cid>/reroll-clip` (`L17078-17145`), `POST /api/channels/<cid>/colab/launch` (`L17379-17420`), `POST /api/channels/<cid>/batch/enqueue` (`L17447-17508`), and `POST /api/batch/enqueue` (`L17769-17794`) to pass through `visual_style`, `styles`, `steps`, `ref_image_size`, and full dict `render_profile` (not just string `profile_id`).
2. **Embedded Studio UI (`_render_studio_html`, `L4256-14688`):**
   - **Reference Library (`L5708-5820`, `L6791-6810`, `L7150-7405`, `L7760-7815`):**
     - Add **`Styles`** button in `#uploadCategoryGroup` (`data-cat="styles"`) and **`Styles`** tab in `#libraryTabs` (`data-tab="styles"`, `#count-styles`).
     - Update JS `CATEGORIES`, `IMAGE_CATEGORIES`, `state.library`, `state.counts`, `moveTargets`, `setActiveCategory`.
     - Add **"Already stylized"** checkbox + optional **Style label** input for as-is uploads (`people` when `uploadAsIsToggle` checked, and `assets`), sending provenance headers on `POST /api/files/upload`, and displaying a subtle provenance badge on library cards.
   - **Channel Settings & New Channel Modal (`L5885-5924`, `L6658-6730`, `L11548-11705`):**
     - Add optional Default Visual Style selector (starter presets + freeform text input; explicitly no custom preset-saving CRUD).
   - **Ref2VA Episode Studio (Whole-Episode Visual Style, Auto-Base Routing & `20`/`30` Steps, `L5925-6350`, `L8153-9160`, `L10635-11980`):**
     - Add whole-episode Visual Style control bar (shared by **Seed Bank Montage** and **`{Custom Clip Builder}`**): starter dropdown (`Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + freeform plain-English style box.
     - Add Base Zero-LoRA production entry in `KC_PROFILES` + auto-switch logic: whenever a non-photorealistic style is active OR a Style Reference `<Picture S>` is attached, auto-switch production rendering to **Base Model (Zero Realism LoRA)** with a clear visible badge (`Base Model · Zero Realism LoRA · Stylized`) and a direct **`20` steps vs. `30` steps** selector (default `30`).
     - When `turbo_8step` + non-photorealistic style are combined, display a non-blocking advisory noting 8-step Turbo softens fine stylized edges/textures compared to 20–30 step Base rendering.
     - Add **`Styles`** picker tab in `#ccRefPickerTabs` (`data-cctab="styles"`) and Style Reference picker in the Montage rail, counting toward the `1..9` visual / `<= 12` combined cap.
     - On attached person/prop chips inside stylized clips, show and allow 1-click flipping of per-clip provenance (`Raw photo → restyle` vs `Already in target style → keep as-is`), defaulting to `Raw photo → restyle` if the saved `style_label` doesn't match the active episode style.
     - Flag stale compiled clips (or confirm) if the operator changes the episode visual style after drafting clips in `{Custom Clip Builder}` / Montage.
     - Update `syncDraftPromptsForProfile`, `checkRef2vaTechnicalGuards` (`L10635-10710`), `recompactClipReferencesAndPrompt` (`L10775-10900`), `syncKcDraftAssetsAndMusic` (`L8875-8930`), `compileKcEpisode`, `compileAndAddCustomClip`, `rerollKcClip`, `launchKcColabRun`, and `enqueueKcEpisodeToBatch` so Base Zero-LoRA strips `r34l1sm` (never re-injects it), `style` refs are preserved in `assets.styles` and `references`, and JS prompt recompaction never clobbers LLM `subject_definitions` / `retention_analysis` with bare `fully_preserved.` stubs.

#### D. `platodoom/films_colab.py`, `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py`
1. **`platodoom/films_colab.py`:**
   - **Fix `0.0 -> 0.75` falsy trap at `L1083`:** Replace `float(resolved_profile.get("realism_lora_strength") or 0.75)` with explicit `use_realism_lora = bool(resolved_profile.get("use_realism_lora", True))` and `0.0` when False (else `float(val) if val is not None else 0.75`).
   - Stamp `USE_REALISM_LORA` (`"True"` | `"False"`), `PRODUCTION_STEPS` / `STEPS` (`20` | `30` | `8`), and exact `REALISM_LORA_STRENGTH` (`0` when Base Zero-LoRA) into `MiniMax_H3_Episode_Engine.ipynb` in `build_configured_episode_notebook_dict()` (`L997-1138`).
   - Pass `steps` into every `resolve_render_profile(...)` call (`L1033`, `L1268`, `L1294`, `L1340`).
   - Update `_align_manifest_for_target_profile()` (`L1185-1226`) to preserve `steps`, `shift_video`, `shift_audio`, and strip `r34l1sm` whenever `use_realism_lora == False`.
   - Optionally expose `_queue_requires_realism_preload(queue_kind, queue_demand_info)` alongside `_queue_requires_turbo_preload` (`L3746-3751`) and stamp `PRELOAD_REALISM_LORA` in `build_configured_batch_notebook_dict()` / `stage_batch_colab_notebook()` (if added as a batch `@param`, update `test_batch_storage_and_compiler.py` & `batch_orchestrator.py` too — OR derive `NEED_REALISM_AT_BOOT` strictly from `QUEUED_PROFILES_AT_BOOT` already scanned in Cell 1 of `MiniMax_H3_Episode_Batch.ipynb`, which keeps all existing `@param` contracts 100% backwards-compatible!).
2. **`platodoom/batch_queue.py`:**
   - Add `needs_realism_lora` boolean to `_summarize_single_queue_demand()` (`L503-568`) and `list_batch_queue_jobs()` empty-kind fallback (`L800-805`) computed directly from `bj_profile` covering metadata (`0` `get_json` reads).
   - Ensure `enqueue_studio_episode_job()` (`L841-927`) writes the exact Base Zero-LoRA `profile_id` into `render_profile_id` / `bj_profile`.

#### E. Colab Notebooks (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`)
1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`):**
   - **Cell 1 (`L461-488`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` before the `channels/{channel_id}/sets/{fname}` fallback.
   - **Cell 3 (`L63-69`) + Cell 5 (`L12-16`, `L243`):** Discover `episode.json` (or inspect stamped `USE_REALISM_LORA` `@param` AND discovered `episode.json` manifest `render_profile.use_realism_lora`) **before** deciding whether to download `REALISM_LORA_REPO` (`h3-realism-people-t2v-i2v-r2v.safetensors`) so stylized Base Zero-LoRA episodes download **`0` Realism LoRA bytes**.
   - **Cell 5 (`L12-16`):** Add `USE_REALISM_LORA = True  #@param {type:"boolean"}` alongside `EPISODE_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`.
   - **Cell 5 (`L129-213`, `build_realism_production_graph`):**
     - Accept `use_realism_lora: bool`, `ref_image_size: str = "match"`, `shift_video: float = 12.0`, `shift_audio: float = 3.0`.
     - When `use_realism_lora == False`: **OMIT node `"17"` (`LoraLoaderModelOnly`) completely**, route `active_model_ref` from base `["1", 0]` (with canonical `shift_video = 12.0, shift_audio = 3.0` via `MiniMaxH3SigmaShift` or native base shift), **strip** any stray `r34l1sm` (never call `ensure_realism_trigger_in_prompt`), use `sampler="res_multistep"`, `scheduler="beta"`, `CFG=1.0` (`BasicGuider`), exact `steps` (`20` or `30`), and truthful `ref_image_size`.
     - When `use_realism_lora == True`: preserve exact existing Realism LoRA node `"17"` + `ensure_realism_trigger_in_prompt` behavior.
   - **Cell 5 (`L263-267`, `L359`):** Remove the `0.0 -> 0.75` coercion trap (`if eff_realism_strength <= 0.0: eff_realism_strength = float(REALISM_LORA_STRENGTH)`). Derive `use_realism_lora` truthfully from manifest `rp.get("use_realism_lora")` (defaulting to `USE_REALISM_LORA` for legacy manifests) and honor manifest `rp.get("steps")` (`20` or `30`)!
   - Keep all notebook cell `outputs: []` empty and zero hardcoded secrets.
2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`):**
   - **Cell 1 (`L989-1016`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"`.
   - **Cell 3 (`L89-104`):** Remove `(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` from the unconditional base-weights download tuple! Gate boot Realism LoRA download on `NEED_REALISM_AT_BOOT = any(p in ("realism_30step", "final_30step_realism", "final_30step", "realism") for p in QUEUED_PROFILES_AT_BOOT)` (downloading `0` Realism LoRA bytes at boot when only Base Zero-LoRA or Turbo jobs are queued).
   - **Cell 5 (`L87-180`, `build_episode_clip_graph`):** Convert 2-way `if use_turbo: ... else: ...` into a 3-way dispatch:
     1. `use_turbo`: lazy `download_hf_weight(TURBO8_LORA_...)`, node `"5"` Turbo LoRA, node `"18"` `MiniMaxH3SigmaShift(6.0, 3.0)`, `euler`/`simple`/`8` steps, strip `r34l1sm`.
     2. `use_realism_lora`: lazy on-demand `download_hf_weight(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` (handles photorealistic jobs arriving mid-session!), node `"17"` Realism LoRA, `res_multistep`/`beta`/`steps`, `ensure_realism_trigger_in_prompt`.
     3. **Base Zero-LoRA (`not use_turbo and not use_realism_lora`):** **ZERO `LoraLoaderModelOnly` node**, `active_model_ref` from `["1", 0]` with canonical `shift_video=12.0, shift_audio=3.0`, `res_multistep`/`beta`/`steps` (`20` or `30`), strip `r34l1sm`, truthful `ref_image_size` (`"match"` or `"max"`).
   - **Cell 5 (`L470-478`):** Remove the `0.0 -> 0.75` coercion trap; derive `use_realism_lora` explicitly from `rp` / `rp_id` (while preserving `if job_source == "website": rp_id = "realism_30step"; use_realism_lora = True; realism_strength = 0.75`).
3. **`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`:**
   - **Cell 1 (`L461-488`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` so stylized 8-step Turbo fast drafts with a Style Reference image `<Picture S>` resolve cleanly from GCS.
   - **Cell 5 (`L149`):** Honor manifest `ref_image_size` (`"match"` default, `"max"` when explicitly set and eligible).

#### F. Packaging, Config & Tests
1. **`platodoom/config.py` (`L71-106`) & `bin/platodoom.mjs` (`L283-330`):** Keep `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` aligned if any new default keys (e.g., `"visual_style": None`) are added.
2. **`platodoom/bundle.py` & `bin/platodoom.mjs`:** Keep `RUNTIME_BUNDLE_MANIFEST` 100% identical (exact same items in exact same order) if any new Python module is added!
3. **Existing Tests to Preserve & Extend:**
   - `tests/test_batch_architecture_and_ui.py` (cold-boot `<= 500 ms` test `test_01`, notebook stamping `test_02`, conditional launch `test_03`, `RUNTIME_BUNDLE_MANIFEST` parity).
   - `tests/test_batch_storage_and_compiler.py` (batch notebook `@param` & AST/empty-output checks `test_06`, Cell 1 inline interop & Gemini REST wire test `test_07` — note `test_07` line 922 mocks a 3-field Gemini clip JSON; verify schema compatibility or update mock cleanly!).
   - `tests/test_colab_drive_notebook_sync.py` (Episode Engine staging & Drive launcher sync).
   - `tests/test_fs015_local_control_plane.py` (`RUNTIME_BUNDLE_MANIFEST` parity).
   - Add dedicated FS-028 unit + integration tests covering: 6-section stylized & photorealistic prompts across all 3 entrypoints & 3 backends + Verbatim mode, `Styles` upload/list/delete/preflight, as-is provenance GCS metadata & `0` extra `head_object` calls, Base Zero-LoRA `20`/`30` step ComfyUI graph generation (0 `LoraLoaderModelOnly`, 0 `r34l1sm`, 0 Realism LoRA downloads), `0.0 -> 0.75` regression guard, and `knightcore` / `person_ortho` zero-regression verification.

