# Codebase & Dataflow Map — FS-041 Part 1 of 3 (Voice Studio Domain Engine, `VoiceStudioGCSStore`, Colab Staging, Structured/Flat `refs/voices/` Compatibility & Bundle Sync)

**Run ID:** `20261227T000002-793-jym1`  
**Branch:** `agent/codebase-mapper-20261227T000002-793-jym1`  
**Authoritative Spec:** `functional_specification_041.md` + `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`  
**Authoritative Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)  

---

## 1. Scope Lock, Deferral Boundaries & Project Shape

### 1.1 Part 1 of 3 Discovery Scope Override (Locked)
Per Blackboard `[seq=#1]`, FS-041 is partitioned across 3 sequential pipelines. This map covers **strictly Part 1 of 3** (`functional_specification_041.md` §1, §2 policy/hardware/dependency gate contracts, §3.2–§3.4, §4.1–§4.3, §5.2–§5.3, §6–§8 local/domain/GCS/staging contracts):
1. **New Pure-Stdlib Module `platodoom/voice_studio.py`:** Official `VoxCPM2` (`openbmb/VoxCPM2`) + `Qwen3-TTS` (`1.7B-VoiceDesign`, `1.7B-Base`, `0.6B-Base`) input/mode/sanitization/chunking/LoRA contracts, Colab hardware/dependency policy validators, canonical GCS Voice Library (`refs/voices/<voice_id>/`) schema + `VoiceStudioGCSStore` (`voice_studio/` OCC CAS session/inbox/jobs/uploads control plane), and MiniMax-H3 clip-duration compatibility gate (`5s`/`10s`/`15s`).
2. **GCS Namespace Registration (`platodoom/gcs_storage.py`):** Register `"voice_studio/"` in `CANONICAL_GCS_PREFIXES`, `protected_prefixes`, and `_audit_preserved_counts()` so `FilmsGCSStore` permits `voice_studio/...` operations and `wipe_all_generated_videos()` protects them.
3. **Colab Notebook Staging & Isolated Auto-Run (`platodoom/films_colab.py`):** Add parallel Voice Studio staging, secret-leak guard, Drive launcher shell sync (`open_tab`), receipt parser, and isolated Selenium `films_voice_studio` Auto-Run helpers targeting `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`.
4. **Structured + Legacy Flat `refs/voices/` Compatibility (`platodoom/channels.py`):** Upgrade `ChannelGCSStore.list_reference_files()`, `_item_from_gcs_ref_meta()`, `clean_voice_label()`, `_extract_canonical_ref_coords()`, `_collect_object_path_from_ref()`, and `inspect_voice_audio_payload()` to support BOTH legacy flat `refs/voices/*.wav` AND structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json` (+ sidecars `raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`) with zero regressions and zero `head_object()` calls during listing.
5. **Runtime Bundle Sync (`platodoom/bundle.py`, `bin/platodoom.mjs`, & 6 Manifest-Count Tests):** Register `"platodoom/voice_studio.py"` in `RUNTIME_BUNDLE_MANIFEST` (`180 -> 181` entries).

### 1.2 Strictly Deferred & Out-of-Scope Boundaries
- **DEFERRED to Part 2 (`scan-plan-implement-fs041-part2.mts`):** Do **NOT** create `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, and do **NOT** add `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` to `RUNTIME_BUNDLE_MANIFEST` or `package.json` yet (see §5.5 for the verified fail-fast disk-existence gate).
- **DEFERRED to Part 3 (`scan-plan-implement-fs041-part3.mts`):** Do **NOT** edit `platodoom/films.py` (loopback HTTP `/api/voice-studio/*` endpoints and Studio UI tab).
- **READ-ONLY / SKIPPED Modules:** Do **NOT** edit `platodoom/image_studio.py` (read-only blueprint), `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, or `/Users/diesel/desktop/mycastle`.

### 1.3 Current Project Shape, Entry Points & Cold-Import Telemetry
- **CLI Entry Points:** `bin/platodoom.mjs` (Node.js hermetic runtime bootstrapper syncing `RUNTIME_BUNDLE_MANIFEST` into `<cwd>/.platodoom/runtime/` and invoking `python3 -m platodoom.cli`), `platodoom/bundle.py` (Python mirror of `RUNTIME_BUNDLE_MANIFEST` and SHA-256 digest verification), `platodoom/__init__.py` (lazy `__getattr__` export map).
- **Empirical Cold-Import Latency (Measured on local workspace Python):**
  - `platodoom.gcs_storage`: `185.68 ms` (pure stdlib + `platodoom.config`)
  - `platodoom.image_studio`: `79.31 ms` (pure stdlib + `channels` / `films` / `gcs_storage` — strictly `<= 500 ms` budget)
  - `platodoom.films_colab`: `122.78 ms` (pure stdlib + `channels` / `character_swap` / `films`; lazy-imports `selenium` and `scripts.provision_colab_serving`)
  - `platodoom.channels`: `430.93 ms` (pure stdlib + `config` / `films` / `visual_styles`; lazy-imports `gcs_storage`)
- **Acyclic Import Graph (Must Be Preserved):**
  - `platodoom.gcs_storage` -> `platodoom.config`
  - `platodoom.channels` -> `platodoom.config`, `platodoom.films`, `platodoom.visual_styles` (lazy `platodoom.gcs_storage`)
  - `platodoom.films_colab` -> `platodoom.channels`, `platodoom.character_swap`, `platodoom.films` (must NOT eagerly import `voice_studio`)
  - `platodoom.voice_studio` (new) -> `platodoom.channels`, `platodoom.films`, `platodoom.gcs_storage` (lazy-imports `platodoom.films_colab` inside `VoiceStudioGCSStore.get_session_status()`, `boot_session()`, `request_shutdown()`, mirroring `platodoom/image_studio.py`).
  - Zero eager imports of heavy packages (`PIL`, `numpy`, `torch`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `selenium`, `google.*`), guaranteeing local Mac RAM `<= 200 MiB` and cold import `<= 500 ms`.

---

## 2. Current End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 2.1 GCS Backbone (`platodoom/gcs_storage.py`)
All Studio persistence flows through `FilmsGCSStore` against `gs://<bucket>/` (GCP Project `986841091516`):
- **Namespace Enforcement:** `CANONICAL_GCS_PREFIXES` (`platodoom/gcs_storage.py:52-61`) currently allows exactly 8 top-level namespaces:
  `("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/", "platodoomsocial/", "image_studio/")`.
  Every `FilmsGCSStore` method (`head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_file_streaming`, `put_json`, `cas_update_json`, `delete_object`, `copy_or_move_object`) calls `validate_gcs_object_path()` (`L227-L270`) or `_validate_gcs_prefix()` (`L273-L300`), which **immediately rejects any prefix outside `CANONICAL_GCS_PREFIXES`** with `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)`.
