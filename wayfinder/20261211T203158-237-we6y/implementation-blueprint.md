# Implementation Blueprint — Functional Specification 010

**Run ID:** `20261211T203158-237-we6y`  
**Coordinator Branch:** `agent/implementation-coordinator-20261211T203158-237-we6y`  
**Synthesized From:**
- `functional_specification_010.md` (Seed Specification)
- `wayfinder/20261211T203158-237-we6y/refined-specification.md` & `wayfinder/20261211T203158-237-we6y/codebase-map.md`
- `wayfinder/20261211T203158-237-we6y/architecture-and-dag.md` (Stage 2 Planner `[seq=#1]`)
- `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Stage 3 Blackboard Deconfliction Protocol (`DO NOT CODE YET` Pre-Code Gate)

**MANDATORY PRE-CODE GATE FOR ALL STAGE 3 IMPLEMENTERS:**

Every active `*-implementer` agent in Stage 3 (`storage-implementer`, `architecture-implementer`, and any active `optimization-implementer`, `stack-implementer`, or `visual-implementer`) **MUST NOT write or modify any source, test, config, or notebook file (`DO NOT CODE YET`) until it completes Blackboard registration and deconfliction:**

1. **Read & Acknowledge Blueprint:** Read `wayfinder/20261211T203158-237-we6y/implementation-blueprint.md` and `blackboard read --since 0`.
2. **Post Ownership & Contract Claim Before Coding:** Run `blackboard claim` listing:
   - Exact list of files the agent is claiming exclusively (matching Section 2 below),
   - Exact exported module/function signatures and return dict shapes it owns or consumes (matching Section 4 below),
   - Any cross-module dependency expectations (e.g., `architecture-implementer` confirming exact consumption of `platodoom.channels` exports from `storage-implementer`).
3. **Wait for Zero-Overlap Verification:** Verify via `blackboard read` / `blackboard status` that no two active implementers claim the same file, helper function, or config key. If an unexpected overlap or signature mismatch arises, resolve it via `blackboard post-request` / `blackboard reply` **before** touching disk.
4. **Zero Duplicate Helpers / Zero Shadow Modules:** Never reimplement `atomic_write_json`, `invoke_gemini_structured_json`, `check_plain_agy_preflight`, `_invoke_headless_agy`, `_compile_via_warm_qwen`, `validate_clip_reference_caps`, `validate_ref2va_prompt`, `resolve_aspect_ratio_dimensions`, or `draw_distinct_camera_styles`. Reuse the canonical exports listed in Section 4.
5. **Sacred Invariant Gate:** `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`platodoom/episode_compiler.py:94-102`) MUST remain byte-for-byte untouched.

---

## 2. Strict 2-Way Stage 3 File-Ownership Partition (Zero Overlap)

For Run `20261211T203158-237-we6y`, Stage 3 implementation is partitioned strictly across **two** active implementers (`storage-implementer` and `architecture-implementer`). Every file required for end-to-end `{functionality}` belongs to exactly one owner:

