# `PLATODOOM // FILMS` Externalized System Prompts

Clean, isolated Markdown system prompts for `platodoom films` covering the **7 active Parallel Director Production Room prompts** and the **5 LLM model-compiler prompts** (12 total). Each prompt file contains **raw prompt text only** (no frontmatter or commentary) and is loaded dynamically from disk at runtime (failing fast with `PROMPT_FILE_MISSING` if absent).

## Universal Prompt Authoring Invariants (All 12 Prompts)

Every prompt in this directory obeys four strict constraints:

1. **Zero examples** — no illustrative phrases, parenthetical sample lists, or concrete sample nouns that cause LLM overfitting or halo bleed.
2. **Zero negatives** — all rules are stated affirmatively without prohibitive "pink-elephant" phrasing.
3. **Zero stopwatch guessing** — clip frame tiers (`124f`/`243f`/`362f`), reference caps (`MAX_REFS_PER_CLIP = 9`), open `delta_key` slug normalization, and schema validation belong to deterministic Python (`_dialogue_word_pacing_hint()` is disabled on Director clips).
4. **Channel-agnostic & appearance-neutral** — zero hardcoded genre, tone, species, humanoid-anatomy, wardrobe, indoor, or grit assumptions; all aesthetic choices come from `<CHANNEL_IDENTITY>`, `<CHANNEL_AESTHETIC>`, or the caller's structured input contract.

## Execution Topology (Alive Parallel Production Room → Base/Delta Phase 2 → Stateless Phase 3)

- **Phase 1 — Parallel Production Room:** `00_scene_marker.md` runs upfront with **zero tools** strictly on long or multi-scene inputs (auto-bypassed on short inputs). Immediately afterward (or from turn one on short inputs), `01_screenwriter.md`, `02_entity_finder.md`, `04_shot_director.md`, and `05a`/`05b`/`05c` execute **concurrently as live workers** over one shared local chapter workspace (`~/.platodoom/films/director/<channel_id>/<chapter_id>/`), all equipped with both `films_context` (read-only structured lookup) and `films_message` (fire-and-forget `needs_reply=false` notes + non-blocking `needs_reply=true` requests governed by the Single-Hop Reply Invariant), converging via atomic optimistic concurrency to quiescence and the deterministic **Pre-Image Coherence Gate**.
- **Phase 2 — Base Refs & Base-Anchored World Deltas (`Qwen_Image_2_1_Studio.ipynb`):** Generates brand-new `v0_base` entity refs (`05a`/`05b`/`05c` → `qwen_image_2_1_t2i.md`) and deduplicated Base-Anchored World-Delta variants (`qwen_image_2_1_edit.md`, edited directly from immutable `v0_base`, promoted to `refs/state_variants/<entity_id>/<state_hash>.png`). Manual operator `start_frame` uploads remain supported inside `{Custom Clip Builder}`.
- **Phase 3 — Stateless Zero-Halo MiniMax-H3 Render:** Compiles every Clip `N` independently via `minimax_h3_ref2va.md` using pure native MiniMax-H3 audio only (locked 6-key JSON `voice_profile`s), `"cut"`-based sequences by default, strict `<Picture K>`/`<Subject S>` bijection, and per-clip Realism LoRA (`r34l1sm`) disabled strictly on talking clips, then renders continuously in `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`) under the 4-plane 1-GPU Colab exclusivity lock.

## Director Production Room Prompts (7 Active)

