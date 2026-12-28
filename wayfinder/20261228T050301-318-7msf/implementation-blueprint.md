# Implementation Blueprint (Auto-Bridged Stage 2 for FS-046 Part 1 Run `20261228T050301-318-7msf`)

## FS-046 PART 1 OF 3 Governance, Neutral Compiler & Voice-Swap Schema Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Never fabricate human species/anatomy/clothing terms for attached references; never silently fall back to unswapped voices when a Voice Studio reference is missing; never write custom audio DSP code or regex prompt surgery.
- **STRICT PART 1 SCOPE ONLY (`platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites):**
  - **IN SCOPE (§2, §3.1 contracts, §4 alignment/schema, §5.2 backend, §5.3 profile schema, §6 EC-01..03, EC-05, EC-06, EC-10, EC-11, EC-13, §7.1 #1–#2):**
    1. **Strictly Appearance-Neutral Prompt Compilation (`platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`):**
       - Eliminate all human-assumption instructions and fallback wording from prompt-compiler system prompts, subject definition templates, and retention-marker phrasing (never injecting unrequested *'the person'*, *'man'*, *'woman'*, *'hairstyle'*, *'hair'*, *'skin'*, *'skin rendering'*, *'clothing'*, *'outfit'*, *'wardrobe'*, *'arms'*, *'hands'*, *'index finger'*, *'fingers'*, *'eyebrows'*, *'brows'*, or *'sneakers'*).
       - Refer strictly neutrally to `<Subject N>` as the character or subject depicted in `<Picture K>` and preserve the operator's exact stated action without expanding verbs like *'gesturing'* into human-only anatomy.
       - Add a deterministic prompt neutrality validator that fails fast locally before publish/render if unrequested fabricated human-anatomy/wardrobe terms (absent from the operator's input premise/description) appear in compiled subject/retention prose.
    2. **Default `fully_preserved` Character Identity Lock & `<= 1536 px` Sizing Contract (`platodoom/visual_styles.py`, `platodoom/channels.py`):**
       - Default all uploaded character references (`role='reference'` from `People` or character slots) to **`fully_preserved`** on BOTH photorealistic AND stylized channels while keeping explicit manual per-character override (`partially_preserved`, `attribute_transfer`, `weak_reference`) fully respected (`EC-01`, `EC-02`). Keep pinned keyframes `fully_preserved`, Style References `attribute_transfer`, and set/location backgrounds `partially_preserved` (or `fully_preserved` if manually locked).
       - Default character-bearing episodes to high-detail reference sizing (`max` mode) with a deterministic L4 compute-budget ceiling **`<= 1536 px` longest edge** (never upscaling smaller uploads, `EC-13`), persisted cleanly in episode/clip render metadata for Part 3 notebooks.
    3. **Voice-Swap (Default) vs. Precision-Override (Opt-In) Schema, Room Acoustics, Validation & Render Profiles (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py`):**
       - Standardize per-clip voice-mode schema: `voice_mode` in `('voice_swap', 'precision_override', 'legacy_timbre', 'native')`, defaulting to `'voice_swap'` whenever a speaking character has a linked Voice Studio voice (and `'native'` for silent / non-swapped clips).
       - Standardize per-clip `room_acoustics_preset` in `('auto', 'subtle_room', 'hallway', 'outdoor', 'dry')` (default `'auto'` resolving cleanly to `'subtle_room'` / setting-matched preset) and optional per-voice metadata fields in `platodoom/voice_studio.py` (`pitch_shift_semitones`, `rvc_model_gcs_path`).
       - In `'voice_swap'` mode: compile clean `<d>[Language] ...</d>` attributed to `<Subject N> (S1)` with **zero `<Audio>` reference definitions**, **zero artificial timestamp constraints**, and **zero `r34l1sm` trigger token** on talking clips (`§3.1`, `§3.2`).
       - Enforce **1 speaking swapped voice per clip** validation in `'voice_swap'` mode (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `EC-05`) guiding operators to split into single-speaker clips (`1 shot = 1 beat`) or switch that clip to `'precision_override'`.
       - Enforce fail-fast `MISSING_VOICE_STUDIO_REFERENCE` validation (`EC-06`) before publish/enqueue whenever a Voice-Swap or Precision-Override clip references a Voice Studio voice whose `master_ref.wav` is missing/unreadable in `{GCS Single Source of Truth}`.
       - Preserve **`turbo_8step`** as the default render profile everywhere with clean per-episode support for **`base_20step`** (`int8_convrot`, 20 steps, `res_multistep` + `simple`, `shift_video=12.0`, `shift_audio=3.0`, zero Turbo LoRA, zero Realism LoRA on talking clips; never relaxing FS-035 public website `<= 15s` bounds).
    4. **Zero Regex Prompt Surgery & Deterministic `needs_recompile` State (`platodoom/channels.py`, `platodoom/episode_compiler.py`):**
       - Remove any backend regex prompt-patching helpers that strip/glue `<d>...</d>` onto compiled prose. Add deterministic `needs_recompile` tracking/validation so editing spoken wording, voice mode, or Precision-Override timing marks the clip stale and blocks publish/render (`CLIP_NEEDS_RECOMPILE`) until cleanly re-compiled (`EC-11`).
    5. **Exact 800-Sample (32 kHz) Precision-Override Alignment & Speech-Span Metadata (`platodoom/dialogue_assembler.py`):**
       - Align/pad every assembled Precision-Override `32 kHz` guide WAV deterministically to an exact multiple of **`800` samples** (`crop_input=False` AudioVAE parity, eliminating the upstream `12.5 ms` leading-sample crop, `EC-10`) and persist exact active speech-span intervals (`speech_spans: [{start_sec, end_sec, speaker_id, voice_id}, ...]`) plus room-acoustics metadata so Part 3 notebooks wire true `audio_denoise_mask = 0` hard audio latent locks cleanly.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` verifying: (1) appearance-neutral compilation across `People`/`Assets`/`Sets` on photorealistic & stylized channels contains `0` unrequested fabricated human terms (and validator catches/rejects fabricated anatomy prose); (2) character references default to `fully_preserved` even on stylized channels while respecting manual `partially_preserved` override and `<= 1536 px` ref ceiling; (3) Voice-Swap default compilation emits verbatim `<d>[Language] ...</d>` with `0` `<Audio>` refs and `0` `r34l1sm`, rejects 2+ swapped speakers in one clip (`EC-05`), and fails fast on missing `master_ref.wav` (`EC-06`); (4) `needs_recompile` blocks stale publish/render (`EC-11`) with zero regex prompt-patching; (5) `dialogue_assembler.py` produces exact `800`-sample-multiple 32 kHz WAVs (`samples % 800 == 0`) with accurate `speech_spans` metadata (`EC-10`); (6) `turbo_8step` default <-> `base_20step` profile validation — plus keep `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` (updating any legacy assertions that expected stylized channels to auto-downgrade character refs to `partially_preserved`) 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_046.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T050301-318-7msf/refined-specification.md`, `wayfinder/20261228T050301-318-7msf/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T050301-318-7msf/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-046 Part 1 of 3

**Run ID:** `20261228T050301-318-7msf`  
**Branch:** `agent/architecture-planner-20261228T050301-318-7msf`  
**Target Specification:** [functional_specification_046.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T050301-318-7msf/functional_specification_046.md) (Part 1 of 3 Governance Override in [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T050301-318-7msf/wayfinder/20261228T050301-318-7msf/refined-specification.md))  
**Discovery Anchor:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T050301-318-7msf/wayfinder/20261228T050301-318-7msf/codebase-map.md)  
**Authoritative Glossary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T050301-318-7msf/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Status:** Complete Unified Stage 2 Plan (`{sufficient}` for single-owner Stage 3 `architecture-implementer`)

---

## 0. Governance, Strict Part 1 Scope & Contract Reconciliation

### 0.1 Strict Part 1 File Ownership Boundary (Zero Out-of-Scope Edits)
Stage 3 (`architecture-implementer`, single worktree, zero parallel Stage 3 collision risk) owns **exclusively** the following 5 existing backend Python modules plus Part 1 pytest suites:

| Ownership | Files | Role in FS-046 Part 1 |
|---|---|---|
| **Owned Backend Modules (5)** | `platodoom/visual_styles.py` | Appearance-neutral retention explanations, `fully_preserved` character default across stylized & photorealistic channels, `REF_IMAGE_MAX_EDGE_PX = 1536`, `compute_capped_ref_dimensions`, `validate_ref_image_max_edge_px`, character-bearing `"max"` ref sizing, `DEFAULT_BASE_STEPS = 20`. |
| | `platodoom/voice_studio.py` | Optional `voice_meta.json` fields (`pitch_shift_semitones`, `rvc_model_gcs_path`), `resolve_voice_master_ref_gcs_path`, fail-fast `verify_voice_studio_reference_on_gcs` (`MISSING_VOICE_STUDIO_REFERENCE`). |
| | `platodoom/channels.py` | Appearance-neutral `format_ref2va_prompt` defaults, deterministic `find_fabricated_anatomy_terms` (`FABRICATED_ANATOMY_TERM`), `voice_mode` / `voice_swap` / `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (`EC-05`), `room_acoustics_preset`, zero `r34l1sm` on talking clips, `needs_recompile` / `compiled_input_hash` state machine (`CLIP_NEEDS_RECOMPILE`, `EC-11`), `compute_dialogue_speech_spans` (`EC-09`), `turbo_8step` default <-> `base_20step` official Stock Base (`int8_convrot`, `simple` scheduler, EC-07/EC-08), raw-disk-aware `knightcore` default alignment, `ChannelGCSStore` voice hydration + fail-fast publish gates (`EC-06`, `EC-11`). |
| | `platodoom/dialogue_assembler.py` | Pure-stdlib `align_sample_count_800` & `align_wav_32k_to_800_samples` (`crop_input=False`, `EC-10`), `speech_spans` / `speech_token_spans` / `audio_vae_crop_input=false` / `room_acoustics_preset` export on `dialogue_track` & GCS guide custom metadata. |
| | `platodoom/episode_compiler.py` | Appearance-neutral `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `_format_ref_slot_for_llm`, `_adapt_scenario_for_attached_refs`, Voice-Swap zero-`<Audio>` `_build_dialogue_instructions` branch, `_build_clip_ref2va_prompt` neutrality gate + zero `r34l1sm` on talking clips, `needs_recompile=False` + `compiled_input_hash` + `ref_image_max_edge_px=1536` stamping across all 4 compiler entry points & `reindex_custom_clips`. |
| **Owned Test Suites** | `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` (new) | Complete Part 1 contract, edge-case, cold-import, and round-trip verification suite. |
| | `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | Targeted intentional reconciliation of legacy pre-FS-046 assertions superseded by FS-046 §2.1, §2.2, §3.2, §5.3, and `EC-06`. |
| **STRICTLY DO NOT TOUCH** | `platodoom/films.py` (Part 2), `platodoom/films_colab.py` (Part 3), `notebooks/*.ipynb` (Part 3), `platodoom/config.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/` | Strictly out of scope for Part 1. Zero new `.py` files under `platodoom/` so the 183-entry `RUNTIME_BUNDLE_MANIFEST` lockstep parity stays untouched and 100% green. |

> [!IMPORTANT]
> **Root-Cause Design Decision — `platodoom/config.py` Isolation Without Scope Creep:**
> `platodoom/config.py:115` (`DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`) currently seeds `"render_profile": "realism_30step"` and `"base_steps": 30`, which `load_user_config()` deep-merges whenever no config file exists on disk. Because `platodoom/config.py` is outside the 5 owned Part 1 backend modules, `platodoom/channels.py`'s `get_channel_preferences()` and `save_channel_preferences()` resolve raw disk JSON presence (`resolve_user_config_path`) when `config is None`: if `films.channels.<cid>.render_profile` / `base_steps` was **not** explicitly written by the operator to `~/.platodoom/config.json`, `channels.py` applies `DEFAULT_RENDER_PROFILE_ID` (`"turbo_8step"`) and `DEFAULT_BASE_STEPS` (`20`) and stamps those values on first save — guaranteeing 100% runtime `{correctness}` for fresh `knightcore` workspaces with **zero** edits to `platodoom/config.py` and **zero** monkeypatching. (Aligning `config.py:115` directly is noted as an optional cosmetic follow-up outside Part 1.)

