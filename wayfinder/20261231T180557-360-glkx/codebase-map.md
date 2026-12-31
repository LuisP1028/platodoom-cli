# FS-050 Part 3 of 7 — Codebase & Runtime Dataflow Map

**Run ID:** `20261231T180557-360-glkx`  
**Branch:** `agent/codebase-mapper-20261231T180557-360-glkx` (base: `397205c` — merged FS-050 Parts 1 & 2)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T180557-360-glkx/LANGUAGE.md)  
**Target Scope:** `functional_specification_050.md` §3.2, §3.3.2, §3.3.3, §3.7.2 (100% GCS asset pre-flight lock), B-02 (CLI fast-path), B-05, EC-05, EC-09..EC-13, EC-15, EC-16, EC-21, EC-22 ONLY.

---

## 1. Current Project Shape, Entry Points & Part 3 Scope Boundaries

### 1.1 Active Repository Layout & Entry Points
- **Node CLI Wrapper (`npm` bin):** `bin/platodoom.mjs` (`589` lines, Node ESM `>= 18.0.0`). Currently runs `bootstrapLocalPlatodoomRuntime()` + 4× SHA-256 `computeSourceDigest()` over `198` files in `RUNTIME_BUNDLE_MANIFEST`, probes Python (`pythonHasCoreDeps()` running `import yaml, pydantic`), and spawns `python3 -m platodoom.cli ...argv`.
- **Python CLI Dispatcher:** `platodoom/cli.py` (`1,820` lines). Top-level `main()` dispatches subcommands (`skills`, `sandcastle`, `rsi`, `afk`, `standby`, `films`, `web-api`, `batch`, `watchdog`, etc.). Currently `films` immediately imports `platodoom.films.run_films_cli` (`35,096` lines, `1.72 MiB`, `~71–85 ms` import time).
- **Runtime Bundler & Packaging Manifests (3-Way Parity):**
  - `package.json`: Ships `bin/`, `src/`, `platodoom/`, `curation/`, `channels/`, `scripts/`, `server/`, `notebooks/*.ipynb`, `requirements.txt`. Part 1 already removed `"!platodoom/films_prompts/**"`.
  - `platodoom/bundle.py` (`553` lines) & `bin/platodoom.mjs` (`L16-215`): Both hold identical `198`-entry `RUNTIME_BUNDLE_MANIFEST` tuples/arrays covering all 12 prompts under `platodoom/films_prompts/`, `platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, and all existing runtime `.py`/`.md`/`.ipynb` files.
- **Externalized Prompt Suite (`platodoom/films_prompts/`):** All 12 raw UTF-8 `.md` files exist on disk (zero YAML frontmatter, zero examples, affirmative phrasing, zero stopwatch heuristics):
  - **7 Director Production Room prompts:** `00_scene_marker.md`, `01_screenwriter.md`, `02_entity_finder.md`, `04_shot_director.md`, `05a_subject_visual_brief.md`, `05b_setting_visual_brief.md`, `05c_asset_visual_brief.md`.
  - **5 LLM Model-Compiler prompts:** `minimax_h3_ref2va.md`, `qwen_image_2_1_t2i.md`, `qwen_image_2_1_edit.md`, `character_swap_true_replace.md`, `character_swap_refiner.md`.
- **Merged Part 1 & Part 2 Python Runtime Modules (Read-Only Reuse in Part 3):**
  - `platodoom/prompt_loader.py` (`380` lines) — Pure-stdlib Layer 0 prompt loader & invariant linter.
  - `platodoom/llm_providers.py` (`6,511` lines) — Universal Lane 1 HTTP + Lane 2 CLI LLM registry, 3-tier thinking capabilities, `CancellationToken`, lane semaphores, `CompileJobManager`, secret scrubbing.
  - `platodoom/visual_styles.py` (`1,320` lines) — Visual style resolution, `style_label_matches_visual_style()`, `validate_stylized_promotion_provenance()`.
  - `platodoom/channels.py` (`14,812` lines) — Pure native audio validation, 6-key `voice_profile` validation & drift guard, `RefRegistry`, `compute_visual_slot_layout()`, `validate_ref2va_prompt()`, per-clip `resolve_clip_realism_lora_active()`, `VALID_EPISODE_MODES` (includes `"director_chapter"`), `ChannelGCSStore`.
  - `platodoom/episode_compiler.py` (`6,837` lines) — Stateless zero-halo `compile_director_clip()` with Tier 1 (`<= 2`) & Tier 2 (`<= 2` `director_repair_fn`) repair routing.
  - `platodoom/image_prompt_compiler.py` (`2,221` lines) — `lint_qwen_image_prompt()`, `resolve_compiler_canvas_dimensions()`, `compile_qwen_image_prompt()` (T2I + 1..10-ref Edit).
  - `platodoom/image_studio.py` (`2,183` lines) — All 3 expanded gates (`validate_media_proxy_path()`, `derive_reference_source_kind()`, `promote_output_to_reference_library()` with `category="state_variants"` & dual provenance metadata), `ImageStudioGCSStore` (`create_job`, `get_job`, `get_session_status`, `request_shutdown`, `_reconcile_lost_worker_jobs`).
  - `platodoom/gcs_storage.py` (`4,072` lines) — `FilmsGCSStore` (`head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_json`, `cas_update_json`, `delete_object`, `copy_or_move_object`), `validate_gcs_object_path()`, `build_gcs_uri()`, `parse_gcs_uri()`.
  - `platodoom/batch_queue.py` (`3,724` lines) — `BatchQueueGCSStore`, `enqueue_studio_episode_job()`.
  - `platodoom/config.py` (`1,166` lines) — `resolve_user_platodoom_home()`, `resolve_platodoom_home()`, `resolve_platodoom_config()`, `atomic_write_json()`.
  - `platodoom/security.py` (`1,558` lines) — `redact_secrets_strict()`, `assert_no_unredacted_secrets()`, `sanitize_record_for_display()`.

### 1.2 Strict Part 3 vs. Deferred Parts 4..7 File-Ownership Boundary
- **Allowed Existing Files to Edit in Part 3:**
  - `bin/platodoom.mjs` — Top-of-file fast-path for `films context` / `films message` + `RUNTIME_BUNDLE_MANIFEST` sync for new Part 3 modules.
  - `platodoom/cli.py` — Top-of-`main()` fast-path for `films context` / `films message` bypassing `platodoom/films.py` import.
  - `platodoom/bundle.py` — `RUNTIME_BUNDLE_MANIFEST` lockstep sync with `bin/platodoom.mjs`.
  - Existing Part 1 & Part 2 manifest-length test assertions (`tests/test_fs050_part1_llm_providers_prompts_and_packaging.py:650` and `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py:1188` — see §4.4).
  - New Part 3 Python modules under `platodoom/` (and dedicated Part 3 test suite under `tests/`).
- **STRICTLY DEFERRED / DO NOT EDIT in Part 3 (Owned by Parts 4..7):**
  - `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`.
  - Note: Part 3 exposes clean, well-typed Python modules, callbacks, and event streams that Part 5 (`platodoom/films.py` Studio UI / HTTP endpoints) and Part 6 (`platodoom/films_colab.py` 4-Plane Colab Lock) will wire into without modifying those files in Part 3.

---

## 2. End-to-End Runtime Dataflow & Storage Map

### 2.1 Current Storage Topology
1. **Local Host Storage (`~/.platodoom/` via `resolve_user_platodoom_home()` / `PLATODOOM_USER_HOME` / `PLATODOOM_HOME`):**
   - `~/.platodoom/config.json` (`0o600`): User config (`auth.hf_token`, `films.gemini_api_key`, `llm_providers.*`, `colab.max_concurrent_sessions: 1`, `storage.gcs_bucket`, `films.channels.*`).
   - **New Part 3 Local Director Workspace (`0o700` dir, `0o600` JSON files, temp+fsync+`os.replace`):**
     - Chapter workspace root: `~/.platodoom/films/director/<channel_id>/<chapter_id>/`
     - Multi-chapter continuity state: `~/.platodoom/films/director/<channel_id>/channel_continuity.json`
2. **`{GCS Single Source of Truth}` (`gs://<bucket>/`, `CANONICAL_GCS_PREFIXES` in `platodoom/gcs_storage.py:52-62`):**
   - `refs/people/<slug>.png`, `refs/scenes/<slug>.png`, `refs/assets/{props,weapons,vehicles}/<slug>.png`, `refs/styles/<slug>.png` — Shared visual reference library (`v0_base` / `v1_act_base`).
   - `refs/state_variants/<entity_id>/<state_hash>.png` — Deduplicated Base-Anchored World-Delta variants (already permitted by `image_studio.py` Gates 1–3 and `channels.py` `STATE_VARIANT_PATH_RE`).
   - `channels/<cid>/sets/<filename>` — Channel-scoped sets (already permitted by `image_studio.py` Gates 1–2 and `channels.py` `_CHANNEL_SET_OBJECT_PATH_RE`).
   - `channels/<cid>/director/<chapter_id>/...` & `channels/<cid>/director/channel_continuity.json` — Optional async GCS mirror of chapter workspace & multi-chapter continuity (automatically covered by canonical `"channels/"` prefix in `CANONICAL_GCS_PREFIXES`).
   - `channels/<cid>/episodes/<episode_id>/episode.json` — Published Phase 3 episode manifest (`episode_mode="director_chapter"`).
   - `image_studio/session/active.json`, `image_studio/session/control.json`, `image_studio/inbox/<job_id>.json`, `image_studio/jobs/<job_id>/job.json`, `image_studio/jobs/<job_id>/outputs/out_01.png` — Phase 2 `Qwen_Image_2_1_Studio.ipynb` worker protocol.
   - `queue/episodes/<batch_job_id>.json` — Phase 3 FIFO batch render queue (`MiniMax_H3_Episode_Batch.ipynb`).