- **OCC Linearizability:** `cas_update_json()` (`L2213-L2283`) pairs single-RTT `get_json()` (`x-goog-generation` header, with generation-pinned `get_bytes()` fallback) with `ifGenerationMatch` preconditions (`MAX_CAS_RETRIES = 5`, truncated exponential backoff + jitter, `409 CATALOG_CONCURRENCY_CONFLICT` on exhaustion).
- **Wipe Protection:** `_is_safe_wipe_target()` (`L3836-L3848`) and `_audit_preserved_counts()` (`L3851-L3879`) protect `("refs/", "studio_assets/", "feeds/", "queue/", "submissions/", "image_studio/")` during `wipe_all_generated_videos()`.
- **Root-Cause Requirement:** `"voice_studio/"` MUST be added to `CANONICAL_GCS_PREFIXES`, `protected_prefixes`, and `_audit_preserved_counts()` (mirroring commit `3c06bb28` for `"image_studio/"`).

### 2.2 Proven No-Tunnel Colab Studio Control Plane (`platodoom/image_studio.py` + `platodoom/films_colab.py`)
`ImageStudioGCSStore` establishes the exact no-tunnel Colab GPU worker architecture to mirror under `voice_studio/`:
1. **Boot & Staging (`films_colab.py`):**
   - `build_configured_image_studio_notebook_dict()` reads the tracked `.ipynb` template via `_resolve_notebook_template_path()`, deep-copies in memory (zero disk mutation), stamps `#@param` lines via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, and guarantees Colab metadata (`accelerator`, `colab.name`, `colab.gpuType`, `colab.machine_shape`).
   - `write_local_configured_image_studio_notebook()` atomically writes `0o600` JSON under `<PLATODOOM_HOME>/staged_notebooks/<studio>/<nb>.ipynb` (parent dirs `0o700`).
   - `stage_image_studio_colab_notebook()` uploads the stamped `.ipynb` to `<studio>/launchers/<nb>.ipynb` and — strictly when `sync_to_drive=True` (`open_tab`) — calls `sync_notebook_shell_to_drive()` into Google Drive `PLATODOOM_COLAB_LAUNCHERS/` (`_build_drive_launcher_filename(nb_name, scope_key, sid)`), failing fast with `401 DRIVE_AUTH_REQUIRED` if Drive write scope is absent (never returning `#create=true`).
   - `launch_image_studio_on_colab()` supports `mode="open_tab"` or `mode="autorun"` using a **strictly isolated** Selenium profile (`session_slug="films_image_studio"`), lock/thread/cancel-event globals, and **Receipt-First Unassign Handling** (`parse_image_studio_receipt_from_output()` executes *before* checking `dialogErrors` so `google.colab.runtime.unassign()` transitions cleanly to `state="offline"`, `ok=True`, `error=None`).
2. **Job Submission & Claiming (`image_studio.py`):**
   - Fail-fast pre-validation runs **before** any GCS network RTTs.
   - Reference existence is verified via `gcs.head_object()`.
   - Topological commit order: `put_json("<prefix>/jobs/<job_id>/job.json", if_generation_match=0)` **FIRST**, then `put_json("<prefix>/inbox/<job_id>.json", if_generation_match=0)` **SECOND**.
   - Monotonic sub-second UTC-sortable job IDs guarantee deterministic FIFO ordering even on same-second submissions.
3. **Session Staleness & Cancellation (`image_studio.py`):**
   - `get_session_status()` reads `<prefix>/session/active.json`; if a live state's heartbeat age exceeds `SESSION_STALE_AFTER_SEC = 45.0`, transitions `effective_state = "stale"` and runs `_reconcile_lost_worker_jobs()` (OCC CAS transitioning stuck `running` jobs claimed by `dead_session_id` to `failed` with `code="WORKER_LOST"` and deleting stale inbox pointers).
   - `cancel_job()` uses OCC CAS: `queued` -> immediate `cancelled` + inbox delete; `running` -> sets `cancel_requested=True`; `cancelled` -> idempotent no-op; `completed`/`failed` -> `409 JOB_ALREADY_TERMINAL`.
   - `delete_job()` deletes inbox pointer + all objects strictly under `<prefix>/jobs/<job_id>/` (outputs first, `job.json` last), never touching `refs/` or `uploads/`.
   - `request_shutdown()` writes `<prefix>/session/control.json` (`action="shutdown"`), optionally stopping the local Selenium Auto-Run thread.
   - Server-side promotion copies completed outputs into `refs/...` via `gcs.copy_or_move_object(..., delete_source=False)` (zero local download).

