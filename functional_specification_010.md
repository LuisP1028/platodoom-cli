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