| File Path | Exclusive Owner | Action | Scope & Responsibilities |
|---|---|---|---|
| `styles/photorealistic.md` | `storage-implementer` | Create | Official MiniMax-H3 `photorealistic` style (`realism_30step`, `base_30step`, `turbo_8step`; `fully_preserved`). |
| `styles/ps2.md` | `storage-implementer` | Create | Official MiniMax-H3 `ps2` style (`base_30step`, `turbo_8step`; `partially_preserved`). |
| `styles/claymation.md` | `storage-implementer` | Create | Official MiniMax-H3 `claymation` style (`base_30step`, `turbo_8step`; `partially_preserved`). |
| `channels/knightcore/theatrics.md` | `storage-implementer` | Create (replaces `aesthetics.md`) | `knightcore` creative energy, comedy DNA, pacing, motion/ragdoll physics, and diegetic sound (zero visual stylization look lines). |
| `channels/knightcore/aesthetics.md` | `storage-implementer` | Delete | Remove legacy `aesthetics.md` for `knightcore` (legacy fallback remains in `load_channel_theatrics_markdown` for unmigrated custom channels). |
| `platodoom/channels.py` | `storage-implementer` | Modify | `base_30step` + `"gemini"` registries; `list_render_profiles(channel_kind=None)` fix; `theatrics.md` loader + fallback; `knightcore` 10-seed `seed_bank` replacement + v1–v5 migration; 16-entry `locations` bank CRUD & draw; `styles/*.md` loader + per-channel overrides + `resolve_stage0_style_and_render_profile`; rolling history `0o600` store (`<= 30` entries, `<= 256 KiB`); `format_ref2va_prompt(style_opening, person_retention_marker)`; `validate_episode_manifest` provenance whitelisting. |
| `platodoom/config.py` | `storage-implementer` | Modify | Add `theatrics_markdown`, `locations`, `styles`, `action_source`, `location_source`, `last_random_location_id` defaults under `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` (`L71-L90`). |
| `tests/test_fs010_banks_styles_profiles.py` | `storage-implementer` | Create | Unit & contract tests for `styles/*.md`, `theatrics.md` + `aesthetics.md` fallback, 10-seed `seed_bank` + v5 migration, 16-location bank CRUD/draw, `base_30step` + Stage 0 compatibility rules (`400` fail-fast), rolling history bounds/corruption recovery, and `format_ref2va_prompt` (`style_opening` before `[Shot 1]`, `person_retention_marker`, `r34l1sm` hygiene). |
| `platodoom/channel_writers.py` | `architecture-implementer` | Create | Order A upstream runtime: `run_stage0_draw`, `run_stage1_action_writer`, `run_stage2_location_writer`, `validate_action_writer_output`, `validate_location_writer_output`, `combine_action_and_location`, `_invoke_writer_llm` (`gemini`, `agy-local`, `qwen3.8-27b` with `<= 1` bounded contract retry and zero silent fallback). |
| `platodoom/episode_compiler.py` | `architecture-implementer` | Modify | Keep `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) untouched; parameterize `_compile_via_warm_qwen`; use `load_channel_theatrics_markdown`; wire Order A Stage 0->1->2->3 into `compile_episode_prompts` & `compile_single_custom_clip`; thread `style_spec` into `_build_clip_ref2va_prompt` -> `format_ref2va_prompt`; record provenance & commit rolling history after Stage 3 success. |
| `platodoom/gemini_compiler.py` | `architecture-implementer` | Modify | Update `compile_website_custom_scene_submission` (`L553-L743`) to support Stage 0/1/2 + `base_30step`/`auto` when requested while preserving 100% backward compatibility with blank-scenario single-schema website tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`). |
| `platodoom/films.py` | `architecture-implementer` | Modify | Add/update `/api/channels/<cid>/locations`, `/styles`, `/settings`, `/compile`, `/clips/compile` routes and `GET /api/channels/<cid>` payload; update Studio HTML/JS (`_render_studio_html`: `base_30step` profile card + `KC_PROFILES`, `"gemini"` in `#kcBackendSelect`, Theatrics editor, Styles toggles, Locations CRUD, writer source controls; double-brace escaped for `.format()` & V8 `node --check` clean). |
| `platodoom/films_colab.py` | `architecture-implementer` | Modify | Fix `L296` falsy-zero bug (`realism_lora_strength = 0.0` turned into `0.75` via `or 0.75`); verify `_align_manifest_for_target_profile` (`L398-L438`) preserves `style_opening` before `[Shot 1]` and strips `r34l1sm` for `base_30step`; verify `build_configured_episode_notebook_dict` supports `base_30step`. |
| `platodoom/bundle.py` | `architecture-implementer` | Modify | Update `RUNTIME_BUNDLE_MANIFEST` (`L28-L101`): replace `"channels/knightcore/aesthetics.md"` with `"channels/knightcore/theatrics.md"`, add `"styles/photorealistic.md"`, `"styles/ps2.md"`, `"styles/claymation.md"`, `"platodoom/channel_writers.py"` in exact tuple parity with `bin/platodoom.mjs`. |
| `bin/platodoom.mjs` | `architecture-implementer` | Modify | Update `RUNTIME_BUNDLE_MANIFEST` (`L16-L89`) in exact element-for-element order matching `platodoom/bundle.py`. |
| `package.json` | `architecture-implementer` | Modify | Add `"styles/"` to `"files"` (`L15-L32`). |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `architecture-implementer` | Modify | Cell 03: guard Realism LoRA download when `REALISM_LORA_STRENGTH <= 0.0`; Cell 05 `build_realism_production_graph`: honor `use_realism_lora=False` for `base_30step` (omit node `"17"` `LoraLoaderModelOnly`, wire `active_model_ref = ["1", 0]` directly from `UNETLoader`, 30 steps `res_multistep`/`beta`, strip `r34l1sm`); keep `outputs: []`, valid AST, zero secrets. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `architecture-implementer` | Modify | Cell 05 `build_episode_clip_graph`: 3-way dispatch (`turbo_8step`, `base_30step` with 0 LoRA loaders & `active_model_ref = ["1", 0]`, `realism_30step` with node `"17"`); Cell 05 `L2342-L2348`: stop clobbering `base_30step` to `realism_30step` on `job_source == "website"` and do not coerce `0.0 -> 0.75` for `base_30step`; keep `outputs: []`, valid AST, zero secrets. |
| `tests/test_fs010_writers_and_notebooks.py` | `architecture-implementer` | Create | End-to-end tests for Order A Stage 0->1->2->3 execution across `gemini`/`agy-local`/`qwen3.8-27b`, 3-clip anti-repeat verification, `seed_bank` verbatim preservation, `Set`-ref `0` Stage 2 LLM bypass, writer contract retry + fail-fast `WRITER_CONTRACT_VIOLATION`, `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` invariance, `films_colab.py` `0.0` stamping, notebook ComfyUI graph assertions for `base_30step`/`realism_30step`/`turbo_8step`, and Studio API/UI verification. |