### 2.3 Current `refs/voices/` Dataflow & Verified Compatibility Gaps (`platodoom/channels.py`)
Today, voice references live strictly as flat files under `refs/voices/<filename>.{wav,mp3,m4a,flac,ogg}`:
- **Upload (`films.py:20823-20852`, deferred for edits):** Validates bytes via `platodoom.channels.inspect_voice_audio_payload(raw_audio, filename)` (currently hard-locked to `2.0–15.0s` ± `0.25s`, `<= 25 MiB`) and streams to `refs/voices/{clean_name}` with custom metadata `{category, format, sample_rate, channels, duration_sec}`.
- **Listing (`channels.py:9818-9902` `ChannelGCSStore.list_reference_files()`):** Performs a single `gcs.list_objects(prefix, max_results=1000)` call (MUST issue **zero** `head_object()` calls — asserted by `tests/test_fs028_visual_styles_and_zero_lora.py:945`!). Currently:
  - For `cat == "voices"`, EVERY object under `refs/voices/` (`len(parts) >= 3`) is passed directly into `_item_from_gcs_ref_meta(meta, category="voices")`!
  - **CRITICAL GAP #1 (Sidecar Pollution):** Under FS-041 §5.2's structured layout (`refs/voices/<voice_id>/master_ref.wav`, `voice_meta.json`, `raw_upload.<ext>`, `qwen_prompt_1b7.pt`, `lora/lora_weights.safetensors`, `lora/lora_config.json`), the current `list_reference_files()` would falsely emit `voice_meta.json`, `raw_upload.*`, `qwen_prompt_1b7.pt`, `lora_weights.safetensors`, and `lora_config.json` as separate playable audio voice items in `categories["voices"]`!
  - **CRITICAL GAP #2 (Broken Label Derivation):** `clean_voice_label()` (`channels.py:2574-2590`) reads `voice_label` -> `label` -> `os.path.basename(name)`. For `refs/voices/sir_galahad/master_ref.wav`, `os.path.basename("master_ref.wav")` degrades every structured voice's label to `"master ref"` instead of `display_name` or `"sir galahad"`!
  - **CRITICAL GAP #3 (Missing Metadata Hydration):** `_item_from_gcs_ref_meta()` does not surface structured voice fields (`structured`, `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `meta_object_path`).
  - **CRITICAL GAP #4 (Fallback Path Reconstruction):** `_collect_object_path_from_ref()` (`L10415`) and `_extract_canonical_ref_coords()` (`L1546`) correctly preserve explicit `object_path="refs/voices/<voice_id>/master_ref.wav"`, `gcs_uri`, and URL-encoded `id`, **but** if a caller passes `{voice_id: "sir_galahad", name: "master_ref.wav"}` without `object_path`, the fallback builds `refs/voices/master_ref.wav` instead of `refs/voices/sir_galahad/master_ref.wav`.
- **Episode & Clip Validation (`channels.py:1643-1780, 2592-2748, 10433-10520`):** `normalize_voice_references()` and `validate_episode_assets_on_gcs()` already operate on arbitrary `refs/voices/...` `object_path` values via `head_object(obj_path)` — once `list_reference_files()`, `clean_voice_label()`, and coordinate fallback are structured-aware, structured `master_ref.wav` voices work seamlessly across Ref2VA clips, Custom Clip Builder, and `episode_compiler.py`.

---

## 3. Authoritative External & Domain Contracts for `platodoom/voice_studio.py`

Extracted verbatim from `functional_specification_041.md` and `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`:

### 3.1 Canonical Model IDs, Dependency Pins & Hardware Policy (§2)
- **Model IDs:**
  - `VOXCPM2_MODEL_ID = "openbmb/VoxCPM2"` (`48,000 Hz` output, `16,000 Hz` encoder input, `6.25 Hz` LM rate = `160 ms`/patch; pinned GitHub commit `300e4260`)
  - `QWEN_VOICE_DESIGN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"` (`24,000 Hz` output, `12.5 Hz` codec = `80 ms`/frame)
  - `QWEN_BASE_1B7_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"` (`2048`-dim speaker embedding, `model_size="1b7"`)
  - `QWEN_BASE_0B6_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"` (`1024`-dim speaker embedding, `model_size="0b6"`)
- **Mandatory Dependency Pin Constants & Boot Validators (EC-01..EC-04):**
  - `REQUIRED_TRANSFORMERS_VERSION = "4.57.3"` -> mismatch fails fast with **`TRANSFORMERS_VERSION_CONFLICT`**
  - `REQUIRED_ACCELERATE_VERSION = "1.12.0"` -> mismatch fails fast with **`ACCELERATE_VERSION_CONFLICT`**
  - `MIN_TORCH_VERSION = (2, 5, 0)`, `MAX_TORCH_VERSION_EXCLUSIVE = (2, 16, 0)` -> `torch >= 2.16` or `< 2.5` fails fast with **`UNSUPPORTED_TORCH_VERSION`**
  - `MIN_PYTHON_VERSION = (3, 10)`, `MAX_PYTHON_VERSION_EXCLUSIVE = (3, 13)`
  - `VoxCPM.generate` missing `seed` parameter -> fails fast with **`OUTDATED_VOXCPM_BUILD`**
  - `load_denoiser=False` invariant (`model.denoiser is None`) -> enforced unconditionally (zero ModelScope downloads)
  - `HF_HOME` / `HF_HUB_CACHE` env vars (never `cache_dir=...` on `Qwen3TTSModel.from_pretrained`, Issue `#389`); `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`; `attn_implementation="sdpa"`.
- **Colab GPU Tier & Disk Floor Policy (§2.1):**
  - `< 14.5 GiB` VRAM or no CUDA -> fail fast **`INSUFFICIENT_GPU_VRAM`**
  - `14.5 – 20.9 GiB` (T4, SM 7.5): inference-only (`float16` + `sdpa`, `code2wav_max_batch = 4`, single active model); LoRA forbidden (**`INSUFFICIENT_VRAM_FOR_LORA`**, requires `>= 21.0 GiB`); Full SFT forbidden (**`INSUFFICIENT_VRAM_FOR_FULL_SFT`**, requires `>= 38.0 GiB`)
  - `21.0 – 34.9 GiB` (L4, SM 8.9 — Recommended Default): `bfloat16` (`VoxCPM2` VAE `float32`), inference + LoRA (`batch_size=2, grad_accum_steps=8`, peak `<= 22.0 GiB`), single active model; Full SFT forbidden (**`INSUFFICIENT_VRAM_FOR_FULL_SFT`**)
  - `>= 35.0 GiB` (A100/H100): `bfloat16`, all inference + fast LoRA (`batch_size=4..8`) + Full SFT (`>= 38.0 GiB`)
  - NVMe free space `< 25.0 GiB` -> fail fast **`INSUFFICIENT_NVME_SPACE`**.