### 0.2 Authoritative Contract Names (Reconciling `refined-specification.md` vs. Exploratory `codebase-map.md`)
All Stage 3 code and tests MUST use these exact canonical contract identifiers mandated by [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T050301-318-7msf/wayfinder/20261228T050301-318-7msf/refined-specification.md):

| Concept | Mandatory Canonical Identifier / Shape | Replaces Exploratory Draft Name in `codebase-map.md` |
|---|---|---|
| Per-clip `voice_mode` enum | `("voice_swap", "precision_override", "legacy_timbre", "native")` | `("none", "voice_swap", "precision_override", "legacy_audio_ref")` |
| Multi-speaker Voice-Swap collision code (`EC-05`) | `"MULTI_SPEAKER_VOICE_SWAP_CONFLICT"` (HTTP 400) | `"VOICE_SWAP_MULTI_SPEAKER_CONFLICT"` |
| Missing Voice Studio `master_ref.wav` code (`EC-06`) | `"MISSING_VOICE_STUDIO_REFERENCE"` (HTTP 400) | *(same)* |
| Stale post-compile clip code (`EC-11`) | `"CLIP_NEEDS_RECOMPILE"` (HTTP 400) | *(same)* |
| Prohibited fabricated anatomy code (`§2.1`, `EC-01`) | `"FABRICATED_ANATOMY_TERM"` (HTTP 400) | *(same)* |
| Invalid clip `voice_mode` / room preset / ref cap / WAV align | `"INVALID_VOICE_MODE"`, `"INVALID_ROOM_ACOUSTICS_PRESET"`, `"INVALID_REF_IMAGE_RESOLUTION"`, `"INVALID_AUDIO_ALIGNMENT_INPUT"` (HTTP 400) | *(clarified)* |
| Active speech spans (`dialogue_track["speech_spans"]`, `EC-09`) | List of structured dicts: `[{"line_id", "start_sec", "end_sec", "speaker_id", "voice_id", "character_ref", "subject_slot", "start_token", "end_token"}, ...]` (plus merged `speech_token_spans: [[s_tok, e_tok], ...]` and complementary `silent_spans`) | Raw `[[s, e], ...]` float pairs |
| Room acoustics presets | `("auto", "subtle_room", "hallway", "outdoor", "dry")` | *(same)* |
| Reference L4 resolution cap (`F-07`, `EC-13`) | `REF_IMAGE_MAX_EDGE_PX = 1536` (`ref_image_max_edge_px <= 1536`) | *(same)* |
| Default render profile & 20-step Base (`§5.3`, `EC-07`, `EC-08`) | `DEFAULT_RENDER_PROFILE_ID = "turbo_8step"`; `base_20step` (`quantization="int8_convrot"`, `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`) | *(same)* |

---

## 1. System Architecture, Dataflow & Project Logic

### 1.1 End-to-End Backend Dataflow Architecture
FS-046 Part 1 upgrades the five backend domain modules in place so that every downstream consumer — Part 2 local Episode Studio (`platodoom/films.py`), Part 3 Colab episode & batch notebooks (`platodoom/films_colab.py`, `notebooks/*.ipynb`), and the `{Public TikTok-Style Website}` (`platodoom/gemini_compiler.py`) — operates over a single, contradiction-free, fail-fast contract backed by `{GCS Single Source of Truth}`.

```mermaid
flowchart TD
    subgraph Inputs["Authoring & Reference Inputs"]
        VRefs["Visual References (1..9)\nPeople / Assets / Sets / Styles / Keyframes\n+ optional chip voice_id & speaking"]
        Scene["Operator Text\nsituation / premise / raw_prompt"]
        VMode["Per-Clip Voice Controls\nvoice_mode | voice_swap | dialogue_track | room_acoustics_preset"]
        Profile["Episode Render Profile\nturbo_8step (Default) <-> base_20step (Stock Base)"]
    end

    subgraph StyleAndVoice["Tier 0: Leaf Domain Contracts (Pure Stdlib)"]
        VS["platodoom/visual_styles.py\n- character default: fully_preserved (photo & stylized)\n- character-bearing ref_image_size = 'max' (<= 1536 px)\n- appearance-neutral retention explanations"]
        VStudio["platodoom/voice_studio.py\n- validate_voice_meta (+pitch_shift_semitones, +rvc_model_gcs_path)\n- resolve_voice_master_ref_gcs_path\n- verify_voice_studio_reference_on_gcs (EC-06)"]
    end

    subgraph Compiler["Tier 2B: Prompt Compilation (platodoom/episode_compiler.py)"]
        PreGate["Fail-Fast Pre-LLM Gates\n1. Caps & Frame/Chain Grid\n2. resolve_clip_voice_mode + validate_clip_voice_swap (EC-05)\n3. validate_dialogue_track (Precision Override fit)\n4. resolve_room_acoustics_preset"]
        PromptGen["Appearance-Neutral LLM / Verbatim Compile\n- Neutral MINIMAX_H3_REF2VA_SYSTEM_PROMPT\n- Neutral _format_ref_slot_for_llm\n- Voice-Swap branch: 0 <Audio>, 0 timestamps, 0 r34l1sm"]
        Stamp["Post-Compile Assembly & Fingerprint Stamp\n- format_ref2va_prompt + validate_ref2va_prompt\n- find_fabricated_anatomy_terms (FABRICATED_ANATOMY_TERM)\n- needs_recompile=False, compiled_input_hash=SHA256"]
    end

    subgraph CoreSchema["Tier 1: Authoritative Schema & Publish Spine (platodoom/channels.py)"]
        EditState["Post-Compile Edit State Machine (Zero Regex Surgery)\n- apply_clip_post_compile_edit -> needs_recompile=True\n- evaluate_clip_recompile_status (explicit OR hash drift)"]
        ManifestVal["validate_episode_manifest\n- clip voice_mode, voice_swap, room_acoustics_preset\n- ref_image_max_edge_px <= 1536\n- precision_override_turbo_advisory (EC-08)\n- reject_stale_clips gate (CLIP_NEEDS_RECOMPILE)"]
        PubGate["ChannelGCSStore.publish_episode_manifest\n1. Reject stale clips (CLIP_NEEDS_RECOMPILE)\n2. Assemble Precision-Override WAVs (Tier 2A)\n3. Verify all GCS refs + master_ref.wav (EC-06)\n4. Atomic episode.json upload to GCS"]
    end

    subgraph Assembler["Tier 2A: Precision-Override Audio Assembly (platodoom/dialogue_assembler.py)"]
        Align["Exact 800-Sample 32 kHz Alignment (EC-10)\n- mix_dialogue_wavs_local (T_aud * 800, crop_input=False)\n- align_wav_32k_to_800_samples (pure-stdlib RIFF tail-pad)"]
        Spans["Speech-Span Export (EC-09)\n- speech_spans [{start_sec, end_sec, speaker_id, voice_id, start_token, end_token}]\n- speech_token_spans & silent_spans\n- GCS guide_32k custom metadata"]
    end

    GCS["{GCS Single Source of Truth}\nrefs/voices/<vid>/{master_ref.wav, voice_meta.json}\nchannels/<cid>/episodes/<eid>/{episode.json, dialogue/*.wav}"]
    Downstream["Downstream Consumers (Deferred Parts 2 & 3)\nPart 2: platodoom/films.py Studio UI\nPart 3: films_colab.py + 3 Episode Notebooks"]

    VRefs --> VS
    VRefs --> PreGate
    Scene --> PreGate
    VMode --> PreGate
    Profile --> ManifestVal

    VS --> PromptGen
    VS --> ManifestVal
    VStudio --> ManifestVal
    VStudio --> PubGate

    PreGate --> PromptGen --> Stamp --> ManifestVal
    ManifestVal --> EditState
    EditState -->|"Re-Compile Clip"| PreGate
    EditState -->|"Attempt Publish while Stale -> HTTP 400"| PubGate
    ManifestVal --> PubGate
    PubGate -->|"Precision Override Clips"| Align --> Spans --> GCS
    PubGate -->|"Verified Manifest"| GCS
    GCS --> Downstream
```

### 1.2 Post-Compile `needs_recompile` State Machine (Zero Regex Prompt Surgery, §5.2, EC-11)
Post-compile regex text surgery on compiled 6-section prose is strictly forbidden in Python backend modules (and Part 2 will delete the legacy JS regex patcher in `platodoom/films.py:11636` and wire directly to this backend contract).

```mermaid
stateDiagram-v2
    [*] --> DraftUncompiled: Author clip inputs
    DraftUncompiled --> CompiledClean: compile_single_custom_clip / compile_episode_prompts / compile_verbatim_episode
    CompiledClean --> CompiledClean: Publish unchanged episode.json (or assemble WAVs without editing wording/timing/voice)
    CompiledClean --> NeedsRecompile: apply_clip_post_compile_edit() OR direct mutation of situation / voice_mode / voice_swap / dialogue_track wording or timing / refs / num_frames
    NeedsRecompile --> BlockedPublish: publish_episode_manifest() -> HTTP 400 CLIP_NEEDS_RECOMPILE
    BlockedPublish --> NeedsRecompile: Operator inspects stale_clip_indices & reasons
    NeedsRecompile --> CompiledClean: reroll_single_clip() OR compile_single_custom_clip() -> regenerates clean 6-section prompt, stamps needs_recompile=False & fresh compiled_input_hash
```

