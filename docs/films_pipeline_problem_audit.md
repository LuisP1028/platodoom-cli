# PLATODOOM // FILMS — Post-FS-010 Episode & Video Quality Problem Audit

**Status:** Problem Analysis Only (Strictly descriptive; no implementation instructions or fix prescriptions)  
**Channel Audited:** `knightcore` (`gs://platodoom-films/channels/knightcore/`)  
**Evaluation Taxonomy:** Aligned with [LANGUAGE.md](../LANGUAGE.md)

---

## 1. Scope & Inspected Artifacts

This audit is based on direct inspection of the compiled episode manifests, rolling writer history, GCS video renders, and current pipeline source code:

- **Post-FS-010 Compiled Episodes & GCS Clips (Action Writer + Location Writer active):**
  - `gs://platodoom-films/channels/knightcore/episodes/ep_20261213_220535_8a82/` — `episode.json` (3 clips), `clip_01.mp4`, `clip_02.mp4`, `clip_03.mp4`, `web_ep_20261213_220535_8a82.mp4`
  - `gs://platodoom-films/channels/knightcore/episodes/ep_20261211_211805_6f2e/` — `episode.json` (3 clips), `clip_01.mp4`
  - Local rolling history: [.platodoom/channel_history/knightcore.json](../.platodoom/channel_history/knightcore.json) (all 9 post-FS-010 writer outputs across `2026-12-11T21:18:05Z`, `2026-12-13T22:05:35Z`, and an unrendered third pass at `2026-12-13T23:25:17Z`)
  - Public feed index: `gs://platodoom-films/feeds/catalog.json`
  - Channel config: `gs://platodoom-films/channels/knightcore/channel.json`
- **Pre-FS-010 Baseline Episodes & GCS Clips (for direct A/B comparison):**
  - `ep_20261129_004118_e127` (`episode.json`, `clip_01.mp4`, `clip_02.mp4`, `clip_03.mp4`)
  - `ep_20261201_223246_9e79` (`episode.json`, `draft_clip_01.mp4`)
  - `ep_20261128_232918_9696`, `ep_20261129_000802_5efd`, `ep_20261129_003828_25a4`, `ep_20261201_200304_2f42` (`episode.json`)
- **Pipeline Source Files Inspected:**
  - [platodoom/channel_writers.py](../platodoom/channel_writers.py)
  - [platodoom/episode_compiler.py](../platodoom/episode_compiler.py)
  - [channels/knightcore/theatrics.md](../channels/knightcore/theatrics.md)
  - [styles/photorealistic.md](../styles/photorealistic.md), [styles/claymation.md](../styles/claymation.md), [styles/ps2.md](../styles/ps2.md)
  - Staged render notebook: `.platodoom/colab_staged/knightcore/ep_20261213_220535_8a82/MiniMax_H3_Episode_Engine.ipynb`

---

## 2. Executive Summary of Observed Problems

Although the post-FS-010 pipeline runs end-to-end without crashing (`writer_retries: 0`, valid 6-section Ref2VA prompts, valid MP4 renders and `{Web Delivery Packaging}` in GCS), five concrete quality and `{correctness}`/`{functionality}` breakdowns appear across the compiled scripts and rendered clips:

