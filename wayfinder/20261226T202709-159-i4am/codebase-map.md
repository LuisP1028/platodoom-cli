# Codebase & Runtime Dataflow Map — FS-038 Part 1 of 3

**Target Specification:** [functional_specification_038.md](../../functional_specification_038.md) — **Part 1 of 3 Scope Override**:
- **In Scope:** Prompt Compiler Slot Integrity (§2.3), Chained-Clip Continuity — compiler/validator/UI (§2.2), Fail-Fast Semantic Validators (§2.3 #4), Honest Physics Advisories & Start-Frame Continuity Authoring & Style Citation Hygiene (§2.4 #1, #2, #4), Clean Draft Assets (§2.3 #3), Edge Cases `EC-01`–`EC-07`, `EC-10`, `EC-12`, and Automated Verification (§5.1).
- **Strictly Deferred (Parts 2 & 3 — DO NOT EDIT in Part 1):** All `notebooks/*.ipynb` files (§2.1, §2.2 Colab graph, §2.4 #3 keyframe pre-crop, §2.5 Colab mastering), `platodoom/watermark.py` (§2.5 local watermarking), and out-of-scope modules (`platodoom/afk/`, `platodoom/rsi/`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `platodoom/image_studio.py`, `platodoom/films_colab.py`, `web/`).

**Authoritative Vocabulary:** Aligned with [LANGUAGE.md](../../LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 In-Scope Module Architecture

| File | Lines | Architectural Role in FS-038 Part 1 |
|---|---:|---|
| `platodoom/episode_compiler.py` | 4,638 | Prompt authoring, slot binding, slot remapping, scenario adaptation, previous-clip continuity block, hydration, and all Ref2VA compilation entrypoints (`compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reindex_custom_clips`). |
| `platodoom/channels.py` | 10,872 | Canonical constants (`CONTINUATION_OVERLAP_FRAMES`, `CHAIN_CONTINUATION_PRESETS`, `SHOT_END_MIN_REMAINING_SEC`), independent `<Picture 1..K>` vs `<Subject 1..S>` slot layout (`compute_visual_slot_layout`), 6-section prompt assembler (`format_ref2va_prompt`), prompt validator (`validate_ref2va_prompt`), shot timecode validator (`validate_detailed_description_shot_timecodes`), manifest validator (`validate_episode_manifest`), channel prefs (`get_channel_preferences` / `save_channel_preferences`), and `ChannelGCSStore.publish_episode_manifest`. |
| `platodoom/visual_styles.py` | 1,177 | Pure-stdlib single source of truth for Visual Style normalization/resolution (`normalize_visual_style_input`, `resolve_visual_style`, `_make_style_spec`), per-clip provenance resolution (`resolve_effective_clip_provenance`), and visual retention + physics advisory resolution (`resolve_effective_visual_retention`, `build_default_retention_explanation`). |
| `platodoom/films.py` | 23,555 | Local Studio HTTP server (`FilmsLocalServer`) + embedded HTML/CSS/JS Studio SPA. Houses HTTP handlers (`POST /clips/compile`, `POST /compile`, `POST /reroll-clip`, `POST /episodes/publish`) and the JS mirrors for visual style (`cleanStyleWsJS`, `getActiveEpisodeVisualStyleJS`), provenance/retention/advisories (`resolveEffectiveClipProvenanceJS`, `resolveEffectiveVisualRetentionJS`, `collectPhysicsAdvisoriesJS`), Custom Clip Builder (`renderCustomClipComposer`, `compileAndAddCustomClip`), Draft Cards & reorder/chain/reroll/publish (`reindexKcDraftClips`, `moveKcDraftClip`, `removeKcDraftClip`, `syncKcDraftAssetsAndMusic`, `renderKcDraft`, `rerollKcClip`, `checkRef2vaTechnicalGuards`, `recompactClipReferencesAndPrompt`). |
| `platodoom/gemini_compiler.py` | 1,441 | Direct Gemini API structured JSON client + `{Public TikTok-Style Website}` submission compiler (`select_website_auto_seed_and_costar`, `compile_website_custom_scene_submission`, `sweep_pending_compile_jobs`) delegating single-clip compilation to `compile_single_custom_clip`. |
| `platodoom/web_api.py` | 2,908 | `{Public TikTok-Style Website}` HTTP server (`WebApiService._normalize_scene_submission_payload`, `submit_custom_scene`, `get_channel_catalog`) delegating validation to `visual_styles` / `channels` and compilation to `compile_website_custom_scene_submission`. |

### 1.2 Active Entry Points Across All 4 Compiler Paths

1. **`{Custom Clip Builder}` Single-Clip Compile (Local Studio):**
   - UI: `compileAndAddCustomClip()` (`platodoom/films.py:10808`) -> `POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:21322`) -> `compile_single_custom_clip()` (`platodoom/episode_compiler.py:4143`) [supports `agy-local`, `qwen3.8-27b`, `gemini`, and `verbatim=True`].
2. **Single-Clip Re-Roll (Local Studio):**
   - UI: `rerollKcClip()` (`platodoom/films.py:15185`) -> `POST /api/channels/<cid>/reroll-clip` (`platodoom/films.py:21742`) -> `reroll_single_clip()` (`platodoom/episode_compiler.py:3508`) [LLM & Verbatim].
3. **Full & Verbatim Episode Compile (Local Studio — Seed Bank Montage / Continuous Narrative):**
   - UI: `compileKcEpisode()` (`platodoom/films.py:15089`) + `buildKcSelectedAssets()` (`platodoom/films.py:14923`) -> `POST /api/channels/<cid>/compile` (`platodoom/films.py:21650`) -> `compile_episode_prompts()` (`platodoom/episode_compiler.py:3237`) / `compile_verbatim_episode()` (`platodoom/episode_compiler.py:2932`).
4. **`{Public TikTok-Style Website}` `+ Create` Custom Scene:**
   - HTTP: `POST /api/submissions/scene` (`platodoom/web_api.py`) -> `WebApiService.submit_custom_scene()` (`platodoom/web_api.py:1857`) -> `_normalize_scene_submission_payload()` (`platodoom/web_api.py:1580`) -> `compile_website_custom_scene_submission()` (`platodoom/gemini_compiler.py:572`) -> optional `select_website_auto_seed_and_costar()` (`platodoom/gemini_compiler.py:415`) -> `compile_single_custom_clip(..., compiler_backend="gemini")` (`platodoom/gemini_compiler.py:787`).
5. **Manifest Publish Gate:**
   - UI: `#kcPublishBtn` (`platodoom/films.py:16066`) -> `syncKcDraftAssetsAndMusic()` -> `POST /api/channels/<cid>/episodes/publish` (`platodoom/films.py:21809`) -> `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:10221`) -> `validate_episode_manifest()` (`platodoom/channels.py:6000`).

### 1.3 Relevant Existing Test Suites (7 Suites, 7,789 Lines Total)

- `tests/test_fs028_visual_styles_and_zero_lora.py` (1,527 lines)
- `tests/test_fs030_visual_retention_controls.py` (802 lines) — **CRITICAL IMPACT (see §4.7)**
- `tests/test_fs031_per_clip_dialogue_controls.py` (1,111 lines)
- `tests/test_fs035_social_full_parity.py` (1,079 lines)
- `tests/test_fs036_long_clips_keyframes_chaining.py` (1,367 lines)
- `tests/test_web_api.py` (967 lines)
- `tests/test_batch_storage_and_compiler.py` (946 lines)

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Path A — `{Custom Clip Builder}` Compile -> Draft State -> Publish (`ERR-02`, `ERR-03`, `ERR-04`, `ERR-07`)

```
renderCustomClipComposer() [films.py:10270]
  ├─ User clicks refs in arbitrary order -> cc.visualRefs[0..K-1] (e.g. [person, person, set, person])
  ├─ Prov toggle ("Keep as-is"/"Restyle") -> vr.provenance_override = "stylized" | "raw_photo" [films.py:10454]
  ├─ Retention select -> vr.retention_mode = "auto" | "fully_preserved" | ... [films.py:10461]
  ├─ Advisory strip -> collectPhysicsAdvisoriesJS(cc.visualRefs, effStyle) -> resolveEffectiveVisualRetentionJS()
  │    [BUG ERR-04]: checks prov.effective_provenance !== "stylized" instead of underlying rawProv!
  └─ compileAndAddCustomClip() [films.py:10808] -> POST /api/channels/<cid>/clips/compile [films.py:21322]
       └─ compile_single_custom_clip() [episode_compiler.py:4143]
            ├─ _normalize_single_clip_visual_references() -> preserves exact 1..K operator order
            ├─ compute_visual_slot_layout(bound_refs) -> independent <Picture 1..K> vs <Subject 1..S>
            ├─ resolve_visual_style() [BUG ERR-07: does NOT strip `[cite: N]`]
            ├─ Seed selection [line 4312]: [BUG ERR-03: mints random seed even when is_chained=True]
            ├─ Camera selection [line 4322]: [BUG ERR-03: draws random camera even when is_chained=True & Auto]
            ├─ Splits bound_refs by category into subjects_only/items_only/sets_only/styles_only [lines 4334-4337]
            ├─ Builds user_prompt:
            │    ├─ _format_previous_clip_continuity_block() [BUG ERR-03: omits prev camera & 00:00.000-00:00.917 overlap & diff-set rule]
            │    ├─ max_cut_sec computed from c_dur instead of window_duration_sec; omits >= 1.42s floor [line 4487]
            │    └─ [BUG ERR-04]: omits start_frame scale/identity continuity & anti-"studio-like space" soundscape rules
            └─ _build_clip_ref2va_prompt(rc, refs=bound_refs, subjects=subjects_only, ..., sets=sets_only) [lines 4371/4579]
                 ├─ [BUG ERR-02]: unconditionally runs _remap_episode_slots_to_clip_slots() when 0 keyframes!
                 │    Constructs episode_slots in forced category order [person->item->set->style],
                 │    computing ep_to_clip={3:4, 4:3} and INVERTING <Subject 3> <-> <Subject 4>!
                 ├─ format_ref2va_prompt() [channels.py:2916]
                 │    ├─ [BUG ERR-02]: lines 3155-3182 auto-append "Set inside <Subject N>." into summary: on LLM runs
                 │    ├─ [BUG ERR-02]: line 3392 omits "person" from "location environment" check & silently replaces bad defs
                 │    └─ [BUG ERR-02]: lines 3366-3385 & 3516-3535 silently overwrite contradictory retention_analysis markers!
                 └─ validate_ref2va_prompt() [channels.py:3622]
                      ├─ [BUG ERR-02]: line 3846 omits "person" from "location environment" check
                      ├─ [BUG ERR-02]: missing guard rejecting <Subject s> (Sx) + <d> on kind in ("set", "style")
                      └─ [BUG ERR-03]: line 3937 calls validate_detailed_description_shot_timecodes() with visible_duration_sec only
```

After returning `compiledClip` to the Studio SPA:
```
kcState.draft.clips.push(compiledClip) [films.py:10942]
  ├─ reindexKcDraftClips() [films.py:10685] -> [BUG ERR-03/EC-07: does NOT sync chained clip seeds to C_start.seed]
  ├─ syncKcDraftAssetsAndMusic() [films.py:10734]
  │    └─ [BUG ERR-02/EC-02]: pushes raw clip ref objects into draft.assets.{subjects,items,sets,styles},
  │         leaking clip-local `picture_slot`/`frame_role`/`keyframe_time_sec` AND duplicating `set_1`/`item_1`/`style_1` IDs!
  └─ #kcPublishBtn -> POST /episodes/publish -> ChannelGCSStore.publish_episode_manifest()
       └─ validate_episode_manifest() [channels.py:6000] -> writes `channels/<cid>/episodes/<ep_id>/episode.json` to GCS
```

### 2.2 Path B — Single-Clip Re-Roll (`ERR-02`, `ERR-03`)

```
rerollKcClip() [films.py:15185] -> POST /api/channels/<cid>/reroll-clip [films.py:21742]
  ├─ [BUG ERR-02]: lines 21772-21783 inject ALL unselected GCS refs/assets/ as `{**a, "selected": False}` when draft.assets.items is empty!
  └─ reroll_single_clip() [episode_compiler.py:3508]
       ├─ Extracts cross-clip union subjects/items/sets/styles from validated_draft["assets"] + request["items"] [lines 3569-3578]
       ├─ [BUG ERR-03]: lines 3726-3732 draw random camera avoiding prev_cam_id even when target_chained=True (and never persist camera_style_id on new_clip!)
       ├─ _build_reroll_compiler_prompt() [episode_compiler.py:1756]
       │    ├─ Displays target clip's prev_refs in exact prev_layout order [lines 1837-1846]
       │    ├─ Calls _adapt_scenario_for_attached_refs(raw_scenario, prev_refs, prev_voices) [line 1896]
       │    │    └─ [BUG ERR-02/EC-02]: lines 1483-1499 map `<Subject N>` ONLY against `person_slots`!
       │    │         On `[p1, p2, set3, p4]`, `<Subject 4>` -> `"the other person"`, `<Subject 3>` -> `<Subject 4>`!
       │    └─ [BUG ERR-03]: line 1916 computes max_cut_sec from vis_dur; _format_previous_clip_continuity_block omits camera/overlap/diff-set rules
       ├─ [BUG ERR-02]: lines 3839-3855 if LLM returns subject_labels/item_ids/set_ids, re-runs _assign_clip_references against cross-clip assets!
       ├─ [BUG ERR-02]: lines 3682 & 3866 pass cross-clip/unselected subjects/items/sets/styles to _build_clip_ref2va_prompt() -> _remap_episode_slots_to_clip_slots()!
       └─ [BUG ERR-03]: lines 3655 & 3889 always mint a fresh random seed even when target_chained=True (and don't resync chained followers if Clip 1 rerolls)!
```

### 2.3 Path C — Full & Verbatim Episode Compile (`ERR-02`, `EC-03`)

```
compileKcEpisode() [films.py:15089]
  ├─ buildKcSelectedAssets() [films.py:14923] -> sends ALL non-excluded GCS items with `selected: true | false`
  └─ POST /api/channels/<cid>/compile [films.py:21650]
       ├─ If body lacks items, lines 21673-21686 inject ALL non-excluded GCS assets with `selected: False`
       └─ compile_episode_prompts() [3237] / compile_verbatim_episode() [2932]
            ├─ compile_episode_prompts builds clip_refs_plan via _preassign_clip_references() [line 3369] (only selected/seed-bound items)
            ├─ compile_verbatim_episode authors prepared_clips using bound_items only [lines 3022-3078]
            ├─ [BUG ERR-02/EC-03]: compile_episode_prompts line 3466 strips `"selected"` from `items` and passes ALL items (including unselected!)
            │    to _validate_and_hydrate_compiled_clips(); compile_verbatim_episode line 3124 ALSO passes ALL items (including unselected!)
            └─ _validate_and_hydrate_compiled_clips() [2615] -> _build_clip_ref2va_prompt() [2784]
                 └─ Runs _remap_episode_slots_to_clip_slots() with ALL unselected items in `episode_slots`,
                      inflating `ep_idx` before `sets` and `styles` and shifting `<Subject N>` tags onto wrong slots!
```

### 2.4 Path D — `{Public TikTok-Style Website}` `+ Create` (`ERR-02`, `ERR-04`, `ERR-07`)

```
POST /api/submissions/scene -> WebApiService.submit_custom_scene() [web_api.py:1857]
  ├─ _normalize_scene_submission_payload() [web_api.py:1580]
  │    ├─ Enforces single-clip (`PUBLIC_CHAINING_NOT_SUPPORTED`)
  │    ├─ Locks kind=="style" to retention_mode="attribute_transfer"; normalizes retention_mode on other refs
  │    ├─ Calls resolve_visual_style() [line 1731] -> benefits directly from `[cite: N]` sanitization
  │    └─ Writes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` & enqueues PENDING_COMPILE
  └─ compile_website_custom_scene_submission() [gemini_compiler.py:572]
       ├─ Pre-validates caps & frame_roles [lines 681-689]
       ├─ Computes style_slots & eff_visual_style [lines 656-698] BEFORE auto-costar insertion!
       ├─ If scenario blank: select_website_auto_seed_and_costar() [line 748 -> 415]
       │    ├─ Inserts co-star right after first person ref (`updated_refs.insert(first_person_idx + 1, costar_ref)` [line 526])
       │    ├─ Can produce non-canonical order (e.g. `[set, person1, costar]`) AND shift any trailing `style` ref slot by +1!
       │    └─ [SUBTLE BUG]: If `[person1, style_ref]` became `[person1, costar, style_ref]`, `eff_visual_style`
       │         computed at line 692 still cites `<Subject 2>` instead of `<Subject 3>` because resolve_visual_style()
       │         at compile_single_custom_clip:4282 returns an already-stylized `style_ref` spec without re-evaluating slots!
       ├─ Delegates to compile_single_custom_clip(..., chain_from_previous=False, compiler_backend="gemini") [line 787]
       │    └─ Previously hit ERR-02 whenever visitor attached `[set, person]` / `[prop, person]` / `[style, person]` with 0 keyframes!
       ├─ Builds raw_manifest["assets"] by deep-copying bound_refs [lines 824-828] -> leaks clip-local picture_slot/frame_role/keyframe_time_sec!
       └─ validate_episode_manifest() [line 891] -> transition_compiled_job_to_queued() -> GCS `{GCS Single Source of Truth}`
```

### 2.5 Storage Schemas Touched by FS-038 Part 1

1. **`episode.json` (`channels/<cid>/episodes/<ep_id>/episode.json` and `platodoomsocial/<date>/<ep_id>/episode.json`):**
   - `visual_style`: `{preset, label, prompt, is_stylized, triggered_by_style_ref, signature}` — `prompt`, `label`, `signature` must be free of `[cite: ...]` tags.
   - `assets`: `{subjects[], items[], sets[], styles[], voices[], music}` — episode-level catalog ONLY; MUST NOT carry clip-local `picture_slot`, `frame_role`, `keyframe_time_sec`, and MUST carry globally unique sequential IDs (`set_1..set_M`, `item_1..item_P`, `style_1..style_Q`).
   - `clips[i]`: `{clip_index, beat_role, shot_scale, camera_motion, camera_style_id, camera_style_label, sfx_notes, duration_sec, num_frames, fps, chain_from_previous, continuation: {overlap_frames, extension_frames, window_frames} | None, seed, prompt, dialogue_mode, situation, spoken_dialogue, spoken_word_count, references[], voice_references[], style_signature}`.
2. **Channel Config & Preferences (`channels/<cid>/channel.json` on GCS & `~/.platodoom/config.json` locally):**
   - `default_visual_style` hydrated through `normalize_visual_style_input()` & `resolve_visual_style()` (`channels.py:4950, 4964`).

---

## 3. Existing Modules & Functions to Reuse

Do **not** create duplicate shadow slot mappers, prompt parsers, or style resolvers. Reuse and extend these canonical functions directly:

### 3.1 `platodoom/channels.py`

| Function / Constant | Line | Signature & Contract |
|---|---:|---|
| Constants | `97-113` | `CANONICAL_CLIP_NUM_FRAMES=(124,243,362)`, `MAX_CHAIN_RUN_FRAMES=1440`, `CONTINUATION_OVERLAP_FRAMES=22`, `CHAIN_CONTINUATION_PRESETS={124:{22,119,141}, 243:{22,238,260}, 362:{22,340,362}}`, `SHOT_END_MIN_REMAINING_SEC=0.5`, `CLIP_FPS=24`. |
| `resolve_clip_continuation` | `816` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation=None) -> Optional[Dict[str, int]]` returning `{overlap_frames, extension_frames, window_frames}` or `None`. |
| `effective_clip_visible_frames` / `effective_clip_visible_duration_sec` | `892` / `910` | Returns visible frames (`119/238/340` chained, `num_frames` unchained) and duration (`4.96/9.92/14.17s` chained, `5.0/10.12/15.08s` unchained). **Note:** For sampled window duration on chained clips, use `window_frames / float(CLIP_FPS)` (`5.88s` / `10.83s` / `15.08s`), NOT `effective_clip_visible_duration_sec`! |
| `compute_visual_slot_layout` | `1106` | `(references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]` returning `{entries, pic_count, subject_count, pic_to_subject, subject_to_pic, keyframe_pic_slots, keyframe_slots_set, style_subject_slots, style_pic_slots}`. Single source of truth for `<Picture 1..K>` vs independent `<Subject 1..S>`. |
| `validate_detailed_description_shot_timecodes` | `1189` | `(detailed_description: str, *, visible_duration_sec: Optional[float] = None, clip_index: Optional[int] = None) -> List[Dict[str, Any]]`. **Extend** with `chain_from_previous`, `overlap_frames` / `window_duration_sec` (or `continuation`). |
| `partition_episode_render_segments` | `1307` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]`. Partitions `single` vs `chain` segments (`[C_start..C_end]`) and enforces `<= 1,440f` chain cap. Ideal reference for chain-segment seed inheritance! |
| `_parse_retention_analysis_line` | `2862` | `(line: str) -> Dict[str, Any]` returning `{has_colon, head_part, tail_part, scope_str, raw_marker, after_marker, has_dash_explanation, explanation}`. |
| `format_ref2va_prompt` | `2916` | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", subject_definitions=None, retention_analysis=None, style_opening="", visual_style=None, chain_from_previous=False, visible_duration_sec=None) -> str`. |
| `validate_ref2va_prompt` | `3622` | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only", visual_style=None, strict_style_sections=False, clip_index=None, chain_from_previous=False, visible_duration_sec=None) -> Dict[str, str]`. |
| `validate_episode_manifest` | `6000` | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]`. |

### 3.2 `platodoom/episode_compiler.py`

| Function | Line | Signature & Contract |
|---|---:|---|
| `_format_ref_slot_for_llm` | `1215` | `(slot: int, r: Mapping[str, Any], *, visual_style=None, subject_slot=None) -> str`. |
| `_format_previous_clip_continuity_block` | `1357` | `(previous_clip: Optional[Mapping[str, Any]], *, prev_clip_index: int) -> str`. |
| `_adapt_scenario_for_attached_refs` | `1472` | `(scenario_text: str, clip_refs: Sequence[Mapping[str, Any]], clip_voices=()) -> str`. |
| `_build_episode_compiler_prompt` | `1561` | Multi-clip episode prompt builder. |
| `_build_reroll_compiler_prompt` | `1756` | Single-clip reroll prompt builder. |
| `_remap_episode_slots_to_clip_slots` | `2179` | `(text: str, *, clip_refs, subjects, items, sets, styles=(), target_tag=None) -> str`. |
| `_build_clip_ref2va_prompt` | `2380` | `(rc, *, refs, voice_refs=(), subjects, items, sets, styles=(), render_profile, dialogue_mode, music_mode, visual_style=None, prune_unused_voices=True, verbatim=False, chain_from_previous=False, visible_duration_sec=None) -> Tuple[str, str, str, int, List[Dict[str, Any]]]`. |
| `_validate_and_hydrate_compiled_clips` | `2615` | Hydrates & validates multi-clip episode compile & verbatim compile results. |
| `compile_verbatim_episode` | `2932` | Zero-LLM verbatim episode builder. |
| `compile_episode_prompts` | `3237` | Multi-clip LLM/Verbatim episode compiler. |
| `reroll_single_clip` | `3508` | Single-clip re-roll preserving sibling clips byte-for-byte. |
| `reindex_custom_clips` | `3959` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]`. Renumbers `clip_index` & enforces chain caps on reorder/delete. |
| `_normalize_single_clip_visual_references` | `4002` | Binds `1..9` refs in exact operator order to `picture_slot = 1..K`. |
| `compile_single_custom_clip` | `4143` | Independent single-clip compiler used by `{Custom Clip Builder}` AND `{Public TikTok-Style Website}` `+ Create`. |