### 2.2 Target Part 3 End-to-End Pipeline Dataflow
```
Narrative Input + Channel Context + Prior channel_continuity.json
  │
  ▼ [Phase 1: 0-GPU Parallel Live Director Production Room]
  ├─ Upfront `00_scene_marker.md` (zero tools; auto-bypassed if <=4 non-empty paras & <=2,500 chars & no multi-scene headers)
  │    └─ Contiguous 1..PARAGRAPH_COUNT validation (`SCENE_PARTITION_INVALID` -> bounded <REVISION_NOTE> retry)
  ├─ Shared Atomic Local Chapter Workspace (`~/.platodoom/films/director/<channel_id>/<chapter_id>/`, monotonic `version` OCC)
  │    ├─ Fast-pathed `films context` (`list` | `search` | `get`) — read-only, <= 50 ms cold CLI, 3x stall guard (`WORKER_TOOL_LOOP_STALL`)
  │    └─ Fast-pathed `films message` (`needs_reply: false | true`) — <= 50 ms cold CLI, Single-Hop Reply Invariant (`MESSAGE_RECURSION_BLOCKED`)
  ├─ Concurrent Live Worker Pools (bounded by backend lane: Lane 2 CLI <= 2 [hard max 3], Lane 1 API <= 4, local GPU <= 2)
  │    ├─ `01_screenwriter.md` -> scene beats (`beat_id`, `sequence_id`, 4 `beat_type`s, verbatim `spoken_line`, momentary `delivery`)
  │    ├─ `02_entity_finder.md` -> incremental entity reconciliation, roster matching, deterministic `entity_id`/`ref_id` minting, 6-key `voice_profile` lock
  │    ├─ `04_shot_director.md` -> `"cut"` shots (`pacing` -> 124f/243f/362f, 1..9 `visible_asset_ids`, pure text `framing`/`motion`, verbatim `dialogue[]`, open `delta_key` `world_deltas[]`, `scene_end_state[]`)
  │    └─ `05a`/`05b`/`05c` Visual Designers -> `{ "visual_brief" }` for brand-new visual entities (`matched_roster_id: null`, `appears_visually: true` for subjects), live pre-Phase-2 revision
  ├─ Quiescence (0 active workers, 0 open `needs_reply: true` messages)
  └─ Zero-LLM Pre-Image Coherence Gate (6 invariants -> bounded targeted repair or `COHERENCE_GATE_FAILED`)
  │
  ▼ [Open Base-Anchored World-Delta Engine]
  ├─ Chronological deterministic replay of `SET` / `REPLACE` / `CLEAR` across shots (plus optional `v1_act_base` promotion)
  ├─ Content-addressed SHA-256 `(anchor_ref_id + generation, sorted (delta_key, norm visual_state), sorted equipped asset ref_ids + generations)`
  ├─ Deduplicated Phase 2 Manifest: Sub-Batch 1 (`v0_base`/`v1_act_base` T2I) -> Sub-Batch 2 (`refs/state_variants/<entity_id>/<state_hash>.png` Edit directly from immutable anchor; `CLEAR` to `{}` = 0 GPU jobs)
  └─ Per-shot Ref Binding Table: transition shot binds entering-state `ref_id` (`occurs_in_this_shot`); downstream shots bind variant `ref_id` (`already_visible_on_ref`; never simultaneous base + variant)
  │
  ▼ [Phase 2: Sub-Batch Execution, Warm Re-Roll Cascade & WORKER_LOST GCS Reconciler]
  ├─ Compiles T2I/Edit prompts via `compile_qwen_image_prompt()` (`qwen_image_2_1_t2i.md` / `qwen_image_2_1_edit.md`, `num_images_per_prompt = 1`)
  ├─ Enqueues via `ImageStudioGCSStore.create_job()` in strict Sub-Batch 1 -> Sub-Batch 2 order
  ├─ Promotes completed outputs via zero-download `ImageStudioGCSStore.promote_output_to_reference_library()` with dual stylized `provenance` + `style_label`
  ├─ Warm operator re-roll of base anchor / equipped asset cascades invalidation & selective re-render to dependent `refs/state_variants/...`
  ├─ `WORKER_LOST` resume reconciles manifest directly against live GCS object existence (skips promoted PNGs, completes unpromoted `out_01.png` via `rewriteTo`, enqueues strictly missing targets in Sub-Batch 1 -> 2 order)
  └─ Verifies clean shutdown (`image_studio/session/control.json` + `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` `unassign_invoked: true` + `active.json` `state == "offline"`)
  │
  ▼ [Phase 3: Stateless Compilation, 100% GCS Asset Pre-Flight Lock & Multi-Chapter Continuity]
  ├─ Compiles each clip statelessly via `compile_director_clip()` (Tier 1 <= 2 + Tier 2 `04_shot_director` repair callback <= 2)
  ├─ Assembles `episode.json` (`episode_mode = "director_chapter"`)
  ├─ Mandatory 100% GCS Asset Pre-Flight Lock: verifies EVERY clip's visual refs under `refs/` or `channels/<cid>/sets/` exist with `size_bytes > 0`, failing fast with `MISSING_PREREQUISITE_IMAGES` (listing all `clip_index`, `slot`, `gs://` URI; 0 GPUs booted)
  └─ Persists `channel_continuity.json` on chapter completion to seed Chapter K+1 `<CHANNEL_ROSTER>`, `<ENTERING_STATE>`, and read-only `prior_chapters` lookup.