**Critical Fingerprint Boundary (`compute_clip_compile_fingerprint`):**
To ensure `ChannelGCSStore.publish_episode_manifest()` can auto-assemble Precision-Override WAVs (which populates `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, `assembled_*_sample_count`, `speech_spans`, and live `audio_generation`) **without** falsely invalidating a clean compiled clip, `compute_clip_compile_fingerprint(clip)` hashes **strictly** the prompt-driving inputs:
1. Normalized `situation` (stripped string)
2. Effective `dialogue_mode` (`"non_verbal_only"` | `"dialogue_allowed"`)
3. Effective `voice_mode` (`"voice_swap"` | `"precision_override"` | `"legacy_timbre"` | `"native"`)
4. Normalized `voice_swap` target binding: `(voice_id, master_ref_gcs_path, character_ref, subject_slot, language)` (or `None`)
5. Normalized `dialogue_track` prompt-driving tuple (when `mode == "voice_studio_locked"`): `(mode, [[line_id, speaker_type, character_ref, voice_id, canonical_spoken_text, language, round(start_offset_sec, 6), round(duration_sec, 6)], ...])` — **intentionally excluding** `audio_gcs_path`, `audio_generation`, `gain_db`, `assembled_*`, and `speech_spans` so GCS take swaps/assembly do not mask `DIALOGUE_AUDIO_MISSING` or falsely trip `CLIP_NEEDS_RECOMPILE`!
6. Normalized `voice_references` identities: `[[object_path, target_role, target_subject_slot, language], ...]`
7. Normalized `references` prompt-driving fields: `[[picture_slot, object_path, kind, frame_role, retention_mode, keyframe_time_sec, voice_id, speaking], ...]`
8. Temporal & visual framing: `(num_frames, bool(chain_from_previous), style_signature)`

Any mutation to spoken wording, linked voice, `voice_mode`, Precision-Override timing, attached references, retention mode, or frame duration changes the SHA-256 fingerprint deterministically, so `evaluate_clip_recompile_status(clip)` detects **both** explicit `clip["needs_recompile"] is True` **and** silent drift (`compiled_input_hash != current_input_hash`).

### 1.3 Canonical Data Schemas (Additive & Backward-Compatible)

#### A. Per-Clip FS-046 Fields (`episode["clips"][i]`)
```json
{
  "clip_index": 1,
  "num_frames": 124,
  "dialogue_mode": "dialogue_allowed",
  "voice_mode": "voice_swap",
  "voice_swap": {
    "voice_id": "dev_homo",
    "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
    "character_ref": "refs/people/tiniman_ortho.jpeg",
    "subject_slot": 1,
    "speaker_tag": "S1",
    "language": "English",
    "ref_text": "",
    "pitch_shift_semitones": null,
    "rvc_model_gcs_path": null
  },
  "room_acoustics_preset": "auto",
  "room_acoustics_resolved": {
    "requested_preset": "auto",
    "resolved_preset": "subtle_room",
    "display_label": "Subtle Room (Default)",
    "wet_mix": 0.10,
    "highpass_hz": 100,
    "hf_rolloff_hz": 8500,
    "decay_sec": 0.35
  },
  "needs_recompile": false,
  "recompile_reason": "",
  "compiled_input_hash": "<64-char sha256 hex>",
  "references": [
    {
      "picture_slot": 1,
      "kind": "person",
      "category": "people",
      "object_path": "refs/people/tiniman_ortho.jpeg",
      "retention_mode": "auto",
      "voice_id": "dev_homo",
      "speaking": true
    }
  ],
  "voice_references": []
}
```
*Backward compatibility:* When omitted on pre-FS-046 manifests, `validate_episode_manifest()` infers `voice_mode` cleanly (`"precision_override"` if locked `dialogue_track`, `"voice_swap"` if `voice_swap` or active speaking ref `voice_id`, `"legacy_timbre"` if `voice_references`, else `"native"`), defaults `room_acoustics_preset` to `"auto"`, and defaults `needs_recompile` to `False` (without fabricating a `compiled_input_hash` on legacy uncompiled fixtures).

#### B. Precision-Override `dialogue_track` Additive Fields (`episode["clips"][i]["dialogue_track"]`)
```json
{
  "schema_version": "1.0",
  "mode": "voice_studio_locked",
  "audio_policy": "studio_dialogue_only",
  "target_frame_count": 243,
  "target_audio_tokens": 405,
  "clip_duration_sec": 10.125,
  "audio_vae_crop_input": false,
  "room_acoustics_preset": "auto",
  "room_acoustics_resolved": {
    "requested_preset": "auto",
    "resolved_preset": "subtle_room",
    "display_label": "Subtle Room (Default)",
    "wet_mix": 0.10,
    "highpass_hz": 100,
    "hf_rolloff_hz": 8500,
    "decay_sec": 0.35
  },
  "ambient_bed_enabled": true,
  "speech_spans": [
    {
      "line_id": "line_01",
      "start_sec": 2.5,
      "end_sec": 7.9,
      "speaker_id": "S1",
      "voice_id": "dev_homo",
      "character_ref": "refs/people/tiniman_ortho.jpeg",
      "subject_slot": 1,
      "start_token": 100,
      "end_token": 316
    }
  ],
  "speech_token_spans": [[100, 316]],
  "silent_spans": [
    {"start_sec": 0.0, "end_sec": 2.5, "start_token": 0, "end_token": 100},
    {"start_sec": 7.9, "end_sec": 10.125, "start_token": 316, "end_token": 405}
  ],
  "lines": ["..."],
  "assembled_master_48k_gcs_path": "channels/.../dialogue/clip_01_master_48k.wav",
  "assembled_guide_32k_gcs_path": "channels/.../dialogue/clip_01_guide_32k.wav",
  "assembled_master_sample_count": 486000,
  "assembled_guide_sample_count": 324000,
  "dialogue_track_hash": "<unchanged FS-043 SHA-256 hex>"
}
```
*GCS Cache Invariant:* `compute_dialogue_track_hash(...)`'s canonical payload tuple is **NOT modified**, so all existing assembled WAV caches on `{GCS Single Source of Truth}` stay 100% valid.

#### C. Episode-Level Additive Fields (`episode.json`)
- `"ref_image_size"`: `"max"` by default whenever any clip includes a character reference (`kind == "person"`), regardless of photorealistic vs. stylized mode (honoring explicit `"match"` override).
- `"ref_image_max_edge_px"`: integer in `[1, 1536]`, defaulting to `1536` (`REF_IMAGE_MAX_EDGE_PX`), persisted cleanly for Part 3 Colab downscaling (`EC-13`).
- `"render_profile"`: defaults to `"turbo_8step"`. Includes `"quantization"` (`"int8_convrot"` on `base_20step`), and attaches non-blocking `"precision_override_turbo_advisory": True` + `"precision_override_advisory_message"` whenever `profile_id == "turbo_8step"` and any clip uses `voice_mode == "precision_override"` (`EC-08`).

#### D. `voice_meta.json` Additive Fields (`refs/voices/<voice_id>/voice_meta.json`)
- `"pitch_shift_semitones"`: `Optional[float]` (`None` default, finite number in `[-12.0, +12.0]`, rounded to 3 decimals; rejects `bool`/non-finite/out-of-range with `INVALID_VOICE_META`).
- `"rvc_model_gcs_path"`: `Optional[str]` (`None` default; validated canonical path via `validate_voice_media_proxy_path`, suffix `.pth` or `.zip`, scoped to `refs/voices/<voice_id>/` when under `refs/voices/` or `voice_studio/`; rejects traversal/`gs://`/cross-voice paths with `INVALID_VOICE_META`).

### 1.4 Operational & Physical-Reality Budgets (First-Principles Verification)
| Invariant | Budget / Bound | Enforcement Mechanism |
|---|---|---|
| `platodoom/visual_styles.py` cold import | `< 2 ms`, pure stdlib only | Zero new external imports (`copy`, `math`, `re`, `typing` only). |
| `platodoom/voice_studio.py` cold import & RSS | `<= 500 ms`, `<= 200 MiB` RSS | Zero eager `torch`/`numpy`/`scipy`/`PIL`/`librosa`/`soundfile`/`google.*` imports. |
| `platodoom/dialogue_assembler.py` 800-sample alignment | Pure stdlib RIFF PCM reader/writer; `samples % 800 == 0`; `0` leading samples dropped (`crop_input=False`) | Exact byte-level RIFF header + tail zero-padding + mandatory RIFF re-probe assertion (`EC-10`). |
| GCS custom metadata payload (`guide_32k.wav`) | `< 2.0 KiB` (strictly below GCS 8 KiB custom-metadata cap) | `<= 16` lines × `~110 B` compact JSON (`separators=(",", ":")`) = max `~1.76 KiB`. |
| L4 Reference Attention Budget (`F-07`, `EC-13`) | `max(w, h) <= 1536 px`, zero upscaling | `validate_ref_image_max_edge_px` rejects `> 1536` or `<= 0`; `compute_capped_ref_dimensions` preserves aspect ratio cleanly. |
| 183-Entry Runtime Bundle Parity | Exact 183 entries (`platodoom/bundle.py` == `bin/platodoom.mjs`) | Zero new `.py` files created under `platodoom/`. |
| Local Validation Latency | `< 10 ms` per clip (`O(L)` regex & JSON checks, 0 network calls during compile validation) | Pre-LLM fail-fast gates run synchronously in memory before any LLM call or GCS upload. |

---

## 2. Discrete Modules & Exact Function Responsibilities

### 2.1 `platodoom/visual_styles.py` (Leaf Module A)

| Symbol | Action | Exact Signature & Input/Output Contract |
|---|---|---|
| `DEFAULT_BASE_STEPS` (L20) | **Modify** | Change `30` -> `20` (aligned with FS-046 §5.3 official 20-step Stock Base). |
| `REF_IMAGE_MAX_EDGE_PX` (new near L20) | **Add** | Constant `REF_IMAGE_MAX_EDGE_PX: int = 1536`. |
| `validate_ref_image_max_edge_px` (new near L1144) | **Add** | `validate_ref_image_max_edge_px(raw_val: Any, *, default: int = REF_IMAGE_MAX_EDGE_PX) -> int`. Returns `default` if `raw_val is None` or `""`. Rejects `bool`, non-int (or non-integer float), `<= 0`, or `> REF_IMAGE_MAX_EDGE_PX` (`1536`) with `ValueError`. |
| `compute_capped_ref_dimensions` (new near L1144) | **Add** | `compute_capped_ref_dimensions(width: int, height: int, *, max_edge_px: int = REF_IMAGE_MAX_EDGE_PX) -> Tuple[int, int]`. Validates positive ints (not `bool`) and `1 <= max_edge_px <= 1536`. If `max(width, height) <= max_edge_px`, returns `(width, height)` unchanged (**never upscales**). Else downscales proportionally so `max(new_w, new_h) == max_edge_px` and `min(new_w, new_h) >= 1`. |
| `resolve_effective_clip_provenance` (L1066–1142) | **Modify** | For `kind == "person"` under `is_stylized=True`: when `raw_override == ""` and `keep_as_is is None` (default `auto`), ALWAYS return `"recommended_marker": "fully_preserved"` (preserving `"provenance": "raw_photo"` when `stored_prov != "stylized"` and `"provenance": "stylized"` when matched). Explicit downgrade (`raw_override in ("raw_photo", "restyle", "raw")` or `keep_as_is is False`) returns `"recommended_marker": "partially_preserved"`. Non-character kinds (`style -> attribute_transfer`, `set -> partially_preserved` unless stylized/locked, `prop/weapon/vehicle -> partially_preserved` when stylized raw photo, pinned keyframes -> `fully_preserved`) keep their exact existing rules (§2.2). |
| `resolve_effective_visual_retention` (L884–942) | **Modify** | Suppress `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` high-conflict advisory for `kind == "person"` (since `fully_preserved` is now the intended default on stylized channels). Keep `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` for non-person raw refs (`set`, `prop`, `weapon`, `vehicle`) when manually locked to `fully_preserved` under stylization, scrubbing `"live-action skin"` from `advisory_message` to `"photographic surfaces, lighting, and studio backgrounds"`. Keep `STYLE_REF_FULLY_PRESERVED` unchanged. |
| `build_default_retention_explanation` (L945–1063) | **Modify** | Replace ALL 7 `norm_kind == "person"` branches (L996, L1002, L1007, L1017, L1023, L1028, L1040) with strictly appearance-neutral phrasing citing *"the character's visual identity, silhouette, proportions, markings, and surface traits depicted in the reference image"* — zero `"person"`, `"hair"`, `"hairstyle"`, `"skin"`, `"clothing"`, `"outfit"`, or `"wardrobe"`. |
| `resolve_ref_image_size` (L1144–1202) | **Modify** | Respect explicit `requested_ref_image_size == "match"` -> `"match"` and `"max"` -> `"max"`. Otherwise, flatten refs from `clips_or_refs`: if **any** ref has `_infer_ref_kind(r) == "person"` (character-bearing episode/clip), return **`"max"`** on BOTH photorealistic AND stylized channels (§2.2). For clips/episodes with zero `person` refs, preserve existing stylized/photorealistic resolution logic. |

### 2.2 `platodoom/voice_studio.py` (Leaf Module B)

| Symbol | Action | Exact Signature & Input/Output Contract |
|---|---|---|
| `MIN_VOICE_PITCH_SHIFT_SEMITONES`, `MAX_VOICE_PITCH_SHIFT_SEMITONES`, `VALID_RVC_MODEL_EXTENSIONS` | **Add** | `-12.0`, `12.0`, `(".pth", ".zip")`. |
| `validate_voice_meta` (L3075–3257) | **Modify** | Extend canonical schema with 2 optional fields (both default cleanly to `None` so existing 15-field JSON docs remain 100% valid):<br>1. `pitch_shift_semitones`: `None` or finite `int`/`float` (not `bool`) in `[-12.0, +12.0]`, normalized to `round(float(v), 3)`.<br>2. `rvc_model_gcs_path`: `None`/`""` -> `None`, or canonical GCS path validated via `validate_voice_media_proxy_path`, suffix in `(".pth", ".zip")`, and if starting with `refs/voices/`, strictly scoped under `refs/voices/<voice_id>/`.<br>Invalid values raise `FilmsValidationError("INVALID_VOICE_META", ..., status_code=400)`. |
| `resolve_voice_master_ref_gcs_path` (new near L430) | **Add** | `resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]`.<br>- Structured slug (`_SAFE_VOICE_ID_RE`): returns `{"voice_id": vid, "structured": True, "master_ref_gcs_path": f"refs/voices/{vid}/master_ref.wav", "voice_meta_gcs_path": f"refs/voices/{vid}/voice_meta.json"}`.<br>- Explicit structured path `refs/voices/<vid>/master_ref.wav`: extracts `vid` via `validate_voice_id`, returns same structured dict.<br>- Legacy flat `refs/voices/<file>.<audio_ext>`: validates via `validate_voice_media_proxy_path` + audio suffix, returns `{"voice_id": None, "structured": False, "master_ref_gcs_path": path, "voice_meta_gcs_path": None}`.<br>- Rejects empty, non-str, traversal, `gs://`, or invalid prefix with `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400)` (or `INVALID_VOICE_ID` for explicit slug validation helpers; on voice-swap lookup, raises `MISSING_VOICE_STUDIO_REFERENCE` with `details={"voice_id": raw}`). |
| `verify_voice_studio_reference_on_gcs` (new near L460) | **Add** | `verify_voice_studio_reference_on_gcs(gcs_store: FilmsGCSStore, voice_id_or_path: str, *, rvc_model_gcs_path: Optional[str] = None, clip_index: Optional[int] = None) -> Dict[str, Any]`.<br>1. Resolves canonical paths via `resolve_voice_master_ref_gcs_path`.<br>2. Calls `gcs_store.head_object(master_ref_gcs_path)` -> if `None` or `size_bytes <= 0`, fails fast with `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"voice_id": ..., "object_path": master_ref_gcs_path, "clip_index": clip_index})`.<br>3. If structured and `voice_meta.json` exists, reads it (best-effort parse -> if corrupt JSON raises `INVALID_VOICE_META`) to extract `ref_text`, `language`, `pitch_shift_semitones`, and fallback `rvc_model_gcs_path`.<br>4. If an `rvc_model_gcs_path` is active (explicit or from `voice_meta.json`), verifies it via `gcs_store.head_object(rvc_path)` (`size_bytes > 0`) -> fails fast with `MISSING_VOICE_STUDIO_REFERENCE` if missing/empty.<br>5. Returns `{"ok": True, "voice_id": ..., "structured": ..., "master_ref_gcs_path": ..., "gcs_uri": ..., "generation": ..., "size_bytes": ..., "voice_meta": ..., "rvc_model_gcs_path": ...}`. |
| `VoiceStudioGCSStore.lock_voice_from_job` (L5134) & `save_structured_voice` (L5396) | **Modify** | Add optional kwargs `pitch_shift_semitones: Optional[float] = None` and `rvc_model_gcs_path: Optional[str] = None`, passed through to `validate_voice_meta`. |
| `VoiceStudioGCSStore.verify_voice_reference` (new on class) | **Add** | Thin wrapper delegating to `verify_voice_studio_reference_on_gcs(self._gcs(), voice_id_or_path, rvc_model_gcs_path=rvc_model_gcs_path, clip_index=clip_index)`. |

### 2.3 `platodoom/channels.py` (Core Schema, Validation & Storage Spine — Tier 1)

#### Subsystem A: Appearance-Neutral Prompt Assembly & Prohibited Anatomy Validator
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` | **Add** | `Tuple[Tuple[str, re.Pattern[str]], ...]` — compiled case-insensitive word-bounded regexes for all 17 prohibited FS-046 §2.1 / §7.1 #1 terms: `the person`, `man`, `woman`, `hairstyle`, `hair`, `skin rendering`, `skin`, `clothing`, `outfit`, `wardrobe`, `arms`, `hands`, `index finger`, `fingers`, `eyebrows`, `brows`, `sneakers`. Verified zero false positives against `"handheld"`, `"armor"`, `"human"`, `"manager"`, `"manner"`, `"chair"`, `"browse"`, `"claymation"`, `"camera"`. |
| `find_fabricated_anatomy_terms` | **Add** | `find_fabricated_anatomy_terms(prompt_or_sections: Union[str, Mapping[str, str]], *, allowed_source_text: str = "", sections_to_check: Sequence[str] = ("subject_definitions", "retention_analysis", "summary", "detailed_description", "overall_soundscape")) -> List[Dict[str, str]]`.<br>- Strips `<d>...</d>` spoken dialogue spans via `_DIALOGUE_BLOCK_RE.sub(" ", sec_text)` BEFORE scanning.<br>- Exempts any term whose pattern matches `allowed_source_text` (operator's authored `situation`/`premise`/`raw_prompt`/`instruction`).<br>- Returns `[{"section": sec_name, "term": canonical_term, "matched": m.group(0)}, ...]`. |
| `format_ref2va_prompt` (L4572–5210) | **Modify** | 1. Add optional kwargs `voice_mode: str = "native"` and `dialogue_mode: Optional[str] = None`.<br>2. Replace `"the other person"` fallbacks (L4651, L4657) with `"another character"`.<br>3. Replace all `kind == "person"` default `subject_definitions` templates (L5112, L5161, L5165, L5174) with strictly appearance-neutral templates citing `<Picture k>` pixels with zero `"person"`, `"hair"`, `"hairstyle"`, `"skin"`, `"clothing"`, `"outfit"`, `"wardrobe"`.<br>4. Enforce zero `r34l1sm`: `use_realism = False` whenever `dialogue_locked` OR `voice_mode in ("voice_swap", "precision_override")` OR `has_voices` OR `str(dialogue_mode or "").lower() == "dialogue_allowed"`.<br>5. When `voice_mode == "voice_swap"`, force `voices_list = []` and fail fast with `INVALID_AUDIO_SLOT` if any `<Audio N>` token leaks into any section! |
| `validate_ref2va_prompt` (L5416–6000) | **Modify** | 1. Add optional kwargs `voice_mode: str = "native"`, `enforce_appearance_neutrality: bool = False`, `operator_text: str = ""`.<br>2. Stylized `person` unblocker (L5700): update `if is_stylized and kind != "style":` -> `if is_stylized and kind not in ("style", "person"):` so character references can (and by default must) use `fully_preserved` under stylized channels.<br>3. Talking-clip `r34l1sm` ban (L5893): reject `\br34l1sm\b` with `FORBIDDEN_PROFILE_COMBO` whenever `dialogue_locked` OR `voice_mode in ("voice_swap", "precision_override")` OR `eff_dm == "dialogue_allowed"`.<br>4. Voice-Swap zero-`<Audio>` ban: when `voice_mode == "voice_swap"`, force `voice_count = 0` so any `<Audio N>` raises `INVALID_AUDIO_SLOT`.<br>5. Appearance-neutrality gate: when `enforce_appearance_neutrality=True`, call `find_fabricated_anatomy_terms(sections, allowed_source_text=operator_text)` and raise `FilmsValidationError("FABRICATED_ANATOMY_TERM", ..., status_code=400, details={"clip_index": clip_index, "section": ..., "term": ..., "violations": ...})` on any violation. |

#### Subsystem B: Voice-Swap, Room Acoustics & Single-Speaker Collision Guard (`EC-03`, `EC-05`)
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `VALID_CLIP_VOICE_MODES` | **Add** | `("voice_swap", "precision_override", "legacy_timbre", "native")` |
| `VALID_ROOM_ACOUSTICS_PRESETS` & `ROOM_ACOUSTICS_PRESET_SPECS` | **Add** | `("auto", "subtle_room", "hallway", "outdoor", "dry")` and deterministic acoustic specs (`subtle_room`: `wet_mix=0.10, highpass_hz=100, hf_rolloff_hz=8500, decay_sec=0.35`; `hallway`: `0.15, 110, 7500, 0.85`; `outdoor`: `0.05, 90, 9500, 0.18`; `dry`: `0.0, 80, None, 0.0`). |
| `validate_clip_voice_mode` | **Add** | `validate_clip_voice_mode(raw: Any, *, allow_none: bool = False, default: str = "native") -> Optional[str]`. Strict validation against `VALID_CLIP_VOICE_MODES`; rejects invalid types/values with `FilmsValidationError("INVALID_VOICE_MODE", ..., status_code=400)`. |
| `resolve_clip_voice_mode` | **Add** | `resolve_clip_voice_mode(clip_or_mode, *, visual_references=(), voice_references=(), dialogue_track=None, voice_swap=None) -> str`. Honors explicit `voice_mode` if set; else infers `"precision_override"` (locked `dialogue_track`) -> `"voice_swap"` (`voice_swap` present OR any active speaking character ref has `voice_id`) -> `"legacy_timbre"` (`voice_references` non-empty) -> `"native"` (silent/unswapped, `EC-03`). |
| `validate_clip_voice_swap` | **Add** | `validate_clip_voice_swap(raw_voice_swap, *, visual_references, voice_mode, clip_index=None) -> Optional[Dict[str, Any]]`.<br>- Returns `None` when `voice_mode != "voice_swap"` (rejecting conflicting non-null `raw_voice_swap` if `voice_mode == "precision_override"` with `INVALID_VOICE_MODE`).<br>- Gathers all active speaking voice assignments from `raw_voice_swap` (single object or `speakers`/`voice_ids` list) AND `visual_references` entries where `kind == "person"` and `ref.get("voice_id")` is non-empty and `ref.get("speaking", True) is not False`.<br>- **EC-05 Fail-Fast Single-Speaker Guard:** If `len(distinct_voice_ids) >= 2`, immediately raises `FilmsValidationError("MULTI_SPEAKER_VOICE_SWAP_CONFLICT", ..., status_code=400, details={"clip_index": clip_index, "voice_ids": ..., "recommended_actions": ["split_into_single_speaker_clips", "switch_to_precision_override"]})`.<br>- If `len(distinct_voice_ids) == 0`, immediately raises `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"clip_index": clip_index, "voice_id": None})`.<br>- Resolves canonical `master_ref_gcs_path` via `resolve_voice_master_ref_gcs_path`, validates `subject_slot`/`character_ref` against `compute_visual_slot_layout(visual_references)`, validates optional `pitch_shift_semitones` & `rvc_model_gcs_path`, and returns normalized single-speaker `voice_swap` dict (`speaker_tag="S1"`). |
| `validate_room_acoustics_preset` & `resolve_room_acoustics_preset` | **Add** | `validate_room_acoustics_preset(raw: Any, *, default: str = "auto") -> str` (rejects invalid with `INVALID_ROOM_ACOUSTICS_PRESET`) and `resolve_room_acoustics_preset(raw: Any, *, scene_text: str = "") -> Dict[str, Any]` (`"auto"` -> `"hallway"` on hallway/corridor/gym/warehouse/tunnel/stairwell/lobby/cathedral, `"outdoor"` on street/alley/park/beach/forest/outdoor/outside/rooftop/courtyard/plaza, else `"subtle_room"`). |
| `resolve_effective_clip_dialogue_mode` (L3960) | **Modify** | Add Tier 0b: `voice_mode == "voice_swap"` or `bool(clip.get("voice_swap"))` -> unconditionally returns `"dialogue_allowed"`. |

#### Subsystem C: Zero Regex Surgery & `needs_recompile` State Machine (`EC-11`)
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `compute_clip_compile_fingerprint` | **Add** | `compute_clip_compile_fingerprint(clip: Mapping[str, Any]) -> str`. Deterministic 64-char SHA-256 hex over prompt-driving clip inputs (see §1.2). |
| `mark_clip_needs_recompile` | **Add** | `mark_clip_needs_recompile(clip: Mapping[str, Any], *, reason: str = "clip_inputs_modified") -> Dict[str, Any]`. Returns deep copy with `needs_recompile=True` and `recompile_reason=reason` without touching `clip["prompt"]`. |
| `apply_clip_post_compile_edit` | **Add** | `apply_clip_post_compile_edit(clip: Mapping[str, Any], patch: Mapping[str, Any], *, reason: str = "") -> Dict[str, Any]`. Applies allowed post-compile input edits (`situation`, `dialogue_mode`, `voice_mode`, `voice_swap`, `dialogue_track`, `voice_references`, `references`, `room_acoustics_preset`, `num_frames`, `chain_from_previous`) strictly **without** mutating `clip["prompt"]` (zero regex surgery). Compares new fingerprint against `compiled_input_hash`; if changed (or explicit wording/mode/voice/timing edit), sets `needs_recompile=True` and deterministic `recompile_reason` (e.g., `"voice_mode_changed"`, `"spoken_wording_edited"`, `"dialogue_timing_modified"`, `"voice_binding_changed"`). |
| `evaluate_clip_recompile_status` | **Add** | `evaluate_clip_recompile_status(clip: Mapping[str, Any]) -> Dict[str, Any]`. Returns `{"needs_recompile": bool, "reason": str, "compiled_input_hash": Optional[str], "current_input_hash": str, "hash_drifted": bool}`. True if `clip.get("needs_recompile") is True` OR (`compiled_input_hash` is non-empty and `!= current_input_hash`). |

#### Subsystem D: Precision-Override Speech-Span Export (`EC-09`)
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `compute_dialogue_speech_spans` | **Add** | `compute_dialogue_speech_spans(lines: Sequence[Mapping[str, Any]], *, target_audio_tokens: int, clip_duration_sec: float) -> Dict[str, Any]`. Returns `{"speech_spans": [...], "speech_token_spans": [[s_tok, e_tok], ...], "silent_spans": [...]}` where every `speech_spans` item has `{line_id, start_sec, end_sec, speaker_id, voice_id, character_ref, subject_slot, start_token, end_token}` (`start_token = floor(s * 40)`, `end_token = ceil(e * 40)` clamped to `[0, target_audio_tokens]`). Overlapping/adjacent spans merge cleanly in `speech_token_spans`, and `silent_spans` cover exact complementary intervals in `[0.0, clip_duration_sec]`. |
| `validate_dialogue_track` (L3185–3810) | **Modify** | Accept optional `room_acoustics_preset` (default `"auto"`), `scene_text: str = ""`, and `ambient_bed_enabled` (default `True`). Emit `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input: False`, `room_acoustics_preset`, `room_acoustics_resolved`, and `ambient_bed_enabled: True` on every validated `voice_studio_locked` track. Keep `compute_dialogue_track_hash` tuple **unchanged**. |

#### Subsystem E: Render Profile Default (`turbo_8step` <-> `base_20step` Official Stock Base, `§5.3`, `EC-07`, `EC-08`)
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `DEFAULT_RENDER_PROFILE_ID` (L232) | **Modify** | Change `"realism_30step"` -> `"turbo_8step"`. |
| `RENDER_PROFILE_REGISTRY` (L239–328) | **Modify** | - `"turbo_8step"`: `is_default=True`, `display_label="8-Step Turbo (Default)"`, `short_label="8-Step Turbo"`.<br>- `"base_20step"`: `is_default=False`, `display_label="20-Step Base (Max Detail)"`, `short_label="20-Step Base"`, `quantization="int8_convrot"`, `steps=20`, `sampler="res_multistep"`, `scheduler="simple"` (was `"beta"`), `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`.<br>- `"realism_30step"` & `"base_30step"`: `is_default=False` (retained for backward compatibility). |
| `list_render_profiles` (L6217) | **Modify** | Order Ref2VA profiles: `[turbo_8step, base_20step, base_30step, realism_30step]`. |
| `resolve_effective_render_profile_for_style` (L6513–6605) | **Modify** | Add optional kwargs `has_precision_override: bool = False`, `has_talking_clips: bool = False`.<br>- Preserve `turbo_8step` on BOTH photorealistic and stylized channels.<br>- Remove the old L6600 silent override of sticky `final_base_zero_lora` in photorealistic mode (`EC-07`).<br>- Stylized + explicit `realism_30step` auto-switches to `base_20step` (default `DEFAULT_BASE_STEPS=20`) or `base_30step` when `steps=30`.<br>- Talking clips (`has_talking_clips=True`) with `use_realism_lora=True` auto-route to `base_20step` (`use_realism_lora=False`, `talking_clip_realism_disabled=True`) (§3.2).<br>- Precision Override + `turbo_8step` (`has_precision_override=True`) attaches non-blocking `precision_override_turbo_advisory=True` & `precision_override_advisory_message` without silently switching profile (`EC-08`). |
| `get_channel_preferences` (L6641) & `save_channel_preferences` (L6867) | **Modify** | Add raw-disk-aware helper `_read_raw_user_config_channel(cid, env)` so when `config is None` and `~/.platodoom/config.json` has not explicitly persisted `render_profile` / `base_steps` for `cid` (e.g., fresh `knightcore` workspaces), `get_channel_preferences` defaults cleanly to `DEFAULT_RENDER_PROFILE_ID` (`"turbo_8step"`) and `DEFAULT_BASE_STEPS` (`20`), and `save_channel_preferences` persists those defaults rather than leaking `config.py`'s legacy seed. Explicit on-disk or caller-passed `config` values remain 100% honored. |

#### Subsystem F: Manifest Validation, GCS Voice Hydration & Publish Fail-Fast Gates (`EC-06`, `EC-11`, `EC-13`)
| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `validate_episode_manifest` (L7958–8770) | **Modify** | Add optional kwargs `reject_stale_clips: bool = False`, `enforce_appearance_neutrality: bool = False`.<br>1. Preserve `voice_id` and `speaking` fields on normalized `norm_refs` entries.<br>2. Resolve `clip_voice_mode` via `resolve_clip_voice_mode(...)`, enforce mutual exclusion (`voice_swap` forbids `voice_references` & locked `dialogue_track`; `precision_override` requires locked `dialogue_track` & forbids `voice_references`/`voice_swap`), validate `voice_swap` via `validate_clip_voice_swap(...)` (`EC-05`).<br>3. Resolve `room_acoustics_preset` & `room_acoustics_resolved` per clip and pass into `validate_dialogue_track`.<br>4. Pass `voice_mode=clip_voice_mode`, `enforce_appearance_neutrality=enforce_appearance_neutrality`, `operator_text=...` to `validate_ref2va_prompt(...)`, and enforce talking-clip `r34l1sm` ban on flat prompts too.<br>5. Preserve `needs_recompile`, `recompile_reason`, `compiled_input_hash` on `clip_out`; when `reject_stale_clips=True`, check `evaluate_clip_recompile_status(clip_out)` across all clips and fail fast with `FilmsValidationError("CLIP_NEEDS_RECOMPILE", ..., status_code=400, details={"stale_clip_indices": [...], "reasons": {...}})` (`EC-11`).<br>6. Validate & emit `ref_image_max_edge_px` (`<= 1536`, raising `INVALID_REF_IMAGE_RESOLUTION` if invalid) alongside `ref_image_size`.<br>7. Propagate `quantization` and non-blocking `precision_override_turbo_advisory` / `precision_override_advisory_message` onto `out_ep["render_profile"]` (`EC-08`). |
| `ChannelGCSStore._item_from_gcs_ref_meta` (L11545–11595) | **Modify** | Hydrate `item["pitch_shift_semitones"] = vmeta.get("pitch_shift_semitones")` and `item["rvc_model_gcs_path"] = vmeta.get("rvc_model_gcs_path")` for structured voices. |
| `ChannelGCSStore.validate_episode_assets_on_gcs` (L12317–12432) | **Modify** | 1. For every clip with `voice_mode == "voice_swap"` (or non-null `voice_swap`): invoke `verify_voice_studio_reference_on_gcs(gcs, vs["voice_id"] or vs["master_ref_gcs_path"], rvc_model_gcs_path=vs.get("rvc_model_gcs_path"), clip_index=c_idx)` -> fails fast with `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`).<br>2. For every `precision_override` (`voice_studio_locked`) clip line that carries a structured `voice_id`: verify `refs/voices/<voice_id>/master_ref.wav` via `verify_voice_studio_reference_on_gcs(...)` -> fails fast with `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`), in addition to existing `audio_gcs_path` / assembled WAV checks (`DIALOGUE_AUDIO_MISSING`). |
| `ChannelGCSStore.publish_episode_manifest` (L12434–12520) | **Modify** | Pass `reject_stale_clips=True` on both initial and post-assembly `validate_episode_manifest(...)` calls so stale/edited clips NEVER publish silently (`CLIP_NEEDS_RECOMPILE`, `EC-11`). |

### 2.4 `platodoom/dialogue_assembler.py` (Downstream Producer 2A — Tier 2)

| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `align_sample_count_800` | **Add** | `align_sample_count_800(sample_count: int) -> int`. Pure math: validates positive `int` (not `bool`), returns `((sample_count + 799) // 800) * 800`. |
| `align_wav_32k_to_800_samples` | **Add** | `align_wav_32k_to_800_samples(input_wav_path: Union[Path, str], output_wav_path: Union[Path, str]) -> Dict[str, Any]`.<br>- Pure-stdlib RIFF PCM WAV parser/writer (zero third-party DSP packages).<br>- Probes via `probe_audio_file_exact`; fails fast with `INVALID_AUDIO_ALIGNMENT_INPUT` (HTTP 400) if not RIFF PCM (`audio_format == 1`), `sample_rate != 32000`, or `bits_per_sample not in (16, 24, 32)`.<br>- Computes `out_samples = align_sample_count_800(in_samples)`, zero-pads strictly at the **tail** (zero leading samples dropped -> `crop_input=False`), writes canonical RIFF WAV atomically (supporting in-place paths via temp file + `os.replace`), re-probes via `probe_audio_file_exact` verifying `out_samples % 800 == 0`.<br>- Returns `{ok, input_sample_count, output_sample_count, padded_samples, sample_rate, channels, bits_per_sample, audio_tokens, crop_input: False, output_path}`. |
| `mix_dialogue_wavs_local` (L553–705) | **Modify** | Add `"crop_input": False` and `"guide_audio_tokens": guide_samples // DIALOGUE_GUIDE_SAMPLES_PER_TOKEN` to returned stats dict (existing 2-pass FFmpeg + RIFF exact verification already enforces `guide_samples == T_aud * 800` and `sample_count % 800 == 0`). |
| `assemble_clip_dialogue_track` (L830–1217) | **Modify** | Accept optional `room_acoustics_preset: str = "auto"` and `scene_text: str = ""` kwargs; pass into `validate_dialogue_track(...)`. On upload (`guide_custom_meta`), persist `"audio_vae_crop_input": "false"`, compact JSON `"speech_spans"` (`[{start_sec, end_sec, speaker_id, voice_id}, ...]`), compact JSON `"speech_token_spans"`, and `"room_acoustics_preset"`. Ensure both cache-hit and fresh-mix returned `dialogue_track` dicts carry `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input=False`, `room_acoustics_preset`, `room_acoustics_resolved`, and `ambient_bed_enabled=True`. |
| `ensure_episode_dialogue_tracks_assembled` (L1220–1274) | **Modify** | Pass `room_acoustics_preset=clip.get("room_acoustics_preset") or dt.get("room_acoustics_preset") or "auto"` and `scene_text=clip.get("situation") or clip.get("prompt") or ""` into `assemble_clip_dialogue_track(...)`, and preserve `clip["voice_mode"] = "precision_override"` cleanly. |

### 2.5 `platodoom/episode_compiler.py` (Downstream Producer 2B — Tier 2)

| Symbol | Action | Exact Signature & Contract |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L136–194) | **Modify** | 1. Add prominent **STRICT APPEARANCE-NEUTRALITY RULE** forbidding invented species, gender, human anatomy, hair, skin, facial features, or clothing (`the person`, `man`, `woman`, `hairstyle`, `hair`, `skin`, `skin rendering`, `clothing`, `outfit`, `wardrobe`, `arms`, `hands`, `index finger`, `fingers`, `eyebrows`, `brows`, `sneakers`) unless explicitly authored by the operator, and forbidding anatomical expansion of verbs like `"gesturing"` into human-only hands/fingers.<br>2. Scrub L151 (`hairstyle, build, and outfit color cues... skin texture`), L162 (`(e.g. outfit...)`), L186 (`character type/age/gender`, `casual young male voice`), L190 (`while his lips remain completely closed` -> `while on-screen characters' lips remain closed`). |
| `_format_ref_slot_for_llm` (L1288–1378) | **Modify** | Replace `: person` labels (L1366–1375) with `: character/subject [APPEARANCE-NEUTRAL — rely 100% on <Picture {slot}> pixels; NEVER assume human species, gender, hair, skin, hands, fingers, eyebrows, or clothing]`. |
| `_build_dialogue_instructions` (L1850–1968) | **Modify** | Add optional kwargs `voice_mode: str = "native"`, `voice_swap: Optional[Mapping[str, Any]] = None`.<br>- **New Branch 0.5 (Voice Swap Default — `voice_mode == "voice_swap"`):** Emits explicit Voice-Swap instructions: **0 `<Audio N>` references**, **0 artificial timestamps** (MiniMax-H3 owns natural acting onset & lip-sync), **0 `r34l1sm` trigger token**, verbatim `<d>[Language] ...</d>` attributed cleanly to `<Subject N> (S1)` (with appearance-neutral vocal delivery guidance — zero gender/age assumptions), and natural mouth-closure cue after speech.<br>- **Branch 2 (`dialogue_allowed` native):** Replace `"gruff adult male voice"` and `"age/gender"` (L1959) with appearance-neutral delivery example (`"clear, expressive voice with a natural conversational pace"`). |
| `_adapt_scenario_for_attached_refs` (L1978–2025) | **Modify** | Replace `"the other person"` fallbacks (L2001, L2006, L2010) with `"another character"`. |
| `_normalize_single_clip_visual_references` (L5220–5355) | **Modify** | Preserve optional `voice_id` (stripped non-empty string) and `speaking` (bool) fields on normalized `person` ref entries so character-chip Voice Studio links survive compilation intact. |
| `_build_clip_ref2va_prompt` (L3050–3334) | **Modify** | Add optional kwargs `voice_mode: str = "native"`, `voice_swap: Optional[Mapping[str, Any]] = None`, `operator_text: str = ""`, `enforce_appearance_neutrality: bool = True`.<br>- Force `use_realism = False` whenever `dialogue_locked` OR `voice_mode in ("voice_swap", "precision_override")` OR `norm_voices` OR `eff_dialogue_mode == "dialogue_allowed"`.<br>- When `voice_mode == "voice_swap"`, force `norm_voices = []`, `eff_dialogue_mode = "dialogue_allowed"`, `prune_unused_voices = False`.<br>- Pass `voice_mode`, `dialogue_mode=eff_dialogue_mode` to `format_ref2va_prompt(...)`, and pass `voice_mode`, `enforce_appearance_neutrality=enforce_appearance_neutrality`, `operator_text=operator_text` to `validate_ref2va_prompt(...)` in BOTH Case 1 and Case 2. |
| `compile_single_custom_clip` (L5360–5932) | **Modify** | Add optional kwargs `voice_mode: Optional[str] = None`, `voice_swap: Optional[Mapping[str, Any]] = None`, `room_acoustics_preset: str = "auto"`, `ref_image_max_edge_px: Optional[int] = None`.<br>1. Fail-fast pre-LLM validation of `voice_mode`, `voice_swap` (`EC-05` single-speaker guard!), `room_acoustics_preset`, and `ref_image_max_edge_px <= 1536` (`EC-13`).<br>2. Pass `has_precision_override=(eff_voice_mode == "precision_override")` and `has_talking_clips=(eff_dialogue == "dialogue_allowed")` into `resolve_effective_render_profile_for_style(...)` (`EC-07`, `EC-08`, §3.2).<br>3. Pass `operator_text = " ".join(filter(None, [situation_text, raw_prompt_text]))` into `_build_clip_ref2va_prompt(...)` with `enforce_appearance_neutrality=True`.<br>4. Stamp `voice_mode`, `voice_swap` (when active), `room_acoustics_preset`, `room_acoustics_resolved`, `needs_recompile=False`, `recompile_reason=""`, and `compiled_input_hash=compute_clip_compile_fingerprint(clip_dict)` on `clip_dict`, and emit `"ref_image_max_edge_px": eff_max_edge` on return dict (both verbatim and LLM paths). |
| `_validate_and_hydrate_compiled_clips` (L3338–3745), `compile_episode_prompts` (L4150+), `compile_verbatim_episode` (L3755+) | **Modify** | Accept optional `clip_voice_modes`, `clip_voice_swaps`, `clip_room_acoustics_presets`, `ref_image_max_edge_px` (from request or per-clip dicts); run pre-LLM `validate_clip_voice_swap` (`EC-05`), pass `operator_text` (premise + seed text + situation) with `enforce_appearance_neutrality=True` into `_build_clip_ref2va_prompt`, stamp `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, `needs_recompile=False`, `recompile_reason=""`, `compiled_input_hash`, and `ref_image_max_edge_px` on manifest. |
| `reroll_single_clip` (L4410–4650) | **Modify** | 1. Relax outgoing target clip validation when `raw_target_clip.get("needs_recompile")` is True OR `evaluate_clip_recompile_status(raw_target_clip)["needs_recompile"]` is True (while strictly validating all sibling clips) so re-compiling a dirty clip ALWAYS succeeds cleanly (`EC-11`).<br>2. Accept optional `voice_mode`, `voice_swap`, `room_acoustics_preset` overrides in `request`, pass `operator_text` (instruction + situation + premise) with `enforce_appearance_neutrality=True`, and re-stamp `needs_recompile=False`, `recompile_reason=""`, and fresh `compiled_input_hash` on the regenerated clip. |
| `reindex_custom_clips` (L5142–5218) | **Modify** | Preserve `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, `needs_recompile`, `recompile_reason`, and `compiled_input_hash` cleanly across clip delete/reorder; when an unchained clip at pos #1 invalidates its `dialogue_track` timeline grid, also update `speech_spans` / `speech_token_spans` / `silent_spans` and mark `needs_recompile=True` if the clip's prompt-driving timeline changed. |

