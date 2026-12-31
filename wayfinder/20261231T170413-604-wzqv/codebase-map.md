# Codebase & Runtime Dataflow Map — FS-050 Part 2 of 7

**Run ID:** `20261231T170413-604-wzqv`  
**Branch:** `agent/codebase-mapper-20261231T170413-604-wzqv`  
**Authoritative Spec:** `functional_specification_050.md` — **Part 2 of 7 Scope Override ONLY** (`§3.1 [zero inline prompts]`, `§3.3.1`, `§3.3.3`, `§3.4`, `§3.5`, `§3.6.2`–`§3.6.3 [compiler wiring]`, `B-02`–`B-06`, `B-08`, `EC-02`, `EC-04`, `EC-11`–`EC-18`).  
**Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{sufficient}`).  
**Baseline Prerequisite:** Merged FS-050 Part 1 (`b7c1cf1`) already provides `platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, all 12 externalized `.md` prompts in `platodoom/films_prompts/`, and 198-entry `RUNTIME_BUNDLE_MANIFEST` parity across `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py`.

---

## 1. Current Project Shape, Scope Boundaries & Entry Points

### 1.1 Part 2 Owned Modules (ZERO New Runtime `.py` Files Under `platodoom/`)
Preserving Part 1's 198-entry `RUNTIME_BUNDLE_MANIFEST` parity requires **zero new runtime `.py` files under `platodoom/`**. All Part 2 edits belong strictly inside existing modules and tests:

| File | Lines | Role in Part 2 |
|---|---:|---|
| `platodoom/channels.py` | 14,857 | Core Ref2VA video domain engine: prompt formatting/validation, slot bijection, immutable `ref_id` registry, 6-key `voice_profile`, per-clip `realism_lora_active`, episode manifest validation, `ChannelGCSStore`, compiler backend preferences. |
| `platodoom/visual_styles.py` | 1,277 | Visual style presets, `normalize_reference_provenance()`, `style_label_matches_visual_style()`, `resolve_effective_clip_provenance()`, `resolve_effective_visual_retention()`, `resolve_ref_image_size()`. |
| `platodoom/episode_compiler.py` | 6,447 | MiniMax-H3 Ref2VA episode, single-clip, reroll, and verbatim compilers; currently holds inline prompt #1, legacy timeouts, hardcoded `agy` effort/suffix bugs, `enable_thinking=False`, `prev_desc[:1400]`, random `camera_styles`, `_dialogue_word_pacing_hint()`, `'Candid handheld view'`, episode-wide `has_talking_clips`, and legacy voice hooks. |
| `platodoom/image_prompt_compiler.py` | 1,955 | Qwen-Image-2.1 T2I & Edit multimodal compiler + pure-stdlib linter; currently holds inline prompts #2 & #3, `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0`, `DEFAULT_AGY_COMPILER_EFFORT`, `agy` suffix+effort crash, `temperature=0.3`, and hardcoded 2-backend (`agy-local`, `gemini`) routing. |
| `platodoom/character_swap.py` | 1,917 | MiniMax-H3 Character Swap V1.5 (`true_replace` + `meld`) compiler & manifest validator; currently holds inline prompts #4 & #5, `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"`, `75s`/`45s`/`20s` timeouts, and `enable_thinking=False`. |
| `platodoom/batch_queue.py` | 3,661 | GCS FIFO batch queue store (`queue/{episodes,swap}/`, `platodoomsocial/queue/`); currently inspects `dialogue_track` locks in `_compute_episode_manifest_metadata()` and accepts legacy voice payloads on enqueue/transition. |
| `platodoom/dialogue_assembler.py` | 1,530 | Legacy Precision Override FFmpeg dialogue track assembler (`precision_override`). Still listed in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py`) and imported by deferred `films.py` & `films_colab.py` — MUST NOT be deleted in Part 2; decouple all Part 2 video callers and make its video-coupling entrypoints fail fast with `RETIRED_VOICE_MODE`. |
| `platodoom/image_studio.py` | 1,931 | Qwen-Image-2.1 GCS store & validator housing all 3 Image Studio path/source/promotion gates (`ALLOWED_MEDIA_PROXY_PREFIXES` / `validate_media_proxy_path()`, `derive_reference_source_kind()`, `promote_output_to_reference_library()`) plus `VALID_COMPILER_BACKENDS`. |
| `platodoom/gcs_storage.py` | 4,072 | Low-level GCS REST client (`FilmsGCSStore`). Needs optional additive `custom_metadata` parameter on `copy_or_move_object()` (`L2295`) so server-side `rewriteTo` atomically persists `provenance` + `style_label` metadata with zero download and zero extra RTTs. |
| `LANGUAGE.md` | 51 | Authoritative domain glossary (`L44`: `{Custom Clip Builder}` still states `<= 3 voice limits` — update to `1..9` visual refs and pure native audio per §3.4 #3). |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`<br>`tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`<br>`tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`<br>*(+ new Part 2 test suite)* | 1,763<br>1,326<br>1,317 | Existing test suites asserting legacy `voice_swap`, `precision_override`, `legacy_timbre`, `PROHIBITED_FABRICATED_*` blocklists, and inline prompt strings that must migrate cleanly while preserving standalone `platodoom/voice_studio.py` 100% green. |