```

---

## 3. Existing Modules, Prompt Contracts & Functions to Reuse

### 3.1 Locked 7 Director Prompt Contracts (`platodoom/films_prompts/`)
Every prompt is loaded dynamically via `platodoom.prompt_loader.load_prompt(filename, require_canonical=True)` (zero inline prompt constants).

| Prompt File | Required Input Tags | Tools | Strict Output JSON Schema |
|---|---|---|---|
| `00_scene_marker.md` | `<NUMBERED_PARAGRAPHS>`, `<PARAGRAPH_COUNT>`, optional `<REVISION_NOTE>` | **None** | `{"scenes": [{"scene_index": int, "start_paragraph": int, "end_paragraph": int, "label": str}]}` |
| `01_screenwriter.md` | `<CHANNEL_IDENTITY>`, `<SOURCE_TEXT>`, optional `<SCENE_SCOPE>`, `<CHANNEL_REGULARS>`, `<EPISODE_GUESTS>`, `<AUTO_CREATE_ASSETS>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"episode_title": str, "summary": str, "scenes": [{"scene_id": str, "setting": str, "subjects": [str], "beats": [{"beat_id": str, "sequence_id": str, "beat_type": "on_screen_speech"\|"off_screen_speech"\|"voiceover"\|"visual", "speaker": str, "spoken_line": str, "delivery": str, "visuals": str, "sound": str}]}]}` |
| `02_entity_finder.md` | `<SCRIPT_JSON>`, `<EXISTING_ENTITIES>`, `<CHANNEL_ROSTER>`, `<CHANNEL_IDENTITY>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"subjects": [{"existing_entity_id": str\|null, "display_name": str, "aliases": [str], "matched_roster_id": str\|null, "appears_visually": bool, "script_context": str, "beat_ids": [str], "voice_profile": {"language": str, "pitch": str, "timbre": str, "pace": str, "cadence": str, "accent": str}\|null}], "settings": [{"existing_entity_id": str\|null, "display_name": str, "aliases": [str], "matched_roster_id": str\|null, "script_context": str, "beat_ids": [str]}], "assets": [{"existing_entity_id": str\|null, "display_name": str, "aliases": [str], "matched_roster_id": str\|null, "asset_kind": "prop"\|"weapon"\|"vehicle", "script_context": str, "beat_ids": [str]}]}` |
| `04_shot_director.md` | `<SCENE_JSON>`, `<CHANNEL_AESTHETIC>`, `<LOCKED_ENTITIES>`, `<MAX_VISIBLE_REFS>`, `<ENTERING_STATE>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"scene_id": str, "shots": [{"shot_id": str, "beat_ids": [str], "sequence_id": str, "transition_from_previous": "cut", "pacing": "brief"\|"standard"\|"extended", "visible_asset_ids": [str], "framing": str, "motion": str, "dialogue": [{"speaker_id": str, "speech_type": "on_screen_speech"\|"off_screen_speech"\|"voiceover", "text": str, "delivery": str}], "world_deltas": [{"entity_id": str, "delta_key": str, "operation": "SET"\|"REPLACE"\|"CLEAR", "visual_state": str}], "sound": str}], "scene_end_state": [str]}` |
| `05a_subject_visual_brief.md` | `<ENTITY_ID>`, `<DISPLAY_NAME>`, `<SCRIPT_CONTEXT>`, `<CHANNEL_AESTHETIC>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"visual_brief": str}` |
| `05b_setting_visual_brief.md` | `<ENTITY_ID>`, `<DISPLAY_NAME>`, `<SCRIPT_CONTEXT>`, `<CHANNEL_AESTHETIC>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"visual_brief": str}` |
| `05c_asset_visual_brief.md` | `<ENTITY_ID>`, `<DISPLAY_NAME>`, `<ASSET_KIND>`, `<SCRIPT_CONTEXT>`, `<CHANNEL_AESTHETIC>`, optional `<REVISION_NOTE>` | `films_context`, `films_message` | `{"visual_brief": str}` |

- **Role identifiers used in `films_message` across all prompts:** `"screenwriter"`, `"entity_finder"`, `"shot_director"`, `"visual_designer"` (plus specific sub-roles `"subject_visual_designer"` / `"setting_visual_designer"` / `"asset_visual_designer"` / `"05a"` / `"05b"` / `"05c"` normalized cleanly to `"visual_designer"` or routed by entity kind).
- **Artifact kinds referenced in `films_context` across all prompts:** `"scenes"`, `"entities"`, `"shots"`, `"sequences"`, `"world_deltas"`, `"visual_briefs"`, `"messages"`, `"prior_chapters"` (plus `"chapter"` metadata).

### 3.2 Merged Part 1 & Part 2 Python Contracts to Reuse Directly

#### A. `platodoom/prompt_loader.py`
- `CANONICAL_DIRECTOR_PROMPTS` (`L19-27`), `CANONICAL_FILMS_PROMPTS` (`L37-39`), `PromptFileMissingError` (`L65`, `code="PROMPT_FILE_MISSING"`).
- `load_prompt(name: str, *, runtime_root=None, env=None, require_canonical: bool = False) -> str` (`L174`).
- `verify_all_films_prompts_present(*, runtime_root=None, env=None) -> Dict[str, Any]` (`L283`).

#### B. `platodoom/llm_providers.py`
- **Provider & Capability Resolution:**
  - `resolve_provider(backend='auto', *, preset=None, base_url=None, model_id=None, config=None, env=None, probe_warm_colab=False) -> ResolvedProvider` (`L1109`).
  - `probe_model_capabilities(provider_id, model_id=None, ..., transport_fn=None, subprocess_fn=None, cancel_token=None) -> ModelCapabilityDescriptor` (`L3778`) — exposes `supports_tools: Optional[bool]`, `supports_vision: Optional[bool]`, `lane` (`"api"` | `"cli"`).
  - `validate_preflight_capabilities(descriptor, *, thinking='default', has_images=False, has_tools=False, manual_wire_protocol=None) -> str` (`L4009`) — already raises `LLMProviderError("TOOL_CALLING_UNSUPPORTED_BY_MODEL", status_code=422)` when `has_tools=True` and `descriptor.supports_tools is False`!
- **Invocation, Multi-Turn Signatures & Parsing:**
  - `invoke_llm_structured_json(*, system_prompt, user_prompt, response_schema=None, backend='auto', ..., tools=(), messages=None, cancel_token=None, config=None, env=None, transport_fn=None, subprocess_fn=None) -> LLMInvocationResult` (`L5684`).
  - **CRITICAL SUBTLETY VERIFIED AT `platodoom/llm_providers.py:6048-6073`:** `invoke_llm_structured_json()` unconditionally runs `parse_strict_json_output(extracted.content)` whenever `response_schema is not None`, even if `extracted.tool_calls` is non-empty and `extracted.content == ""`! Therefore, in Part 3's multi-turn Lane 1 tool loop, pass `response_schema=None` during tool-enabled invocations, execute any returned `result.tool_calls`, append turns via `append_assistant_turn_with_signatures(messages, result, provider_kind=...)` (`L5398`), append provider-appropriate tool result messages, and once `not result.tool_calls`, validate the final response with `parse_strict_json_output(result.content)` (`L5449`) + `validate_json_against_schema(parsed, schema)` (`L5464`)! (On `00_scene_marker` or Direct-Context Mode where `tools=()`, passing `response_schema` directly works out of the box.)
- **Concurrency, Cancellation & Secret Scrubbing:**
  - `get_lane_semaphore(lane_key: str, *, configured_limit: Optional[int] = None) -> threading.BoundedSemaphore` (`L1665`) — already enforces Lane 2 CLI `<= 2` default (configurable up to `<= 3`), Lane 1 API `<= 4` default, local GPU `<= 2`.
  - `CancellationToken` (`L1493`), `terminate_process_group_cleanly()` (`L1390`), `IsolatedScratchDir` (`L1625`), `CompileJobManager` (`L6120`) / `get_default_compile_job_manager()` (`L6425`).
  - `collect_configured_secrets()` (`L329`), `scrub_secrets_text()` (`L369`), `redact_llm_payload()` (`L402`).

#### C. `platodoom/channels.py`
- **Domain Constants:**
  - `CANONICAL_CLIP_NUM_FRAMES = (124, 243, 362)` (`L103`), `CLIP_FPS = 24` (`L143`), `MAX_REFS_PER_CLIP = 9` (`L146`), `MAX_VOICE_REFS_PER_CLIP = 0` (`L147`).
  - `VALID_EPISODE_MODES` includes `"director_chapter"` (`L345-350`).
  - `VALID_ASSET_SUBFOLDERS = ("props", "weapons", "vehicles")` (`L352`), `KIND_TO_ASSET_SUBFOLDER` (`L358`).
  - `VOICE_PROFILE_REQUIRED_KEYS = ("language", "pitch", "timbre", "pace", "cadence", "accent")` (`L163-170`), `MINIMAX_STABLE_VOICE_LANGUAGES` (`L149-162`, 11 stable languages).
  - `REF_ID_RE` (`L171`), `STATE_VARIANT_PATH_RE` (`L172`), `_CHANNEL_SET_OBJECT_PATH_RE` (`L173`).
- **Validators & Helpers:**
  - `validate_voice_profile(raw_profile, *, required=True, entity_id=None) -> Optional[Dict[str, str]]` (`L3571`) — raises `MISSING_VOICE_PROFILE` / `INVALID_VOICE_PROFILE`.
  - `validate_voice_profile_immutability(existing_profile, candidate_profile, *, entity_id=None) -> Dict[str, str]` (`L3671`) — raises `VOICE_PROFILE_DRIFT`.
  - `validate_clip_speaker_bindings(speakers, *, visual_references, locked_voice_profiles=None, clip_index=None) -> Dict[str, Dict[str, Any]]` (`L3756`) — raises `NON_VISUAL_ENTITY_IN_FRAME`, `INVALID_SPEAKER_SLOT_KIND`, `VOICE_PROFILE_DRIFT`, `MISSING_VOICE_PROFILE`, `INVALID_VOICE_PROFILE`.
  - `RefRegistry` (`L3894`: `.register()`, `.validate_clip_refs()`) & `validate_ref_id_registry()` (`L4093`) — raises `REF_ID_IMMUTABILITY_VIOLATION`, `DUPLICATE_CLIP_REF_ID`, `SIMULTANEOUS_BASE_AND_VARIANT_REF`, `MISSING_VISUAL_REFS`, `REF_CONTEXT_OVERFLOW`.
  - `compute_visual_slot_layout(references)` (`L1502`), `resolve_clip_realism_lora_active()` (`L4125`), `assert_chaining_allowed()` (`L4164`), `validate_ref2va_prompt()` (`L6920`), `validate_episode_manifest()` (`L9525`).
  - `load_channel_aesthetics_markdown(channel_id, *, channel_manifest=None, repo_dir=None) -> str` (`L601`).
  - `ChannelGCSStore` (`L12566`): `list_channel_assets()` (`L14672`), `list_reference_files()` (`L13312`), `list_channel_sets_and_music()` (`L14623`), `publish_episode_manifest()` (`L14151`), `validate_episode_assets_on_gcs()` (`L14029`).
  - **NOTE ON `validate_episode_assets_on_gcs()` (`L14029-14149`):** Raises `FilmsValidationError("MISSING_ASSET", ...)` on the *first* missing object only, without `clip_index`/`slot` aggregation or `"MISSING_PREREQUISITE_IMAGES"` code. Because `platodoom/channels.py` is frozen in Part 3, Part 3 MUST implement a dedicated Phase 3 100% GCS Asset Pre-Flight Lock function in a new Part 3 module that inspects ALL clips, enforces `refs/` or `channels/<cid>/sets/` prefix + `size_bytes > 0`, collects EVERY `(clip_index, slot, ref_id, object_path, gcs_uri, reason)` gap, and fails fast with `FilmsError("MISSING_PREREQUISITE_IMAGES", ..., status_code=400, details={"missing_assets": [...]})` before touching any Colab GPU!

#### D. `platodoom/episode_compiler.py`
- `MAX_CLIP_COMPILE_RETRIES = 2` (`L183`), `MAX_DIRECTOR_REPAIR_HOPS = 2` (`L184`), `_DIRECTOR_UPSTREAM_DEFECT_CODES` (`L185-198`).
- `compile_director_clip(...) -> Dict[str, Any]` (`L6379-6837`):
  - Accepts `channel_id`, `visual_references` (`1..9`), `framing`, `motion`, `sound`, `dialogue_turns`, `speakers`, `locked_voice_profiles`, `already_visible_on_ref`, `occurs_in_this_shot`, `num_frames` (`124` | `243` | `362`), `clip_index`, `transition_from_previous="cut"`, `chain_from_previous=False`, `render_profile`, `visual_style`, `aspect_ratio`, `music_mode`, `aesthetic_vibe`, `ref_registry`, `compiler_backend`, `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `director_repair_fn` (receives `ticket={"ticket_type": "director_shot_repair", "hop", "max_hops", "clip_index", "error_code", "error_message", "details", "diagnostics_history"}` and returns patched shot-spec dict), `max_clip_retries=2`, `max_director_repair_hops=2`, `config`, `env`, `channel_manifest`, `transport_fn`, `subprocess_fn`.
  - Returns `{"ok": True, "clip": clip_dict, "visual_style": ..., "render_profile": ..., "realism_lora_active": bool, "tier1_retries_used": int, "tier2_repair_hops_used": int, "user_prompt_bytes": int, ...}`.
  - Raises `FilmsError("CLIP_COMPILE_VALIDATION_EXHAUSTED", status_code=422)` when bounded Tier 1 + Tier 2 loops exhaust.

