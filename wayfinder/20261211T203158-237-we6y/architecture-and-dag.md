# System Architecture & Execution DAG — Functional Specification 010

**Run ID:** `20261211T203158-237-we6y`  
**Branch:** `agent/architecture-planner-20261211T203158-237-we6y`  
**Governing Specs:** `wayfinder/20261211T203158-237-we6y/refined-specification.md` (`functional_specification_010.md`), `wayfinder/20261211T203158-237-we6y/codebase-map.md`, and `LANGUAGE.md`  
**Active Stage 2 Scope:** Unified Architecture, Storage/Schema Contracts, Render Profile & Notebook Graph Wiring, Studio UI/API Integration, and Execution DAG

---

## 1. Architectural Overview & Core Invariants

Functional Specification 010 replaces static `seed_bank` playback and monolithic `aesthetics.md` directives with a **4-stage Order A creative pipeline** sitting strictly **upstream** of the existing MiniMax-H3 Ref2VA Prompt Compiler Node:

```text
Stage 0 (Deterministic Pre-LLM Draw, <= 10 ms, 0 LLM)
   │  • Resolves Styles Bank (styles/*.md + per-channel toggles) & Render Profile
   │    (realism_30step | base_30step | turbo_8step | auto)
   │  • Draws 1 Style/clip + 1 Camera Style/clip
   │  • Loads bounded rolling anti-repeat history (<= 30 stored, <= 10 injected)
   │  • Inspects attached visual/voice slots & detects Set-ref lock
   ▼
Stage 1 (Per-Channel Action Writer LLM — OR Direct Seed Bank Draw)
   │  • Inputs: channel theatrics.md, enabled seed_bank few-shot anchors,
   │    drawn Style, exact <Subject 1..K> count + items/voices, dialogue_mode,
   │    and <= 10 recent actions/props
   │  • Output: 1–2 beat location-open Action (<= 450 chars/clip) + action_tag + props_used
   ▼
Stage 2 (Per-Channel Location Writer LLM — OR Direct Location Draw / Set-Ref Bypass)
   │  • Runs STRICTLY AFTER Stage 1 (0 ms bypass if Set ref attached)
   │  • Inputs: Stage 1 Action, channel theatrics.md, enabled locations few-shot
   │    anchors, drawn Style, and <= 10 recent locations
   │  • Output: clean single-identity physical Location (<= 350 chars/clip) + location_tag
   ▼
Stage 3 (Untouched Ref2VA Prompt Compiler Node + Deterministic 6-Section Assembler)
      • MINIMAX_H3_REF2VA_SYSTEM_PROMPT remains 100% UNTOUCHED
      • Combines Stage 1 Action + Stage 2 Location into Scenario
      • format_ref2va_prompt() prepends official 1-sentence style_opening right before [Shot 1]
      • format_ref2va_prompt() sets person retention_analysis marker
        (fully_preserved for photorealistic; partially_preserved for ps2 & claymation)
      • Enforces r34l1sm ONLY for realism_30step; strictly strips r34l1sm for base_30step & turbo_8step
      • Atomically updates rolling history ONLY after Stage 3 succeeds
```

### Non-Negotiable System Invariants
1. **Sacred Stage 3 Compiler Prompt:** `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` in `platodoom/episode_compiler.py` (`L94-L102`) MUST NOT be modified.
2. **Zero Middleman Variator:** No intermediate seed-rewriting LLM hop may be added.
3. **Zero Silent Fallbacks:** Unavailable or failing writer backends (`gemini`, `agy-local`, `qwen3.8-27b`) fail fast with structured errors (`0` downstream Ref2VA calls, `0` Colab GPU boots).
4. **Clean Responsibility Separation:**
   - `channels/<cid>/theatrics.md` governs ONLY comedic/narrative DNA, character dynamics, pacing, motion/contact physics, and diegetic sound—NEVER visual rendering style.
   - `styles/*.md` is the sole authority for visual stylization openings (`style_opening`), render-profile compatibility (`compatible_render_profiles`), and person identity translation (`person_retention_marker`).
