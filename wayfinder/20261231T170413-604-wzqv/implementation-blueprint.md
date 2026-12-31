# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 2 Run `20261231T170413-604-wzqv`)

## FS-050 PART 2 OF 7 Governance, Pure Native Audio, Stateless Zero-Halo Compilers & Atomic Image Gates Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy and add ZERO new runtime `.py` modules under `platodoom/` so Part 1's 3-manifest parity remains 100% intact. Fail fast on every invalid slot, retired voice mode, missing prompt, or missing stylized `style_label`—never silently clamp slots, invent fallbacks, or downgrade episode-wide Realism LoRA.
- **STRICT PART 2 SCOPE ONLY (`LANGUAGE.md`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_prompt_compiler.py`, `platodoom/image_studio.py`, `platodoom/character_swap.py`, `platodoom/batch_queue.py`, `platodoom/dialogue_assembler.py` & Part 2 pytest suites):**
  1. **100% Pure Native MiniMax-H3 Audio & Legacy Video Voice Retirement (§3.4, B-03, EC-14, EC-15):**
     - Update `{Custom Clip Builder}` in `LANGUAGE.md` to `1..9` visual refs and pure native MiniMax-H3 audio (`0` video voice refs).
     - Enforce canonical 6-key JSON `voice_profile` (`language` in MiniMax-H3's 11 stable languages, `pitch`, `timbre`, `pace`, `cadence`, `accent`; `null` for silent subjects), fail fast with `INVALID_VOICE_PROFILE` / `MISSING_VOICE_PROFILE` / `VOICE_PROFILE_DRIFT` / `NON_VISUAL_ENTITY_IN_FRAME` / `INVALID_SPEAKER_SLOT_KIND`, and render `<d>[Language] ...</d>` + `(Sx)` strictly inside `detailed_description:` with `Off-screen speaker (Sx) ... says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.` for off-screen/voiceover turns.
     - Remove all video-pipeline support for `voice_swap`, `precision_override` (`dialogue_assembler.py` video coupling), `legacy_timbre` / `<Audio 1..3>` / `voice_references` / `voice_refs`, and `default_character_ref` auto-promotion across `channels.py`, `episode_compiler.py`, `batch_queue.py`, and `dialogue_assembler.py`; fail fast with `RETIRED_VOICE_MODE` on legacy payloads. Keep standalone `platodoom/voice_studio.py` 100% untouched.
  2. **Immutable `ref_id` Registry, Fail-Fast Slot Bijection & Blocklist Deletion (§3.5, B-04, EC-16, EC-17):**
     - Implement immutable `ref_id` registry (`REF_ID_IMMUTABILITY_VIOLATION`) and deterministic per-clip slot table (`1 <= count <= 9` visual refs, `0` audio refs; `MISSING_VISUAL_REFS`, `REF_CONTEXT_OVERFLOW`, `DUPLICATE_CLIP_REF_ID`), preserving manual `start_frame`/`middle_frame`/`end_frame` keyframes in `{Custom Clip Builder}`.
     - Delete both `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` and `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` from `channels.py`. Eliminate ALL silent slot-clamping in `_to_subject_tokens()` and sibling helpers—fail fast with `INVALID_PICTURE_SLOT` / `GHOST_REFERENCE_IMAGE` / `SLOT_SEMANTIC_MISMATCH` / `INVALID_REF2VA_SCHEMA` / `INVALID_SHOT_TIMECODE`.
     - Expand `VALID_EPISODE_MODES` with `"director_chapter"`, enforce `transition_from_previous = "cut"` & `chain_from_previous = false` by default (gating experimental chaining behind `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1`, rejecting unflagged requests with `CHAINING_DISABLED_UNPROVEN`), and delete hardcoded `"Candid handheld view"` fallbacks.
  3. **Stateless Zero-Halo Compilers, Per-Clip Realism LoRA & Universal LLM Wiring (§3.1, §3.5, §3.6.2-§3.6.3, B-02, B-04, B-06, B-08):**
     - Delete all 5 inline LLM system prompt constants from `episode_compiler.py`, `image_prompt_compiler.py`, and `character_swap.py`, loading strictly via `platodoom/prompt_loader.py` (`PROMPT_FILE_MISSING`).
     - Route `episode_compiler.py`, `image_prompt_compiler.py`, and `character_swap.py` through Part 1 `platodoom/llm_providers.py`, deleting all `20s`–`75s` compile timeouts, `DEFAULT_AGY_COMPILER_EFFORT = "medium"`, `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"`, hardcoded `enable_thinking = False`, hardcoded `temperature: 0.3`, and the `agy` suffix+effort crash.
     - Compile every Clip `N` statelessly (`O(1)` prompt envelope, removing `prev_desc[:1400]`, random `camera_styles` draws on Director clips, and `_dialogue_word_pacing_hint()` on Director clips), accepting explicit two-bucket World-Delta context (`already_visible_on_ref` vs `occurs_in_this_shot`) and exposing bounded Tier 1 (`MAX_CLIP_COMPILE_RETRIES = 2`) + Tier 2 (`MAX_DIRECTOR_REPAIR_HOPS = 2`, `CLIP_COMPILE_VALIDATION_EXHAUSTED` HTTP 422) repair hooks.
     - Fix episode-wide `has_talking_clips` downgrade in `channels.py`, `episode_compiler.py`, and `visual_styles.py` to strictly per-clip `realism_lora_active: boolean`: `true` (`r34l1sm` required once in `summary:`) on photorealistic `realism_30step` silent clips, `false` (`r34l1sm` strictly forbidden -> `FORBIDDEN_PROFILE_COMBO`) on talking clips, stylized clips, `base_*`, and `turbo_8step`. Mixed photorealistic chapters keep `realism_30step` at the episode level.
  4. **Atomic 3-Gate Expansion in `image_studio.py` & `Qwen-Image-2.1` Linting (§3.3.1, §3.3.3, B-05, EC-04, EC-11, EC-12):**
     - Atomically expand all 3 gates in `platodoom/image_studio.py`: Gate 1 (`ALLOWED_MEDIA_PROXY_PREFIXES` / `validate_media_proxy_path()` permitting `image_studio/`, `refs/`, `refs/state_variants/<entity_id>/<state_hash>.png`, and strictly `channels/<cid>/sets/<filename>`; rejecting non-set `channels/<cid>/*` with HTTP 403 `FORBIDDEN_MEDIA_PATH` and traversal/control chars with HTTP 400 `INVALID_MEDIA_PATH`); Gate 2 (`derive_reference_source_kind()` aligned identically with `image_prompt_compiler.py`); Gate 3 (`promote_output_to_reference_library()` supporting zero-download `rewriteTo` promotion to `refs/state_variants/<entity_id>/<state_hash>.png` & standard refs with mandatory dual `provenance` + `style_label` metadata verified by `style_label_matches_visual_style()`, failing fast with `MISSING_STYLE_LABEL`).
     - Enforce `lint_qwen_image_prompt()` (`<= 5 ms`): `RATIO_OR_RES_IN_PROMPT`, `SINGLE_EDIT_EXPLICIT_TAG`, `TOO_MANY_REFERENCE_IMAGES`, and `VISION_NOT_SUPPORTED` pre-flight when text-only model is chosen for edits (`refs >= 1`).
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, `platodoom/films_prompts/*.md`, `platodoom/config.py`, `package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/scan-plan-implement-fs050-part{1,3..7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 files and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py` verifying: `0` inline LLM prompts across all 3 compiler modules; `RETIRED_VOICE_MODE` on all legacy video voice payloads while `default_character_ref` attaches cleanly as a pure visual ref; 6-key `voice_profile` validation/drift/off-screen checks; immutable `ref_id` & fail-fast `_to_subject_tokens()` (`INVALID_PICTURE_SLOT`, zero silent clamping); ordinary narrative nouns (`man`, `hands`, `corridor`, `ceiling`) passing with blocklists deleted; stateless `O(1)` clip compilation (`<= 15 ms` `validate_ref2va_prompt()`); mixed silent+talking photorealistic chapter keeping `realism_lora_active: true` on silent clip and `false` on talking clip; `CHAINING_DISABLED_UNPROVEN` without opt-in flag; all 3 expanded `image_studio.py` gates (`403 FORBIDDEN_MEDIA_PATH`, `400 INVALID_MEDIA_PATH`, `MISSING_STYLE_LABEL`, `refs/state_variants/` promotion); `lint_qwen_image_prompt()` (`<= 5 ms`); and keep standalone `voice_studio.py` & updated FS-043/FS-046/FS-047 Part 1 tests 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T170413-604-wzqv/refined-specification.md`, `wayfinder/20261231T170413-604-wzqv/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T170413-604-wzqv/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-050 Part 2 of 7

**Run ID:** `20261231T170413-604-wzqv`  
**Branch:** `agent/architecture-planner-20261231T170413-604-wzqv`  
**Authoritative Spec:** `wayfinder/20261231T170413-604-wzqv/refined-specification.md` (**FS-050 Part 2 of 7 Scope Override ONLY**: `§3.1 [zero inline prompts]`, `§3.3.1`, `§3.3.3`, `§3.4`, `§3.5`, `§3.6.2`–`§3.6.3 [compiler wiring]`, `B-02`–`B-06`, `B-08`, `EC-02`, `EC-04`, `EC-11`–`EC-18`).  
**Codebase Grounding:** `wayfinder/20261231T170413-604-wzqv/codebase-map.md` + direct source inspection of all 9 Part 2 modules and Part 1 foundations (`b7c1cf1`).  
**Domain Vocabulary (`LANGUAGE.md`):** Strictly aligned with `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`.

---

## 1. Executive Architectural Summary & Strict Part 2 Scope Boundaries

Part 2 upgrades the core Ref2VA video domain engine, all three creative LLM compilers (`episode_compiler`, `image_prompt_compiler`, `character_swap`), the atomic 3-gate `image_studio` store, and FIFO batch queue validation on top of merged Part 1 (`platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, 12 externalized `platodoom/films_prompts/*.md`, and 198-entry `RUNTIME_BUNDLE_MANIFEST` parity).

### 1.1 Hard Structural Invariants
1. **Zero New & Zero Deleted Runtime `.py` Files Under `platodoom/`:** Preserves Part 1's exact 198-entry `RUNTIME_BUNDLE_MANIFEST` parity across `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py` without touching any packaging manifest.
2. **Exact 9-File Runtime Ownership Surface + Part 2 Pytest Suites:**

| # | Owned File | Architectural Role in Part 2 |
|---|---|---|
| 1 | `LANGUAGE.md` | Update `{Custom Clip Builder}` to `1..9` visual refs, pure native MiniMax-H3 audio (`0` video voice refs), and universal provider-agnostic LLM compilation. |
| 2 | `platodoom/visual_styles.py` | Dual stylized promotion validator (`MISSING_STYLE_LABEL`), `refs/state_variants/<entity_id>/<state_hash>.png` kind/provenance resolution, retention defaults preserved. |
| 3 | `platodoom/channels.py` | Pure native video audio (`RETIRED_VOICE_MODE` fail-fast, `default_character_ref` pure-visual attach), canonical 6-key `voice_profile` & drift/off-screen validators, immutable `ref_id` registry (`RefRegistry`), fail-fast slot tokenization (zero silent clamping), deletion of `PROHIBITED_FABRICATED_*` blocklists, per-clip `realism_lora_active` (eliminating episode-wide `has_talking_clips` downgrade), `"director_chapter"` mode, `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1` gate (`CHAINING_DISABLED_UNPROVEN`), universal `compiler_backend` (`"auto"` default + `character-swap` legacy key fallback). |
| 4 | `platodoom/episode_compiler.py` | Delete inline system prompt (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`), load `minimax_h3_ref2va.md` via `prompt_loader.load_prompt()`, route all LLM calls through `llm_providers.invoke_llm_structured_json()` with zero arbitrary compile timeouts, add stateless `O(1)` `compile_director_clip()` with two-bucket World-Delta sections + bounded Tier 1 (`<= 2`) & Tier 2 (`<= 2` `04_shot_director`) repair hooks, per-clip `realism_lora_active`, delete `prev_desc[:1400]` / random `camera_styles` on Director clips / `_dialogue_word_pacing_hint()` on Director clips / `"Candid handheld view"` fallback / `agy` suffix+effort crash / `enable_thinking=False`. |
| 5 | `platodoom/image_prompt_compiler.py` | Delete both inline prompts (`QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT`, `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT`), load `qwen_image_2_1_{t2i,edit}.md` via `prompt_loader.load_prompt()`, delete `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` / `DEFAULT_AGY_COMPILER_EFFORT` / `temperature=0.3` / `agy` suffix+effort crash, route through `llm_providers.invoke_llm_structured_json()` with pre-flight `VISION_NOT_SUPPORTED` (`EC-04`) BEFORE GCS download when `n_refs >= 1`, preserve `<= 5 ms` pure-stdlib `lint_qwen_image_prompt()`. |
| 6 | `platodoom/image_studio.py` | Atomically expand all 3 gates: Gate 1 (`ALLOWED_MEDIA_PROXY_PREFIXES` / `validate_media_proxy_path()`), Gate 2 (`derive_reference_source_kind()`), Gate 3 (`promote_output_to_reference_library()` supporting `refs/state_variants/<entity_id>/<state_hash>.png` and atomic zero-download GCS `rewriteTo` persisting dual `provenance` + `style_label` metadata via `gcs._resolve_conflict_write` + `gcs._gcs_request`, requiring ZERO edits to `platodoom/gcs_storage.py`); validate `compiler_backend` via `llm_providers.normalize_provider_spec()`. |
| 7 | `platodoom/character_swap.py` | Delete both inline prompts (`CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT`, `CHARACTER_SWAP_REFINER_SYSTEM_PROMPT`), load `character_swap_{true_replace,refiner}.md` via `prompt_loader.load_prompt()`, delete `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"` / `75s`/`45s`/`20s` timeouts / `temperature=0.2` / `enable_thinking=False`, default backend `"auto"`, route through `llm_providers.invoke_llm_structured_json()` while preserving `< 10 ms` `verbatim` fast path. |
| 8 | `platodoom/batch_queue.py` | Remove active `dialogue_track` lock inspection in `_compute_episode_manifest_metadata()` (preserving `dialogue_lock_active: False` / `dialogue_locked_clip_count: 0` schema keys for deferred callers), fail fast with `RETIRED_VOICE_MODE` (`HTTP 400`) on legacy voice payloads in `enqueue_studio_episode_job()`, `enqueue_website_submission_job()`, and `transition_compiled_job_to_queued()`. |
| 9 | `platodoom/dialogue_assembler.py` | Keep file in place (preserving 198-entry manifest parity and deferred imports); quarantine `assemble_clip_dialogue_track()` and `ensure_episode_dialogue_tracks_assembled()` to fail fast unconditionally with `FilmsValidationError("RETIRED_VOICE_MODE", status_code=400)` while preserving pure-audio helpers (`align_sample_count_800`, `align_wav_32k_to_800_samples`, `probe_audio_file_exact`). |
| Tests | `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py` + migrated `test_fs043_part2`, `test_fs046_part1`, `test_fs047_part1`, targeted `test_fs041_part1` episode-asset line, `test_fs040_part2`, `test_fs042_part1` | Comprehensive runtime verification of all Part 2 invariants while keeping standalone `platodoom/voice_studio.py` 100% untouched and green. |

### 1.2 Strictly Out-of-Scope Boundaries (DO NOT EDIT in Part 2)
Do NOT modify: `platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, `platodoom/films_prompts/*.md`, `platodoom/gcs_storage.py`, `platodoom/config.py`, `package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`.

> **Architectural Decision — Zero Edits to `platodoom/gcs_storage.py`:**  
> `platodoom/gcs_storage.py` is outside Part 2's 9-file ownership list. `ImageStudioGCSStore.promote_output_to_reference_library()` in `platodoom/image_studio.py` achieves **atomic zero-download server-side `rewriteTo` with custom `provenance` + `style_label` metadata** by using a private helper `_rewrite_object_with_metadata(gcs, src_path, dst_path, *, conflict_policy, custom_metadata)` inside `platodoom/image_studio.py`:
> - When `custom_metadata` is `None`/empty (legacy callers passing no provenance/style args): delegates directly to `gcs.copy_or_move_object(src_path, dst_path, delete_source=False, conflict_policy=policy)` for 100% compatibility with existing callers and test doubles (`films.py:33697`, `test_fs037_part1`).
> - When `custom_metadata` is provided: reads `src_meta = gcs.head_object(valid_src)` once (fails fast `404 GCS_NOT_FOUND` if absent), merges `src_meta.get("custom_metadata")` with `custom_metadata`, and executes the official GCS JSON API `POST {api_base}/b/{bucket}/o/{src}/rewriteTo/b/{bucket}/o/{dst}` passing JSON resource body `{"contentType": src_content_type, "metadata": merged_meta}` (`Content-Type: application/json; charset=UTF-8`) inside `gcs._resolve_conflict_write(...)` + `gcs._gcs_request(...)`. Zero image bytes downloaded, zero extra `PATCH` roundtrip, zero edits to `gcs_storage.py`.

### 1.3 Cross-Module Caller Compatibility Matrix (Deferred Parts 3–7 Safety)
Every deferred module continues importing Part 2 symbols cleanly between Part 2 and Parts 3–7:

| Deferred Consumer | Imported Part 2 Symbols | Compatibility Contract Preserved in Part 2 |
|---|---|---|
| `platodoom/voice_studio.py` | `channels`: `CANONICAL_CLIP_NUM_FRAMES`, `CLIP_FPS`, `ChannelGCSStore` (`list_reference_files(category="voices")`), `MAX_AUDIO_UPLOAD_BYTES`, `MAX_VOICE_UPLOAD_BYTES`, `clip_duration_for_frames`, `inspect_audio_payload`, `inspect_voice_audio_payload`, `sanitize_audio_filename`, `clean_voice_label` | **100% UNCHANGED.** Standalone Voice Studio (`refs/voices/*`, `voice_studio/*`) never touches video audio gates. |
| `platodoom/films.py` | `channels`: `VALID_CLIP_VOICE_MODES`, `ROOM_ACOUSTICS_PRESET_SPECS`, `is_dialogue_track_locked`, `resolve_clip_voice_mode`, `resolve_effective_clip_dialogue_mode`, `resolve_effective_render_profile_for_style(..., has_talking_clips=..., has_precision_override=...)`, `evaluate_clip_recompile_status`, `ChannelGCSStore`; `dialogue_assembler`: `assemble_clip_dialogue_track`; `episode_compiler`: `get_compiler_capabilities`, `compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`; `image_prompt_compiler`: `get_image_compiler_backends_status`, `lint_qwen_image_prompt`, `compile_qwen_image_prompt`, `resolve_compiler_canvas_dimensions`; `image_studio`: `ImageStudioGCSStore.promote_output_to_reference_library`; `character_swap`: `compile_character_swap_prompt` | All symbol names and optional backward-compatible kwargs (`has_talking_clips`, `has_precision_override`, `timeout_sec`, `enforce_appearance_neutrality`, `operator_text`) remain accepted; `has_talking_clips` and `timeout_sec` are accepted as clean no-ops; `get_compiler_capabilities()` and `get_image_compiler_backends_status()` keep legacy `backends["agy-local"|"gemini"|"qwen3.8-27b"]` keys alongside new `"auto"` default and universal `providers` map; `promote_output_to_reference_library()` new provenance/state-variant kwargs are strictly optional. |
| `platodoom/films_colab.py` | `channels`: `is_dialogue_track_locked`, `resolve_clip_voice_mode`, `resolve_room_acoustics_preset`, `has_explicit_spoken_dialogue_input`, `validate_episode_manifest`; `dialogue_assembler`: `ensure_episode_dialogue_tracks_assembled` | All imports remain valid; pure native manifests skip `dialogue_assembler` completely; any locked `dialogue_track` fails fast with `RETIRED_VOICE_MODE`. |
| `platodoom/web_api.py` & `platodoom/gemini_compiler.py` | `channels`: `validate_clip_reference_caps`, `resolve_effective_render_profile_for_style`, `validate_episode_manifest`; `episode_compiler`: `compile_single_custom_clip`, `_extract_json_object_from_text`; `character_swap`: `compile_character_swap_prompt`; `batch_queue`: `enqueue_website_submission_job`, `transition_compiled_job_to_queued` | Preserve `_extract_json_object_from_text`, accepted optional `timeout_sec` no-op on `compile_single_custom_clip` and `compile_character_swap_prompt`, and stable dict keys on `_compute_episode_manifest_metadata`. |

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 Layered Architecture Overview

```mermaid
flowchart TD
    subgraph L0["Layer 0: Read-Only Part 1 Foundations (Untouched)"]
        PL["platodoom/prompt_loader.py\nload_prompt() -> disk .md\nPROMPT_FILE_MISSING"]
        MD["platodoom/films_prompts/*.md\nminimax_h3_ref2va.md\nqwen_image_2_1_{t2i,edit}.md\ncharacter_swap_{true_replace,refiner}.md"]
        LLM["platodoom/llm_providers.py\nnormalize_provider_spec() / resolve_provider()\nprobe_model_capabilities() / validate_preflight_capabilities()\ninvoke_llm_structured_json() / CancellationToken"]
        GCS["platodoom/gcs_storage.py\nFilmsGCSStore (_gcs_request, _resolve_conflict_write)"]
        PL --> MD
    end

    subgraph L1["Layer 1: Domain Governance & Provenance"]
        LANG["LANGUAGE.md\nCustom Clip Builder pure-native taxonomy"]
        VS["platodoom/visual_styles.py\nvalidate_stylized_promotion_provenance()\nstyle_label_matches_visual_style()\nresolve_effective_clip_provenance()"]
        CH["platodoom/channels.py\nassert_pure_native_video_audio() / RETIRED_VOICE_MODE\nvalidate_voice_profile() + drift + off-screen\nRefRegistry / fail-fast _to_subject_tokens()\nresolve_clip_realism_lora_active()\nassert_chaining_allowed() / CHAINING_DISABLED_UNPROVEN\nvalidate_ref2va_prompt() / validate_episode_manifest()"]
        CH --> VS
        CH --> LLM
    end

    subgraph L2["Layer 2: Stateless Zero-Halo & Multimodal Compilers"]
        EC["platodoom/episode_compiler.py\ncompile_director_clip() [O(1) stateless + Tier 1/2 repair]\ncompile_single_custom_clip() / compile_episode_prompts()\nreroll_single_clip() / compile_verbatim_episode()"]
        IPC["platodoom/image_prompt_compiler.py\nlint_qwen_image_prompt() [<= 5 ms stdlib]\npre-flight VISION_NOT_SUPPORTED before GCS fetch\ncompile_qwen_image_prompt() [0 timeouts]"]
        CS["platodoom/character_swap.py\ncompile_character_swap_prompt()\nverbatim [< 10 ms] | true_replace | meld"]
        EC --> PL
        EC --> LLM
        EC --> CH
        EC --> VS
        IPC --> PL
        IPC --> LLM
        CS --> PL
        CS --> LLM
    end

    subgraph L3["Layer 3: Atomic Image Gates, Batch Queue & Legacy Quarantine"]
        IS["platodoom/image_studio.py\nGate 1: validate_media_proxy_path()\nGate 2: derive_reference_source_kind()\nGate 3: promote_output_to_reference_library()\n(state_variants + atomic rewriteTo metadata)"]
        BQ["platodoom/batch_queue.py\nRETIRED_VOICE_MODE enqueue/transition gates\n_compute_episode_manifest_metadata()"]
        DA["platodoom/dialogue_assembler.py\nRETIRED_VOICE_MODE fail-fast quarantine\n(pure WAV helpers preserved)"]
        IPC --> IS
        IS --> VS
        IS --> LLM
        IS --> GCS
        BQ --> CH
        BQ --> GCS
        DA --> CH
    end
```

### 2.2 End-to-End Pipeline Flows

#### Flow A: Pure Native MiniMax-H3 Video Compilation & Episode Publish (`channels.py` + `episode_compiler.py` + `batch_queue.py`)
1. **Input Sanitization & Pre-LLM Fail-Fast Gates (`0` LLM calls, `0` GCS calls):**
   - `assert_pure_native_video_audio()` rejects any `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, any non-empty `voice_swap`, `voice_references`, `voice_refs`, `assets.voices`, locked `dialogue_track`, or `<Audio N>` token with `FilmsValidationError("RETIRED_VOICE_MODE", status_code=400)`.
   - Character references carrying legacy Voice Studio `voice_id` or `default_character_ref` metadata are NEVER promoted to `voice_swap` or `dialogue_allowed`; they bind cleanly as pure visual references (`EC-14`).
   - `assert_chaining_allowed()` defaults `transition_from_previous` to `"cut"` and `chain_from_previous` to `False`; any `"chain"` / `chain_from_previous=True` request without `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1` fails fast with `CHAINING_DISABLED_UNPROVEN` (`HTTP 400`, `EC-16`).
   - `validate_clip_reference_caps()` enforces `1 <= len(visual_refs) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`) and `0` voice refs (`RETIRED_VOICE_MODE`).
   - `RefRegistry` validates globally unique immutable `ref_id -> object_path` mappings (`REF_ID_IMMUTABILITY_VIOLATION`), zero duplicate `ref_id` within a clip (`DUPLICATE_CLIP_REF_ID`), and zero simultaneous `v0_base` + state-variant binding for the same `entity_id` in one clip (`SIMULTANEOUS_BASE_AND_VARIANT_REF`, `EC-11`).
   - `validate_clip_speaker_bindings()` validates every speaking entity's canonical 6-key JSON `voice_profile` (`MISSING_VOICE_PROFILE`, `INVALID_VOICE_PROFILE`), checks cross-cut/cross-chapter immutability (`VOICE_PROFILE_DRIFT`), rejects `appears_visually: false` entities in `visible_asset_ids` / visual `references` (`NON_VISUAL_ENTITY_IN_FRAME`), and rejects `set`/`style` on-screen speaker assignments (`INVALID_SPEAKER_SLOT_KIND`, `EC-15`).
2. **Per-Clip Realism LoRA Resolution (`EC-17`):**
   - `resolve_effective_render_profile_for_style()` keeps `realism_30step` intact at the episode level on mixed photorealistic chapters (removing the legacy episode-wide `has_talking_clips` downgrade while still switching stylized episodes to `base_20step`/`base_30step`).
   - Each clip computes `realism_lora_active: bool = resolve_clip_realism_lora_active(render_profile, visual_style=..., dialogue_mode=..., has_spoken_dialogue=...)`:
     - `True` ONLY when `not is_stylized` AND `render_profile["use_realism_lora"] is True` AND clip is silent (`dialogue_mode == "non_verbal_only"` and `0` spoken turns / `0` `<d>` tags). Emits `r34l1sm` once in `summary:`.
     - `False` on talking clips (`dialogue_allowed` or `>= 1` spoken turn / `<d>` tag), stylized clips, `base_*`, and `turbo_8step`. Forbids `r34l1sm` everywhere (`FORBIDDEN_PROFILE_COMBO`).
3. **Stateless `O(1)` Prompt Construction & Universal LLM Execution:**
   - Dynamically loads `system_prompt = load_prompt("minimax_h3_ref2va.md", env=eff_env)` from disk on every call (`PROMPT_FILE_MISSING` fail-fast).
   - Builds a fresh stateless `user_prompt` (`<= 12 KiB` typical, zero `prev_desc[:1400]`, zero random `camera_styles` draws on Director clips, zero `_dialogue_word_pacing_hint()` on Director clips, zero `"Candid handheld view"` fallback) containing explicit `ALREADY VISIBLE ON ATTACHED REFERENCE:` vs `OCCURS IN THIS SHOT:` World-Delta buckets and clip-local `SPEAKER VOICE PROFILES:` (exact 6-key JSON).
   - Invokes `llm_providers.invoke_llm_structured_json()` with `backend="auto"` default, zero arbitrary compile wall-clock timeouts (`read_timeout_sec=None`), `cancel_token`, and full 3-tier thinking support.
4. **Fail-Fast Structural Assembly, Validation (`<= 15 ms`) & Bounded Tier 1/Tier 2 Repair:**
   - `format_ref2va_prompt()` validates every `<Picture K>`, `<Subject S>`, `<Set M>`, `<Item M>` token fail-fast (`INVALID_PICTURE_SLOT`; zero silent clamping to `"another character"`, `""`, or slot `0`) and rejects `<Audio N>` (`RETIRED_VOICE_MODE`).
   - `validate_ref2va_prompt()` enforces 6-section schema, independent `<Picture 1..K>` / `<Subject 1..S>` bijection, locked retention markers, `[Shot N] At MM:SS.mmm` monotonicity, `<d>[Language] ...</d>` syntax (against MiniMax-H3's 11 stable languages), `INVALID_SPEAKER_SLOT_KIND`, and per-clip `realism_lora_active` (`FORBIDDEN_PROFILE_COMBO`) with BOTH `PROHIBITED_FABRICATED_*` lexical blocklists deleted so ordinary narrative nouns (`man`, `woman`, `hands`, `hair`, `corridor`, `hallway`, `ceiling`, `fluorescent`) pass cleanly (`EC-17`).
   - On validation failure in `compile_director_clip()`, runs up to `MAX_CLIP_COMPILE_RETRIES = 2` fresh stateless retries with deterministic diagnostic feedback; on upstream shot-spec defects or exhausted Tier 1 retries, emits a structured `DirectorRepairTicket` to `director_repair_fn` (`04_shot_director`) up to `MAX_DIRECTOR_REPAIR_HOPS = 2`, failing fast with `FilmsError("CLIP_COMPILE_VALIDATION_EXHAUSTED", status_code=422)` when exhausted.
5. **GCS Manifest Publish & FIFO Batch Queue Enqueue:**
   - `ChannelGCSStore.publish_episode_manifest()` calls `validate_episode_manifest(..., strict_profile=True, reject_stale_clips=True)` and `validate_episode_assets_on_gcs()` (verifying only visual refs—including `refs/state_variants/<entity_id>/<state_hash>.png`—and optional music, with zero `dialogue_assembler` and zero `voice_studio` video calls).
   - `batch_queue.enqueue_studio_episode_job()`, `enqueue_website_submission_job()`, and `transition_compiled_job_to_queued()` reject any retired voice payload with `RETIRED_VOICE_MODE` (`HTTP 400`) before touching GCS.

#### Flow B: `Qwen-Image-2.1` Linting, Vision Pre-Flight & Multimodal Compilation (`image_prompt_compiler.py`)
1. `lint_qwen_image_prompt(prompt, reference_count)` executes in `<= 5 ms` pure stdlib: validates `0 <= reference_count <= 10` (`TOO_MANY_REFERENCE_IMAGES` when `> 10`), detects `SPACED_IMAGE_TAG`, `OUT_OF_RANGE_IMAGE_TAG`, `UNREFERENCED_MULTI_REF_SLOTS`, `SINGLE_EDIT_EXPLICIT_TAG`, and `RATIO_OR_RES_IN_PROMPT` (ignoring straight double-quoted `"..."` visible text).
2. `compile_qwen_image_prompt()` validates inputs fail-fast (`EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES`, `INVALID_RESOLUTION_TIER`, backend via `llm_providers.normalize_provider_spec()`), resolves `system_prompt = load_prompt("qwen_image_2_1_t2i.md" if n_refs == 0 else "qwen_image_2_1_edit.md", env=eff_env)` dynamically (`PROMPT_FILE_MISSING` fail-fast).
3. **Pre-Flight Vision Gate Before GCS Download (`EC-04`):** When `n_refs >= 1` and routing via `llm_providers` (no legacy `agy_runner_fn`/`genai_client_fn` bypass), resolves provider & probes cached capabilities via `resolve_provider()` + `probe_model_capabilities()` + `validate_preflight_capabilities(..., has_images=True)` BEFORE calling `_stage_references_for_compilation()`. Text-only models fail fast with `VISION_NOT_SUPPORTED` (`HTTP 422`) in `0` GCS downloads and never strip pixels to compile blind.
4. Stages `1..10` unique GCS refs concurrently (`<= 4` workers) via `image_studio.validate_media_proxy_path()` + `derive_reference_source_kind()` (now accepting `channels/<cid>/sets/<filename>` and `refs/state_variants/<entity_id>/<state_hash>.png`), downscales `> 1,048,576 px` into an isolated `0o700` temp dir with unconditional `try/finally` cleanup.
5. Invokes `llm_providers.invoke_llm_structured_json()` with `images=[{"path": staged_path, "mime_type": mime_type}, ...]`, zero compile wall-clock timeouts (deleting `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0`), zero hardcoded `temperature=0.3`, zero `DEFAULT_AGY_COMPILER_EFFORT`, and `cancel_token` propagation. Executes up to `MAX_COMPILE_REPAIR_RETRIES = 1` structural repair retry, applies idempotent RGBA wrapping, and resolves deterministic multiple-of-32 `recommended_dimensions`.

#### Flow C: Atomic 3-Gate Image Studio Expansion & Zero-Download Promotion (`image_studio.py` + `visual_styles.py`)
1. **Gate 1 (`validate_media_proxy_path`):** Permits `image_studio/<...>`, `refs/<...>` (including `refs/state_variants/<entity_id>/<state_hash>.png`), and strictly 4-segment `channels/<cid>/sets/<filename>` where `<cid>` matches `CHANNEL_ID_RE`. Rejects non-set `channels/<cid>/*` (including `channels/<cid>/sets/nested/x.png`, `episodes/...`, `channel.json`, `episode.mp4`) with `FilmsError("FORBIDDEN_MEDIA_PATH", status_code=403)` and traversal/control chars with `FilmsValidationError("INVALID_MEDIA_PATH", status_code=400)`.
2. **Gate 2 (`derive_reference_source_kind`):** Maps `refs/...` and `channels/<cid>/sets/<filename>` identically to `"library_ref"`, `image_studio/uploads/...` to `"studio_upload"`, and `image_studio/jobs/...` to `"job_output"`. Shared directly by `image_prompt_compiler.py`.
3. **Gate 3 (`promote_output_to_reference_library`):** Supports `category` in `("people", "scenes", "assets", "styles", "state_variants")`. For `"state_variants"`, validates `entity_id` (`^[a-z0-9][a-z0-9_-]{0,79}$`), hex `state_hash` (`^[0-9a-f]{8,64}$`), and `.png` extension -> `refs/state_variants/<entity_id>/<state_hash>.png`. Validates dual provenance via `visual_styles.validate_stylized_promotion_provenance()` BEFORE calling GCS `rewriteTo` (`MISSING_STYLE_LABEL` HTTP 400 if stylized without matching non-empty `style_label`, `EC-12`), then atomically copies server-side via `_rewrite_object_with_metadata()` persisting `{"provenance": ..., "style_label": ...}` in GCS custom metadata with `0` local image-byte downloads.

#### Flow D: Character Swap V1.5 Compilation (`character_swap.py`)
1. `verbatim` fast path executes in `< 10 ms` with `0` LLM calls and `0` disk prompt reads.
2. `true_replace` and `meld` dynamically load `load_prompt("character_swap_true_replace.md", env=eff_env)` or `load_prompt("character_swap_refiner.md", env=eff_env)` (`PROMPT_FILE_MISSING` fail-fast).
3. Defaults `backend` to `"auto"`, validates via `llm_providers.normalize_provider_spec()`, routes through `llm_providers.invoke_llm_structured_json()` with zero arbitrary timeouts (deleting `75s`/`45s`/`20s`, `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"`, `temperature=0.2`, `enable_thinking=False`), preserving `r34l1sm` prohibition and warm Colab lease wrapping when `preset == "colab_supervisor"`.

---

## 3. First-Principles Performance, Memory & Error-Budget Modeling

### 3.1 Physical & Algorithmic Budgets (`RULE[user_global]`)

| Operation | Complexity / Physical Cost | Mandatory Target | Architectural Mechanism |
|---|---|---|---|
| `prompt_loader.load_prompt()` | `O(file_size)` (`<= 8 KiB` single local `read_text`) | `< 1 ms` per call; `< 5 ms` cold import | Zero caching (live edits immediately visible); zero inline fallback (`PROMPT_FILE_MISSING`). |
| `channels.validate_ref2va_prompt()` | `O(|prompt| + |refs|)` precompiled regexes, 0 I/O | `<= 15 ms` / clip | Single-pass section parse, slot bijection, timecode monotonicity, `<d>` tag balance; both `PROHIBITED_FABRICATED_*` loops deleted. |
| `image_prompt_compiler.lint_qwen_image_prompt()` | `O(|prompt|)` pure stdlib regexes, 0 I/O | `<= 5 ms` | Quote stripping + single regex scan over tag/ratio patterns. |
| Stateless Director clip user prompt | `O(1)` per clip (independent of chapter/book length) | `<= 12 KiB` typical | Zero `prev_desc[:1400]`, zero full-episode reference pools, clip-local `SPEAKER VOICE PROFILES` & 2-bucket World Deltas only. |
| Text-only model vision rejection (`EC-04`) | `0` GCS downloads (`<= 250 MiB` saved), `0` PIL work | `< 5 ms` (cached) / `<= 10 s` (probe) | Pre-flight `validate_preflight_capabilities(..., has_images=True)` BEFORE `_stage_references_for_compilation()`. |
| `image_studio.promote_output_to_reference_library()` | `0` image bytes downloaded; `1` `head_object` + `1` `rewriteTo` POST | `2` metadata RTTs (`0` media transfer) | GCS `rewriteTo` JSON resource body sets `metadata` atomically in single server-side copy. |
| LLM compile calls (all 3 compilers) | Unbounded generation read; TCP connect `<= 10 s`; cancel reap `<= 5 s` | `0` arbitrary kill timers | `llm_providers.invoke_llm_structured_json()` (`read_timeout_sec=None`, `CancellationToken` POSIX PGID kill). |
| Cold module imports | Lazy imports for heavy deps (`PIL`, `curation`) | `<= 500 ms` | Pure stdlib module tops across all Part 2 files. |

### 3.2 Canonical Part 2 Error-Code Contract Matrix

| Error Code | HTTP | Owning Module(s) | Deterministic Trigger Condition |
|---|---:|---|---|
| `PROMPT_FILE_MISSING` | 500 | `prompt_loader` (called by all 3 compilers) | Missing, unreadable, empty, or frontmatter-bearing `.md` file in `platodoom/films_prompts/`. |
| `RETIRED_VOICE_MODE` | 400 | `channels`, `episode_compiler`, `batch_queue`, `dialogue_assembler` | Any `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, non-empty `voice_swap` / `voice_references` / `voice_refs` / `assets.voices`, locked `dialogue_track`, `<Audio N>` token, or call to `assemble_clip_dialogue_track` / `ensure_episode_dialogue_tracks_assembled`. |
| `MISSING_VOICE_PROFILE` | 400 | `channels`, `episode_compiler` | Speaking entity has `None` / empty `voice_profile` when `required=True`. |
| `INVALID_VOICE_PROFILE` | 400 | `channels`, `episode_compiler` | `voice_profile` missing/extra keys (must be exact 6 keys), non-string value, `language` outside 11 MiniMax-H3 languages, or empty `pitch`/`timbre`/`pace`/`cadence`. |
| `VOICE_PROFILE_DRIFT` | 400 | `channels`, `episode_compiler` | Any 6-key field mutation between an entity's locked `voice_profile` and a subsequent cut/chapter candidate. |
| `NON_VISUAL_ENTITY_IN_FRAME` | 400 | `channels`, `episode_compiler` | Entity with `appears_visually: false` appears in `visible_asset_ids` or clip visual `references`. |
| `INVALID_SPEAKER_SLOT_KIND` | 400 | `channels`, `episode_compiler` | On-screen speaker binding `<Subject s> (Sx)` points to a `set` or `style` visual slot. |
| `REF_ID_IMMUTABILITY_VIOLATION` | 400 | `channels`, `episode_compiler` | Existing `ref_id` bound to a different `object_path` within `RefRegistry` or manifest. |
| `DUPLICATE_CLIP_REF_ID` | 400 | `channels`, `episode_compiler` | Same `ref_id` (or identical `object_path` when `ref_id` absent) attached twice in one clip's `references`. |
| `SIMULTANEOUS_BASE_AND_VARIANT_REF` | 400 | `channels`, `episode_compiler` | Same `entity_id` bound as both `v0_base` (`state_hash` absent) and a `refs/state_variants/<entity_id>/...` variant in the same clip (`EC-11`). |
| `MISSING_VISUAL_REFS` | 400 | `channels`, `episode_compiler` | Clip has `0` visual references. |
| `REF_CONTEXT_OVERFLOW` | 400 | `channels`, `episode_compiler` | Clip has `> 9` visual references. |
| `INVALID_PICTURE_SLOT` | 400 | `channels`, `episode_compiler` | Any out-of-range `<Picture K>`, `<Subject S>`, `<Set M>`, or `<Item M>` token in `format_ref2va_prompt()`, `validate_ref2va_prompt()`, `normalize_clip_picture_tokens()`, or `_adapt_scenario_for_attached_refs()` (zero silent clamping). |
| `GHOST_REFERENCE_IMAGE` | 400 | `channels` | Attached `<Picture k>` / `<Subject s>` omitted from `subject_definitions:` or scene body (`summary:` + `detailed_description:`). |
| `SLOT_SEMANTIC_MISMATCH` | 400 | `channels` | `retention_analysis:` marker contradicts locked visual retention marker for slot. |
| `INVALID_REF2VA_SCHEMA` | 400 | `channels` | Missing/misordered 6 headers, `(Sx)` in `retention_analysis:`, missing `style_opening`, invalid task tags, or malformed retention line. |
| `INVALID_SHOT_TIMECODE` | 400 | `channels` | Non-sequential `[Shot N]` or non-monotonic / out-of-bounds `At MM:SS.mmm`. |
| `FORBIDDEN_PROFILE_COMBO` | 400 | `channels`, `episode_compiler` | `r34l1sm` present when `realism_lora_active is False` (talking clip, stylized clip, `base_*`, `turbo_8step`), or `r34l1sm` missing from `summary:` when `realism_lora_active is True`. |
| `CHAINING_DISABLED_UNPROVEN` | 400 | `channels`, `episode_compiler` | `chain_from_previous=True` or `transition_from_previous="chain"` when `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING != "1"`. |
| `CLIP_COMPILE_VALIDATION_EXHAUSTED` | 422 | `episode_compiler` | Bounded Tier 1 (`MAX_CLIP_COMPILE_RETRIES = 2`) and Tier 2 (`MAX_DIRECTOR_REPAIR_HOPS = 2`) validation/repair loops exhausted. |
| `FORBIDDEN_MEDIA_PATH` | 403 | `image_studio` | Syntactically safe GCS path outside `image_studio/`, `refs/`, and 4-segment `channels/<cid>/sets/<filename>` (e.g., `channels/<cid>/episode.mp4`, `channels/<cid>/sets/sub/x.png`). |
| `INVALID_MEDIA_PATH` | 400 | `image_studio` | Empty path, traversal (`..`, `.`), backslash, leading/trailing `/`, `//`, or ASCII control characters. |
| `MISSING_STYLE_LABEL` | 400 | `visual_styles`, `image_studio` | Stylized promotion (`provenance == "stylized"` or `visual_style.is_stylized == True`) missing non-empty `style_label` or failing `style_label_matches_visual_style()`. |
| `TOO_MANY_REFERENCE_IMAGES` | 400 | `image_prompt_compiler` | `reference_count > 10` in `lint_qwen_image_prompt()` or `compile_qwen_image_prompt()`. |
| `VISION_NOT_SUPPORTED` | 422 | `llm_providers` -> `image_prompt_compiler` | Text-only model selected for `Qwen-Image-2.1` edit (`n_refs >= 1`). |
| `NO_LLM_COMPILER_CONFIGURED` / `UNSUPPORTED_THINKING_EFFORT` / `THINKING_PARAM_REJECTED_BY_PROVIDER` / `COMPLETION_TRUNCATED_LENGTH` / `LLM_REQUEST_CANCELLED` | 503/400/422/502/499 | `llm_providers` -> all 3 compilers | Preserved verbatim with original `.code` and `.status_code` via `FilmsError` wrapper and secret scrubbing. |

---

## 4. Discrete Modules, Data Structures & Function Responsibilities

### 4.1 `LANGUAGE.md`
- **Edit (`L44`):** Update `{Custom Clip Builder}` definition to:
  > The seed-bank-free mode inside `platodoom films` Ref2VA Episode Studio allowing independent `1..N` clip creation (select per-clip refs within `1..9` visual refs and pure native MiniMax-H3 audio with `0` video voice refs -> describe situation -> compile via the universal provider-agnostic LLM registry with zero `craft-lookup` dependency -> repeat independently).

---

### 4.2 `platodoom/visual_styles.py`
1. **Update `_infer_ref_kind(ref: Mapping[str, Any]) -> str` (`L817`):**
   - Continue prioritizing explicit `raw_k in ("person", "prop", "weapon", "vehicle", "set", "style")` so `refs/state_variants/<entity_id>/<state_hash>.png` records carrying explicit `kind` resolve deterministically without defaulting to `"set"`.
   - Also recognize `raw_cat == "scenes"` -> `"set"`, and `raw_sub in ("props", "weapons", "vehicles")` -> mapped asset kind.
2. **Add `validate_stylized_promotion_provenance(provenance: Any = None, style_label: Any = None, *, visual_style: Optional[Mapping[str, Any]] = None) -> Tuple[str, str]`:**
   - **Inputs:** optional `provenance` (`"stylized"` / `"raw_photo"` / `None`), optional `style_label`, optional resolved `visual_style` dict.
   - **Logic:**
     - Determine `is_stylized_channel = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))`.
     - Normalize via `normalize_reference_provenance(provenance, style_label=style_label)`.
     - If `is_stylized_channel` OR normalized `prov == "stylized"`:
       - Require non-empty cleaned `style_label`; otherwise raise `ValueError("MISSING_STYLE_LABEL: Stylized promotion requires a non-empty style_label.")`.
       - When `is_stylized_channel` is `True`, verify `style_label_matches_visual_style(clean_label, visual_style) is True`; otherwise raise `ValueError(f"MISSING_STYLE_LABEL: style_label '{clean_label}' does not match active visual_style.")`.
       - Return `("stylized", clean_label)`.
     - Otherwise return `("raw_photo", "")`.
   - **Callers:** `image_studio.promote_output_to_reference_library()` (converting `ValueError` to `FilmsValidationError("MISSING_STYLE_LABEL", ..., status_code=400)`), and `channels.RefRegistry`.
3. **Preserve Unchanged:** `resolve_effective_clip_provenance()`, `resolve_effective_visual_retention()`, `style_label_matches_visual_style()`, `resolve_ref_image_size()`, `validate_ref_image_max_edge_px()`, and all `person`/`set` -> `fully_preserved`, `style` -> `attribute_transfer`, `<= 1536 px` defaults.

---

### 4.3 `platodoom/channels.py`

#### A. Constants Deleted, Modified & Added
- **DELETE:**
  - `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L249-267`)
  - `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` (`L268-289`)
  - `find_fabricated_anatomy_terms()` (`L4040-4109`)
  - `find_fabricated_set_architecture_terms()` (`L4110-4179`)
- **MODIFY:**
  - `MAX_VOICE_REFS_PER_CLIP: int = 0` (`L148`)
  - `MAX_MIXED_REFS_PER_CLIP: int = MAX_REFS_PER_CLIP` (`9`)
  - `VALID_CLIP_VOICE_MODES: Tuple[str, ...] = ("native",)` (`L204`)
  - `VALID_EPISODE_MODES: Tuple[str, ...] = ("custom_clip_builder", "multi_scenario_montage", "continuous_narrative", "director_chapter")` (`L370`)
  - `DEFAULT_COMPILER_BACKEND: str = "auto"` (`L401`)
  - `VALID_COMPILER_BACKENDS` — keep tuple listing canonical aliases (`"auto"`, `"agy-local"`, `"hf_router"`, `"openai_compat"`, `"anthropic"`, `"gemini"`, `"claude_cli"`, `"codex_cli"`, `"gemini_cli"`, `"qwen3.8-27b"`, ...) AND validate dynamically via `validate_compiler_backend_name()` delegating to `platodoom.llm_providers.normalize_provider_spec()`.
- **ADD:**
  - `RETIRED_CLIP_VOICE_MODES: Tuple[str, ...] = ("voice_swap", "precision_override", "legacy_timbre")`
  - `VALID_TRANSITION_MODES: Tuple[str, ...] = ("cut", "chain")`
  - `EXPERIMENTAL_CHAINING_ENV_VAR: str = "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING"`
  - `VOICE_PROFILE_REQUIRED_KEYS: Tuple[str, ...] = ("language", "pitch", "timbre", "pace", "cadence", "accent")`
  - `MINIMAX_STABLE_VOICE_LANGUAGES: Tuple[str, ...] = SUPPORTED_VOICE_LANGUAGES` (exact 11 languages)
  - `REF_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$")`
  - `STATE_VARIANT_PATH_RE = re.compile(r"^refs/state_variants/([a-z0-9][a-z0-9_-]{0,79})/([0-9a-f]{8,64})\.png$")`

#### B. Canonical Data Structures & New Functions
1. **`assert_pure_native_video_audio(*, voice_mode=None, voice_swap=None, voice_references=None, voice_refs=None, voices=None, dialogue_track=None, prompt_texts=(), clip_index=None) -> str`**
   - Checks in strict fail-fast order; raises `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` on:
     - `voice_mode` stripped/lowered in `RETIRED_CLIP_VOICE_MODES`
     - `voice_swap` is a non-empty `Mapping` or truthy non-None value
     - `voice_references` / `voice_refs` / `voices` is a non-empty sequence
     - `is_dialogue_track_locked(dialogue_track)` or (`isinstance(dialogue_track, Mapping)` and non-empty `dialogue_track.get("lines")`)
     - Any string in `prompt_texts` matches `_AUDIO_TOKEN_RE` (`<Audio N>`)
   - Returns `"native"`.
   - **Invariant (`EC-14`):** NEVER inspects `ref.get("voice_id")` or `ref.get("default_character_ref")` on visual character refs.
2. **`validate_voice_profile(raw_profile: Any, *, required: bool = True, entity_id: Optional[str] = None) -> Optional[Dict[str, str]]`**
   - `None` -> returns `None` if `not required`, else raises `FilmsValidationError("MISSING_VOICE_PROFILE", status_code=400)`.
   - Must be `Mapping`; empty dict -> `MISSING_VOICE_PROFILE` (`400`).
   - Exact key set `set(raw_profile.keys()) == set(VOICE_PROFILE_REQUIRED_KEYS)`; missing or extra keys -> `INVALID_VOICE_PROFILE` (`400`).
   - All 6 values must be `str` (reject `None`, `bool`, `int`, `list`, `dict` -> `INVALID_VOICE_PROFILE`).
   - `language`: match case-insensitively against `MINIMAX_STABLE_VOICE_LANGUAGES` (11 exact languages) and return canonical Title-case name; unknown/empty -> `INVALID_VOICE_PROFILE`.
   - `pitch`, `timbre`, `pace`, `cadence`: stripped string MUST be non-empty -> `INVALID_VOICE_PROFILE` if blank.
   - `accent`: stripped string (may be `""`).
   - Returns normalized 6-key `Dict[str, str]`.
3. **`validate_voice_profile_immutability(existing_profile: Mapping[str, Any], candidate_profile: Mapping[str, Any], *, entity_id: Optional[str] = None) -> Dict[str, str]`**
   - Validates both via `validate_voice_profile(..., required=True)` and compares exact normalized 6-key dicts.
   - Any mismatch raises `FilmsValidationError("VOICE_PROFILE_DRIFT", ..., status_code=400, details={"entity_id": entity_id, "diff_keys": [...]})`.
4. **`validate_clip_speaker_bindings(speakers: Sequence[Mapping[str, Any]], *, visual_references: Sequence[Mapping[str, Any]], locked_voice_profiles: Optional[Mapping[str, Mapping[str, Any]]] = None, clip_index: Optional[int] = None) -> Dict[str, Dict[str, Any]]`**
   - Builds `layout = compute_visual_slot_layout(visual_references)` and index of attached `entity_id`s / `ref_id`s / `subject_slot`s.
   - For each speaker entry `{entity_id, voice_profile, appears_visually, subject_slot?, on_screen?}`:
     - If `appears_visually is False` AND `entity_id` is present in `visual_references` -> raise `FilmsValidationError("NON_VISUAL_ENTITY_IN_FRAME", status_code=400)`.
     - Validate `voice_profile` via `validate_voice_profile(..., required=True)`.
     - If `locked_voice_profiles` contains `entity_id`, run `validate_voice_profile_immutability(...)` (`VOICE_PROFILE_DRIFT`).
     - If on-screen (`appears_visually is not False` and `subject_slot is not None`), check slot `kind` in `layout`; if `kind in ("set", "style")` -> raise `FilmsValidationError("INVALID_SPEAKER_SLOT_KIND", status_code=400)`.
   - Returns normalized `Dict[entity_id, speaker_record]`.
5. **`format_voice_profile_prose(voice_profile: Mapping[str, str]) -> str` & `format_offscreen_voiceover_line(speaker_id: str, voice_profile: Mapping[str, str], spoken_text: str, *, delivery: str = "") -> str`**
   - Deterministic acoustic prose renderer (`{pitch}, {timbre}, {pace}, {cadence}` + optional `, {accent} accent`) and canonical off-screen sentence:
     `Off-screen speaker ({speaker_id}), {acoustic_prose}{delivery_part}, says in an off-screen voiceover: <d>[{language}] {canon_text}</d> while on-screen characters' lips remain closed.`
6. **`class RefRegistry` & `validate_ref_id_registry(references_or_clips, *, existing_registry=None, visual_style=None) -> RefRegistry`**
   - Holds `entries: Dict[str, Dict[str, Any]]` keyed by immutable `ref_id` with canonical schema:
     ```python
     {
         "ref_id": str,               # globally unique immutable ID
         "object_path": str,          # strictly under refs/ or channels/<cid>/sets/
         "gcs_uri": Optional[str],
         "generation": Optional[str],
         "kind": str,                 # person | set | prop | weapon | vehicle | style
         "frame_role": str,           # reference | start_frame | middle_frame | end_frame
         "provenance": str,           # raw_photo | stylized | style
         "style_label": str,
         "entity_id": Optional[str],
         "state_hash": Optional[str], # 8..64 lowercase hex if state_variant else None
         "active_deltas": Dict[str, str],
         "retention_mode": str,
     }
     ```
   - `register(ref_entry)`:
     - Validates `object_path` starts with `refs/` or `channels/<cid>/sets/` (validates `STATE_VARIANT_PATH_RE` when under `refs/state_variants/`).
     - If `ref_id` already exists with a different `object_path` -> raises `FilmsValidationError("REF_ID_IMMUTABILITY_VIOLATION", status_code=400)`.
   - `validate_clip_refs(clip_refs, *, clip_index=None)`:
     - Checks `1 <= len(clip_refs) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`).
     - Rejects duplicate `ref_id` (or duplicate `object_path` if `ref_id` unset) within a clip -> `FilmsValidationError("DUPLICATE_CLIP_REF_ID", status_code=400)`.
     - Detects any `entity_id` appearing as both a base ref (`state_hash is None` and not `refs/state_variants/`) AND a state-variant ref (`state_hash` set or `refs/state_variants/<entity_id>/...`) in the same clip -> `FilmsValidationError("SIMULTANEOUS_BASE_AND_VARIANT_REF", status_code=400)` (`EC-11`).
     - Registers every entry so cross-clip `REF_ID_IMMUTABILITY_VIOLATION` is caught across the entire episode manifest.
7. **`resolve_clip_realism_lora_active(render_profile: Optional[Mapping[str, Any]], *, visual_style: Optional[Mapping[str, Any]] = None, dialogue_mode: str = "non_verbal_only", has_spoken_dialogue: bool = False, prompt_text: str = "") -> bool`**
   - Computes `is_stylized = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))`.
   - Computes `is_talking = bool(str(dialogue_mode or "").strip().lower() == "dialogue_allowed" or has_spoken_dialogue or _DIALOGUE_TAG_RE.search(str(prompt_text or "")))`.
   - Computes `rp_uses_lora = bool(isinstance(render_profile, Mapping) and render_profile.get("use_realism_lora") is True and str(render_profile.get("workflow_mode") or "").strip().lower() not in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora"))`.
   - Returns `bool(rp_uses_lora and (not is_stylized) and (not is_talking))`.
8. **`assert_chaining_allowed(chain_from_previous: Any = False, *, transition_from_previous: Any = None, env: Optional[Mapping[str, str]] = None, clip_index: Optional[int] = None) -> Tuple[bool, str]`**
   - Normalizes `transition_from_previous`: `None`/empty -> `"chain"` if `bool(chain_from_previous)` else `"cut"`. Validates in `VALID_TRANSITION_MODES` (`"cut"`, `"chain"`).
   - `wants_chain = bool(chain_from_previous) or norm_trans == "chain"`.
   - If `wants_chain`: checks `str((env if env is not None else os.environ).get(EXPERIMENTAL_CHAINING_ENV_VAR) or "").strip().lower() in ("1", "true", "yes", "on")`; if false -> raises `FilmsValidationError("CHAINING_DISABLED_UNPROVEN", ..., status_code=400)`.
   - Returns `(wants_chain, "chain" if wants_chain else "cut")`.
9. **`validate_compiler_backend_name(backend: Any, *, allow_none: bool = False, default: str = "auto") -> Optional[str]`**
   - Delegates to `platodoom.llm_providers.normalize_provider_spec(raw)` so `"auto"` and all Lane 1 / Lane 2 providers + `"qwen3.8-27b"` validate identically; maps `LLMProviderError("UNKNOWN_LLM_PROVIDER")` -> `FilmsValidationError("INVALID_COMPILER_BACKEND", status_code=400)`.

#### C. Existing Functions Modified in `platodoom/channels.py`
1. **`validate_clip_voice_mode()` (`L3501`) & `resolve_clip_voice_mode()` (`L3528`):**
   - Route through `assert_pure_native_video_audio()`. Raise `RETIRED_VOICE_MODE` on `voice_swap`, `precision_override`, `legacy_timbre`, non-empty `voice_swap` / `voice_references` / `voice_refs`, or locked `dialogue_track`.
   - **Delete** the `L3569-3574` loop that promoted character refs with `voice_id` into `voice_swap` (`EC-14`). Always return `"native"` for valid pure-native inputs.
2. **`validate_clip_voice_swap()` (`L3582`):**
   - Fail fast with `RETIRED_VOICE_MODE` whenever `voice_mode == "voice_swap"` or `raw_voice_swap` is non-empty; return `None` when `voice_mode == "native"` and `raw_voice_swap is None`.
3. **`resolve_effective_clip_dialogue_mode()` (`L5209`):**
   - Fail fast with `RETIRED_VOICE_MODE` on retired voice fields; **delete** the `voice_id`-on-person-ref auto-upgrade (`L5231-5241`) so `default_character_ref` overlap never forces `dialogue_allowed` on silent clips (`EC-14`).
4. **`validate_clip_reference_caps()` (`L2182`):**
   - Reject non-empty `voice_refs` with `RETIRED_VOICE_MODE` (`400`); enforce `1 <= len(vis_list) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`) and retention validation on visual refs.
5. **`format_ref2va_prompt()` (`L5833`):**
   - Add optional `realism_lora_active: Optional[bool] = None`.
   - Call `assert_pure_native_video_audio(...)` immediately (also rejecting `<Audio N>` in any section text).
   - Resolve `use_realism = bool(realism_lora_active)` when explicitly passed, else `resolve_clip_realism_lora_active(render_profile, visual_style=eff_visual_style, dialogue_mode=eff_dialogue_mode, prompt_text=detailed_description)`.
   - **ELIMINATE ALL SILENT SLOT CLAMPING (`L5955-6010` AND `L6198-6295`):**
     - `_convert_picture_token_for_scene`: if `k` not in `keyframe_slots_set` and not in `pic_to_subject` -> raise `FilmsValidationError("INVALID_PICTURE_SLOT", status_code=400)` (NEVER `"another character"`).
     - `_clamp_or_format_subject_slot`: if not `1 <= n <= max_subj_slot` -> raise `FilmsValidationError("INVALID_PICTURE_SLOT", status_code=400)` (NEVER `"another character"`).
     - `_clamp_or_format_audio_slot`: ANY `<Audio N>` -> raise `FilmsValidationError("RETIRED_VOICE_MODE", status_code=400)` (NEVER `""`).
     - `_sub_set` & `_sub_item`: if `not (1 <= n <= len(...))` -> raise `FilmsValidationError("INVALID_PICTURE_SLOT", status_code=400)` (NEVER `[0]`).
     - `subject_definitions` & `retention_analysis` parsers (`L6198-6295`): reject any out-of-range `<Picture k>` or `<Subject n>` with `INVALID_PICTURE_SLOT` and any `<Audio j>` with `RETIRED_VOICE_MODE` (NEVER clamping to `"the subject"` / `"the speaker"` / `pk` / `subj_num`).
   - **Delete** `"Candid handheld view capturing the physical action in frame."` fallback (`L6071`): replace empty `shots_body` with fail-fast `FilmsValidationError("INVALID_REF2VA_SCHEMA", "detailed_description cannot be empty.", status_code=400)` (or neutral `"[Shot 1] Clear framing depicting the physical action in frame."` only if explicitly allowed; prefer neutral non-handheld fallback ONLY when caller omits `detailed_description` in verbatim utility calls, and NEVER `"Candid handheld view"`!).
6. **`validate_ref2va_prompt()` (`L6695`):**
   - Add optional `realism_lora_active: Optional[bool] = None`.
   - Call `assert_pure_native_video_audio(..., prompt_texts=(prompt,))` first (`RETIRED_VOICE_MODE`).
   - **DELETE** Step 7 blocklists (`find_fabricated_anatomy_terms` and `find_fabricated_set_architecture_terms`, `L7260-7338`). Keep `enforce_appearance_neutrality: bool = False` and `operator_text: str = ""` as accepted backward-compatible no-op kwargs so deferred callers never hit `TypeError`.
   - Enforce per-clip `eff_realism = bool(realism_lora_active) if realism_lora_active is not None else resolve_clip_realism_lora_active(render_profile, visual_style=eff_visual_style, dialogue_mode=dm, prompt_text=prompt)`:
     - When `eff_realism is False` and `\br34l1sm\b` appears anywhere -> raise `FORBIDDEN_PROFILE_COMBO`.
     - When `eff_realism is True` and `realism_lora_active is True` (explicit per-clip Realism LoRA active) and `\br34l1sm\b` does not appear once in `summary:` -> raise `FORBIDDEN_PROFILE_COMBO` (`summary:` requires `r34l1sm` exactly once when `realism_lora_active=True`).
   - Enforce `_find_invalid_speaker_slot_bindings()` unconditionally on both `subject_definitions` and `detailed_description` whenever `(Sx)` speaker IDs appear (not only when `<d>` exists), rejecting `set`/`style` speakers with `INVALID_SPEAKER_SLOT_KIND`.
   - Tighten `validate_dialogue_tags_syntax()` (`L5265`) so `[Language]` MUST match one of the 11 `MINIMAX_STABLE_VOICE_LANGUAGES` (case-insensitively) -> `INVALID_DIALOGUE_SYNTAX` otherwise.
7. **`resolve_effective_render_profile_for_style()` (`L7895-8015`):**
   - **DELETE** lines `L7997-8011` (the episode-wide `if has_talking_clips and bool(resolved.get("use_realism_lora")):` downgrade to `base_20step`/`base_30step`!).
   - Keep `has_talking_clips: bool = False` and `has_precision_override: bool = False` in the signature as clean backward-compatible kwargs (zero `TypeError` for deferred `films.py:29436`). Mixed photorealistic chapters now retain `realism_30step` at the episode level while each clip resolves `realism_lora_active` individually!
8. **`validate_episode_manifest()` (`L9441`):**
   - Add optional `env: Optional[Mapping[str, str]] = None`.
   - Reject retired voice fields at episode level (`assets.voices`) and per clip (`voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `dialogue_track`, `<Audio N>`) with `RETIRED_VOICE_MODE`.
   - Enforce `assert_chaining_allowed(raw_clip.get("chain_from_previous"), transition_from_previous=raw_clip.get("transition_from_previous"), env=env, clip_index=expected_idx)` (`CHAINING_DISABLED_UNPROVEN`), persisting `"transition_from_previous": "chain" if chain_from_prev else "cut"`.
   - Support `refs/state_variants/<entity_id>/<state_hash>.png` in clip reference normalization (`category = "state_variants"`, preserving explicit `kind`, `ref_id`, `entity_id`, `state_hash`, `active_deltas`, `provenance`, `style_label`).
   - Run `RefRegistry` across all clips (`REF_ID_IMMUTABILITY_VIOLATION`, `DUPLICATE_CLIP_REF_ID`, `SIMULTANEOUS_BASE_AND_VARIANT_REF`).
   - Compute and persist per-clip `"realism_lora_active": clip_realism_active` on every normalized clip dict, passing `realism_lora_active=clip_realism_active` to `validate_ref2va_prompt()` (and enforcing `FORBIDDEN_PROFILE_COMBO` on flat prompts too).
   - Delete both `find_fabricated_anatomy_terms` / `find_fabricated_set_architecture_terms` calls (`L10114-10157`).
   - Always emit `"voice_mode": "native"`, `"voice_swap": None`, `"voice_references": []`, and `assets["voices"] = []`.
9. **`get_channel_preferences()` (`L8108`) & `save_channel_preferences()` (`L8338`):**
   - Read `raw_ch.get("compiler_backend")`; when absent on `CHANNEL_KIND_CHARACTER_SWAP`, read legacy `raw_ch.get("default_compiler_backend")` (`§3.1 #4`), defaulting to `DEFAULT_COMPILER_BACKEND = "auto"`.
   - Validate `compiler_backend` via `validate_compiler_backend_name()`.
10. **`ChannelGCSStore.validate_episode_assets_on_gcs()` (`L13984`) & `publish_episode_manifest()` (`L14174`):**
    - `validate_episode_assets_on_gcs()`: fail fast with `RETIRED_VOICE_MODE` on any `assets.voices` or clip retired voice fields; remove `from platodoom.voice_studio import verify_voice_studio_reference_on_gcs` and all `dialogue_track` / `voice_references` checks; handle `refs/state_variants/<entity_id>/<state_hash>.png` cleanly (using explicit `object_path`).
    - `publish_episode_manifest()`: remove `from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled` (`L14205-14232`).

---

### 4.4 `platodoom/episode_compiler.py`

#### A. Deletions & Constants
- **DELETE:**
  - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L151-200`)
  - `REF2VA_PROMPT_REFINER_SYSTEM_PROMPT` (`L201`)
  - `DEFAULT_AGY_COMPILER_MODEL = "gemini-4-neon-medium"` (`L146`)
  - `DEFAULT_AGY_COMPILER_EFFORT = "medium"` (`L147`)
  - Legacy hardcoded `"Candid handheld view with clear action readability"` fallback (`L6246`)
  - `prev_desc[:1400]` cross-clip prose slicing (`L1530`)
  - All finite compile timeout clamps (`min(45.0, ...)`, `timeout=40`, finite `--print-timeout`)
  - `enable_thinking=False` in `_compile_via_warm_qwen()` (`L4259`)
- **ADD:**
  - `MINIMAX_H3_PROMPT_FILENAME: str = "minimax_h3_ref2va.md"`
  - `DEFAULT_COMPILER_BACKEND: str = "auto"`
  - `MAX_CLIP_COMPILE_RETRIES: int = 2`
  - `MAX_DIRECTOR_REPAIR_HOPS: int = 2`
  - `_DIRECTOR_UPSTREAM_DEFECT_CODES: frozenset[str] = frozenset({"REF_CONTEXT_OVERFLOW", "MISSING_VISUAL_REFS", "NON_VISUAL_ENTITY_IN_FRAME", "INVALID_SPEAKER_SLOT_KIND", "SIMULTANEOUS_BASE_AND_VARIANT_REF", "MISSING_VOICE_PROFILE", "INVALID_VOICE_PROFILE", "VOICE_PROFILE_DRIFT", "DUPLICATE_CLIP_REF_ID", "REF_ID_IMMUTABILITY_VIOLATION"})`
- **PRESERVE COMPATIBILITY HELPER:** Keep `_dialogue_word_pacing_hint()` as a pure-math helper for non-Director legacy callers/imports (`test_fs042_part1`), NEVER injecting it into Director clip prompts (`compile_director_clip()` or `episode_mode == "director_chapter"`).

#### B. Core Functions & Responsibilities
1. **`_load_minimax_h3_system_prompt(*, env=None) -> str`:**
   - Calls `platodoom.prompt_loader.load_prompt("minimax_h3_ref2va.md", env=env, require_canonical=True)`. Zero caching, zero fallback (`PROMPT_FILE_MISSING`).
2. **`_invoke_compiler_llm(*, system_prompt, user_prompt, response_schema, backend="auto", preset=None, base_url=None, model_id=None, api_key=None, thinking=None, manual_wire_protocol=None, cancel_token=None, config=None, env=None, transport_fn=None, subprocess_fn=None, agy_runner_fn=None, qwen_client_fn=None, genai_client_fn=None, mode="compile", clip_index=None) -> Tuple[Dict[str, Any], float, Dict[str, Any]]`:**
   - Single unified LLM dispatch helper for all entrypoints in `episode_compiler.py`.
   - Validates `backend` via `llm_providers.normalize_provider_spec()` (`INVALID_COMPILER_BACKEND` on unknown backend).
   - Legacy test hook path: if `agy_runner_fn` / `qwen_client_fn` / `genai_client_fn` is explicitly passed by a test, invokes the hook cleanly with dynamic `system_prompt` and zero compile timeouts.
   - Production & universal test hook path (`transport_fn`/`subprocess_fn`):
     - If normalized `(provider_id, preset_id) == ("openai_compat", "colab_supervisor")` and `base_url is None`: calls `probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65)` (`WARM_QWEN_UNAVAILABLE` 503 if offline) and wraps execution inside `acquire_films_llm_lease()` / `finally: release_films_llm_lease()`.
     - Calls `platodoom.llm_providers.invoke_llm_structured_json(...)` (zero arbitrary read timeouts, no `enable_thinking=False`, no `agy` suffix+effort crash, full `cancel_token` propagation).
     - Maps `LLMProviderError` -> `FilmsError(exc.code, exc.message, status_code=exc.status_code, details=...)`.
     - Returns `(parsed_json, elapsed_ms, telemetry_dict)`.
3. **`get_compiler_capabilities(*, config=None, env=None) -> Dict[str, Any]` (`L357`):**
   - Returns `"default_backend": "auto"`, merges `llm_providers.get_llm_providers_status(config=config, env=eff_env)` under `"providers"` & `"auto_resolution"`, while preserving legacy `"backends": {"agy-local": ..., "gemini": ..., "qwen3.8-27b": ...}` keys for deferred `films.py`.
4. **`_adapt_scenario_for_attached_refs(...)` (`L1968`):**
   - Replace silent `"another character"` rewriting on any out-of-range explicit `<Subject N>` (or any `Subject N` when `preserve_all_subject_slots=True`) with `FilmsValidationError("INVALID_PICTURE_SLOT", status_code=400)`.
5. **`_build_director_clip_user_prompt(...) -> str`:**
   - Pure stateless `O(1)` prompt builder (`<= 12 KiB` typical):
     - Renders `CHANNEL`, active visual style block, conditioned `aesthetics.md`, `CLIP SPECIFICATION` (`clip_index`, `num_frames`, `duration_sec`, `width x height`, `aspect_ratio`, `transition_from_previous="cut"`), Director `FRAMING`, `MOTION`, `SOUND` directly (ZERO random `camera_styles`, ZERO `"Candid handheld view"`, ZERO `prev_desc[:1400]`, ZERO `_dialogue_word_pacing_hint()`).
     - Renders `ATTACHED VISUAL REFERENCES` (`<Picture 1..K>` / `<Subject 1..S>` + `ref_id` + locked retention markers).
     - Renders two-bucket World-Delta sections verbatim:
       - `ALREADY VISIBLE ON ATTACHED REFERENCE:` (static entering state already depicted on `<Picture k>`)
       - `OCCURS IN THIS SHOT:` (live physical change occurring in this clip's motion)
     - Renders clip-local `SPEAKER VOICE PROFILES:` (exact 6-key JSON per participating speaker in Clip `N` only, marking `on_screen: <Subject s>` vs `off_screen: Off-screen speaker`) and `DIALOGUE TURNS:` (verbatim lines + momentary `delivery` + `language`).
     - Optionally appends concise `REPAIR DIAGNOSTICS` from the immediately preceding failed Tier 1 validation attempt (never accumulating multi-turn prose).
6. **`compile_director_clip(...) -> Dict[str, Any]` (New Canonical Stateless Director Entrypoint):**
   - Full pre-LLM validation (`RETIRED_VOICE_MODE`, `CHAINING_DISABLED_UNPROVEN`, `RefRegistry`, `validate_clip_speaker_bindings`), per-clip `realism_lora_active`, dynamic `load_prompt("minimax_h3_ref2va.md")`, bounded Tier 1 (`MAX_CLIP_COMPILE_RETRIES = 2`) stateless compile/validate retry loop, and bounded Tier 2 (`MAX_DIRECTOR_REPAIR_HOPS = 2`) structured `DirectorRepairTicket` callback to `04_shot_director` before terminal `FilmsError("CLIP_COMPILE_VALIDATION_EXHAUSTED", status_code=422)`.
7. **`compile_episode_prompts()`, `compile_verbatim_episode()`, `reroll_single_clip()`, `compile_single_custom_clip()`:**
   - Default `backend` / `compiler_backend` changed to `"auto"`.
   - Accept optional `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`, `episode_mode`, `framing`, `motion`, `sound`, `already_visible_on_ref`, `occurs_in_this_shot`, `speaker_voice_profiles`, `transition_from_previous="cut"`.
   - Fail fast with `RETIRED_VOICE_MODE` BEFORE any LLM call if any retired voice field is passed.
   - Fail fast with `CHAINING_DISABLED_UNPROVEN` BEFORE any LLM call if chaining is requested without `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1`.
   - Remove episode-wide `has_talking_clips` downgrade (`L4151`, `L4564`, `L6005`); compute and emit per-clip `realism_lora_active: bool` on every clip dict, passing `realism_lora_active` into `_build_clip_ref2va_prompt()` -> `format_ref2va_prompt()` + `validate_ref2va_prompt()`.
   - When `episode_mode == "director_chapter"` or explicit Director `framing` is provided, suppress random `camera_styles` draws and `_dialogue_word_pacing_hint()`.
   - Delete `_invoke_headless_agy`'s hardcoded `DEFAULT_AGY_COMPILER_MODEL` / `DEFAULT_AGY_COMPILER_EFFORT` / suffix+effort bug and finite timeout cutoffs; route production execution through `_invoke_compiler_llm()` -> `llm_providers.invoke_llm_structured_json()`.

---

### 4.5 `platodoom/image_prompt_compiler.py`

#### A. Deletions & Constants
- **DELETE:**
  - `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` (`L44`)
  - `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT` (`L73-88`)
  - `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT` (`L90-112`)
  - `DEFAULT_AGY_COMPILER_EFFORT` usage (`L1081, L1125`) and `agy` suffix+effort crash (`L1121-1139`)
  - Hardcoded `temperature: 0.3` (`L1294, L1401, L1430`)
  - All `60s` / `deadline` / `PROMPT_COMPILE_TIMEOUT` deadline cutoffs (`L1100, L1306, L1748, L1820, L1840, L1882`)
- **MODIFY / ADD:**
  - `DEFAULT_COMPILER_BACKEND: str = "auto"`
  - `QWEN_T2I_PROMPT_FILENAME: str = "qwen_image_2_1_t2i.md"`
  - `QWEN_EDIT_PROMPT_FILENAME: str = "qwen_image_2_1_edit.md"`

#### B. Core Functions & Responsibilities
1. **`lint_qwen_image_prompt(prompt: str, reference_count: int = 0) -> Dict[str, Any]` (`L295`):**
   - Preserve `<= 5 ms` pure-stdlib execution; when `reference_count > MAX_REFERENCE_IMAGES` (`10`), raise `FilmsValidationError("TOO_MANY_REFERENCE_IMAGES", ..., status_code=400)` (aligned strictly with FS-050 Part 2 spec; keep negative/non-int as `INVALID_REFERENCE_COUNT`).
   - Continues detecting `SPACED_IMAGE_TAG`, `OUT_OF_RANGE_IMAGE_TAG`, `UNREFERENCED_MULTI_REF_SLOTS`, `SINGLE_EDIT_EXPLICIT_TAG`, and `RATIO_OR_RES_IN_PROMPT`.
2. **`get_image_compiler_backends_status(*, config=None, env=None) -> Dict[str, Any]` (`L449`):**
   - Returns `"default_backend": "auto"`, embeds redacted `llm_providers.get_llm_providers_status()` under `"providers"` & `"auto_resolution"`, while retaining legacy `"backends": {"agy-local": ..., "gemini": ...}` keys for deferred `films.py`.
3. **`compile_qwen_image_prompt(*, prompt, references=(), transparent_background=False, resolution_tier="2k", backend=None, preset=None, base_url=None, model_id=None, api_key=None, thinking=None, manual_wire_protocol=None, cancel_token=None, store=None, config=None, env=None, timeout_sec=None, transport_fn=None, subprocess_fn=None, agy_runner_fn=None, genai_client_fn=None) -> Dict[str, Any]` (`L1738`):**
   - Accepts `timeout_sec=None` strictly as a deprecated no-op (never enforces any wall-clock compile timeout!).
   - Validates `prompt`, `0 <= len(references) <= 10` (`TOO_MANY_REFERENCE_IMAGES`), `transparent_background`, `resolution_tier`, and `backend` via `llm_providers.normalize_provider_spec()`.
   - Dynamically loads `system_prompt = load_prompt("qwen_image_2_1_t2i.md" if n_refs == 0 else "qwen_image_2_1_edit.md", env=env, require_canonical=True)` (`PROMPT_FILE_MISSING`).
   - **Pre-Flight Vision Gate (`EC-04`):** When `n_refs >= 1` and neither legacy `agy_runner_fn` nor `genai_client_fn` is injected:
     - Calls `resolved = llm_providers.resolve_provider(...)` and for `resolved.lane == "api"`, calls `desc = llm_providers.probe_model_capabilities(...)` + `llm_providers.validate_preflight_capabilities(desc, thinking=..., has_images=True, manual_wire_protocol=manual_wire_protocol)` BEFORE `_stage_references_for_compilation()`. Maps `LLMProviderError` -> `FilmsError` (`VISION_NOT_SUPPORTED` HTTP 422 with `0` GCS downloads!).
   - Stages unique GCS references concurrently (`<= 4` workers) into isolated `0o700` `tmp_dir` with `<= 1,048,576 px` downscale and `try/finally` cleanup.
   - For Lane 2 CLI execution via `llm_providers.invoke_llm_structured_json()`: passes `images=[{"path": rec["staged_path"], "mime_type": rec["mime_type"]} ...]` and references `images/image_{slot}{ext}` (the exact `--add-dir` staged path created by `llm_providers.py:5935`) in `user_prompt` so headless `agy`/`claude` inspects every image cleanly inside its isolated scratch dir.
   - For Lane 1 HTTP API execution via `llm_providers.invoke_llm_structured_json()`: passes `images=[{"path": rec["staged_path"], "mime_type": rec["mime_type"]} ...]`, `response_schema=QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA`, `thinking`, `cancel_token`, `transport_fn`, zero hardcoded `temperature=0.3`, zero compile wall-clock timeouts.
   - Preserves `MAX_COMPILE_REPAIR_RETRIES = 1` structural repair loop, RGBA wrapper, deterministic `recommended_dimensions`, and `lint_qwen_image_prompt()` summary.

---

### 4.6 `platodoom/image_studio.py`

#### A. Constants & Regexes
- `ALLOWED_MEDIA_PROXY_PREFIXES: Tuple[str, ...] = ("image_studio/", "refs/", "channels/")` (with strict 4-segment `channels/<cid>/sets/<filename>` validation enforced in `validate_media_proxy_path()`).
- `VALID_REF_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets", "styles", "state_variants")`
- `_CHANNEL_SET_PATH_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$")`
- `_STATE_VARIANT_ENTITY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")`
- `_STATE_VARIANT_HASH_RE = re.compile(r"^[0-9a-f]{8,64}$")`

#### B. Atomic 3-Gate Functions & Universal Backend Validation
1. **Gate 1 — `validate_media_proxy_path(object_path: str) -> str` (`L463`):**
   - Rejects non-string, empty, control chars (`ord < 32` or `127`), `\`, leading/trailing `/`, `//`, or `.`/`..` segments -> `FilmsValidationError("INVALID_MEDIA_PATH", status_code=400)`.
   - Accepts:
     - `image_studio/<non-empty>`
     - `refs/<non-empty>` (including `refs/state_variants/<entity_id>/<state_hash>.png`)
     - `channels/<cid>/sets/<filename>` strictly matching `_CHANNEL_SET_PATH_RE` (exactly 4 segments, valid channel slug, segment 2 == `"sets"`, non-empty filename).
   - Rejects any other path (including `channels/<cid>/episode.mp4`, `channels/<cid>/channel.json`, `channels/<cid>/episodes/...`, `channels/<cid>/music/...`, `channels/<cid>/sets/nested/a.png`, `queue/...`) -> `FilmsError("FORBIDDEN_MEDIA_PATH", status_code=403)`.
2. **Gate 2 — `derive_reference_source_kind(gcs_object_path: str, explicit_kind: Optional[str] = None) -> str` (`L496`):**
   - Calls `valid_path = validate_media_proxy_path(gcs_object_path)`.
   - Maps `valid_path.startswith("refs/")` OR `_CHANNEL_SET_PATH_RE.fullmatch(valid_path)` -> `"library_ref"`; `UPLOADS_PREFIX` -> `"studio_upload"`; `JOBS_PREFIX` -> `"job_output"`.
   - Enforces exact match when `explicit_kind` is supplied (`INVALID_REFERENCE_SOURCE_KIND` HTTP 400).
3. **Gate 3 — `ImageStudioGCSStore.promote_output_to_reference_library(...)` (`L1799`):**
   - Extended backward-compatible signature:
     ```python
     def promote_output_to_reference_library(
         self,
         job_id: str,
         *,
         output_index: int = 0,
         category: str,
         asset_subfolder: Optional[str] = None,
         filename: Optional[str] = None,
         conflict_policy: str = DEFAULT_CONFLICT_POLICY,
         entity_id: Optional[str] = None,
         state_hash: Optional[str] = None,
         provenance: Optional[str] = None,
         style_label: Optional[str] = None,
         visual_style: Optional[Mapping[str, Any]] = None,
     ) -> Dict[str, Any]:
     ```
   - **Category `"state_variants"` validation:**
     - Requires `entity_id` matching `_STATE_VARIANT_ENTITY_ID_RE` (`INVALID_ENTITY_ID` HTTP 400).
     - Resolves `state_hash` from explicit `state_hash` or stem of `filename` (`<state_hash>.png`), requiring `_STATE_VARIANT_HASH_RE` (`INVALID_STATE_HASH` HTTP 400) and `.png` extension (`INVALID_FILENAME` HTTP 400).
     - Rejects non-empty `asset_subfolder` (`INVALID_ASSET_SUBFOLDER`).
     - Destination path: `f"refs/state_variants/{clean_entity_id}/{clean_state_hash}.png"`.
   - **Mandatory Dual Provenance Tagging (`EC-12`):**
     - Whenever any of `provenance`, `style_label`, or `visual_style` is provided:
       - Calls `visual_styles.validate_stylized_promotion_provenance(provenance, style_label, visual_style=visual_style)` BEFORE any GCS copy; converts `ValueError` -> `FilmsValidationError("MISSING_STYLE_LABEL", ..., status_code=400)`.
       - Builds `custom_meta = {"provenance": eff_prov, "style_label": eff_style_label}` (for `state_variants`, also includes `"entity_id": clean_entity_id, "state_hash": clean_state_hash`).
     - Executes zero-download server-side copy via `_rewrite_object_with_metadata(gcs, src_path, dst_path, conflict_policy=policy, custom_metadata=custom_meta)`.
     - Returns all existing keys PLUS `"provenance"`, `"style_label"`, `"entity_id"`, `"state_hash"`, `"generation"`.
4. **Universal `compiler_backend` validation (`_validate_non_reference_fields()`, `L752`):**
   - Validate non-empty `compiler_backend` via `llm_providers.normalize_provider_spec()` (accepting `"auto"` and all universal Lane 1/Lane 2 providers -> `INVALID_COMPILER_BACKEND` HTTP 400 on unknown values).

---

### 4.7 `platodoom/character_swap.py`
- **DELETE:**
  - `CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT` (`L868-873`)
  - `CHARACTER_SWAP_REFINER_SYSTEM_PROMPT` (`L883-890`)
  - Hardcoded `PLATODOOM_SWAP_AGY_MODEL` default `"gemini-4-hydrogen-low"` (`L1336`), `swap_timeout = 75.0` (`L1341`), Gemini `min(45.0, ...)` (`L1354`), `ColabClient(..., timeout=20)` (`L1421`), `temperature=0.2` (`L1427`), `enable_thinking=False` (`L1429`).
- **UPDATE `compile_character_swap_prompt(...)` (`L1194`):**
  - Preserve `< 10 ms` zero-LLM `verbatim` fast path unchanged.
  - Default `backend` to `"auto"` (from `request.get("backend") or request.get("compiler_backend") or "auto"`).
  - Validate via `llm_providers.normalize_provider_spec()` (`INVALID_COMPILER_BACKEND` HTTP 400 on unknown).
  - Dynamically load `load_prompt("character_swap_true_replace.md" if swap_style == "true_replace" else "character_swap_refiner.md", env=eff_env, require_canonical=True)` (`PROMPT_FILE_MISSING`).
  - Route production execution through `llm_providers.invoke_llm_structured_json()` with `thinking`, `model_id`, `preset`, `base_url`, `api_key`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn` (zero compile wall-clock timeouts; `timeout_sec` kept as accepted deprecated no-op; warm Colab lease wrapping when `preset == "colab_supervisor"`).
  - Preserve legacy `agy_runner_fn`, `qwen_client_fn`, `genai_client_fn` test hooks cleanly while keeping `format_true_replace_prompt()`, `format_character_swap_prompt()`, and `validate_character_swap_prompt()` (`r34l1sm` rejection) intact.

---

### 4.8 `platodoom/batch_queue.py`
1. **Add `_assert_no_retired_voice_payload(payload: Mapping[str, Any], *, context: str) -> None`:**
   - Lazy-imports `assert_pure_native_video_audio` from `platodoom.channels` (preserving `<= 50 ms` cold import).
   - Inspects top-level `payload` (`voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `voices`, `dialogue_track`, `assets.voices`, `prompt`) AND every item in `payload.get("clips") or ()` (`voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `dialogue_track`, `prompt`), failing fast with `BatchQueueError("RETIRED_VOICE_MODE", ..., status_code=400)` (or re-raising `FilmsValidationError("RETIRED_VOICE_MODE", status_code=400)` — note `BatchQueueError` inherits `GCSStorageError` while `FilmsValidationError` is checked by `.code == "RETIRED_VOICE_MODE"` & `.status_code == 400`; raising `BatchQueueError("RETIRED_VOICE_MODE", ..., status_code=400)` keeps `batch_queue.py` exception hierarchy consistent while exposing exact `code="RETIRED_VOICE_MODE"` and `status_code=400`!).
2. **Wire into all 3 enqueue/transition entrypoints:**
   - `enqueue_studio_episode_job()` (`L1408`): call `_assert_no_retired_voice_payload(manifest, context="studio_episode_enqueue")` at the very top BEFORE duplicate scan or `store.publish_episode_manifest()`.
   - `enqueue_website_submission_job()` (`L1744`): call `_assert_no_retired_voice_payload(submission_payload, context="website_submission_enqueue")` BEFORE writing `PENDING_COMPILE` to GCS.
   - `transition_compiled_job_to_queued()` (`L1893`): call `_assert_no_retired_voice_payload(compiled_manifest, context="compiled_job_transition")` when `qkind == "episodes"` BEFORE `store.publish_episode_manifest()`.
3. **Update `_compute_episode_manifest_metadata(manifest)` (`L337-409`):**
   - Remove `is_dialogue_track_locked` inspection; emit `"dialogue_lock_active": False`, `"dialogue_locked_clip_count": 0` consistently for schema compatibility with deferred `films.py` / `web_api.py`.

---

### 4.9 `platodoom/dialogue_assembler.py`
- **DO NOT DELETE FILE** (remains in 198-entry `RUNTIME_BUNDLE_MANIFEST` and imported by deferred `films.py:31598` & `films_colab.py:1569`).
- **Quarantine both video-coupling entrypoints:**
  - `assemble_clip_dialogue_track(...)` (`L1051`): immediately raise `FilmsValidationError("RETIRED_VOICE_MODE", "precision_override dialogue assembly is retired for video pipelines (FS-050 §3.4). Use pure native MiniMax-H3 audio.", status_code=400)` as its first executable statement.
  - `ensure_episode_dialogue_tracks_assembled(...)` (`L1469`): immediately raise `FilmsValidationError("RETIRED_VOICE_MODE", "precision_override episode dialogue assembly is retired for video pipelines (FS-050 §3.4). Use pure native MiniMax-H3 audio.", status_code=400)` as its first executable statement.
- **Preserve pure-audio helper functions unchanged:** `align_sample_count_800()`, `align_wav_32k_to_800_samples()`, `probe_audio_file_exact()` remain cleanly importable until Parts 5/6 delete the module and update manifests.

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module Dependency Graph (Acyclic Layered DAG)

```mermaid
flowchart LR
    subgraph W0["Read-Only Layer 0"]
        PL["prompt_loader.py"]
        LP["llm_providers.py"]
        GS["gcs_storage.py"]
    end

    subgraph W1["Wave 1: Sequential Foundation"]
        LANG["LANGUAGE.md"]
        VS["visual_styles.py"]
        CH["channels.py"]
        VS --> CH
        LP --> CH
    end

    subgraph W2["Wave 2: Parallel Independent Modules"]
        IS["image_studio.py"]
        DA["dialogue_assembler.py"]
        CS["character_swap.py"]
        EC["episode_compiler.py"]
        VS --> IS
        LP --> IS
        GS --> IS
        CH --> DA
        PL --> CS
        LP --> CS
        PL --> EC
        LP --> EC
        CH --> EC
        VS --> EC
    end

    subgraph W3["Wave 3: Fan-In Dependent Modules"]
        IPC["image_prompt_compiler.py"]
        BQ["batch_queue.py"]
        IS --> IPC
        PL --> IPC
        LP --> IPC
        CH --> BQ
        GS --> BQ
    end

    subgraph W4["Wave 4: Test Migration & Runtime Verification"]
        TM["Migrate FS-043 / FS-046 / FS-047\n+ targeted FS-040 / FS-041 / FS-042"]
        NT["New test_fs050_part2_native_audio_\ncompilers_and_image_gates.py"]
        RV["Live Verification Suite\n(pytest + static audit + timing + parity)"]
        IPC --> NT
        BQ --> NT
        EC --> NT
        CS --> NT
        DA --> NT
        LANG --> NT
        TM --> RV
        NT --> RV
    end
```

### 5.2 Ordered Execution DAG (Sequential Phases vs. Parallelizable Tracks)

| Wave | Mode | Track / File(s) | Hard Predecessors | Gate / Done Criteria |
|---|---|---|---|---|
| **Wave 1** | Sequential Foundation | **1A:** `LANGUAGE.md`<br>**1B:** `platodoom/visual_styles.py`<br>**1C:** `platodoom/channels.py` | Layer 0 (merged Part 1) | `visual_styles.validate_stylized_promotion_provenance()` + `channels` pure native voice gate (`RETIRED_VOICE_MODE`), 6-key `voice_profile`, `RefRegistry`, fail-fast `_to_subject_tokens()`, deleted `PROHIBITED_FABRICATED_*`, per-clip `realism_lora_active`, `CHAINING_DISABLED_UNPROVEN`, `"auto"` compiler backend all pass quick smoke import & assertion check. |
| **Wave 2** | Parallel Independent Verticals | **2A:** `platodoom/image_studio.py`<br>**2B:** `platodoom/dialogue_assembler.py`<br>**2C:** `platodoom/character_swap.py`<br>**2D:** `platodoom/episode_compiler.py` | **2A:** Wave 1B<br>**2B:** Wave 1C<br>**2C:** Layer 0<br>**2D:** Wave 1B + 1C | All 4 modules import cleanly (`<= 500 ms`); `0` inline prompts in `episode_compiler.py` & `character_swap.py`; `image_studio.py` passes all 3 gates + atomic `rewriteTo` metadata; `dialogue_assembler.py` raises `RETIRED_VOICE_MODE`. |
| **Wave 3** | Parallel Fan-In | **3A:** `platodoom/image_prompt_compiler.py`<br>**3B:** `platodoom/batch_queue.py` | **3A:** Wave 2A + Layer 0<br>**3B:** Wave 1C + Wave 2B | `image_prompt_compiler.py` has `0` inline prompts, `0` `60s` timeouts, pre-flight `VISION_NOT_SUPPORTED` before GCS fetch, aligned with Gate 1/2 `channels/<cid>/sets/`; `batch_queue.py` rejects all retired voice payloads with `RETIRED_VOICE_MODE` and emits `dialogue_lock_active: False`. |
| **Wave 4** | Sequential Migration & Live Runtime Verification | **4A:** Migrate legacy tests (`test_fs043_part2`, `test_fs046_part1`, `test_fs047_part1`, plus targeted assertions in `test_fs041_part1:1335-1341`, `test_fs040_part2`, `test_fs042_part1`)<br>**4B:** Write `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py`<br>**4C:** Execute full verification matrix | Waves 1–3 | All Part 2 & regression tests 100% green, static AST/grep audit clean (`0` inline prompts, `0` legacy compile timeouts, `0` `PROHIBITED_FABRICATED_*`), live timings verified, 198-entry manifest parity 100% intact. |

---

## 6. Test Migration Strategy & `{sufficient}` Runtime Verification Matrix

### 6.1 Existing Test Suites to Migrate Cleanly
1. **`tests/test_fs043_part2_dialogue_timeline_and_compiler.py`:**
   - **Keep** shared helper functions `_make_tone_wav_bytes`, `_LoopbackGCSState`, `_start_loopback_gcs_server` unchanged (imported by `test_fs046_part1` & `test_fs047_part1`).
   - Migrate video `precision_override` / `dialogue_track` / `<Audio 1>` assertions to verify `RETIRED_VOICE_MODE` fail-fast across `dialogue_assembler`, `channels`, `episode_compiler`, and `publish_episode_manifest`; pass `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING="1"` only in explicit experimental-chaining assertions and assert `CHAINING_DISABLED_UNPROVEN` when unflagged.
2. **`tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`:**
   - Group 1: Replace inline `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` & `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` checks with `load_prompt("minimax_h3_ref2va.md")`, verify blocklists are deleted, and assert ordinary nouns (`man`, `woman`, `hands`, `hair`) pass cleanly.
   - Group 2: Keep `person` -> `fully_preserved` and `<= 1536 px` cap 100% green (drop removed `find_fabricated_anatomy_terms` import).
   - Group 3: Migrate video `voice_swap` assertions to `RETIRED_VOICE_MODE` + `default_character_ref` pure-visual attachment (`EC-14`); keep ALL standalone `voice_studio.py` assertions 100% untouched & green.
   - Group 4: Update `apply_clip_post_compile_edit` fixtures to pure native (`voice_mode="native"`).
   - Group 5: Keep pure `align_wav_32k_to_800_samples` tests; migrate `assemble_clip_dialogue_track` assertions to `RETIRED_VOICE_MODE`.
   - Group 6: Migrate episode-wide `has_talking_clips` downgrade assertions to per-clip `realism_lora_active` (mixed silent + talking in `realism_30step`); keep `turbo_8step` / `base_20step` defaults, cold import (`<= 500 ms`), and 198-entry manifest parity green.
3. **`tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`:**
   - Group 1: Migrate `voice_swap` / `precision_override` / `legacy_timbre` tests across all 4 compiler entrypoints to `RETIRED_VOICE_MODE` (`0` LLM calls).
   - Group 2: Verify both `PROHIBITED_FABRICATED_*` blocklists are deleted and ordinary nouns (`corridor`, `hallway`, `ceiling`, `fluorescent`) pass cleanly, while keeping `set` -> `fully_preserved` default intact.
   - Group 3: Keep pure `resolve_room_acoustics_preset` assertions green (using pure native fixtures).
   - Group 4: Keep ALL standalone `voice_studio.py` hygiene/store tests 100% green; migrate video `voice_swap` publish tests to `RETIRED_VOICE_MODE`.
   - Group 5: Migrate `ep_20261228134214` repro to pure native + `RETIRED_VOICE_MODE`; keep 198-entry parity & cold-import checks green.
4. **Targeted Adjacent Test Hygiene (Verify Green):**
   - `tests/test_fs041_part1_voice_studio_contracts_and_store.py`: Leave 100% of standalone `voice_studio.py` tests untouched; update ONLY lines `L1335-1341` where a legacy episode manifest passed `assets.voices` into `ChannelGCSStore.validate_episode_assets_on_gcs()` so it asserts `RETIRED_VOICE_MODE` while keeping `clean_voice_label()` and `list_reference_files(category="voices")` green.
   - `tests/test_fs037_part1_image_studio_engine.py`: Verify `channels/knightcore/episode.mp4 -> 403 FORBIDDEN_MEDIA_PATH` and `rewriteTo` promotion stay 100% green without regression.
   - `tests/test_fs040_part2_prompt_compiler_api_and_ui.py`: Update any assertion expecting removed `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` / `PROMPT_COMPILE_TIMEOUT` while keeping all `lint_qwen_image_prompt`, `resolve_compiler_canvas_dimensions`, and `compile_qwen_image_prompt` tests green.
   - `tests/test_fs042_part1_relay_grid_and_caps.py`: Replace any `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` import with `load_prompt("minimax_h3_ref2va.md")` and opt-in `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING="1"` where experimental chaining grids are explicitly tested.

### 6.2 New Verification Suite (`tests/test_fs050_part2_native_audio_compilers_and_image_gates.py`)
Must prove EVERY Part 2 `{correct required outputs}` against real runtime modules and live loopback HTTP GCS + fake-transport/fake-CLI boundaries (zero shallow mocks masking real code paths):
1. **Zero Inline Prompts & Live Disk Loading (`B-02`, `EC-02`):** Static AST inspection confirming `0` inline LLM system prompt constants across `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`; live temp runtime root proving missing/deleted `.md` fails fast with `PROMPT_FILE_MISSING` (`500`).
2. **Pure Native Audio & `RETIRED_VOICE_MODE` (`B-03`, `EC-14`):** Reject `voice_swap`, `precision_override`, `legacy_timbre`, `voice_references`, `voice_refs`, `assets.voices`, locked `dialogue_track`, `<Audio 1>` across `channels`, `episode_compiler` (all 5 entrypoints), `batch_queue` (all 3 enqueue/transition entrypoints), and `dialogue_assembler` (`0` LLM calls, `0` GCS writes); prove character ref carrying `default_character_ref` / `voice_id` attaches cleanly as a pure visual reference with `voice_mode == "native"` and `dialogue_mode == "non_verbal_only"`. Verify `LANGUAGE.md` updated.
3. **Canonical 6-Key `voice_profile` & Off-Screen Voiceover (`§3.4`, `EC-15`):** Exact 6-key acceptance (all 11 languages), `MISSING_VOICE_PROFILE`, `INVALID_VOICE_PROFILE` (missing key, extra key, unsupported language, empty acoustic field), `VOICE_PROFILE_DRIFT` across cuts, `NON_VISUAL_ENTITY_IN_FRAME`, `INVALID_SPEAKER_SLOT_KIND` on `set`/`style`, and deterministic `Off-screen speaker (Sx) ... says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.` rendering.
4. **Immutable `ref_id` Registry, Fail-Fast Slot Bijection & Blocklist Deletion (`B-04`, `EC-16`, `EC-17`):** `REF_ID_IMMUTABILITY_VIOLATION`, `DUPLICATE_CLIP_REF_ID`, `SIMULTANEOUS_BASE_AND_VARIANT_REF`, `MISSING_VISUAL_REFS`, `REF_CONTEXT_OVERFLOW`; prove `_to_subject_tokens()` & `format_ref2va_prompt()` fail fast with `INVALID_PICTURE_SLOT` (zero `"another character"`, `""`, or slot `0` clamping); verify `PROHIBITED_FABRICATED_*` deleted and ordinary nouns (`man`, `woman`, `hands`, `hair`, `corridor`, `hallway`, `ceiling`, `fluorescent`) pass `validate_ref2va_prompt()` in `<= 15 ms`.
5. **Stateless Zero-Halo Director Compiler, Per-Clip Realism LoRA & Repair Loop (`§3.5`, `EC-16`, `EC-17`):** Mixed silent + talking photorealistic `realism_30step` chapter preserves `realism_30step` at episode level, sets `realism_lora_active=True` (`r34l1sm` in `summary:`) on silent clip and `realism_lora_active=False` (zero `r34l1sm`, `FORBIDDEN_PROFILE_COMBO` if injected) on talking clip; `compile_director_clip()` produces `O(1)` (`<= 12 KiB`) user prompt with two-bucket `ALREADY VISIBLE ON ATTACHED REFERENCE` vs `OCCURS IN THIS SHOT`, zero `prev_desc[:1400]`, zero random `camera_styles`, zero `_dialogue_word_pacing_hint()`, zero `"Candid handheld view"`; exercises Tier 1 (`<= 2` retries) + Tier 2 (`<= 2` `director_repair_fn` hops) and terminal `CLIP_COMPILE_VALIDATION_EXHAUSTED` (`422`); enforces `CHAINING_DISABLED_UNPROVEN` without `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1` and succeeds when opted in.
6. **Universal LLM Wiring, Zero Timeouts & Pre-Flight Vision Gate (`B-06`, `B-08`, `EC-04`, `EC-18`):** Verify `"auto"` default across `channels`, `episode_compiler`, `image_prompt_compiler`, `character_swap` (including `character-swap` legacy `default_compiler_backend` read); prove `0` arbitrary `20s`–`75s` compile timeouts, `0` `enable_thinking=False`, `0` `temperature=0.3`, `0` `DEFAULT_AGY_COMPILER_EFFORT`, `0` `gemini-4-hydrogen-low`, and `0` `agy` suffix+effort crashes; prove text-only HF/OpenAI-compat model fails fast with `VISION_NOT_SUPPORTED` (`422`) on `compile_qwen_image_prompt(references=[...])` with `0` GCS downloads; prove `CancellationToken` aborts active compile cleanly; prove `character_swap` `verbatim` runs `< 10 ms` offline (`0` LLM calls).
7. **Atomic 3-Gate `image_studio.py` Expansion & Live Loopback `rewriteTo` Metadata (`B-05`, `EC-12`):** Gate 1 accepts `image_studio/`, `refs/`, `refs/state_variants/<entity_id>/<state_hash>.png`, and `channels/<cid>/sets/<filename>`, rejects non-set `channels/<cid>/*` & nested `sets/a/b.png` with `403 FORBIDDEN_MEDIA_PATH`, rejects traversal/control chars with `400 INVALID_MEDIA_PATH`; Gate 2 maps `channels/<cid>/sets/<filename>` to `"library_ref"` identically in `image_studio.py` & `image_prompt_compiler.py`; Gate 3 promotes `out_01.png` via zero-download `rewriteTo` to `refs/state_variants/<entity_id>/<state_hash>.png` persisting `provenance` + `style_label` metadata verified by loopback GCS `head_object`, failing fast with `MISSING_STYLE_LABEL` (`400`) when stylized without matching `style_label`; `lint_qwen_image_prompt()` runs `<= 5 ms` catching `RATIO_OR_RES_IN_PROMPT`, `SINGLE_EDIT_EXPLICIT_TAG`, and `TOO_MANY_REFERENCE_IMAGES`.
8. **Packaging Parity & Cold Import Guard:** Verify `0` new/deleted `.py` files under `platodoom/`, 198-entry `RUNTIME_BUNDLE_MANIFEST` parity across `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py` (using Part 1's parity test), and `<= 500 ms` fresh subprocess cold import of all Part 2 modules.