#### E. `platodoom/image_prompt_compiler.py`
- `lint_qwen_image_prompt(prompt: str, reference_count: int = 0) -> Dict[str, Any]` (`L306`) — `<= 5 ms` linter enforcing `SINGLE_EDIT_EXPLICIT_TAG`, `RATIO_OR_RES_IN_PROMPT`, multi-ref `<imageK>` coverage.
- `resolve_compiler_canvas_dimensions(*, wh_ratio='', ratio_follow='', resolution_tier='2k', references=()) -> Dict[str, Any]` (`L517`).
- `compile_qwen_image_prompt(*, prompt, references=(), transparent_background=False, resolution_tier='2k', backend=None, preset=None, base_url=None, model_id=None, api_key=None, thinking=None, manual_wire_protocol=None, cancel_token=None, store=None, config=None, env=None, transport_fn=None, subprocess_fn=None, ...) -> Dict[str, Any]` (`L1865`) — dynamically loads `qwen_image_2_1_t2i.md` (`n_refs == 0`) or `qwen_image_2_1_edit.md` (`1 <= n_refs <= 10`), enforces pre-flight `VISION_NOT_SUPPORTED` before GCS download, stages refs `<= 1,048,576 px` in `0o700` scratch dir, returns compiled prompt + `wh_ratio` + `ratio_follow` + resolved dims.