5. **Zero-Regression Backward Compatibility:**
   - Unmigrated custom channels with only `aesthetics.md` load cleanly via legacy fallback.
   - `compile_verbatim_episode`, `{Custom Clip Builder}` verbatim/explicit-text flows, Character Swap, and existing website single-schema mock tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`) continue passing without modification to their existing contracts.
   - `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` stay tuple-identical.

---

## 2. Mandatory 2-Way Stage 3 File-Ownership Partition

To guarantee zero merge conflicts across Stage 3 implementers while covering every file required for end-to-end `{functionality}`:

| Implementer | Exclusive File Ownership | Primary Responsibilities |
|---|---|---|
| **`storage-implementer`** | • `styles/photorealistic.md` *(new)*<br>• `styles/ps2.md` *(new)*<br>• `styles/claymation.md` *(new)*<br>• `channels/knightcore/theatrics.md` *(new; replaces `channels/knightcore/aesthetics.md`)*<br>• `platodoom/channels.py`<br>• `platodoom/config.py`<br>• `tests/test_fs010_banks_styles_profiles.py` *(new)* | Static style & theatrics Markdown files; `base_30step` + `"gemini"` registry entries; `list_render_profiles(channel_kind=None)` fix; `theatrics.md` loader + `aesthetics.md` fallback; `knightcore` 10-seed `seed_bank` replacement + legacy v1–v5 migration; 16-entry `locations` bank CRUD & draw; `styles/*.md` pure-stdlib loader + per-channel overrides + Stage 0 style/profile compatibility resolver; atomic `0o600` rolling anti-repeat history (`<= 30` entries, `<= 256 KiB`); `format_ref2va_prompt` (`style_opening` before `[Shot 1]`, `person_retention_marker`); manifest provenance whitelisting in `validate_episode_manifest`. |
| **`architecture-implementer`** | • `platodoom/channel_writers.py` *(new)*<br>• `platodoom/episode_compiler.py`<br>• `platodoom/gemini_compiler.py`<br>• `platodoom/films.py`<br>• `platodoom/films_colab.py`<br>• `platodoom/bundle.py`<br>• `bin/platodoom.mjs`<br>• `package.json`<br>• `notebooks/MiniMax_H3_Episode_Engine.ipynb`<br>• `notebooks/MiniMax_H3_Episode_Batch.ipynb`<br>• `tests/test_fs010_writers_and_notebooks.py` *(new)* | Order A Stage 0 -> Stage 1 Action Writer -> Stage 2 Location Writer orchestration + multi-backend dispatch (`gemini`, `agy-local`, `qwen3.8-27b`) + `<= 1` contract retry; Stage 3 compiler & provenance wiring in `episode_compiler.py` (keeping `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` untouched) and `gemini_compiler.py`; `films_colab.py` `L296` `0.0` realism-strength bug fix; true 3-profile ComfyUI graph dispatch (`realism_30step`, `base_30step`, `turbo_8step`) in both Colab notebooks + removal of website `base_30step` clobber; `films.py` API routes (`/locations`, `/styles`, `/settings`, `/compile`, `/clips/compile`) & Studio HTML/JS UI updates; `RUNTIME_BUNDLE_MANIFEST` & `package.json` sync. |

---

## 3. Data Contracts & Storage Schemas

### 3.1 `styles/*.md` Visual Stylization Bank (Pure-Stdlib Markdown Frontmatter)

Three starter files live under `styles/` at repository root and ship in `RUNTIME_BUNDLE_MANIFEST` and `package.json`:
- `styles/photorealistic.md`
- `styles/ps2.md`
- `styles/claymation.md`

**File Format (Pure-Stdlib Parseable, Zero PyYAML Required at Runtime):**
```markdown
---
id: ps2
label: PS2 3D CG
enabled: true
compatible_render_profiles: base_30step, turbo_8step
person_retention_marker: partially_preserved
---

The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting.
```

**Locked Starter Values:**

| `id` | `label` | `enabled` | `compatible_render_profiles` | `person_retention_marker` | Body (`style_opening`, Exact 1 Sentence Before `[Shot 1]`) |
|---|---|---|---|---|---|
| `photorealistic` | `Photorealistic` | `true` | `["realism_30step", "base_30step", "turbo_8step"]` | `fully_preserved` | `The target video is in a live-action photorealistic style with natural lighting.` |
| `ps2` | `PS2 3D CG` | `true` | `["base_30step", "turbo_8step"]` | `partially_preserved` | `The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting.` |
| `claymation` | `Claymation` | `true` | `["base_30step", "turbo_8step"]` | `partially_preserved` | `The target video is in a handcrafted claymation stop-motion style with matte clay textures and soft studio lighting.` |

### 3.2 `channels/knightcore/theatrics.md` (Channel Energy & Physical Feel Only)

Replaces `channels/knightcore/aesthetics.md` (which is deleted from disk and replaced in `RUNTIME_BUNDLE_MANIFEST` while `load_channel_theatrics_markdown` retains `aesthetics.md` fallback for unmigrated custom channels).

**Required Content Sections:**
- **Core Vibe & Comedy:** "Two friends joshin' around" — deadpan everyday mischief, gremlin energy, and casual cartoonish escalation (early YouTube / Adult Swim / Looney Tunes skit spirit; explicitly NOT action-movie tough-guy brawls or invincible heroes beating strangers in parking lots).
- **Character Dynamics:** Solo `<Subject 1>` deeply committed to absurd gremlin errands/mischief, OR `<Subject 1>` and `<Subject 2>` messing with each other on equal footing as chaotic peers/frenemies.
- **Pacing & Beats:** Crisp 1–2 beat visual arcs readable in `5–7` seconds with zero dialogue required: recognizable mundane setup → sudden absurd escalation, panicked flight, or deadpan instant return to normal.
- **Motion & Physics:** Rapid, snappy actor movements with ragdoll physics during forceful contact.
- **Sound:** Raw environmental ambience and punchy diegetic physical impact sound.
- **Strict Negative Constraint:** Zero visual stylization look directives (no "live-action realism", "film grain", "claymation", or "PS2").

### 3.3 `knightcore` Upgraded Golden Action Seed Bank (`seed_bank`, 10 Seeds)

Replaces all 18 legacy v5 entries in `KNIGHTCORE_DEFAULT_SEED_BANK`. `KNIGHTCORE_STYLE_BIBLE_VERSION` bumps from `"5.0.0-aesthetic-profile"` to `"6.0.0-theatrics-styles"`. `upgrade_legacy_seed_bank()` detects v1–v5 default IDs and old v5 texts (including `"in a basement"` on `kc-seed-01-poker-rpg` and v5 IDs `kc-seed-02`..`kc-seed-18`) and upgrades to the 10 new location-open seeds while preserving user-authored custom seeds and intentionally emptied `[]`.

1. `kc-seed-01-poker-rpg` — **Poker Table Rocket Launcher:** Two friends playing poker at a table -> Subject 1 pulls an RPG from under the table and shoots a rocket missile across the table at Subject 2.
2. `kc-seed-02-gokart-pizza` — **Go-Kart Pizza Delivery:** Subject 1 drives a go-kart maniacally, holding a stack of pizza boxes in one hand and steering with the other.
3. `kc-seed-03-spraypaint-getaway` — **Spraypaint Getaway:** Subject 1 is spraypainting a wall and is caught by Subject 2; Subject 1 frantically runs away.
4. `kc-seed-04-dumpster-gremlin-snack` — **Dumpster Gremlin Snack:** Subject 1 peeks their head out of a dumpster, looks around, and jumps out of the dumpster with a food item in hand, walking away eating it.
5. `kc-seed-05-hostile-stock-takeover` — **Hostile Stock Takeover:** Subject 1 is trading stocks on a computer; Subject 2 walks in, slams a chair on Subject 1, and begins trading on the same computer.
6. `kc-seed-06-traffic-cone-heist` — **Traffic Cone Heist:** Subject 1 is frantically trying to stuff a bright orange traffic cone into a tiny backpack; Subject 2 walks up and points accusingly, and Subject 1 bolts away at full sprint still clutching the cone.
7. `kc-seed-07-lawnmower-laptop` — **Lawnmower Laptop Commute:** Subject 1 speeds past maniacally on a riding lawnmower, steering wildly with one hand while casually typing on an open laptop balanced in the other.
8. `kc-seed-08-vending-machine-gremlin` — **Vending Machine Gremlin:** Subject 1 looks around nervously, violently shakes a vending machine until snacks pour out the bottom, scoops an armful off the ground, and scurries away hunched over.
9. `kc-seed-09-tuba-ambush` — **Tuba Ambush:** Subject 1 is peacefully sitting and reading a newspaper; Subject 2 creeps up directly behind them with a giant brass tuba and blasts it right at the back of Subject 1's head, sending Subject 1 leaping out of their seat as the paper flies everywhere.
10. `kc-seed-10-leaf-blower-sabotage` — **Leaf Blower Sabotage:** Subject 1 is carefully balancing a tall tower of paper cups on a table; Subject 2 casually walks up with a leaf blower, blasts the entire tower flying into the air, lowers the blower, and calmly walks away.

### 3.4 `knightcore` Golden Location Bank (`locations`, 16 Pure Iconic Locations)

Each record schema: `{"id": str, "label": str, "category": str, "enabled": bool, "text": str}`.

| Category | Count | Starter IDs & Pure Single-Identity Location Texts |
|---|---|---|
| `hangouts` | 4 | `kc-loc-01-basement-hangout` (Wood-paneled basement hangout with a worn couch, folding table, tangled cords, and a harsh overhead ceiling light); `kc-loc-02-cramped-home-office` (Cramped bedroom office packed with a glowing computer desk, swivel chairs, cluttered shelves, and posters taped to the wall); `kc-loc-03-cafe` (A cafe); `kc-loc-04-late-night-diner` (A diner, late at night) |
| `formal` | 4 | `kc-loc-05-wooden-courtroom` (A formal wooden courtroom with spectators watching); `kc-loc-06-upscale-restaurant` (A fancy upscale restaurant with white tablecloths and chandeliers); `kc-loc-07-art-museum-gallery` (A quiet art museum gallery with framed paintings and velvet ropes); `kc-loc-08-corporate-boardroom` (A glass-walled corporate boardroom overlooking a city skyline) |
| `historical_wild` | 5 | `kc-loc-09-stone-castle` (Inside an old stone castle); `kc-loc-10-pirate-ship-deck` (The wooden deck of a pirate ship out at sea); `kc-loc-11-submarine-control` (Inside a cramped submarine control room covered in gauges and pipes); `kc-loc-12-mountain-temple` (A misty stone temple courtyard on a mountaintop); `kc-loc-13-snowy-pine-clearing` (A snowy pine forest clearing at twilight) |
| `urban_nostalgic` | 3 | `kc-loc-14-nyc-subway` (A New York City subway car, packed with people); `kc-loc-15-times-square` (A blinding neon Times Square crosswalk packed with pedestrians at night); `kc-loc-16-90s-arcade` (A glowing 1990s indoor arcade packed with humming CRT cabinets) |

### 3.5 Rolling Anti-Repeat History Persistence (`<PLATODOOM_HOME>/channel_history/<cid>.json`)

- **Permissions & Atomicity:** Written via `platodoom.config.atomic_write_json(path, payload, mode=0o600)`.
- **Hard Bounds:** `<= 30` entries in `recent_actions`, `<= 30` entries in `recent_locations`, `<= 256 KiB` total file size, `<= 10` most recent entries injected into Stage 1 / Stage 2 prompts.
- **Schema:**
```json
{
  "schema_version": 1,
  "channel_id": "knightcore",
  "updated_at": "2026-12-11T20:00:00Z",
  "recent_actions": [
    {
      "summary": "Subject 1 sprints away trying to stuff an orange traffic cone into a tiny backpack.",
      "action_tag": "traffic-cone-heist",
      "props_used": ["traffic cone", "tiny backpack"],
      "source": "writer",
      "seed_id": null,
      "created_at": "2026-12-11T20:00:00Z"
    }
  ],
  "recent_locations": [
    {
      "summary": "A formal wooden courtroom with spectators watching.",
      "location_tag": "wooden-courtroom",
      "source": "writer",
      "location_id": null,
      "created_at": "2026-12-11T20:00:00Z"
    }
  ]
}
```
- **Corruption & Missing-File Semantics:**
  - Missing file returns empty lists `[]` with `corrupt_warning=None`.
  - Unreadable or malformed JSON logs a warning, returns empty lists with a non-empty `corrupt_warning` string (or raises `CORRUPT_CHANNEL_HISTORY` when `strict_corrupt=True`), leaves channel manifests untouched, and recovers cleanly on the next atomic write.

### 3.6 Channel Preferences, Channel Manifest & Episode Manifest Updates

- **Local `~/.platodoom/config.json` (`platodoom/config.py` + `platodoom/channels.py`):**
  - `films.channels.<cid>` supports `"render_profile": "realism_30step" | "base_30step" | "turbo_8step"`, `"compiler_backend": "agy-local" | "qwen3.8-27b" | "gemini"`, `"theatrics_markdown"`, `"locations"`, `"styles"`, `"action_source": "writer" | "seed_bank"`, `"location_source": "writer" | "location_bank"`, `"last_random_location_id"`.
- **GCS `channels/<cid>/channel.json`:**
  - Persists `"theatrics_markdown"`, `"locations"`, `"styles"` (resolved style overrides/custom entries), upgraded `"seed_bank"`, and `"sticky_render_profile"`.
- **Episode Manifest (`episode.json`) Provenance Fields Preserved by `validate_episode_manifest()`:**
  - On each `clips[]` item (when present): `style_id`, `style_label`, `style_opening`, `person_retention_marker`, `action_source`, `source_seed_id`, `action_tag`, `location_source`, `source_location_id`, `location_tag`, `location_locked_by_set_ref`, `camera_style_id`, `camera_style_label`, `resolved_render_profile`, `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`.
  - On `compiler_telemetry` (when present): `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`, `resolved_render_profile`, `style_ids`, `history_corrupt_warning`, `writer_retries`.

---

## 4. Locked Module & Function Interfaces (Cross-Implementer Contract)

### 4.1 `platodoom/channels.py` (`storage-implementer` Exports)

All functions below are exported from `platodoom.channels` and imported directly by `channel_writers.py`, `episode_compiler.py`, `gemini_compiler.py`, `films.py`, and `films_colab.py`:

| Symbol | Exact Signature & Return Shape | Behavior & Error Contract |
|---|---|---|
| `RENDER_PROFILE_REGISTRY` | `Dict[str, Dict[str, Any]]` | Adds `"base_30step"`: `workflow_mode="final_30step_base"`, `backing_notebook="notebooks/MiniMax_H3_Episode_Engine.ipynb"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`, `steps=30`, `sampler="res_multistep"`, `scheduler="beta"`. |
| `VALID_COMPILER_BACKENDS` | `Tuple[str, ...]` | `("agy-local", "qwen3.8-27b", "gemini")`. |
| `list_render_profiles` | `(channel_kind: Optional[str] = None) -> List[Dict[str, Any]]` | Delegates to `list_character_swap_render_profiles()` if `channel_kind == CHANNEL_KIND_CHARACTER_SWAP`; else returns `[realism_30step, base_30step, turbo_8step]`. Fixes existing `TypeError` at `films.py:16350`. |
| `resolve_render_profile` | `(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None) -> Dict[str, Any]` | Recognizes `base_30step` + aliases; if `strict=True` and `base_30step` receives `use_realism_lora=True` or `realism_lora_strength > 0`, raises `FilmsValidationError("FORBIDDEN_PROFILE_COMBO", status_code=400)`. |
| `load_channel_theatrics_markdown` | `(channel_id=KNIGHTCORE_CHANNEL_ID, *, channel_manifest=None, repo_dir=None) -> str` | Lookup priority: `channel_manifest["theatrics_markdown"]` -> `channels/<cid>/theatrics.md` -> `channel_manifest["aesthetics_markdown"]` -> `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> `KNIGHTCORE_DEFAULT_THEATRICS` (or generic channel theatrics). `load_channel_aesthetics_markdown` aliases this. |
| `load_default_styles_bank` | `(*, repo_dir=None) -> List[Dict[str, Any]]` | Pure-stdlib parser over `styles/*.md`. Returns ordered `[photorealistic, ps2, claymation, ...]`. |
| `normalize_styles_bank` | `(raw_styles: Any, *, allow_empty: bool = True) -> List[Dict[str, Any]]` | Validates `id`, `label`, `enabled`, `style_opening`, `compatible_render_profiles`, `person_retention_marker` (`fully_preserved` \| `partially_preserved`). |
| `resolve_channel_styles` | `(channel_state: Optional[Mapping[str, Any]] = None, *, repo_dir=None) -> List[Dict[str, Any]]` | Merges shared `styles/*.md` defaults with per-channel `enabled` overrides and custom style objects. |
| `apply_styles_action` | `(styles_bank, action: str, payload=None, *, repo_dir=None) -> List[Dict[str, Any]]` | Supports `toggle`, `add`, `update`, `delete` (rejects deleting built-in starter IDs; use `toggle`), `reset_defaults`, `replace`. |
| `resolve_stage0_style_and_render_profile` | `(styles_bank, *, requested_profile_id=None, auto_profile=False, requested_style_id=None, clip_count=1, same_style_per_episode=False, avoid_style_ids=(), prefer_realism_for_photorealistic=True, rng=None) -> Dict[str, Any]` | Enforces Spec §3.5 & §6.1–6.2:<br>• `0` enabled styles -> `EMPTY_STYLE_BANK` (400)<br>• Locked `realism_30step` restricts pool to styles declaring `realism_30step`; `0` compatible -> `INCOMPATIBLE_STYLE_AND_RENDER_PROFILE` (400)<br>• Locked `base_30step` / `turbo_8step` draws from all enabled compatible styles<br>• `auto_profile=True` draws enabled style(s) first and resolves episode profile to `realism_30step` iff ALL clips allow `realism_30step` (and `prefer_realism_for_photorealistic=True`), else `base_30step`.<br>Returns `{"clip_styles": [...], "render_profile": {...}, "auto_resolved_profile": bool}`. |
| `get_default_knightcore_locations` | `() -> List[Dict[str, Any]]` | Returns deep copy of the 16 Spec §3.4 locations. |
| `normalize_locations` | `(raw_locations: Any, *, allow_empty: bool = True) -> List[Dict[str, Any]]` | Validates `{id, label, category, enabled, text}`. Raises `EMPTY_LOCATION_BANK` (400) if `not allow_empty` and empty. |
| `apply_locations_action` | `(locations, action: str, payload=None) -> List[Dict[str, Any]]` | CRUD: `add`, `update`, `toggle`, `delete`, `reset_defaults`, `replace`. |
| `draw_random_location` | `(locations, *, last_location_id=None, avoid_location_ids=(), rng=None) -> Dict[str, Any]` | Returns `{"location": dict, "enabled_count": int}`. Raises `EMPTY_LOCATION_BANK` (400) if 0 enabled. |
| `draw_distinct_locations` | `(locations, count: int, *, avoid_location_ids=(), rng=None) -> List[Dict[str, Any]]` | Draws `count` distinct enabled locations avoiding adjacent repeats & `avoid_location_ids`. |
| `load_channel_rolling_history` | `(channel_id=KNIGHTCORE_CHANNEL_ID, *, env=None, strict_corrupt=False) -> Dict[str, Any]` | Reads `<PLATODOOM_HOME>/channel_history/<cid>.json`. Returns `{"channel_id", "recent_actions", "recent_locations", "corrupt_warning"}`. |
| `append_channel_rolling_history` | `(channel_id=KNIGHTCORE_CHANNEL_ID, *, action_entries=(), location_entries=(), env=None) -> Dict[str, Any]` | Appends entries, enforces `<= 30` items per list and `<= 256 KiB` file cap, writes via `atomic_write_json(..., mode=0o600)`. |
| `format_ref2va_prompt` | `(..., style_opening: str = "", person_retention_marker: str = "fully_preserved") -> str` | Injects `style_opening` immediately before `[Shot 1]` inside `detailed_description:` (after fallback `summary` extraction, avoiding duplicate injection) and emits `person_retention_marker` (`fully_preserved` vs `partially_preserved`) for `kind == "person"` in `retention_analysis:`. |

### 4.2 `platodoom/channel_writers.py` (`architecture-implementer` New Module)

| Function | Exact Signature & Responsibility | Input / Output Structures |
|---|---|---|
| `run_stage0_draw` | `(*, channel_id, channel_manifest, preferences=None, clip_count=1, render_profile_req=None, auto_profile=False, requested_style_id=None, same_style_per_episode=False, camera_styles_bank=None, requested_camera_style_id=None, clip_refs_plan=(), clip_voices_plan=(), dialogue_mode="non_verbal_only", env=None, repo_dir=None, rng=None) -> Dict[str, Any]` | Executes in `<= 10 ms`, `0` LLM calls.<br>Returns `{"channel_id", "theatrics_markdown", "styles_bank", "clip_styles", "render_profile", "auto_resolved_profile", "clip_camera_styles", "recent_actions", "recent_locations", "history_corrupt_warning", "clip_slots"}`, where each `clip_slots[i]` contains `subject_slots`, `person_count`, `item_labels`, `has_voice_refs`, `location_locked_by_set_ref`. |
| `run_stage1_action_writer` | `(*, stage0, clip_count=1, action_source="writer", seed_id=None, explicit_scenarios=(), seed_bank=(), dialogue_mode="non_verbal_only", backend="agy-local", timeout_sec=None, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None, rng=None) -> Dict[str, Any]` | • If `explicit_scenarios` provided: passes through (`0 ms` LLM).<br>• If `action_source == "seed_bank"` or `seed_id`: draws/resolves from `seed_bank` (`0 ms` LLM).<br>• If `action_source == "writer"`: builds contextual prompt (`theatrics.md`, enabled `seed_bank` anchors, drawn `style`, attached `<Subject 1..K>` + items/voices, `dialogue_mode`, `<= 10` recent actions/props), calls `_invoke_writer_llm`, validates against Stage 1 invariants with `<= 1` bounded retry.<br>Returns `{"clips": [{"clip_index", "action_text", "action_tag", "props_used", "action_source", "source_seed_id"}], "latency_ms": float, "retries": int}`. |
| `run_stage2_location_writer` | `(*, stage0, stage1_result, clip_count=1, location_source="writer", location_id=None, locations_bank=(), backend="agy-local", timeout_sec=None, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None, rng=None) -> Dict[str, Any]` | Runs **strictly after Stage 1**.<br>• For each clip where `location_locked_by_set_ref == True`: skips (`0 ms` LLM, `location_source="set_ref"`).<br>• For non-locked clips when `location_source == "location_bank"` or `location_id`: draws/resolves from `locations_bank` (`0 ms` LLM).<br>• For non-locked clips when `location_source == "writer"`: calls `_invoke_writer_llm` with Stage 1 `action_text`, `theatrics.md`, enabled `locations` anchors, drawn `style`, and `<= 10` recent locations; validates with `<= 1` bounded retry.<br>Returns `{"clips": [{"clip_index", "location_text", "location_tag", "location_source", "source_location_id", "location_locked_by_set_ref"}], "latency_ms": float, "retries": int}`. |
| `validate_action_writer_output` | `(raw_clips, *, stage0_slots, dialogue_mode, expected_clip_count) -> List[Dict[str, Any]]` | Checks non-empty `action_text`, `<= 450` chars/clip, zero out-of-range `<Subject N>` / `<Picture N>` tags, zero `<d>` tags when `dialogue_mode == "non_verbal_only"` & `0` voices, non-empty `action_tag`. Raises `WriterContractError` on violation so caller can run `<= 1` retry before `FilmsError("WRITER_CONTRACT_VIOLATION", status_code=502)`. |
| `validate_location_writer_output` | `(raw_clips, *, stage0_slots, clip_styles, expected_indices) -> List[Dict[str, Any]]` | Checks non-empty `location_text`, `<= 350` chars/clip, non-empty `location_tag`, zero `<Subject N>` / `<Picture N>` / `<d>` tags, and does not duplicate `style_opening`. |
| `combine_action_and_location` | `(action_text: str, location_text: str, *, location_locked_by_set_ref: bool = False) -> str` | Produces clean plain-English Scenario string for Stage 3 (omits invented venue if `location_locked_by_set_ref` is True). |
| `_invoke_writer_llm` | `(*, system_prompt, user_prompt, response_schema, backend, timeout_sec, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None) -> Tuple[Dict[str, Any], float]` | Multi-backend dispatch across `"gemini"` (`invoke_gemini_structured_json`), `"agy-local"` (`check_plain_agy_preflight` + `_invoke_headless_agy`), and `"qwen3.8-27b"` (`_compile_via_warm_qwen(..., system_prompt=..., probe_timeout_sec=5.0, timeout_sec=55.0)`). Zero silent fallback. |

### 4.3 Downstream Compiler, Colab, API & UI Integrations (`architecture-implementer`)

1. **`platodoom/episode_compiler.py`:**
   - **Keep `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) untouched.**
   - Parameterize `_compile_via_warm_qwen(..., system_prompt: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT, timeout_sec: float = 55.0, probe_timeout_sec: float = 5.0)`.
   - Update `_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`, and `compile_single_custom_clip` to load `load_channel_theatrics_markdown(...)`.
   - Thread `style_spec` (`style_opening`, `person_retention_marker`) through `_build_clip_ref2va_prompt` -> `format_ref2va_prompt(...)`.
   - In `compile_episode_prompts`:
     - When `level2_enabled=False`, delegate to `compile_verbatim_episode` (`0` writer calls).
     - Otherwise:
       1. Pre-assign clip references (`_preassign_clip_references` / `_preassign_clip_voice_references`) so Stage 0 knows exact per-clip `<Subject 1..K>` slots and `Set` locks before Stage 1 runs.
       2. Run `run_stage0_draw(...)` (`<= 10 ms`). If `render_profile` was `"auto"` or omitted when `style_id` is non-photorealistic, resolve episode profile via Stage 0.
       3. Determine writer mode: if caller supplied explicit `premise` (in single-premise mode) or explicit `clip_seeds`, preserve caller scenarios (`0 ms` Stage 1) while still running Stage 2 Location Writer unless `Set`-locked or `location_source="bypass"`. Otherwise run Stage 1 (`action_source` default `"writer"`) -> Stage 2 (`location_source` default `"writer"`).
       4. Combine Stage 1 + Stage 2 into Stage 3 Scenarios, run Stage 3 Ref2VA compiler (unchanged), hydrate clips with `style_spec` and full provenance fields, validate via `validate_episode_manifest(..., strict_profile=True)`, and call `append_channel_rolling_history(...)` atomically.
   - In `compile_single_custom_clip`:
     - Add optional parameters `action_source: Optional[str] = None`, `seed_id: Optional[str] = None`, `location_source: Optional[str] = None`, `location_id: Optional[str] = None`, `style_id: Optional[str] = None`, `auto_profile: bool = False`, `update_history: bool = True`.
     - If `verbatim=True`, skip Stage 1 & 2 (`0 ms`); only apply Stage 0 style opening if an explicit `style_id` was supplied.
     - If user typed `situation` / `raw_prompt` (and did NOT request `action_source in ("writer", "seed_bank")` / `seed_id`), preserve operator `situation` verbatim (`0` Stage 1 calls) and only run Stage 2 if `location_source` was explicitly requested (defaulting to operator-text bypass per Spec §6.8).
     - If `situation` is empty AND `action_source in ("writer", "seed_bank")` (or `seed_id` given), run full Order A (`Stage 0 -> Stage 1 -> Stage 2 -> Stage 3`) and append rolling history atomically on success.

2. **`platodoom/gemini_compiler.py`:**
   - Update `compile_website_custom_scene_submission`:
     - Preserve backward-compatible default when `submission` has blank `scenario` and does NOT request `action_source="writer"`, `location_source="writer"`, `style_id`, or `render_profile="base_30step"`/`"auto"`: uses `select_website_auto_seed_and_costar` + `realism_30step` + `photorealistic` style opening (`0` extra LLM calls, keeping `test_batch_storage_and_compiler.py:test_05` and `test_web_api.py:test_06` 100% green).
     - When `submission` requests `render_profile="base_30step"` or `"auto"`, `style_id`, `action_source="writer"`, or `location_source="writer"`: resolves via Stage 0/1/2 cleanly (still rejecting client-requested `turbo_8step` on public website submissions).

3. **`platodoom/films_colab.py` + Colab Notebooks:**
   - Fix `platodoom/films_colab.py:296`: use `is not None` so `realism_lora_strength=0.0` for `base_30step` is stamped as `0`, never `0.75`.
   - `notebooks/MiniMax_H3_Episode_Engine.ipynb`:
     - Cell 03: skip Realism LoRA download when `REALISM_LORA_STRENGTH <= 0.0`.
     - Cell 05 `build_realism_production_graph`: add `use_realism_lora: bool = True`; resolve from `episode.json["render_profile"]`: `use_realism_lora = (rp_id == "realism_30step") and bool(rp.get("use_realism_lora", True))`. When `False` (`base_30step`), omit node `"17"` (`LoraLoaderModelOnly`), wire `active_model_ref = ["1", 0]` (`UNETLoader`), strip any `r34l1sm` token, and run 30 steps with `res_multistep` / `beta`.
   - `notebooks/MiniMax_H3_Episode_Batch.ipynb`:
     - Cell 05 `build_episode_clip_graph`: 3-way dispatch for `turbo_8step` (node `"5"` + `"18"`, `euler`/`simple`, 8 steps, strip `r34l1sm`), `base_30step` (0 LoRA nodes, `active_model_ref = ["1", 0]`, `res_multistep`/`beta`, 30 steps, strip `r34l1sm`), and `realism_30step` (node `"17"` Realism LoRA, `res_multistep`/`beta`, 30 steps, enforce `r34l1sm`).
     - Cell 05 `L471-478`: preserve `base_30step` on `job_source == "website"` (only upgrade `turbo_8step` if present) and only fall back `realism_strength <= 0.0 -> 0.75` when `rp_id == "realism_30step"`.

4. **`platodoom/films.py` (HTTP API & Studio UI):**
   - HTTP Routes under `/api/channels/<cid>/`:
     - `GET /api/channels/<cid>`: include `theatrics_markdown`, `locations`, `styles`, 3 `render_profiles`, and rolling history summary/warnings.
     - `POST /api/channels/<cid>/locations`: CRUD (`add`, `update`, `toggle`, `delete`, `reset_defaults`, `replace`) persisted to local prefs + GCS `channel.json`.
     - `POST /api/channels/<cid>/styles`: toggle/CRUD (`toggle`, `add`, `update`, `delete`, `reset_defaults`) persisted to local prefs + GCS `channel.json`.
     - `POST /api/channels/<cid>/settings` (and `/profile`): sync `theatrics_markdown`, `locations`, `styles`, `render_profile` (including `base_30step`), `compiler_backend` (including `"gemini"`), `action_source`, `location_source`.
     - `POST /api/channels/<cid>/compile` & `/clips/compile`: forward `action_source`, `seed_id`, `location_source`, `location_id`, `style_id`, `render_profile`.
   - Studio UI (`_render_studio_html`, double-brace escaped for Python `.format()`, verified via `node --check`):
     - Add `base_30step` card to `#kcProfileGrid` and `KC_PROFILES`.
     - Add `<option value="gemini">Gemini API</option>` to `#kcBackendSelect`.
     - Expose Theatrics (`theatrics.md`) editor, Visual Styles (`styles/`) enable toggles, Golden Locations (`locations`) CRUD panel, and Action/Location Writer source controls.

5. **Packaging (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`):**
   - Replace `"channels/knightcore/aesthetics.md"` with `"channels/knightcore/theatrics.md"` and add `"styles/photorealistic.md"`, `"styles/ps2.md"`, `"styles/claymation.md"`, `"platodoom/channel_writers.py"` in identical order in both `RUNTIME_BUNDLE_MANIFEST` definitions.
   - Add `"styles/"` to `package.json` `"files"`.

---

## 5. Dependency Graph & Execution DAG

### 5.1 Runtime Execution DAG (Per Compilation Request)

```text
  [Request: channel_id, refs, voice_refs, render_profile_req, style_id, action_source, location_source, backend]
         │
         ├──(verbatim / level2_enabled=False)──────────────────────────────┐
         │                                                                 │
         ▼                                                                 │
  ┌─────────────────────────────────────────────────────────────────────┐  │
  │ STAGE 0: run_stage0_draw()  [<= 10 ms, 0 LLM, 0 network]            │  │
  │  • validate_clip_reference_caps()                                   │  │
  │  • resolve_stage0_style_and_render_profile() ──► 400 on incompatible │  │
  │  • draw_distinct_camera_styles()                                    │  │
  │  • load_channel_rolling_history()                                   │  │
  │  • inspect Set lock (location_locked_by_set_ref) & Subject slots    │  │
  └──────┬──────────────────────────────┬───────────────────────────────┘  │
         │                              │                                  │
         │ (action_source="writer")     │ (action_source="seed_bank"       │
         ▼                              │  or explicit scenario/premise)   │
  ┌──────────────────────────┐          │                                  │
  │ STAGE 1: Action Writer   │          ▼                                  │
  │  • LLM call (1 per ep)   │   [0 ms Deterministic Seed Draw / Passthru] │
  │  • <= 1 bounded retry    │          │                                  │
  │  • Fail fast on error    │          │                                  │
  └──────┬───────────────────┘          │                                  │
         └──────────────┬───────────────┘                                  │
                        ▼                                                  │
         ┌──────────────┴───────────────────────────────┐                  │
         │  (Strict sequential gate: Stage 2 needs      │                  │
         │   Stage 1 Action output first!)              │                  │
         └──────┬──────────────────────┬────────────────┘                  │
                │                      │                                   │
                │ (Set-locked OR       │ (location_source="writer"         │
                │  location_bank)      │  on >= 1 non-Set-locked clip)     │
                ▼                      ▼                                   │
         [0 ms Bypass / Draw]   ┌───────────────────────────┐              │
                │               │ STAGE 2: Location Writer  │              │
                │               │  • LLM call (1 per ep)    │              │
                │               │  • <= 1 bounded retry     │              │
                │               │  • Fail fast on error     │              │
                │               └──────┬────────────────────┘              │
                └──────────┬───────────┘                                   │
                           ▼                                               │
  ┌─────────────────────────────────────────────────────────────────────┐  │
  │ STAGE 3: Existing Ref2VA Compiler & Deterministic 6-Section Assembly│◄─┘
  │  • MINIMAX_H3_REF2VA_SYSTEM_PROMPT (strictly untouched)             │
  │  • format_ref2va_prompt(style_opening, person_retention_marker)     │
  │  • validate_ref2va_prompt() + validate_episode_manifest()           │
  └────────────────────────┬────────────────────────────────────────────┘
                           ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ POST-STAGE-3 COMMIT: append_channel_rolling_history() [atomic 0600] │
  └─────────────────────────────────────────────────────────────────────┘
```

### 5.2 Stage 3 Implementation & Verification DAG (Sandcastle Build Order)

Because `architecture-implementer` imports functions and data contracts exported by `platodoom/channels.py` and reads `styles/*.md` + `channels/knightcore/theatrics.md`:

```text
Phase A (Storage & Data Foundation — storage-implementer):
  1. Create styles/{photorealistic,ps2,claymation}.md + channels/knightcore/theatrics.md (delete aesthetics.md)
  2. Implement platodoom/channels.py (+ optional platodoom/config.py defaults):
     • base_30step + gemini registry + list_render_profiles(channel_kind=None)
     • theatrics loader + legacy fallback
     • 10-seed knightcore seed_bank + upgrade_legacy_seed_bank
     • 16-entry knightcore locations bank + CRUD/draw
     • styles/*.md loader + resolve_stage0_style_and_render_profile
     • rolling history atomic 0o600 store (<= 30 entries, <= 256 KiB)
     • format_ref2va_prompt(style_opening, person_retention_marker)
     • validate_episode_manifest provenance preservation
  3. Verify tests/test_fs010_banks_styles_profiles.py

         │  (Contracts locked in §4.1; merge-free disjoint files)
         ▼
Phase B (Writers, Compiler, Notebooks, API/UI, Bundle — architecture-implementer):
  Track B1 (Parallelizable internally once Phase A merged or against locked §4.1):
    • platodoom/channel_writers.py (Stage 0/1/2 + multi-backend dispatch)
    • notebooks/MiniMax_H3_Episode_Engine.ipynb & MiniMax_H3_Episode_Batch.ipynb + platodoom/films_colab.py
    • platodoom/bundle.py + bin/platodoom.mjs + package.json
  Track B2 (Depends on channel_writers.py):
    • platodoom/episode_compiler.py + platodoom/gemini_compiler.py
  Track B3 (Depends on Track B2 & channels.py):
    • platodoom/films.py (routes + Studio HTML/JS UI)
  Track B4 (Verification):
    • tests/test_fs010_writers_and_notebooks.py
    • Regression suite: tests/test_batch_storage_and_compiler.py, tests/test_batch_architecture_and_ui.py, tests/test_web_api.py, tests/test_rsi_pipeline_and_cli.py
```

---

## 6. Operational Budgets & Fail-Fast Gates

| Dimension | Enforced Ceiling | Enforcement Point |
|---|---|---|
| Stage 0 Draw | `<= 10 ms`, `0` LLM calls, `0` network calls | Pure-stdlib in-memory resolution in `channels.py` + `channel_writers.py` |
| Stage 1 & Stage 2 Timeouts | `gemini`: `<= 25.0s` (1-clip) / `<= 40.0s` (multi-clip); `agy-local`: `<= 55.0s` / `<= 85.0s`; `qwen3.8-27b`: `<= 5.0s` probe / `<= 55.0s` inference | `_invoke_writer_llm` passes exact backend timeouts; batched multi-clip JSON keeps multi-clip latency `O(1)` roundtrips |
| Compound `gemini` Compile Budget | `<= 95.0s` total (`Stage 0 + 1 + 2 + 3`) | Single-call Stage 1 + single-call Stage 2 + single-call Stage 3 (`<= 3` total LLM calls) |
| Rolling History Footprint | `<= 30` actions, `<= 30` locations, `<= 10` injected per prompt, `<= 256 KiB` disk | `append_channel_rolling_history` trims oldest entries & enforces size cap before `atomic_write_json(..., mode=0o600)` |
| GPU Spend on Upstream Failure | `0` GPU / `0` Colab notebook boots | Fail-fast exceptions (`400`/`502`/`503`) abort before manifest publish or GCS queue write |