### 3.2 Official `VoxCPM2` Input, Mode, Sanitization, Chunking & LoRA Contracts (§3.2–§3.4)
- **Exact 3 Synthesis Modes:**
  1. `voice_design`: requires non-empty `text` + non-empty `control`; forbids `reference_wav_path`, `prompt_wav_path`, `prompt_text`; wire format `f"({sanitized_control}){target_text}"` (**zero space** after `)`). Supports `num_takes` in `1..4`.
  2. `controllable_clone`: requires `reference_wav_path` + non-empty `text`, optional `control`; forbids `prompt_wav_path`, `prompt_text`; wire format `f"({sanitized_control}){target_text}"` if `control` else `target_text`.
  3. `ultimate_clone`: requires `reference_wav_path`, `prompt_wav_path` (MUST equal `reference_wav_path`), non-empty `prompt_text`, non-empty `text`; **STRICTLY FORBIDS non-empty `control`** -> fail fast **`INVALID_VOXCPM_MODE_CONFLICT`** (EC-05). Also rejects mismatched `(prompt_wav_path is None) != (prompt_text is None)` or `prompt_wav_path != reference_wav_path`. Wire format: plain `target_text` ONLY.
- **Sanitization & Normalization Guards (EC-06):**
  - Strip all ASCII and full-width parentheses `(`, `)`, `（`, `）` inside `control` and collapse runs of whitespace/newlines to single spaces.
  - Default `normalize = False`; reject `normalize = True` whenever `control`, inline `[tags]`, or `{phonemes}` are present.
  - Reject `denoise = True` unconditionally (`load_denoiser = False`).
- **Official Inline Non-Verbal Tags (11 exact case-sensitive tokens):**
  `[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]` (max 1–2 per short line; warn on stacked back-to-back or unknown bracket tags).
- **Sentence Chunking & Isolated Short-Word Guard (EC-12):**
  - Split scripts with `> 3` sentences into deterministic `1–3` sentence chunks at sentence boundaries.
  - Emit advisory warning when an isolated utterance is a single short word (`< 1s` risk, `#357`).
- **Inference Parameter Bounds:**
  - `cfg_value`: default `2.0`, range `[0.1, 10.0]`
  - `inference_timesteps`: default `10`, range `[1, 100]`
  - `min_len`: default `2` (`>= 1`); `max_len`: strictly enforces `prefix_tokens + max_len < 8192`
  - `retry_badcase = True`, `retry_badcase_max_times = 3`, `retry_badcase_ratio_threshold = 6.0`
  - `seed`: explicit int `[0, 2**31 - 1]` or random int generated at submission.
- **Own-Voice `VoxCPM2` LoRA Fine-Tuning Contract (§3.4, EC-10, EC-11):**
  - Strictly forbid `Qwen3-TTS` SFT (**`QWEN_SFT_PROHIBITED`**).
  - Dataset manifest (`train.jsonl` + `val.jsonl`) validator:
    - Required keys per line: `audio` (non-empty path), `text` (non-empty sentence-cased verbatim transcript — reject ALL-CAPS transcripts!).
    - Recommended keys: `duration` (float), `ref_audio` + `ref_duration` on `30%–50%` of rows (advisory if missing/outside ratio).
    - Per-clip duration strictly `3.0s <= duration <= 30.0s`; total clean speech `< 60.0s` fails fast with **`INSUFFICIENT_LORA_AUDIO`**.
    - Trailing silence strictly `< 0.5s` (rejects `>= 0.5s` when measured).
    - `val.jsonl` reserve `>= 10%` (minimum `2` clips).
  - Official YAML Config Builder/Validator (grounded in `conf/voxcpm_v2/voxcpm_finetune_lora.yaml`):
    - `pretrained_path: "openbmb/VoxCPM2"`, **`sample_rate: 16000`** (reject `48000` or any non-`16000` encoder rate fail-fast!), `out_sample_rate: 48000`.
    - `batch_size: 2` (L4) or `4..8` (A100), `grad_accum_steps: 8`, `max_batch_tokens: 8192`, `learning_rate: 0.0001`, `weight_decay: 0.01`, `max_grad_norm: 1.0`, `lambdas: {"loss/diff": 1.0, "loss/stop": 1.0}`.
    - `lora: {enable_lm: true, enable_dit: true, enable_proj: false, r: 32, alpha: 32, dropout: 0.0, distribute: true, hf_model_id: "openbmb/VoxCPM2"}` (`r` valid in `8..32` single-speaker range).
    - Overfitting guard: `max_steps` bounded (`100..500` target for `5–10` min), `save_interval` / `valid_interval` in `50..100`.
  - Hot-swap loader verification helper: assert `skipped == []`; non-empty `skipped` fails fast with **`LORA_WEIGHT_MISMATCH`** (EC-11).

### 3.3 Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Input & Handoff Contracts (§4.1–§4.3)
- **Official 11-Value Language Enum (case-insensitive -> canonical casing):**
  `("Auto", "Chinese", "English", "French", "German", "Italian", "Japanese", "Korean", "Portuguese", "Russian", "Spanish")`. Reject dialects or unknown codes with **`INVALID_QWEN_LANGUAGE`** (EC-13).
- **Mode 1 — `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`:**
  - Reject `ref_audio` / cloning inputs on `VoiceDesign` model.
  - Require non-empty `instruct` (empty -> **`MISSING_VOICE_DESIGN_INSTRUCT`**), strictly `<= 500` chars (`> 500` -> **`INVALID_VOICE_DESIGN_INSTRUCT`**), reject celebrity/real-actor imitation requests (**`INVALID_VOICE_DESIGN_INSTRUCT`**, EC-13).
  - Lock `non_streaming_mode = True`, `max_new_tokens <= 2048` (default `2048`), `num_takes` in `1..4`.
  - Prompting lint advisories: flag vague subjective words (`"nice"`, `"pleasant"`), suggest `"without laughing"` when cheerful/happy descriptors appear (Issue `#16`).