*(Out-of-scope unless needed for compatibility checks: `platodoom/web_api.py` already passes production `render_profile` or defaults cleanly while rejecting tampered `turbo_8step` per `test_web_api.py:test_06`; `platodoom/batch_queue.py` and `platodoom/batch_orchestrator.py` are already string-agnostic for `"base_30step"`.)*

---

## 3. End-to-End Architecture & Data Contracts

### 3.1 Order A 4-Stage Pipeline
1. **Stage 0 (`<= 10 ms`, `0` LLM calls, `0` network calls):**
   - Validates `1..9` visual refs, `0..3` voice refs (`<= 15.0 s`), `<= 12` total refs via `validate_clip_reference_caps`.
   - Loads channel styles (`styles/*.md` + per-channel overrides), resolves `render_profile` & draws 1 Style/clip via `resolve_stage0_style_and_render_profile`.
   - Draws 1 Camera Style/clip via `draw_distinct_camera_styles`.
   - Loads bounded rolling anti-repeat history via `load_channel_rolling_history` (`<= 30` stored, `<= 10` recent items injected).
   - Inspects clip ref slots: attached person count (`<Subject 1..K>`), attached items (`weapon`/`prop`/`vehicle`), voices (`<Audio 1..M>`), and `location_locked_by_set_ref` (`True` if any `kind == "set"` ref is attached).
2. **Stage 1 — Per-Channel Action Writer (`action_source = "writer"` default, or `"seed_bank"` / `seed_id` / explicit caller scenario):**
   - `writer` mode builds a contextualized prompt from `theatrics.md`, enabled `seed_bank` few-shot anchors, drawn `style` (`label` + `style_opening`), exact attached `<Subject 1..K>` slots & items/voices, `dialogue_mode`, and `<= 10` recent actions/props.
   - Emits `1..2` beats (`1..2` sentences, `<= 450` chars/clip), location-open (never hardcoding a full venue), using ONLY attached `<Subject 1..K>` slots, and obeying `dialogue_mode` (`non_verbal_only` with `0` voices forbids `<d>`).
   - `seed_bank` / `seed_id` mode draws or resolves a saved Golden Action Seed directly (`0 ms` LLM), preserving core action, weapons/objects, and actor/target roles verbatim.
3. **Stage 2 — Per-Channel Location Writer (`location_source = "writer"` default, or `"location_bank"` / `location_id` / `Set` lock):**
   - Executes **strictly sequentially after Stage 1**.
   - Bypassed (`0 ms` LLM, `location_source="set_ref"`) whenever `location_locked_by_set_ref == True`.
   - `location_bank` / `location_id` mode draws from the channel's 16-entry `locations` bank (`0 ms` LLM), avoiding recent location IDs.
   - `writer` mode reads Stage 1 `action_text`, `theatrics.md`, enabled `locations` few-shot anchors, drawn `style`, and `<= 10` recent locations, emitting a clean single-identity physical setting (`1..2` sentences, `<= 350` chars/clip) + `location_tag` that physically accommodates the Stage 1 Action without altering it or duplicating `style_opening`.