---

## 3. Dependency Graph & Execution DAG

### 3.1 Static Module Dependency Graph (Strictly Acyclic, Zero Circular Imports)

```mermaid
flowchart LR
    VS["platodoom/visual_styles.py\n(Pure Stdlib, < 2 ms)\nNo internal imports"]
    GCS["platodoom/gcs_storage.py\n(Existing, Untouched)"]
    CFG["platodoom/config.py\n(Existing, Untouched)"]
    VSt["platodoom/voice_studio.py\n(Pure Stdlib + gcs_storage)\n<= 500 ms, <= 200 MiB RSS"]
    CH["platodoom/channels.py\n(Core Domain & Validation Spine)"]
    DA["platodoom/dialogue_assembler.py\n(Pure Stdlib + FFmpeg)"]
    EC["platodoom/episode_compiler.py\n(LLM / Verbatim Compilers)"]
    P2["[Deferred Part 2]\nplatodoom/films.py"]
    P3["[Deferred Part 3]\nplatodoom/films_colab.py"]
    WEB["[Untouched]\nplatodoom/gemini_compiler.py"]

    VS --> CH
    CFG --> CH
    GCS --> CH
    GCS --> VSt
    VSt -->|"lazy/direct import:\nresolve_voice_master_ref_gcs_path\nverify_voice_studio_reference_on_gcs"| CH
    VS --> EC
    CH --> DA
    GCS --> DA
    CH --> EC
    DA -.->|"lazy import inside\npublish_episode_manifest"| CH
    CH --> P2
    EC --> P2
    DA --> P2
    VSt --> P2
    CH --> P3
    DA --> P3
    CH --> WEB
    EC --> WEB
```