### 1.2 Strictly Deferred Boundaries (DO NOT EDIT in Part 2)
Do NOT edit: `platodoom/config.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, or `server/`.

### 1.3 Merged Part 1 Foundations Available for Reuse (Read-Only Dependencies)
1. **`platodoom/prompt_loader.py` (`L1-380`, Layer 0 pure stdlib, `< 5 ms` cold import):**
   - `CANONICAL_COMPILER_PROMPTS = ("minimax_h3_ref2va.md", "qwen_image_2_1_t2i.md", "qwen_image_2_1_edit.md", "character_swap_true_replace.md", "character_swap_refiner.md")` (`L28-34`)
   - `load_prompt(name, *, runtime_root=None, env=None, require_canonical=False) -> str` (`L165`) / alias `load_films_prompt` (`L257`) — reads raw UTF-8 `.md` directly from `<active_runtime_root>/platodoom/films_prompts/<name>` on every call with zero caching and zero inline fallbacks; raises `PromptFileMissingError` (`code="PROMPT_FILE_MISSING"`, `status_code=500`, `L69`) on missing/empty/frontmatter/traversal files.
2. **All 5 Externalized Compiler `.md` Prompts Verified Present in `platodoom/films_prompts/`:**
   - `platodoom/films_prompts/minimax_h3_ref2va.md` (48 lines, 7,673 B) — already includes World-Delta State Fidelity (`ALREADY VISIBLE ON ATTACHED REFERENCE` vs `OCCURS IN THIS SHOT`), independent slot bijection, and pure native dialogue contract (`SPEAKER VOICE PROFILES`, `Off-screen speaker (Sx)`, zero `<Audio N>`).
   - `platodoom/films_prompts/qwen_image_2_1_t2i.md` (15 lines, 2,270 B)
   - `platodoom/films_prompts/qwen_image_2_1_edit.md` (21 lines, 3,191 B)
   - `platodoom/films_prompts/character_swap_true_replace.md` (5 lines, 390 B)
   - `platodoom/films_prompts/character_swap_refiner.md` (8 lines, 1,758 B)
3. **`platodoom/llm_providers.py` (`L1-6511`, Universal Provider-Agnostic LLM Registry):**
   - `normalize_provider_spec(backend, *, preset=None, base_url=None, model_id=None, config=None, env=None) -> Tuple[str, Optional[str]]` (`L850`) — maps `"auto"`, `"agy-local"`, `"hf_router"`, `"anthropic"`, `"gemini"`, `"claude_cli"`, `"codex_cli"`, `"gemini_cli"`, `"qwen3.8-27b"` → `("openai_compat", "colab_supervisor")`, `"openai_compat"`, and every preset (`openrouter`, `openai`, `xai`, `ollama`, `lmstudio`, `llamacpp`, `mlx`, `colab_supervisor`, `custom`).
   - `resolve_provider(backend="auto", ...) -> ResolvedProvider` (`L1109`) & `resolve_auto_provider(...)` (`L933`) & `get_llm_providers_status(...)` (`L1251`).
   - `probe_model_capabilities(...) -> ModelCapabilityDescriptor` (`L3778`) & `validate_preflight_capabilities(descriptor, *, thinking="default", has_images=False, has_tools=False, manual_wire_protocol=None) -> str` (`L4009`) — enforces `VISION_NOT_SUPPORTED` (`EC-04`), `UNSUPPORTED_THINKING_EFFORT` (`EC-06`), `HF_ROUTER_MODEL_UNROUTABLE`, `HF_ROUTER_PROVIDER_UNAVAILABLE`, and mutual exclusion of `agy` effort-suffixed `--model` vs `--effort` (`build_agy_cli_command`, `L4783`).
   - `invoke_llm_structured_json(*, system_prompt, user_prompt, response_schema=None, backend="auto", preset=None, base_url=None, model_id=None, api_key=None, thinking=None, images=(), tools=(), messages=None, max_tokens=None, temperature=None, top_p=None, top_k=None, logprobs=None, manual_wire_protocol=None, stream=False, cancel_token=None, config=None, env=None, refresh_capabilities=False, transport_fn=None, subprocess_fn=None) -> LLMInvocationResult` (`L5684`) — zero arbitrary LLM read timeouts (`read_timeout_sec=None`, `CONNECT_TIMEOUT_SEC=10.0`), POSIX PGID cancellation (`CancellationToken`, `L1493`), `0o700` `IsolatedScratchDir` (`L1625`), secret scrubbing (`scrub_secrets_text` `L369`, `redact_llm_payload` `L402`), exclusive reasoning extraction, and strict schema validation.
   - `CompileJobManager` (`L6120`) & `get_default_compile_job_manager()` (`L6425`) — reusable thread-safe cancellable async job manager (`queued | compiling | repairing | completed | failed | cancelled`).
   - `LLMProviderError` (`L446`) — structured error carrying `.code`, `.status_code`, `.provider_id`, `.model_id`, `.details`, `.to_dict()`.

---

## 2. End-to-End Runtime Dataflow & Storage Map

### 2.1 Video Ref2VA Compilation & Episode Manifest Flow
1. **Inputs (`compile_episode_prompts`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_verbatim_episode` in `platodoom/episode_compiler.py`):**
   - Channel preferences loaded from `~/.platodoom/config.json` via `channels.get_channel_preferences()` (`channels.py:8108`).
   - Visual references (`people`, `assets/{props,weapons,vehicles}`, `sets`/`scenes`, `styles`, and after Part 2: `refs/state_variants/<entity_id>/<state_hash>.png`) normalized and assigned clip-local `<Picture 1..K>` / `<Subject 1..S>` via `channels.compute_visual_slot_layout()` (`channels.py:1501`).
   - **Current Legacy Voice Branching (TO RETIRE):** `resolve_clip_voice_mode()` (`channels.py:3529`) routes clips into `precision_override` (locked `dialogue_track` → `dialogue_assembler.py`), `voice_swap` (`Seed-VC`/`RVC` via `validate_clip_voice_swap()` + `validate_voice_swap_dialogue_present()`), `legacy_timbre` (`voice_references` → `<Audio 1..3>`), or `native`.
   - **Current Episode-Wide LoRA Downgrade (TO FIX):** `episode_compiler.py` (`L4151`, `L4564`, `L6005`) passes `has_talking_clips=True` into `channels.resolve_effective_render_profile_for_style()` (`channels.py:7895-8015`), which downgrades the entire episode from `realism_30step` to `base_20step`/`base_30step`, stripping Realism LoRA from silent clips in mixed photorealistic chapters.
   - **Current Siloed LLM Invocation (TO UNIFY):** Inline `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L151`) sent directly to `_invoke_headless_agy()` (`L500`, hardcoded `DEFAULT_AGY_COMPILER_EFFORT="medium"`, `DEFAULT_AGY_COMPILER_MODEL="gemini-4-neon-medium"`, suffix+effort Exit 1 bug at `L565`), `gemini_compiler.invoke_gemini_structured_json()` (`min(45.0, ...)` clamp at `L4632, L5299, L6349`), or `_compile_via_warm_qwen()` (`L4192`, `timeout=40`, `enable_thinking=False`).
   - **Current Prompt Assembly & Validation (`channels.py`):**
     - `format_ref2va_prompt()` (`channels.py:5850`) calls `_to_subject_tokens()` (`L5974`) and sibling lambdas (`L6198-6246`), silently clamping out-of-range `<Picture K>`/`<Subject S>`/`<Set M>`/`<Item M>` to `"another character"` / `""` / slot `0`, and falls back to `"Candid handheld view"` (`L6071`).
     - `validate_ref2va_prompt()` (`channels.py:6720`) validates 6 sections, `<Picture K>`/`<Subject S>` bijection, `[Shot N]` timecodes, `r34l1sm` rules, `<d>[Language] ...</d>` syntax, plus currently enforces `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L7260`) and `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` (`L7279`) blocklists.
   - **GCS Persistence (`ChannelGCSStore.publish_episode_manifest()`, `channels.py:14174`):**
     - Calls `validate_episode_manifest(..., strict_profile=True, reject_stale_clips=True)`.
     - Currently calls `dialogue_assembler.ensure_episode_dialogue_tracks_assembled()` (`L14210`) when any clip has a locked `dialogue_track`.
     - Calls `validate_episode_assets_on_gcs()` (`L13981`) to `head_object` every referenced visual/music asset (currently also checks `voice_references`, `dialogue_track` WAVs, and `voice_swap` `refs/voices/<id>/master_ref.wav`).
     - Writes `channels/<cid>/episodes/<ep_id>/episode.json` to `{GCS Single Source of Truth}`.