#### F. `platodoom/image_studio.py`
- **All 3 Expanded Gates (merged in Part 2):**
  - Gate 1: `validate_media_proxy_path(object_path: str) -> str` (`L494`) — allows `image_studio/*`, `refs/*` (including `refs/state_variants/<entity_id>/<state_hash>.png`), and 4-segment `channels/<cid>/sets/<filename>`; rejects non-set `channels/` with `403 FORBIDDEN_MEDIA_PATH` and traversal/control chars with `400 INVALID_MEDIA_PATH`.
  - Gate 2: `derive_reference_source_kind(gcs_object_path: str, explicit_kind=None) -> str` (`L540`).
  - Gate 3: `ImageStudioGCSStore.promote_output_to_reference_library(job_id, *, output_index=0, category, asset_subfolder=None, filename=None, conflict_policy='unique_suffix', entity_id=None, state_hash=None, provenance=None, style_label=None, visual_style=None) -> Dict[str, Any]` (`L1953`) — zero-download server-side GCS `rewriteTo` into `refs/{people,scenes,assets/{props,weapons,vehicles},styles}/<file>.png` or `refs/state_variants/<entity_id>/<state_hash>.png`, enforcing `validate_stylized_promotion_provenance()` (`MISSING_STYLE_LABEL` fail-fast) BEFORE copying.
- **Session, Job & `WORKER_LOST` Primitives:**
  - `ImageStudioGCSStore` (`L1149`): `get_session_status(reconcile_stale_jobs=True)` (`L1254`), `request_shutdown(session_id=None, stop_autorun=False)` (`L1377`), `create_job(payload)` (`L1575` — enforces `num_images_per_prompt`, writes `job.json` first then `inbox/<job_id>.json`), `get_job(job_id)` (`L1699`), `list_jobs(limit=50)` (`L1708`), `cancel_job(job_id)` (`L1754`).
  - Constants: `SESSION_ACTIVE_PATH = "image_studio/session/active.json"`, `SESSION_CONTROL_PATH = "image_studio/session/control.json"`, `INBOX_PREFIX = "image_studio/inbox/"`, `JOBS_PREFIX = "image_studio/jobs/"`, `MAX_REFERENCE_IMAGES = 10`, `SESSION_STALE_AFTER_SEC = 45.0`.