1. **Location descriptions dominate the front of every prompt, while systematically generating huge, empty, sterile rooms** that absorb video-model attention and shrink the subjects.
2. **Stage 1 Action Writer outputs have collapsed into a slow, repetitive prop-slapstick template** (`6/9` end in a `"ragdoll ... onto the floor"` fall) with multi-beat setups that stall or fizzle inside `4.46s–5.0s` clips.
3. **Rendered post-FS-010 clips lack kinetic energy, strong physical contact, and clear framing** compared directly to pre-FS-010 renders.
4. **Non-photorealistic visual styles (`claymation` and `ps2`) completely fail to stylize on video** — all three stylized renders produced 100% live-action photorealistic footage.
5. **The Stage 3 compiler is told the aspect ratio is `16:9` while the actual render is `9:16`**, resulting in wide horizontal staging that crops subjects in vertical playback (and in the stitched web render, the center watermark lands directly over the final clip's payoff).

---

## 3. Problem 1 — Location-Dominated Prompts & Sterile, Empty Environments

### 3.1 Observed Shift in Prompt Budget & Ordering

In pre-FS-010 episodes, settings were brief 2–4 word anchors (*"Suburban cul-de-sac"*, *"Nightclub entrance"*, *"Backyard cookout"*, *"2am diner booth"*), and `[Shot 1]` moved immediately into subject action.

In post-FS-010 episodes, Stage 2 Location Writer generates 136–180 character architectural inventories for every clip, [combine_action_and_location](../platodoom/channel_writers.py#L1263-L1281) places `Setting:` strictly ahead of `Action:` (`f"Setting: {clean_loc}. Action: {act}"`), and Stage 3 ([episode_compiler.py](../platodoom/episode_compiler.py#L96-L104)) copies the entire setting description verbatim into sentence 1 of `[Shot 1]` before any character performs an action.

| Episode | Pipeline Era | Clip | `[Shot 1]` Opening Sentence Length | Share of `[Shot 1]` Body | Opening Setting Style |
|---|---|---:|---:|---:|---|
| `ep_20261128_232918_9696` | Pre-FS-010 | 1 | 96 chars | 15.9% | *"in a grassy backyard under natural daylight."* |
| `ep_20261128_232918_9696` | Pre-FS-010 | 2 | 80 chars | 15.0% | *"across a sunlit suburban cul-de-sac."* |
| `ep_20261128_232918_9696` | Pre-FS-010 | 3 | 131 chars | 20.8% | *"in a dim, wood-paneled basement under natural overhead bulb lighting."* |
| `ep_20261129_004118_e127` | Pre-FS-010 | 1 | 119 chars | 15.3% | *"down an asphalt suburban cul-de-sac under natural overcast daylight."* |
| `ep_20261129_004118_e127` | Pre-FS-010 | 2 | 147 chars | 21.2% | *"outside a nightclub entrance under raw artificial street lamps..."* |
| `ep_20261129_004118_e127` | Pre-FS-010 | 3 | 144 chars | 22.7% | *"across a wide strip-mall parking lot... under harsh fluorescent light poles."* |
| `ep_20261211_211805_6f2e` | Post-FS-010 | 1 | **245 chars** | **32.3%** | Full inventory: scuffed linoleum floor, overhead fluorescent lights, tall shelves stocked with boxy packaged goods on both sides |
| `ep_20261211_211805_6f2e` | Post-FS-010 | 2 | **254 chars** | **27.2%** | Full inventory: bare concrete floor, exposed wall studs, pegboard holding hanging hand tools, wide closed metal garage door |
| `ep_20261211_211805_6f2e` | Post-FS-010 | 3 | **276 chars** | **31.4%** | Full inventory: dark wood-paneled walls, polished hardwood floors, framed portraits, curved staircase, patterned area rug, freestanding pedestal |
| `ep_20261213_220535_8a82` | Post-FS-010 | 1 | **228 chars** | **32.0%** | Full inventory: empty daytime high school gymnasium, wide polished hardwood floor, painted court lines, tall clerestory windows, empty wooden bleachers |
| `ep_20261213_220535_8a82` | Post-FS-010 | 2 | **194 chars** | **29.5%** | Full inventory: wide sunlit wooden boardwalk, quiet beach, timber railing, smooth sand, gentle ocean waves |
| `ep_20261213_220535_8a82` | Post-FS-010 | 3 | **203 chars** | **32.4%** | Full inventory: quiet glass-and-iron garden conservatory, wide stone-tiled center floor, neat rectangular planter beds, trimmed boxwood hedges |

The location-first formatting also spills into downstream metadata: the auto-derived `title` for `ep_20261213_220535_8a82` in `feeds/catalog.json` truncates mid-setting before the action is ever mentioned:

> `"[1] apple-bowling-ball-trust: Setting: An empty daytime high school gymnasium with a wide polished hardwood floor, painted court lines, and tall clerestory windows casting natural "`

### 3.2 Systematic Sterility Across All 9 Generated Locations

Across all 9 post-FS-010 clips recorded in [.platodoom/channel_history/knightcore.json](../.platodoom/channel_history/knightcore.json), 8 of 9 locations are described with recurring architectural emptiness/spaciousness vocabulary (`wide`, `empty`, `quiet`, `open`, `spacious`, `bare`, `plain`, `neat`), with zero bystanders, zero lived-in mess, and zero social friction:

1. `late-night-supermarket-aisle`: *"A **wide, empty** late-night supermarket aisle..."*
2. `suburban-garage`: *"An **open** suburban garage with a **bare** concrete floor... and a **wide** closed metal garage door."*
3. `formal-manor-foyer`: *"A formal manor foyer with dark wood-paneled walls, polished hardwood floors..."*
4. `empty-school-gymnasium`: *"An **empty** daytime high school gymnasium with a **wide** polished hardwood floor... across **empty** wooden bleachers."*
5. `seaside-wooden-boardwalk`: *"A **wide**, sunlit wooden boardwalk along a **quiet** beach..."*
6. `glass-garden-conservatory`: *"Inside a **quiet** glass-and-iron garden conservatory with a **wide** stone-tiled center floor flanked by **neat** rectangular planter beds..."*
7. `sunlit-apartment-living-room`: *"A **spacious**, sunlit apartment living room with **wide** oak floorboards, **plain** white walls... and a lone sofa pushed against the back wall."*
8. `corporate-office-lobby`: *"A formal corporate office lobby with a **wide** polished granite floor..."*
9. `neighborhood-laundromat`: *"A **quiet** neighborhood laundromat with a **wide** smooth cream tile floor..."*

### 3.3 Pipeline Mechanism Observed in Code

- [ACTION_WRITER_SYSTEM_PROMPT](../platodoom/channel_writers.py#L48-L58) Rule 3 instructs Stage 1 to stay `"LOCATION-OPEN"` and explicitly gives `"open floor"` as an example; 4 of 9 generated Stage 1 actions literally write `"on the open floor"` or `"across the open floor"`.
- [LOCATION_WRITER_SYSTEM_PROMPT](../platodoom/channel_writers.py#L60-L70) Rules 1–3 grant Stage 2 up to `350` characters (`1–2` sentences), instruct it to keep the setting `"PURE and SINGLE-IDENTITY"` with `"NO cluttered gimmick-mashup rooms"`, and instruct it to physically fit the Stage 1 action (`"open lane/deck/floor"`).
- As a result, Stage 2 consistently avoids cramped, crowded, or messy locations (even though `channel.json`'s own `locations` bank includes crowded/cluttered examples like a packed NYC subway, a cluttered wood-paneled basement, and a courtroom with spectators) and instead outputs large, pristine, unoccupied architectural rooms.
- [combine_action_and_location](../platodoom/channel_writers.py#L1263-L1281) front-loads `Setting:` ahead of `Action:`, and Stage 3's [MINIMAX_H3_REF2VA_SYSTEM_PROMPT](../platodoom/episode_compiler.py#L96-L104) instructs the compiler to state `"the Camera Style, setting, where <Subject 1..K> are positioned, and what happens"`, reinforcing location-first token weight at the start of every `[Shot 1]`.

---

## 4. Problem 2 — Repetitive, Slow, Low-Energy Actions from the Action Writer

Inspecting all 9 Stage 1 outputs in [.platodoom/channel_history/knightcore.json](../.platodoom/channel_history/knightcore.json) shows that the quality degradation is not limited to Stage 2:

1. **Formula Collapse (`6/9` identical payoff pattern):** Six of the nine actions (`shopping-cart-extinguisher-rocket`, `apple-bowling-ball-trust`, `beach-ball-needle-blast`, `tug-of-war-shears-snip`, `air-mattress-cannonball`, `cardboard-box-dropkick`) end with the same repeated beat: a prop-based stunt or prank that sends `<Subject 1>` into a `"ragdoll tumble"` / `"ragdoll heap"` / `"ragdoll flip"` / `"ragdolling backward"` onto the floor. The writer has latched onto the `"ragdoll physics"` and `"deadpan"` lines in [theatrics.md](../channels/knightcore/theatrics.md) as a literal mandatory script ending rather than physical-motion guidance.
2. **Slow Setup Beats Inside a 4.46s–5.0s Window:** Unlike pre-FS-010 clips that opened mid-motion (sprinting with a shopping cart, shoving a lunging bouncer, firing an RPG out of a car window), the new actions begin with static or slow setup poses (`<Subject 1> stands stiffly balancing...`, `<Subject 1> frantically inflates a striped beach ball...`, `<Subject 1> lounges flat on a half-inflated air mattress...`, `<Subject 1> leans casually against a pedestal...`) and pack 3–5 sequential micro-actions into 107–124 frames (`4.46s–5.0s`).
3. **Reference-Unaware Action Details:** Stage 1 receives only opaque slot counts (`<Subject 1>`, `<Subject 2>`) without awareness of visual reference traits. In `ep_20261213` clip 1, `<Subject 1>` (`platodoom_knight_frontal_ortho.png`) wears a full metal faceplate helmet, yet Stage 1 wrote `"with eyes squeezed shut"` — a facial beat that cannot read through a metal mask.

---

## 5. Problem 3 — Visual & Pacing Breakdown in the Rendered GCS Clips

Direct playback review of all four rendered post-FS-010 clips versus the pre-FS-010 baseline renders confirms how the prompt issues manifest on screen:

### Post-FS-010 Clips Watched

- **`ep_20261213_220535_8a82/clip_01.mp4` (`apple-bowling-ball-trust`, `4.46s`, `9:16`, `photorealistic`, `base_30step`):**
  - The empty gymnasium (hardwood court lines, bleachers, clerestory windows) renders crisply and dominates the frame.
  - `0:00–0:01`: Static posed opening — `<Subject 1>` stands motionless facing the camera with an apple on his helmet while `<Subject 2>` stands far back holding a bowling ball.
  - `0:02`: Instead of heaving the bowling ball forcefully into `<Subject 1>`'s chest, `<Subject 2>` jogs over and awkwardly presses/hands the ball against `<Subject 1>`'s chest with both hands; `<Subject 1>` weakly tips backward onto the floor with almost no physical impact.
  - `0:03–0:04`: `<Subject 2>` catches the falling apple in a floaty, low-energy ending.

- **`ep_20261213_220535_8a82/clip_02.mp4` (`beach-ball-needle-blast`, `5.00s`, `9:16`, prompted as `claymation`, `base_30step`):**
  - Renders completely photorealistic live-action (no claymation; see Section 6).
  - The sunlit boardwalk, timber railing, palm trees, sand, and ocean waves look sharp and prominent.
  - `0:00–0:03` (~60% of the clip): Slow, low-energy pumping while `<Subject 2>` stands motionless with his back to the camera.
  - `0:03–0:04`: `<Subject 2>` pokes the ball with a pin; the ball vanishes in a puff of smoke/dust, and instead of being flung backward in a ragdoll tumble, `<Subject 1>` stiffly collapses straight face-down onto the planks beside the pump.

- **`ep_20261213_220535_8a82/clip_03.mp4` (`tug-of-war-shears-snip`, `4.46s`, `9:16`, prompted as `ps2`, `base_30step`):**
  - Renders completely photorealistic live-action (no PS2 3D CG; see Section 6).
  - The glass conservatory roof, topiaries, planter beds, and stone tiles fill the frame.
  - `0:00–0:02`: Because the two subjects pull a wide horizontal rope inside a vertical `9:16` frame, the camera cannot hold both characters together; `<Subject 2>` is cropped completely off-screen at `0:01` and only his forearms appear at `0:02`.
  - `0:03`: `<Subject 2>` swings oversized metallic shears awkwardly with one hand; the rope disappears rather than cleanly snipping, and `<Subject 1>` falls small in the far background.
  - In the stitched `web_ep_20261213_220535_8a82.mp4` (`0:11–0:13`), the red `PLATODOOM` watermark appears dead-center directly on top of `<Subject 1>` during the payoff.

- **`ep_20261211_211805_6f2e/clip_01.mp4` (`shopping-cart-extinguisher-rocket`, `4.46s`, `9:16`, prompted as `ps2`, `base_30step`):**
  - Renders completely photorealistic live-action (glossy reflections on linoleum, detailed grocery packaging, fluorescent light tubes; no PS2 3D CG).
  - Static floor-level camera looks straight down a long symmetrical supermarket aisle; shelves, ceiling tiles, and floor fill ~90% of the frame.
  - `0:00`: `<Subject 1>` is already crouched in the cart facing away from the camera.
  - `0:01–0:03`: The cart rolls straight away down the aisle, shrinking into the distance; around `0:02`, `<Subject 1>` loses reference identity and morphs from the armored knight into an unrelated man with fluffy black hair before the cart gently tips onto its side far down the aisle.

### Contrast with Pre-FS-010 Baseline Clips Watched

- **`ep_20261129_004118_e127` (`clip_01.mp4`, `clip_02.mp4`, `clip_03.mp4`) & `ep_20261201_223246_9e79` (`draft_clip_01.mp4`):**
  - All four open mid-action on frame 0 (sprinting shopping cart with motion blur, bouncer confrontation at club doorway, parking-lot sprint and tackle, RPG firing out of a drive-thru car window).
  - Camera tracks closely with the actors so subjects dominate the frame, environments are compact and lived-in, and physical impacts read clearly inside the `4.46s–5.0s` window.

---

## 6. Problem 4 — Stylized Renders (`claymation`, `ps2`) Output Photorealistic Live-Action

Three of the four rendered post-FS-010 clips were compiled for non-photorealistic styles under `render_profile: base_30step` (`use_realism_lora: false`, `REALISM_LORA_STRENGTH = 0.0`, `person_retention_marker: partially_preserved`), yet all three rendered as live-action photorealism:

| Clip | Drawn `style_id` | Rendered Visual Output |
|---|---|---|
| `ep_20261213_220535_8a82/clip_02.mp4` | `claymation` | Live-action photorealistic boardwalk, real ocean/palms, live-action actors |
| `ep_20261213_220535_8a82/clip_03.mp4` | `ps2` | Live-action photorealistic glass conservatory, realistic foliage/shadows, live-action actors |
| `ep_20261211_211805_6f2e/clip_01.mp4` | `ps2` | Live-action photorealistic supermarket aisle with specular floor reflections and live-action actor |

### Pipeline Mechanism Observed in Code

1. **Stage 3 never receives the drawn Visual Style:** In [episode_compiler.py](../platodoom/episode_compiler.py#L2683-L2699), `clip_styles` is drawn in Stage 0 and passed into post-compilation hydration (`_validate_and_hydrate_compiled_clips`), but is **not passed into `_build_episode_compiler_prompt`**. Stage 3 therefore compiles `summary`, `detailed_description`, and `overall_soundscape` with zero awareness that the clip is supposed to be `claymation` or `ps2`.
2. **Photorealistic Location/Lighting Prose Directly Contradicts `style_opening`:** Post-compilation assembly ([_build_clip_ref2va_prompt](../platodoom/episode_compiler.py#L1818-L1829)) mechanically prepends the single `style_opening` sentence before `[Shot 1]`, immediately followed by Stage 3's photorealistic camera/location prose and photorealistic `<Picture 1..K>` inputs:
   - In `ep_20261213` clip 2, the prompt literally reads: *"The target video is in a handcrafted claymation stop-motion style with matte clay textures and **soft studio lighting**. [Shot 1] Handheld view... on a wide, **sunlit** wooden boardwalk along a quiet beach... smooth sand and gentle ocean waves."* (`soft studio lighting` immediately contradicted by `sunlit` outdoor beach prose).
   - `summary:` makes no mention of `claymation` or `ps2` in any of the three clips.
   - Stage 3's [MINIMAX_H3_REF2VA_SYSTEM_PROMPT](../platodoom/episode_compiler.py#L96-L104) still tells the LLM to apply *"the visual and motion style from `aesthetics.md`"*, even though FS-010 stripped visual stylization out of `channels/knightcore/theatrics.md`.

---

## 7. Problem 5 — Aspect Ratio Mismatch (`16:9` Prompted vs `9:16` Rendered) & Watermark Occlusion

1. **Hardcoded `16:9` in Stage 3 Prompt Builder:** [episode_compiler.py](../platodoom/episode_compiler.py#L1136) formats every clip header sent to Stage 3 as:
   ```python
   lines = [f"Clip {idx} ({target_f}f / {target_dur:.2f}s @ {CLIP_FPS}fps, {CLIP_WIDTH}x{CLIP_HEIGHT} 16:9):"]
   ```
   While `CLIP_WIDTH` (`768`) and `CLIP_HEIGHT` (`1344`) correspond to `9:16`, the prompt string literally tells the compiler `768x1344 16:9` (and ignores per-request `aspect_ratio`). Combined with Stage 2's wide architectural rooms, Stage 3 stages wide horizontal compositions (e.g., two people pulling opposite ends of a long tug-of-war rope in `ep_20261213` clip 3) that do not fit in a `9:16` vertical frame.
2. **Watermark Placement Over Payoff:** In `web_ep_20261213_220535_8a82.mp4`, the 3-second centered `PLATODOOM` watermark (`0:11–0:13`) lands directly over `<Subject 1>` in the middle of clip 3's final gag.

---

## 8. Summary Under `LANGUAGE.md` Evaluation Parameters

- **`{errors}`:** No runtime exceptions, schema failures, or upload failures occurred during compilation or Colab rendering (`writer_retries: 0`, valid manifests and web packaging). However, two silent specification/contract mismatches exist in the prompt assembly path: `clip_styles` is omitted from Stage 3's prompt input, and `16:9` is hardcoded in Stage 3's clip header despite `9:16` output geometry.
- **`{correctness}`:** Breached in two places — stylized clips (`claymation`, `ps2`) emit internally contradictory prompts (e.g., `soft studio lighting` followed by `sunlit` outdoor prose, and style-free `summary` text) and fail to produce stylized output; Stage 3 is given contradictory resolution/aspect metadata (`768x1344 16:9`).
- **`{functionality}`:** End-to-end creative quality falls significantly below the pre-FS-010 baseline. Location prose crowds out action at the top of every shot, rooms trend uniformly empty/sterile, actions repeat a slow prop-to-ragdoll formula with weak visual payoff, vertical framing crops horizontal two-person action, and drawn non-photorealistic styles do not appear in the rendered GCS videos.
