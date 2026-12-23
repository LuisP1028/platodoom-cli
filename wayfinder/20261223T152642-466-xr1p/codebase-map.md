# Codebase & Dataflow Map — Functional Specification 028

**Run ID:** `20261223T152642-466-xr1p`  
**Branch:** `agent/codebase-mapper-20261223T152642-466-xr1p`  
**Target Specification:** `functional_specification_028.md` (Official MiniMax-H3 Ref2VA Prompt Architecture, Style-Aware LLM Authoring, Reference Provenance, `Styles` Tab & Zero-Realism-LoRA Base Delivery in `platodoom films`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape, Entry Points & Runtime Configuration

### 1.1 Active Workspace Layout (In-Scope Surfaces)

```text
platodoom-cli/
├── bin/platodoom.mjs                         # Node CLI wrapper, hermetic .platodoom/runtime bootstrapper & RUNTIME_BUNDLE_MANIFEST copy
├── channels/
│   └── knightcore/aesthetics.md              # Built-in knightcore visual/motion/sound aesthetics markdown
├── notebooks/
│   ├── MiniMax_H3_Episode_Engine.ipynb       # {Direct Studio Notebook} (Production 30-Step Realism -> extend for Base Zero-LoRA 20/30-step)
│   ├── MiniMax_H3_Episode_Batch.ipynb        # {FIFO Batch Notebook} (Warm queue/episodes/ drainer -> extend for Base Zero-LoRA + lazy Realism LoRA)
│   └── MiniMax_H3_Prompt_Lab_Turbo8.ipynb    # {Direct Studio Notebook} (8-Step Turbo fast draft -> add refs/styles/ resolution + ref_image_size)
├── platodoom/
│   ├── cli.py                                # Main Python CLI dispatcher (`platodoom films` -> platodoom.films.run_films_cli)
│   ├── config.py                             # DEFAULT_USER_CONFIG_SCHEMA & ~/.platodoom/config.json atomic persistence
│   ├── bundle.py                             # Authoritative Python RUNTIME_BUNDLE_MANIFEST & digest verification
│   ├── gcs_storage.py                        # Pure-stdlib GCS JSON API v1 client (FilmsGCSStore), OCC CAS, custom metadata, web packaging
│   ├── channels.py                           # Render profile registry, Ref2VA formatter/validator, manifest validator, ChannelGCSStore
│   ├── episode_compiler.py                   # Single-stage Ref2VA prompt compiler (Episode/Montage, Custom Clip, Re-Roll, Verbatim)
│   ├── gemini_compiler.py                    # Direct Gemini API structured JSON client (`gemini` backend + website batch sweep)
│   ├── films.py                              # Local HTTP studio server (FilmsLocalServer), REST APIs, and embedded HTML/CSS/JS UI
│   ├── films_colab.py                        # Notebook @param stamping, manifest alignment, Drive sync, Colab autorun & batch launcher
│   ├── batch_queue.py                        # GCS sharded FIFO queue engine, bj_* covering metadata index, OCC claim/fencing
│   └── batch_orchestrator.py                 # Headless cron batch orchestrator calling _queue_requires_turbo_preload & stage_batch_colab_notebook
├── package.json                              # npm package manifest (`files` includes platodoom/, channels/, notebooks/MiniMax_H3_*.ipynb)
└── tests/
    ├── test_batch_architecture_and_ui.py     # Cold-boot <=500ms probe, batch staging, conditional launch, UI & RUNTIME_BUNDLE_MANIFEST parity
    ├── test_batch_storage_and_compiler.py    # GCS queue OCC, notebook Cell 1 live interop, Gemini REST wire test
    ├── test_colab_drive_notebook_sync.py     # Drive launcher sync & Episode Engine staging tests
    └── test_fs015_local_control_plane.py     # Control plane & RUNTIME_BUNDLE_MANIFEST parity checks
```

### 1.2 Explicitly Preserved / Out-of-Scope Subsystems (Verified)
- **`platodoom/person_ortho.py`** — Local Gemini frontal orthographic portrait synthesis (`build_person_ortho_prompts`, `audit_2d_single_person_orthographic`, `synthesize_frontal_person_ortho`). Verified callers: `platodoom/films.py:1040-1066` (`OrthoPreviewStagingStore.create_staged_preview`, `/api/ortho/preview`), `platodoom/web_api.py:815-857`, and error classification import in `platodoom/gemini_compiler.py:53` (`FatalGeminiAuthOrBillingError`, `_classify_gemini_fatal_error`). **MUST remain strictly photorealistic-only and untouched.**
- **Skipped out-of-scope modules:** `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/rsi/`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.

### 1.3 Active Entry Points & Measured Cold-Boot Baseline
1. **CLI Launch:** `bin/platodoom.mjs` verifies SHA-256 digest of `RUNTIME_BUNDLE_MANIFEST`, syncs `.platodoom/runtime/`, initializes `.platodoom/config.json` (if missing), and spawns `python3 -m platodoom.cli <argv>`.
2. **Films Studio Subcommand:** `platodoom/cli.py:734-737` and `platodoom/cli.py:833-836` lazy-import `platodoom.films.run_films_cli`.
3. **Localhost Studio Control Plane:** `platodoom/films.py:FilmsLocalServer` binds `127.0.0.1:<ephemeral>` (session cookie + `X-Platodoom-CSRF` + Host/Origin/Sec-Fetch-Site guards), serving the single-file SPA `_render_studio_html()` (`films.py:4256-14688`) and REST routes under `/api/*`.
4. **Empirical Cold-Boot Telemetry (Measured Live in Workspace):**
   - `import platodoom.cli`: **`69.1 ms`**
   - `import platodoom.films`: **`219.5 ms`** (`cli + films = 288.6 ms` vs. `<= 500 ms` budget)
   - `import platodoom.channels`: **`68.8 ms`**
   - `import platodoom.episode_compiler`: **`23.9 ms`**
   - Combined sequential import: **`381.3 ms`** (`<= 500 ms`; zero eager `selenium`, `PIL`, `numpy`, or `google.genai` imports).

---

## 2. End-to-End Runtime Dataflow & Storage

```text
[1. Reference Library Upload & Provenance]
  UI Upload Panel (#uploadCategoryGroup, #uploadAsIsToggle)
    --> POST /api/files/upload (films.py:16230)
    --> FilmsLocalServer._upload_reference_to_gcs (films.py:15255)
    --> FilmsGCSStore.put_file_streaming(..., custom_metadata={...}) (gcs_storage.py:2131)
    --> GCS: gs://<bucket>/refs/{people,scenes,assets/{props,weapons,vehicles},styles*,videos,voices}/<file>
    --> List: GET /api/files --> ChannelGCSStore.list_reference_files (channels.py:6908)
         --> Single FilmsGCSStore.list_objects("refs/") -> _item_from_gcs_ref_meta() parses `meta["metadata"]`
             (0 extra head_object roundtrips!)

[2. Channel Settings & Visual Style Persistence]
  UI Channel Settings (#chAestheticEditorDrawer / #newChannelModal)
    --> POST /api/channels/<cid>/settings (films.py:16640) | POST /api/channels (films.py:16358)
    --> save_channel_preferences() -> ~/.platodoom/config.json (`films.channels.<cid>`)
    --> ChannelGCSStore.write_channel_manifest() -> gs://<bucket>/channels/<cid>/channel.json
    --> Repo aesthetics fallback: channels/<cid>/aesthetics.md via load_channel_aesthetics_markdown()

[3. Ref2VA Prompt Compilation (1 LLM Call or 0-LLM Verbatim)]
  (a) Montage / Episode:  POST /api/channels/<cid>/compile       --> compile_episode_prompts()
  (b) Custom Clip Builder: POST /api/channels/<cid>/clips/compile --> compile_single_custom_clip()
  (c) Single-Clip Re-Roll: POST /api/channels/<cid>/reroll-clip   --> reroll_single_clip()
  (d) Verbatim Bypass:    level2_enabled=False / verbatim=True    --> compile_verbatim_episode() / verbatim branch
        |
        +--> 3 LLM Backends (exact schema parity, zero silent fallback):
        |      * agy-local   : _invoke_headless_agy() (--json-schema, timeout 95s/55s)
        |      * qwen3.8-27b : _compile_via_warm_qwen() (warm Colab only + lease)
        |      * gemini      : platodoom.gemini_compiler.invoke_gemini_structured_json() (<= 45s)
        |
        +--> _build_clip_ref2va_prompt() (episode_compiler.py:1697)
               --> format_ref2va_prompt() (channels.py:1745)   [CURRENTLY OVERWRITES subject_definitions & retention_analysis!]
               --> validate_ref2va_prompt() (channels.py:1977)
               --> validate_episode_manifest() (channels.py:3798)

[4. Publish, Preflight & Colab / Batch Staging]
  (a) Direct Studio Run:
        POST /api/channels/<cid>/colab/launch (films.py:17379)
          --> launch_episode_on_colab() -> stage_episode_colab_notebook() (films_colab.py:1228)
          --> _align_manifest_for_target_profile() -> publish_episode_manifest()
          --> validate_episode_manifest() + validate_episode_assets_on_gcs() (channels.py:7364)
          --> gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json
          --> build_configured_episode_notebook_dict() (films_colab.py:997) [0.0->0.75 TRAP AT L1083!]
          --> 0o600 local .ipynb + GCS backup + optional Drive shell sync
  (b) FIFO Batch Enqueue & Conditional Launch:
        POST /api/channels/<cid>/batch/enqueue (films.py:17447) | POST /api/batch/enqueue (films.py:17769)
          --> enqueue_studio_episode_job() (batch_queue.py:841)
          --> publish_episode_manifest() -> gs://<bucket>/queue/episodes/<batch_job_id>.json + bj_* metadata
        Launch: launch_conditional_batch_on_colab() (films_colab.py:3754) / batch_orchestrator.py
          --> inspect_queues_demand() (O(1) list_objects delimiter="/", 0 get_json) -> stage_batch_colab_notebook()

[5. Colab Execution & Web Delivery Packaging]
  (a) {Direct Studio Notebook}: notebooks/MiniMax_H3_Episode_Engine.ipynb
        Cell 1: GCS client + resolve_manifest_asset_gcs_path()
        Cell 3: Downloads base weights + UNCONDITIONALLY downloads Realism LoRA [BUG: before Cell 5 manifest load!]
        Cell 5: discover_episode_on_gcs() -> build_realism_production_graph() [ALWAYS wires Node 17 LoRA + r34l1sm + 0.0->0.75 trap!]
        Cell 6: FFmpeg stitch + CRT watermark + package_and_publish_web_delivery() -> feeds/catalog.json (OCC CAS)
  (b) {FIFO Batch Notebook}: notebooks/MiniMax_H3_Episode_Batch.ipynb
        Cell 1: GCS client + resolve_manifest_asset_gcs_path() + QUEUED_PROFILES_AT_BOOT = scan_queued_profiles()
        Cell 3: Downloads base weights + UNCONDITIONALLY downloads Realism LoRA + conditional Turbo LoRA
        Cell 5: claim_next_fifo_job() -> build_episode_clip_graph() [2-way turbo vs realism only + 0.0->0.75 trap!]
                -> per-clip GCS checkpoints -> stitch -> web packaging -> runtime.unassign()
  (c) {Direct Studio Notebook} (Turbo Fast Draft): notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb
        Cell 1: resolve_manifest_asset_gcs_path() [missing refs/styles/ branch!]
        Cell 5: 8-step Turbo LoRA (shift 6.0/3.0, strips r34l1sm, hardcoded ref_image_size="match")
```

### 2.1 Storage Schema & Persistence Locations

| Store / Path | Owner Module | Current Schema / Keys | FS-028 Extensions Needed |
|---|---|---|---|
| `gs://<bucket>/refs/people/<file>` | `films.py` + `channels.py` | Custom metadata: `category`, `width`, `height` | Add `provenance` (`raw_photo` \| `stylized`), `style_label` (optional string) on as-is uploads |
| `gs://<bucket>/refs/assets/{props,weapons,vehicles}/<file>` | `films.py` + `channels.py` | Custom metadata: `category`, `asset_subfolder`, `width`, `height` | Add `provenance` (`raw_photo` \| `stylized`), `style_label` |
| `gs://<bucket>/refs/styles/<file>` | **Missing** (allowed by `gcs_storage.py` `refs/` prefix!) | Not yet wired in `films.py`, `channels.py`, or notebooks | New first-class `styles` category (`kind="style"`, image magic-byte validation, `<= 25 MiB`) |
| `~/.platodoom/config.json` (`films.channels.<cid>`) | `config.py`, `channels.py`, `bin/platodoom.mjs` | `render_profile`, `aesthetic_vibe`, `aspect_ratio`, `dialogue_mode`, `music_mode`, `episode_mode`, `seed_bank`, etc. | Persist optional channel default visual style (`visual_style_preset`, `visual_style_prompt` / `default_visual_style`) & base `steps` (`20` \| `30`) |
| `gs://<bucket>/channels/<cid>/channel.json` | `channels.py:ChannelGCSStore` | `sticky_render_profile`, `style_bible`, `aesthetics_markdown`, `camera_styles`, `seed_bank`, etc. | Persist optional channel default visual style (`default_visual_style` / `visual_style`) |
| `gs://<bucket>/channels/<cid>/episodes/<ep_id>/episode.json` | `channels.py:validate_episode_manifest` | `render_profile`, `video_spec`, `assets.{subjects,items,sets,voices,music}`, `clips[].{prompt,references,voice_references,num_frames,seed}` | Add whole-episode `visual_style` (preset/text/is_stylized), `ref_image_size` (`match` \| `max`), `render_profile.{steps,shift_video,shift_audio,use_realism_lora}`, `assets.styles`, per-ref `provenance` / `style_label` / `kind="style"` |
| `gs://<bucket>/queue/episodes/<batch_job_id>.json` + GCS custom metadata `bj_*` | `batch_queue.py` | `render_profile_id` projected to `bj_profile` covering metadata | Distinct Base Zero-LoRA `profile_id` (e.g., `base_30step` / `base_20step` or `stylized_base`) projected to `bj_profile` so `inspect_queues_demand` and `scan_queued_profiles` compute `needs_realism_lora` in `O(1)` with `0` `get_json` reads |

---

## 3. Existing Modules & Functions to Reuse

Downstream stages MUST reuse and extend these existing components rather than writing parallel shadow implementations:

### 3.1 `platodoom/gcs_storage.py` (Already Ready — Minimal/Zero Edits Needed)
- `CANONICAL_GCS_PREFIXES` (`L47-54`): Already contains `"refs/"`, so `refs/styles/<filename>` passes `validate_gcs_object_path()` (`L198-235`) out of the box.
- `FilmsGCSStore.put_file_streaming(object_path, source_path, *, content_type="", conflict_policy="unique_suffix", if_generation_match=None, custom_metadata=None)` (`L2131-2164`) and `put_bytes(..., custom_metadata=None)` (`L2102-2129`): Already write custom object metadata atomically to GCS on both multipart (`<= 5 MiB`) and resumable (`> 5 MiB`) uploads.
- `FilmsGCSStore._format_object_meta(raw, ...)` (`L904-953`): Already parses `raw.get("metadata")` into `item["metadata"]` (a `Dict[str, str]`) on every item returned by `list_objects()` (`L1372-1415`) and `head_object()` (`L1361-1370`). **Zero extra `head_object` calls are required to read reference provenance on listing.**

### 3.2 `platodoom/channels.py`
- `RENDER_PROFILE_REGISTRY` (`L139-180`), `_RENDER_PROFILE_ALIASES` (`L182-201`), `_WORKFLOW_MODE_TO_PROFILE_ID` (`L203-210`), `list_render_profiles()` (`L2391-2396`), `resolve_render_profile(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, strict=True, channel_kind=None)` (`L2459-2580`): Single source of truth for Ref2VA render profiles. Extend to register Base Zero-LoRA production profile(s), `steps` (`20` | `30`), and canonical `shift_video=12.0` / `shift_audio=3.0`.
- `load_channel_aesthetics_markdown(channel_id, *, channel_manifest=None, repo_dir=None) -> str` (`L274-313`) and `KNIGHTCORE_DEFAULT_CAMERA_STYLES` (`L240-271`): Reuse and extend with selective visual-line filtering (preserving Motion & Physics + Sound DNA when stylized) and medium-neutral camera phrasing helpers.
- `is_ref2va_prompt(prompt) -> bool` (`L1655-1663`) & `parse_ref2va_sections(prompt) -> Dict[str, str]` (`L1666-1742`): Canonical 6-header parser enforcing exact lowercase order (`REF2VA_SECTION_HEADERS`, `L121-128`). Reuse directly.
- `format_ref2va_prompt(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A") -> str` (`L1745-1974`): Refactor in place from rigid stub generator into the thin structural 6-section assembler accepting LLM-authored `subject_definitions`, `retention_analysis`, and `style_opening` (with truthful provenance/role-aware fallback for Verbatim mode).
- `validate_ref2va_prompt(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only") -> Dict[str, str]` (`L1977-2159`): Extend in place for official visual retention markers + `- <explanation>` clause, zero `(Sx)` speaker IDs globally in `retention_analysis:`, no `fully_preserved` on unstylized raw photos under stylized mode, mandatory `attribute_transfer` for `kind == "style"`, and pre-`[Shot 1]` style opening check.
- `validate_clip_reference_caps(visual_references, voice_references=())` (`L770-872`): Already enforces `1..9` visuals, `0..3` voices (`<= 15.0s`), `<= 12` combined total -> HTTP `400`. Reuse directly (Style References included in `visual_references`).
- `resolve_aspect_ratio_dimensions(raw_aspect_ratio, *, render_profile=None, strict=True)` (`L636-696`): Reuse to supply truthful `9:16`/`16:9` dimensions to all 3 LLM prompt builders.
- `get_channel_preferences()` (`L2615-2817`), `save_channel_preferences()` (`L2820-3052`), `build_default_channel_manifest()` (`L3094-3296`), `validate_episode_manifest()` (`L3798-4299`), and `ChannelGCSStore` (`L6352-7962`: `_item_from_gcs_ref_meta`, `list_reference_files`, `validate_episode_assets_on_gcs`, `list_channel_assets`, `create_channel`, `list_channels`, `read_or_init_channel_manifest`, `publish_episode_manifest`).

### 3.3 `platodoom/episode_compiler.py` & `platodoom/gemini_compiler.py`
- `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L95-103`) & `_CLIP_ITEM_SCHEMA` / `EPISODE_COMPILE_JSON_SCHEMA` / `CLIP_REROLL_JSON_SCHEMA` / `SINGLE_CLIP_COMPILE_JSON_SCHEMA` (`L107-147`): Single system prompt & JSON schema family shared by all 3 backends (`agy-local`, warm `qwen3.8-27b`, `gemini`).
- `_build_episode_compiler_prompt()` (`L1044-1149`), `_build_reroll_compiler_prompt()` (`L1152-1244`), `compile_single_custom_clip()` (`L2968-3301`), `compile_verbatim_episode()` (`L2055-2214`), `compile_episode_prompts()` (`L2337-2573`), `reroll_single_clip()` (`L2576-2836`), `_build_clip_ref2va_prompt()` (`L1697-1823`).
- `platodoom/gemini_compiler.py:invoke_gemini_structured_json()` (`L213-360`) and `_sanitize_schema_for_legacy_genai()` (`L137-149`): Reuse for the `gemini` compiler backend; keep new `_CLIP_ITEM_SCHEMA` properties clean OpenAPI-subset JSON Schema (strings/arrays/objects without unsupported JSON Schema keywords) so Gemini SDK + REST fallback parse reliably.
- `platodoom/gemini_compiler.py:compile_website_custom_scene_submission()` (`L557-745`): Calls `compile_single_custom_clip(..., render_profile="realism_30step", compiler_backend="gemini")` — MUST keep functioning identically for photorealistic website submissions.