### 3.3 `platodoom/visual_styles.py`

| Function | Line | Signature & Contract |
|---|---:|---|
| `_clean_whitespace` / `_make_style_spec` | `257` / `277` | Canonical whitespace/prompt normalization and signature calculation (`_compute_style_signature`). |
| `normalize_visual_style_input` | `317` | `(raw_style: Any) -> Optional[Dict[str, Any]]`. |
| `resolve_visual_style` | `442` | `(*, episode_style=None, channel_default_style=None, has_style_reference=None, style_ref_slots=()) -> Dict[str, Any]`. |
| `normalize_reference_provenance` | `718` | `(raw_provenance=None, *, already_stylized=None, style_label=None) -> Tuple[str, str]`. |
| `resolve_effective_visual_retention` | `872` | `(ref: Mapping[str, Any], visual_style=None) -> Dict[str, Any]` returning `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, already_in_target_style, high_conflict_advisory, advisory_message}`. |
| `resolve_effective_clip_provenance` | `1037` | `(ref: Mapping[str, Any], visual_style=None) -> Dict[str, Any]` returning `{provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`. |

### 3.4 `platodoom/films.py` (Embedded JS Mirrors & HTTP Handlers)

| Symbol | Line | Purpose |
|---|---:|---|
| `cleanStyleWsJS` / `getActiveEpisodeVisualStyleJS` / `getEpisodeVisualStyleInputJS` | `8952` / `9092` / `8977` | Client-side visual style prompt & signature mirror. |
| `resolveEffectiveClipProvenanceJS` / `resolveEffectiveVisualRetentionJS` / `collectPhysicsAdvisoriesJS` | `9158` / `9226` / `9469` | Client-side provenance, retention & physics advisory mirror. |
| `kcResolveContinuation` / `kcVisibleDurationForClip` / `kcComputeVisualSlotLayout` | `9545` / `9564` / `9584` | Client-side continuation & independent slot layout mirror. |
| `renderCustomClipComposer` / `compileAndAddCustomClip` | `10270` / `10808` | Custom Clip Builder UI + submit handler. |
| `reindexKcDraftClips` / `moveKcDraftClip` / `syncKcDraftAssetsAndMusic` / `removeKcDraftClip` | `10685` / `10721` / `10734` / `10793` | Draft clip reorder/delete/chain-cap/asset-aggregation handlers. |
| `checkRef2vaTechnicalGuards` / `updateClipGuardChips` / `recompactClipReferencesAndPrompt` | `13224` / `13428` / `13534` | Live client-side draft guard chips & slot re-compactor. |
| `renderKcDraft` / `rerollKcClip` | `13771` / `15185` | Draft Card renderer (seed input, chain toggle, reroll button) & reroll API call. |
| HTTP `POST /clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish` | `21322`, `21650`, `21742`, `21809` | Local Studio HTTP endpoints. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 Reference Slot Integrity & Clean Episode Assets (`ERR-02` — §2.3 #1, #2, #3; `EC-01`, `EC-02`, `EC-03`)

1. **`platodoom/episode_compiler.py` — `_remap_episode_slots_to_clip_slots` (L2179–L2265) & `_build_clip_ref2va_prompt` (L2380–L2612):**
   - **Root Cause:** `_build_clip_ref2va_prompt` unconditionally runs `_remap_episode_slots_to_clip_slots` in Case 2 on **already clip-local** prompts. When `layout["keyframe_slots_set"]` is empty (0 pinned keyframes), `_remap_episode_slots_to_clip_slots` builds a synthetic `episode_slots` dict in forced category order (`person -> item -> set -> style`), inverting slots for any non-canonical attachment order (e.g., `[person, person, set, person]` swaps `3 <-> 4`).
   - **Required Edit:**
     - Add an explicit clip-local mode (e.g., `clip_local_slots: bool = True` or `remap_episode_slots: bool = False`) on `_build_clip_ref2va_prompt` and `_remap_episode_slots_to_clip_slots`.
     - In clip-local mode (ALWAYS used by `compile_single_custom_clip` L4371/L4579, `reroll_single_clip` L3682/L3866, `compile_verbatim_episode` when prompts already use clip-local slots, and `compile_episode_prompts` when `clip_refs_plan` was passed to the LLM and `not has_explicit_override`): **NEVER** build a category-sorted `episode_slots` map regardless of keyframe count! Only perform the safe layout-aware token normalization already written in L2198–L2218 (mapping non-keyframe `<Picture k>` -> `<Subject pic_to_subject[k]>` when `target_tag == "Subject"`, keeping pinned `<Picture k>` untouched, keeping `<Subject 1..S>` untouched).
     - In legacy episode-subset compaction mode (ONLY when an episode prompt was authored against an episode-level slot list without `clip_refs_plan` and later narrowed to a clip subset): filter `items` (and `styles`/`sets` if tagged with `"selected"`) to **ONLY** the exact items presented to the prompt author (`selected is True` or explicitly presented), NEVER counting unselected GCS catalog items (`selected=False`).
   - **Every Caller to Update/Verify:**
     - `compile_single_custom_clip` (`episode_compiler.py:4371` verbatim, `4579` LLM) -> clip-local (`remap_episode_slots=False`).
     - `reroll_single_clip` (`episode_compiler.py:3682` verbatim, `3866` LLM) -> clip-local (`remap_episode_slots=False`), NEVER pass cross-clip `episode.assets` or unselected GCS items into slot remapping! Also at L3839–L3855: keep `copy.deepcopy(existing_clip["references"])` for custom/clip-local rerolls so an LLM returning `subject_labels`/`item_ids`/`set_ids` cannot scramble Clip 2 against cross-clip `episode.assets` (only allow legacy subset override if `existing_clip["references"]` was empty, or match strictly within `existing_clip["references"]`). Note `tests/test_fs030_visual_retention_controls.py:362-366` tests reroll when LLM returns `subject_labels`/`item_ids`/`set_ids` matching the clip's refs — verify it keeps the clip's exact refs and preserves `retention_mode`!
     - `_validate_and_hydrate_compiled_clips` (`episode_compiler.py:2784`) -> clip-local whenever `planned_refs` was used (`not has_explicit_override`) OR verbatim generated from `bound_items`; otherwise pass ONLY selected items (`[it for it in items if it.get("selected", True)]`).
     - `compile_episode_prompts` (`episode_compiler.py:3466`) -> do **not** strip `"selected"` before passing `items` to `_validate_and_hydrate_compiled_clips` (or filter to selected items before `_remap_episode_slots_to_clip_slots`, stripping `"selected"` only when serializing `manifest["assets"]["items"]`).
     - `compile_verbatim_episode` (`episode_compiler.py:3124`) -> pass clip-local flag or only selected/bound items into `_validate_and_hydrate_compiled_clips`.
     - `platodoom/films.py:21673-21686` (`POST /compile`) & `21772-21783` (`POST /reroll-clip`) -> stop injecting unselected GCS `items` into `reroll-clip` (or ensure compiler ignores `selected=False` items in slot tables).

2. **`platodoom/episode_compiler.py` — `_adapt_scenario_for_attached_refs` (L1472–L1527):**
   - **Root Cause:** Replaces `<Subject N>` / `Subject N` against `person_slots` only (`1 <= num <= len(person_slots)`), destroying `<Subject 4>` -> `"the other person"` and turning `<Subject 3>` (set) -> `<Subject 4>` (dealer) whenever a non-person ref occupies an earlier slot!
   - **Required Edit:**
     - Compute `layout = compute_visual_slot_layout(clip_refs)`.
     - Distinguish (or preserve cleanly): when called from `_build_reroll_compiler_prompt` (`episode_compiler.py:1896`) on an operator `situation` (and whenever `1 <= num <= layout["subject_count"]` in clip-local mode), preserve every `<Subject N>` / `Subject N` with `1 <= N <= layout["subject_count"]` intact as `<Subject N>`! Only map out-of-range `N > layout["subject_count"]` (or Seed Bank Montage bare `Subject 2` when `episode_mode != "custom_clip_builder"` and `len(person_slots) < 2`) to `"the other person"`.
     - For `@mention` replacement (L1501–L1514): map normal refs to `<Subject entry["subject_slot"]>` and pinned keyframes to `<Picture entry["picture_slot"]>` using `layout["entries"]` (instead of raw `picture_slot`).
     - For unmentioned-people suffix (L1518–L1526): use `entry["subject_slot"]` (not `picture_slot`) for person entries where `entry["subject_slot"] is not None`.
   - **Callers:** `_build_episode_compiler_prompt` (L1671), `_build_reroll_compiler_prompt` (L1896).

3. **Clean Episode-Level `assets` Aggregation (`platodoom/films.py:10734-10791`, `platodoom/gemini_compiler.py:824-828`, `platodoom/channels.py:6562-6569`):**
   - **Root Cause:** `syncKcDraftAssetsAndMusic()` pushes raw clip ref objects directly into `kcState.draft.assets.{subjects,items,sets,styles}`, preserving clip-local `picture_slot`/`frame_role`/`keyframe_time_sec` and duplicating `set_id: "set_1"` / `item_id: "item_1"` / `style_id: "style_1"` across distinct clips. `gemini_compiler.py:824-828` also deep-copies `bound_refs` with clip-local keys into `raw_manifest["assets"]`. `validate_episode_manifest()` (L6562-L6569) passes `raw_assets` straight through without stripping clip-local keys or deduplicating IDs.
   - **Required Edit:**
     - In `syncKcDraftAssetsAndMusic()` (`films.py:10753-10790`): shallow/deep-clone each deduplicated asset, delete `picture_slot`, `frame_role`, `keyframe_time_sec` (and `_middleTimeTouched`), and assign globally unique sequential episode IDs: `set_1..set_M` (`sets`), `item_1..item_P` (`items`), `style_1..style_Q` (`styles`).
     - In `validate_episode_manifest()` (`channels.py:6562-6585`) AND `compile_website_custom_scene_submission()` (`gemini_compiler.py:824-828`): strip clip-local keys (`picture_slot`, `frame_role`, `keyframe_time_sec`) from `assets.{subjects,items,sets,styles}` and ensure unique sequential `set_1..set_M` / `item_1..item_P` / `style_1..style_Q` IDs when duplicates exist across distinct objects.
   - **Downstream Consumers Verified:** `reroll_single_clip`, `ChannelGCSStore.validate_episode_assets_on_gcs`, `ChannelGCSStore.publish_episode_manifest`, and Colab notebooks read per-clip `clip["references"]` for `picture_slot`/`frame_role`/`keyframe_time_sec`, NOT top-level `assets`.

4. **`platodoom/gemini_compiler.py` — `select_website_auto_seed_and_costar` Ordering (L655–L755):**
   - **Subtle Ordering Bug Found:** `compile_website_custom_scene_submission` computes `style_slots` (L656–L677) and `eff_visual_style` (L692–L697) *before* calling `select_website_auto_seed_and_costar()` (L748). If a visitor attaches `[person1, style_ref]` with no custom scenario and a 2-subject seed draws a co-star, `updated_refs.insert(first_person_idx + 1, costar_ref)` (L526) shifts `style_ref` from slot `2` to slot `3`, leaving `eff_visual_style["prompt"]` citing `<Subject 2>` instead of `<Subject 3>`.
   - **Required Edit:** Recompute `style_slots` (using `compute_visual_slot_layout(visual_refs)["style_subject_slots"]`) and refresh `eff_visual_style` when `eff_visual_style.get("triggered_by_style_ref")` after `select_website_auto_seed_and_costar()` mutates `visual_refs` (and run `validate_clip_frame_roles` after co-star insertion as well).

---

### 4.2 Fail-Fast Semantic & Cross-Section Validator Guards (`ERR-02` — §2.3 #4; `EC-04`)

1. **`platodoom/channels.py` — `format_ref2va_prompt` (L2916–L3619):**
   - **Stop Silently Overwriting Contradictory `retention_analysis` Markers (L3366–L3385 keyframes, L3516–L3535 normal refs, L3557–L3575 audio):**
     - Currently, if `parsed_ret["raw_marker"] != locked_marker`, `format_ref2va_prompt` silently discards the LLM's contradictory marker & prose and stamps `locked_marker` + `default_expl`.
     - **Required Edit:** When `retention_analysis` is explicitly supplied by a caller/compiler and a slot's parsed line carries an explicit leading `raw_marker` that contradicts `locked_marker` (for normal refs, pinned keyframes, OR `<Audio j>` where expected is `"reference"`): **DO NOT silently overwrite it**. Raise `FilmsValidationError("SLOT_SEMANTIC_MISMATCH", ..., status_code=400)` (or `"INVALID_REF2VA_SCHEMA"` — verify error code contract: FS-038 §2.3 #4 specifies `INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) OR preserve the contradictory marker verbatim so `validate_ref2va_prompt` fails fast loudly (note: if preserving verbatim, `validate_ref2va_prompt` MUST also reject any mismatch against `ret_info["locked_marker"]`, not just when `is_manual_override == True`!). Failing fast directly on contradictory explicit markers while still allowing default generation when `retention_analysis is None` (Verbatim mode / omitted section) satisfies both §2.3 #4 and Verbatim fast path cleanly.
   - **Stop Silently Auto-Appending Boilerplate into `summary:` on LLM Runs (L3155–L3182):**
     - Currently auto-appends `" Set inside <Subject 3>."` / `" With <Subject 4> in frame."` unconditionally.
     - **Required Edit:** Add an explicit boolean flag (e.g. `auto_anchor_missing_subjects: bool = True` defaulting for backward-compatible Verbatim / direct calls, set to **`False`** by `_build_clip_ref2va_prompt` whenever `verbatim=False`!). When `False`, omit L3155–L3182 auto-appending so any `<Subject s>` dropped by an LLM fails fast inside `validate_ref2va_prompt` with `GHOST_REFERENCE_IMAGE`! Keep Verbatim (`verbatim=True`) auto-anchoring intact.
   - **Stop Silently Replacing Invalid `"location environment"` Subject Definitions (L3392):**
     - Currently: `if cand_def and not (kind in ("weapon", "prop", "vehicle", "style") and "location environment" in cand_def.lower()):` silently falls back to generating default prose when violated, AND omits `"person"`.
     - **Required Edit:** Include `"person"`, and when `cand_def` IS provided by the LLM and violates kind semantics (`"location environment"` for `person`/`weapon`/`prop`/`vehicle`/`style`), preserve `cand_def` (or raise fail-fast) so `validate_ref2va_prompt` catches and rejects it instead of silently laundering it!

2. **`platodoom/channels.py` — `validate_ref2va_prompt` (L3622–L4096):**
   - **Complete Kind-vs-Definition Guard (L3846–L3854):**
     - Change `if kind in ("weapon", "prop", "vehicle", "style"):` -> `if kind in ("person", "weapon", "prop", "vehicle", "style"):` so defining a `person` reference as `"location environment"` fails fast with `INVALID_REF2VA_SCHEMA` (`400`).
   - **Non-Person Dialogue Speaker Guard (`INVALID_SPEAKER_SLOT_KIND`, new check in §2.3 #4 / EC-04):**
     - When `eff_dm == "dialogue_allowed"` (or unconditionally whenever `<d>` appears in `detailed_description`), inspect speaker bindings in `sections["detailed_description"]`: any `<Subject s>` paired with a speaker ID `(Sx)` (e.g. `<Subject 3> (S1)` or compound `<Subject 3> (S1,S2)`) associated with spoken dialogue `<d>...</d>` where `layout` maps `s` to `kind in ("set", "style")` MUST fail fast with `FilmsValidationError("INVALID_SPEAKER_SLOT_KIND", ..., status_code=400)`.
     - Also check `subject_definitions` for `<Audio j>` bound to `<Subject s> (Sx)` where `s` has `kind in ("set", "style")` (and note `normalize_voice_references` already prevents targeting non-person slots).
   - **Locked Retention Marker Consistency:**
     - Check L3876–L3911: when `strict_style_sections` or locked-marker enforcement is active, ensure a contradictory marker on an auto-resolved slot (e.g., `partially_preserved` on a photorealistic `person` slot whose locked auto marker is `fully_preserved`, or `fully_preserved` on a `set` slot whose locked auto marker is `partially_preserved`) is also caught if passed straight into `validate_ref2va_prompt` (verify existing manual-edit/legacy tests in `test_fs028` / `test_fs030` / `test_fs036` don't violate auto markers — see §4.7!).

---

### 4.3 Chained-Clip Continuity: Camera Inheritance, Sampled-Window Timecodes & Shared Chain Seed (`ERR-03` — §2.2; `EC-05`, `EC-06`, `EC-07`)

1. **Deterministic Camera Framing Inheritance (`episode_compiler.py:4322-4332` & `3726-3732`):**
   - **`compile_single_custom_clip` (L4322–L4332):**
     - When `is_chained == True` and operator left `camera_style_id` unset or `"auto"`: look up `previous_clip.get("camera_style_id")` (in `cam_bank`, or reconstruct `{id, label, text}` from `previous_clip.get("camera_style_id")`, `camera_style_label`, `camera_motion`). Inherit it verbatim — **NEVER** call `draw_distinct_camera_styles(cam_bank, 1)` when `previous_clip` has a camera style!
     - Track `camera_explicitly_changed: bool` (True iff operator explicitly chose a `camera_style_id` different from `previous_clip`'s `camera_style_id`) and pass it to the continuity prompt block so `[Shot 1]` still opens from `Clip i-1`'s vantage during `00:00.000–00:00.917` before transitioning smoothly after the overlap.
   - **`reroll_single_clip` (L3726–L3732 & L3893–L3917):**
     - When `target_chained == True` (`target_idx >= 2`): inspect `prev_sibling = updated_draft["clips"][target_idx - 2]` and check optional `request.get("camera_style_id")`. When no explicit different camera override is requested, inherit `prev_sibling`'s `camera_style_id` / `camera_style_label` (do NOT call `draw_distinct_camera_styles(..., avoid_style_ids=[prev_cam_id])`!).
     - Persist `camera_style_id` and `camera_style_label` onto `new_clip` (L3893–L3917 currently drops them on LLM reroll!).

2. **Exact Sampled-Window Time Axis (`+0.917s` / `22f` Overlap Offset) for Prompts & Validation:**
   - **Exact Chained Arithmetic Reference (`CLIP_FPS = 24`, `CONTINUATION_OVERLAP_FRAMES = 22`):**
     - `overlap_sec = 22 / 24.0 = 0.9166667s` (`00:00.917`)
     - Lower cut floor: `overlap_sec + 0.50 = 1.4166667s` -> spec rounded window floor is **`1.42s`** (`00:01.420`). Note: `1.42 >= 1.4166667` passes both exact and `round(..., 2)`! Watch `1.419s` (`< 1.42s` vs `> 1.4167s`): use `round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 2)` (`1.42s`) OR exact formula — check `EC-06` explicitly: *"valid chained `10s` cut range is strictly `[00:01.420, 00:10.330]`"*, and §2.2 #2 table:
       - Chained `5s` (`window = 141f`, `141/24 = 5.875s`, `round(5.875, 2) = 5.88s`): **`[1.42s, 5.38s]`** (NOTE: `5.875 - 0.50 = 5.375s`, so `5.38s` is `0.005s` above unrounded `5.375`! Compute `window_dur = clip_duration_for_frames(window_frames)` -> `5.88s`, `10.83s`, `15.08s`, giving `window_dur - 0.50 = 5.38s`, `10.33s`, `14.58s` — matching §2.2 #2 and EC-06 to the exact millisecond!).
       - Chained `10s` (`window = 260f`, `clip_duration_for_frames(260) = 10.83s`): **`[1.42s, 10.33s]`**
       - Chained `15s` (`window = 362f`, `clip_duration_for_frames(362) = 15.08s`): **`[1.42s, 14.58s]`**
     - Unchained clips (`chain_from_previous == False`): **`[0.50s, visible_duration_sec - 0.50s]`** (`[0.50s, 4.50s]` / `[0.50s, 9.62s]` / `[0.50s, 14.58s]`).
   - **Edits Across All 4 Call Sites:**
     - `platodoom/channels.py` — `validate_detailed_description_shot_timecodes` (L1189–L1304): add `chain_from_previous: bool = False`, `overlap_frames: int = CONTINUATION_OVERLAP_FRAMES`, `window_duration_sec: Optional[float] = None`. Enforce `min_cut_sec <= t_sec <= max_cut_sec` (`min_cut_sec = round(overlap_frames / float(CLIP_FPS) + SHOT_END_MIN_REMAINING_SEC, 2)` when chained, else `SHOT_END_MIN_REMAINING_SEC = 0.50`; `max_cut_sec = round((window_duration_sec or visible_duration_sec) - SHOT_END_MIN_REMAINING_SEC, 2)`). Fail fast with `INVALID_SHOT_TIMECODE` (`400`) on any cut `< min_cut_sec` or `> max_cut_sec`.
     - `platodoom/channels.py` — `validate_ref2va_prompt` (L3622, L3937): accept `window_duration_sec: Optional[float] = None` (or `continuation: Optional[Mapping[str, Any]] = None`) and forward `chain_from_previous`, `overlap_frames`, and `window_duration_sec` to `validate_detailed_description_shot_timecodes`.
     - `platodoom/channels.py` — `validate_episode_manifest` (L6478): compute `c_window_dur = clip_duration_for_frames(c_continuation["window_frames"]) if (chain_from_prev and c_continuation) else expected_c_dur` and pass `window_duration_sec=c_window_dur` into `validate_ref2va_prompt`.
     - `platodoom/episode_compiler.py` — `_build_clip_ref2va_prompt` (L2380, L2476, L2594), `compile_single_custom_clip` (L4371, L4487–L4520, L4579), `reroll_single_clip` (L3682, L3866), `_build_reroll_compiler_prompt` (L1916): compute `window_dur` for chained clips, pass `window_duration_sec=window_dur` to `_build_clip_ref2va_prompt` -> `validate_ref2va_prompt`, and instruct the LLM explicitly about the `00:00.000–00:00.917` hidden overlap window, full `window_duration_sec` timeline, and valid `[Shot N]` cut window `[1.42s, window_dur - 0.50s]`.
     - `platodoom/episode_compiler.py` — `_format_previous_clip_continuity_block` (L1357–L1404): include `Clip i-1`'s `camera_style_label` / `camera_motion`, attached set/keyframe descriptions, the `00:00.000–00:00.917` (`22f`) hidden overlap rule, the **different-set/location anti-teleport rule** (compare Clip `i`'s attached `set` refs against Clip `i-1`'s `set` / `end_frame` / `start_frame` refs), and the **explicitly changed camera transition rule**.
     - `platodoom/films.py` — JS `checkRef2vaTechnicalGuards(clip)` (L13315–L13347): mirror exact unchained `[0.50s, visDur - 0.50s]` and chained `[1.42s, winDur - 0.50s]` bounds so Studio UI guard chips agree 100% with Python validation!

3. **Shared Seed Inheritance Across Chained Runs (`§2.2 #3`, `EC-05`, `EC-07`):**
   - `compile_single_custom_clip` (`episode_compiler.py:4312-4317`): when `is_chained == True` and explicit `seed is None` and `isinstance(previous_clip, Mapping)` with positive `previous_clip.get("seed")`, inherit `int(previous_clip["seed"])`.
   - `reroll_single_clip` (`episode_compiler.py:3655-3657`, `3889-3891`, `3920`):
     - When `target_chained == True`: inherit `updated_draft["clips"][target_idx - 2]["seed"]` (traced back to chain root `C_start`).
     - When an unchained chain root (`target_idx`) is rerolled with a new `seed`, propagate `new_clip["seed"]` to any contiguous immediately following clips that have `chain_from_previous == True` so the chain segment stays unified!
   - `reindex_custom_clips` (`episode_compiler.py:3959-4000`) & JS `reindexKcDraftClips` (`films.py:10685-10719`):
     - Track `cur_chain_root_seed`: whenever a clip starts an unchained segment (`idx == 0` or `chain_from_previous == False`), set `cur_chain_root_seed = clip["seed"]`; whenever a clip remains chained (`chain_from_previous == True`), set `clip["seed"] = cur_chain_root_seed`!
     - This automatically handles `EC-07` (moving Clip 2 to #1 or deleting Clip 1 makes Clip 2 the new root and keeps Clip 3 synced to Clip 2's seed; toggling `Chain ON` on Clip 2 syncs Clip 2 to Clip 1's seed!).
   - Draft Card `seedInput` handler (`films.py:13977-13980`): when operator edits a chain root's seed manually, call `reindexKcDraftClips()` + `renderKcDraft()` (or sync chained followers) so the run stays unified.
   - `validate_episode_manifest` (`channels.py:6535-6560`): enforce/normalize `clip_out["seed"] = cur_chain_root_seed` across each chained segment so every published `episode.json` guarantees unified chain seeds!

---

### 4.4 Honest Underlying-Provenance Physics Advisories (`ERR-04` — §2.4 #1; `EC-10`)

1. **`platodoom/visual_styles.py` — `resolve_effective_clip_provenance` (L1037–L1116) & `resolve_effective_visual_retention` (L872–L922):**
   - **Root Cause:** `resolve_effective_clip_provenance` overwrites `provenance` to `"stylized"` when `provenance_override="stylized"` (`Keep as-is`) is toggled, discarding `stored_prov`. Then `resolve_effective_visual_retention` checks `if is_manual and locked_marker == "fully_preserved"` AND `prov_info.get("provenance") != "stylized"` — silently suppressing `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` whenever `"Keep as-is"` is toggled on a raw studio/ortho photograph!
   - **Required Edit:**
     - Return `"stored_provenance": stored_prov` (and `"underlying_provenance": stored_prov`) in `resolve_effective_clip_provenance()`.
     - In `resolve_effective_visual_retention()`: evaluate underlying raw status (`underlying_is_raw = (prov_info.get("stored_provenance") != "stylized")`, i.e., `stored_prov == "raw_photo"`). Whenever `is_stylized and not is_pinned_keyframe and kind != "style"` and `underlying_is_raw` AND (`locked_marker == "fully_preserved"` OR `prov_info.get("provenance_override") == "stylized"`):
       - Emit `high_conflict_advisory = "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"`
       - Set `advisory_message` clearly stating that forcing full pixel/lighting preservation (or `Keep as-is`) on a raw photograph — especially studio/ortho portraits on white backdrops — can pull live-action lighting and white studio backgrounds into the stylized render.
     - Keep `STYLE_REF_FULLY_PRESERVED` check for `kind == "style"` with `locked_marker == "fully_preserved"` intact.
2. **`platodoom/films.py` — JS Mirror (`resolveEffectiveClipProvenanceJS` L9158–L9183, `resolveEffectiveVisualRetentionJS` L9226–L9261, `collectPhysicsAdvisoriesJS` L9469–L9481, `renderKcSets` L11537–L11689):**
   - Return `raw_provenance: rawProv` and `provenance_override: override` from `resolveEffectiveClipProvenanceJS`.
   - In `resolveEffectiveVisualRetentionJS`: emit the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory (include `advisory_code: "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` / non-empty `physics_advisory`) whenever `isStylized && !isPinnedKf && kind !== "style" && prov.raw_provenance !== "stylized" && (lockedMarker === "fully_preserved" || prov.provenance_override === "stylized" || prov.provenance_override === "keep_as_is")`.
   - Also check `renderKcSets()` (L11680): wire a `kcSetsRetentionAdvisory` strip mirroring `renderKcCast()` (L11351) and `renderKcAssets()` (L11515) so raw-photo Sets overridden to `Keep as-is` or `Full` also show the advisory strip!

---

### 4.5 Start-Frame Scale & Identity Continuity Authoring (`ERR-04` — §2.4 #2)

- **Files & Locations:**
  - `platodoom/episode_compiler.py` — `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L124–L200), `compile_single_custom_clip` (`user_prompt` L4480–L4530), `_build_reroll_compiler_prompt` (L1900–L1930).
- **Required Edit:**
  - Whenever a clip attaches a pinned `start_frame` (`<Picture k>`) alongside character (`person`) `reference` images (`<Subject 1..S>`) — especially when `eff_dialogue == "dialogue_allowed"` — inject an explicit **START-FRAME SCALE & IDENTITY CONTINUITY** instruction block requiring:
    1. `[Shot 1]` opens strictly inside `<Picture k>`'s exact environment, lighting, and palette (zero cutaways to plain white or gridded photo-studio backdrops),
    2. Bind `<Subject 1..S>` directly onto the characters appearing/entering inside `<Picture k>`'s space (bringing distant figures closer via continuous movement or camera push-in before or during spoken exchanges rather than solving scale mismatch with an unrequested cutaway),
    3. Never inject unrequested `"studio-like space"` or photo-studio acoustics phrasing into `overall_soundscape` when ortho character portraits are attached.

---

### 4.6 Stray Citation-Tag Sanitization in Visual Style Prompts (`ERR-07` — §2.4 #4; `EC-12`)

- **`platodoom/visual_styles.py` (L257–L492):**
  - Add a pure helper (e.g. `_sanitize_style_prompt(text: Any) -> str`) that deterministically strips pasted citation markup such as `[cite: 11]`, `[cite: 1, 2]`, `[cite: 3-5]` (case-insensitive, flexible whitespace), cleans space before punctuation (e.g. `framing[cite: 11].` -> `framing.`, `framing [cite: 11] .` -> `framing.`), and collapses whitespace.
  - Apply it inside `normalize_visual_style_input()` and `_make_style_spec()` BEFORE computing `_short_custom_label()` and `_compute_style_signature()`.
  - Because `get_channel_preferences`, `save_channel_preferences`, `resolve_visual_style`, `validate_episode_manifest`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `web_api.py`, and `gemini_compiler.py` ALL route through `normalize_visual_style_input()` / `resolve_visual_style()`, this sanitizes every backend surface from one single source of truth!
- **`platodoom/films.py` — JS Mirror (`cleanStyleWsJS` L8952 / `getActiveEpisodeVisualStyleJS` L9092 / `getEpisodeVisualStyleInputJS` L8977):**
  - Apply the identical `[cite: ...]` stripping regex in JS before computing `computeStyleSignatureJS()` so client-side `style_signature` matches backend `style_signature` with zero false `"STALE STYLE · Re-Roll"` warnings!

---

### 4.7 Existing Test Suite Impact Matrix (Critical for Downstream Planning)

| Test File & Location | Current Assertion | Impact of FS-038 Part 1 |
|---|---|---|
| `tests/test_fs030_visual_retention_controls.py:222-270` (`test_03_format_stamps_locked_marker_and_leading_token_validator`) | Feeds intentionally wrong/drifting markers (`fully_preserved`, `fully_copy`, `partially_preserved`, `weak_reference`) into `format_ref2va_prompt()` and asserts silent overwrite. | **Directly superseded by FS-038 §2.3 #4** ("Stop Silently Masking Retention Mismatches"). Update to assert fail-fast rejection on contradictory explicit markers while verifying default auto-generation when `retention_analysis=None` (Verbatim mode). |
| `tests/test_fs030_visual_retention_controls.py:317-500` (`test_04_compiler_custom_episode_reroll_verbatim_and_backends`) | Mock `_drifting_llm` deliberately emits `WRONG MARKER` / `fully_copy` and asserts compilers silently overwrite them. | **Directly superseded by FS-038 §2.3 #4.** Update `_drifting_llm` in happy-path tests to emit matching locked markers, and assert that a drifting/contradictory LLM response now **fails fast** instead of silently passing! |
| `tests/test_fs030_visual_retention_controls.py:201-215` | Checks `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` with `retention_mode="fully_preserved"`. | Still passes; expand with `provenance_override="stylized"` (`Keep as-is`) both alone and paired with `fully_preserved` (`EC-10`). |
| `tests/test_fs036_long_clips_keyframes_chaining.py:465-483` (`test_shot_timecode_validation_matrix`) | Tests `validate_detailed_description_shot_timecodes` with unchained `visible_duration_sec=15.08` (`00:05.000`, `00:10.500`). | Still passes; expand with unchained `< 0.50s` rejection and chained `[1.42s, 5.38s/10.33s/14.58s]` matrix (`EC-06`). |
| `tests/test_fs036_long_clips_keyframes_chaining.py:570-635` | Tests chained `compile_single_custom_clip` & `reroll_single_clip` with `00:05.000` and `00:10.000` on 15s (`362f`), `ep_doc` clip 1 `seed=11`. | Check `reroll_single_clip`: Clip 2 is chained to Clip 1 (`seed=11`), so `rr["clip"]["seed"]` will now inherit `11` (`§2.2 #3`), and `prev_clip` camera will inherit cleanly (`§2.2 #1`). Verify no assertion expects `rr["clip"]["seed"] != 11` on a chained clip. |
| `tests/test_fs028_visual_styles_and_zero_lora.py:405-550` | Calls `format_ref2va_prompt` with matching markers (`partially_preserved`, `attribute_transfer`) and `retention_analysis=None` for `pre_prompt`. | Fully compatible! |
| `tests/test_fs031_per_clip_dialogue_controls.py:308-400, 637-670` | Calls `format_ref2va_prompt` with `retention_analysis=None` (default fill) and tests `<d>` dialogue syntax. | Fully compatible! |
| `tests/test_fs035_social_full_parity.py` & `tests/test_web_api.py` & `tests/test_batch_storage_and_compiler.py` | Exercises `submit_custom_scene`, `compile_website_custom_scene_submission`, `select_website_auto_seed_and_costar`. | Compatible; add non-canonical ref order (`[set, person]`, `[style, person]`, `[prop, person]`) and co-star + style-ref ordering assertions (`EC-01`). |