2. **Batch Queue Enqueue (`platodoom/batch_queue.py`):**
   - `enqueue_studio_episode_job()` (`L1408`) calls `store.publish_episode_manifest()` and writes `queue/episodes/<batch_job_id>.json` using `_compute_episode_manifest_metadata()` (`L337`).
   - `enqueue_website_submission_job()` (`L1744`) writes `PENDING_COMPILE` records; `transition_compiled_job_to_queued()` (`L1893`) publishes and CAS-transitions `PENDING_COMPILE -> QUEUED`.

### 2.2 Qwen-Image-2.1 Prompt Compilation & Image Studio Storage Flow
1. **Prompt Compilation (`platodoom/image_prompt_compiler.py`):**
   - `lint_qwen_image_prompt()` (`<= 5 ms` pure stdlib) & `resolve_compiler_canvas_dimensions()` (`L496`).
   - `_stage_references_for_compilation()` (`L692`) calls `image_studio.validate_media_proxy_path()` (`L725`) and `image_studio.derive_reference_source_kind()` (`L726`), fetches unique GCS objects concurrently (`<= 4` workers, read-only), and downscales `> 1,048,576 px` images into an isolated `0o700` temp dir.
   - `compile_qwen_image_prompt()` (`L1736`) currently uses inline `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT` (`L73`) / `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT` (`L90`), enforces `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` (`L41`, `L1820`), and dispatches only to local `_invoke_agy_local_compiler()` (`L1064`, suffix+effort crash + `DEFAULT_AGY_COMPILER_EFFORT`) or `_invoke_gemini_multimodal_compiler()` (`L1321`, `temperature=0.3`).
2. **Image Studio GCS Storage & 3 Gates (`platodoom/image_studio.py`):**
   - GCS namespace: `image_studio/{session/{active,control}.json, inbox/<job_id>.json, jobs/<job_id>/{job.json,outputs/out_XX.png}, uploads/<upload_id>.<ext>}`.
   - **Gate 1:** `ALLOWED_MEDIA_PROXY_PREFIXES = ("image_studio/", "refs/")` (`L61`) enforced by `validate_media_proxy_path()` (`L463-493`) — currently blocks `channels/<cid>/sets/<filename>` with `403 FORBIDDEN_MEDIA_PATH`.
   - **Gate 2:** `derive_reference_source_kind()` (`L496-525`) — currently accepts only `refs/`, `image_studio/uploads/`, and `image_studio/jobs/`.
   - **Gate 3:** `promote_output_to_reference_library()` (`L1799-1922`) — server-side GCS `rewriteTo` via `gcs.copy_or_move_object()` (`gcs_storage.py:2295`) into `refs/{people,scenes,styles}/<name>.png` or `refs/assets/{props,weapons,vehicles}/<name>.png`; currently lacks `refs/state_variants/<entity_id>/<state_hash>.png` support and does NOT persist dual `provenance` + `style_label` custom metadata.
   - **Existing Repo GCS Provenance Metadata Convention (verified in `platodoom/films.py:30018-30043` and `platodoom/channels.py:13180-13200`):** Custom GCS metadata keys are `"provenance"` (`"stylized"` or `"raw_photo"`) and `"style_label"` (non-empty string when stylized, omitted or `""` when photorealistic).

### 2.3 Character Swap Compilation Flow (`platodoom/character_swap.py`)
- `compile_character_swap_prompt()` (`L1195`):
  - `verbatim` fast path (`< 10 ms`, 0 LLM calls) preserved.
  - `true_replace` and `meld` modes currently use inline `CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT` (`L868`) and `CHARACTER_SWAP_REFINER_SYSTEM_PROMPT` (`L883`).
  - Hardcodes `PLATODOOM_SWAP_AGY_MODEL` default `"gemini-4-hydrogen-low"` (`L1336`), `swap_timeout = 75.0` (`L1341`), Gemini `min(45.0, ...)` (`L1354`), and warm Qwen `ColabClient(..., timeout=20)` + `enable_thinking=False` (`L1421-1429`).

---

## 3. Existing Modules & Functions to Reuse / Extend

| Module | Symbol & Signature | Reuse / Extension Strategy |
|---|---|---|
| `platodoom/prompt_loader.py` | `load_prompt(name, *, runtime_root=None, env=None, require_canonical=False) -> str`, `PromptFileMissingError` | Call dynamically at every compile invocation in `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`. Zero inline fallback. |
| `platodoom/llm_providers.py` | `invoke_llm_structured_json(...)`, `normalize_provider_spec(...)`, `resolve_provider(...)`, `get_llm_providers_status(...)`, `CancellationToken`, `CompileJobManager`, `LLMProviderError` | Single execution path for all 3 compilers (`episode_compiler`, `image_prompt_compiler`, `character_swap`). Map `LLMProviderError` cleanly (preserving error codes like `VISION_NOT_SUPPORTED`, `NO_LLM_COMPILER_CONFIGURED`, `UNSUPPORTED_THINKING_EFFORT`, `THINKING_PARAM_REJECTED_BY_PROVIDER`, `COMPLETION_TRUNCATED_LENGTH`, `LLM_REQUEST_CANCELLED`). |
| `platodoom/visual_styles.py` | `normalize_reference_provenance(provenance, *, already_stylized=None, style_label=None)` (`L730`), `style_label_matches_visual_style(style_label, visual_style)` (`L757`), `resolve_effective_clip_provenance(ref, visual_style)` (`L1056`), `resolve_effective_visual_retention(ref, visual_style)` (`L885`) | Reuse directly inside `image_studio.promote_output_to_reference_library()` for dual stylized provenance verification (`MISSING_STYLE_LABEL`) and inside `channels.py` for immutable `ref_id` stylized auto-preservation (`provenance == "stylized"` AND `style_label_matches_visual_style() == True`). Confirm `_infer_ref_kind()` (`L817`) respects explicit `kind` on `refs/state_variants/<entity_id>/<state_hash>.png`. |
| `platodoom/channels.py` | `compute_visual_slot_layout(references)` (`L1501`), `validate_clip_frame_roles(...)` (`L1375`), `validate_detailed_description_shot_timecodes(...)` (`L1579`), `_find_invalid_speaker_slot_bindings(...)` (`L6660`), `validate_dialogue_tags_syntax(...)` (`L5257`), `SUPPORTED_VOICE_LANGUAGES` | Extend `compute_visual_slot_layout()` / `validate_ref2va_prompt()` / `validate_episode_manifest()` rather than creating parallel shadow validators. Reuse `SUPPORTED_VOICE_LANGUAGES` (verify exact 11 MiniMax-H3 languages: `Arabic`, `Chinese`, `English`, `French`, `German`, `Italian`, `Japanese`, `Korean`, `Portuguese`, `Russian`, `Spanish`). |
| `platodoom/gcs_storage.py` | `FilmsGCSStore.copy_or_move_object(src_path, dst_path, *, delete_source=False, conflict_policy="unique_suffix")` (`L2295`) | Extend with optional `custom_metadata: Optional[Mapping[str, str]] = None` (merging preserved source metadata + `contentType` into the GCS `rewriteTo` JSON resource body when provided, keeping `data=b""` when `None` for 100% backward compatibility). |
| `platodoom/image_studio.py` | `validate_media_proxy_path(object_path)` (`L463`), `derive_reference_source_kind(gcs_object_path, explicit_kind=None)` (`L496`), `promote_output_to_reference_library(...)` (`L1799`) | Shared single source of truth already imported by `image_prompt_compiler.py:705-707` — expanding these 3 functions atomically upgrades both Image Studio and `image_prompt_compiler.py`. |