### 3.4 `platodoom/films.py`
- `inspect_image_payload(data, filename)` (`L800-926`): Pure-stdlib PNG/JPEG/WebP magic-byte & dimension validator. Reuse for `styles` uploads (`refs/styles/`).
- `FilmsLocalServer._upload_reference_to_gcs()` (`L15255-15472`), `_get_gcs_thumbnail()` (`L15474-15517`), `_stream_gcs_media_to_handler()` (`L15519-15575`), `_move_gcs_reference()` (`L15577-15605`), `_delete_gcs_reference()` (`L15607-15614`): Thumbnail/media/delete endpoints already work for ANY valid `refs/*` GCS path via `decode_object_id()`; only category whitelists and upload custom metadata need extension.
- `_render_studio_html()` (`L4256-14688`): Extend existing Reference Library tabs, Upload Panel, Channel Settings drawer, New Channel modal, Profile Grid, Custom Clip Builder (`#kcCustomClipComposer`), Montage Composer (`#kcMontageComposerWrap`), and Draft Clip Cards (`renderKcDraft`).

### 3.5 `platodoom/films_colab.py`, `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py`
- `build_configured_episode_notebook_dict()` (`films_colab.py:997-1138`), `_align_manifest_for_target_profile()` (`L1185-1226`), `stage_episode_colab_notebook()` (`L1228-1471`), `build_configured_batch_notebook_dict()` (`L2815-2960`), `stage_batch_colab_notebook()` (`L3025-3200`), `_queue_requires_turbo_preload()` (`L3746-3751`), `launch_conditional_batch_on_colab()` (`L3754-4081`).
- `batch_queue.py`: `build_job_custom_metadata()` (`L420-446`), `_summarize_single_queue_demand()` (`L503-568`), `inspect_queues_demand()` (`L571-600`), `enqueue_studio_episode_job()` (`L841-927`).
- `batch_orchestrator.py`: Calls `_queue_requires_turbo_preload` (`L554, 621, 686`) and `stage_batch_colab_notebook` (`L687`).

