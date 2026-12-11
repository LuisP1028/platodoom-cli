# Codebase & Dataflow Map — Functional Specification 010

**Run ID:** `20261211T203158-237-we6y`  
**Branch:** `agent/codebase-mapper-20261211T203158-237-we6y`  
**Spec Anchor:** `functional_specification_010.md`  
**Glossary Anchor:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a dual-runtime Python + Node.js CLI/studio application (stdlib-first Python core in `platodoom/`, Node launcher wrapper in `bin/platodoom.mjs`, embedded Studio web app in `platodoom/films.py`, standalone public website backend in `platodoom/web_api.py` + `server/app.py`, static public frontend in `web/`, and Google Colab ComfyUI rendering notebooks in `notebooks/`).

### Active Directory Layout (Relevant to Spec 010)
```text
platodoom-cli/
├── bin/platodoom.mjs                       # Node CLI launcher & hermetic bundle digest sync (RUNTIME_BUNDLE_MANIFEST)
├── package.json                            # npm package `files` whitelist (must include `styles/`)
├── LANGUAGE.md                             # Authoritative evaluation glossary & PLATODOOM // FILMS domain vocabulary
├── channels/
│   └── knightcore/
│       └── aesthetics.md                   # EXISTING (5 lines) — contains conflicting "Live-action everyday realism" line; to be replaced by `theatrics.md`
├── styles/                                 # MISSING — must be created with `photorealistic.md`, `ps2.md`, `claymation.md`
├── platodoom/
│   ├── __init__.py                         # Lazy public re-exports
│   ├── bundle.py                           # Hermetic runtime bundle manifest (`RUNTIME_BUNDLE_MANIFEST`) — must match `bin/platodoom.mjs` verbatim
│   ├── config.py                           # `~/.platodoom/config.json` schema (`DEFAULT_USER_CONFIG_SCHEMA`), atomic 0o600 writes
│   ├── channels.py                         # Channel domain store, render profile registry, Seed Bank, Camera Styles, 6-section Ref2VA prompt assembler/validator, GCS & Drive stores
│   ├── episode_compiler.py                 # Ref2VA Prompt Compiler Node (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` — STRICTLY UNTOUCHED), multi-clip/single-clip/reroll/verbatim compilation across `agy-local`, `gemini`, `qwen3.8-27b`
│   ├── gemini_compiler.py                  # Direct Gemini API structured JSON client (`invoke_gemini_structured_json`), website Custom Scene & Swap compilers, `PENDING_COMPILE -> QUEUED` sweep
│   ├── films.py                            # Localhost Studio HTTP server (`FilmsLocalServer` / `FilmsRequestHandler`), `/api/channels/*` CRUD & compile routes, embedded Studio HTML/JS (`_render_studio_html`), `run_films_cli`
│   ├── films_colab.py                      # Direct Studio & FIFO Batch Colab notebook `@param` stamping, manifest profile alignment (`_align_manifest_for_target_profile`), Selenium launcher
│   ├── batch_queue.py                      # GCS OCC FIFO queue (`queue/{episodes,swap}/`), covering metadata index, demand inspection, job transitions
│   ├── batch_orchestrator.py               # Cron orchestrator tick: compile sweep -> demand inspect -> conditional Colab batch launch
│   ├── gcs_storage.py                      # Pure-stdlib GCS JSON/binary client, CAS updates, `{Web Delivery Packaging}`
│   ├── web_api.py                          # SSH Server Mac public website HTTP API (`WebApiService` / `WebApiHTTPHandler`)
│   ├── character_swap.py                   # Character Swap V1.5 domain module (out-of-scope, must remain regression-free)
│   └── person_ortho.py                     # Gemini ortho synthesis & `FatalGeminiAuthOrBillingError` / `_classify_gemini_fatal_error`
├── notebooks/
│   ├── MiniMax_H3_Episode_Engine.ipynb     # `{Direct Studio Notebook}` 30-step renderer (currently hardcodes Realism LoRA + `r34l1sm`)
│   ├── MiniMax_H3_Episode_Batch.ipynb      # `{FIFO Batch Notebook}` warm drainer (currently binary Turbo vs. Realism LoRA; forces website jobs to `realism_30step`)
│   └── MiniMax_H3_Prompt_Lab_Turbo8.ipynb  # `{Direct Studio Notebook}` 8-step Turbo draft renderer (retained untouched)
├── scripts/
│   └── batch_cron_orchestrator.py          # Headless cron entrypoint calling `run_batch_orchestrator_tick`
├── server/
│   ├── app.py                              # Public website API server entrypoint
│   └── seed_starter_assets.py              # Starter GCS assets & channel manifest seeder
├── web/
│   └── js/create-deck.js                   # Static `{Public TikTok-Style Website}` Create Deck
└── tests/
    ├── test_batch_storage_and_compiler.py  # Batch queue, Gemini compiler, notebook AST/secret/param & wire interop tests
    ├── test_batch_architecture_and_ui.py   # Conditional batch launch, Studio HTTP routes, V8 JS check, Node/Python `RUNTIME_BUNDLE_MANIFEST` parity test
    └── test_web_api.py                     # Website API CORS, Custom Scene caps/auto-seed, Swap, and job status tests