4. **Stage 3 — Untouched Ref2VA Prompt Compiler & Deterministic 6-Section Assembler:**
   - Combines Stage 1 Action + Stage 2 Location via `combine_action_and_location` into each clip's `Scenario` and invokes the existing Ref2VA Compiler (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` untouched).
   - `format_ref2va_prompt(..., style_opening=..., person_retention_marker=...)` prepends `style_opening` immediately **before `[Shot 1]`** inside `detailed_description:`, writes `person_retention_marker` (`fully_preserved` for `photorealistic`; `partially_preserved` for `ps2` and `claymation`) in `retention_analysis:`, and enforces `r34l1sm` iff `use_realism_lora == True` (`realism_30step` only; stripped on `base_30step` and `turbo_8step`).
5. **Post-Stage-3 Commit:**
   - Only after `validate_ref2va_prompt` and `validate_episode_manifest` succeed, atomically commit `action_entries` and `location_entries` via `append_channel_rolling_history` (`0o600`). Upstream failures execute `0` Stage 3 calls and `0` Colab GPU boots.

### 3.2 Static Creative Files (`storage-implementer`)

1. **`styles/*.md` (Pure-Stdlib YAML-like Frontmatter + 1-Sentence Body):**
   - `styles/photorealistic.md`:
     - `id: photorealistic`, `label: Photorealistic`, `enabled: true`, `compatible_render_profiles: realism_30step, base_30step, turbo_8step`, `person_retention_marker: fully_preserved`
     - Body (`style_opening`): `The target video is in a live-action photorealistic style with natural lighting.`
   - `styles/ps2.md`:
     - `id: ps2`, `label: PS2 3D CG`, `enabled: true`, `compatible_render_profiles: base_30step, turbo_8step`, `person_retention_marker: partially_preserved`
     - Body (`style_opening`): `The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting.`
   - `styles/claymation.md`:
     - `id: claymation`, `label: Claymation`, `enabled: true`, `compatible_render_profiles: base_30step, turbo_8step`, `person_retention_marker: partially_preserved`
     - Body (`style_opening`): `The target video is in a handcrafted claymation stop-motion style with matte clay textures and soft studio lighting.`
2. **`channels/knightcore/theatrics.md`:**
   - Captures `knightcore` creative energy ONLY: "two friends joshin' around" (deadpan everyday mischief, gremlin energy, casual cartoonish escalation; NOT tough-guy action-movie brawls or parking-lot stranger shoves), solo `<Subject 1>` vs. peer `<Subject 1>`/`<Subject 2>` dynamics, `5–7s` 1–2 beat visual arcs, rapid snappy motion with ragdoll contact physics, and raw diegetic sound. **Zero visual stylization look directives.**
3. **`knightcore` `seed_bank` (10 Golden Action Seeds) & `locations` (16 Golden Locations):**
   - `KNIGHTCORE_DEFAULT_SEED_BANK` replaced with the exact 10 Spec §3.3 seeds (`kc-seed-01-poker-rpg` through `kc-seed-10-leaf-blower-sabotage`), `KNIGHTCORE_STYLE_BIBLE_VERSION = "6.0.0-theatrics-styles"`, and `upgrade_legacy_seed_bank` updated to migrate all v1–v5 default seeds (including legacy `kc-seed-01-poker-rpg` with `"in a basement"`) while preserving user-authored custom seeds and intentional `[]`.
   - `KNIGHTCORE_DEFAULT_LOCATIONS` defines the exact 16 Spec §3.4 clean single-identity locations across 4 categories (`hangouts`, `formal`, `historical_wild`, `urban_nostalgic`).

---

## 4. Locked Cross-Module Python Contracts & Return Shapes

### 4.1 Exports from `platodoom/channels.py` (`storage-implementer` Owns; `architecture-implementer` Consumes)