> [!NOTE]
> **Import-Cycle Prevention:** `platodoom/voice_studio.py` already imports `FilmsError`/`FilmsValidationError` lazily or cleanly from `platodoom.channels` / `platodoom.films`. Inside `platodoom/channels.py`, import `resolve_voice_master_ref_gcs_path` and `verify_voice_studio_reference_on_gcs` lazily inside `validate_clip_voice_swap` and `ChannelGCSStore.validate_episode_assets_on_gcs` (matching how `channels.py` already lazily imports `platodoom.dialogue_assembler` at L12473 and `platodoom.character_swap` at L6220) to guarantee **zero** circular-import hazards and **zero** cold-start overhead on `channels.py`!

### 3.2 Stage 3 Implementation Execution DAG (Sequential vs. Parallel Phases)

Even though Stage 3 runs under a single owner (`architecture-implementer`) to eliminate worktree merge collisions, the implementation DAG explicitly separates independent parallelizable leaf work from strictly sequential dependent tiers:

```mermaid
flowchart TD
    T0Start(["Start Stage 3\n(architecture-implementer)"])

    subgraph Tier0["Tier 0 — Parallel Independent Leaf Modules (No Mutual Dependencies)"]
        direction LR
        W0A["Task 0A: platodoom/visual_styles.py\n- DEFAULT_BASE_STEPS = 20\n- REF_IMAGE_MAX_EDGE_PX = 1536\n- compute_capped_ref_dimensions & validate_ref_image_max_edge_px\n- Neutral build_default_retention_explanation\n- person default fully_preserved & ref_image_size='max'"]
        W0B["Task 0B: platodoom/voice_studio.py\n- validate_voice_meta (+pitch_shift_semitones, +rvc_model_gcs_path)\n- resolve_voice_master_ref_gcs_path\n- verify_voice_studio_reference_on_gcs (EC-06)\n- VoiceStudioGCSStore kwargs & verify_voice_reference"]
    end

    subgraph Tier1["Tier 1 — Sequential Core Schema & Publish Spine (Requires Tier 0)"]
        W1["Task 1: platodoom/channels.py\n1. PROHIBITED_FABRICATED_ANATOMY_PATTERNS + find_fabricated_anatomy_terms\n2. Appearance-neutral format_ref2va_prompt & validate_ref2va_prompt\n3. voice_mode / voice_swap / MULTI_SPEAKER_VOICE_SWAP_CONFLICT (EC-05)\n4. ROOM_ACOUSTICS_PRESETS + resolve_room_acoustics_preset\n5. Talking-clip r34l1sm ban\n6. compute_clip_compile_fingerprint / apply_clip_post_compile_edit / CLIP_NEEDS_RECOMPILE (EC-11)\n7. compute_dialogue_speech_spans (EC-09)\n8. DEFAULT_RENDER_PROFILE_ID='turbo_8step', base_20step 'simple'+'int8_convrot', raw-disk prefs\n9. ChannelGCSStore voice hydration + EC-06 & EC-11 publish gates"]
    end

    subgraph Tier2["Tier 2 — Parallel Downstream Producers (Require Tier 1, Independent of Each Other)"]
        direction LR
        W2A["Task 2A: platodoom/dialogue_assembler.py\n- align_sample_count_800\n- align_wav_32k_to_800_samples (pure-stdlib RIFF, EC-10)\n- speech_spans + audio_vae_crop_input='false' in GCS metadata & track\n- room_acoustics_preset passthrough in ensure_episode_dialogue_tracks_assembled"]
        W2B["Task 2B: platodoom/episode_compiler.py\n- Appearance-neutral MINIMAX_H3_REF2VA_SYSTEM_PROMPT & _format_ref_slot_for_llm\n- Voice-Swap zero-<Audio>/zero-timestamp/zero-r34l1sm _build_dialogue_instructions\n- _build_clip_ref2va_prompt neutrality enforcement\n- Stamp needs_recompile=False, compiled_input_hash, ref_image_max_edge_px=1536\n- reroll_single_clip dirty-clip relaxation & reindex_custom_clips updates"]
    end

    subgraph Tier3["Tier 3 — Sequential Test Reconciliation & Verification Gate (Requires Tier 2)"]
        W3A["Task 3A: Reconcile Legacy Pre-FS-046 Assertions\n- tests/test_fs028_visual_styles_and_zero_lora.py\n- tests/test_fs030_visual_retention_controls.py\n- tests/test_fs043_part2_dialogue_timeline_and_compiler.py"]
        W3B["Task 3B: Write & Execute FS-046 Part 1 Suite\n- tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py"]
        W3C["Task 3C: Live Verification Gate\n- pytest across FS-046 Part 1 + FS-028 + FS-030 + FS-031 + FS-041 + FS-043 Part 2 + batch_storage\n- Cold-import timing & RSS probes + 183-entry bundle check\n- Zero forbidden files touched (git status/diff audit)"]
    end

    T0Start --> W0A & W0B
    W0A & W0B --> W1
    W1 --> W2A & W2B
    W2A & W2B --> W3A --> W3B --> W3C
```