- **Mode 2 — `Qwen/Qwen3-TTS-12Hz-1.7B-Base` / `0.6B-Base`:**
  - **Hard Capability Gate (EC-07):** Non-empty `instruct` on any `Base` model MUST fail fast with **`QWEN_BASE_INSTRUCT_UNSUPPORTED`** (never silently ignore!).
  - Default `x_vector_only_mode = False` (ICL mode); require non-empty `ref_text` when `x_vector_only_mode == False` (empty -> **`MISSING_REF_TEXT_FOR_ICL`**). Emit explicit reduced-likeness advisory when `x_vector_only_mode == True`.
  - Base64 input normalizer (PR `#413`, EC-08): prefix raw base64 audio with `data:audio/wav;base64,`.
  - Prompt `.pt` compatibility validator (EC-09): verify `prompt_model_size` (`"1b7"` vs `"0b6"`) matches target model (`2048`-dim vs `1024`-dim); mismatch -> **`QWEN_PROMPT_MODEL_MISMATCH`**.
  - Batch decode cap on `<= 20.9 GiB` (T4) GPUs: `<= 4` items per call (Issue `#410`); sentence chunking `1–3` sentences (Issue `#239`); `max_new_tokens = 2048`.

### 3.4 Canonical `{GCS Single Source of Truth}` Voice Library Schema (`refs/voices/<voice_id>/`) (§5.2)
```text
gs://<bucket>/refs/voices/<voice_id>/
├── master_ref.wav              # Cleaned lossless mono PCM WAV (6–10s sweet spot, <0.5s tail silence)
├── voice_meta.json             # Authoritative metadata & provenance contract
├── raw_upload.<ext>            # Optional untouched original recording (for real-voice uploads)
├── qwen_prompt_1b7.pt          # Optional cached Qwen3-TTS 1.7B-Base List[VoiceClonePromptItem]
└── lora/                       # Optional VoxCPM2 own-voice LoRA adapter
    ├── lora_weights.safetensors
    └── lora_config.json
```
- **Mandatory `voice_meta.json` Fields:**
  `voice_id` (slug `^[a-z0-9][a-z0-9_-]{1,63}$`), `display_name` (non-empty string), `origin` (`"designed_voxcpm2"` | `"designed_qwen3"` | `"cloned_recording"` | `"lora_trained"`), `language`, `ref_text` (verbatim transcript of `master_ref.wav`), `design_instruct` (string, `""` if non-designed), `duration_sec` (float > 0), `sample_rate` (`48000` or `24000`), `has_lora` (bool), `lora_gcs_prefix` (`"refs/voices/<voice_id>/lora/"` or `None`), `qwen_prompt_model_size` (`"1b7"` | `"0b6"` | `None`), `default_character_ref` (`"refs/people/<file>"` or `None`), `cleanup_applied` (bool), `created_at` (ISO-8601 UTC), `updated_at` (ISO-8601 UTC).
- **Pre-Clone Upload Window Policy (§5.1 #4):** Single-clip cloning master ref sweet spot `6.0s–10.0s`, valid window `5.0s–15.0s`, hard fail-fast if `< 3.0s` or `> 30.0s`.

### 3.5 Downstream MiniMax-H3 Clip-Duration Compatibility Gate (§5.3, EC-14)
- **Canonical Clip Tiers:** `5.0s` (`124f`), `10.0s` (`243f`), `15.0s` (`362f`) at `24 fps` (matching `platodoom/channels.py:CANONICAL_CLIP_NUM_FRAMES`).
- **Safety Margin:** `0.15s` (`max_allowed_audio_sec = target_clip_duration_sec - 0.15`).
- **Exact Measurement:** Compute full-precision duration via `sample_count / sample_rate`, pure-stdlib WAV RIFF `data_chunk_size / byte_rate` (do NOT round to 2 decimals prior to gate comparison), or `ffprobe`.
- **Fail-Fast Rule:** If `audio_duration_sec > target_clip_duration_sec - 0.15`, raise `FilmsValidationError("DIALOGUE_EXCEEDS_CLIP_DURATION", status_code=400)` with exact measured duration, target window, and next recommended clip tier (`5s -> 10s -> 15s`) or shorter-wording guidance — **never** silently truncate.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Return Contracts)

| File & Lines | Symbol / Signature | Purpose & Reuse Contract |
|---|---|---|
| `platodoom/films.py:204-235` | `FilmsError(code, message, *, status_code=400, details=None)` & `FilmsValidationError` | Standard structured error hierarchy with `.to_payload()`. Reuse directly in `voice_studio.py` and `films_colab.py`. |
| `platodoom/films.py:675-715` | `sanitize_reference_filename(raw_name, expected_ext=None) -> str` | Strips path traversal/control chars and caps filename length (`<= 180`). |
| `platodoom/films.py:42-60` | `DEFAULT_CONFLICT_POLICY`, `VALID_CONFLICT_POLICIES`, `MAX_UPLOAD_FILE_BYTES` | Reuse conflict-policy validation constants verbatim. |
| `platodoom/gcs_storage.py:874-2355` | `FilmsGCSStore` (`configured`, `require_bucket()`, `head_object(path)`, `list_objects(prefix, delimiter=None, max_results=1000)`, `get_bytes(path, max_bytes=None)`, `get_json(path, default=...)`, `put_bytes(path, data, content_type="", if_generation_match=None, custom_metadata=None, cache_control=None, conflict_policy="replace")`, `put_json(path, payload, ...)`, `cas_update_json(path, mutator_fn, ...)`, `delete_object(path, ignore_missing=True)`, `copy_or_move_object(src, dst, delete_source=False, conflict_policy="unique_suffix")`), `GCSStorageError` | Backing GCS client injected into `VoiceStudioGCSStore(gcs=...)`. Reuse 100% — zero duplicate HTTP/auth/CAS code. |
| `platodoom/channels.py:75-108` | `MAX_VOICE_UPLOAD_BYTES` (`25 MiB`), `MIN_VOICE_DURATION_SEC` (`2.0`), `MAX_VOICE_DURATION_SEC` (`15.0`), `VOICE_DURATION_TOLERANCE_SEC` (`0.25`), `CANONICAL_CLIP_NUM_FRAMES` (`(124, 243, 362)`), `CLIP_FPS` (`24`), `clip_duration_for_frames(num_frames)` | Authoritative voice & clip-tier constants. Reuse directly in `voice_studio.py`. |
| `platodoom/channels.py:5734-6194` | `sanitize_audio_filename(filename, expected_ext=None)`, `_parse_wav_payload(data)`, `_probe_audio_with_ffprobe(data, ext)`, `inspect_audio_payload(data, filename, max_bytes=..., allow_extended_formats=True)`, `inspect_voice_audio_payload(data, filename, max_bytes=...)` | Pure-stdlib WAV/MP3/FLAC/OGG/M4A magic-byte & duration inspector (`ffprobe` fallback). Reuse in `voice_studio.py` for raw uploads & WAV verification — zero duplicate audio header parsers. |
| `platodoom/image_studio.py:1-1931` *(Read-Only Blueprint)* | `ImageStudioGCSStore`, `validate_media_proxy_path`, `generate_job_id`, `validate_job_id`, `_reconcile_lost_worker_jobs`, `get_session_status`, `boot_session`, `request_shutdown`, `create_job`, `get_job`, `list_jobs`, `cancel_job`, `delete_job`, `promote_output_to_reference_library`, `read_media_bytes` | Proven pure-stdlib GCS worker control plane pattern to mirror cleanly in `VoiceStudioGCSStore` under `voice_studio/`. |
| `platodoom/films_colab.py:359-998` | `inspect_colab_drive_auth_status`, `_build_drive_launcher_filename`, `sync_notebook_shell_to_drive`, `_resolve_notebook_template_path`, `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `_preflight_autorun_environment`, `_import_provision_colab_helpers`, `COLAB_CELL_COUNT_JS`, `COLAB_AUTO_CONFIRM_DIALOGS_JS` | Shared Colab staging/Drive-sync/Selenium primitives. Reuse directly inside new Voice Studio staging & Auto-Run functions in `films_colab.py`. |
| `platodoom/films_colab.py:4105-5314` *(Blueprint)* | `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, `parse_image_studio_receipt_from_output`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `_run_selenium_colab_image_studio_worker`, `launch_image_studio_on_colab` | Exact isolated staging + Selenium Auto-Run + receipt-first unassign blueprint to parallel for `films_voice_studio`. |