---

## 4. Required Code Edits, Additions & Full Caller Matrix

### 4.1 Live Defects & Required Edits by File

#### A. `platodoom/channels.py`
1. **Visual Style Presets & Resolution Helpers (New shared domain primitives in `channels.py` or a pure-stdlib helper module synced to `RUNTIME_BUNDLE_MANIFEST`):**
   - Define built-in starter presets: `photorealistic` (`Photorealistic (Default)`), `low_poly_ps2` (`Low-Poly PS2 3D CG`), `claymation` (`Claymation Stop-Motion`), plus `custom` freeform plain-English style resolution.
   - Define helper to resolve effective episode visual style (channel default -> per-episode override -> attached `style` reference auto-triggers stylized mode when text style is blank).
   - Define selective `aesthetics.md` conditioning helper (`load_channel_aesthetics_markdown` + stylized filter) that withholds live-action `- **Look & Lighting:**` while preserving `- **Motion & Physics:**` and `- **Sound:**` whenever a non-photorealistic style is active; photorealistic runs keep full `aesthetics.md` untouched.
   - Define medium-neutral camera intent helper translating live-action `"Handheld ..."` strings in `KNIGHTCORE_DEFAULT_CAMERA_STYLES` (`L240-271`) into spatial framing/movement intent when stylized.