### 3.3 Runtime Execution DAG (Pre-LLM Fail-Fast, Assembly & Publish)

| Runtime Stage | Execution Mode | Steps & Fail-Fast Boundary |
|---|---|---|
| **Stage R1: Pre-Compile Validation** | **Sequential (in-memory, `< 5 ms`, 0 LLM / 0 GCS calls)** | 1. Frame/chain grid & ref caps (`1..9` visual, `0..3` legacy voice).<br>2. Resolve `voice_mode` -> `validate_clip_voice_swap` (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `EC-05`) OR `validate_dialogue_track` (`DIALOGUE_EXCEEDS_CLIP_WINDOW`).<br>3. Resolve `visual_style`, `render_profile` (`EC-07`/`EC-08`), `ref_image_size` (`"max"`), `ref_image_max_edge_px <= 1536` (`EC-13`), `room_acoustics_preset`. |
| **Stage R2: Prompt Compilation & Neutrality Verification** | **Sequential (1 LLM call or `< 200 ms` Verbatim)** | 1. Construct appearance-neutral prompt inputs (zero human-anatomy priors; Voice-Swap branch with zero `<Audio>` and zero timestamps).<br>2. Assemble 6-section prompt via `format_ref2va_prompt` (zero `r34l1sm` on talking clips).<br>3. Validate via `validate_ref2va_prompt(..., enforce_appearance_neutrality=True, operator_text=...)` -> fails fast on `FABRICATED_ANATOMY_TERM`.<br>4. Stamp `needs_recompile=False`, `recompile_reason=""`, `compiled_input_hash`. |
| **Stage R3: Post-Compile Edit Loop** | **Sequential (in-memory, `< 1 ms`, 0 regex surgery)** | `apply_clip_post_compile_edit()` mutates structured inputs without touching `prompt` -> flips `needs_recompile=True` on fingerprint drift -> requires `reroll_single_clip()` or `compile_single_custom_clip()` to return to clean state (`EC-11`). |
| **Stage R4: Pre-Publish Assembly & Asset Verification** | **Sequential Gate -> Per-Clip Independent Work** | 1. `validate_episode_manifest(..., reject_stale_clips=True)` -> fails fast with `CLIP_NEEDS_RECOMPILE` if any clip is stale (`EC-11`).<br>2. For Precision-Override clips only: `ensure_episode_dialogue_tracks_assembled` checks 6-invariant GCS cache -> on miss runs 2-pass FFmpeg (`T_aud * 800`, `crop_input=False`) + RIFF verification + uploads WAVs with `speech_spans` metadata (`EC-09`, `EC-10`). Voice-Swap & silent clips take `0 s` here (`EC-03`).<br>3. `validate_episode_assets_on_gcs` verifies deduplicated GCS object paths via `head_object` + calls `verify_voice_studio_reference_on_gcs` for every Voice-Swap & Precision-Override Voice Studio reference -> fails fast with `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`).<br>4. Atomic `gcs.put_json(".../episode.json", normalized)`. |