- **Receipt Parsing Reference (read-only in `platodoom/films_colab.py:5733,6166`):**
  - `IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")` and `parse_image_studio_receipt_from_output(combined_output)` — Part 3's Phase 2 shutdown verifier should accept/parse `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` verifying `unassign_invoked == True` AND `image_studio/session/active.json` `state == "offline"`.

#### G. `platodoom/gcs_storage.py` & `platodoom/visual_styles.py`
- `FilmsGCSStore` (`L875`): `head_object(object_path) -> Optional[Dict[str, Any]]` (`L1494`, returns `size_bytes`, `generation`, `gcs_uri`, `metadata`), `list_objects(prefix, delimiter=None, max_results=1000)` (`L1505`), `get_json(object_path, default=...)` (`L1593`), `put_json(...)` (`L2191`), `cas_update_json(...)` (`L2214`).
- `visual_styles.validate_stylized_promotion_provenance(provenance, style_label, *, visual_style=None) -> Tuple[str, str]` (`L816`) & `style_label_matches_visual_style(style_label, visual_style) -> bool` (`L757`).

---

## 4. Empirical Startup Analysis & Required Code Edits / Additions

### 4.1 Empirical CLI Cold-Latency Measurements (`B-02` & `<= 50 ms` Budget)
Measured directly on the target `8.0 GiB` macOS host (median across 5–7 cold invocations):

| Command / Path | Measured Median | Budget (`<= 50 ms`) | Root-Cause Breakdown |
|---|---:|---|---|
| `node bin/platodoom.mjs --version` (current) | **`80.0 ms`** | FAIL | V8 boot (`27.8 ms`) + 4× SHA-256 over 198 files (`~52 ms`); full `platodoom films` adds `pythonHasCoreDeps()` (`~225 ms`) + `platodoom/films.py` import (`~71 ms`) = **`~375+ ms`** |
| `node` spawning `python3 -S` (`spawnSync`) | **`52.9 ms`** | **FAIL (`+2.9 ms` over)** | Two sequential cold interpreter boots: V8 (`27.8 ms`) + CPython `-S` (`23.3 ms`) = `52.9 ms` BEFORE importing `platodoom.cli` or reading workspace files |
| `python3 -S` importing pure-stdlib module | **`24.7 ms`** | **PASS (`-25.3 ms` headroom)** | Single CPython boot without `site` |
| `python3 -c "import platodoom.cli"` | **`38.1 ms`** | **PASS (`-11.9 ms` headroom)** | Single CPython boot with `site` (zero `platodoom.films` import) |
| Pure Node ESM (`node` + `node:fs` + `JSON.parse`) | **`32.1 ms`** | **PASS (`-17.9 ms` headroom)** | Single V8 boot, zero child Python spawn |

**Architectural Consequence (CRITICAL):**
1. **`bin/platodoom.mjs` fast-path insertion point (`L14`, immediately after `const argv = process.argv.slice(2);`, BEFORE `bootstrapLocalPlatodoomRuntime()` at `L473`, BEFORE `computeSourceDigest()`, and BEFORE `pythonHasCoreDeps()` at `L501`):**
   - Detect `argv[0] === "films" && (argv[1] === "context" || argv[1] === "message")`.
   - Because V8 + CPython spawn physically sums to `52.9+ ms > 50 ms` on this host, `bin/platodoom.mjs` MUST execute `films context` and `films message` **in-process in pure Node.js** (using `node:fs`, `node:crypto`, `node:path`, `node:os`, zero child Python process) implementing the **100% identical** workspace schema, scope containment (`WORKSPACE_SCOPE_VIOLATION`), atomic temp+fsync+rename persistence, secret scrubbing, Single-Hop Reply Invariant (`MESSAGE_RECURSION_BLOCKED`), and 3-consecutive-call stall detection (`WORKER_TOOL_LOOP_STALL`) — achieving **`~32 ms` median (`<= 50 ms`)**!
2. **`platodoom/cli.py` fast-path insertion point (`L740`, top of `main()`, BEFORE `from platodoom.films import run_films_cli` at `L761` and BEFORE `build_arg_parser()`):**
   - Detect `len(raw_argv) >= 2 and raw_argv[0].lower() == "films" and raw_argv[1].lower() in ("context", "message")`.
   - Dispatch directly into a pure-stdlib Python leaf module (`platodoom/director_tools.py`, zero `platodoom.films`, `yaml`, `pydantic`, `channels`, or `llm_providers` imports at import time) — achieving **`~28–38 ms` median (`<= 50 ms`)** for direct `python3 -m platodoom.cli films context|message ...` invocations!

### 4.2 Exact Edits to Existing In-Scope Files
1. **`bin/platodoom.mjs`**:
   - Insert top-of-file fast-path handler right after `const argv = process.argv.slice(2);` (`L14`) for `films context` and `films message` (zero manifest hashing, zero `pythonHasCoreDeps`, zero Python child spawn).
   - Add every new Part 3 `.py` module path under `platodoom/` to `RUNTIME_BUNDLE_MANIFEST` (`L16-215`) in exact sorted lockstep with `platodoom/bundle.py`.
2. **`platodoom/cli.py`**:
   - Insert fast-path dispatch at `L740` (top of `main()`, before `if raw_argv and raw_argv[0].lower() == "films":` at `L761`) routing `films context` and `films message` directly to `platodoom.director_tools.run_director_tool_cli(raw_argv[1:])` without importing `platodoom.films`.
3. **`platodoom/bundle.py`**:
   - Add every new Part 3 `.py` module path under `platodoom/` to `RUNTIME_BUNDLE_MANIFEST` (`L29-228`) in exact 1:1 parity with `bin/platodoom.mjs`, and update the manifest count comment at `L424`.
4. **Existing Manifest-Length Regression Tests (`tests/`):**
   - `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py:650` (`self.assertEqual(len(py_manifest), 198)`) and `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py:1188` (`self.assertEqual(len(py_manifest), 198)`): Update the hardcoded `198` literal to match the new exact manifest count (or `>= 198` while preserving the strict `py_manifest == mjs_manifest` and `disk_py - tracked_py == set()` lockstep invariants!).