2. **Render Profile Registry & `20`/`30` Step Selection (`L139-210`, `L2391-2580`):**
   - Add Base Zero-LoRA production profile(s) to `RENDER_PROFILE_REGISTRY` (e.g., `base_30step` / `base_20step` or `stylized_base` with `use_realism_lora: False`, `realism_lora_strength: 0.0`, `realism_trigger_token: ""`, `lora_repo: ""`, `lora_filename: ""`, `steps: 30` / `20`, `sampler: "res_multistep"`, `scheduler: "beta"`, `shift_video: 12.0`, `shift_audio: 3.0`, `backing_notebook: "notebooks/MiniMax_H3_Episode_Engine.ipynb"`, `notebook_name: "MiniMax_H3_Episode_Engine.ipynb"`).
   - Update `resolve_render_profile()` (`L2459-2580`) to accept optional `steps: Optional[int] = None` with strict bounded validation (`INVALID_RENDER_PROFILE` HTTP `400` on invalid/non-positive steps, supporting `20` and `30` on Base Zero-LoRA), preserve `shift_video=12.0` / `shift_audio=3.0`, and never silently override `use_realism_lora=False`.
   - Fix `list_render_profiles()` (`L2391-2396`) to accept optional `channel_kind` (fixing pre-existing latent `TypeError` call at `platodoom/films.py:16454`) and include Base Zero-LoRA profile metadata without breaking existing `realism_30step` / `turbo_8step` callers.
   - Also align `VALID_COMPILER_BACKENDS` (`L135`) with `episode_compiler.COMPILER_BACKENDS` (`("agy-local", "qwen3.8-27b", "gemini")`).