```

### Active Entry Points
1. **Local Studio Server & UI:** `platodoom films` -> `platodoom/films.py:run_films_cli()` (`L18078`) -> `ensure_films_server()` -> `FilmsLocalServer` (`L14938`) exposing `/api/channels/*` and embedded Studio HTML/JS (`_render_studio_html`, `L4234-L14614`).
2. **Episode / Clip Compilation Core:**
   - Multi-clip & montage compilation: `platodoom/episode_compiler.py:compile_episode_prompts()` (`L2337-L2573`)
   - Single-clip `{Custom Clip Builder}` & website custom scene: `platodoom/episode_compiler.py:compile_single_custom_clip()` (`L2968-L3301`)
   - Single-clip re-roll: `platodoom/episode_compiler.py:reroll_single_clip()` (`L2576-L2856`)
   - Verbatim zero-LLM bypass: `platodoom/episode_compiler.py:compile_verbatim_episode()` (`L2058-L2242`)
3. **Headless Gemini Website / Batch Compilation:**
   - Inline website submission: `platodoom/web_api.py:WebApiService.submit_custom_scene()` (`L1580-L1654`) -> `platodoom/gemini_compiler.py:compile_website_custom_scene_submission()` (`L553-L743`)
   - Headless cron sweep: `scripts/batch_cron_orchestrator.py:main()` -> `platodoom/batch_orchestrator.py:run_batch_orchestrator_tick()` (`L399-L820`) -> `platodoom/gemini_compiler.py:sweep_pending_compile_jobs()` (`L1057-L1250`)
4. **Colab Notebook Staging & Execution:**
   - Direct Studio: `POST /api/channels/<cid>/colab/launch` -> `platodoom/films_colab.py:launch_episode_on_colab()` (`L1336`) -> `stage_episode_colab_notebook()` (`L441`) -> `build_configured_episode_notebook_dict()` (`L210`)
   - FIFO Batch: `POST /api/batch/launch` / cron orchestrator -> `platodoom/films_colab.py:launch_conditional_batch_on_colab()` (`L2794`) -> `stage_batch_colab_notebook()` (`L2114`) -> `build_configured_batch_notebook_dict()` (`L1904`)

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Current Compilation & Render Dataflow (Pre-Spec 010)
```text
[Operator / Website / Batch Sweep]
   │
   ├─► Channel State Load:
   │     • Local prefs: ~/.platodoom/config.json -> films.channels.<cid>
   │     • Remote SSOT: gs://<bucket>/channels/<cid>/channel.json (ChannelGCSStore)
   │     • Local repo markdown: channels/<cid>/aesthetics.md (load_channel_aesthetics_markdown)
   │     • Banks currently stored on channel.json & prefs: `seed_bank` (18 legacy v5 knightcore seeds), `camera_styles` (5 defaults)
   │     • NO `styles/` bank, NO `locations` bank, NO rolling anti-repeat history
   │
   ├─► Static Scenario Selection (NO Action Writer, NO Location Writer):
   │     • Montage (`compile_episode_prompts`): draws `clip_count` entries from `seed_bank` (`draw_distinct_seeds`) + `camera_styles` (`draw_distinct_camera_styles`)
   │     • Website blank scenario (`compile_website_custom_scene_submission`): `select_website_auto_seed_and_costar()` draws 1 `seed_bank` entry + fills Subject 2 co-star from `refs/people/` if needed
   │     • Custom Clip Builder (`compile_single_custom_clip`): uses operator `situation` or `raw_prompt`
   │
   ├─► Ref2VA Prompt Compiler Node (`episode_compiler.py`):
   │     • System prompt: `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`)
   │     • User prompt embeds `aesthetics.md` + raw Scenario + Camera Style + `<Subject 1..K>` / `<Audio 1..M>` slot inventory
   │     • Backends: `agy-local` (`_invoke_headless_agy`), `gemini` (`invoke_gemini_structured_json`), `qwen3.8-27b` (`_compile_via_warm_qwen`)
   │     • Returns JSON fields: `summary`, `detailed_description` (`[Shot 1] ...`), `overall_soundscape`
   │
   ├─► Deterministic 6-Section Ref2VA Prompt Assembly (`channels.py:format_ref2va_prompt` L1745-L1974):
   │     • Emits `subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`, `overall_soundscape:`, `non_diegetic_music:`
   │     • Hardcodes `<Subject N> (appears in [Shot 1]): fully_preserved.` for ALL person refs (L1918)
   │     • Injects `r34l1sm` into `summary:` whenever `use_realism_lora=True`; strips `r34l1sm` when `turbo_8step` / `use_realism_lora=False`
   │     • NO official style opening sentence before `[Shot 1]`
   │
   ├─► Manifest Validation (`channels.py:validate_episode_manifest` L3798-L4297):
   │     • Enforces `1..9` visual refs, `0..3` voice refs (`<= 15.0s`), `<= 12` total refs (`validate_clip_reference_caps`)
   │     • Enforces `validate_ref2va_prompt()` (bijection, 0 ghost refs, dialogue guard, Turbo `r34l1sm` guard)
   │     • Normalizes `render_profile` via `resolve_render_profile()` (currently only `realism_30step` or `turbo_8step`)
   │     • WHITELISTS `clip_out` (`L4154-L4176`) and `compiler_telemetry` (`L4232-L4238`) — drops unrecognized keys!
   │
   └─► Storage & Colab Execution:
         • Direct Studio: publishes `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json`, stages `0o600` `.ipynb` in `<PLATODOOM_HOME>/colab_staged/<cid>/<ep_id>/` + GCS backup
         • FIFO Batch: writes `gs://<bucket>/queue/episodes/<batch_job_id>.json` with `bj_profile` custom metadata
         • `MiniMax_H3_Episode_Engine.ipynb` (Cell 5): ALWAYS attaches node `"17"` (`LoraLoaderModelOnly`, Realism LoRA) + injects `r34l1sm`
         • `MiniMax_H3_Episode_Batch.ipynb` (Cell 5): binary `if use_turbo ... else: Realism LoRA`; forces `job_source == "website"` -> `realism_30step`
```

### 2.2 Persistence & Storage Locations
| Storage Layer | Path / Prefix | Current Contents | Spec 010 Additions / Updates |
|---|---|---|---|
| **Repo Tracked Creative Files** | `channels/knightcore/aesthetics.md` | 5-line aesthetics markdown with conflicting live-action Look line | Replace with `channels/knightcore/theatrics.md` (clean energy/comedy/motion/sound only); keep legacy `aesthetics.md` read fallback in loader |
| **Repo Shared Style Bank** | `styles/*.md` *(missing)* | Does not exist | Add `styles/photorealistic.md`, `styles/ps2.md`, `styles/claymation.md` |
| **Local User Config (`0o600`)** | `~/.platodoom/config.json` (or `$PLATODOOM_HOME/config.json`) | `films.channels.<cid>`: `aesthetic_vibe`, `render_profile`, `compiler_backend`, `seed_bank`, `last_random_seed_id`, exclusions | Add `theatrics_markdown` / `locations` / `styles` overrides / `action_source` / `location_source`; allow `"gemini"` in `compiler_backend` and `"base_30step"` in `render_profile` |
| **Local Rolling Anti-Repeat History (`0o600`)** | `<PLATODOOM_HOME>/channel_history/<cid>.json` *(new)* | Does not exist | Per-channel atomic temp-file-and-rename JSON capped at `<= 30` actions/props + `<= 30` locations (`<= 256 KiB`) |
| **GCS Channel Manifest (SSOT)** | `gs://<bucket>/channels/<cid>/channel.json` | `schema_version`, `aesthetic_vibe`, `aesthetics_markdown`, `style_bible`, `camera_styles`, `seed_bank`, `sticky_render_profile` | Persist `theatrics_markdown`, `locations` (16 knightcore defaults), `styles` (per-channel enable toggles / custom overrides), upgraded 10-seed `seed_bank` |
| **GCS Episode Manifest** | `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json` | `render_profile`, `video_spec`, `assets`, `clips`, `compiler_telemetry` | Preserve `base_30step` profile & full Stage 0–2 provenance fields on `clips[]` and `compiler_telemetry` |
| **GCS Batch Queue** | `gs://<bucket>/queue/episodes/<batch_job_id>.json` | `render_profile_id`, `bj_profile` custom metadata | Already string-agnostic for `render_profile_id` (`"base_30step"` works cleanly; `_queue_requires_turbo_preload` only triggers on `"turbo_8step"`) |

---

## 3. Existing Modules & Functions to Reuse (Zero Shadow Code)

Downstream planners and implementers MUST reuse and extend these verified existing primitives:

### 3.1 `platodoom/channels.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `RENDER_PROFILE_REGISTRY` (`L139-L180`) | `Dict[str, Dict[str, Any]]` | Add `"base_30step"` entry (`steps=30`, `sampler="res_multistep"`, `scheduler="beta"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`, `backing_notebook="notebooks/MiniMax_H3_Episode_Engine.ipynb"`). |
| `VALID_COMPILER_BACKENDS` (`L135`) | `Tuple[str, ...] = ("agy-local", "qwen3.8-27b")` | Extend to `("agy-local", "qwen3.8-27b", "gemini")` so channel preferences match `episode_compiler.COMPILER_BACKENDS` (`L88`). |
| `load_channel_aesthetics_markdown` (`L274-L313`) | `(channel_id=..., *, channel_manifest=None, repo_dir=None) -> str` | Extend / add `load_channel_theatrics_markdown(...)` reading `theatrics_markdown` -> `channels/<cid>/theatrics.md` -> fallback `aesthetics_markdown` -> `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> default theatrics; retain `load_channel_aesthetics_markdown` as alias. |
| `resolve_aspect_ratio_dimensions` (`L636-L696`) | `(aspect_ratio="9:16", *, render_profile=None, strict=True) -> Dict[str, Any]` | Reuse directly — already checks `is_turbo = rp_id in ("turbo_8step", ...)` so `base_30step` gets production `768x1344` / `1344x768`. |
| `validate_clip_reference_caps` (`L770-L872`) | `(visual_refs, voice_refs=()) -> Dict[str, int]` | Reuse directly for Stage 0 and all entrypoints (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` total). |
| `normalize_seed_bank` (`L917-L979`), `upgrade_legacy_seed_bank` (`L989-L1065`), `apply_seed_bank_action` (`L1068-L1192`), `draw_random_seed` (`L1195-L1230`), `draw_distinct_seeds` (`L1233-L1277`) | Standard Seed Bank CRUD & deterministic draw | Reuse & extend: replace `KNIGHTCORE_DEFAULT_SEED_BANK` (`L335-L534`) with the 10 Spec §3.3 Golden Action Seeds; update `upgrade_legacy_seed_bank` to detect legacy v5 defaults and migrate cleanly while preserving custom seeds & emptied `[]`. Mirror this exact CRUD/draw pattern for Golden Locations (`locations`). |
| `normalize_camera_styles` (`L1285-L1312`), `draw_distinct_camera_styles` (`L1315-L1355`) | `(camera_styles, count, *, avoid_style_ids=(), rng=None) -> List[Dict[str, Any]]` | Reuse directly in Stage 0 deterministic draw. |
| `format_ref2va_prompt` (`L1745-L1974`) | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A") -> str` | Extend with optional `style_opening: str = ""` and `person_retention_marker: str = "fully_preserved"` parameters: prepend `style_opening` immediately before `[Shot 1]` inside `detailed_description` (after fallback `summary_clean` extraction, avoiding duplicate injection) and emit `person_retention_marker` at `L1918`. |
| `validate_ref2va_prompt` (`L1977-L2159`) | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only") -> Dict[str, str]` | Reuse directly; `L2140` already enforces `FORBIDDEN_PROFILE_COMBO` whenever `use_realism_lora is False` (covers `base_30step` automatically). |
| `list_render_profiles` (`L2391-L2396`) | `() -> List[Dict[str, Any]]` | Extend to return `realism_30step`, `base_30step`, `turbo_8step` AND accept optional `channel_kind: Optional[str] = None` (fixes existing latent `TypeError` at `platodoom/films.py:16350`!). |
| `resolve_render_profile` (`L2459-L2579`) | `(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None) -> Dict[str, Any]` | Extend for `base_30step` (plus strict guard forbidding `use_realism_lora=True` or `realism_lora_strength > 0` when `base_30step` is explicitly selected). |
| `validate_episode_manifest` (`L3798-L4297`) | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` | Reuse & extend `clip_out` (`L4154-L4176`) and `telemetry_out` (`L4232-L4238`) to preserve Stage 0–2 provenance keys. |

### 3.2 `platodoom/episode_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) | `str` constant | **DO NOT MODIFY** (hard Spec §1.2 & §7.1 invariant). |
| `check_plain_agy_preflight` (`L174-L197`) | `(*, env=None) -> Dict[str, Any]` | Reuse directly for `agy-local` Stage 1 & Stage 2 writers. |
| `_extract_json_object_from_text` (`L299-L357`) | `(raw_text: str) -> Dict[str, Any]` | Reuse directly for JSON extraction across all 3 writer backends. |
| `_invoke_headless_agy` (`L360-L481`) | `(prompt, *, schema, timeout_sec, env=None, subprocess_fn=None, agy_bin=None, add_dirs=()) -> Tuple[Dict[str, Any], float]` | Reuse directly for `agy-local` Stage 1 & Stage 2 writers (passing writer-specific schemas and `55.0s`/`85.0s` timeouts). |
| `probe_warm_qwen_endpoint` (`L211-L245`) & `_compile_via_warm_qwen` (`L2248-L2331`) | `(*, prompt, craft_question="", env=None, qwen_client_fn=None, mcp_call_fn=None) -> Tuple[Dict[str, Any], float]` | Parameterize optional `system_prompt: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `timeout_sec: float = 55.0`, `probe_timeout_sec: float = 5.0` so Stage 1 & Stage 2 reuse warm-only discovery + Spec 880 lease protection (`acquire_films_llm_lease` / `release_films_llm_lease`) with zero duplicate Qwen client code. |
| `_build_clip_ref2va_prompt` (`L1673-L1809`) | `(rc, *, refs, voice_refs=(), subjects, items, sets, render_profile, dialogue_mode, music_mode, prune_unused_voices=True)` | Extend with optional `style_spec: Optional[Mapping[str, Any]] = None` forwarding `style_opening` + `person_retention_marker` to `format_ref2va_prompt()`. |
| `compile_episode_prompts` (`L2337-L2573`) & `compile_single_custom_clip` (`L2968-L3301`) | Public Stage 3 entrypoints | Wire Order A upstream pipeline (Stage 0 -> Stage 1 -> Stage 2 -> Stage 3) cleanly ahead of `_build_episode_compiler_prompt` / Stage 3 LLM call, bypassing Stage 1 & 2 on verbatim / explicit custom scenario inputs. |

### 3.3 `platodoom/gemini_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior & Reuse Strategy |
|---|---|---|
| `invoke_gemini_structured_json` (`L223-L376`) | `(*, system_prompt, user_prompt, response_schema, api_key=None, model_id=None, timeout_sec=45.0, config=None, env=None, genai_client_fn=None) -> Tuple[Dict[str, Any], float]` | Reuse directly for Stage 1 Action Writer & Stage 2 Location Writer on `backend="gemini"` — already implements single-key resolution (`resolve_compiler_gemini_api_key`), `google-genai` SDK + stdlib REST fallback, `FatalGeminiAuthOrBillingError` (`401`/`402`/`403`, `0` retries), and `<= 1` transient retry within hard timeout! |
| `select_website_auto_seed_and_costar` (`L409-L522`) | `(store, channel_id, *, attached_visual_refs, channel_manifest, rng_seed=None)` | Reuse co-star selection logic when website blank-scenario auto-generation needs a second person reference. |
| `compile_website_custom_scene_submission` (`L553-L743`) | `(store, submission, *, channel_id=None, timeout_sec=45.0, config=None, env=None, genai_client_fn=None)` | Currently hardcodes `render_profile = "realism_30step"` (`L609`, `L661`) and draws only from `seed_bank`. Update carefully to integrate Stage 0 style/profile resolution while preserving full backward compatibility with existing tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`). |

### 3.4 `platodoom/config.py`
- `atomic_write_json` / `platodoom/films.py:_atomic_write_json_0600` (`L256-L298`) and `resolve_platodoom_home` (`platodoom/config.py`) — reuse directly for crash-safe atomic rolling anti-repeat history persistence (`0o600` temp-file + `os.replace`).

---

## 4. Required Code Edits, New Components & Callers

### 4.1 New Files & Modules Required
1. **`channels/knightcore/theatrics.md`** *(replaces `channels/knightcore/aesthetics.md`)*:
   - Pure comedic/narrative DNA ("two friends joshin' around" / deadpan gremlin mischief / casual cartoonish escalation), character dynamics (solo `<Subject 1>` vs. peer `<Subject 1>`/`<Subject 2>`), 1–2 beat `5–7s` pacing, snappy motion + ragdoll contact physics, raw diegetic sound — **zero visual stylization look directives**.
2. **`styles/photorealistic.md`**, **`styles/ps2.md`**, **`styles/claymation.md`**:
   - Human-editable Markdown files defining `id`, `label`, `enabled`, official 1-sentence MiniMax-H3 style opening (Spec §3.2 exact text), `compatible_render_profiles`, and `person_retention_marker` (`fully_preserved` vs. `partially_preserved`).
3. **New Creative Writer / Style / History Module(s)** (e.g., `platodoom/styles.py` + `platodoom/creative_writers.py`, or unified `platodoom/creative_writers.py`):
   - **Style Bank loader & Stage 0 profile/style compatibility resolver:** `load_default_styles_bank()`, `resolve_channel_styles()`, `apply_styles_action()`, `resolve_stage0_style_and_render_profile()` (handling locked `realism_30step` -> `photorealistic`-only or `400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE`; locked `base_30step`/`turbo_8step` -> all enabled styles; auto mode -> draw style first, episode-level coherence resolving to `base_30step` if any clip is non-photorealistic else `realism_30step`; `0` enabled styles -> `400 EMPTY_STYLE_BANK`).
   - **Rolling Anti-Repeat History Store:** `load_channel_rolling_history()`, `append_channel_rolling_history()` (atomic `0o600` temp-file-and-rename, hard cap `<= 30` actions + `<= 30` locations, `<= 10` recent items injected into Stage 1/2 prompts, `<= 256 KiB` ceiling, clean `[]` on missing, visible warning/error on corruption without touching channel manifests).
   - **Stage 1 Per-Channel Action Writer:** supports `action_source="writer"` (default) and `action_source="seed_bank"` / explicit `seed_id` (`0 ms` Stage 1 LLM cost); injects `theatrics.md`, enabled `seed_bank` few-shot anchors, drawn `style`, exact attached `<Subject 1..K>` count + items/voices, `dialogue_mode`, and `<= 10` recent actions/props; validates output contract (`<= 450` chars/clip, only attached `<Subject 1..K>`, location-open, no `<d>` if `non_verbal_only` & 0 voices, `action_tag`/`props_used`); allows `<= 1` bounded retry with violation feedback before failing fast with `WRITER_CONTRACT_VIOLATION` (`0` Stage 3 / GPU calls).
   - **Stage 2 Per-Channel Location Writer:** executes strictly AFTER Stage 1; `0 ms` bypass when `location_locked_by_set_ref == True` (explicit `Set` visual ref attached); direct draw when `location_source="location_bank"` / explicit `location_id` (`0 ms`, `400 EMPTY_LOCATION_BANK` if 0 enabled); default `location_source="writer"` injects Stage 1 Action, `theatrics.md`, enabled `locations` few-shot anchors, drawn `style`, and `<= 10` recent locations; validates clean single-identity setting (`<= 350` chars/clip, `location_tag`, preserves Action/weapons/`<Subject 1..K>`), `<= 1` bounded retry before `WRITER_CONTRACT_VIOLATION`.
   - **Multi-Backend Dispatch Helper:** routes Stage 1 & Stage 2 across `gemini` (`<= 25s` 1-clip / `<= 40s` multi-clip), `agy-local` (`<= 55s` / `<= 85s`), and `qwen3.8-27b` (`<= 5s` warm probe, `<= 55s` inference) with zero silent backend fallback.

### 4.2 Existing Files Requiring Modifications & All Affected Callers

| File | Required Modifications | Upstream Callers / Downstream Consumers |
|---|---|---|
| **`platodoom/channels.py`** | 1. Add `"base_30step"` to `RENDER_PROFILE_REGISTRY`, `_RENDER_PROFILE_ALIASES`, `_WORKFLOW_MODE_TO_PROFILE_ID`, `list_render_profiles(channel_kind=None)`, `resolve_render_profile()` (with strict guard against `use_realism_lora=True` on `base_30step`).<br>2. Add `"gemini"` to `VALID_COMPILER_BACKENDS` (`L135`).<br>3. Add `load_channel_theatrics_markdown()` (`theatrics.md` primary, `aesthetics.md` legacy fallback) and strip live-action look wording from `KNIGHTCORE_DEFAULT_AESTHETIC_VIBE` / new `KNIGHTCORE_DEFAULT_THEATRICS`.<br>4. Replace 18 v5 seeds in `KNIGHTCORE_DEFAULT_SEED_BANK` (`L335-L534`) with the 10 Spec §3.3 Golden Action Seeds; bump `KNIGHTCORE_STYLE_BIBLE_VERSION` and update `upgrade_legacy_seed_bank()` (`L989-L1065`) to migrate legacy v1–v5 default seeds while preserving custom seeds & `[]`.<br>5. Add `KNIGHTCORE_DEFAULT_LOCATIONS` (16 pure iconic locations, Spec §3.4), `get_default_knightcore_locations()`, `normalize_locations()`, `apply_locations_action()`, `draw_random_location()`, `draw_distinct_locations()`.<br>6. Wire `theatrics_markdown`, `locations`, and per-channel `styles` overrides into `get_channel_preferences()`, `save_channel_preferences()`, `build_default_channel_manifest()`, `ChannelGCSStore` (`create_channel`, `read_or_init_channel_manifest`, `list_channel_assets`), and `ChannelDriveStore`.<br>7. Extend `format_ref2va_prompt()` (`L1745-L1974`) to accept `style_opening` (prepended immediately before `[Shot 1]` in `detailed_description`) and `person_retention_marker` (`fully_preserved` vs `partially_preserved` at `L1918`).<br>8. Extend `validate_episode_manifest()` (`L4154-L4176`, `L4232-L4238`) to preserve all Spec §4.4 upstream provenance telemetry keys on clips and `compiler_telemetry`. | `episode_compiler.py`, `gemini_compiler.py`, `films.py`, `films_colab.py`, `web_api.py`, `batch_queue.py`, `server/seed_starter_assets.py` |
| **`platodoom/episode_compiler.py`** | 1. **KEEP `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L94-L102`) UNTOUCHED.**<br>2. Update prompt builders (`_build_episode_compiler_prompt` `L1061`, `_build_reroll_compiler_prompt` `L1180`, `compile_single_custom_clip` `L3164`) to load channel theatrics via `load_channel_theatrics_markdown()` while preserving clean handoff.<br>3. Parameterize `_compile_via_warm_qwen()` (`L2248`) with optional `system_prompt`, `timeout_sec`, `probe_timeout_sec` for reuse by Stage 1/2 writers.<br>4. Integrate Order A upstream stages (Stage 0 -> Stage 1 -> Stage 2 -> Stage 3) into `compile_episode_prompts()` (`L2337`) and `compile_single_custom_clip()` (`L2968`), honoring `action_source`, `seed_id`, `location_source`, `location_id`, `style_id`, `render_profile` (explicit vs auto), `Set` reference bypass (`location_locked_by_set_ref`), explicit custom scenario / `verbatim` bypass (`compile_verbatim_episode` `L2058`), and atomic history update on success.<br>5. Thread `style_spec` (`style_opening`, `person_retention_marker`) through `_build_clip_ref2va_prompt()` (`L1673`) and `_validate_and_hydrate_compiled_clips()` (`L1812`) and record full provenance telemetry (`action_source`, `source_seed_id`, `location_source`, `source_location_id`, `location_locked_by_set_ref`, `style_id`, `camera_style_id`, `resolved_render_profile`, `writer_backend`, `action_writer_latency_ms`, `location_writer_latency_ms`). | `films.py` (`/compile`, `/clips/compile`, `/reroll-clip`), `gemini_compiler.py` (`compile_website_custom_scene_submission`), tests |
| **`platodoom/gemini_compiler.py`** | 1. Reuse `invoke_gemini_structured_json()` (`L223`) as the `gemini` backend for Stage 1 & Stage 2 writers.<br>2. Update `compile_website_custom_scene_submission()` (`L553-L743`) so explicit user custom scenario bypasses Stage 1/2 cleanly, while style/profile resolution respects `base_30step` vs `realism_30step` (preserving backward-compatible `realism_30step` behavior when locked/requested by website callers & tests `test_batch_storage_and_compiler.py:test_05` and `test_web_api.py:test_06`). | `web_api.py` (`submit_custom_scene`), `batch_orchestrator.py` (`sweep_pending_compile_jobs`) |
| **`platodoom/films_colab.py`** | 1. **BUG FIX at `L296`:** `realism_strength = float(resolved_profile.get("realism_lora_strength") or 0.75)` silently turns `0.0` (for `base_30step`) into `0.75`! Fix to check `is not None` and stamp `USE_REALISM_LORA` / `RENDER_PROFILE` (or `0.0`) cleanly for `base_30step`.<br>2. Verify `_align_manifest_for_target_profile()` (`L398-L438`) strips `r34l1sm` for `base_30step` (`use_realism_lora=False`) and does not corrupt `style_opening` before `[Shot 1]`.<br>3. Verify `build_configured_episode_notebook_dict()` (`L210`) supports `realism_30step`, `base_30step` (both backed by `MiniMax_H3_Episode_Engine.ipynb`), and `turbo_8step` (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`). | `films.py` (`/colab/launch`, `/batch/enqueue`, `/batch/launch`), `batch_orchestrator.py` |
| **`notebooks/MiniMax_H3_Episode_Engine.ipynb`** | 1. Cell 05 `build_realism_production_graph()` (`L129-L214`) & caller (`L263-L266`): accept `use_realism_lora: bool` (resolved from `episode.json["render_profile"]` — do NOT override `<= 0.0` back to `0.75` when `base_30step` or `use_realism_lora is False`).<br>2. When `base_30step` / `use_realism_lora == False`: omit node `"17"` (`LoraLoaderModelOnly`), wire `active_model_ref = ["1", 0]` directly from `UNETLoader` to `BasicGuider` & `BasicScheduler` (`res_multistep` / `beta`, `steps=30`), and strip `r34l1sm` (zero `ensure_realism_trigger_in_prompt`).<br>3. Keep Cell 03 Realism LoRA download conditional or non-blocking for `base_30step`; keep `realism_30step` execution path 100% intact. | Staged & executed by `films_colab.py` |
| **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** | 1. Cell 05 `build_episode_clip_graph()` (`L87-L180`): replace binary `if use_turbo ... else: Realism LoRA` with 3-way dispatch: `turbo_8step` (node `"5"` Turbo LoRA + node `"18"` SigmaShift, `euler`/`simple`, 8 steps, strip `r34l1sm`), `base_30step` (ZERO LoRA nodes, `active_model_ref = ["1", 0]`, `res_multistep`/`beta`, 30 steps, strip `r34l1sm`), `realism_30step` (node `"17"` Realism LoRA, `res_multistep`/`beta`, 30 steps, enforce `r34l1sm`).<br>2. **CRITICAL FIX at Cell 05 `L470-L479`:** remove `if job_source == "website": rp_id = "realism_30step"` clobbering `base_30step` (only reject/upgrade `turbo_8step` on website jobs if desired, preserving `base_30step`!), and do not override `realism_strength <= 0.0` back to `0.75` for `base_30step`. | Staged & executed by `films_colab.py` & `batch_orchestrator.py` |
| **`platodoom/films.py`** | 1. **BUG FIX at `L16350`:** `list_render_profiles(channel_kind=CHANNEL_KIND_REF2VA)` crashes if `list_render_profiles()` takes no args.<br>2. Add HTTP routes under `/api/channels/<cid>/`: `POST locations` (CRUD), `POST styles` (per-channel enable/disable toggles & custom styles), `GET styles` / include `locations`, `styles`, `theatrics_markdown` in `GET /api/channels/<cid>` (`L16284`).<br>3. Update `POST /api/channels/<cid>/settings` (`L16536`) to sync `theatrics_markdown`, `locations`, `styles`, `base_30step`, and `"gemini"` backend.<br>4. Pass Stage 0–2 options (`action_source`, `seed_id`, `location_source`, `location_id`, `style_id`, `render_profile`) in `POST /compile` (`L16860`) and `POST /clips/compile` (`L16609`).<br>5. Studio UI (`_render_studio_html`): add `base_30step` profile card (`L5902`, `KC_PROFILES` `L8113`), add `"gemini"` option to `#kcBackendSelect` (`L6293`), expose Theatrics (`theatrics.md`), Visual Styles (`styles/`), Golden Locations (`locations`), and Action/Location Writer source controls without breaking V8 JS syntax check (`test_batch_architecture_and_ui.py:test_08`). | Local Studio browser UI & HTTP API tests |
| **`platodoom/config.py`** | Update `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` (`L71-L90`) with defaults for `locations`, `styles`, `theatrics_markdown` (keeping `aesthetic_vibe` legacy compatible). | `channels.py`, `films.py`, `bundle.py` |
| **`platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json`** | 1. Replace `"channels/knightcore/aesthetics.md"` with `"channels/knightcore/theatrics.md"` in BOTH `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (`L28-L101`) AND `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` (`L16-L89`).<br>2. Add `"styles/photorealistic.md"`, `"styles/ps2.md"`, `"styles/claymation.md"`, and all new `platodoom/*.py` modules in **identical tuple order** across both files (enforced by `test_batch_architecture_and_ui.py:1363`).<br>3. Add `"styles/"` to `package.json` `"files"` array (`L15-L32`). | Node launcher (`bin/platodoom.mjs`), `bootstrap_directory_platodoom_runtime()`, `test_batch_architecture_and_ui.py:test_07`, `test_rsi_pipeline_and_cli.py` |
| **`platodoom/web_api.py`** | Preserve existing Custom Scene contract (`_normalize_scene_submission_payload` `L1471-L1578`) while optionally allowing valid production profile / style pass-through (`realism_30step` / `base_30step`, still rejecting/ignoring client-tampered `turbo_8step` as asserted by `test_web_api.py:775`). | `{Public TikTok-Style Website}` (`web/js/create-deck.js`), `test_web_api.py` |

---

## 5. Key Regression Risks & Invariants for Downstream Planners/Implementers

1. **Untouched `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`platodoom/episode_compiler.py:94-102`):** Must remain verbatim unchanged; Stage 1 and Stage 2 live strictly upstream and never merge into Stage 3's system prompt.
2. **Existing Website & Gemini Compiler Tests (`test_batch_storage_and_compiler.py:test_05`, `test_web_api.py:test_06`):** Both pass a single-schema mock `genai_client_fn` and submit `scenario=""` expecting `render_profile.profile_id == "realism_30step"`, `seed_bank` draw + automatic Subject 2 co-star fill. Ensure default behavior for website submissions or locked `realism_30step` + `seed_bank` compatibility does not break these existing test contracts!
3. **Node <-> Python `RUNTIME_BUNDLE_MANIFEST` Exact Tuple Equality (`test_batch_architecture_and_ui.py:test_07`):** Any file added/renamed (`theatrics.md`, `styles/*.md`, new Python modules) MUST be updated in exact matching order in both `platodoom/bundle.py` and `bin/platodoom.mjs` and must exist on disk.
4. **Notebook AST, Empty Outputs & Zero Secrets (`test_batch_storage_and_compiler.py:test_06`):** Every code cell in `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` must parse cleanly with `ast.parse`, keep `outputs: []`, contain zero hardcoded secrets, and retain all expected `@param` lines.
5. **Studio Embedded JS V8 Syntax Check (`test_batch_architecture_and_ui.py:test_08`):** `_render_studio_html()` uses Python `.format()` / double-brace escaping (`{{` / `}}`) — any Studio UI JS edits must preserve valid escaping and pass `node --check`.