---

## 4. Exhaustive Part 1 Edge-Case & Compatibility Matrix

### 4.1 Part 1 Edge-Case Verification Mapping (`functional_specification_046.md` §6.2)

| Code | Scenario | Owning Module(s) & Function(s) | Deterministic `{correct required outputs}` |
|---|---|---|---|
| **EC-01** | Non-human character (e.g., tuxedo cat `tiniman_ortho.jpeg`) in `People` on stylized channel (`low_poly_ps2` / `claymation`) | `visual_styles.py` (`resolve_effective_clip_provenance`, `build_default_retention_explanation`, `resolve_ref_image_size`), `channels.py` (`format_ref2va_prompt`, `find_fabricated_anatomy_terms`), `episode_compiler.py` | 0 fabricated anatomy terms (`find_fabricated_anatomy_terms == []`); character defaults to `fully_preserved`; `ref_image_size == "max"`; `ref_image_max_edge_px == 1536`. |
| **EC-02** | Operator manually switches character on stylized channel to `partially_preserved` | `visual_styles.py` (`resolve_effective_visual_retention`), `channels.py` (`format_ref2va_prompt`, `validate_ref2va_prompt`) | `locked_marker == "partially_preserved"`, `is_manual_override == True`, 0 fabricated human anatomy terms in `subject_definitions` or `retention_analysis`. |
| **EC-03** | Silent clip or clip with no swapped character voice | `channels.py` (`resolve_clip_voice_mode`), `episode_compiler.py` | `voice_mode == "native"`, `voice_swap is None`, `voice_references == []`; publish requires 0 Voice Studio WAV lookups. |
| **EC-05** | 2+ distinct speaking characters with different Voice Studio voices in one clip under `voice_mode == "voice_swap"` | `channels.py` (`validate_clip_voice_swap`), `episode_compiler.py` (`compile_single_custom_clip`, `_validate_and_hydrate_compiled_clips`) | Fails fast pre-LLM & pre-publish with HTTP 400 `MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `details.voice_ids` listing both voices and `details.recommended_actions == ["split_into_single_speaker_clips", "switch_to_precision_override"]`. |
| **EC-06** | Voice-Swap or Precision-Override clip references a Voice Studio voice whose `master_ref.wav` (or `rvc_model_gcs_path`) is missing/empty in `{GCS Single Source of Truth}` | `voice_studio.py` (`verify_voice_studio_reference_on_gcs`), `channels.py` (`ChannelGCSStore.validate_episode_assets_on_gcs`) | Fails fast before writing `episode.json` with HTTP 400 `MISSING_VOICE_STUDIO_REFERENCE`, exact `voice_id` & `object_path` in `details`; zero silent fallback. |
| **EC-07** | Voice-Swap clip compiled under `turbo_8step` (default) vs `base_20step` | `channels.py` (`resolve_effective_render_profile_for_style`, `format_ref2va_prompt`, `validate_ref2va_prompt`), `episode_compiler.py` | Both compile clean zero-`<Audio>` `<d>[Language] ...</d>` with 0 `r34l1sm`; neither silently switches the operator's chosen profile; `base_20step` exposes `quantization == "int8_convrot"`, `steps == 20`, `sampler == "res_multistep"`, `scheduler == "simple"`, `shift_video == 12.0`, `shift_audio == 3.0`. |
| **EC-08** | Precision Override active on episode using `turbo_8step` | `channels.py` (`resolve_effective_render_profile_for_style`, `validate_episode_manifest`) | Keeps `profile_id == "turbo_8step"` (non-blocking) AND sets `render_profile["precision_override_turbo_advisory"] = True` with actionable `precision_override_advisory_message` recommending `base_20step`. |
| **EC-09** | Precision Override clip with leading/trailing silence (e.g., `0.0–2.5s` run-up, `2.5–7.9s` speech on `243f`/`10.125s` clip) | `channels.py` (`compute_dialogue_speech_spans`, `validate_dialogue_track`), `dialogue_assembler.py` | `speech_spans == [{start_sec: 2.5, end_sec: 7.9, speaker_id: "S1", voice_id: ..., start_token: 100, end_token: 316, ...}]`; `speech_token_spans == [[100, 316]]`; `silent_spans` covers `[0.0, 2.5]` (`[0, 100]`) and `[7.9, 10.125]` (`[316, 405]`); `ambient_bed_enabled == True`; `room_acoustics_resolved` populated. |
| **EC-10** | Precision Override input/assembled `32 kHz` WAV not a multiple of `800` samples | `dialogue_assembler.py` (`align_sample_count_800`, `align_wav_32k_to_800_samples`, `mix_dialogue_wavs_local`) | Deterministically tail-padded to exact `800`-sample multiple (`out_samples % 800 == 0`), `crop_input == False`, 0 leading samples dropped, verified via RIFF header probe. |
| **EC-11** | Operator edits spoken wording, linked voice, `voice_mode`, or Precision-Override timing after compiling | `channels.py` (`apply_clip_post_compile_edit`, `evaluate_clip_recompile_status`, `publish_episode_manifest`), `episode_compiler.py` (`reroll_single_clip`) | Zero regex mutation of `clip["prompt"]`; `needs_recompile` flips `True`; `publish_episode_manifest` fails fast with HTTP 400 `CLIP_NEEDS_RECOMPILE`; `reroll_single_clip` cleanly regenerates prompt and resets `needs_recompile=False` with fresh `compiled_input_hash`. |
| **EC-13** | Oversized character ref (e.g., `4096×4096` or `3000×2000`) or smaller ref (`512×768`) | `visual_styles.py` (`compute_capped_ref_dimensions`, `validate_ref_image_max_edge_px`), `channels.py` | `(4096, 4096) -> (1536, 1536)`, `(3000, 2000) -> (1536, 1024)`, `(512, 768) -> (512, 768)` (never upscales); `ref_image_max_edge_px > 1536` fails fast with `INVALID_REF_IMAGE_RESOLUTION`. |
| **EC-16** | Optional per-voice register calibration / trained RVC model metadata | `voice_studio.py` (`validate_voice_meta`, `VoiceStudioGCSStore`), `channels.py` (`_item_from_gcs_ref_meta`) | `pitch_shift_semitones` validated in `[-12.0, +12.0]` and `rvc_model_gcs_path` validated under `refs/voices/<voice_id>/` or `voice_studio/` (`.pth`/`.zip`), persisted via OCC CAS and hydrated in `list_reference_files(include_voices=True)`. |

### 4.2 Backward-Compatibility Guarantees for Untouched Callers
- **`platodoom/films.py` (Deferred Part 2):** Every new parameter on `compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`, `validate_episode_manifest`, `assemble_clip_dialogue_track`, and `VoiceStudioGCSStore.*` is optional with safe defaults; existing Studio routes keep importing and running cleanly until Part 2 updates the UI/routes.
- **`platodoom/gemini_compiler.py` (`{Public TikTok-Style Website}`):** Continues passing explicit `render_profile` and `<= 15s` bounds unchanged (§5.3 #3).
- **`platodoom/films_colab.py` & `notebooks/*.ipynb` (Deferred Part 3):** Additive fields (`ref_image_max_edge_px`, `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, `dialogue_track.speech_spans`, `dialogue_track.audio_vae_crop_input`, `render_profile.quantization`) are cleanly serialized onto `episode.json` and GCS WAV custom metadata for Part 3 notebooks to consume directly.
- **`platodoom/batch_queue.py` & `platodoom/web_api.py` (Deferred):** `realism_30step` and `base_30step` remain registered in `RENDER_PROFILE_REGISTRY` so legacy queued episodes continue validating cleanly.

---

## 5. Verification Plan & Legacy Test Reconciliation Map

### 5.1 New Mandatory Test Suite: `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`
Must verify all 6 required Part 1 contract groups with zero mocks masking live logic (using real pure-stdlib validators, real local FFmpeg for WAV assembly/alignment, and in-memory fake GCS HTTP stores):
1. **Group 1 — Appearance-Neutral Compilation & Prohibited Anatomy Validator (`§2.1`, `EC-01`, `EC-02`, `§7.1 #1`):**
   - Verbatim and LLM-backed (`compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`) compilation across `People` (`tiniman_ortho.jpeg`), `Assets`, and `Sets` on BOTH photorealistic and stylized (`low_poly_ps2`, `claymation`) channels yields `0` unrequested prohibited anatomy terms.
   - `find_fabricated_anatomy_terms` + `validate_ref2va_prompt(..., enforce_appearance_neutrality=True)` fails fast with `FABRICATED_ANATOMY_TERM` when LLM output fabricates *"the person"*, *"hairstyle"*, *"skin"*, *"outfit"*, *"wardrobe"*, *"arms"*, *"hands"*, *"index finger"*, *"fingers"*, *"eyebrows"*, *"brows"*, or *"sneakers"*.
   - Exempts terms explicitly written by the operator in `situation`/`premise`, ignores prohibited words spoken *inside* `<d>[English] ...</d>`, and produces zero false positives on `"handheld"`, `"armor"`, `"human"`, `"manager"`, `"chair"`, `"browse"`.
2. **Group 2 — Default `fully_preserved` Character Locks & `<= 1536 px` Reference Sizing (`§2.2`, `F-07`, `EC-01`, `EC-02`, `EC-13`):**
   - Raw character references (`kind="person"`) default to `fully_preserved` on BOTH photorealistic AND stylized channels with zero `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` warning.
   - Manual per-character override to `partially_preserved`, `attribute_transfer`, and `weak_reference` is honored cleanly (`EC-02`), while `style` stays `attribute_transfer`, `set` stays `partially_preserved`, and pinned keyframes stay `fully_preserved`.
   - `resolve_ref_image_size` defaults character-bearing clips/episodes to `"max"` (respecting explicit `"match"` override); `compute_capped_ref_dimensions` caps `(4096, 4096) -> (1536, 1536)` and `(3000, 2000) -> (1536, 1024)` while leaving `(512, 768)` un-upscaled (`EC-13`); `ref_image_max_edge_px > 1536` or `<= 0` fails fast with `INVALID_REF_IMAGE_RESOLUTION`.
3. **Group 3 — Voice-Swap Default, Single-Speaker Guard, Room Acoustics & `MISSING_VOICE_STUDIO_REFERENCE` (`§3.1`, `§3.2`, `EC-03`, `EC-05`, `EC-06`, `EC-16`):**
   - Linking a Voice Studio voice (`voice_id="dev_homo"`) to a character chip defaults `voice_mode == "voice_swap"`, compiles verbatim `<d>[Language] ...</d>` attributed to `<Subject 1> (S1)` with **0 `<Audio>` refs**, **0 artificial timestamp constraints**, and **0 `r34l1sm`** (even if `realism_30step` was requested).
   - Silent / non-swapped clips default to `voice_mode == "native"` and `voice_swap is None` (`EC-03`).
   - Assigning 2 distinct speaking voices in `voice_mode == "voice_swap"` fails fast pre-LLM and on manifest validation with `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (`EC-05`).
   - Publishing a Voice-Swap OR Precision-Override clip referencing a missing/empty `master_ref.wav` (or missing `rvc_model_gcs_path`) fails fast with `MISSING_VOICE_STUDIO_REFERENCE` before writing `episode.json` (`EC-06`).
   - `room_acoustics_preset` (`auto` -> `subtle_room` / `hallway` / `outdoor`, explicit `dry`, invalid rejected with `INVALID_ROOM_ACOUSTICS_PRESET`).
   - `voice_meta.json` accepts/persists/hydrates `pitch_shift_semitones` (`[-12, +12]`) and `rvc_model_gcs_path` (`.pth`/`.zip` scoped cleanly), rejecting out-of-range/traversal values (`EC-16`).
4. **Group 4 — Zero Regex Prompt Surgery & `needs_recompile` State Machine (`§5.2`, `EC-11`, `§7.1 #2`):**
   - `apply_clip_post_compile_edit` updates spoken wording, `voice_mode`, linked `voice_id`, or Precision-Override timing WITHOUT mutating `clip["prompt"]`, flipping `needs_recompile=True`.
   - Silent direct dict mutation after compile is ALSO caught via `compiled_input_hash` drift.
   - `publish_episode_manifest` fails fast with `CLIP_NEEDS_RECOMPILE` (zero GCS writes) until `reroll_single_clip` or `compile_single_custom_clip` cleanly regenerates the prompt and resets `needs_recompile=False` with updated `compiled_input_hash`.
5. **Group 5 — Exact 800-Sample 32 kHz Alignment & Speech-Span Export (`§4`, `EC-09`, `EC-10`):**
   - `align_wav_32k_to_800_samples` tail-pads non-multiple 32 kHz PCM WAVs (e.g. `1601`, `32400`, `165201` samples) to exact multiples of `800` (`out_samples % 800 == 0`), preserves leading samples byte-for-byte (`crop_input=False`), and leaves exact multiples unchanged.
   - `assemble_clip_dialogue_track` (with real local `ffmpeg`) exports `speech_spans` (`[{start_sec, end_sec, speaker_id, voice_id, start_token, end_token}, ...]`), merged `speech_token_spans`, complementary `silent_spans`, `audio_vae_crop_input=False`, and `room_acoustics_resolved` both on `dialogue_track` and in GCS `guide_32k.wav` custom metadata (`EC-09` `[2.5, 7.9]` -> token span `[100, 316]` + silent spans `[0, 100]` & `[316, 405]`).
6. **Group 6 — Render-Profile Defaults (`turbo_8step` <-> `base_20step`), Cold-Import & Bundle Hygiene (`§5.3`, `EC-07`, `EC-08`):**
   - `DEFAULT_RENDER_PROFILE_ID == "turbo_8step"`, `get_channel_preferences("knightcore", env=fresh_env)["render_profile"] == "turbo_8step"`, `base_steps == 20`.
   - `base_20step` resolves to `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `quantization="int8_convrot"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`.
   - `precision_override` + `turbo_8step` preserves `turbo_8step` and emits non-blocking `precision_override_turbo_advisory=True` (`EC-08`).
   - Subprocess cold-import verification confirms `visual_styles.py` / `dialogue_assembler.py` / `voice_studio.py` import cleanly with zero third-party DSP/ML packages (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`).

### 5.2 Intentional Reconciliation Map for Pre-FS-046 Legacy Test Suites
Only assertions explicitly superseded by FS-046 Part 1 should be updated (never weakening unrelated assertions):

| Legacy Test File | Exact Lines | Superseded Pre-FS-046 Assertion | FS-046 Part 1 Reconciliation |
|---|---|---|---|
| `tests/test_fs028_visual_styles_and_zero_lora.py` | L483–494 | Asserted raw `person` ref under stylized PS2 rejected `fully_preserved` | Change the raw-photo-reject test fixture to a raw `set` or `prop` ref (still defaults to `partially_preserved` and rejects un-overridden `fully_preserved`) AND assert raw `person` now defaults to `fully_preserved`. |
| | L561–571 | Asserted `resolve_effective_render_profile_for_style("realism_30step", visual_style=ps2)` defaulted to `base_30step` (`steps=30`) | Update to `base_20step` (`steps=20`, `scheduler="simple"`, `quantization="int8_convrot"`) since `DEFAULT_BASE_STEPS = 20`, and assert explicit `steps=30` still routes to `base_30step`. |
| | L635–645, L707–711 | Fake LLM stub returned `partially_preserved` for raw `person` under stylized PS2/claymation and asserted `ref_image_size == "match"` | Update stub to emit `fully_preserved` for `person` (unless manually overridden) and assert `ref_image_size == "max"` + `ref_image_max_edge_px == 1536` + `fully_preserved -`. |
| | L832–834 | Fake Gemini stub emitted `"the person"` and `"outfit"` | Update stub strings to appearance-neutral (`"the character"`, `"visual traits"`). |
| | L1004–1016 | Asserted `ps2` person under `claymation` defaulted to `partially_preserved` + `ref_image_size == "match"` | Update to assert `person` defaults to `fully_preserved` + `ref_image_size == "max"` under `claymation`, and verify explicit manual `retention_mode="partially_preserved"` downgrade works cleanly (EC-02). |
| | L1365–1376 | Asserted `[stylized_p1, stylized_p2, raw_set]` returned `"match"` | Character-bearing episodes now default to `"max"` (§2.2); verify `[raw_set]` (zero character refs) still returns `"match"` while character-bearing `[stylized_p1, raw_set]` returns `"max"`. |
| `tests/test_fs030_visual_retention_controls.py` | L193–206 | Asserted raw `person` under stylized PS2 defaulted to `partially_preserved` and manual `fully_preserved` emitted `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` | Update raw `person` default assertion to `fully_preserved` (with `high_conflict_advisory is None`), and verify `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` still fires when manually locking a raw `set`/`prop` to `fully_preserved` under stylization. |
| | L625, L741–766 | L625 stub wrote `"the person"`; L741 `legacy_ep` omitted `render_profile` while including `r34l1sm` | Update L625 stub to `"the character"`, and add `"render_profile": "realism_30step"` to L741 `legacy_ep` (which explicitly tests a legacy photorealistic manifest omitting `retention_mode`). |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | L1193 (`setUp`) | Seeded `aldric_legacy/master_ref.wav` but not `aldric_v1/master_ref.wav` referenced by `dt_clip1` at L1495 | Seed `refs/voices/aldric_v1/master_ref.wav` in `setUp` so EC-06 `MISSING_VOICE_STUDIO_REFERENCE` passes on valid publish tests. |
| | L1528–1533 | Asserted Clip 2 (which carried `<Audio 1>` + `dialogue_mode="dialogue_allowed"`) retained `r34l1sm` | Update assertion to verify `r34l1sm` is suppressed on Clip 2 (talking clip under FS-046 §3.2), while verifying a truly silent (`non_verbal_only`, `0` voices) clip under `realism_30step` still keeps `r34l1sm`. |

**Mandatory Stage 3 Verification Command:**
```bash
pytest -q \
  tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py \
  tests/test_fs028_visual_styles_and_zero_lora.py \
  tests/test_fs030_visual_retention_controls.py \
  tests/test_fs031_per_clip_dialogue_controls.py \
  tests/test_fs041_part1_voice_studio_contracts_and_store.py \
  tests/test_fs043_part2_dialogue_timeline_and_compiler.py \
  tests/test_batch_storage_and_compiler.py
```
All 7 suites MUST pass 100% with zero `{errors}`, zero skipped regressions, and `git diff --name-only` strictly confined to the 5 owned Part 1 backend modules + owned test suites.