| File | Role | Tools | Execution Mode | Downstream Consumer |
|---|---|---|---|---|
| [`00_scene_marker.md`](./00_scene_marker.md) | Scene Marker | None | Upfront on long/multi-scene inputs (auto-bypassed on short inputs) | Exact contiguous 1-based paragraph ranges for concurrent `01_screenwriter.md` workers |
| [`01_screenwriter.md`](./01_screenwriter.md) | Screenwriter | `films_context`, `films_message` | Concurrent live worker claiming scene partitions (or full short concept) and handling live beat-split/continuity messages | Atomic scene commits feeding concurrent `02_entity_finder.md` and `04_shot_director.md` |
| [`02_entity_finder.md`](./02_entity_finder.md) | Entity Finder, Roster Matcher & Voice Registrar | `films_context`, `films_message` | Concurrent live worker reconciling entities incrementally as scenes commit and as `films_message` requests arrive | Deterministic Python `entity_id`/`ref_id` minting, roster matching (`refs/{people,scenes,assets}/`, `channels/<cid>/sets/`), World-Delta ledger initialization, and locked 6-key JSON `voice_profile` registry (including `appears_visually: false` speakers) |
| [`04_shot_director.md`](./04_shot_director.md) | Shot Director | `films_context`, `films_message` | Concurrent live worker claiming scenes as beats and entity registrations commit, emitting pure text `framing`/`motion`, `dialogue`, and open `delta_key` `world_deltas` | Deterministic Pre-Image Coherence Gate, Phase 2 Base-Anchored World-Delta manifest, and stateless `platodoom/episode_compiler.py` (`minimax_h3_ref2va.md`) |
| [`05a_subject_visual_brief.md`](./05a_subject_visual_brief.md) | Subject Visual Designer (Natural Neutral Frontal Ortho `v0_base`) | `films_context`, `films_message` | Concurrent live worker for brand-new visual subjects (`matched_roster_id: null`, `appears_visually: true`, not user-uploaded) with live pre-Phase-2 revision | `platodoom/image_prompt_compiler.py` (`qwen_image_2_1_t2i.md` frontal orthographic base ref) |
| [`05b_setting_visual_brief.md`](./05b_setting_visual_brief.md) | Environment Designer (`v0_base`) | `films_context`, `films_message` | Concurrent live worker for brand-new settings (`matched_roster_id: null`) with live pre-Phase-2 revision | `platodoom/image_prompt_compiler.py` (`qwen_image_2_1_t2i.md` standalone establishing plate) |
| [`05c_asset_visual_brief.md`](./05c_asset_visual_brief.md) | Asset Visual Designer (`v0_base`) | `films_context`, `films_message` | Concurrent live worker for brand-new assets (`prop`/`weapon`/`vehicle`, `matched_roster_id: null`) with live pre-Phase-2 revision | `platodoom/image_prompt_compiler.py` (`qwen_image_2_1_t2i.md` isolated single-object sheet) |

## LLM Model-Compiler Prompts (5 Externalized)

| File | Role | Loader Module | When It Runs | Downstream Consumer |
|---|---|---|---|---|
| `minimax_h3_ref2va.md` | MiniMax-H3 6-Section `Ref2VA` Compiler (Pure Native Audio) | `platodoom/episode_compiler.py` | Stateless Phase 3 Director clips, `{Custom Clip Builder}`, Episode Studio compile & clip re-roll | `validate_ref2va_prompt()` (`platodoom/channels.py`) → `MiniMax_H3_Episode_Batch.ipynb` / `{Direct Studio Notebook}`s |
| `qwen_image_2_1_t2i.md` | `Qwen-Image-2.1` Text-to-Image Compiler | `platodoom/image_prompt_compiler.py` | Phase 2 brand-new `v0_base` refs (`05a`/`05b`/`05c`) & Image Studio T2I (`reference_count == 0`) | `platodoom/image_studio.py` → `Qwen_Image_2_1_Studio.ipynb` |
| `qwen_image_2_1_edit.md` | `Qwen-Image-2.1` Single- & Multi-Image Edit Compiler | `platodoom/image_prompt_compiler.py` | Phase 2 deduplicated Base-Anchored World-Delta edits on immutable `v0_base` & Image Studio Edit/Composition (`1..10` refs) | `platodoom/image_studio.py` → `Qwen_Image_2_1_Studio.ipynb` (`refs/state_variants/<entity_id>/<state_hash>.png`) |
| `character_swap_true_replace.md` | MiniMax-H3 Character Swap LoRA V1.5 `true_replace` Refiner | `platodoom/character_swap.py` | Character Swap default `true_replace` mode | `platodoom/character_swap.py` → `MiniMax_H3_Character_Swap.ipynb` / `MiniMax_H3_Character_Swap_Batch.ipynb` |
| `character_swap_refiner.md` | MiniMax-H3 Character Swap LoRA V1.5 6-Section `meld` Refiner | `platodoom/character_swap.py` | Character Swap `meld` mode | `format_character_swap_prompt()` (`platodoom/character_swap.py`) → `MiniMax_H3_Character_Swap.ipynb` / `MiniMax_H3_Character_Swap_Batch.ipynb` |

## Governance & Scope Boundaries

- **Voice Profiles & Operator Inspection:** `02_entity_finder.md` owns the locked 6-key acoustic `voice_profile` registry for pure native MiniMax-H3 speech, and the Studio UI provides direct visual inspection and selective asset re-roll.
- **Zero Hardcoded LLM System Prompts:** Zero LLM system prompts may reside in Python modules or Colab `.ipynb` notebooks (notebooks consume pre-compiled prompts via `{GCS Single Source of Truth}`).
- **Separate Non-LLM Surfaces:** `platodoom/person_ortho.py` (`build_person_ortho_prompts()`) is a deterministic direct Gemini image-generation prompt builder separate from the 5 LLM model-compiler prompts, and standalone `platodoom/voice_studio.py` contains zero LLM prompt compilers.
- **Three-Manifest Packaging Sync:** All 12 `.md` prompts ship cleanly across `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py`.