---

## 5. Required Code Edits, Additions & Upstream/Downstream Callers (Part 1 Map)

### 5.1 NEW: `platodoom/voice_studio.py`
Pure-stdlib domain engine + `VoiceStudioGCSStore`:
- **GCS Constants:** `VOICE_STUDIO_SCHEMA_VERSION = "1.0"`, `VOICE_STUDIO_PREFIX = "voice_studio/"`, `VOICE_SESSION_ACTIVE_PATH = "voice_studio/session/active.json"`, `VOICE_SESSION_CONTROL_PATH = "voice_studio/session/control.json"`, `VOICE_INBOX_PREFIX = "voice_studio/inbox/"`, `VOICE_JOBS_PREFIX = "voice_studio/jobs/"`, `VOICE_UPLOADS_PREFIX = "voice_studio/uploads/"`, `VOICE_LAUNCHERS_PREFIX = "voice_studio/launchers/"`, `VOICE_LIBRARY_PREFIX = "refs/voices/"`, `ALLOWED_VOICE_MEDIA_PROXY_PREFIXES = ("voice_studio/", "refs/voices/")`, `SESSION_STALE_AFTER_SEC = 45.0`.
- **Domain Validators & Builders (side-effect-free):**
  - Hardware & dependency policy gates: `classify_colab_gpu_tier(vram_gib, *, cuda_available=True, nvme_free_gib=None)`, `validate_colab_environment_versions(torch_version, transformers_version, accelerate_version, *, voxcpm_has_seed=True, voxcpm_denoiser_loaded=False)`.
  - VoxCPM2 contracts: `sanitize_voxcpm_control(control)`, `format_voxcpm_wire_text(mode, target_text, control=None)`, `lint_voxcpm_inline_tags(text)`, `chunk_dialogue_sentences(text, max_sentences=3)`, `validate_voxcpm2_request(payload)`, `validate_voxcpm2_lora_dataset(train_rows, val_rows=None)`, `build_voxcpm2_lora_config(payload)`, `assert_voxcpm2_lora_loaded_clean(loaded_keys, skipped_keys)`.
  - Qwen3-TTS contracts: `normalize_qwen_language(language)`, `validate_qwen3_voice_design_request(payload)`, `validate_qwen3_base_clone_request(payload)`, `ensure_base64_audio_data_uri(raw)`, `validate_qwen_prompt_model_compatibility(prompt_model_size, target_model_id)`.
  - Unified job validator: `validate_voice_studio_job_request(payload)` covering all job kinds (`voxcpm2_voice_design`, `voxcpm2_controllable_clone`, `voxcpm2_ultimate_clone`, `qwen3_voice_design`, `qwen3_voice_clone`, `audio_cleanup`, `voxcpm2_lora_train`) and rejecting `qwen3_sft` (`QWEN_SFT_PROHIBITED`).
  - Canonical Voice Library schema: `validate_voice_id(voice_id)`, `validate_voice_meta(meta)`, `validate_voice_media_proxy_path(object_path)`, `generate_voice_job_id(epoch_sec=None)` (`voc_<YYYYMMDD_HHMMSS>_<subsec3><rand3>`), `generate_voice_upload_id()`.
  - Downstream MiniMax-H3 Clip-Duration Gate: `measure_wav_duration_exact(data, *, sample_count=None, sample_rate=None)`, `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (`5.0s`/`10.0s`/`15.0s`, `0.15s` margin -> `DIALOGUE_EXCEEDS_CLIP_DURATION`).
- **`VoiceStudioGCSStore` Orchestrator:**
  - `get_session_status(reconcile_stale_jobs=True)`, `boot_session(...)`, `request_shutdown(session_id=None, stop_autorun=False)`.
  - `upload_raw_voice_audio(data, filename, *, purpose="clone_ref")`.
  - `create_job(payload)`, `get_job(job_id)`, `list_jobs(limit=50)`, `cancel_job(job_id)`, `delete_job(job_id)`.
  - Canonical Voice Library operations: `lock_voice_from_job(...)`, `save_structured_voice(...)`, `list_voices()`, `get_voice(voice_id_or_path)`, `update_voice_meta(voice_id, updates)`, `delete_voice(voice_id_or_path)`, `read_media_bytes(object_path)`.
- **Downstream Consumers:** Part 2 Colab Worker Notebook (imports/aligns with exact `job.json`, `active.json`, `control.json`, `voice_meta.json`, LoRA YAML/JSONL, and error-code contracts); Part 3 `platodoom/films.py` (`/api/voice-studio/*` handlers & Voice Studio UI).

### 5.2 EDIT: `platodoom/gcs_storage.py`
Exact 3-location additive change mirroring `"image_studio/"` (commit `3c06bb28`):
1. `CANONICAL_GCS_PREFIXES` (`L52-L61`): append `"voice_studio/"`.
2. `_is_safe_wipe_target()` (`L3845`): add `"voice_studio/"` to `protected_prefixes`.
3. `_audit_preserved_counts()` (`L3856`): add `counts["voice_studio/"] = len((gcs.list_objects("voice_studio/", max_results=100000).get("items") or []))`.
- **Callers Checked:** `validate_gcs_object_path`, `_validate_gcs_prefix`, `wipe_all_generated_videos`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs037_part1_image_studio_engine.py` (none assert exact prefix tuple length; all use `assertIn`).

### 5.3 EDIT: `platodoom/films_colab.py`
Add strictly isolated Voice Studio section (zero shared state with MiniMax `_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, or `_IMAGE_STUDIO_AUTORUN_STATE`):
- **Constants:**
  - `VOICE_STUDIO_NOTEBOOK_NAME = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BACKING_NOTEBOOK = "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BROWSER_PROFILE_SLUG = "films_voice_studio"`
  - `VOICE_STUDIO_GCS_LAUNCHER_PATH = "voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`
  - `DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN = 30` (`5..180`), `DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC = 28800` (`60..86400`), `DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE = True`, `DEFAULT_VOICE_STUDIO_ENABLE_LORA_DEPS = False`.
- **Isolated State:** `_VOICE_STUDIO_AUTORUN_LOCK`, `_VOICE_STUDIO_CANCEL_EVENT`, `_VOICE_STUDIO_WORKER_THREAD`, `_VOICE_STUDIO_AUTORUN_STATE`.
- **Functions:**
  - `generate_voice_studio_session_id()` (`voc_sess_<YYYYMMDD_HHMMSS>_<hex6>`)
  - `validate_voice_studio_session_params(idle_timeout_min=..., session_soft_limit_sec=..., voxcpm_optimize=..., enable_lora_deps=...)`
  - `build_configured_voice_studio_notebook_dict(*, gcs_bucket, gcs_project_id=..., session_id, idle_timeout_min=..., session_soft_limit_sec=..., voxcpm_optimize=..., enable_lora_deps=..., repo_dir=None, env=None)` — stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `VOXCPM_OPTIMIZE`, `ENABLE_LORA_DEPS` via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, defaults `colab.gpuType = "L4"` (recommended default per FS-041 §2.1, preserving template value if set) and `colab.name = VOICE_STUDIO_NOTEBOOK_NAME`.
  - `resolve_staged_voice_studio_notebook_path(filename=VOICE_STUDIO_NOTEBOOK_NAME, *, env=None)` -> `<PLATODOOM_HOME>/staged_notebooks/voice_studio/<filename>`.
  - `write_local_configured_voice_studio_notebook(notebook_obj, *, filename=..., env=None)` (`0o600` atomic write).
  - `stage_voice_studio_colab_notebook(gcs, *, session_id=None, ..., sync_to_drive=False, drive_sync_fn=None, config=None, repo_dir=None, env=None)` — writes local `0o600`, uploads to `VOICE_STUDIO_GCS_LAUNCHER_PATH`, returns `download_url = f"/api/voice-studio/notebook/{quote(nb_name)}"`, and when `sync_to_drive=True` syncs shell to Drive via `_build_drive_launcher_filename(nb_name, "voice_studio", sid)` (fail-fast `401 DRIVE_AUTH_REQUIRED`, never `#create=true`).
  - `parse_voice_studio_receipt_from_output(combined_output)`, `get_voice_studio_colab_autorun_status()`, `_update_voice_studio_autorun_state()`, `stop_voice_studio_colab_autorun(wait_sec=0.0)`, `_run_selenium_colab_voice_studio_worker(...)` (receipt-first unassign), `launch_voice_studio_on_colab(...)`.
- **Upstream Callers:** `VoiceStudioGCSStore.get_session_status()`, `boot_session()`, `request_shutdown()` (Part 1), and `films.py` server shutdown/API routes (Part 3).

### 5.4 EDIT: `platodoom/channels.py`
Backward-compatible handling of legacy flat `refs/voices/*.<ext>` AND structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json`:
1. **`inspect_voice_audio_payload()` (`L6155-L6194`):** Preserve exact default MiniMax-H3 `2.0–15.0s` (±`0.25s`) behavior for all existing callers (`films.py:3215`, `films.py:20831`), adding optional keyword-only bounds (`min_duration_sec=MIN_VOICE_DURATION_SEC`, `max_duration_sec=MAX_VOICE_DURATION_SEC`, `tolerance_sec=VOICE_DURATION_TOLERANCE_SEC`) so `voice_studio.py` can reuse it cleanly for `3.0–30.0s` Voice Studio ref uploads without code duplication.
2. **`clean_voice_label()` (`L2574-L2590`):** Check `voice_label` -> `display_name` -> `label` -> if `object_path` matches `refs/voices/<voice_id>/master_ref.wav` (or `fname.lower() == "master_ref.wav"` with `voice_id`), humanize `<voice_id>` instead of returning `"master ref"` -> fallback to existing basename stem logic.
3. **`_extract_canonical_ref_coords()` (`L1546-L1606`) & `ChannelGCSStore._collect_object_path_from_ref()` (`L10415-L10430`):** Preserve explicit `refs/voices/<voice_id>/master_ref.wav` paths verbatim, and when `object_path` is omitted on a structured voice ref dict carrying `voice_id` and `name == "master_ref.wav"` (or `structured=True`), reconstruct `refs/voices/<voice_id>/master_ref.wav` instead of `refs/voices/master_ref.wav`.
4. **`ChannelGCSStore.list_reference_files()` (`L9818-L9902`) & `_item_from_gcs_ref_meta()` (`L9703-L9816`):**
   - For `cat == "voices"`:
     - **Flat files (`len(parts) == 3`, `refs/voices/<file>`):** Keep only supported audio extensions (`_EXTENDED_VOICE_AUDIO_EXTS`); emit standard item with `structured=False` (100% backward-compatible with all existing tests & `films.py` UI).
     - **Structured folders (`len(parts) >= 4`, `refs/voices/<voice_id>/...`):** Group all listed items by `voice_id = parts[2]`. Anchor each voice strictly on `refs/voices/<voice_id>/master_ref.wav` — **suppress** `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, and `lora/*` from appearing as separate standalone entries in `categories["voices"]`!
     - Derive sidecar presence directly from the single `list_objects` result (zero extra RTTs for flat-only buckets and **strictly ZERO `head_object()` calls ever**, preserving `tests/test_fs028_visual_styles_and_zero_lora.py:945`).
     - When `refs/voices/<voice_id>/voice_meta.json` exists in the listing, hydrate authoritative metadata (`display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `created_at`, `updated_at`) via `gcs.get_json(..., default=None)` (using bounded `ThreadPoolExecutor` when multiple structured voices exist), falling back cleanly to `master_ref.wav`'s covering `custom_metadata` if `voice_meta.json` is absent.
     - Set `structured=True`, `voice_id`, `display_name`, `voice_label=display_name or humanized(voice_id)`, `object_path=f"refs/voices/{voice_id}/master_ref.wav"`, `meta_object_path=f"refs/voices/{voice_id}/voice_meta.json"` (when present), `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `origin`, `language`, `ref_text`, `cleanup_applied`.
- **Upstream Callers Verified:** `ChannelGCSStore.list_channel_assets()` (`L11106`), `films.py` `GET /api/files` & `GET /api/channels/<cid>` (read-only consumers of `categories["voices"]`), `episode_compiler.py` (`L857-L1021`), `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`.

### 5.5 EDIT: `platodoom/bundle.py`, `bin/platodoom.mjs` & Manifest-Count Tests (Critical Part 1 Guard)
- **Verified Fail-Fast Constraint:**
  - `platodoom/bundle.py:compute_bundle_digest()` (`L264-L279`) raises `FileNotFoundError` if ANY entry in `RUNTIME_BUNDLE_MANIFEST` does not exist on disk.
  - `bin/platodoom.mjs:computeSourceDigest()` (`L229-L244`) returns `null` if ANY entry is missing on disk.
  - `tests/test_fs037_part1_image_studio_engine.py:1572` explicitly asserts `(REPO_ROOT / rel).is_file()` for every entry in `RUNTIME_BUNDLE_MANIFEST`.
- **Part 1 Exact Bundle Change (`180 -> 181`):**
  - Add **ONLY** `"platodoom/voice_studio.py"` in exact alphabetical order (between `"platodoom/visual_styles.py"` and `"platodoom/watermark.py"`) in BOTH `platodoom/bundle.py` (`L174`) and `bin/platodoom.mjs` (`L162`).
  - Defer `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` registration in `platodoom/bundle.py`, `bin/platodoom.mjs`, and `package.json` (`files` array) strictly to **Part 2** when that `.ipynb` file is created on disk (bumping `181 -> 182`).
- **6 Existing Tests with Hardcoded Manifest Length (`180 -> 181`):**
  1. `tests/test_fs015_local_control_plane.py:130` (`self.assertEqual(len(py_manifest), 180)`)
  2. `tests/test_fs026_part1_afk_foundation.py:1432` (`self.assertEqual(len(py_manifest), 180)`)
  3. `tests/test_fs026_part2_afk_factory_e2e.py:704` (`self.assertEqual(len(py_manifest), 180)`)
  4. `tests/test_fs032_part1_manual_colab_launch.py:440` (`self.assertEqual(len(plato_bundle.RUNTIME_BUNDLE_MANIFEST), 180)`)
  5. `tests/test_fs032_part2_engine_native_sizing.py:310` (`self.assertEqual(len(py_manifest), 180)`)
  6. `tests/test_fs037_part1_image_studio_engine.py:1562` (`self.assertEqual(len(py_manifest), 180)`)

### 5.6 Verification Test Target for Part 1 Implementation
- Add `tests/test_fs041_part1_voice_studio_engine.py` verifying via real loopback HTTP fake GCS server (mirroring `tests/test_fs037_part1_image_studio_engine.py` and `tests/test_fs040_part1_comfyui_worker_and_store.py`):
  - Pure-stdlib cold import latency `<= 500 ms` and zero heavy eager imports.
  - All VoxCPM2 (3 modes, `(control)` mutual exclusion, parenthesis stripping, `normalize=False`, inline tags, chunking, LoRA JSONL/YAML `sample_rate=16000` / `< 60s` / `< 0.5s` silence / `skipped == []`), Qwen3-TTS (`VoiceDesign` 11-lang enum / `<= 500` char / celebrity guard, `Base` `QWEN_BASE_INSTRUCT_UNSUPPORTED` / ICL `ref_text` / `.pt` model-size mismatch / base64 prefix / `QWEN_SFT_PROHIBITED`), and Colab hardware/dependency policy gates.
  - `VoiceStudioGCSStore` full OCC CAS lifecycle (topological `job.json` -> `inbox/`, upload, list, cancel, delete, 45s `WORKER_LOST` reconciliation, `lock_voice_from_job`, `list_voices`/`get_voice`/`update_voice_meta`/`delete_voice`, media proxy `400`/`403` guards, `wipe_all_generated_videos` preserving `voice_studio/` and `refs/voices/`).
  - MiniMax-H3 clip-duration gate (`5s`/`10s`/`15s`, `0.15s` margin -> `DIALOGUE_EXCEEDS_CLIP_DURATION` with tier recommendation).
  - `films_colab.py` Voice Studio staging with a temp-dir mock `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`@param` stamping, secret leak guard, `0o600` write, GCS launcher upload, Drive sync `open_tab`, fail-fast `DRIVE_AUTH_REQUIRED`, isolated `films_voice_studio` Selenium Auto-Run with receipt-first unassign and zero collision with MiniMax or Image Studio).
  - `channels.py` backward-compatible flat + structured `refs/voices/` listing (zero sidecar leakage, zero `head_object()` calls, clean `voice_label`, episode reference validation).
  - `181`-entry lockstep parity between `platodoom/bundle.py` and `bin/platodoom.mjs` with every manifest entry existing on disk.
