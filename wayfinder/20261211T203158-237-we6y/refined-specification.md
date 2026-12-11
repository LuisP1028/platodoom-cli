# Refined Specification (Auto-Bridged for Run `20261211T203158-237-we6y`)

## Active FS-010 Sandcastle Roster & Mandatory 2-Way Stage 3 File-Ownership Partition
- **Active Stage 2 Planners ONLY:** `architecture-planner` and `implementation-coordinator`. **`planning-coordinator`, `storage-planner`, `optimization-planner`, `stack-planner`, and `visual-planner` are DISABLED for this run.** `architecture-planner` owns the complete end-to-end plan (`architecture-and-dag.md`), including Order A writer execution, `styles/` + `theatrics.md` + `locations` + `seed_bank` + rolling-history schemas, `base_30step` render profile & Colab notebook graph wiring, and `films.py` UI/API updates.
- **Sacred Invariant — Existing Ref2VA Compiler LLM Prompt Strictly Untouched:** `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` in `platodoom/episode_compiler.py` MUST NOT be altered or rewritten. Official 1-sentence MiniMax-H3 style openings are injected immediately before `[Shot 1]` and `retention_analysis` markers (`fully_preserved` vs. `partially_preserved`) are applied deterministically inside `format_ref2va_prompt` (`platodoom/channels.py`).
- **Active Stage 3 Implementers (Strict Zero-Overlap File Ownership — MANDATORY):**
  1. **`storage-implementer`:** Exclusively owns static creative asset files, channel/style/location/seed/profile/history persistence, and deterministic Ref2VA prompt assembly: `styles/photorealistic.md`, `styles/ps2.md`, `styles/claymation.md`, `channels/knightcore/theatrics.md`, `platodoom/channels.py`, and `tests/test_fs010_banks_styles_profiles.py`.
  2. **`architecture-implementer`:** Exclusively owns Order A contextualized Per-Channel Action & Location Writers, compiler/API/UI/bundle wiring, and Colab notebooks: `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/films.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, and `tests/test_fs010_writers_and_notebooks.py`.
- **`implementation-coordinator` MUST preserve this exact 2-way disjoint file-ownership table in `implementation-blueprint.md` and lock exact shared Python function signatures and return dict shapes exported by `platodoom/channels.py` and consumed by `platodoom/channel_writers.py`, `episode_compiler.py`, `gemini_compiler.py`, and `films.py`.**

## Seed Specification (`functional_specification_010.md`)
# Functional Specification 010: Per-Channel Action & Location Writers, `theatrics.md` / `styles/` Separation, `knightcore` Creative Direction, and Selectable 30-Step Base Render Profile

**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Ref2VA Episode Studio, Multi-Channel Creative Writers, Headless Batch Compilation, and Colab Rendering Notebooks)  
**Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Desired `{functionality}` & Scope Boundaries

### 1.1 End-to-End Business Objective
Replace static, repetitive seed playback with a modular, contextualized, **per-channel creative pipeline** sitting strictly **upstream** of the existing MiniMax-H3 Ref2VA Prompt Compiler Node. Instead of using a middleman "variator" LLM to rewrite stale fixed prompts, each channel gains two lightweight, mutually informed creative writers—a **Per-Channel Action Writer** and a **Per-Channel Location Writer**—paired with a clean, official-syntax **Visual Stylization Bank (`styles/`)** and **three selectable render profiles**.

The complete upstream-to-compiler assembly line operates in four deterministic stages (**Order A**):
1. **Stage 0 — Deterministic Code Draw (`<= 10 ms`, `0` LLM calls):**
   - Selects **1 Visual Style** from the `styles/` bank (`photorealistic.md`, `ps2.md`, `claymation.md`) consistent with the active or auto-resolved Render Profile (`realism_30step`, `base_30step`, or `turbo_8step`).
   - Selects **1 Camera Angle** per clip from `camera_styles`.
   - Loads bounded rolling anti-repeat histories (recent actions/props and recent locations).
2. **Stage 1 — Per-Channel Action Writer LLM** *(default fresh generation, with operator/caller option to draw or remix a saved Golden Action Seed directly)*:
   - Reads the channel's **`theatrics.md`** (channel energy, humor, pacing, physics, sound), its small **Golden Action Seed Bank** (few-shot tone anchors), the drawn **Style**, the attached `<Subject 1..K>` count/inventory, dialogue permissions, and recent action/prop history—and generates a brand-new, visually readable raw action beat faithful to the channel's exact theatrics.
3. **Stage 2 — Per-Channel Location Writer LLM** *(default fresh generation, with option to draw a saved Golden Location directly; bypassed cleanly when an explicit `Set` reference image is attached)*:
   - Runs **immediately after Stage 1** so every generated environment physically accommodates the chosen Action and shines in the drawn Style.
   - Reads the chosen **Action**, channel **`theatrics.md`**, channel **Golden Location Bank** (few-shot location anchors), drawn **Style**, and recent location history—and generates a clean, pure, single-identity physical setting.
4. **Stage 3 — Existing Ref2VA Prompt Compiler Node (Strictly Untouched):**
   - Continues to perform its sole responsibility of formatting the combined Scenario (`Action + Location`), drawn Camera Style, channel `theatrics.md` motion/sound feel, and attached references (`<Subject 1..K>`, `<Audio 1..M>`) into MiniMax-H3's structured fields (`summary`, `detailed_description`, `overall_soundscape`).
   - The deterministic 6-section Ref2VA prompt assembler injects the drawn Style's official 1-sentence style opening immediately **before `[Shot 1]`** inside `detailed_description` and applies the Style's official `retention_analysis` marker (`fully_preserved` vs. `partially_preserved`) for person references—matching `MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` verbatim without modifying the Ref2VA Compiler LLM prompt.

### 1.2 Strict Non-Goals & Scope Boundaries
- **Existing Ref2VA Prompt Compiler LLM Prompt Remains Untouched:** Do NOT rewrite, expand, or merge creative ideation into the existing Ref2VA Compiler LLM system prompt. Stage 1 and Stage 2 MUST remain cleanly decoupled upstream stages.
- **No Middleman Variator LLM Node:** A separate middleman "seed-variator" LLM is superseded by the contextualized Per-Channel Action Writer + Per-Channel Location Writer architecture and MUST NOT be added as an extra redundant hop.
- **Initial Channel Scope (`knightcore` Populated; Architecture Multi-Channel Ready):** Only `knightcore` receives populated initial `theatrics.md`, Golden Action Seeds, and Golden Location Examples in this milestone. However, the Writer machinery, file conventions, and persistence contracts MUST be 100% channel-agnostic so any future channel immediately gains its own Action Writer and Location Writer simply by supplying its own `theatrics.md`, Golden Action Seeds, and Golden Location Examples.
- **No Removal of `turbo_8step`:** All three render profiles (`realism_30step`, `base_30step`, `turbo_8step`) MUST remain independently selectable.
- **No Autonomous Cron Job-Producer Loop Yet:** Building the scheduled autonomous producer that samples character reference images from `refs/people/` and automatically enqueues new jobs into `{GCS Single Source of Truth}` (`queue/episodes/`) is deferred to a subsequent milestone. However, Stage 0–3 MUST support headless `gemini` execution so the future cron producer can invoke them directly with zero local `agy` dependency.
- **No Regression to Existing Workflows:** `{Custom Clip Builder}`, verbatim bypass mode, Character Swap, `{Public TikTok-Style Website}` submissions, `{Direct Studio Notebook}` execution, and `{FIFO Batch Notebook}` draining MUST remain 100% functional without collateral breakage.

---

## 2. Verified Runtime Ground Truth & Official MiniMax-H3 Alignment

All requirements in this specification are grounded in direct inspection of the live `platodoom-cli` repository ([channels.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/channels.py), [episode_compiler.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/episode_compiler.py), [gemini_compiler.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/gemini_compiler.py), [aesthetics.md](file:///Users/diesel/desktop/platodoom-cli/channels/knightcore/aesthetics.md), [MiniMax_H3_Episode_Engine.ipynb](file:///Users/diesel/desktop/platodoom-cli/notebooks/MiniMax_H3_Episode_Engine.ipynb), [MiniMax_H3_Episode_Batch.ipynb](file:///Users/diesel/desktop/platodoom-cli/notebooks/MiniMax_H3_Episode_Batch.ipynb)) and verbatim primary-source verification against Hugging Face (`MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`, `VIDEO_PROMPT_WRITING_GUIDE_base_en.md`, and `fal/MiniMax-H3-Realism-People-LoRA/README.md`):

| Verified Ground Truth | Current Gap / Defect | Mandatory Architectural Outcome |
|---|---|---|
| **Official MiniMax-H3 Ref2VA Style Opening** (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §5.2) | Official Full-Reference mode establishes visual stylization in **1–2 plain English sentences immediately *before* `[Shot 1]`** inside `detailed_description` (e.g., *"The target video uses a realistic ... style with warm indoor lighting."*). Current `platodoom` has no style opening line and relies on static live-action wording inside `channels/knightcore/aesthetics.md`. | Introduce dedicated `styles/*.md` files with official 1-sentence MiniMax-H3 style openings placed immediately before `[Shot 1]` by the deterministic 6-section assembler, keeping the Ref2VA Compiler LLM prompt untouched. |
| **Misleading `aesthetics.md` Filename & Overloaded Content** | `channels/knightcore/aesthetics.md` is intended to govern channel **theatrics/energy** (pacing, ragdoll contact physics, diegetic sound), yet its name collides with visual stylizations (`ps2`, `claymation`, `photorealistic`) and embeds a `"Live-action everyday realism"` look line that conflicts with stylized renders. | Rename the per-channel creative energy file to **`channels/<channel_id>/theatrics.md`** (with clean legacy fallback if an unmigrated channel only has `aesthetics.md`) and strip visual stylization look directives from it so `styles/*.md` is the sole authority for visual stylization. |
| **Hardcoded `fully_preserved` in `retention_analysis`** (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §4.1) | Current Ref2VA prompt assembly unconditionally writes `<Subject N>: fully_preserved.` for all people. When `<Picture N>` is a real photograph rendered in **PS2** or **Claymation**, `fully_preserved` pulls the face back toward photography instead of translating the person into low-poly PS2 or clay. | Official MiniMax-H3 defines `partially_preserved` (*"The referenced content is still used, but some defined characteristics are changed or only partially retained"*). Each `styles/*.md` declares its subject retention marker (`fully_preserved` for `photorealistic`; `partially_preserved` for `ps2` and `claymation`). |
| **Binary LoRA Wiring in Colab Notebooks** | Both `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` unconditionally load Realism LoRA (`h3-realism-people-t2v-i2v-r2v.safetensors`) and inject `r34l1sm` on every non-Turbo render, leaving stylized aesthetics with only 8-step draft Turbo. | Add a selectable **`base_30step`** render profile (30 steps, `res_multistep` / `beta`, raw base MiniMax-H3 UNET, zero Realism LoRA, zero Turbo LoRA, zero `r34l1sm`) and honor all three selectable profiles truthfully in both notebooks. |
| **Legacy 18 `knightcore` Seeds Misaligned with True Channel Theatrics** | Legacy v5 `knightcore` seeds are 18 repetitive "invincible tough guy breaks folding tables / shoves strangers in parking lots" gags with hardcoded venue prefixes, causing repetitive scenarios and mismatched tone. | Replace all 18 legacy `knightcore` seeds with the curated **Golden Action Seed Bank** ("two friends joshin' around / deadpan gremlin mischief / casual cartoonish escalation") plus the **Golden Location Bank** (16 clean, pure iconic locations) powering the new `knightcore` Action & Location Writers. |

---

## 3. Data Contracts: `theatrics.md`, `styles/`, Per-Channel Banks & Selectable Render Profiles

### 3.1 Per-Channel `theatrics.md` (Channel Energy, Comedy & Physical Feel)
- **Location & Naming:** Each channel defines its creative energy and theatrics at `channels/<channel_id>/theatrics.md` (persisted/synced cleanly with the channel manifest). If an older custom channel has only a legacy `aesthetics.md` and no `theatrics.md`, read `aesthetics.md` cleanly as a migration fallback without crashing.
- **Strict Responsibility Separation:** `theatrics.md` describes **only**:
  - Comedic / narrative DNA and character dynamics,
  - Pacing, timing, and physical motion/contact feel (e.g., snappy movements, ragdoll physics on forceful contact),
  - Diegetic sound character (e.g., raw environmental ambience and punchy physical impact sound).
- `theatrics.md` MUST NOT specify visual stylization (such as `"live-action photorealism"`, `"claymation"`, or `"PS2 graphics"`), which belongs exclusively to `styles/*.md`.
- **`knightcore` `theatrics.md` Creative Direction:**
  - **Core Vibe:** "Two friends joshin' around" — deadpan everyday mischief, gremlin energy, and casual cartoonish escalation (early YouTube / Adult Swim / Looney Tunes skit spirit, explicitly NOT tough-guy action-movie stunts or "invincible hero vs. generic parking-lot stranger").
  - **Character Dynamics:** Either solo `<Subject 1>` deeply committed to absurd gremlin errands/mischief, OR `<Subject 1>` and `<Subject 2>` messing with each other on equal footing as chaotic peers/frenemies.
  - **Pacing & Payoff:** Crisp 1–2 beat visual arcs readable in `5–7` seconds with zero dialogue required—mundane recognizable setup → sudden absurd escalation, panicked flight, or deadpan instant return to normal.
  - **Motion & Sound:** Rapid, snappy actor movements with ragdoll physics during forceful contact; raw environmental ambience and punchy diegetic physical sound.

### 3.2 Visual Stylization Bank (`styles/*.md`)
1. **Storage & Per-Channel Overrides:**
   - Default visual styles live as **individual, human-editable Markdown files** under `styles/` (one file per starter style), automatically loaded at runtime as the shared default Style Bank for all channels.
   - Each channel inherits all default styles and supports per-channel enable/disable toggles (and optional custom style additions/overrides persisted on the channel manifest).
2. **Required Structure of Each `styles/<style_id>.md` File:**
   - Stable `id` and display `label`,
   - `enabled` default boolean,
   - **Official MiniMax-H3 Style Opening** (1–2 plain English sentences conforming to `VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §5.2, injected immediately before `[Shot 1]` inside `detailed_description`),
   - **Compatible Render Profiles** (explicit list of legal `render_profile` IDs),
   - **Subject Retention Marker** (`fully_preserved` or `partially_preserved`, governing `retention_analysis` for person visual references).
3. **Locked Starter Style Set (3 Simple, Official-Syntax Styles):**

| Style File | Official 1-Sentence MiniMax-H3 Style Opening (Placed Before `[Shot 1]`) | Compatible Render Profiles | Person `retention_analysis` Marker |
|---|---|---|---|
| **`styles/photorealistic.md`** | *"The target video is in a live-action photorealistic style with natural lighting."* | `realism_30step`, `base_30step`, `turbo_8step` | `fully_preserved` |
| **`styles/ps2.md`** | *"The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting."* | `base_30step`, `turbo_8step` *(NEVER `realism_30step`)* | `partially_preserved` |
| **`styles/claymation.md`** | *"The target video is in a handcrafted claymation stop-motion style with matte clay textures and soft studio lighting."* | `base_30step`, `turbo_8step` *(NEVER `realism_30step`)* | `partially_preserved` |

### 3.3 Per-Channel Golden Action Seed Bank (`seed_bank`)
- **Dual Role:**
  1. **Few-Shot Tone Anchors for the Per-Channel Action Writer:** Always supplied to Stage 1 so fresh headless API calls remain locked onto the channel's exact humor and never drift into generic AI slapstick.
  2. **Direct Remix Pool:** Operators or callers MAY explicitly opt to draw or pick a saved Golden Seed directly (bypassing Stage 1 LLM ideation while still running Stage 2 Location Writer + Style/Camera draw + Stage 3 Compiler).
- **`knightcore` Starter Golden Action Seed Bank (Replaces All 18 Legacy v5 Seeds):**
  - All 18 legacy v5 seeds are removed/replaced as defaults for `knightcore` (preserving existing user-authored custom seeds cleanly during migration).
  - Starter `knightcore` Golden Action Seeds consist of the validated flagship/exemplar premises:
    1. **Poker Table Rocket Launcher:** Two friends playing poker at a table → Subject 1 pulls an RPG from under the table and shoots a rocket missile across the table at Subject 2.
    2. **Go-Kart Pizza Delivery:** Subject 1 drives a go-kart maniacally, holding a stack of pizza boxes in one hand and steering with the other.
    3. **Spraypaint Getaway:** Subject 1 is spraypainting a wall and is caught by Subject 2; Subject 1 frantically runs away.
    4. **Dumpster Gremlin Snack:** Subject 1 peeks their head out of a dumpster, looks around, and jumps out of the dumpster with a food item in hand, walking away eating it.
    5. **Hostile Stock Takeover:** Subject 1 is trading stocks on a computer; Subject 2 walks in, slams a chair on Subject 1, and begins trading on the same computer.
    6. **Traffic Cone Heist:** Subject 1 is frantically trying to stuff a bright orange traffic cone into a tiny backpack; Subject 2 walks up and points accusingly, and Subject 1 bolts away at full sprint still clutching the cone.
    7. **Lawnmower Laptop Commute:** Subject 1 speeds past maniacally on a riding lawnmower, steering wildly with one hand while casually typing on an open laptop balanced in the other.
    8. **Vending Machine Gremlin:** Subject 1 looks around nervously, violently shakes a vending machine until snacks pour out the bottom, scoops an armful off the ground, and scurries away hunched over.
    9. **Tuba Ambush:** Subject 1 is peacefully sitting and reading a newspaper; Subject 2 creeps up directly behind them with a giant brass tuba and blasts it right at the back of Subject 1's head, sending Subject 1 leaping out of their seat as the paper flies everywhere.
    10. **Leaf Blower Sabotage:** Subject 1 is carefully balancing a tall tower of paper cups on a table; Subject 2 casually walks up with a leaf blower, blasts the entire tower flying into the air, lowers the blower, and calmly walks away.

### 3.4 Per-Channel Golden Location Bank (`locations`)
- **Per-Channel Ownership & Dual Role:** Every channel owns its own Golden Location Bank (`{id, label, category, enabled, text}` with standard local CRUD: enable/disable, add, edit, delete, reset defaults). It serves as both:
  1. **Few-Shot Anchor Examples** teaching the channel's Location Writer what kinds of environments belong to that channel, and
  2. **Direct Draw Pool** whenever an operator/caller opts to draw a saved location directly instead of generating a fresh one.
- **Pure Single-Identity Location Principle:** Locations MUST stay **clean, pure, and single-identity** (NOT over-decorated mashup rooms). Any "time-travel" or fish-out-of-water comedic contrast arises naturally from placing a modern/gremlin action inside a pure historical/formal/wild setting (or chaotic characters inside a pure modern/formal space), keeping MiniMax-H3 visuals crisp and believable.
- **`knightcore` Starter Golden Location Bank (16 Pure Iconic Locations Across 4 Lanes):**
  - *Everyday Hangouts & Late-Night Spots:*
    1. Wood-paneled basement hangout (cluttered wood-paneled basement with a worn couch, folding table, tangled cords, and a harsh overhead ceiling light)
    2. Messy desk / cramped home office (cramped bedroom office packed with a glowing computer desk, swivel chairs, cluttered shelves, and posters taped to the wall)
    3. A cafe
    4. A diner, late at night
  - *Dead-Serious / Formal Places:*
    5. A formal wooden courtroom with spectators watching
    6. A fancy upscale restaurant with white tablecloths and chandeliers
    7. A quiet art museum gallery with framed paintings and velvet ropes
    8. A glass-walled corporate boardroom overlooking a city skyline
  - *Historical / Wild / Cinematic Worlds:*
    9. Inside an old stone castle
    10. The wooden deck of a pirate ship out at sea
    11. Inside a cramped submarine control room covered in gauges and pipes
    12. A misty stone temple courtyard on a mountaintop
    13. A snowy pine forest clearing at twilight
  - *Iconic Urban / Nostalgic / Chaotic Spots:*
    14. A New York City subway car, packed with people
    15. A blinding neon Times Square crosswalk packed with pedestrians at night
    16. A glowing 1990s indoor arcade packed with humming CRT cabinets

### 3.5 Three Selectable Render Profiles & Strict Compatibility Enforcement
All three render profiles MUST remain **independently selectable** across UI, CLI, and manifests:

| Profile ID | Tier & Purpose | Sampling & LoRA Behavior | `r34l1sm` Trigger Token | Allowed `styles/` |
|---|---|---|---|---|
| **`realism_30step`** *(Existing)* | Production Photorealism | 30 steps (`res_multistep` / `beta`), Realism LoRA active (`h3-realism-people-t2v-i2v-r2v.safetensors`) | **Enforced** | **`photorealistic` ONLY** |
| **`base_30step`** *(New)* | Production Stylized / Unfiltered Base | 30 steps (`res_multistep` / `beta`), **zero Realism LoRA**, **zero Turbo LoRA** (raw MiniMax-H3 base diffusion weights) | **Strictly absent / stripped** | **ALL styles** (`photorealistic`, `ps2`, `claymation`, custom) |
| **`turbo_8step`** *(Existing, Retained)* | Fast Prototyping / Draft | 8 steps (`euler` / `simple`), LightX2V Turbo v1.1 LoRA, zero Realism LoRA | **Strictly absent / stripped** | **ALL styles** |

Mandatory Compatibility Resolution Rules:
1. **Explicitly Locked `realism_30step`:** Stage 0 MUST restrict the `styles/` draw pool exclusively to enabled styles declaring `realism_30step` compatibility (`photorealistic`). If `0` compatible styles are enabled, fail fast with HTTP `400` (`INCOMPATIBLE_STYLE_AND_RENDER_PROFILE`).
2. **Explicitly Locked `base_30step` or `turbo_8step`:** Stage 0 draws from all enabled entries in `styles/` without altering the locked render profile.
3. **Automatic / Unconstrained Profile Mode:** Stage 0 draws an enabled Style first and automatically selects a compatible production render profile (`realism_30step` when `photorealistic` is drawn and Realism LoRA is preferred; `base_30step` whenever any non-photorealistic style such as `ps2` or `claymation` is drawn).
4. **Episode-Level Coherence for Multi-Clip Runs:** Because an `episode.json` manifest carries one episode-level `render_profile`, multi-clip episodes in automatic profile mode MUST resolve to `base_30step` whenever any clip draws a non-photorealistic style (and `realism_30step` only when every clip in the episode is `photorealistic`).
5. **Colab Notebook Execution Parity:** Both `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`) and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`) MUST honor `base_30step` truthfully—wiring the ComfyUI sampler (`res_multistep` / `beta`, `steps=30`) directly to the base MiniMax-H3 UNET with **no Realism LoRA loader**, **no Turbo LoRA loader**, and **zero `r34l1sm` trigger injection**—while leaving `realism_30step` and `turbo_8step` execution behavior intact.

---

## 4. Functional Contract: Contextualized Per-Channel Writers & Stage Handoff

### 4.1 Stage 0 — Deterministic Pre-LLM Draw (`<= 10 ms`, `0` LLM Calls)
1. Resolve active/compatible `styles/` pool per Section 3.5 and draw **1 Style** (`styles/<id>.md`) per clip (or episode-consistent style when requested).
2. Draw **1 enabled Camera Style** per clip from `camera_styles` (avoiding adjacent repeats across multi-clip runs).
3. Load the channel's bounded **rolling anti-repeat histories**:
   - **Recent Actions/Props History** (last `<= 30` entries per channel; up to `<= 10` recent concise action/prop summaries injected into Stage 1),
   - **Recent Locations History** (last `<= 30` entries per channel; up to `<= 10` recent concise location summaries injected into Stage 2).
4. Inspect attached visual references per clip (`1..9` visual refs, `0..3` voice refs `<= 15.0 s`, `<= 12` total):
   - Determine attached person count (`1` vs. `2+` `<Subject N>` slots) and any explicitly attached items/weapons/vehicles or voices (`<Audio 1..M>`).
   - Detect whether an explicit **`Set` visual reference image** is attached or pinned (`location_locked_by_set_ref = true | false`).

### 4.2 Stage 1 — Per-Channel Action Writer LLM (or Direct Golden Seed Draw)
- **Operating Modes:**
  - **Default (`action_source = "writer"`):** Invokes the channel's Action Writer LLM to invent a brand-new raw action premise.
  - **Direct Seed Remix (`action_source = "seed_bank"` or explicit `seed_id`):** Draws or uses a saved entry from the channel's Golden Action Seed Bank directly (`0 ms` Stage 1 LLM cost), preserving its core action, weapons/objects, and `<Subject 1..K>` actor/target roles verbatim.
- **Stage 1 LLM Inputs (Contextualized):**
  - Channel `theatrics.md`,
  - Enabled Golden Action Seeds from the channel's `seed_bank` (few-shot style anchors),
  - Drawn **Style** (`label` + 1-sentence official style opening) so the writer knows the medium (`photorealistic`, `ps2`, `claymation`),
  - Attached `<Subject 1..K>` count and any explicitly attached item/prop/voice references,
  - Channel `dialogue_mode` (`non_verbal_only` vs. `dialogue_allowed`),
  - Bounded recent actions/props anti-repeat history (with explicit directive not to repeat recent props, gags, or templates).
- **Stage 1 Output Contract & Hard Invariants:**
  - Emits a concise, physically clear, **1–2 beat visual action premise** (`1–2` sentences, `<= 450` characters) plus a short `action_tag` / `props_used` summary for rolling anti-repeat tracking.
  - MUST use **only** attached `<Subject 1..K>` slots (never inventing unattached `<Subject N>` tags; solo bit when `1` person is attached unless plain-English bystanders are appropriate, peer/frenemy bit when `2+` people are attached).
  - MUST remain **location-open** (anchoring only what the action itself needs—such as a table, wall, computer, or open floor—without prematurely hardcoding a full venue so Stage 2 can choose the setting).
  - MUST NOT emit spoken dialogue when `dialogue_mode == "non_verbal_only"` and `0` voice references are attached.
  - MUST be physically filmable in a `5–7` second MiniMax-H3 clip (clear, readable silhouettes and physical cause-and-effect; no unreadable micro-text or multi-scene plots).

### 4.3 Stage 2 — Per-Channel Location Writer LLM (or Direct Golden Location Draw / `Set` Lock)
- **Operating Modes:**
  - **`Set` Reference Lock (`location_locked_by_set_ref == true`):** Bypasses Stage 2 completely (`0 ms` LLM cost). The attached `Set` visual reference defines the environment.
  - **Default (`location_source = "writer"`):** Invokes the channel's Location Writer LLM **strictly after Stage 1** so the generated environment fits both the chosen Action and the drawn Style.
  - **Direct Location Draw (`location_source = "location_bank"` or explicit `location_id`):** Draws or uses a saved entry from the channel's Golden Location Bank (`0 ms` Stage 2 LLM cost), avoiding recent location IDs.
- **Stage 2 LLM Inputs (Contextualized):**
  - The chosen **Action** from Stage 1 (whether freshly generated or drawn from Golden Seeds),
  - Channel `theatrics.md`,
  - Enabled Golden Location Examples from the channel's `locations` bank (few-shot anchors across everyday hangouts, formal places, historical/wild worlds, and iconic urban/nostalgic spots),
  - Drawn **Style** (`label` + 1-sentence official style opening) so the writer picks an environment that reads powerfully in that style without duplicating or contradicting the style opening,
  - Bounded recent locations anti-repeat history (explicitly forbidding repeating recent settings or cliché defaults).
- **Stage 2 Output Contract & Hard Invariants:**
  - Emits a concise, concrete, **clean single-identity physical location** (`1–2` sentences, `<= 350` characters) plus a compact `location_tag` for rolling anti-repeat tracking.
  - MUST physically accommodate the chosen Action (e.g., open path/deck/lane for a moving go-kart or lawnmower; interior wall/alley/surface for spraypainting; surface/table space for a table/computer bit) without altering, softening, or replacing the Stage 1 Action, its key weapons/objects, or `<Subject 1..K>` roles.
  - MUST avoid cluttered gimmick-mashup rooms (keep the location pure and authentic so any "time-travel" contrast comes cleanly from the Action colliding with the Location).

### 4.4 Stage 3 — Handoff Into Untouched Ref2VA Prompt Compiler & Prompt Assembler
- Combine Stage 1 Action + Stage 2 Location cleanly into the clip's plain-English `Scenario` (preserving exact `<Subject 1..K>` and `<Audio 1..M>` tokens) and pass it—alongside the drawn `Camera Style`, channel `theatrics.md` (motion/physics/sound), resolved `render_profile`, and attached references—into the **existing untouched Ref2VA Prompt Compiler Node**.
- During deterministic 6-section Ref2VA prompt assembly (`subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`):
  1. Prepend the drawn Style's official 1-sentence opening line immediately **before `[Shot 1]`** inside `detailed_description` (matching `VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §5.2 verbatim).
  2. Emit each person reference's `retention_analysis` line using the drawn Style's declared marker (`fully_preserved` for `photorealistic`; `partially_preserved` for `ps2` and `claymation`).
  3. Enforce `r34l1sm` strictly when `render_profile == "realism_30step"` and strictly strip/omit `r34l1sm` for `base_30step` and `turbo_8step`.
- **Single-Clip & Multi-Clip Parity:** Works identically for `1`-clip runs (including automated/website jobs) and `1..24`-clip montage episodes (`3..8` default), running Stage 1 & Stage 2 per clip (or batched per episode) while guaranteeing distinct non-repeating actions, locations, and camera styles across clips.
- **Telemetry & History Recording:**
  - Persist full upstream provenance on the compiled manifest/clip telemetry (`action_source`, `source_seed_id`, `location_source`, `source_location_id`, `location_locked_by_set_ref`, `style_id`, `camera_style_id`, `resolved_render_profile`, `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`).
  - Append `action_tag` and `location_tag` to the channel's bounded rolling anti-repeat histories atomically upon successful generation.
  - Operator bypass (`verbatim` mode or explicit user-typed custom scenario) skips Stage 1 and Stage 2 cleanly (`0 ms` LLM cost).

### 4.5 Multi-Backend Parity
- Both Per-Channel Writers (Stage 1 and Stage 2) MUST support the exact same selectable backend options already used by compilation:
  - **`gemini`** (direct Gemini API — default for unattended SSH Server Mac headless cron/automation, zero local `agy` dependency),
  - **`agy-local`** (local headless `agy` binary for local studio runs),
  - **`qwen3.8-27b`** (optional warm-only Colab serving endpoint with existing lease protection).
- **Zero Silent Backend Fallback:** If the selected backend is unavailable, unauthenticated, or fails, fail fast with structured actionable diagnostics—never silently falling back to another backend or silently emitting an ungenerated placeholder.

---

## 5. Operational & Performance Budgets

| Operational Dimension | Mandatory Budget / Ceiling | Verification Basis |
|---|---|---|
| **Stage 0 Deterministic Draw** | `<= 10 ms` wall-clock, `0` LLM calls, `0` network roundtrips (`O(N)` over bank size `<= 500` entries) | In-memory style/profile resolution, camera draw, and history lookup |
| **Stage 1 Action Writer Latency** | `gemini`: hard timeout `<= 25.0 s` (1-clip) / `<= 40.0 s` (multi-clip); `agy-local`: `<= 55.0 s` / `<= 85.0 s`; `qwen3.8-27b`: warm probe `<= 5.0 s`, inference `<= 55.0 s` | Bounded concise output (`<= 450` chars/clip) |
| **Stage 2 Location Writer Latency** | `gemini`: hard timeout `<= 25.0 s` (1-clip) / `<= 40.0 s` (multi-clip); `agy-local`: `<= 55.0 s` / `<= 85.0 s`; `qwen3.8-27b`: warm probe `<= 5.0 s`, inference `<= 55.0 s` | Bounded concise output (`<= 350` chars/clip); `0 ms` when `Set` ref attached |
| **Compound End-to-End Compile Budget (`gemini`)** | Stage 0 + Stage 1 + Stage 2 + Stage 3 (untouched Ref2VA Compiler) `<= 95.0 s` total per single-clip job (typical target `<= 25.0 s` on `gemini-2.5-flash`) | Keeps automated headless batch sweeps responsive and predictable |
| **Rolling Anti-Repeat History Window** | Strictly capped at `<= 30` entries per channel for actions and `<= 30` for locations (`<= 10` recent items injected per LLM prompt); disk footprint `<= 256 KiB` per channel; crash-safe atomic writes | `O(1)` prompt token overhead (`<= 400` tokens) regardless of lifetime run volume |
| **MiniMax-H3 Reference Caps** | Strictly `<= 9` visual refs, `<= 3` voice refs (`<= 15.0 s` each), `<= 12` total refs per clip | Never altered or violated by upstream writers |
| **GPU Spend on Upstream Failure** | `0` GPU units / `0` Colab notebook boots whenever Stage 0, Stage 1, or Stage 2 fails | Fail-fast gate prior to manifest publication or GCS queue insertion |

---

## 6. Edge Cases, Failure Modes & Deterministic Recovery

1. **Empty or All-Disabled Banks:**
   - `0` enabled styles in `styles/` → fail fast with HTTP `400` (`EMPTY_STYLE_BANK`).
   - `action_source == "seed_bank"` with `0` enabled seeds → fail fast with HTTP `400` (`EMPTY_SEED_BANK`).
   - `location_source == "location_bank"` (without an attached `Set` ref) with `0` enabled locations → fail fast with HTTP `400` (`EMPTY_LOCATION_BANK`).
   - Writer modes (`action_source == "writer"` / `location_source == "writer"`) on a brand-new custom channel with `0` Golden Examples MAY still run from `theatrics.md` if `theatrics.md` is non-empty, or fail fast with HTTP `400` if both `theatrics.md` and the anchor bank are empty.
2. **Locked `realism_30step` with Zero Enabled Photorealistic Styles:**
   - Fail fast immediately with HTTP `400` (`INCOMPATIBLE_STYLE_AND_RENDER_PROFILE`)—never silently switch render profiles or render a stylized aesthetic through Realism LoRA.
3. **Explicitly Attached `Set` Reference Image:**
   - Sets `location_locked_by_set_ref = true`, skips Stage 2 Location Writer (`0` LLM calls), and leaves the attached `<Subject N>` set reference as the authoritative environment.
4. **Subject-Count Mismatch & Reference Grounding:**
   - Stage 1 Action Writer MUST respect the exact number of attached person references (`1` person → solo gremlin bit or plain-English bystander; `2+` people → `<Subject 1>` / `<Subject 2>` peer bit).
   - If Stage 1 or Stage 2 emits unattached `<Subject N>` tags, empty text, malformed JSON, or forbidden dialogue when `dialogue_mode == "non_verbal_only"` and `0` voice refs are attached: allow at most **`1` bounded retry** (visibly logged in telemetry) with explicit violation feedback; if still invalid, fail fast (`WRITER_CONTRACT_VIOLATION`) with `0` downstream Ref2VA or GPU execution.
5. **Upstream Backend Auth, Billing, Quota, or Timeout Errors:**
   - Fatal auth/billing errors (`401`/`402`/`403`) fail immediately with `0` retries and actionable operator diagnostics.
   - Transient network/timeout errors fail fast after `<= 1` bounded retry within hard timeout; never silently substitute a hardcoded fallback prompt.
6. **Legacy Channel Backwards Compatibility (`aesthetics.md` → `theatrics.md`):**
   - Existing channels that still have `aesthetics.md` without `theatrics.md` MUST continue loading cleanly without errors, while `knightcore` and newly created channels write and read `theatrics.md`.
7. **Corrupted or Missing Rolling History State:**
   - Missing history initializes cleanly as empty (`[]`).
   - Unreadable/corrupted history raises a visible diagnostic warning/error without corrupting channel manifests, and subsequent valid saves use atomic temp-file-and-rename replacement.
8. **Custom Scenario / Verbatim Bypass:**
   - When an operator supplies an explicit custom scenario (e.g., in `{Custom Clip Builder}` or website Custom Scene with user text) or enables `verbatim` mode, Stage 1 and Stage 2 MUST NOT overwrite the operator's text; only Stage 0 style/camera/profile resolution (when requested) and Stage 3 apply.

---

## 7. Verifiable `{correct required outputs}` & Acceptance Criteria

The implementation is `{sufficient}` ONLY when all of the following observable `{correct required outputs}` are verified against real execution paths (real prompt assembly, real schema/asset validation, real backend boundary checks, and real notebook graph verification):

1. **Untouched Ref2VA Compiler LLM Guarantee:**
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` and existing Ref2VA Compiler regression tests pass with zero unintended drift; Stage 1 and Stage 2 execute strictly upstream of Stage 3.
2. **Official MiniMax-H3 `styles/` Syntax & Retention Assembly:**
   - `styles/photorealistic.md`, `styles/ps2.md`, and `styles/claymation.md` load deterministically in `<= 10 ms` as shared defaults with per-channel enable/disable toggles.
   - Compiled `detailed_description` places the exact drawn 1-sentence official style opening immediately **before `[Shot 1]`** (matching `VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §5.2).
   - Compiled `retention_analysis` emits `fully_preserved` for person references under `photorealistic` and `partially_preserved` for person references under `ps2` and `claymation`.
3. **Clean `theatrics.md` Separation & `knightcore` Bank Replacement:**
   - `channels/knightcore/theatrics.md` defines `knightcore`'s comedic/physical/sound energy with zero conflicting visual stylization look directives; legacy `aesthetics.md` fallback works without error for unmigrated channels.
   - `knightcore`'s default Golden Action Seed Bank contains the 10 agreed premises (replacing all 18 legacy v5 seeds), and its default Golden Location Bank contains the 16 agreed clean, pure iconic locations.
4. **Contextualized Order A Writer Execution & Anti-Repeat Verification:**
   - Running `>= 3` consecutive `knightcore` generations produces:
     - `3` distinct, non-repeating actions matching `knightcore` theatrics and the exact attached `<Subject 1..K>` count,
     - `3` distinct, clean single-identity physical locations physically compatible with each clip's action (and none duplicating recent rolling-history entries),
     - Direct Golden Seed remix mode (`action_source = "seed_bank"`) preserves the drawn seed's core action, weapons, and actor/target roles verbatim while Stage 2 invents a fitting fresh location.
   - Attaching a `Set` reference sets `location_locked_by_set_ref == true` and executes `0` Stage 2 Location Writer LLM calls.
5. **Render Profile Selectability & Notebook Graph Fidelity:**
   - `realism_30step`, `base_30step`, and `turbo_8step` are all independently selectable.
   - Locking `realism_30step` selects ONLY `photorealistic` (and returns HTTP `400` if `photorealistic` is disabled).
   - Drawing `ps2` or `claymation` in automatic mode resolves to `base_30step` with `use_realism_lora == false` and zero occurrences of `r34l1sm` anywhere in the assembled prompt.
   - Both `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` construct a 30-step ComfyUI graph (`res_multistep` / `beta`, `steps=30`) wired directly to the base MiniMax-H3 UNET with **zero Realism LoRA loader**, **zero Turbo LoRA loader**, and **zero `r34l1sm` token** when executing a `base_30step` manifest, while continuing to execute `realism_30step` and `turbo_8step` unchanged.
6. **Multi-Backend Parity & Fail-Fast Discipline:**
   - Stage 1 and Stage 2 execute cleanly across `gemini`, `agy-local`, and `qwen3.8-27b`, persist rolling histories atomically within `<= 30` entry caps, and fail fast with structured diagnostics (and `0` GPU allocation) on invalid/empty banks, backend auth/timeout failures, or repeated contract violations.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 010

**Run ID:** `20261211T203158-237-we6y`  
**Branch:** `agent/codebase-mapper-20261211T203158-237-we6y`  
**Spec Anchor:** `functional_specification_010.md`  
**Glossary Anchor:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a dual-runtime Python + Node.js CLI/studio application (stdlib-first Python core in `platodoom/`, Node launcher wrapper in `bin/platodoom.mjs`, embedded Studio web app in `platodoom/films.py`, standalone public website backend in `platodoom/web_api.py` + `server/app.py`, static public frontend in `web/`, and Google Colab ComfyUI rendering notebooks in `notebooks/`).

### Active Directory Layout (Relevant to Spec 010)
```text
platodoom-cli/
├── bin/platodoom.mjs                       # Node CLI launcher & hermetic bundle digest sync (RUNTIME_BUNDLE_MANIFEST)
├── package.json                            # npm package `files` whitelist (must include `styles/`)
├── LANGUAGE.md                             # Authoritative evaluation glossary & PLATODOOM // FILMS domain vocabulary
├── channels/
│   └── knightcore/
│       └── aesthetics.md                   # EXISTING (5 lines) — contains conflicting "Live-action everyday realism" line; to be replaced by `theatrics.md`
├── styles/                                 # MISSING — must be created with `photorealistic.md`, `ps2.md`, `claymation.md`
├── platodoom/
│   ├── __init__.py                         # Lazy public re-exports
│   ├── bundle.py                           # Hermetic runtime bundle manifest (`RUNTIME_BUNDLE_MANIFEST`) — must match `bin/platodoom.mjs` verbatim
│   ├── config.py                           # `~/.platodoom/config.json` schema (`DEFAULT_USER_CONFIG_SCHEMA`), atomic 0o600 writes
│   ├── channels.py                         # Channel domain store, render profile registry, Seed Bank, Camera Styles, 6-section Ref2VA prompt assembler/validator, GCS & Drive stores
│   ├── episode_compiler.py                 # Ref2VA Prompt Compiler Node (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` — STRICTLY UNTOUCHED), multi-clip/single-clip/reroll/verbatim compilation across `agy-local`, `gemini`, `qwen3.8-27b`
│   ├── gemini_compiler.py                  # Direct Gemini API structured JSON client (`invoke_gemini_structured_json`), website Custom Scene & Swap compilers, `PENDING_COMPILE -> QUEUED` sweep
│   ├── films.py                            # Localhost Studio HTTP server (`FilmsLocalServer` / `FilmsRequestHandler`), `/api/channels/*` CRUD & compile routes, embedded Studio HTML/JS (`_render_studio_html`), `run_films_cli`
│   ├── films_colab.py                      # Direct Studio & FIFO Batch Colab notebook `@param` stamping, manifest profile alignment (`_align_manifest_for_target_profile`), Selenium launcher
│   ├── batch_queue.py                      # GCS OCC FIFO queue (`queue/{episodes,swap}/`), covering metadata index, demand inspection, job transitions
│   ├── batch_orchestrator.py               # Cron orchestrator tick: compile sweep -> demand inspect -> conditional Colab batch launch
│   ├── gcs_storage.py                      # Pure-stdlib GCS JSON/binary client, CAS updates, `{Web Delivery Packaging}`
│   ├── web_api.py                          # SSH Server Mac public website HTTP API (`WebApiService` / `WebApiHTTPHandler`)
│   ├── character_swap.py                   # Character Swap V1.5 domain module (out-of-scope, must remain regression-free)
│   └── person_ortho.py                     # Gemini ortho synthesis & `FatalGeminiAuthOrBillingError` / `_classify_gemini_fatal_error`
├── notebooks/
│   ├── MiniMax_H3_Episode_Engine.ipynb     # `{Direct Studio Notebook}` 30-step renderer (currently hardcodes Realism LoRA + `r34l1sm`)
│   ├── MiniMax_H3_Episode_Batch.ipynb      # `{FIFO Batch Notebook}` warm drainer (currently binary Turbo vs. Realism LoRA; forces website jobs to `realism_30step`)
│   └── MiniMax_H3_Prompt_Lab_Turbo8.ipynb  # `{Direct Studio Notebook}` 8-step Turbo draft renderer (retained untouched)
├── scripts/
│   └── batch_cron_orchestrator.py          # Headless cron entrypoint calling `run_batch_orchestrator_tick`
├── server/
│   ├── app.py                              # Public website API server entrypoint
│   └── seed_starter_assets.py              # Starter GCS assets & channel manifest seeder
├── web/
│   └── js/create-deck.js                   # Static `{Public TikTok-Style Website}` Create Deck
└── tests/
    ├── test_batch_storage_and_compiler.py  # Batch queue, Gemini compiler, notebook AST/secret/param & wire interop tests
    ├── test_batch_architecture_and_ui.py   # Conditional batch launch, Studio HTTP routes, V8 JS check, Node/Python `RUNTIME_BUNDLE_MANIFEST` parity test
    └── test_web_api.py                     # Website API CORS, Custom Scene caps/auto-seed, Swap, and job status tests
```

### Active Entry Points
1. **Local Studio Server & UI:** `platodoom films` -> `platodoom/films.py:run_films_cli()` (`L18078`) -> `ensure_films_server()` -> `FilmsLocalServer` (`L14938`) exposing `/api/channels/*` and embedded Studio HTML/JS (`_render_studio_html`, `L4234-L14614`).
2. **Episode / Clip Compilation Core:**
   - Multi-clip & montage compilation: `platodoom/episode_compiler.py:compile_episode_prompts()` (`L2337-L2573`)
   - Single-clip `{Custom Clip Builder}` & website custom scene: `platodoom/episode_compiler.py:compile_single_custom_clip()` (`L2968-L3301`)
   - Single-clip re-roll: `platodoom/episode_compiler.py:reroll_single_clip()` (`L2576-L2856`)
   - Verbatim zero-LLM bypass: `platodoom/episode_compiler.py:compile_verbatim_episode()` (`L2058-L2242`)
3. **Headless Gemini Website / Batch Compilation:**
   - Inline website submission: `platodoom/web_api.py:WebApiService.submit_custom_scene()` (`L1580-L1654`) -> `platodoom/gemini_compiler.py:compile_website_custom_scene_submission()` (`L553-L743`)
   - Headless cron sweep: `scripts/batch_cron_orchestrator.py:main()` -> `platodoom/batch_orchestrator.py:run_batch_orchestrator_tick()` (`L399-L820`) -> `platodoom/gemini_compiler.py:sweep_pending_compile_jobs()` (`L1057-L1250`)
4. **Colab Notebook Staging & Execution:**
   - Direct Studio: `POST /api/channels/<cid>/colab/launch` -> `platodoom/films_colab.py:launch_episode_on_colab()` (`L1336`) -> `stage_episode_colab_notebook()` (`L441`) -> `build_configured_episode_notebook_dict()` (`L210`)
   - FIFO Batch: `POST /api/batch/launch` / cron orchestrator -> `platodoom/films_colab.py:launch_conditional_batch_on_colab()` (`L2794`) -> `stage_batch_colab_notebook()` (`L2114`) -> `build_configured_batch_notebook_dict()` (`L1904`)

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Current Compilation & Render Dataflow (Pre-Spec 010)
```text
[Operator / Website / Batch Sweep]
   │
   ├─► Channel State Load:
   │     • Local prefs: ~/.platodoom/config.json -> films.channels.<cid>
   │     • Remote SSOT: gs://<bucket>/channels/<cid>/channel.json (ChannelGCSStore)
   │     • Local repo markdown: channels/<cid>/aesthetics.md (load_channel_aesthetics_markdown)
   │     • Banks currently stored on channel.json & prefs: `seed_bank` (18 legacy v5 knightcore seeds), `camera_styles` (5 defaults)
   │     • NO `styles/` bank, NO `locations` bank, NO rolling anti-repeat history
   │
   ├─► Static Scenario Selection (NO Action Writer, NO Location Writer):
   │     • Montage (`compile_episode_prompts`): draws `clip_count` entries from `seed_bank` (`draw_distinct_seeds`) + `camera_styles` (`draw_distinct_camera_styles`)
   │     • Website blank scenario (`compile_website_custom_scene_submission`): `select_website_auto_seed_and_costar()` draws 1 `seed_bank` entry + fills Subject 2 co-star from `refs/people/` if needed
   │     • Custom Clip Builder (`compile_single_custom_clip`): uses operator `situation` or `raw_prompt`
   │
   ├─► Ref2VA Prompt Compiler Node (`episode_compiler.py`):
   │     • System prompt: `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`)
   │     • User prompt embeds `aesthetics.md` + raw Scenario + Camera Style + `<Subject 1..K>` / `<Audio 1..M>` slot inventory
   │     • Backends: `agy-local` (`_invoke_headless_agy`), `gemini` (`invoke_gemini_structured_json`), `qwen3.8-27b` (`_compile_via_warm_qwen`)
   │     • Returns JSON fields: `summary`, `detailed_description` (`[Shot 1] ...`), `overall_soundscape`
   │
   ├─► Deterministic 6-Section Ref2VA Prompt Assembly (`channels.py:format_ref2va_prompt` L1745-L1974):
   │     • Emits `subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`, `overall_soundscape:`, `non_diegetic_music:`
   │     • Hardcodes `<Subject N> (appears in [Shot 1]): fully_preserved.` for ALL person refs (L1918)
   │     • Injects `r34l1sm` into `summary:` whenever `use_realism_lora=True`; strips `r34l1sm` when `turbo_8step` / `use_realism_lora=False`
   │     • NO official style opening sentence before `[Shot 1]`
   │
   ├─► Manifest Validation (`channels.py:validate_episode_manifest` L3798-L4297):
   │     • Enforces `1..9` visual refs, `0..3` voice refs (`<= 15.0s`), `<= 12` total refs (`validate_clip_reference_caps`)
   │     • Enforces `validate_ref2va_prompt()` (bijection, 0 ghost refs, dialogue guard, Turbo `r34l1sm` guard)
   │     • Normalizes `render_profile` via `resolve_render_profile()` (currently only `realism_30step` or `turbo_8step`)
   │     • WHITELISTS `clip_out` (`L4154-L4176`) and `compiler_telemetry` (`L4232-L4238`) — drops unrecognized keys!
   │
   └─► Storage & Colab Execution:
         • Direct Studio: publishes `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json`, stages `0o600` `.ipynb` in `<PLATODOOM_HOME>/colab_staged/<cid>/<ep_id>/` + GCS backup
         • FIFO Batch: writes `gs://<bucket>/queue/episodes/<batch_job_id>.json` with `bj_profile` custom metadata
         • `MiniMax_H3_Episode_Engine.ipynb` (Cell 5): ALWAYS attaches node `"17"` (`LoraLoaderModelOnly`, Realism LoRA) + injects `r34l1sm`
         • `MiniMax_H3_Episode_Batch.ipynb` (Cell 5): binary `if use_turbo ... else: Realism LoRA`; forces `job_source == "website"` -> `realism_30step`
```

### 2.2 Persistence & Storage Locations
| Storage Layer | Path / Prefix | Current Contents | Spec 010 Additions / Updates |
|---|---|---|---|
| **Repo Tracked Creative Files** | `channels/knightcore/aesthetics.md` | 5-line aesthetics markdown with conflicting live-action Look line | Replace with `channels/knightcore/theatrics.md` (clean energy/comedy/motion/sound only); keep legacy `aesthetics.md` read fallback in loader |
| **Repo Shared Style Bank** | `styles/*.md` *(missing)* | Does not exist | Add `styles/photorealistic.md`, `styles/ps2.md`, `styles/claymation.md` |
| **Local User Config (`0o600`)** | `~/.platodoom/config.json` (or `$PLATODOOM_HOME/config.json`) | `films.channels.<cid>`: `aesthetic_vibe`, `render_profile`, `compiler_backend`, `seed_bank`, `last_random_seed_id`, exclusions | Add `theatrics_markdown` / `locations` / `styles` overrides / `action_source` / `location_source`; allow `"gemini"` in `compiler_backend` and `"base_30step"` in `render_profile` |
| **Local Rolling Anti-Repeat History (`0o600`)** | `<PLATODOOM_HOME>/channel_history/<cid>.json` *(new)* | Does not exist | Per-channel atomic temp-file-and-rename JSON capped at `<= 30` actions/props + `<= 30` locations (`<= 256 KiB`) |
| **GCS Channel Manifest (SSOT)** | `gs://<bucket>/channels/<cid>/channel.json` | `schema_version`, `aesthetic_vibe`, `aesthetics_markdown`, `style_bible`, `camera_styles`, `seed_bank`, `sticky_render_profile` | Persist `theatrics_markdown`, `locations` (16 knightcore defaults), `styles` (per-channel enable toggles / custom overrides), upgraded 10-seed `seed_bank` |
| **GCS Episode Manifest** | `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json` | `render_profile`, `video_spec`, `assets`, `clips`, `compiler_telemetry` | Preserve `base_30step` profile & full Stage 0–2 provenance fields on `clips[]` and `compiler_telemetry` |
| **GCS Batch Queue** | `gs://<bucket>/queue/episodes/<batch_job_id>.json` | `render_profile_id`, `bj_profile` custom metadata | Already string-agnostic for `render_profile_id` (`"base_30step"` works cleanly; `_queue_requires_turbo_preload` only triggers on `"turbo_8step"`) |

---

## 3. Existing Modules & Functions to Reuse (Zero Shadow Code)

Downstream planners and implementers MUST reuse and extend these verified existing primitives:

### 3.1 `platodoom/channels.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `RENDER_PROFILE_REGISTRY` (`L139-L180`) | `Dict[str, Dict[str, Any]]` | Add `"base_30step"` entry (`steps=30`, `sampler="res_multistep"`, `scheduler="beta"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`, `backing_notebook="notebooks/MiniMax_H3_Episode_Engine.ipynb"`). |
| `VALID_COMPILER_BACKENDS` (`L135`) | `Tuple[str, ...] = ("agy-local", "qwen3.8-27b")` | Extend to `("agy-local", "qwen3.8-27b", "gemini")` so channel preferences match `episode_compiler.COMPILER_BACKENDS` (`L88`). |
| `load_channel_aesthetics_markdown` (`L274-L313`) | `(channel_id=..., *, channel_manifest=None, repo_dir=None) -> str` | Extend / add `load_channel_theatrics_markdown(...)` reading `theatrics_markdown` -> `channels/<cid>/theatrics.md` -> fallback `aesthetics_markdown` -> `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> default theatrics; retain `load_channel_aesthetics_markdown` as alias. |
| `resolve_aspect_ratio_dimensions` (`L636-L696`) | `(aspect_ratio="9:16", *, render_profile=None, strict=True) -> Dict[str, Any]` | Reuse directly — already checks `is_turbo = rp_id in ("turbo_8step", ...)` so `base_30step` gets production `768x1344` / `1344x768`. |
| `validate_clip_reference_caps` (`L770-L872`) | `(visual_refs, voice_refs=()) -> Dict[str, int]` | Reuse directly for Stage 0 and all entrypoints (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` total). |
| `normalize_seed_bank` (`L917-L979`), `upgrade_legacy_seed_bank` (`L989-L1065`), `apply_seed_bank_action` (`L1068-L1192`), `draw_random_seed` (`L1195-L1230`), `draw_distinct_seeds` (`L1233-L1277`) | Standard Seed Bank CRUD & deterministic draw | Reuse & extend: replace `KNIGHTCORE_DEFAULT_SEED_BANK` (`L335-L534`) with the 10 Spec §3.3 Golden Action Seeds; update `upgrade_legacy_seed_bank` to detect legacy v5 defaults and migrate cleanly while preserving custom seeds & emptied `[]`. Mirror this exact CRUD/draw pattern for Golden Locations (`locations`). |
| `normalize_camera_styles` (`L1285-L1312`), `draw_distinct_camera_styles` (`L1315-L1355`) | `(camera_styles, count, *, avoid_style_ids=(), rng=None) -> List[Dict[str, Any]]` | Reuse directly in Stage 0 deterministic draw. |
| `format_ref2va_prompt` (`L1745-L1974`) | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A") -> str` | Extend with optional `style_opening: str = ""` and `person_retention_marker: str = "fully_preserved"` parameters: prepend `style_opening` immediately before `[Shot 1]` inside `detailed_description` (after fallback `summary_clean` extraction, avoiding duplicate injection) and emit `person_retention_marker` at `L1918`. |
| `validate_ref2va_prompt` (`L1977-L2159`) | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only") -> Dict[str, str]` | Reuse directly; `L2140` already enforces `FORBIDDEN_PROFILE_COMBO` whenever `use_realism_lora is False` (covers `base_30step` automatically). |
| `list_render_profiles` (`L2391-L2396`) | `() -> List[Dict[str, Any]]` | Extend to return `realism_30step`, `base_30step`, `turbo_8step` AND accept optional `channel_kind: Optional[str] = None` (fixes existing latent `TypeError` at `platodoom/films.py:16350`!). |
| `resolve_render_profile` (`L2459-L2579`) | `(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None) -> Dict[str, Any]` | Extend for `base_30step` (plus strict guard forbidding `use_realism_lora=True` or `realism_lora_strength > 0` when `base_30step` is explicitly selected). |
| `validate_episode_manifest` (`L3798-L4297`) | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` | Reuse & extend `clip_out` (`L4154-L4176`) and `telemetry_out` (`L4232-L4238`) to preserve Stage 0–2 provenance keys. |

### 3.2 `platodoom/episode_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) | `str` constant | **DO NOT MODIFY** (hard Spec §1.2 & §7.1 invariant). |
| `check_plain_agy_preflight` (`L174-L197`) | `(*, env=None) -> Dict[str, Any]` | Reuse directly for `agy-local` Stage 1 & Stage 2 writers. |
| `_extract_json_object_from_text` (`L299-L357`) | `(raw_text: str) -> Dict[str, Any]` | Reuse directly for JSON extraction across all 3 writer backends. |
| `_invoke_headless_agy` (`L360-L481`) | `(prompt, *, schema, timeout_sec, env=None, subprocess_fn=None, agy_bin=None, add_dirs=()) -> Tuple[Dict[str, Any], float]` | Reuse directly for `agy-local` Stage 1 & Stage 2 writers (passing writer-specific schemas and `55.0s`/`85.0s` timeouts). |
| `probe_warm_qwen_endpoint` (`L211-L245`) & `_compile_via_warm_qwen` (`L2248-L2331`) | `(*, prompt, craft_question="", env=None, qwen_client_fn=None, mcp_call_fn=None) -> Tuple[Dict[str, Any], float]` | Parameterize optional `system_prompt: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `timeout_sec: float = 55.0`, `probe_timeout_sec: float = 5.0` so Stage 1 & Stage 2 reuse warm-only discovery + Spec 880 lease protection (`acquire_films_llm_lease` / `release_films_llm_lease`) with zero duplicate Qwen client code. |
| `_build_clip_ref2va_prompt` (`L1673-L1809`) | `(rc, *, refs, voice_refs=(), subjects, items, sets, render_profile, dialogue_mode, music_mode, prune_unused_voices=True)` | Extend with optional `style_spec: Optional[Mapping[str, Any]] = None` forwarding `style_opening` + `person_retention_marker` to `format_ref2va_prompt()`. |
| `compile_episode_prompts` (`L2337-L2573`) & `compile_single_custom_clip` (`L2968-L3301`) | Public Stage 3 entrypoints | Wire Order A upstream pipeline (Stage 0 -> Stage 1 -> Stage 2 -> Stage 3) cleanly ahead of `_build_episode_compiler_prompt` / Stage 3 LLM call, bypassing Stage 1 & 2 on verbatim / explicit custom scenario inputs. |

### 3.3 `platodoom/gemini_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `invoke_gemini_structured_json` (`L223-L376`) | `(*, system_prompt, user_prompt, response_schema, api_key=None, model_id=None, timeout_sec=45.0, config=None, env=None, genai_client_fn=None) -> Tuple[Dict[str, Any], float]` | Reuse directly for Stage 1 Action Writer & Stage 2 Location Writer on `backend="gemini"` — already implements single-key resolution (`resolve_compiler_gemini_api_key`), `google-genai` SDK + stdlib REST fallback, `FatalGeminiAuthOrBillingError` (`401`/`402`/`403`, `0` retries), and `<= 1` transient retry within hard timeout! |
| `select_website_auto_seed_and_costar` (`L409-L522`) | `(store, channel_id, *, attached_visual_refs, channel_manifest, rng_seed=None)` | Reuse co-star selection logic when website blank-scenario auto-generation needs a second person reference. |
| `compile_website_custom_scene_submission` (`L553-L743`) | `(store, submission, *, channel_id=None, timeout_sec=45.0, config=None, env=None, genai_client_fn=None)` | Currently hardcodes `render_profile = "realism_30step"` (`L609`, `L661`) and draws only from `seed_bank`. Update carefully to integrate Stage 0 style/profile resolution while preserving full backward compatibility with existing tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`). |

### 3.4 `platodoom/config.py`
- `atomic_write_json` / `platodoom/films.py:_atomic_write_json_0600` (`L256-L298`) and `resolve_platodoom_home` (`platodoom/config.py`) — reuse directly for crash-safe atomic rolling anti-repeat history persistence (`0o600` temp-file + `os.replace`).

---

## 4. Required Code Edits, New Components & Callers

### 4.1 New Files & Modules Required
1. **`channels/knightcore/theatrics.md`** *(replaces `channels/knightcore/aesthetics.md`)*:
   - Pure comedic/narrative DNA ("two friends joshin' around" / deadpan gremlin mischief / casual cartoonish escalation), character dynamics (solo `<Subject 1>` vs. peer `<Subject 1>`/`<Subject 2>`), 1–2 beat `5–7s` pacing, snappy motion + ragdoll contact physics, raw diegetic sound — **zero visual stylization look directives**.
2. **`styles/photorealistic.md`**, **`styles/ps2.md`**, **`styles/claymation.md`**:
   - Human-editable Markdown files defining `id`, `label`, `enabled`, official 1-sentence MiniMax-H3 style opening (Spec §3.2 exact text), `compatible_render_profiles`, and `person_retention_marker` (`fully_preserved` vs. `partially_preserved`).
3. **New Creative Writer / Style / History Module(s)** (e.g., `platodoom/styles.py` + `platodoom/creative_writers.py`, or unified `platodoom/creative_writers.py`):
   - **Style Bank loader & Stage 0 profile/style compatibility resolver:** `load_default_styles_bank()`, `resolve_channel_styles()`, `apply_styles_action()`, `resolve_stage0_style_and_render_profile()` (handling locked `realism_30step` -> `photorealistic`-only or `400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE`; locked `base_30step`/`turbo_8step` -> all enabled styles; auto mode -> draw style first, episode-level coherence resolving to `base_30step` if any clip is non-photorealistic else `realism_30step`; `0` enabled styles -> `400 EMPTY_STYLE_BANK`).
   - **Rolling Anti-Repeat History Store:** `load_channel_rolling_history()`, `append_channel_rolling_history()` (atomic `0o600` temp-file-and-rename, hard cap `<= 30` actions + `<= 30` locations, `<= 10` recent items injected into Stage 1/2 prompts, `<= 256 KiB` ceiling, clean `[]` on missing, visible warning/error on corruption without touching channel manifests).
   - **Stage 1 Per-Channel Action Writer:** supports `action_source="writer"` (default) and `action_source="seed_bank"` / explicit `seed_id` (`0 ms` Stage 1 LLM cost); injects `theatrics.md`, enabled `seed_bank` few-shot anchors, drawn `style`, exact attached `<Subject 1..K>` count + items/voices, `dialogue_mode`, and `<= 10` recent actions/props; validates output contract (`<= 450` chars/clip, only attached `<Subject 1..K>`, location-open, no `<d>` if `non_verbal_only` & 0 voices, `action_tag`/`props_used`); allows `<= 1` bounded retry with violation feedback before failing fast with `WRITER_CONTRACT_VIOLATION` (`0` Stage 3 / GPU calls).
   - **Stage 2 Per-Channel Location Writer:** executes strictly AFTER Stage 1; `0 ms` bypass when `location_locked_by_set_ref == True` (explicit `Set` visual ref attached); direct draw when `location_source="location_bank"` / explicit `location_id` (`0 ms`, `400 EMPTY_LOCATION_BANK` if 0 enabled); default `location_source="writer"` injects Stage 1 Action, `theatrics.md`, enabled `locations` few-shot anchors, drawn `style`, and `<= 10` recent locations; validates clean single-identity setting (`<= 350` chars/clip, `location_tag`, preserves Action/weapons/`<Subject 1..K>`), `<= 1` bounded retry before `WRITER_CONTRACT_VIOLATION`.
   - **Multi-Backend Dispatch Helper:** routes Stage 1 & Stage 2 across `gemini` (`<= 25s` 1-clip / `<= 40s` multi-clip), `agy-local` (`<= 55s` / `<= 85s`), and `qwen3.8-27b` (`<= 5s` warm probe, `<= 55s` inference) with zero silent backend fallback.

### 4.2 Existing Files Requiring Modifications & All Affected Callers

| File | Required Modifications | Upstream Callers / Downstream Consumers |
|---|---|---|
| **`platodoom/channels.py`** | 1. Add `"base_30step"` to `RENDER_PROFILE_REGISTRY`, `_RENDER_PROFILE_ALIASES`, `_WORKFLOW_MODE_TO_PROFILE_ID`, `list_render_profiles(channel_kind=None)`, `resolve_render_profile()` (with strict guard against `use_realism_lora=True` on `base_30step`).<br>2. Add `"gemini"` to `VALID_COMPILER_BACKENDS` (`L135`).<br>3. Add `load_channel_theatrics_markdown()` (`theatrics.md` primary, `aesthetics.md` legacy fallback) and strip live-action look wording from `KNIGHTCORE_DEFAULT_AESTHETIC_VIBE` / new `KNIGHTCORE_DEFAULT_THEATRICS`.<br>4. Replace 18 v5 seeds in `KNIGHTCORE_DEFAULT_SEED_BANK` (`L335-L534`) with the 10 Spec §3.3 Golden Action Seeds; bump `KNIGHTCORE_STYLE_BIBLE_VERSION` and update `upgrade_legacy_seed_bank()` (`L989-L1065`) to migrate legacy v1–v5 default seeds while preserving custom seeds & `[]`.<br>5. Add `KNIGHTCORE_DEFAULT_LOCATIONS` (16 pure iconic locations, Spec §3.4), `get_default_knightcore_locations()`, `normalize_locations()`, `apply_locations_action()`, `draw_random_location()`, `draw_distinct_locations()`.<br>6. Wire `theatrics_markdown`, `locations`, and per-channel `styles` overrides into `get_channel_preferences()`, `save_channel_preferences()`, `build_default_channel_manifest()`, `ChannelGCSStore` (`create_channel`, `read_or_init_channel_manifest`, `list_channel_assets`), and `ChannelDriveStore`.<br>7. Extend `format_ref2va_prompt()` (`L1745-L1974`) to accept `style_opening` (prepended immediately before `[Shot 1]` in `detailed_description`) and `person_retention_marker` (`fully_preserved` vs `partially_preserved` at `L1918`).<br>8. Extend `validate_episode_manifest()` (`L4154-L4176`, `L4232-L4238`) to preserve all Spec §4.4 upstream provenance telemetry keys on clips and `compiler_telemetry`. | `episode_compiler.py`, `gemini_compiler.py`, `films.py`, `films_colab.py`, `web_api.py`, `batch_queue.py`, `server/seed_starter_assets.py` |
| **`platodoom/episode_compiler.py`** | 1. **KEEP `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) UNTOUCHED.**<br>2. Update prompt builders (`_build_episode_compiler_prompt` `L1061`, `_build_reroll_compiler_prompt` `L1180`, `compile_single_custom_clip` `L3164`) to load channel theatrics via `load_channel_theatrics_markdown()` while preserving clean handoff.<br>3. Parameterize `_compile_via_warm_qwen()` (`L2248`) with optional `system_prompt`, `timeout_sec`, `probe_timeout_sec` for reuse by Stage 1/2 writers.<br>4. Integrate Order A upstream stages (Stage 0 -> Stage 1 -> Stage 2 -> Stage 3) into `compile_episode_prompts()` (`L2337`) and `compile_single_custom_clip()` (`L2968`), honoring `action_source`, `seed_id`, `location_source`, `location_id`, `style_id`, `render_profile` (explicit vs auto), `Set` reference bypass (`location_locked_by_set_ref`), explicit custom scenario / `verbatim` bypass (`compile_verbatim_episode` `L2058`), and atomic history update on success.<br>5. Thread `style_spec` (`style_opening`, `person_retention_marker`) through `_build_clip_ref2va_prompt()` (`L1673`) and `_validate_and_hydrate_compiled_clips()` (`L1812`) and record full provenance telemetry (`action_source`, `source_seed_id`, `location_source`, `source_location_id`, `location_locked_by_set_ref`, `style_id`, `camera_style_id`, `resolved_render_profile`, `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`). | `films.py` (`/compile`, `/clips/compile`, `/reroll-clip`), `gemini_compiler.py` (`compile_website_custom_scene_submission`), tests |
| **`platodoom/gemini_compiler.py`** | 1. Reuse `invoke_gemini_structured_json()` (`L223`) as the `gemini` backend for Stage 1 & Stage 2 writers.<br>2. Update `compile_website_custom_scene_submission()` (`L553-L743`) so explicit user custom scenario bypasses Stage 1/2 cleanly, while style/profile resolution respects `base_30step` vs `realism_30step` (preserving backward-compatible `realism_30step` behavior when locked/requested by website callers & tests `test_batch_storage_and_compiler.py:test_05` and `test_web_api.py:test_06`). | `web_api.py` (`submit_custom_scene`), `batch_orchestrator.py` (`sweep_pending_compile_jobs`) |
| **`platodoom/films_colab.py`** | 1. **BUG FIX at `L296`:** `realism_strength = float(resolved_profile.get("realism_lora_strength") or 0.75)` silently turns `0.0` (for `base_30step`) into `0.75`! Fix to check `is not None` and stamp `USE_REALISM_LORA` / `RENDER_PROFILE` (or `0.0`) cleanly for `base_30step`.<br>2. Verify `_align_manifest_for_target_profile()` (`L398-L438`) strips `r34l1sm` for `base_30step` (`use_realism_lora=False`) and does not corrupt `style_opening` before `[Shot 1]`.<br>3. Verify `build_configured_episode_notebook_dict()` (`L210`) supports `realism_30step`, `base_30step` (both backed by `MiniMax_H3_Episode_Engine.ipynb`), and `turbo_8step` (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`). | `films.py` (`/colab/launch`, `/batch/enqueue`, `/batch/launch`), `batch_orchestrator.py` |
| **`notebooks/MiniMax_H3_Episode_Engine.ipynb`** | 1. Cell 05 `build_realism_production_graph()` (`L129-L214`) & caller (`L263-L266`): accept `use_realism_lora: bool` (resolved from `episode.json["render_profile"]` — do NOT override `<= 0.0` back to `0.75` when `base_30step` or `use_realism_lora is False`).<br>2. When `base_30step` / `use_realism_lora == False`: omit node `"17"` (`LoraLoaderModelOnly`), wire `active_model_ref = ["1", 0]` directly from `UNETLoader` to `BasicGuider` & `BasicScheduler` (`res_multistep` / `beta`, `steps=30`), and strip `r34l1sm` (zero `ensure_realism_trigger_in_prompt`).<br>3. Keep Cell 03 Realism LoRA download conditional or non-blocking for `base_30step`; keep `realism_30step` execution path 100% intact. | Staged & executed by `films_colab.py` |
| **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** | 1. Cell 05 `build_episode_clip_graph()` (`L87-L180`): replace binary `if use_turbo ... else: Realism LoRA` with 3-way dispatch: `turbo_8step` (node `"5"` Turbo LoRA + node `"18"` SigmaShift, `euler`/`simple`, 8 steps, strip `r34l1sm`), `base_30step` (ZERO LoRA nodes, `active_model_ref = ["1", 0]`, `res_multistep`/`beta`, 30 steps, strip `r34l1sm`), `realism_30step` (node `"17"` Realism LoRA, `res_multistep`/`beta`, 30 steps, enforce `r34l1sm`).<br>2. **CRITICAL FIX at Cell 05 `L470-L479`:** remove `if job_source == "website": rp_id = "realism_30step"` clobbering `base_30step` (only reject/upgrade `turbo_8step` on website jobs if desired, preserving `base_30step`!), and do not override `realism_strength <= 0.0` back to `0.75` for `base_30step`. | Staged & executed by `films_colab.py` & `batch_orchestrator.py` |
| **`platodoom/films.py`** | 1. **BUG FIX at `L16350`:** `list_render_profiles(channel_kind=CHANNEL_KIND_REF2VA)` crashes if `list_render_profiles()` takes no args.<br>2. Add HTTP routes under `/api/channels/<cid>/`: `POST locations` (CRUD), `POST styles` (per-channel enable/disable toggles & custom styles), `GET styles` / include `locations`, `styles`, `theatrics_markdown` in `GET /api/channels/<cid>` (`L16284`).<br>3. Update `POST /api/channels/<cid>/settings` (`L16536`) to sync `theatrics_markdown`, `locations`, `styles`, `base_30step`, and `"gemini"` backend.<br>4. Pass Stage 0–2 options (`action_source`, `seed_id`, `location_source`, `location_id`, `style_id`, `render_profile`) in `POST /compile` (`L16860`) and `POST /clips/compile` (`L16609`).<br>5. Studio UI (`_render_studio_html`): add `base_30step` profile card (`L5902`, `KC_PROFILES` `L8113`), add `"gemini"` option to `#kcBackendSelect` (`L6293`), expose Theatrics (`theatrics.md`), Visual Styles (`styles/`), Golden Locations (`locations`), and Action/Location Writer source controls without breaking V8 JS syntax check (`test_batch_architecture_and_ui.py:test_08`). | Local Studio browser UI & HTTP API tests |
| **`platodoom/config.py`** | Update `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` (`L71-L90`) with defaults for `locations`, `styles`, `theatrics_markdown` (keeping `aesthetic_vibe` legacy compatible). | `channels.py`, `films.py`, `bundle.py` |
| **`platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json`** | 1. Replace `"channels/knightcore/aesthetics.md"` with `"channels/knightcore/theatrics.md"` in BOTH `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (`L28-L101`) AND `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` (`L16-L89`).<br>2. Add `"styles/photorealistic.md"`, `"styles/ps2.md"`, `"styles/claymation.md"`, and all new `platodoom/*.py` modules in **identical tuple order** across both files (enforced by `test_batch_architecture_and_ui.py:1363`).<br>3. Add `"styles/"` to `package.json` `"files"` array (`L15-L32`). | Node launcher (`bin/platodoom.mjs`), `bootstrap_directory_platodoom_runtime()`, `test_batch_architecture_and_ui.py:test_07`, `test_rsi_pipeline_and_cli.py` |
| **`platodoom/web_api.py`** | Preserve existing Custom Scene contract (`_normalize_scene_submission_payload` `L1471-L1578`) while optionally allowing valid production profile / style pass-through (`realism_30step` / `base_30step`, still rejecting/ignoring client-tampered `turbo_8step` as asserted by `test_web_api.py:775`). | `{Public TikTok-Style Website}` (`web/js/create-deck.js`), `test_web_api.py` |

---

## 5. Key Regression Risks & Invariants for Downstream Planners/Implementers

1. **Untouched `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`platodoom/episode_compiler.py:94-102`):** Must remain verbatim unchanged; Stage 1 and Stage 2 live strictly upstream and never merge into Stage 3's system prompt.
2. **Existing Website & Gemini Compiler Tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`):** Both pass a single-schema mock `genai_client_fn` and submit `scenario=""` expecting `render_profile.profile_id == "realism_30step"`, `seed_bank` draw + automatic Subject 2 co-star fill. Ensure default behavior for website submissions or locked `realism_30step` + `seed_bank` compatibility does not break these existing test contracts!
3. **Node <-> Python `RUNTIME_BUNDLE_MANIFEST` Exact Tuple Equality (`test_batch_architecture_and_ui.py:test_07`):** Any file added/renamed (`theatrics.md`, `styles/*.md`, new Python modules) MUST be updated in exact matching order in both `platodoom/bundle.py` and `bin/platodoom.mjs` and must exist on disk.
4. **Notebook AST, Empty Outputs & Zero Secrets (`test_batch_storage_and_compiler.py:test_06`):** Every code cell in `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` must parse cleanly with `ast.parse`, keep `outputs: []`, contain zero hardcoded secrets, and retain all expected `@param` lines.
5. **Studio Embedded JS V8 Syntax Check (`test_batch_architecture_and_ui.py:test_08`):** `_render_studio_html()` uses Python `.format()` / double-brace escaping (`{{` / `}}`) — any Studio UI JS edits must preserve valid escaping and pass `node --check`.