3. **Thin Structural 6-Section Assembler (`format_ref2va_prompt`, `L1745-1974`):**
   - Accept optional LLM-authored `subject_definitions` (list/dict/str), `retention_analysis` (list/dict/str), `style_opening` (str), and `visual_style` context.
   - Fix `_norm_kind()` (`L1777-1787`) so `kind == "style"` / `category == "styles"` / `refs/styles/` resolves to `"style"` instead of falling back to `"set"`.
   - Stop overwriting LLM-authored `subject_definitions:` and `retention_analysis:` with hardcoded generic stubs (`L1905-1916`); preserve LLM semantic lines while normalizing `<Subject 1..K>`, `<Picture 1..K>`, `<Audio 1..M>`, and slot bijection.
   - For Verbatim mode (when LLM did not author `subject_definitions:` / `retention_analysis:` / `style_opening`), synthesize truthful role- and provenance-aware `subject_definitions:` and `retention_analysis:` lines WITH mandatory `- <explanation>` clauses (e.g., raw photo + stylized -> identity-only scoping + `partially_preserved - ...`; already-stylized matching target style -> `fully_preserved - ...`; style ref -> visual-treatment-only scoping + `attribute_transfer - ...`; photorealistic person/prop -> `fully_preserved - ...`).
   - Place `style_opening` cleanly on its **own dedicated line immediately above `[Shot 1]`** inside `detailed_description:` (`f"{style_opening}\n{desc_body}"`), ensuring `[Shot 1]` is never prepended ahead of `style_opening` (fixing `L1855-1856`).
   - Enforce `r34l1sm` on `summary:` strictly and exclusively when `use_realism_lora == True`; strip `r34l1sm` everywhere when `use_realism_lora == False`.
4. **Technical Contract Validator (`validate_ref2va_prompt`, `L1977-2159`):**
   - Accept optional `visual_style` / `is_stylized` context.
   - Forbid `(S1..S9)` speaker IDs anywhere in `retention_analysis:` unconditionally (currently only checked inside `if voice_count > 0:` at `L2086`).
   - Validate every visual slot `1..K` appears in `retention_analysis:` with one of the 4 official markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) AND a non-empty `- <explanation>` clause (no bare marker stubs).
   - Enforce: if a visual slot has `kind == "style"`, its marker MUST be `attribute_transfer`; if a non-photorealistic style is active and a visual slot is an unstylized raw photo (`provenance != "stylized"`), its marker MUST NOT be `fully_preserved`.
   - Verify `detailed_description:` contains a non-empty pre-`[Shot 1]` style opening line above `[Shot 1]` (never `[Shot 1]` on line 1 with zero style opening on new compiled prompts, while staying backwards-compatible with legacy published `episode.json` manifests!).
   - Zero brittle creative-prose regex keyword blacklists (per FS-028 §1.3 & §3.2).
5. **Episode Manifest Validation (`validate_episode_manifest`, `L3798-4299`):**
   - **Fix `kind` fallback bug (`L4079-4100`):** Add explicit `elif raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint:` branch setting `kind = "style"`, `category = "styles"`, `default_gcs_prefix = "refs/styles"`, `style_id = f"style_{style_ord}"`.
   - Preserve per-reference `provenance` (`"raw_photo"` | `"stylized"`), `style_label` (optional str), and `already_stylized` (bool) on `norm_refs`.
   - Pass `steps` into `resolve_render_profile(...)` (`L3874-3884`) and preserve `steps`, `shift_video`, `shift_audio` in `out_ep["render_profile"]` (`L4271-4287`).
   - Add `assets_out["styles"]` (`L4170-4176`), whole-episode `visual_style` metadata, and `ref_image_size` (`"match"` default; `"max"` allowed only when explicitly requested and all char/prop refs are already stylized).
   - Preserve backwards compatibility for legacy `episode.json` manifests lacking `visual_style`, `provenance`, `styles`, `steps`, or `ref_image_size`.
6. **Channel Preferences, Manifests & GCS Store (`L2615-3296`, `L6480-7962`):**
   - `get_channel_preferences`, `save_channel_preferences`, `build_default_channel_manifest`, `ChannelGCSStore.create_channel`, `list_channels`, `read_or_init_channel_manifest`: persist channel default visual style (`visual_style_preset`, `visual_style_prompt` / `default_visual_style`), defaulting `knightcore` to photorealistic.
   - `ChannelGCSStore._item_from_gcs_ref_meta()` (`L6824-6906`): add `category == "styles"` (`kind = "style"`), and project `provenance` (`custom_md.get("provenance") or "raw_photo"`), `already_stylized` (`provenance == "stylized"`), and `style_label` (`custom_md.get("style_label") or ""`) directly from `meta["metadata"]`.
   - `ChannelGCSStore.list_reference_files()` (`L6908-6974`): include `"styles"` in `cat_filter` whitelist and `categories` dict (`refs/styles/`).
   - `ChannelGCSStore.validate_episode_assets_on_gcs()` (`L7364-7452`): verify `assets.get("styles")` and add `elif rk == "style": def_pref = "refs/styles"` in the per-clip reference loop (`L7395-7407`) so `style` refs do not fall through to `channels/{cid}/sets`!
   - `ChannelGCSStore.list_channel_assets()` (`L7780-7950`): include `"styles": list((refs.get("categories") or {}).get("styles") or [])` in returned payload.

#### B. `platodoom/episode_compiler.py` (and `platodoom/gemini_compiler.py` parity)
1. **Official 6-Section System Prompt (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `L95-103`):**
   - Rewrite to teach MiniMax-H3's official full-reference 6-section specification verbatim: `<Subject 1..K>` role/provenance scoping (raw photo identity-only vs. already-stylized vs. Style Reference `<Subject S>` visual treatment only), all 4 official visual retention markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) + audio `reference` marker with mandatory `- <explanation>` clauses and zero `(Sx)` speaker IDs, positive-only conditioning (zero negative/prohibitive wording because `CFG = 1.0`), dedicated 1–2 sentence `style_opening` above `[Shot 1]`, chronological medium-native `[Shot 1]` prose, soundscape separation, and non-diegetic music rules.