### 4.3 New Part 3 Modules to Create (Pure-Stdlib Import Discipline)
Every new module under `platodoom/` MUST keep cold import strictly stdlib-only (zero eager `PIL`, `numpy`, `scipy`, `torch`, `google`, `soundfile`, or `platodoom.films` imports) and be registered identically in `platodoom/bundle.py` and `bin/platodoom.mjs`:

1. **Atomic Local Chapter Workspace & Fast-Path Tools (`platodoom/director_workspace.py` + `platodoom/director_tools.py` — Layer 0 pure stdlib):**
   - Manages `~/.platodoom/films/director/<channel_id>/<chapter_id>/` (`0o700`, `0o600` JSON files, atomic temp+`fsync`+`os.replace`), plus optional async GCS mirror under `channels/<channel_id>/director/<chapter_id>/`.
   - Implements monotonic integer `version` optimistic concurrency control (`WORKSPACE_VERSION_CONFLICT`), strict channel/chapter path confinement (`WORKSPACE_SCOPE_VIOLATION`, plus read-only same-channel `prior_chapters` lookup), and secret scrubbing (regex patterns matching `hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer ` plus configured secrets) before disk persistence or streaming.
   - Implements `films_context` (`list`, `search`, `get` returning complete schema-typed JSON with zero raw byte-slicing) with normalized `(tool, op, args_hash)` stall tracker (deduplication notice on repeat, abort after `3` consecutive non-advancing calls with `WORKER_TOOL_LOOP_STALL`).
   - Implements `films_message` (`message_id`, `from_role`, `to_role`, `needs_reply`, `reply_to_message_id`, `artifact_refs`, `body`, `created_at`, `status` in `{"open", "replied", "acknowledged"}`), Single-Hop Reply Invariant (`MESSAGE_RECURSION_BLOCKED` whenever a worker servicing an incoming `needs_reply: true` message attempts to emit another `needs_reply: true` message), and `run_director_tool_cli()` CLI entrypoint for `platodoom films context|message`.
   - Implements `channel_continuity.json` persistence & loader (`~/.platodoom/films/director/<channel_id>/channel_continuity.json` + optional GCS mirror) storing canonical `entity_id`s, aliases, promoted `v0_base`/`v1_act_base` refs, locked 6-key `voice_profile`s, closing `scene_end_state`, and surviving active World Deltas for sequential Chapter `K+1`.