1. **`RENDER_PROFILE_REGISTRY["base_30step"]` & `VALID_COMPILER_BACKENDS`:**
   - `VALID_COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b", "gemini")`
   - `"base_30step"` registry entry:
     ```python
     {
         "profile_id": "base_30step",
         "display_label": "30-Step Base MiniMax-H3 (No LoRA / Stylized)",
         "short_label": "30-Step Base (No LoRA)",
         "workflow_mode": "final_30step_base",
         "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
         "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
         "lora_repo": "",
         "lora_filename": "",
         "use_realism_lora": False,
         "realism_lora_strength": 0.0,
         "realism_trigger_token": "",
         "steps": 30,
         "sampler": "res_multistep",
         "scheduler": "beta",
         "custom_sigmas": None,
         "is_default": False,
     }
     ```
   - `list_render_profiles(channel_kind: Optional[str] = None) -> List[Dict[str, Any]]`: delegates to `list_character_swap_render_profiles()` if `channel_kind == CHANNEL_KIND_CHARACTER_SWAP`, else returns `[realism_30step, base_30step, turbo_8step]` (fixes existing `TypeError` at `platodoom/films.py:16350`).
   - `resolve_render_profile(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None) -> Dict[str, Any]`: maps `base_30step` / `final_30step_base` / `base` aliases; raises `FilmsValidationError("FORBIDDEN_PROFILE_COMBO", status_code=400)` if `strict=True` and `base_30step` is passed `use_realism_lora=True` or `realism_lora_strength > 0`.