2. **Structured JSON Output Schema (`_CLIP_ITEM_SCHEMA`, `L107-123`):**
   - Extend `_CLIP_ITEM_SCHEMA` (shared by `EPISODE_COMPILE_JSON_SCHEMA`, `CLIP_REROLL_JSON_SCHEMA`, `SINGLE_CLIP_COMPILE_JSON_SCHEMA`) to author all semantic sections in **1 single LLM call**:
     - `subject_definitions` (array of strings or structured slot entries)
     - `summary` (string)
     - `retention_analysis` (array of strings or structured slot entries)
     - `style_opening` (string — 1–2 positive English sentences sitting immediately above `[Shot 1]`)
     - `detailed_description` (string — chronological `[Shot 1] ...`)
     - `overall_soundscape` (string)
     - optional `non_diegetic_music` (string)
   - Keep schema clean OpenAPI-subset JSON Schema compatible with `agy --json-schema`, `qwen3.8-27b`, and `platodoom/gemini_compiler.py:invoke_gemini_structured_json`.
3. **Contradiction-Free Prompt Builders (All 3 Entrypoints):**
   - **`_build_episode_compiler_prompt` (`L1044-1149`):**
     - **Fix live `768x1344 16:9` defect at `L1094`:** Use resolved `aspect_ratio` (`"9:16"` or `"16:9"`) and exact dimensions from `resolve_aspect_ratio_dimensions()`.
     - Inject active visual style context; apply selective `aesthetics.md` conditioning (withhold live-action Look & Lighting when stylized); translate camera style presets to medium-neutral framing when stylized.
     - Update `_format_ref_slot_for_llm()` (`L956-963`) to declare role (`person`, `prop`/`weapon`/`vehicle`, `set`, `style`) AND provenance (`raw real-life photograph -> identity anchors only, partially_preserved restyle` vs `already stylized matching target style -> fully_preserved` vs `Style Reference -> visual rendering treatment only via attribute_transfer, exclude cast/layout`).
   - **`_build_reroll_compiler_prompt` (`L1152-1244`):**
     - Add truthful aspect ratio & dimensions from `draft["video_spec"]` / `draft["aspect_ratio"]`.
     - Inherit active episode `visual_style` from `draft`, apply selective `aesthetics.md` + medium-neutral camera translation, and include per-slot role & provenance context so re-rolling a stylized clip never reverts to live-action.
   - **`compile_single_custom_clip` (`L2968-3301`):**
     - Update `_normalize_single_clip_visual_references()` (`L2860-2924`) to add explicit `style` (`category="styles"`, `refs/styles/`) branch and preserve `provenance` / `already_stylized` / `style_label` on every slot!
     - **Fix Verbatim leading `[Shot 1]` collision (`L3125-3136`):** Do NOT prepend `[Shot 1]` ahead of the active `style_opening`; pass `style_opening` separately to `format_ref2va_prompt` so `style_opening` always lands on its own line immediately above `[Shot 1]`.
     - Add truthful `aspect_ratio` + dimensions, active `visual_style`, selective `aesthetics.md`, medium-neutral default camera phrasing (replace hardcoded `"Candid handheld view..."` at `L3190` when stylized), and per-slot provenance in LLM `user_prompt` (`L3179-3217`).
     - Support auto-switching to Base Zero-LoRA when a non-photorealistic style or Style Reference image is active (unless explicit `turbo_8step` draft selected), and pass `steps` (`20` | `30`) into `resolve_render_profile()`.
   - **`compile_verbatim_episode` (`L2055-2214`):**
     - Support `styles` visual references (`refs/styles/`), provenance preservation, whole-episode `visual_style`, `steps`, medium-neutral fallback text (instead of hardcoded `"candid handheld physical scene"` when stylized), and `style_opening` above `[Shot 1]`.
   - **Reference Normalization & Slot Compaction (`_normalize_*_inputs`, `_preassign_clip_references`, `_assign_clip_references`, `_remap_episode_slots_to_clip_slots`, `_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`):**
     - Add `_normalize_style_inputs()` and include `styles` in slot order (`person` -> `weapon`/`prop`/`vehicle` -> `set` -> `style`), preserving `1..9` visual / `<= 12` combined cap enforcement via `validate_clip_reference_caps`.
     - Preserve `provenance` / `style_label` across normalization, pre-assignment, hydration, and re-roll.
     - Forward LLM-authored `subject_definitions`, `retention_analysis`, `style_opening`, and `visual_style` from `rc` through `_build_clip_ref2va_prompt()` (`L1697-1823`) into `format_ref2va_prompt()` and `validate_ref2va_prompt()`.

#### C. `platodoom/films.py` (Backend API + Embedded Studio UI)
1. **Category Constants & GCS Reference Endpoints:**
   - Update `VALID_REF_CATEGORIES = ("people", "scenes", "assets", "styles")` (`L46`) and `VALID_STUDIO_CATEGORIES = ("people", "scenes", "assets", "styles", "videos", "voices")` (`L49`).
   - Update `FilmsLocalServer._upload_reference_to_gcs()` (`L15255-15472`):
     - Allow `cat == "styles"` -> `refs/styles/{clean_name}` (`kind = "style"`, image validation, `<= 25 MiB`, ortho bypassed).
     - Accept optional `provenance` / `already_stylized` and `style_label` parameters; when uploading directly as-is to `people` or `assets`, store `custom_md["provenance"] = "stylized"` (or `"raw_photo"`) and `custom_md["style_label"]` on the GCS object and return them on `item`.
     - Keep `people` ortho flow (`/api/ortho/preview`, `/api/ortho/approve`, `/api/ortho/cancel`) strictly photorealistic-only and untouched.
   - Update `POST /api/files/upload` (`L16230-16306`) to parse `provenance`/`already_stylized` and `style_label` from multipart form fields or `X-Platodoom-*` headers.
   - Update `_move_gcs_reference()` (`L15577-15605`) to allow `"styles"`.
   - Update `GET /api/channels/<cid>` offline fallback (`L16454`): fix `list_render_profiles` call and include `"styles": []`.
   - Update `POST /api/channels/<cid>/settings` (`L16640-16714`), `POST /api/channels/<cid>/clips/compile` (`L16716-16756`), `POST /api/channels/<cid>/compile` (`L16991-17076`), `POST /api/channels/<cid>/reroll-clip` (`L17078-17145`), `POST /api/channels/<cid>/colab/launch` (`L17379-17420`), `POST /api/channels/<cid>/batch/enqueue` (`L17447-17508`), and `POST /api/batch/enqueue` (`L17769-17794`) to pass through `visual_style`, `styles`, `steps`, `ref_image_size`, and full dict `render_profile` (not just string `profile_id`).