---

## 4. Exact Code Edits, Additions, Root-Cause Fixes & Caller Boundaries

### 4.1 `platodoom/channels.py`
1. **Delete Legacy Lexical Blocklists (B-04 / §3.5 / EC-17):**
   - Delete `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L249-267`), `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` (`L268-289`), `find_fabricated_anatomy_terms()` (`L4055-4110`), `find_fabricated_set_architecture_terms()` (`L4113-4176`), and their calls in `validate_ref2va_prompt()` (`L7260-7338`) and `validate_episode_manifest()` (`L10114-10157`). Ordinary narrative nouns (`man`, `woman`, `hands`, `hair`, `corridor`, `hallway`, `ceiling`, `fluorescent`) MUST pass cleanly.
2. **Retire Non-Native Video Voice Modes & Fail Fast with `RETIRED_VOICE_MODE` (B-03 / §3.4 / EC-14):**
   - Restrict `VALID_CLIP_VOICE_MODES` (`L204`) to `("native",)` (defining `RETIRED_CLIP_VOICE_MODES = ("voice_swap", "precision_override", "legacy_timbre")` for explicit `RETIRED_VOICE_MODE` HTTP 400 error mapping).
   - Add canonical fail-fast helper (e.g., `assert_pure_native_video_audio(...)` / inside `validate_clip_voice_mode()`, `resolve_clip_voice_mode()`, `validate_clip_reference_caps()`, `format_ref2va_prompt()`, `validate_ref2va_prompt()`, `validate_episode_manifest()`) raising `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` whenever:
     - `voice_mode` is in `{"voice_swap", "precision_override", "legacy_timbre"}`;
     - non-empty `voice_swap`, `voice_references`, `voice_refs`, or episode `assets.voices` is supplied;
     - `dialogue_track` is locked (`mode == "voice_studio_locked"` or non-empty `lines`);
     - `<Audio N>` tokens appear in any video prompt section.
   - Remove `voice_swap`, `dialogue_track`, and `voice_references` verification/assembly hooks from `validate_episode_assets_on_gcs()` (`L14011-14155`) and remove `from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled` (`L14205-14232`) from `publish_episode_manifest()`.
   - `default_character_ref` overlap (`EC-14`): In `resolve_clip_voice_mode()` (`L3569-3574`) and `resolve_effective_clip_dialogue_mode()` (`L5231-5241`), NEVER promote a character ref into `voice_swap` just because a Voice Studio voice lists `default_character_ref` (or legacy `voice_id` metadata when `voice_mode` is absent/native); attach cleanly as a pure visual reference with zero `{errors}`. Preserve `list_reference_files(category="voices")` (`L13203-13256`) read-only metadata for standalone Voice Studio (`platodoom/voice_studio.py`).
   - Update `validate_clip_reference_caps()` (`L2182-2260`): enforce strictly `1 <= len(visual_refs) <= 9` and reject non-empty `voice_refs` with `RETIRED_VOICE_MODE`.