2. **Theatrics Loader:**
   - `load_channel_theatrics_markdown(channel_id: str = KNIGHTCORE_CHANNEL_ID, *, channel_manifest: Optional[Mapping[str, Any]] = None, repo_dir: Optional[Path | str] = None) -> str`
   - Priority: `channel_manifest["theatrics_markdown"]` -> `channels/<cid>/theatrics.md` -> `channel_manifest["aesthetics_markdown"]` -> `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> `KNIGHTCORE_DEFAULT_THEATRICS` (or generic channel theatrics). Retain `load_channel_aesthetics_markdown` as alias.

3. **Styles Bank & Stage 0 Profile/Style Resolution:**
   - Style dict schema: `{"id": str, "label": str, "enabled": bool, "style_opening": str, "compatible_render_profiles": List[str], "person_retention_marker": Literal["fully_preserved", "partially_preserved"], "builtin": bool}`.
   - `load_default_styles_bank(*, repo_dir: Optional[Path | str] = None) -> List[Dict[str, Any]]` (pure-stdlib frontmatter parser over `styles/*.md`).
   - `normalize_styles_bank(raw_styles: Any, *, allow_empty: bool = True) -> List[Dict[str, Any]]`
   - `resolve_channel_styles(channel_state: Optional[Mapping[str, Any]] = None, *, repo_dir: Optional[Path | str] = None) -> List[Dict[str, Any]]`
   - `apply_styles_action(styles_bank: Sequence[Mapping[str, Any]], action: str, payload: Optional[Mapping[str, Any]] = None, *, repo_dir: Optional[Path | str] = None) -> List[Dict[str, Any]]` (`toggle`, `add`, `update`, `delete` [non-builtin only], `reset_defaults`, `replace`).
   - `resolve_stage0_style_and_render_profile(styles_bank: Sequence[Mapping[str, Any]], *, requested_profile_id: Optional[str] = None, auto_profile: bool = False, requested_style_id: Optional[str] = None, clip_count: int = 1, same_style_per_episode: bool = False, avoid_style_ids: Sequence[str] = (), prefer_realism_for_photorealistic: bool = True, rng: Optional[random.Random] = None) -> Dict[str, Any]`
     - Returns `{"clip_styles": List[Dict[str, Any]], "render_profile": Dict[str, Any], "auto_resolved_profile": bool}`.
     - Enforces HTTP `400`: `EMPTY_STYLE_BANK` (`0` enabled styles), `INCOMPATIBLE_STYLE_AND_RENDER_PROFILE` (`realism_30step` locked with `0` compatible enabled styles, or explicit `requested_style_id` incompatible with locked profile).
     - In `auto_profile=True`, draws enabled style(s) first and resolves episode `render_profile` to `realism_30step` iff every drawn clip style allows `realism_30step` (and `prefer_realism_for_photorealistic=True`), otherwise `base_30step`.

4. **Golden Locations Bank (`locations`):**
   - Record schema: `{"id": str, "label": str, "category": str, "enabled": bool, "text": str}`.
   - `get_default_knightcore_locations() -> List[Dict[str, Any]]` (16 Spec §3.4 items).
   - `normalize_locations(raw_locations: Any, *, allow_empty: bool = True) -> List[Dict[str, Any]]`
   - `apply_locations_action(locations: Sequence[Mapping[str, Any]], action: str, payload: Optional[Mapping[str, Any]] = None) -> List[Dict[str, Any]]` (`add`, `update`, `toggle`, `delete`, `reset_defaults`, `replace`).
   - `draw_random_location(locations: Sequence[Mapping[str, Any]], *, last_location_id: Optional[str] = None, avoid_location_ids: Sequence[str] = (), rng: Optional[random.Random] = None) -> Dict[str, Any]` -> `{"location": Dict[str, Any], "enabled_count": int}` (`400 EMPTY_LOCATION_BANK` if 0 enabled).
   - `draw_distinct_locations(locations: Sequence[Mapping[str, Any]], count: int, *, avoid_location_ids: Sequence[str] = (), rng: Optional[random.Random] = None) -> List[Dict[str, Any]]`.

5. **Rolling Anti-Repeat History (`<PLATODOOM_HOME>/channel_history/<cid>.json`):**
   - `load_channel_rolling_history(channel_id: str = KNIGHTCORE_CHANNEL_ID, *, env: Optional[Mapping[str, str]] = None, strict_corrupt: bool = False) -> Dict[str, Any]`
     - Returns `{"channel_id": str, "recent_actions": List[Dict[str, Any]], "recent_locations": List[Dict[str, Any]], "corrupt_warning": Optional[str]}`.
     - Missing file -> empty lists, `corrupt_warning=None`. Corrupt JSON -> logs warning, returns empty lists + `corrupt_warning` string (or raises `CORRUPT_CHANNEL_HISTORY` when `strict_corrupt=True`) without mutating channel manifests.
   - `append_channel_rolling_history(channel_id: str = KNIGHTCORE_CHANNEL_ID, *, action_entries: Sequence[Mapping[str, Any]] = (), location_entries: Sequence[Mapping[str, Any]] = (), env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`
     - Enforces `<= 30` `recent_actions`, `<= 30` `recent_locations`, and `<= 256 KiB` file cap via oldest-entry trimming before `platodoom.config.atomic_write_json(..., mode=0o600)`.

6. **Deterministic Ref2VA Assembler & Manifest Provenance Whitelisting:**
   - `format_ref2va_prompt(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", style_opening: str = "", person_retention_marker: str = "fully_preserved") -> str`
     - Extracts fallback `summary_clean` from `detailed_description` **before** prepending `style_opening` so `summary:` does not bloat.
     - Prepends `style_opening` (single sentence, stripped, deduplicated if already present) immediately before `[Shot 1]` inside `detailed_description:`.
     - Uses `person_retention_marker` (`fully_preserved` or `partially_preserved`, validated against allowed values) for `kind == "person"` lines in `retention_analysis:`.
     - Strips `r34l1sm` across all sections whenever `use_realism` is `False` (`base_30step` and `turbo_8step`).
   - `validate_episode_manifest(..., strict_profile=True, gcs_bucket=None)`:
     - Preserves on each `clips[]` item (`L4154-L4176`): `style_id`, `style_label`, `style_opening`, `person_retention_marker`, `action_source`, `source_seed_id`, `action_tag`, `location_source`, `source_location_id`, `location_tag`, `location_locked_by_set_ref`, `camera_style_id`, `camera_style_label`, `resolved_render_profile`, `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`.
     - Preserves on `compiler_telemetry` (`L4232-L4238`): `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`, `resolved_render_profile`, `style_ids`, `history_corrupt_warning`, `writer_retries`.

### 4.2 Exports from `platodoom/channel_writers.py` (`architecture-implementer` Owns)

1. `run_stage0_draw(*, channel_id, channel_manifest, preferences=None, clip_count=1, render_profile_req=None, auto_profile=False, requested_style_id=None, same_style_per_episode=False, camera_styles_bank=None, requested_camera_style_id=None, clip_refs_plan=(), clip_voices_plan=(), dialogue_mode="non_verbal_only", env=None, repo_dir=None, rng=None) -> Dict[str, Any]`
   - Returns `{"channel_id", "theatrics_markdown", "styles_bank", "clip_styles", "render_profile", "auto_resolved_profile", "clip_camera_styles", "recent_actions", "recent_locations", "history_corrupt_warning", "clip_slots"}`.
   - `clip_slots[i]` contains: `{"clip_index", "subject_slots", "person_count", "item_labels", "has_voice_refs", "location_locked_by_set_ref"}`.
2. `run_stage1_action_writer(*, stage0, clip_count=1, action_source="writer", seed_id=None, explicit_scenarios=(), seed_bank=(), dialogue_mode="non_verbal_only", backend="agy-local", timeout_sec=None, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None, rng=None) -> Dict[str, Any]`
   - Returns `{"clips": [{"clip_index", "action_text", "action_tag", "props_used", "action_source", "source_seed_id"}], "latency_ms": float, "retries": int}`.
3. `run_stage2_location_writer(*, stage0, stage1_result, clip_count=1, location_source="writer", location_id=None, locations_bank=(), backend="agy-local", timeout_sec=None, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None, rng=None) -> Dict[str, Any]`
   - Runs strictly after Stage 1. Skips (`0 ms` LLM) for `location_locked_by_set_ref == True` (`location_source="set_ref"`).
   - Returns `{"clips": [{"clip_index", "location_text", "location_tag", "location_source", "source_location_id", "location_locked_by_set_ref"}], "latency_ms": float, "retries": int}`.
4. `validate_action_writer_output(raw_clips, *, stage0_slots, dialogue_mode, expected_clip_count) -> List[Dict[str, Any]]`
5. `validate_location_writer_output(raw_clips, *, stage0_slots, clip_styles, expected_indices) -> List[Dict[str, Any]]`
6. `combine_action_and_location(action_text: str, location_text: str, *, location_locked_by_set_ref: bool = False) -> str`
7. `_invoke_writer_llm(*, system_prompt, user_prompt, response_schema, backend, timeout_sec, env=None, config=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None) -> Tuple[Dict[str, Any], float]`
   - Backends & hard timeouts:
     - `"gemini"` -> `platodoom.gemini_compiler.invoke_gemini_structured_json`: `25.0s` (1-clip) / `40.0s` (multi-clip).
     - `"agy-local"` -> `check_plain_agy_preflight` + `_invoke_headless_agy`: `55.0s` (1-clip) / `85.0s` (multi-clip).
     - `"qwen3.8-27b"` -> `_compile_via_warm_qwen`: `5.0s` warm probe / `55.0s` inference.
   - `<= 1` bounded retry on `WriterContractError` with explicit violation feedback before failing fast with `FilmsError("WRITER_CONTRACT_VIOLATION", status_code=502)`. Zero retries on fatal Gemini `401`/`402`/`403`. Zero silent backend fallbacks.

---

## 5. Integration Sequence & Verification Plan

### 5.1 Stage 3 Integration Sequence
1. **Pre-Code Blackboard Claim:** Both `storage-implementer` and `architecture-implementer` post `blackboard claim` with their Section 2 file lists and Section 4 signatures before creating or editing files.
2. **Phase A (`storage-implementer`):**
   - Create `styles/photorealistic.md`, `styles/ps2.md`, `styles/claymation.md`, `channels/knightcore/theatrics.md` and remove `channels/knightcore/aesthetics.md`.
   - Update `platodoom/config.py` and `platodoom/channels.py` with all Section 4.1 contracts.
   - Author & pass `tests/test_fs010_banks_styles_profiles.py`.
3. **Phase B (`architecture-implementer`):**
   - Track B1 (parallelizable internally once Phase A contracts are in place): `platodoom/channel_writers.py`; `platodoom/films_colab.py` + `notebooks/MiniMax_H3_Episode_Engine.ipynb` + `notebooks/MiniMax_H3_Episode_Batch.ipynb`; `platodoom/bundle.py` + `bin/platodoom.mjs` + `package.json`.
   - Track B2: `platodoom/episode_compiler.py` (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` untouched) + `platodoom/gemini_compiler.py`.
   - Track B3: `platodoom/films.py` (HTTP API routes & Studio UI updates).
   - Track B4: Author & pass `tests/test_fs010_writers_and_notebooks.py`.

### 5.2 Mandatory Verification Gates (Run After Final Edits)
- New unit/integration suites:
  - `python3 -m unittest tests.test_fs010_banks_styles_profiles`
  - `python3 -m unittest tests.test_fs010_writers_and_notebooks`
- Existing regression suites (must remain 100% green):
  - `python3 -m unittest tests.test_batch_storage_and_compiler` (covers Gemini compiler auto-seed/costar `test_05`, notebook AST/secret/param/wire `test_06`, `test_07`)
  - `python3 -m unittest tests.test_batch_architecture_and_ui` (covers Studio routes `test_06`, Node/Python `RUNTIME_BUNDLE_MANIFEST` parity `test_07`, V8 JS syntax check `test_08`)
  - `python3 -m unittest tests.test_web_api` (covers website Custom Scene `test_06` & Character Swap `test_07`)
  - `python3 -m unittest tests.test_rsi_pipeline_and_cli`