2. **Embedded Studio UI (`_render_studio_html`, `L4256-14688`):**
   - **Reference Library (`L5708-5820`, `L6791-6810`, `L7150-7405`, `L7760-7815`):**
     - Add **`Styles`** button in `#uploadCategoryGroup` (`data-cat="styles"`) and **`Styles`** tab in `#libraryTabs` (`data-tab="styles"`, `#count-styles`).
     - Update JS `CATEGORIES`, `IMAGE_CATEGORIES`, `state.library`, `state.counts`, `moveTargets`, `setActiveCategory`.
     - Add **"Already stylized"** checkbox + optional **Style label** input for as-is uploads (`people` when `uploadAsIsToggle` checked, and `assets`), sending provenance headers on `POST /api/files/upload`, and displaying a subtle provenance badge on library cards.
   - **Channel Settings & New Channel Modal (`L5885-5924`, `L6658-6730`, `L11548-11705`):**
     - Add optional Default Visual Style selector (starter presets + freeform text input; explicitly no custom preset-saving CRUD).
   - **Ref2VA Episode Studio (Whole-Episode Visual Style, Auto-Base Routing & `20`/`30` Steps, `L5925-6350`, `L8153-9160`, `L10635-11980`):**
     - Add whole-episode Visual Style control bar (shared by **Seed Bank Montage** and **`{Custom Clip Builder}`**): starter dropdown (`Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + freeform plain-English style box.
     - Add Base Zero-LoRA production entry in `KC_PROFILES` + auto-switch logic: whenever a non-photorealistic style is active OR a Style Reference `<Picture S>` is attached, auto-switch production rendering to **Base Model (Zero Realism LoRA)** with a clear visible badge (`Base Model · Zero Realism LoRA · Stylized`) and a direct **`20` steps vs. `30` steps** selector (default `30`).
     - When `turbo_8step` + non-photorealistic style are combined, display a non-blocking advisory noting 8-step Turbo softens fine stylized edges/textures compared to 20–30 step Base rendering.
     - Add **`Styles`** picker tab in `#ccRefPickerTabs` (`data-cctab="styles"`) and Style Reference picker in the Montage rail, counting toward the `1..9` visual / `<= 12` combined cap.
     - On attached person/prop chips inside stylized clips, show and allow 1-click flipping of per-clip provenance (`Raw photo → restyle` vs `Already in target style → keep as-is`), defaulting to `Raw photo → restyle` if the saved `style_label` doesn't match the active episode style.
     - Flag stale compiled clips (or confirm) if the operator changes the episode visual style after drafting clips in `{Custom Clip Builder}` / Montage.
     - Update `syncDraftPromptsForProfile`, `checkRef2vaTechnicalGuards` (`L10635-10710`), `recompactClipReferencesAndPrompt` (`L10775-10900`), `syncKcDraftAssetsAndMusic` (`L8875-8930`), `compileKcEpisode`, `compileAndAddCustomClip`, `rerollKcClip`, `launchKcColabRun`, and `enqueueKcEpisodeToBatch` so Base Zero-LoRA strips `r34l1sm` (never re-injects it), `style` refs are preserved in `assets.styles` and `references`, and JS prompt recompaction never clobbers LLM `subject_definitions` / `retention_analysis` with bare `fully_preserved.` stubs.

#### D. `platodoom/films_colab.py`, `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py`
1. **`platodoom/films_colab.py`:**
   - **Fix `0.0 -> 0.75` falsy trap at `L1083`:** Replace `float(resolved_profile.get("realism_lora_strength") or 0.75)` with explicit `use_realism_lora = bool(resolved_profile.get("use_realism_lora", True))` and `0.0` when False (else `float(val) if val is not None else 0.75`).
   - Stamp `USE_REALISM_LORA` (`"True"` | `"False"`), `PRODUCTION_STEPS` / `STEPS` (`20` | `30` | `8`), and exact `REALISM_LORA_STRENGTH` (`0` when Base Zero-LoRA) into `MiniMax_H3_Episode_Engine.ipynb` in `build_configured_episode_notebook_dict()` (`L997-1138`).
   - Pass `steps` into every `resolve_render_profile(...)` call (`L1033`, `L1268`, `L1294`, `L1340`).
   - Update `_align_manifest_for_target_profile()` (`L1185-1226`) to preserve `steps`, `shift_video`, `shift_audio`, and strip `r34l1sm` whenever `use_realism_lora == False`.
   - Optionally expose `_queue_requires_realism_preload(queue_kind, queue_demand_info)` alongside `_queue_requires_turbo_preload` (`L3746-3751`) and stamp `PRELOAD_REALISM_LORA` in `build_configured_batch_notebook_dict()` / `stage_batch_colab_notebook()` (if added as a batch `@param`, update `test_batch_storage_and_compiler.py` & `batch_orchestrator.py` too — OR derive `NEED_REALISM_AT_BOOT` strictly from `QUEUED_PROFILES_AT_BOOT` already scanned in Cell 1 of `MiniMax_H3_Episode_Batch.ipynb`, which keeps all existing `@param` contracts 100% backwards-compatible!).
2. **`platodoom/batch_queue.py`:**
   - Add `needs_realism_lora` boolean to `_summarize_single_queue_demand()` (`L503-568`) and `list_batch_queue_jobs()` empty-kind fallback (`L800-805`) computed directly from `bj_profile` covering metadata (`0` `get_json` reads).
   - Ensure `enqueue_studio_episode_job()` (`L841-927`) writes the exact Base Zero-LoRA `profile_id` into `render_profile_id` / `bj_profile`.

#### E. Colab Notebooks (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`)
1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`):**
   - **Cell 1 (`L461-488`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` before the `channels/{channel_id}/sets/{fname}` fallback.
   - **Cell 3 (`L63-69`) + Cell 5 (`L12-16`, `L243`):** Discover `episode.json` (or inspect stamped `USE_REALISM_LORA` `@param` AND discovered `episode.json` manifest `render_profile.use_realism_lora`) **before** deciding whether to download `REALISM_LORA_REPO` (`h3-realism-people-t2v-i2v-r2v.safetensors`) so stylized Base Zero-LoRA episodes download **`0` Realism LoRA bytes**.
   - **Cell 5 (`L12-16`):** Add `USE_REALISM_LORA = True  #@param {type:"boolean"}` alongside `EPISODE_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`.
   - **Cell 5 (`L129-213`, `build_realism_production_graph`):**
     - Accept `use_realism_lora: bool`, `ref_image_size: str = "match"`, `shift_video: float = 12.0`, `shift_audio: float = 3.0`.
     - When `use_realism_lora == False`: **OMIT node `"17"` (`LoraLoaderModelOnly`) completely**, route `active_model_ref` from base `["1", 0]` (with canonical `shift_video = 12.0, shift_audio = 3.0` via `MiniMaxH3SigmaShift` or native base shift), **strip** any stray `r34l1sm` (never call `ensure_realism_trigger_in_prompt`), use `sampler="res_multistep"`, `scheduler="beta"`, `CFG=1.0` (`BasicGuider`), exact `steps` (`20` or `30`), and truthful `ref_image_size`.
     - When `use_realism_lora == True`: preserve exact existing Realism LoRA node `"17"` + `ensure_realism_trigger_in_prompt` behavior.
   - **Cell 5 (`L263-267`, `L359`):** Remove the `0.0 -> 0.75` coercion trap (`if eff_realism_strength <= 0.0: eff_realism_strength = float(REALISM_LORA_STRENGTH)`). Derive `use_realism_lora` truthfully from manifest `rp.get("use_realism_lora")` (defaulting to `USE_REALISM_LORA` for legacy manifests) and honor manifest `rp.get("steps")` (`20` or `30`)!
   - Keep all notebook cell `outputs: []` empty and zero hardcoded secrets.
2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`):**
   - **Cell 1 (`L989-1016`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"`.
   - **Cell 3 (`L89-104`):** Remove `(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` from the unconditional base-weights download tuple! Gate boot Realism LoRA download on `NEED_REALISM_AT_BOOT = any(p in ("realism_30step", "final_30step_realism", "final_30step", "realism") for p in QUEUED_PROFILES_AT_BOOT)` (downloading `0` Realism LoRA bytes at boot when only Base Zero-LoRA or Turbo jobs are queued).
   - **Cell 5 (`L87-180`, `build_episode_clip_graph`):** Convert 2-way `if use_turbo: ... else: ...` into a 3-way dispatch:
     1. `use_turbo`: lazy `download_hf_weight(TURBO8_LORA_...)`, node `"5"` Turbo LoRA, node `"18"` `MiniMaxH3SigmaShift(6.0, 3.0)`, `euler`/`simple`/`8` steps, strip `r34l1sm`.
     2. `use_realism_lora`: lazy on-demand `download_hf_weight(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` (handles photorealistic jobs arriving mid-session!), node `"17"` Realism LoRA, `res_multistep`/`beta`/`steps`, `ensure_realism_trigger_in_prompt`.
     3. **Base Zero-LoRA (`not use_turbo and not use_realism_lora`):** **ZERO `LoraLoaderModelOnly` node**, `active_model_ref` from `["1", 0]` with canonical `shift_video=12.0, shift_audio=3.0`, `res_multistep`/`beta`/`steps` (`20` or `30`), strip `r34l1sm`, truthful `ref_image_size` (`"match"` or `"max"`).
   - **Cell 5 (`L470-478`):** Remove the `0.0 -> 0.75` coercion trap; derive `use_realism_lora` explicitly from `rp` / `rp_id` (while preserving `if job_source == "website": rp_id = "realism_30step"; use_realism_lora = True; realism_strength = 0.75`).
3. **`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`:**
   - **Cell 1 (`L461-488`, `resolve_manifest_asset_gcs_path`):** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` so stylized 8-step Turbo fast drafts with a Style Reference image `<Picture S>` resolve cleanly from GCS.
   - **Cell 5 (`L149`):** Honor manifest `ref_image_size` (`"match"` default, `"max"` when explicitly set and eligible).

#### F. Packaging, Config & Tests
1. **`platodoom/config.py` (`L71-106`) & `bin/platodoom.mjs` (`L283-330`):** Keep `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` aligned if any new default keys (e.g., `"visual_style": None`) are added.
2. **`platodoom/bundle.py` & `bin/platodoom.mjs`:** Keep `RUNTIME_BUNDLE_MANIFEST` 100% identical (exact same items in exact same order) if any new Python module is added!
3. **Existing Tests to Preserve & Extend:**
   - `tests/test_batch_architecture_and_ui.py` (cold-boot `<= 500 ms` test `test_01`, notebook stamping `test_02`, conditional launch `test_03`, `RUNTIME_BUNDLE_MANIFEST` parity).
   - `tests/test_batch_storage_and_compiler.py` (batch notebook `@param` & AST/empty-output checks `test_06`, Cell 1 inline interop & Gemini REST wire test `test_07` — note `test_07` line 922 mocks a 3-field Gemini clip JSON; verify schema compatibility or update mock cleanly!).
   - `tests/test_colab_drive_notebook_sync.py` (Episode Engine staging & Drive launcher sync).
   - `tests/test_fs015_local_control_plane.py` (`RUNTIME_BUNDLE_MANIFEST` parity).
   - Add dedicated FS-028 unit + integration tests covering: 6-section stylized & photorealistic prompts across all 3 entrypoints & 3 backends + Verbatim mode, `Styles` upload/list/delete/preflight, as-is provenance GCS metadata & `0` extra `head_object` calls, Base Zero-LoRA `20`/`30` step ComfyUI graph generation (0 `LoraLoaderModelOnly`, 0 `r34l1sm`, 0 Realism LoRA downloads), `0.0 -> 0.75` regression guard, and `knightcore` / `person_ortho` zero-regression verification.