3. **Canonical 6-Key JSON `voice_profile` Contract (§3.4 #1–#2 / EC-15):**
   - Add canonical constants & validators in `channels.py`:
     - `VOICE_PROFILE_REQUIRED_KEYS = ("language", "pitch", "timbre", "pace", "cadence", "accent")`
     - `MINIMAX_STABLE_VOICE_LANGUAGES = ("Arabic", "Chinese", "English", "French", "German", "Italian", "Japanese", "Korean", "Portuguese", "Russian", "Spanish")` (exact 11 languages)
     - `validate_voice_profile(raw_profile, *, required=True, entity_id=None)` → fails fast with `MISSING_VOICE_PROFILE` / `INVALID_VOICE_PROFILE` (requires exact 6 keys, `language` in 11 stable languages, non-empty acoustic strings for `pitch`/`timbre`/`pace`/`cadence`, string `accent` defaulting `""`, rejects extra/missing keys or non-string values).
     - `validate_voice_profile_immutability(existing_profile, candidate_profile, *, entity_id=None)` → fails fast with `VOICE_PROFILE_DRIFT` on any cross-cut/cross-chapter mutation.
     - Enforce `appears_visually: false` exclusion from `visible_asset_ids` / visual `references` (`NON_VISUAL_ENTITY_IN_FRAME`) and verify `INVALID_SPEAKER_SLOT_KIND` (`L6660`, `L7092`) blocks `set`/`style` on-screen speakers.
     - Support deterministic native off-screen voiceover phrasing (`Off-screen speaker (Sx) ... says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.`).
4. **Immutable `ref_id` Registry & Fail-Fast Slot Bijection (B-04 / §3.5 #1–#2 / EC-16):**
   - Add `RefRegistry` / `validate_ref_id_registry()` enforcing globally unique immutable `ref_id -> { object_path (under refs/ or channels/<cid>/sets/), gcs_uri, generation, kind (person|set|prop|weapon|vehicle|style), frame_role, provenance (raw_photo|stylized), style_label, entity_id, state_hash, active_deltas, retention_mode }`:
     - Rebinding an existing `ref_id` to a different `object_path` fails fast with `REF_ID_IMMUTABILITY_VIOLATION`.
     - Duplicate `ref_id` within one clip's `references` fails fast with `DUPLICATE_CLIP_REF_ID`.
     - Simultaneous `v0_base` + state-variant binding for the same `entity_id` in one clip fails fast (EC-11).
     - Support `refs/state_variants/<entity_id>/<state_hash>.png` in `_extract_canonical_ref_coords()`, `validate_episode_manifest()`, and `validate_episode_assets_on_gcs()`.
   - **Eliminate ALL Silent Slot Clamping in `format_ref2va_prompt()` (`L5955-6010` AND `L6198-6246`):**
     - Replace `_convert_picture_token_for_scene()` (`L5955`), `_clamp_or_format_subject_slot()` (`L5963`), `_clamp_or_format_audio_slot()` (`L5969`), `_sub_set` (`L5994`), `_sub_item` (`L6002`), and the `subject_definitions` lambdas (`L6198-6246`) so ANY out-of-range `<Picture K>`, `<Subject S>`, `<Set M>`, or `<Item M>` raises `FilmsValidationError("INVALID_PICTURE_SLOT", status_code=400)` immediately (and any `<Audio N>` raises `RETIRED_VOICE_MODE`), NEVER substituting `"another character"`, `"the subject"`, `""`, or slot `0`.
   - Remove hardcoded `"Candid handheld view capturing the physical action in frame."` fallback (`L6071`).
5. **Per-Clip Realism LoRA (`realism_lora_active`) & Episode-Mode Expansion (B-04 / §3.5 #3–#4 / EC-17):**
   - Expand `VALID_EPISODE_MODES` (`L370`) to include `"director_chapter"`: `("custom_clip_builder", "multi_scenario_montage", "continuous_narrative", "director_chapter")`.
   - Add `resolve_clip_realism_lora_active(render_profile, *, visual_style=None, dialogue_mode="non_verbal_only", has_spoken_dialogue=False, detailed_description="") -> bool`:
     - `True` ONLY when photorealistic (`not is_stylized`) AND `render_profile.use_realism_lora is True` (e.g., `realism_30step`) AND clip is silent (`dialogue_mode == "non_verbal_only"` and zero spoken turns / zero `<d>` tags).
     - `False` on talking clips (`dialogue_allowed` / `>= 1` spoken line / `<d>` tag), stylized clips, `base_*`, or `turbo_8step`.
   - **Fix `resolve_effective_render_profile_for_style()` (`L7895-8015`):** REMOVE the episode-wide `if has_talking_clips and bool(resolved.get("use_realism_lora")):` downgrade (`L7997-8011`) so mixed photorealistic chapters retain `realism_30step` at the episode level while each clip persists explicit `realism_lora_active: bool` (`True` on silent clips with `r34l1sm` in `summary:`, `False` on talking clips with zero `r34l1sm` and `FORBIDDEN_PROFILE_COMBO` enforcement). **Preserve `has_talking_clips: bool = False` and `has_precision_override: bool = False` as accepted no-op keyword arguments** so deferred `platodoom/films.py:29436` does not raise `TypeError`!
   - Enforce `transition_from_previous` defaulting to `"cut"` and gate `chain_from_previous=True` behind `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1`, raising `FilmsValidationError("CHAINING_DISABLED_UNPROVEN", status_code=400)` when unflagged (§3.5 #3, EC-16).
6. **Universal Compiler Backend Validation (`L401-402, L8121-8123, L8377-8380`):**
   - Change `DEFAULT_COMPILER_BACKEND = "auto"`.
   - Validate `compiler_backend` via `platodoom.llm_providers.normalize_provider_spec()` (accepting `"auto"` and all Lane 1/Lane 2 providers + `"qwen3.8-27b"`), and read legacy `default_compiler_backend` key on `character-swap` when `compiler_backend` is absent (`§3.1 #4`).

### 4.2 `platodoom/visual_styles.py`
- Verify `resolve_effective_clip_provenance()` (`L1056-1139`) and `style_label_matches_visual_style()` (`L757-814`): already enforce dual check `stored_prov == "stylized" and style_label_matches_visual_style(style_label, visual_style)` (`L1124`).
- Add/confirm a clean validation helper (e.g., `validate_stylized_promotion_provenance(provenance, style_label, *, visual_style=None)`) or check `_infer_ref_kind()` (`L817-834`) so `refs/state_variants/<entity_id>/<state_hash>.png` records carrying `kind` resolve accurately and stylized promotions missing/mismatching `style_label` fail fast with `MISSING_STYLE_LABEL` (`EC-12`).
- Keep all existing retention defaults (`person` and `set` → `fully_preserved`, `style` → `attribute_transfer`, `<= 1536 px` cap) 100% intact.

### 4.3 `platodoom/episode_compiler.py`
1. **Zero Inline System Prompts (B-02 / §3.1 #2 / EC-02):**
   - Delete `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L151-200`) and `REF2VA_PROMPT_REFINER_SYSTEM_PROMPT` (`L201`).
   - Load `load_prompt("minimax_h3_ref2va.md", env=eff_env)` dynamically on every compile invocation (failing fast with `PROMPT_FILE_MISSING` if missing/empty).
2. **Wire Universal Provider Registry & Zero Arbitrary Compile Timeouts (B-06, B-08 / §3.6.2–§3.6.3 / EC-18):**
   - Delete `DEFAULT_AGY_COMPILER_EFFORT = "medium"` (`L147`), `DEFAULT_AGY_COMPILER_MODEL = "gemini-4-neon-medium"` (`L146`), finite `--print-timeout` / `min(45.0, ...)` Gemini clamps (`L4632, L5299, L6349`), `timeout=40` (`L4251`), `enable_thinking=False` (`L4259`), and the `agy` suffix+effort Exit 1 bug (`L545-566`).
   - Route LLM execution across `compile_episode_prompts()`, `reroll_single_clip()`, `compile_single_custom_clip()`, and new stateless Director clip compilation helper (`compile_director_clip()` or `compile_single_custom_clip(..., episode_mode="director_chapter", ...)`) through `platodoom.llm_providers.invoke_llm_structured_json()` with `backend="auto"` default, `thinking`, `model_id`, `preset`, `base_url`, `api_key`, `manual_wire_protocol`, `cancel_token`, and zero compile wall-clock timeout. Preserve `agy_runner_fn`, `qwen_client_fn`, `genai_client_fn`, plus `transport_fn`/`subprocess_fn` test injection hooks.
   - Update `get_compiler_capabilities()` (`L357`) to reflect `"auto"` default and merge universal provider registry status from `llm_providers.get_llm_providers_status()` while keeping legacy `backends["agy-local"|"gemini"|"qwen3.8-27b"]` keys intact for deferred `films.py` callers!
3. **Stateless Zero-Halo Director Clip Compilation & Defect Deletion (B-04 / §3.5 #3–#5 / EC-15..EC-17):**
   - Remove `prev_desc[:1400]` (`L1530`) cross-clip prose slicing; Director clips (`episode_mode == "director_chapter"` and `"cut"` default) compile completely statelessly with `O(1)` prompt envelope (`<= 12 KiB` typical) and zero prior-clip prose.
   - Disable/remove random `camera_styles` draws (`L4408-4411`, `L5137-5175`, `L6039-6067`) whenever Director `framing`/`motion` is provided (or `episode_mode == "director_chapter"`), honoring Director `framing` and `motion` directly.
   - Remove `_dialogue_word_pacing_hint()` (`L1378-1414`, `L1863`) from Director clip compilation (keep a clean pure-math helper only if non-Director legacy callers/tests import `_dialogue_word_pacing_hint`, or ensure it is never injected into Director prompts — note `tests/test_fs042_part1_relay_grid_and_caps.py` imports `_dialogue_word_pacing_hint` directly!).
   - Remove hardcoded `"Candid handheld view with clear action readability"` fallback (`L6246`).
   - Fix `_adapt_scenario_for_attached_refs()` (`L1988-2003`) to fail fast with `INVALID_PICTURE_SLOT` instead of silently replacing out-of-range `<Subject N>` with `"another character"`.
   - Support two-bucket World-Delta prompt sections (`ALREADY VISIBLE ON ATTACHED REFERENCE` vs `OCCURS IN THIS SHOT`) and clip-local `SPEAKER VOICE PROFILES` (6-key JSON `voice_profile` map for speakers in Clip `N` only, with `appears_visually: false` off-screen speakers excluded from `visible_asset_ids`).
   - Replace episode-wide `has_talking_clips` downgrade (`L4151`, `L4564`, `L6005`) with per-clip `realism_lora_active: bool` on every compiled clip dict, keeping episode-level `realism_30step` intact on mixed photorealistic chapters!
   - Retire `voice_swap`, `precision_override` (`dialogue_track`), and `legacy_timbre` (`voice_references` / `<Audio N>`) across all 4 entrypoints (`compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`, `compile_single_custom_clip`), failing fast with `RETIRED_VOICE_MODE` BEFORE any LLM call.
   - Add bounded validation & repair retry loop (`MAX_CLIP_COMPILE_RETRIES = 2` stateless retries with deterministic `validate_ref2va_prompt()` diagnostics; structured upstream repair payload flagging `04_shot_director` shot-spec defects up to `MAX_DIRECTOR_REPAIR_HOPS = 2`; terminal `FilmsError("CLIP_COMPILE_VALIDATION_EXHAUSTED", status_code=422)`).

### 4.4 `platodoom/image_prompt_compiler.py`
1. **Zero Inline System Prompts (B-02 / §3.1 #2 / EC-02):**
   - Delete `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT` (`L73-88`) and `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT` (`L90-112`).
   - Dynamically call `load_prompt("qwen_image_2_1_t2i.md", env=env)` when `n_refs == 0` and `load_prompt("qwen_image_2_1_edit.md", env=env)` when `n_refs >= 1`.
2. **Universal LLM Registry, Multimodal Vision Gate (`EC-04`), Zero Timeouts & Bug Fixes (B-06, B-08 / §3.6.2–§3.6.3):**
   - Delete `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` (`L41`) and all `60s` / `bounded_timeout` / `--print-timeout` clamps (`L1100, L1135, L1306, L1363, L1748, L1820, L1840, L1882`).
   - Remove `DEFAULT_AGY_COMPILER_EFFORT` (`L1081, L1125`), `agy` suffix+effort Exit 1 bug (`L1121-1139`), and hardcoded `temperature: 0.3` (`L1294, L1401, L1430`).
   - Change `DEFAULT_COMPILER_BACKEND = "auto"` and validate `backend` via `platodoom.llm_providers.normalize_provider_spec()`.
   - Route `compile_qwen_image_prompt()` through `platodoom.llm_providers.invoke_llm_structured_json()` passing staged reference images (`images=[{"path": rec["staged_path"], "mime_type": rec["mime_type"], "data_base64": ...}, ...]`) so text-only models fail fast pre-flight with `VISION_NOT_SUPPORTED` when `n_refs >= 1` (`EC-04`), never stripping pixels to compile blind!
   - Preserve `cancel_token` propagation, isolated `0o700` temp staging (`<= 1,048,576 px` downscale), 1-retry structural repair, and backward-compatible `agy_runner_fn`/`genai_client_fn` test hooks alongside `transport_fn`/`subprocess_fn`.
   - Update `get_image_compiler_backends_status()` (`L446`) to default to `"auto"` and include universal registry backends while preserving legacy `backends["agy-local"|"gemini"]` keys for deferred `films.py` callers.

### 4.5 `platodoom/character_swap.py`
1. **Zero Inline System Prompts (B-02 / §3.1 #2 / EC-02):**
   - Delete `CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT` (`L868-873`) and `CHARACTER_SWAP_REFINER_SYSTEM_PROMPT` (`L883-890`).
   - Dynamically call `load_prompt("character_swap_true_replace.md", env=eff_env)` or `load_prompt("character_swap_refiner.md", env=eff_env)`.
2. **Universal LLM Registry, Zero Timeouts & Bug Fixes (B-06, B-08 / §3.6.2–§3.6.3):**
   - Delete hardcoded `PLATODOOM_SWAP_AGY_MODEL` / `"gemini-4-hydrogen-low"` (`L1336`), `swap_timeout = 75.0` (`L1341`), Gemini `min(45.0, ...)` (`L1354`), `ColabClient(..., timeout=20)` (`L1421`), `temperature=0.2` (`L1427`), and `enable_thinking=False` (`L1429`).
   - Change default backend from `"agy-local"` to `"auto"` (`L1231`), validate via `llm_providers.normalize_provider_spec()`, and route through `llm_providers.invoke_llm_structured_json()` with `thinking`, `model_id`, `cancel_token`, and zero compile wall-clock timeouts (retaining `< 10 ms` `verbatim` zero-LLM fast path, `r34l1sm` rejection, and `agy_runner_fn`/`qwen_client_fn`/`genai_client_fn` test hooks).

### 4.6 `platodoom/image_studio.py` & `platodoom/gcs_storage.py` (Atomic 3-Gate Expansion — B-05 / §3.3.3 / EC-12)
1. **Gate 1 — `ALLOWED_MEDIA_PROXY_PREFIXES` (`L61`) & `validate_media_proxy_path()` (`L463-493`):**
   - Permit:
     - `image_studio/<...>`
     - `refs/<...>` (including `refs/state_variants/<entity_id>/<state_hash>.png`)
     - Strictly `channels/<cid>/sets/<filename>` where `<cid>` matches `CHANNEL_ID_RE` (`^[a-z0-9][a-z0-9_-]{1,63}$`), `segments[2] == "sets"`, `len(segments) == 4`, and `<filename>` is non-empty without traversal/control chars.
   - Reject any non-set `channels/<cid>/*` (e.g., `channels/knightcore/episode.mp4`, `channels/knightcore/channel.json`, `channels/knightcore/episodes/...`, `channels/knightcore/music/...`, `channels/knightcore/sets/nested/x.png`) with `FilmsError("FORBIDDEN_MEDIA_PATH", ..., status_code=403)`.
   - Reject traversal (`..`, `.`, `//`, `\`, leading/trailing `/`, control chars) with `FilmsValidationError("INVALID_MEDIA_PATH", ..., status_code=400)`.
2. **Gate 2 — `derive_reference_source_kind()` (`L496-525`):**
   - Accept `channels/<cid>/sets/<filename>` cleanly (mapping to `"library_ref"`, keeping `VALID_REFERENCE_SOURCE_KINDS` consistent across `image_studio.py`, `image_prompt_compiler.py`, and `Qwen_Image_2_1_Studio.ipynb`).
3. **Gate 3 — `promote_output_to_reference_library()` (`L1799-1922`) & `gcs_storage.copy_or_move_object()` (`L2295`):**
   - Add support for `category == "state_variants"` (plus explicit `entity_id` & `state_hash` kwargs or `filename="<state_hash>.png"`):
     - Validate `entity_id` slug (`^[a-z0-9][a-z0-9_-]{0,79}$`), hex `state_hash` (`^[0-9a-f]{8,64}$`), and `.png` extension → destination `refs/state_variants/<entity_id>/<state_hash>.png`.
   - Add optional `provenance: Optional[str] = None`, `style_label: Optional[str] = None`, `visual_style: Optional[Mapping[str, Any]] = None` parameters:
     - When `visual_style` has `is_stylized == True` OR `provenance == "stylized"`: REQUIRE non-empty `style_label`, and when `visual_style` is provided verify `style_label_matches_visual_style(style_label, visual_style) == True`; otherwise raise `FilmsValidationError("MISSING_STYLE_LABEL", ..., status_code=400)` BEFORE calling GCS `rewriteTo` (`EC-12`).
     - Photorealistic (`provenance == "raw_photo"` or `visual_style.is_stylized == False`): persist `provenance = "raw_photo"`, `style_label = ""`.
     - Zero-download server-side copy via `gcs.copy_or_move_object(src_path, dst_path, delete_source=False, conflict_policy=policy, custom_metadata={"provenance": eff_prov, "style_label": eff_style_label})`.
   - In `platodoom/gcs_storage.py` `copy_or_move_object()` (`L2295`): accept optional `custom_metadata: Optional[Mapping[str, str]] = None`. When provided, read source `head_object(valid_src)` once to merge existing custom metadata + `contentType` with `custom_metadata` and pass `json.dumps({"contentType": ..., "metadata": merged}).encode("utf-8")` with `Content-Type: application/json; charset=UTF-8` inside the GCS `rewriteTo` POST request (atomic, zero image-byte download).
4. **Universal Compiler Backends in `image_studio.py` (`L99, L752-755`):**
   - Update `VALID_COMPILER_BACKENDS` validation in `_validate_non_reference_fields()` to accept `"auto"` and all universal provider registry backends via `llm_providers.normalize_provider_spec()`.

### 4.7 `platodoom/batch_queue.py` & `platodoom/dialogue_assembler.py`
- **`platodoom/batch_queue.py`:**
  - In `_compute_episode_manifest_metadata()` (`L337-409`): remove active `dialogue_track` locking dependency (keep `dialogue_lock_active: False` / `dialogue_locked_clip_count: 0` keys for schema stability with deferred `films.py`/`web_api.py`).
  - In `enqueue_studio_episode_job()` (`L1408`), `enqueue_website_submission_job()` (`L1744`), and `transition_compiled_job_to_queued()` (`L1893`): fail fast with `RETIRED_VOICE_MODE` (`HTTP 400`) if the manifest or `submission_payload` carries `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`, locked `dialogue_track`, or `<Audio N>` tokens.
- **`platodoom/dialogue_assembler.py`:**
  - DO NOT DELETE the file in Part 2 (it remains in `platodoom/bundle.py`'s 198-entry `RUNTIME_BUNDLE_MANIFEST` and is imported by deferred `platodoom/films.py:31598` and `platodoom/films_colab.py:1569`).
  - Make `assemble_clip_dialogue_track()` (`L1051`) and `ensure_episode_dialogue_tracks_assembled()` (`L1469`) fail fast immediately with `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` so zero video precision-override assembly can occur while preserving module importability and pure audio helpers (`align_sample_count_800`, `align_wav_32k_to_800_samples`, `probe_audio_file_exact`) until Parts 5/6 remove the file cleanly.

---

## 5. Cross-Module Caller Compatibility Matrix (Deferred Parts 3..7 Safety)

Every deferred module below imports symbols from Part 2 modules. Keeping these import signatures intact prevents `ImportError` / `TypeError` regressions between Part 2 and Parts 3..7:

| Deferred Module (DO NOT EDIT) | Symbols Imported from Part 2 Modules | Part 2 Compatibility Invariant |
|---|---|---|
| `platodoom/voice_studio.py` (`L51`) | From `channels`: `CANONICAL_CLIP_NUM_FRAMES`, `CLIP_FPS`, `ChannelGCSStore`, `MAX_AUDIO_UPLOAD_BYTES`, `MAX_VOICE_UPLOAD_BYTES`, `clip_duration_for_frames`, `inspect_audio_payload`, `inspect_voice_audio_payload`, `sanitize_audio_filename` | **100% UNCHANGED.** Standalone Voice Studio (`refs/voices/*`, `voice_studio/*`) must remain completely unaffected and 100% green. |
| `platodoom/films.py` (`L599, L29336-33697`) | From `channels`: `VALID_CLIP_VOICE_MODES`, `ROOM_ACOUSTICS_PRESET_SPECS`, `is_dialogue_track_locked`, `resolve_clip_voice_mode`, `resolve_effective_clip_dialogue_mode`, `resolve_effective_render_profile_for_style(..., has_talking_clips=..., has_precision_override=...)`, `evaluate_clip_recompile_status`, `ChannelGCSStore`; from `dialogue_assembler`: `assemble_clip_dialogue_track`; from `episode_compiler`: `get_compiler_capabilities`, `compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`; from `image_prompt_compiler`: `get_image_compiler_backends_status`, `lint_qwen_image_prompt`, `compile_qwen_image_prompt`, `resolve_compiler_canvas_dimensions`; from `image_studio`: `ImageStudioGCSStore` (`promote_output_to_reference_library`); from `character_swap`: `compile_character_swap_prompt`, etc. | Keep all imported symbol names & backward-compatible optional kwargs (e.g., `has_talking_clips`, `has_precision_override`, `timeout_sec`); `assemble_clip_dialogue_track` raises `RETIRED_VOICE_MODE`; `promote_output_to_reference_library` new provenance/state-variant kwargs are optional so existing `films.py:33697` call continues working seamlessly. |
| `platodoom/films_colab.py` (`L57-78, L1569`) | From `channels`: `is_dialogue_track_locked`, `resolve_clip_voice_mode`, `resolve_room_acoustics_preset`, `has_explicit_spoken_dialogue_input`, `validate_episode_manifest`; from `dialogue_assembler`: `ensure_episode_dialogue_tracks_assembled` | Keep symbol names importable; `ensure_episode_dialogue_tracks_assembled` fails fast with `RETIRED_VOICE_MODE` on any locked `dialogue_track` (and no-ops on pure native manifests with 0 locked tracks, or raises `RETIRED_VOICE_MODE` unconditionally — verify during planning; failing fast when any locked track exists or unconditionally on explicit call guarantees zero precision-override execution). |
| `platodoom/web_api.py` & `platodoom/gemini_compiler.py` | From `channels`: `validate_clip_reference_caps`, `resolve_effective_render_profile_for_style`, `validate_episode_manifest`, etc.; from `episode_compiler`: `compile_single_custom_clip`, `_extract_json_object_from_text`; from `character_swap`: `compile_character_swap_prompt`; from `batch_queue`: `enqueue_website_submission_job`, `transition_compiled_job_to_queued` | Preserve `_extract_json_object_from_text`, existing positional/keyword args on `compile_single_custom_clip` / `compile_character_swap_prompt` (making `timeout_sec` an accepted deprecated no-op if passed by deferred `gemini_compiler.py`!). |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | 198-entry `RUNTIME_BUNDLE_MANIFEST` (includes `platodoom/dialogue_assembler.py`) | Add ZERO new `.py` files and delete ZERO existing `.py` files under `platodoom/` in Part 2 so 198-entry parity stays 100% green. |

---

## 6. Test Migration Audit (Preserving Standalone `voice_studio.py` 100% Green)

### 6.1 Primary Legacy Test Suites Requiring Clean Migration
1. **`tests/test_fs043_part2_dialogue_timeline_and_compiler.py` (1,763 lines):**
   - Currently tests `assemble_clip_dialogue_track()`, `ensure_episode_dialogue_tracks_assembled()`, locked `dialogue_track` (`precision_override`), and legacy `voice_references` (`<Audio 1>`) across `compile_single_custom_clip`, `compile_verbatim_episode`, `reroll_single_clip`, and `ChannelGCSStore.publish_episode_manifest`.
   - **Migration:** Migrate video dialogue-track / `precision_override` / `<Audio 1>` assertions to verify `RETIRED_VOICE_MODE` fail-fast rejection across compilers, manifest validation, GCS publish, and `dialogue_assembler` video entrypoints, while retaining pure WAV helpers (`_make_tone_wav_bytes`, `_LoopbackGCSState`, `_start_loopback_gcs_server` — note `test_fs046_part1` and `test_fs047_part1` import these 3 helpers from `test_fs043_part2_dialogue_timeline_and_compiler.py`!).
2. **`tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` (1,326 lines):**
   - **Group 1 (`L137-360`):** Asserts inline `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`STRICT APPEARANCE-NEUTRALITY RULE`), `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`, and `FABRICATED_ANATOMY_TERM` rejection → migrate to dynamic `load_prompt("minimax_h3_ref2va.md")`, verify `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` is deleted, and assert ordinary narrative nouns (`man`, `woman`, `hands`, `hair`, `clothing`, etc.) pass cleanly (`EC-17`).
   - **Group 2 (`L367-497`):** Character `fully_preserved` defaults & `<= 1536 px` cap → **KEEP 100% GREEN** (remove only `find_fabricated_anatomy_terms` import).
   - **Group 3 (`L504-815`):** Video `voice_swap` compilation, `MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `MISSING_VOICE_STUDIO_REFERENCE` on video publish → migrate video assertions to `RETIRED_VOICE_MODE` fail-fast + pure native `voice_profile` + `default_character_ref` pure-visual attachment (`EC-14`), while **KEEPING 100% of standalone `voice_studio.py` assertions (`validate_voice_meta`, `VoiceStudioGCSStore.save_structured_voice`, `verify_voice_reference`, `ChannelGCSStore.list_reference_files(category="voices")`) green**.
   - **Group 4 (`L822-960`):** `needs_recompile` / `apply_clip_post_compile_edit` uses `voice_swap` & `precision_override` fixtures → migrate fixtures to pure native clips (`voice_mode="native"`, `dialogue_mode="dialogue_allowed"`).
   - **Group 5 (`L967-1155`):** Keep pure-stdlib `align_wav_32k_to_800_samples` tests if retained, migrate `assemble_clip_dialogue_track` video assertions to `RETIRED_VOICE_MODE`.
   - **Group 6 (`L1162-1326`):** Keep `turbo_8step` / `base_20step` defaults, cold-import (`<= 500 ms`), and 198-entry bundle parity; migrate `precision_override` advisory / `validate_clip_voice_swap` assertions to per-clip `realism_lora_active` (mixed silent + talking in `realism_30step`, `EC-17`).
3. **`tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` (1,317 lines):**
   - **Group 1 (`L123-444`):** Tests `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` and compiles `voice_swap` / `precision_override` / `legacy_timbre` → migrate to assert `RETIRED_VOICE_MODE` fail-fast across all 4 compiler entrypoints for all 3 retired modes (`0` LLM calls).
   - **Group 2 (`L451-720`):** Asserts `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`, `len(PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS) == 20`, `FABRICATED_SET_ARCHITECTURE_TERM`, and inline `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` → migrate to verify both blocklists are deleted and ordinary nouns (`corridor`, `hallway`, `ceiling`, `fluorescent`) pass cleanly (`EC-17`), while **KEEPING `set` → `fully_preserved` retention default** intact.
   - **Group 3 (`L727-868`):** Room acoustics auto-resolution tests — keep pure helper assertions (updating any retired-voice manifest fixture to pure native).
   - **Group 4 (`L875-1085`):** **KEEP standalone `voice_studio.py` hygiene advisory tests (`evaluate_voice_reference_hygiene`, `VoiceStudioGCSStore.list_voices`, `save_structured_voice`, `verify_voice_studio_reference_on_gcs`, `ChannelGCSStore.list_reference_files(category="voices")`) 100% GREEN**; migrate video `voice_swap` compile/publish tests to `RETIRED_VOICE_MODE`.
   - **Group 5 (`L1092-1317`):** Migrate `ep_20261228134214` repro from `voice_swap` + blocklist to pure native + `RETIRED_VOICE_MODE`; keep 198-entry bundle parity and `<= 500 ms` cold-import checks green.

### 6.2 Adjacent Existing Tests Requiring Verification / Awareness
- `tests/test_fs037_part1_image_studio_engine.py`: Tests `channels/knightcore/episode.mp4 -> 403 FORBIDDEN_MEDIA_PATH` (stays green!) and server-side `rewriteTo` promotion (`L277-315` fake GCS handler should also handle optional JSON `metadata` body when testing dual `provenance` + `style_label` promotion).
- `tests/test_fs040_part2_prompt_compiler_api_and_ui.py`: Tests `compile_qwen_image_prompt` with `agy_runner_fn`/`genai_client_fn` and previously asserted `60s` `PROMPT_COMPILE_TIMEOUT` (`L523-535, L634`) — review alongside zero-timeout removal (`B-08`) and preserve `agy_runner_fn`/`genai_client_fn` testability.
- `tests/test_fs041_part1_voice_studio_contracts_and_store.py`: Standalone Voice Studio regression anchor — must stay 100% green untouched.
- `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs042_part1_relay_grid_and_caps.py`: Contain legacy `voice_references` (`<Audio 1>`), `_dialogue_word_pacing_hint`, and unflagged `chain_from_previous=True` fixtures; note exact impacts for Stage 2 planner decisions.