2. **Open Base-Anchored World-Delta Engine (`platodoom/world_deltas.py`):**
   - Validates open entity-scoped lowercase `snake_case` `delta_key` (`^[a-z][a-z0-9_]{1,47}$`), `operation` in `{"SET", "REPLACE", "CLEAR"}` (`SET` rejects already-active key; `REPLACE`/`CLEAR` reject inactive key; `CLEAR` requires `visual_state == ""`), and equipped canonical asset citations (`<= 10` total edit refs, failing fast with `TOO_MANY_REFERENCE_IMAGES`).
   - Replays chronological shots per chapter (seeded from Chapter `K`'s surviving active deltas) to compute per-entity active delta maps, `CLEAR`-to-`{}` revert to immutable `v0_base`/`v1_act_base` (`0` GPU jobs), explicit Act Base promotion (`v1_act_base` under `refs/{people,scenes,assets/<sub>}/<entity_slug>_act<N>.png` resetting deltas to `{}`), and content-addressed SHA-256 `state_hash` over `(anchor_ref_id + generation, sorted (delta_key, normalized visual_state), sorted equipped canonical asset ref_ids + generations)` → deduplicated `refs/state_variants/<entity_id>/<state_hash>.png`.
   - Produces per-shot ref bindings enforcing transition-shot (binds prior entering-state `ref_id` + `occurs_in_this_shot`) vs. downstream-shot (binds single active variant `ref_id` + `already_visible_on_ref`; never simultaneous base + variant) and builds the ordered Phase 2 Sub-Batch 1 (`v0_base`/`v1_act_base` T2I) → Sub-Batch 2 (`refs/state_variants/...` Edit directly from immutable anchor) manifest.

3. **Parallel Live Director Production Room & Pre-Image Coherence Gate (`platodoom/director_room.py`):**
   - **Upfront Scene Partitioning (`00_scene_marker.md`):** Auto-bypass predicate (`<= 4` non-empty paragraphs AND `<= 2,500` chars AND no explicit multi-scene headers); contiguous coverage validator (`1..PARAGRAPH_COUNT`, sequential 1-based `scene_index`, `start_1 == 1`, `start_k <= end_k`, `start_{k+1} == end_k + 1`, `end_N == PARAGRAPH_COUNT`, non-empty `label`) failing `SCENE_PARTITION_INVALID` with bounded `<REVISION_NOTE>` retries (`max_revisions`, default `3`, else `REVISION_LIMIT_EXCEEDED`).
   - **Concurrent Live Worker Orchestrator (`01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a`/`05b`/`05c`):**
     - Event-driven dispatch over the shared atomic local chapter workspace; bounded concurrency using `llm_providers.get_lane_semaphore()` (`<= 2` Lane 2 CLI default [hard max `<= 3`], `<= 4` Lane 1 API default, `<= 2` local GPU).
     - Multi-turn Lane 1 tool loop (passing `tools=[films_context, films_message]` with `response_schema=None`, checking `validate_preflight_capabilities(..., has_tools=True)` -> `TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless explicit `direct_context_mode=True`, preserving opaque signatures via `append_assistant_turn_with_signatures()`, parsing & schema-validating final JSON); Direct-Context Mode (deterministic bounded workspace snapshot injection, `tools=()`, identical validation gates); Lane 2 CLI mode (passing workspace path + role context + fast-path CLI instructions).
     - Deterministic Python ownership: mints canonical `entity_id` / immutable `ref_id` for `existing_entity_id: null` entities, maps qualitative `pacing` (`"brief"` → `124`, `"standard"` → `243`, `"extended"` → `362` @ `24 fps`), enforces 6-key `voice_profile` validation & drift immunity via `channels.validate_voice_profile*()`, tracks live `needs_reply: true` single-item pause while worker continues independent work, and streams redacted live events with inline operator **inspect**, **edit** (version bump + scoped downstream invalidation), and **cancel** (`CancellationToken` clean teardown preserving committed checkpoints).
   - **Quiescence & Deterministic Zero-LLM Pre-Image Coherence Gate:**
     - Runs only when `active_workers == 0` and `open_needs_reply_messages == 0`.
     - Validates all 6 mandatory invariants: (1) contiguous paragraph/beat/verbatim-dialogue coverage, (2) valid `entity_id` / `appears_visually == true` / `1..9` `visible_asset_ids`, (3) valid immutable 6-key `voice_profile`s & off-screen/voiceover exclusion from `visible_asset_ids`, (4) valid `delta_key` `SET`/`REPLACE`/`CLEAR` state machine, (5) complete `v0_base` briefs for all brand-new visual entities (`matched_roster_id: null` and `appears_visually: true` for subjects), (6) clean `sequence_id` / `"cut"` / `pacing` bindings.
     - Dispatches bounded targeted repairs (`<= max_revisions`) or halts cleanly with `COHERENCE_GATE_FAILED` (`0` GPUs touched).

4. **Phase 2 Sub-Batch Runner, Warm Re-Roll Cascade, `WORKER_LOST` GCS Reconciler & Phase 3 100% GCS Pre-Flight Lock (`platodoom/director_pipeline.py`):**
   - **Phase 2 Sub-Batch Orchestration:** Compiles T2I (`05a`/`05b`/`05c`) & Edit (World-Delta variants) prompts via `compile_qwen_image_prompt()` (`num_images_per_prompt = 1`; `05a`/`05c` `wh_ratio="1:1"`, `05b` chapter aspect ratio; 1-ref edits `ratio_follow="<image1>"` with zero `<image1>` in prose; 2..10-ref edits `<image1>` base + `<image2>..<imageK>` canonical assets). Executes Sub-Batch 1 (`v0_base`/`v1_act_base`) → promotes via zero-download `ImageStudioGCSStore.promote_output_to_reference_library()` with mandatory dual `provenance` + `style_label` (validated via `validate_stylized_promotion_provenance()`) → starts Sub-Batch 2 (`refs/state_variants/<entity_id>/<state_hash>.png`) strictly after all required Sub-Batch 1 anchors and equipped assets exist in GCS.
   - **Warm Operator Re-Roll & Anchor Cascade:** Supports selective re-roll of any individual asset while `Qwen_Image_2_1_Studio.ipynb` is warm; re-rolling a base anchor or equipped canonical asset invalidates dependent `refs/state_variants/...` targets (recomputing `state_hash` with the new anchor/asset `generation`) and queues selective re-renders.
   - **`WORKER_LOST` GCS Existence Reconciler:** Reconciles the chapter's Phase 2 manifest directly against live GCS `head_object()`:
     1. Target destination already exists with `size_bytes > 0` → mark promoted & skip (`0` duplicate GPU renders).
     2. Prior job completed with unpromoted `image_studio/jobs/<job_id>/outputs/out_01.png` → finish zero-download `promote_output_to_reference_library()` directly (`0` duplicate GPU renders).
     3. Missing / failed `WORKER_LOST` target → enqueue strictly missing targets in Sub-Batch 1 → Sub-Batch 2 order.
   - **Phase 2 Clean GPU Release Verification:** Issues `ImageStudioGCSStore.request_shutdown()` (`image_studio/session/control.json`) and verifies `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`) + `image_studio/session/active.json` `state == "offline"` before handing off to Phase 3.
   - **Phase 3 Stateless Chapter Compilation & 100% GCS Asset Pre-Flight Lock:**
     - Compiles every shot via `episode_compiler.compile_director_clip()` with shared `RefRegistry`, locked 6-key `voice_profile` map, two-bucket `already_visible_on_ref` vs. `occurs_in_this_shot`, and `director_repair_fn` callback wired to `04_shot_director`.
     - Assembles `episode.json` (`episode_mode = "director_chapter"`, `transition_from_previous = "cut"`, per-clip `realism_lora_active`).
     - Executes **100% GCS Asset Pre-Flight Lock** (`verify_phase3_episode_assets_locked(gcs, manifest)`): checks EVERY clip's visual references across the entire episode for canonical prefix (`refs/` or `channels/<cid>/sets/`) and live GCS `head_object()` `size_bytes > 0`, failing fast with `FilmsError("MISSING_PREREQUISITE_IMAGES", ..., status_code=400, details={"missing_assets": [...]})` listing exact `clip_index`, `slot`, `ref_id`, `object_path`, and `gs://<bucket>/<path>` (`0` GPUs booted on any gap).
     - Commits updated `channel_continuity.json` on chapter completion.

### 4.4 Upstream Callers & Downstream Consumers Map
- **Upstream Callers (Current & Future):**
  - **In Part 3:** `bin/platodoom.mjs` (`films context`, `films message`), `platodoom/cli.py` (`films context`, `films message`), direct Python callers & Part 3 E2E/unit test suite.
  - **Deferred to Part 5 (`platodoom/films.py`):** Localhost Studio UI routes for live Production Room SSE streaming, operator inspect/edit/cancel, Phase 2 warm re-roll UI, and chapter continuation trigger.
  - **Deferred to Part 6 (`platodoom/films_colab.py`):** 4-Plane Cross-Process 1-GPU Exclusivity Lock (`colab_gpu_session.lock` / `COLAB_GPU_BUSY`) wrapping Phase 2 (`phase="phase2_image"`) and Phase 3 (`phase="phase3_video"`) launches.
- **Downstream Consumers (Already Merged in Parts 1 & 2):**
  - `platodoom/prompt_loader.py` (`load_prompt`)
  - `platodoom/llm_providers.py` (`resolve_provider`, `probe_model_capabilities`, `validate_preflight_capabilities`, `invoke_llm_structured_json`, `append_assistant_turn_with_signatures`, `parse_strict_json_output`, `validate_json_against_schema`, `get_lane_semaphore`, `CancellationToken`, `scrub_secrets_text`, `redact_llm_payload`)
  - `platodoom/image_prompt_compiler.py` (`compile_qwen_image_prompt`, `lint_qwen_image_prompt`, `resolve_compiler_canvas_dimensions`)
  - `platodoom/image_studio.py` (`ImageStudioGCSStore`, `validate_media_proxy_path`, `derive_reference_source_kind`)
  - `platodoom/episode_compiler.py` (`compile_director_clip`)
  - `platodoom/channels.py` (`RefRegistry`, `validate_voice_profile`, `validate_voice_profile_immutability`, `validate_clip_speaker_bindings`, `validate_episode_manifest`, `ChannelGCSStore`, `load_channel_aesthetics_markdown`)
  - `platodoom/visual_styles.py` (`validate_stylized_promotion_provenance`, `style_label_matches_visual_style`)
  - `platodoom/gcs_storage.py` (`FilmsGCSStore`, `validate_gcs_object_path`, `build_gcs_uri`)
  - `platodoom/batch_queue.py` (`BatchQueueGCSStore.enqueue_episode_job`)
