# Implementation Blueprint (Auto-Bridged Stage 2 for FS-041 Part 1 Run `20261227T000002-793-jym1`)

## FS-041 PART 1 OF 3 Governance, Official Input Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`). First-principles modeling, root-cause ownership, fail-fast validation (never swallow errors or silently degrade unsupported modes), and zero local neural model imports (`<= 200 MiB` RAM / `<= 500 ms` cold import on the 8 GB M1 Mac).
- **STRICT PART 1 SCOPE ONLY (Part 2 Colab Worker Notebook & Part 3 `films.py` API/UI Deferred):**
  - **IN SCOPE:**
    1. **New Pure-Stdlib Domain Module `platodoom/voice_studio.py` (§1, §3.2–§3.4, §4.1–§4.3, §5.2–§5.3, §6–§8):**
       - Zero eager `torch`/`librosa`/`numpy`/`soundfile`/`PIL` imports (`<= 500 ms` cold boot).
       - **Official `VoxCPM2` Input, Mode & Sanitization Contracts (§3.2–§3.3):**
         - Expose canonical modes: `voice_design` (Mode 1: text + non-empty `control`, zero audio refs -> `f'({sanitized_control}){target_text}'`), `controllable_clone` (Mode 2: `reference_wav_path` only, zero `prompt_wav_path`/`prompt_text`, optional `(control)` delivery/mood), and `ultimate_clone` (Mode 3: same WAV in BOTH `reference_wav_path` & `prompt_wav_path` + exact verbatim `prompt_text`, plain `target_text` ONLY).
         - **HARD FAIL-FAST (`INVALID_VOXCPM_MODE_CONFLICT`):** Reject any non-empty `control` passed with `prompt_wav_path` / `prompt_text` (EC-05 — prevents `#360`/`#465` spoken-aloud control tags).
         - Strip all nested ASCII/full-width parentheses `()（）` inside `control` and collapse whitespace/newlines before wrapping; enforce `normalize=False` whenever `control`, inline tags, or phonemes are active (EC-06); enforce `load_denoiser=False` & `denoise=False` (EC-04).
         - Validate official case-sensitive inline non-verbal tags (`[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]`), `cfg_value` (`[0.1, 10.0]`, default `2.0`), `inference_timesteps` (`[1, 100]`, default `10`), `min_len` (`2`), `max_len` (`prefix + max_len < 8192`), `retry_badcase` (`True`, max `3`, ratio `6.0`), deterministic `seed`, sentence-boundary chunker (`1–3` sentences/call per `#234`/`#372`, EC-12), and short `< 1s` utterance advisory (`#357`).
       - **Official `VoxCPM2` LoRA Manifest & YAML Contracts (§3.4, EC-10):**
         - Validate & build `train.jsonl` + `val.jsonl` (`audio`, sentence-cased exact `text` rejecting ALL-CAPS, `duration` in `[3.0, 30.0]s`, `>= 60.0s` total clean speech else `INSUFFICIENT_LORA_AUDIO`, `10%` / min `2` validation clips, `30%–50%` `ref_audio` + `ref_duration` pairing, `< 0.50s` trailing silence constraint).
         - Generate official VoxCPM2 LoRA YAML strictly locking `pretrained_path: 'openbmb/VoxCPM2'`, **`sample_rate: 16000`** (NEVER `48000`!), `out_sample_rate: 48000`, `batch_size: 2`, `grad_accum_steps: 8`, `max_batch_tokens: 8192`, `learning_rate: 0.0001`, `lora: {enable_lm: true, enable_dit: true, enable_proj: false, r: 32, alpha: 32, dropout: 0.0}`, `distribute: true`, `hf_model_id: 'openbmb/VoxCPM2'`, early-stop `1–3` epochs (`100–500` steps).
       - **Official `Qwen3-TTS` (`VoiceDesign` & `Base`) Contracts (§4.1–§4.3, EC-07..EC-09, EC-13):**
         - Validate exact 11-language case-insensitive enum (`Auto`, `Chinese`, `English`, `French`, `German`, `Italian`, `Japanese`, `Korean`, `Portuguese`, `Russian`, `Spanish` — dialects/unknowns fail fast with `INVALID_QWEN_LANGUAGE`).
         - Validate `1.7B-VoiceDesign` inputs: non-empty `text`, non-empty `instruct` `<= 500` chars (`MISSING_VOICE_DESIGN_INSTRUCT` / `INVALID_VOICE_DESIGN_INSTRUCT`), zero celebrity-imitation requests, `audition_count` in `1..4`, `non_streaming_mode=True`, `max_new_tokens=2048`.
         - Validate `1.7B-Base` / `0.6B-Base` cloning inputs: **strict fail-fast `QWEN_BASE_INSTRUCT_UNSUPPORTED`** if any non-empty `instruct` is supplied (EC-07), **`MISSING_REF_TEXT_FOR_ICL`** when `x_vector_only_mode=False` and `ref_text` is empty, **`QWEN_PROMPT_MODEL_MISMATCH`** if cached `.pt` `model_size` (`1b7` vs `0b6`) mismatches active model (EC-09), batch decode ceiling `<= 4` on `16 GiB` GPUs (`#410`), `data:audio/wav;base64,` normalization helper (EC-08), and strict fail-fast **`QWEN_SFT_PROHIBITED`** rejecting any request to invoke broken upstream `Qwen3-TTS` SFT (`sft_12hz.py`).
       - **Canonical GCS Voice Library & No-Tunnel `VoiceStudioGCSStore` (§5.2–§5.3):**
         - Implement structured `refs/voices/<voice_id>/{master_ref.wav, voice_meta.json, raw_upload.<ext>, qwen_prompt_1b7.pt, lora/{lora_weights.safetensors, lora_config.json}}` schema + validator (`voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `duration_sec`, `sample_rate`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `created_at`, `updated_at`) with 100% backward-compatible discovery of existing flat `refs/voices/*.wav` files.
         - Implement `VoiceStudioGCSStore` (`voice_studio/{session/active.json, session/control.json, inbox/<job_id>.json, jobs/<job_id>/job.json, outputs/}`) supporting OCC CAS session boot/fencing/heartbeat/shutdown and job types `voice_design`, `voice_cleanup`, `voice_synthesize`, `voice_lora_train`.
         - Implement MiniMax-H3 clip-duration compatibility gate (`5s=124f`, `10s=243f`, `15s=362f` @ `24 fps`) failing fast with **`DIALOGUE_EXCEEDS_CLIP_DURATION`** whenever `audio_duration_sec > target_clip_duration_sec - 0.15` (EC-14), reporting measured duration and recommended next clip tier.
    2. **Colab Voice Studio Staging in `platodoom/films_colab.py` (§2, §6):**
       - Add `generate_voice_studio_session_id`, `validate_voice_studio_session_params`, `build_configured_voice_studio_notebook_dict`, `resolve_staged_voice_studio_notebook_path`, `write_local_configured_voice_studio_notebook`, `stage_voice_studio_colab_notebook`, `parse_voice_studio_receipt_from_output`, and isolated `films_voice_studio` Drive launcher / Selenium Auto-Run helpers (stamping `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`, enforcing `_assert_notebook_has_no_hardcoded_secrets`, leaving all existing Image Studio and MiniMax-H3 helpers untouched).
    3. **Backward-Compatible Structured Voice Resolution in `platodoom/channels.py` (§5.2):**
       - Ensure voice reference resolution cleanly supports BOTH legacy flat `refs/voices/<name>.wav` and structured `refs/voices/<voice_id>/master_ref.wav` without breaking any existing episode/swap manifest validators.
    4. **Bundle Manifest Sync (`platodoom/bundle.py` & `bin/platodoom.mjs`):**
       - Register `platodoom/voice_studio.py` cleanly in `RUNTIME_BUNDLE_MANIFEST` across both files (note: register `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in Part 2 when that notebook file is created, so Part 1 bundle parity tests never fail on a missing file!).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT create `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (Part 2); do NOT edit `platodoom/films.py` (Part 3); do NOT touch `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{2,3}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 files and pytest verification suites.
- **Runtime Verification Hygiene:** Write and execute comprehensive `pytest` tests (`tests/test_fs041_part1_voice_studio_contracts_and_store.py`) proving: (1) `platodoom/voice_studio.py` cold import `<= 500 ms` with zero eager ML imports; (2) VoxCPM2 Modes 1/2/3 formatting, inner-paren stripping, `normalize=False`, `load_denoiser=False`, inline tag check, sentence chunking, `< 1s` warning, and `INVALID_VOXCPM_MODE_CONFLICT` fail-fast; (3) VoxCPM2 LoRA JSONL + YAML (`sample_rate==16000`, `out_sample_rate==48000`, `INSUFFICIENT_LORA_AUDIO`, ALL-CAPS rejection, `30–50%` `ref_audio`); (4) Qwen3-TTS 11-lang enum (`INVALID_QWEN_LANGUAGE`), `<= 500` char `instruct`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `MISSING_REF_TEXT_FOR_ICL`, `QWEN_PROMPT_MODEL_MISMATCH`, `QWEN_SFT_PROHIBITED`, base64 prefixing; (5) GCS Voice Library structured + legacy flat compatibility & `VoiceStudioGCSStore` OCC CAS session/job lifecycle; (6) MiniMax-H3 `DIALOGUE_EXCEEDS_CLIP_DURATION` gate; (7) `films_colab.py` Voice Studio 6-param stamping + zero-secret guard; and (8) `RUNTIME_BUNDLE_MANIFEST` parity + existing `tests/test_colab_drive_notebook_sync.py` & `tests/test_fs031_per_clip_dialogue_controls.py` passing with zero regressions.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_041.md`
- Primary-Source Research Notes: `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`
- Primary-Source Research Notes: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T000002-793-jym1/refined-specification.md`, `wayfinder/20261227T000002-793-jym1/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T000002-793-jym1/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-041 Part 1 of 3

**Run ID:** `20261227T000002-793-jym1`  
**Owner:** `architecture-planner` (Unified Stage 2 Planner — sole active planner in the 3-agent Part 1 roster)  
**Downstream Implementer:** `architecture-implementer` (sole Stage 3 owner; single worktree; zero parallel merge collisions)  
**Authoritative Specifications:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T000002-793-jym1/wayfinder/20261227T000002-793-jym1/refined-specification.md)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T000002-793-jym1/wayfinder/20261227T000002-793-jym1/codebase-map.md)
- [functional_specification_041.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T000002-793-jym1/functional_specification_041.md)
- [voxcpm2_and_qwen3_tts_official_contracts_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T000002-793-jym1/docs/voxcpm2_and_qwen3_tts_official_contracts_research.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T000002-793-jym1/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)

---

## 1. Executive Summary, Scope Boundaries & Constructive Pushback

### 1.1 Part 1 of 3 Architectural Scope & Hard Deferral Boundaries
FS-041 builds a 100% free, self-hosted, Apache-2.0/MIT dual-engine Google Colab GPU Voice Studio (`openbmb/VoxCPM2` + `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` & `Qwen/Qwen3-TTS-12Hz-1.7B-Base`) backed by `{GCS Single Source of Truth}`. FS-041 is delivered across three sequential pipelines; this document specifies **strictly Part 1 of 3**:

| Boundary | Exact Files / Components | Part Assignment |
|---|---|---|
| **IN SCOPE (New Domain Engine & GCS Store)** | `platodoom/voice_studio.py` | **Part 1 (This Plan)** |
| **IN SCOPE (Minimal 3-Line GCS Namespace Registration)** | `platodoom/gcs_storage.py` *(see §1.2 Constructive Pushback)* | **Part 1 (This Plan)** |
| **IN SCOPE (Structured + Flat `refs/voices/` Compatibility)** | `platodoom/channels.py` | **Part 1 (This Plan)** |
| **IN SCOPE (Voice Studio Colab Staging & Isolated Auto-Run)** | `platodoom/films_colab.py` | **Part 1 (This Plan)** |
| **IN SCOPE (Bundle Sync `180 -> 181` & Hardcoded Count Guards)** | `platodoom/bundle.py`, `bin/platodoom.mjs`, + 6 existing manifest-count test files | **Part 1 (This Plan)** |
| **IN SCOPE (Part 1 Verification Suite)** | `tests/test_fs041_part1_voice_studio_contracts_and_store.py` | **Part 1 (This Plan)** |
| **DEFERRED (Colab GPU Worker Notebook & Bundle Entry `181 -> 182`)** | `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `package.json` `files` entry | **Part 2** (`DO NOT CREATE` in Part 1) |
| **DEFERRED (Local HTTP API `/api/voice-studio/*` & Studio UI Tab)** | `platodoom/films.py` | **Part 3** (`DO NOT TOUCH` in Part 1) |
| **STRICTLY UNTOUCHED (Read-Only / Out of Scope)** | `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*` | **Never Touch** |

---

### 1.2 Mandatory Constructive Pushback & Spec Reconciliation (`RULE[user_global]`)

#### Pushback #1 — Required 3-Line Additive Edit in `platodoom/gcs_storage.py` (Root-Cause Proof)
`refined-specification.md` L26 mandates implementing `VoiceStudioGCSStore` over `voice_studio/{session/active.json, session/control.json, inbox/<job_id>.json, jobs/<job_id>/job.json, outputs/}`, while L32's auto-bridged governance header lists `platodoom/gcs_storage.py` under "DO NOT TOUCH". Direct source audit of `platodoom/gcs_storage.py` proves this is a **mathematical and Python-runtime impossibility** without a surgical 3-line additive registration:

1. `CANONICAL_GCS_PREFIXES` (`platodoom/gcs_storage.py:52-61`) hard-codes 8 prefixes (`studio_assets/`, `refs/`, `channels/`, `feeds/`, `queue/`, `submissions/`, `platodoomsocial/`, `image_studio/`).
2. `validate_gcs_object_path(..., allowed_prefixes=CANONICAL_GCS_PREFIXES)` (`L226-L270`) and `_validate_gcs_prefix(..., allowed_prefixes=CANONICAL_GCS_PREFIXES)` (`L272-L300`) bind `CANONICAL_GCS_PREFIXES` as a **Python function default argument at definition time**. Even runtime monkey-patching of `gcs_storage.CANONICAL_GCS_PREFIXES` CANNOT alter their default parameter tuple.
3. Every `FilmsGCSStore` method (`_normalize_object_meta:955`, `head_object:1496`, `list_objects:1513`, `get_bytes:1607`, `get_json:1676`, `put_bytes:1762`, `put_file_streaming:2038`, `put_json:2133`, `cas_update_json:2228`, `delete_object:2288`, `copy_or_move_object:2304`) unconditionally calls `validate_gcs_object_path()` / `_validate_gcs_prefix()` with no `allowed_prefixes` override — immediately throwing `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)` on any `voice_studio/...` key.
4. `_is_safe_wipe_target()` (`L3845`) and `_audit_preserved_counts()` (`L3856`) explicitly protect `image_studio/` from `wipe_all_generated_videos()`; `voice_studio/` requires identical protection.
5. Historical proof: FS-037 Part 1 (`commit 3c06bb28`) performed this **exact 3-line additive registration** for `"image_studio/"`, and existing tests (`test_fs035`, `test_fs037`) use `assertIn(...)` rather than exact tuple-length checks.

**Architectural Resolution:** Apply ONLY the surgical 3-line additive registration for `"voice_studio/"` in `platodoom/gcs_storage.py` (`CANONICAL_GCS_PREFIXES`, `protected_prefixes`, `_audit_preserved_counts`), modifying zero other lines or behaviors in `platodoom/gcs_storage.py`. Reject any fragile monkey-patch or duplicate GCS HTTP client.

#### Reconciliation #2 — Canonical Job Taxonomy & Alias Mapping
- `refined-specification.md` L26 specifies the 4 canonical job types: `"voice_design"`, `"voice_cleanup"`, `"voice_synthesize"`, `"voice_lora_train"`.
- `codebase-map.md` §5.1 enumerates compound operation kinds (`"voxcpm2_voice_design"`, `"voxcpm2_controllable_clone"`, `"voxcpm2_ultimate_clone"`, `"qwen3_voice_design"`, `"qwen3_voice_clone"`, `"audio_cleanup"`, `"voxcpm2_lora_train"`, rejecting `"qwen3_sft"`).
- **Resolution:** Every persisted `job.json` stores the canonical orthogonal triplet:
  - `job_type`: `("voice_design", "voice_synthesize", "voice_cleanup", "voice_lora_train")`
  - `engine`: `("voxcpm2", "qwen3_tts", "audio_hygiene")`
  - `synthesis_mode`: `("voice_design", "controllable_clone", "ultimate_clone", "voice_clone", "audio_cleanup", "lora_train")`
  - `validate_voice_studio_job_request()` accepts **both** the canonical `(job_type, engine, synthesis_mode)` payload AND any of the compound `job_type` aliases (mapping them deterministically to the canonical triplet and failing fast on conflicting fields), while unconditionally failing fast with **`QWEN_SFT_PROHIBITED`** on `"qwen3_sft"`, `"qwen_sft"`, or `(job_type="voice_lora_train", engine="qwen3_tts")`.

#### Reconciliation #3 — `films_colab.py` Stamped `@param` Fields
- `refined-specification.md` L29 & L36 require 6 stamped `@param` fields: `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`.
- `functional_specification_041.md` §3.1 & EC-15 also specify an operator toggle for `VoxCPM2` `optimize=True/False` (for `#209` / missing `gcc` `#419`).
- **Resolution:** `build_configured_voice_studio_notebook_dict()` enforces those **exact 6 required `@param` fields** (raising `NOTEBOOK_STAMP_FAILED` if any of the 6 is absent), AND stamps optional `VOXCPM_OPTIMIZE` (`True`/`False`) whenever the template declares a `VOXCPM_OPTIMIZE = ... #@param` line (never failing a 6-param template if absent). `voxcpm_optimize` is also supported per-job inside `job.json`.

#### Reconciliation #4 — Full-Precision WAV Duration vs `channels._parse_wav_payload()` Rounding
- `platodoom/channels.py:_parse_wav_payload()` (`L5820`) rounds `duration_sec` to 2 decimal places (`round(data_chunk_size / byte_rate, 2)`).
- Under FS-041 §5.3's `0.15s` safety margin (`5.0 - 0.15 = 4.85s`), a `4.854s` WAV would falsely round to `4.85s` and slip past `> 4.85s`.
- **Resolution:** Leave `_parse_wav_payload()` untouched for legacy MiniMax-H3 callers, and implement `measure_wav_duration_exact()` inside `platodoom/voice_studio.py` using unrounded `float(sample_count) / float(sample_rate)` or pure-stdlib RIFF `float(data_chunk_size) / float(byte_rate)` (falling back to unrounded `ffprobe` for non-WAV formats) before evaluating `validate_dialogue_clip_duration()`.

#### Reconciliation #5 — Part 1 Verification Test Filename
- Use the authoritative filename mandated by `refined-specification.md` L35: `tests/test_fs041_part1_voice_studio_contracts_and_store.py`.

---

### 1.3 Physical & Operational Budgets (First-Principles Constraints)
| Budget | Hard Target | Architectural Enforcement in Part 1 |
|---|---|---|
| **Local Mac Cold Import** | `<= 500 ms` | `platodoom/voice_studio.py` uses pure Python stdlib + `channels` / `films` / `gcs_storage`; lazy-imports `films_colab`; zero eager `torch`, `transformers`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `numpy`, `scipy`, `PIL`, `selenium`, `yaml`, or `google.*`. Pure-stdlib deterministic YAML renderer emits `VoxCPM2` LoRA YAML without importing `PyYAML`. |
| **Local Mac Resident RAM** | `<= 200 MiB` (`0` local ML weights) | All neural inference, dereverb/denoise, and LoRA training stay exclusively on Colab GPU; local reads cap at `MAX_UPLOAD_FILE_BYTES` (`25 MiB`) or `MAX_AUDIO_UPLOAD_BYTES` (`50 MiB` for long LoRA source recordings). |
| **Reference Listing Complexity** | `O(1)` GCS list RTT; **`0` `head_object()` calls** | `ChannelGCSStore.list_reference_files()` derives flat/structured grouping and sidecar inventory (`raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`) directly from the single `list_objects("refs/voices/")` response; hydrates `voice_meta.json` via bounded `ThreadPoolExecutor` (`max_workers=8`) ONLY for structured voice folders present in the listing (`0` extra RTTs on flat-only buckets, `0` `head_object()` calls ever). |
| **Colab Hardware & Memory Floor** | `>= 14.5 GiB` VRAM, `>= 25.0 GiB` NVMe, `>= 21.0 GiB` for LoRA, `<= 1` resident engine on `< 35 GiB` | Enforced deterministically via `classify_colab_gpu_tier()` and `validate_colab_environment_versions()`. |
| **OCC Linearizability** | `ifGenerationMatch` CAS (`MAX_CAS_RETRIES = 5`) | Reuses `FilmsGCSStore.cas_update_json()` for session fencing, job claiming, cancellation, `> 45s` `WORKER_LOST` reconciliation, and `voice_meta.json` updates. |

---

## 2. End-to-End System Architecture, Dataflow & State Machines

### 2.1 System Component & Dataflow Topology
```mermaid
flowchart LR
    subgraph LocalMac["Local Mac Control Plane (<= 200 MiB RAM, <= 500 ms cold boot)"]
        VS["platodoom/voice_studio.py\n(Contracts, Chunker, LoRA Builder,\nClip Gate, VoiceStudioGCSStore)"]
        FC["platodoom/films_colab.py\n(Voice Studio Staging, Drive Sync,\nIsolated films_voice_studio Auto-Run)"]
        CH["platodoom/channels.py\n(Flat + Structured refs/voices/\nListing, Labels & Ref Coords)"]
        GCSClient["platodoom/gcs_storage.py\n(FilmsGCSStore OCC CAS +\nvoice_studio/ Canonical Prefix)"]
        Bundle["platodoom/bundle.py +\nbin/platodoom.mjs (181 entries)"]
        Part3["Part 3: platodoom/films.py\n(/api/voice-studio/* & UI — Deferred)"]
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        Sess["voice_studio/session/\nactive.json & control.json"]
        Queue["voice_studio/inbox/<job_id>.json\nvoice_studio/jobs/<job_id>/{job.json, outputs/}"]
        Uploads["voice_studio/uploads/<upload_id>/<file>"]
        Launchers["voice_studio/launchers/\nVoice_Studio_VoxCPM2_Qwen3TTS.ipynb"]
        Voices["refs/voices/\n├── <legacy>.wav\n└── <voice_id>/{master_ref.wav, voice_meta.json,\n    raw_upload.*, qwen_prompt_1b7.pt, lora/*}"]
    end

    subgraph Colab["Part 2: Google Colab GPU Worker (Deferred — L4 24GB / A100 / T4)"]
        Worker["Voice_Studio_VoxCPM2_Qwen3TTS.ipynb\n(VoxCPM2 48kHz + Qwen3-TTS 24kHz +\nAudio Hygiene + VoxCPM2 LoRA)"]
    end

    Part3 -.-> VS
    Part3 -.-> CH
    VS --> GCSClient
    VS -. "lazy import" .-> FC
    VS --> CH
    CH --> GCSClient
    FC --> GCSClient
    GCSClient --> Sess
    GCSClient --> Queue
    GCSClient --> Uploads
    GCSClient --> Launchers
    GCSClient --> Voices
    Worker -. "OCC CAS poll/claim/heartbeat" .-> Sess
    Worker -. "FIFO drain + WAV outputs" .-> Queue
    Worker -. "read master_ref / write LoRA" .-> Voices
```

### 2.2 Canonical `{GCS Single Source of Truth}` Namespace Topology
```text
gs://<bucket>/
├── voice_studio/                                         # Protected from wipe_all_generated_videos()
│   ├── session/
│   │   ├── active.json                                   # OCC CAS worker session heartbeat + fencing
│   │   └── control.json                                  # Atomic remote shutdown signal
│   ├── inbox/
│   │   └── <job_id>.json                                 # FIFO pointer (written SECOND, ifGenerationMatch=0)
│   ├── jobs/
│   │   └── <job_id>/
│   │       ├── job.json                                  # Authoritative job manifest (written FIRST, ifGenerationMatch=0)
│   │       └── outputs/
│   │           ├── take_00.wav                           # Audition takes / synthesized speech / cleaned WAV
│   │           ├── take_01.wav
│   │           └── ...
│   ├── uploads/
│   │   └── <upload_id>/<sanitized_filename>              # Raw uploaded audio awaiting cleanup/cloning/LoRA
│   └── launchers/
│       └── Voice_Studio_VoxCPM2_Qwen3TTS.ipynb           # Stamped zero-secret launcher copy
└── refs/
    └── voices/                                           # 100% backward compatible: flat + structured coexist
        ├── <legacy_name>.{wav,mp3,m4a,flac,ogg}          # Existing flat voice refs (untouched)
        └── <voice_id>/                                   # Canonical FS-041 §5.2 structured character voice
            ├── master_ref.wav                            # Cleaned mono PCM WAV (48kHz or 24kHz, <0.5s tail silence)
            ├── voice_meta.json                           # Authoritative 15-field metadata & provenance contract
            ├── raw_upload.<ext>                          # Optional untouched original recording
            ├── qwen_prompt_1b7.pt                        # Optional cached Qwen3-TTS 1.7B-Base List[VoiceClonePromptItem]
            ├── qwen_prompt_0b6.pt                        # Optional cached Qwen3-TTS 0.6B-Base prompt (strictly tagged)
            └── lora/                                     # Optional VoxCPM2 own-voice LoRA adapter
                ├── lora_weights.safetensors
                └── lora_config.json
```

### 2.3 Linearizability, Commit Ordering & Lifecycle State Machines
1. **Job Creation (Topological Write Order):**
   - Step 1 (Zero RTTs): `validate_voice_studio_job_request(payload)` validates all VoxCPM2 / Qwen3-TTS / LoRA / cleanup / clip-duration contracts fail-fast.
   - Step 2 (Preflight): `gcs.head_object(...)` verifies every referenced GCS object exists (resolving `voice_id` -> `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json` when supplied).
   - Step 3 (Atomic Commit): `gcs.put_json("voice_studio/jobs/<job_id>/job.json", job_doc, if_generation_match=0)` **FIRST**, then `gcs.put_json("voice_studio/inbox/<job_id>.json", pointer, if_generation_match=0)` **SECOND**. A worker polling `inbox/` can NEVER observe an inbox pointer without an existing `job.json`.
2. **Job Lifecycle & OCC CAS Transitions:**
   - `queued -> running`: Worker claims via `cas_update_json`, recording `claimed_by_session_id`, `started_at`, `updated_at`.
   - `queued -> cancelled`: `cancel_job()` transitions immediately via `cas_update_json` and deletes `inbox/<job_id>.json`.
   - `running -> cancel_requested=True`: `cancel_job()` sets `cancel_requested=True` via `cas_update_json` for cooperative abort between chunks/steps.
   - `running -> completed | failed | cancelled`: Worker writes outputs first, commits terminal `job.json` via `cas_update_json`, and deletes `inbox/<job_id>.json`.
   - `running -> failed (WORKER_LOST)`: If `active.json` is in a live state and `(now - updated_at) > 45.0s`, `get_session_status(reconcile_stale_jobs=True)` marks `effective_state="stale"` and runs `_reconcile_lost_worker_jobs(stale_session_id, active_job_id)` via OCC CAS, then deletes stale inbox pointers.
   - `completed | failed -> cancel_job()`: Fails fast with HTTP `409` **`JOB_ALREADY_TERMINAL`**.
3. **Session Fencing (OCC CAS on `voice_studio/session/active.json`):**
   - `update_session_heartbeat(session_id, state=...)` uses `cas_update_json`:
     - If `state == "booting"`: new `session_id` takes ownership unconditionally (recording `supersedes_session_id` if replacing a different live session).
     - If `state != "booting"` and existing `active.json` has a different `session_id` that is newer/active: raises `FilmsError("SESSION_SUPERSEDED", status_code=409)` so a displaced Colab tab terminates cleanly instead of stomping heartbeats.
4. **Job Deletion (Reverse-Topological Order):**
   - Deletes `voice_studio/inbox/<job_id>.json`, then all output objects strictly under `voice_studio/jobs/<job_id>/`, and deletes `voice_studio/jobs/<job_id>/job.json` **LAST**. Never touches `refs/voices/` or `voice_studio/uploads/`.
5. **Voice Lock / Promotion (Zero-Download Server-Side Copy):**
   - `lock_voice_from_job()` copies `voice_studio/jobs/<job_id>/outputs/<take>.wav` -> `refs/voices/<voice_id>/master_ref.wav` via `gcs.copy_or_move_object(..., delete_source=False)` (plus optional `raw_upload.<ext>`, `qwen_prompt_<size>.pt`, `lora/*`), then commits validated `refs/voices/<voice_id>/voice_meta.json` **LAST** so readers never see a `voice_meta.json` pointing to a missing `master_ref.wav`.

### 2.4 Authoritative Fail-Fast Error Code Registry (`FilmsValidationError` / `FilmsError`)
| Error Code | HTTP | Spec Ref / EC | Exact Triggering Condition |
|---|---:|---|---|
| `INSUFFICIENT_GPU_VRAM` | 400 | §2.1 | `cuda_available=False` or `vram_gib < 14.5` |
| `INSUFFICIENT_VRAM_FOR_LORA` | 400 | §2.1, EC-10 | LoRA requested on GPU `< 21.0 GiB` (e.g., T4 `16 GiB`) |
| `INSUFFICIENT_VRAM_FOR_FULL_SFT` | 400 | §2.1 | Full SFT requested on GPU `< 38.0 GiB` |
| `INSUFFICIENT_NVME_SPACE` | 400 | §2.1 | Colab local NVMe free space `< 25.0 GiB` |
| `UNSUPPORTED_PYTHON_VERSION` | 400 | §2.2 | Colab runtime Python `< 3.10` or `>= 3.13` |
| `UNSUPPORTED_TORCH_VERSION` | 400 | §2.2, EC-01 | `torch < 2.5.0` or `torch >= 2.16.0` (removes `@torch.jit.script`, `#496`) |
| `TRANSFORMERS_VERSION_CONFLICT` | 400 | §2.2, EC-02 | `transformers.__version__ != "4.57.3"` (`#237`) |
| `ACCELERATE_VERSION_CONFLICT` | 400 | §2.2 | `accelerate.__version__ != "1.12.0"` |
| `OUTDATED_VOXCPM_BUILD` | 400 | §2.2, EC-03 | `VoxCPM.generate` lacks `seed` parameter (stale PyPI `2.0.3`, `#351`) |
| `VOXCPM_DENOISER_FORBIDDEN` | 400 | §3.1, EC-04 | `load_denoiser=True`, `denoise=True`, or `voxcpm_denoiser_loaded=True` |
| `INVALID_VOXCPM_MODE_CONFLICT` | 400 | §3.2–3.3, EC-05 | Non-empty `control` combined with `prompt_wav_path`/`prompt_text` (or Mode 1 with audio refs, Mode 2 with `prompt_*`, Mode 3 with `control`) |
| `MISSING_VOXCPM_CONTROL` | 400 | §3.2 | Mode 1 (`voice_design`) missing non-empty sanitized `control` |
| `MISSING_REFERENCE_AUDIO` | 400 | §3.2 | Mode 2 or Mode 3 missing `reference_wav_path` |
| `MISSING_PROMPT_TEXT_OR_WAV` | 400 | §3.2 | Mismatched `(prompt_wav_path is None) != (prompt_text is None)` or Mode 3 missing either |
| `MISMATCHED_ULTIMATE_CLONE_WAV` | 400 | §3.2 | Mode 3 (`ultimate_clone`) where `prompt_wav_path != reference_wav_path` |
| `VOXCPM_NORMALIZE_UNSAFE` | 400 | §3.3, EC-06 | `normalize=True` when `control`, inline `[tags]`, or `{phonemes}` are active |
| `INVALID_VOXCPM_INLINE_TAG` | 400 | §3.3 | Unknown or wrong-case `[...]` inline non-verbal tag outside exact 11-tag enum |
| `INVALID_CFG_VALUE` | 400 | §3.3 | `cfg_value` outside `[0.1, 10.0]` or non-finite/bool |
| `INVALID_INFERENCE_TIMESTEPS` | 400 | §3.3 | `inference_timesteps` outside `[1, 100]` or non-int/bool |
| `INVALID_MIN_LEN` / `INVALID_MAX_LEN` | 400 | §3.3 | `min_len < 1` or `max_len < min_len` |
| `VOXCPM_CONTEXT_OVERFLOW` | 400 | §3.3 | `estimated_prefix_tokens + max_len >= 8192` |
| `VOXCPM_STREAMING_UNSUPPORTED` | 400 | §3.3 | `streaming=True` in studio rendering (disables `retry_badcase`) |
| `INSUFFICIENT_LORA_AUDIO` | 400 | §3.4, EC-10 | Total LoRA clean speech `< 60.0s` |
| `INVALID_LORA_CLIP_DURATION` | 400 | §3.4 | Any LoRA clip `< 3.0s` or `> 30.0s` |
| `INVALID_LORA_TRANSCRIPT_CASE` | 400 | §3.4 | ALL-CAPS transcript in LoRA dataset manifest |
| `EXCESSIVE_TRAILING_SILENCE` | 400 | §3.4, EC-10 | Measured clip trailing silence `>= 0.50s` |
| `INSUFFICIENT_LORA_VAL_SPLIT` / `MISSING_LORA_VAL_SPLIT` | 400 | §3.4 | Validation reserve `< max(2, ceil(0.10 * N))` clips or missing `val_rows` |
| `INVALID_LORA_REF_RATIO` | 400 | §3.4 | `ref_audio` pairing ratio outside `[0.30, 0.50]` when strict check enabled, or self-paired `ref_audio == audio` |
| `INVALID_LORA_SAMPLE_RATE` | 400 | §3.4, EC-10 | LoRA YAML `sample_rate != 16000` (e.g., `48000`) or `out_sample_rate != 48000` |
| `INVALID_LORA_RANK` / `INVALID_LORA_STEPS` | 400 | §3.4 | LoRA `r` outside `[8, 32]`, `max_steps` outside `[100, 500]`, `num_epochs` outside `[1, 3]`, or intervals outside `[50, 100]` |
| `LORA_WEIGHT_MISMATCH` | 400 | §3.4, EC-11 | `load_lora()` returned non-empty `skipped_keys` or zero `loaded_keys` |
| `QWEN_SFT_PROHIBITED` | 400 | §1.2, §4.1 | Any attempt to invoke broken upstream `Qwen3-TTS` SFT (`sft_12hz.py`) |
| `INVALID_QWEN_LANGUAGE` | 400 | §4.2, EC-13 | Language not in official 11-value case-insensitive enum (incl. dialects) |
| `MISSING_VOICE_DESIGN_INSTRUCT` | 400 | §4.2, EC-13 | Empty/missing `instruct` in `Qwen3-TTS-12Hz-1.7B-VoiceDesign` |
| `INVALID_VOICE_DESIGN_INSTRUCT` | 400 | §4.2, EC-13 | `instruct` `> 500` chars or contains celebrity/real-actor imitation request |
| `QWEN_VOICE_DESIGN_REF_AUDIO_UNSUPPORTED` | 400 | §4.1 | Passing `ref_audio` or `voice_clone_prompt` to `1.7B-VoiceDesign` |
| `QWEN_BASE_INSTRUCT_UNSUPPORTED` | 400 | §4.1, EC-07 | Non-empty `instruct` or `control` passed to `Qwen3-TTS-*-Base` (`#25`) |
| `MISSING_REF_TEXT_FOR_ICL` | 400 | §4.3 | `x_vector_only_mode=False` (default ICL) without non-empty verbatim `ref_text` |
| `QWEN_PROMPT_MODEL_MISMATCH` | 400 | §4.3, EC-09 | Cached `.pt` `model_size` (`1b7` vs `0b6`) mismatches active `Base` model (`2048` vs `1024` dim) |
| `QWEN_BATCH_SIZE_EXCEEDED` | 400 | §4.3 | `generate_voice_clone` batch size `> 4` on `<= 20.9 GiB` GPU (`#410`) |
| `INVALID_BASE64_AUDIO` | 400 | §4.3, EC-08 | Malformed base64 audio payload passed to `ensure_base64_audio_data_uri()` |
| `DIALOGUE_EXCEEDS_CLIP_DURATION` | 400 | §5.3, EC-14 | Full-precision `audio_duration_sec > target_clip_duration_sec - 0.15` |
| `INVALID_VOICE_ID` / `INVALID_VOICE_META` | 400 | §5.2 | Invalid slug or schema breach in `voice_meta.json` |
| `VOICE_ALREADY_EXISTS` / `VOICE_NOT_FOUND` | 409 / 404 | §5.2 | Duplicate lock without `overwrite=True` / missing voice in `refs/voices/` |
| `JOB_NOT_FOUND` / `JOB_ALREADY_TERMINAL` / `SESSION_SUPERSEDED` | 404 / 409 / 409 | §6 | Missing job, cancelling terminal job, or fenced stale worker heartbeat |
| `INVALID_MEDIA_PATH` / `FORBIDDEN_MEDIA_PATH` | 400 / 403 | §5.2 | Path traversal/control chars or prefix outside `("voice_studio/", "refs/voices/")` |

---

## 3. Discrete Modules, File-by-File Edit Plan & Exact Function Contracts

### 3.1 Module 1 — `platodoom/gcs_storage.py` (EDIT — Exact 3-Line Additive Change)
Mirror `commit 3c06bb28` (`"image_studio/"`) with zero collateral edits:
1. `CANONICAL_GCS_PREFIXES` (`L52-L61`): append `"voice_studio/"` after `"image_studio/"`.
2. `_is_safe_wipe_target()` (`L3845`): add `"voice_studio/"` to `protected_prefixes = ("refs/", "studio_assets/", "feeds/", "queue/", "submissions/", "image_studio/", "voice_studio/")`.
3. `_audit_preserved_counts()` (`L3856`): add `counts["voice_studio/"] = len((gcs.list_objects("voice_studio/", max_results=100000).get("items") or []))`.

---

### 3.2 Module 2 — `platodoom/voice_studio.py` (NEW Pure-Stdlib Domain Engine & `VoiceStudioGCSStore`)

Decompose `platodoom/voice_studio.py` into 8 cohesive internal sections (strictly pure stdlib + `platodoom.channels` / `platodoom.films` / `platodoom.gcs_storage`; lazy-import `platodoom.films_colab` only inside `VoiceStudioGCSStore`):

#### Section A — Authoritative Constants & Time/ID Helpers
- **GCS Namespace Constants:**
  - `VOICE_STUDIO_SCHEMA_VERSION = "1.0"`
  - `VOICE_STUDIO_PREFIX = "voice_studio/"`
  - `VOICE_SESSION_ACTIVE_PATH = "voice_studio/session/active.json"`
  - `VOICE_SESSION_CONTROL_PATH = "voice_studio/session/control.json"`
  - `VOICE_INBOX_PREFIX = "voice_studio/inbox/"`
  - `VOICE_JOBS_PREFIX = "voice_studio/jobs/"`
  - `VOICE_OUTPUTS_PREFIX = "voice_studio/outputs/"`
  - `VOICE_UPLOADS_PREFIX = "voice_studio/uploads/"`
  - `VOICE_LAUNCHERS_PREFIX = "voice_studio/launchers/"`
  - `VOICE_LIBRARY_PREFIX = "refs/voices/"`
  - `ALLOWED_VOICE_MEDIA_PROXY_PREFIXES = ("voice_studio/", "refs/voices/")`
  - `SESSION_STALE_AFTER_SEC = 45.0`
- **Model, Hardware & Dependency Pin Constants:**
  - `VOXCPM2_MODEL_ID = "openbmb/VoxCPM2"`, `VOXCPM2_PINNED_COMMIT = "300e4260"`, `VOXCPM2_ENCODER_SAMPLE_RATE = 16000`, `VOXCPM2_OUTPUT_SAMPLE_RATE = 48000`, `VOXCPM2_LM_PATCH_HZ = 6.25`, `VOXCPM2_MAX_CONTEXT_TOKENS = 8192`
  - `QWEN_VOICE_DESIGN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"`, `QWEN_BASE_1B7_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"`, `QWEN_BASE_0B6_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"`, `QWEN_OUTPUT_SAMPLE_RATE = 24000`
  - `QWEN_MODEL_SIZE_BY_ID = {QWEN_BASE_1B7_MODEL_ID: "1b7", QWEN_BASE_0B6_MODEL_ID: "0b6"}`, `QWEN_EMBED_DIM_BY_SIZE = {"1b7": 2048, "0b6": 1024}`
  - `REQUIRED_TRANSFORMERS_VERSION = "4.57.3"`, `REQUIRED_ACCELERATE_VERSION = "1.12.0"`, `MIN_TORCH_VERSION = (2, 5, 0)`, `MAX_TORCH_VERSION_EXCLUSIVE = (2, 16, 0)`, `MIN_PYTHON_VERSION = (3, 10)`, `MAX_PYTHON_VERSION_EXCLUSIVE = (3, 13)`
  - `MIN_GPU_VRAM_GIB = 14.5`, `LORA_MIN_VRAM_GIB = 21.0`, `A100_MIN_VRAM_GIB = 35.0`, `FULL_SFT_MIN_VRAM_GIB = 38.0`, `MIN_NVME_FREE_GIB = 25.0`, `T4_CODE2WAV_MAX_BATCH = 4`
- **Domain Enums & Bounds:**
  - `VALID_VOICE_JOB_TYPES = ("voice_design", "voice_synthesize", "voice_cleanup", "voice_lora_train")`
  - `VALID_VOICE_ENGINES = ("voxcpm2", "qwen3_tts", "audio_hygiene")`
  - `VALID_VOXCPM2_MODES = ("voice_design", "controllable_clone", "ultimate_clone")`
  - `VOXCPM2_INLINE_TAGS = ("[laughing]", "[sigh]", "[Uhm]", "[Shh]", "[Question-ah]", "[Question-ei]", "[Question-en]", "[Question-oh]", "[Surprise-wa]", "[Surprise-yo]", "[Dissatisfaction-hnn]")`
  - `QWEN3_TTS_LANGUAGES = ("Auto", "Chinese", "English", "French", "German", "Italian", "Japanese", "Korean", "Portuguese", "Russian", "Spanish")`
  - `VALID_VOICE_ORIGINS = ("designed_voxcpm2", "designed_qwen3", "cloned_recording", "lora_trained")`
  - `VALID_MASTER_REF_SAMPLE_RATES = (24000, 48000)`
  - `VALID_QWEN_PROMPT_MODEL_SIZES = ("1b7", "0b6")`
  - `MINIMAX_H3_CLIP_TIERS = ((5.0, 124), (10.0, 243), (15.0, 362))`, `MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC = 0.15`
  - `LIVE_VOICE_SESSION_STATES = ("booting", "installing_deps", "downloading_models", "loading_model", "ready", "synthesizing", "cleaning_audio", "training_lora", "shutting_down")`
  - `TERMINAL_VOICE_SESSION_STATES = ("offline", "error")`
  - `VALID_VOICE_JOB_STATUSES = ("queued", "running", "completed", "cancelled", "failed")`, `TERMINAL_VOICE_JOB_STATUSES = ("completed", "cancelled", "failed")`
- **ID / Path Helpers:**
  - `generate_voice_job_id(epoch_sec: Optional[float] = None) -> str`: Monotonic UTC-sortable `voc_<YYYYMMDD_HHMMSS>_<subsec3><rand3>` (uses thread-safe monotonic counter to guarantee strict FIFO ordering even within the same millisecond).
  - `validate_voice_job_id(job_id: str) -> str`: Regex `^[a-z0-9][a-z0-9_-]{3,79}$`; raises `FilmsValidationError("INVALID_JOB_ID", status_code=400)`.
  - `generate_voice_upload_id(epoch_sec: Optional[float] = None) -> str`: `vup_<YYYYMMDD_HHMMSS>_<hex6>`.
  - `validate_voice_id(voice_id: str) -> str`: Regex `^[a-z0-9][a-z0-9_-]{1,63}$`; raises `FilmsValidationError("INVALID_VOICE_ID", status_code=400)`.
  - `build_structured_voice_paths(voice_id: str) -> Dict[str, str]`: Returns canonical `folder_prefix`, `master_ref`, `voice_meta`, `qwen_prompt_1b7`, `qwen_prompt_0b6`, `lora_prefix`, `lora_weights`, `lora_config`.
  - `validate_voice_media_proxy_path(object_path: str) -> str`: Rejects empty, null bytes, backslashes, control chars, leading/trailing `/`, `.`/`..` (`INVALID_MEDIA_PATH`, HTTP 400); rejects prefixes outside `("voice_studio/", "refs/voices/")` (`FORBIDDEN_MEDIA_PATH`, HTTP 403).

#### Section B — Colab GPU Tier & Dependency Coexistence Policy Validators
- `classify_colab_gpu_tier(vram_gib: float, *, cuda_available: bool = True, nvme_free_gib: Optional[float] = None, requested_capability: Optional[str] = None) -> Dict[str, Any]`
  - Enforces §2.1 table: `< 14.5 GiB` or no CUDA -> `INSUFFICIENT_GPU_VRAM`; `nvme_free_gib < 25.0` -> `INSUFFICIENT_NVME_SPACE`; T4 (`14.5..20.9`) -> inference-only (`float16`, `sdpa`, `code2wav_max_batch=4`, `allow_lora=False`); L4 (`21.0..34.9`) -> `bfloat16` + LoRA (`batch_size=2, grad_accum_steps=8`, `allow_full_sft=False`); A100/H100 (`>= 35.0`) -> `bfloat16` + fast LoRA + Full SFT (`>= 38.0`).
  - If `requested_capability == "lora"` and not `allow_lora` -> `INSUFFICIENT_VRAM_FOR_LORA`; if `"full_sft"` and not `allow_full_sft` -> `INSUFFICIENT_VRAM_FOR_FULL_SFT`.
- `validate_colab_environment_versions(*, torch_version: str, transformers_version: str, accelerate_version: str, python_version: Optional[str] = None, cuda_available: bool = True, voxcpm_has_seed: bool = True, voxcpm_denoiser_loaded: bool = False, gcc_available: bool = True, voxcpm_optimize_requested: bool = True) -> Dict[str, Any]`
  - Enforces EC-01..EC-04 & EC-15: exact `transformers == "4.57.3"`, exact `accelerate == "1.12.0"`, `2.5.0 <= torch < 2.16.0`, `3.10 <= python < 3.13` (if supplied), `cuda_available == True`, `voxcpm_has_seed == True`, `voxcpm_denoiser_loaded == False`.
  - Deterministically sets `effective_voxcpm_optimize = bool(voxcpm_optimize_requested and gcc_available)` with an explicit diagnostic warning when `gcc_available=False` (`#419`).

#### Section C — Official `VoxCPM2` Synthesis, Sanitization, Tagging & Chunking Contracts
- `sanitize_voxcpm_control(control: Optional[str]) -> str`
  - Strips all ASCII and full-width parentheses `(`, `)`, `（`, `）` and collapses whitespace/newlines to single spaces.
- `format_voxcpm_wire_text(mode: str, target_text: str, control: Optional[str] = None) -> Tuple[str, str]`
  - Mode 1 (`voice_design`): requires non-empty sanitized `control` -> returns `(f"({sanitized_control}){target_text}", sanitized_control)` (zero space after `)`).
  - Mode 2 (`controllable_clone`): wraps `(sanitized_control)` if non-empty, else returns plain `target_text`.
  - Mode 3 (`ultimate_clone`): **fails fast with `INVALID_VOXCPM_MODE_CONFLICT`** if `control` is non-empty; returns `(target_text, "")`.
- `lint_voxcpm_inline_tags(text: str) -> Dict[str, Any]`
  - Scans `[...]` tokens and `{...}` phoneme overrides.
  - Fails fast with **`INVALID_VOXCPM_INLINE_TAG`** on any `[...]` token not in the exact case-sensitive 11-tag `VOXCPM2_INLINE_TAGS` tuple (including wrong casing like `[LAUGHING]` or `[uhm]`).
  - Emits structured warnings if `> 2` tags appear in a short line or if two tags are stacked back-to-back (`[laughing][sigh]` or `[laughing] [sigh]`).
  - Returns `{"inline_tags": [...], "has_phoneme_overrides": bool, "warnings": [...]}`.
- `chunk_dialogue_sentences(text: str, *, max_sentences: int = 3) -> Dict[str, Any]`
  - Splits scripts at sentence boundaries (`.`, `!`, `?`, `。`, `！`, `？`, respecting common abbreviations like `Mr.`, `Mrs.`, `Ms.`, `Dr.`, `Prof.`, `Sr.`, `Jr.`, `St.`, `vs.`, `e.g.`, `i.e.`, decimal numbers, and closing quotes/brackets) into deterministic `1..max_sentences` chunks (`max_sentences` in `1..3`, default `3`).
  - Emits `short_utterance_warning` (`#357`) when the text is an isolated short utterance (`<= 1` spoken word and `<= 8` chars without multi-word context).
  - Returns `{"chunks": [...], "sentence_count": int, "was_chunked": bool, "short_utterance_warning": Optional[str]}`.
- `validate_voxcpm2_request(payload: Mapping[str, Any]) -> Dict[str, Any]`
  - Enforces Mode 1/2/3 mutual exclusions (`INVALID_VOXCPM_MODE_CONFLICT`, `MISSING_VOXCPM_CONTROL`, `MISSING_REFERENCE_AUDIO`, `MISSING_PROMPT_TEXT_OR_WAV`, `MISMATCHED_ULTIMATE_CLONE_WAV`).
  - Enforces `load_denoiser=False` & `denoise=False` (`VOXCPM_DENOISER_FORBIDDEN`), `normalize=False` whenever `control`, inline tags, or phonemes are active (`VOXCPM_NORMALIZE_UNSAFE`), `streaming=False` (`VOXCPM_STREAMING_UNSUPPORTED`).
  - Enforces `cfg_value` in `[0.1, 10.0]` (default `2.0`), `inference_timesteps` in `[1, 100]` (default `10`), `min_len >= 1` (default `2`), `max_len >= min_len` (default `4096`), `estimated_prefix_tokens + max_len < 8192` (`VOXCPM_CONTEXT_OVERFLOW`), `retry_badcase=True` (`max_times=3`, `ratio_threshold=6.0`), `num_takes` in `1..4` (default `1`), `optimize` bool (default `True`), deterministic `seed` in `[0, 2**31 - 1]`.
  - Formats both `wire_text` and per-chunk `wire_chunks`, returning normalized parameters ready for `job.json`.

#### Section D — Official `VoxCPM2` Own-Voice LoRA Manifest, YAML & Hot-Swap Contracts
- `populate_lora_ref_audio_pairs(train_rows: Sequence[Mapping[str, Any]], *, target_ratio: float = 0.40) -> List[Dict[str, Any]]`
  - Deterministically attaches `ref_audio` + `ref_duration` (drawn from a distinct clip in `train_rows`) to `round(len(train_rows) * target_ratio)` rows so paired ratio lands cleanly inside `[0.30, 0.50]` whenever `len(train_rows) >= 3`.
- `validate_voxcpm2_lora_dataset(train_rows: Sequence[Mapping[str, Any]], val_rows: Optional[Sequence[Mapping[str, Any]]] = None, *, auto_split_val: bool = False, auto_populate_ref_pairs: bool = False, require_ref_ratio: bool = False) -> Dict[str, Any]`
  - Validates every row: non-empty `audio`, non-empty sentence-cased `text` (rejects ALL-CAPS via `INVALID_LORA_TRANSCRIPT_CASE`), `duration` in `[3.0, 30.0]` (`INVALID_LORA_CLIP_DURATION`), optional `trailing_silence_sec < 0.50` (`EXCESSIVE_TRAILING_SILENCE`), total duration across dataset `>= 60.0s` (`INSUFFICIENT_LORA_AUDIO`).
  - Validates/builds `val_rows` with `len(val_rows) >= max(2, math.ceil(total_clips * 0.10))` (`MISSING_LORA_VAL_SPLIT` / `INSUFFICIENT_LORA_VAL_SPLIT`).
  - Validates every `ref_audio` row has valid `ref_duration` in `[3.0, 30.0]` and `ref_audio != audio`; checks `ref_audio_ratio` in `[0.30, 0.50]` (fails fast with `INVALID_LORA_REF_RATIO` when `require_ref_ratio=True`, otherwise surfaces explicit warning when outside `[0.30, 0.50]`).
  - Returns `{"train_rows", "val_rows", "train_jsonl", "val_jsonl", "total_clips", "train_count", "val_count", "total_duration_sec", "ref_audio_paired_count", "ref_audio_ratio", "warnings"}`.
- `build_voxcpm2_lora_config(payload: Mapping[str, Any]) -> Dict[str, Any]` & `render_voxcpm2_lora_yaml(config: Mapping[str, Any]) -> str`
  - Strictly locks `pretrained_path="openbmb/VoxCPM2"`, **`sample_rate=16000`** (rejecting `48000` or any other value with `INVALID_LORA_SAMPLE_RATE`), `out_sample_rate=48000`, `batch_size=2` (default; `1..8`, rejects `gpu_vram_gib < 21.0` with `INSUFFICIENT_VRAM_FOR_LORA`), `grad_accum_steps=8`, `max_batch_tokens=8192`, `learning_rate=0.0001`, `weight_decay=0.01`, `max_grad_norm=1.0`, `lambdas={"loss/diff": 1.0, "loss/stop": 1.0}`, `lora={"enable_lm": True, "enable_dit": True, "enable_proj": False, "r": 32, "alpha": 32, "dropout": 0.0}`, `distribute=True`, `hf_model_id="openbmb/VoxCPM2"`, `num_epochs` in `[1, 3]` (default `2`), `max_steps` in `[100, 500]` (default `300`), `save_interval` in `[50, 100]` (default `50`), `valid_interval` in `[50, 100]` (default `50`).
  - `render_voxcpm2_lora_yaml()` uses pure stdlib deterministic YAML formatting (zero `PyYAML` import at runtime, 100% parseable by `yaml.safe_load()`).
  - Returns `{"config": config_dict, "yaml_text": yaml_str}`.
- `assert_voxcpm2_lora_loaded_clean(loaded_keys: Sequence[str], skipped_keys: Sequence[str]) -> Dict[str, Any]`
  - Fails fast with **`LORA_WEIGHT_MISMATCH`** if `len(skipped_keys) > 0` or `len(loaded_keys) == 0`.

#### Section E — Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Contracts
- `normalize_qwen_language(language: Any) -> str`
  - Case-insensitive lookup in exact 11-value `QWEN3_TTS_LANGUAGES`; rejects dialects/codes/unknowns with **`INVALID_QWEN_LANGUAGE`**.
- `ensure_base64_audio_data_uri(raw: str, *, mime_type: str = "audio/wav") -> str`
  - Normalizes raw base64 audio strings to `data:audio/wav;base64,<b64>` (PR `#413`, EC-08); validates base64 decoding strictly (`INVALID_BASE64_AUDIO`).
- `validate_qwen_prompt_model_compatibility(prompt_model_size: Optional[str], target_model_id: str) -> Dict[str, Any]`
  - Enforces `"1b7"` (`2048`-dim) vs `"0b6"` (`1024`-dim) lock; mismatch raises **`QWEN_PROMPT_MODEL_MISMATCH`** (EC-09).
- `validate_qwen3_voice_design_request(payload: Mapping[str, Any]) -> Dict[str, Any]`
  - Rejects `ref_audio` / `ref_audio_gcs_path` / `voice_clone_prompt` (`QWEN_VOICE_DESIGN_REF_AUDIO_UNSUPPORTED`).
  - Enforces non-empty `text`, valid 11-lang `language`, non-empty `instruct <= 500` chars (`MISSING_VOICE_DESIGN_INSTRUCT` / `INVALID_VOICE_DESIGN_INSTRUCT`), zero celebrity-imitation phrasing (`INVALID_VOICE_DESIGN_INSTRUCT`), `audition_count` (`num_takes`) in `1..4` (default `2`), `non_streaming_mode=True`, `max_new_tokens` in `[64, 2048]` (default `2048`), `attn_implementation="sdpa"`.
  - Emits prompting lint warnings for vague subjective terms (`nice`, `pleasant`) and missing `"without laughing"` on cheerful/happy prompts (`#16`).
- `validate_qwen3_base_clone_request(payload: Mapping[str, Any]) -> Dict[str, Any]`
  - **Hard Fail-Fast (`QWEN_BASE_INSTRUCT_UNSUPPORTED`, EC-07):** Rejects ANY non-empty `instruct` or `control` on `1.7B-Base` / `0.6B-Base`.
  - Validates `model_id` in `(QWEN_BASE_1B7_MODEL_ID, QWEN_BASE_0B6_MODEL_ID)` (default `1.7B-Base`), `x_vector_only_mode` bool (default `False`; requires non-empty `ref_text` when `False` -> **`MISSING_REF_TEXT_FOR_ICL`**; warns of reduced likeness when `True`), optional `ref_audio_base64` normalized via `ensure_base64_audio_data_uri()`, optional `prompt_model_size` validated via `validate_qwen_prompt_model_compatibility()`, batch size cap `<= 4` on `<= 20.9 GiB` GPUs (`QWEN_BATCH_SIZE_EXCEEDED`, `#410`), `1–3` sentence chunking (`#239`), `max_new_tokens <= 2048`, `ref_audio_mono_float32_required=True` (PR `#412`), `prompt_format="voice_clone_prompt_item_list"` (prevents raw dict crash).

#### Section F — Unified Job Validator, Audio Cleanup Contract, Voice Library Schema & MiniMax-H3 Clip-Duration Gate
- `validate_voice_cleanup_request(payload: Mapping[str, Any]) -> Dict[str, Any]`
  - Validates `source_gcs_path` (under `voice_studio/uploads/` or `refs/voices/`), `target_sample_rate` in `(16000, 48000)` (default `48000`), `target_lufs` in `[-18.0, -16.0]` (default `-17.0`), `true_peak_dbfs <= -1.5` (default `-1.5`), `highpass_hz=80`, `lead_in_ms` in `[150, 250]` (default `200`), `max_trailing_silence_sec` in `(0.0, 0.50)` (default `0.35`), `enable_resemble_enhance_denoise_only` bool (default `False`).
- `validate_voice_studio_job_request(payload: Mapping[str, Any]) -> Dict[str, Any]`
  - Rejects `"qwen3_sft"` / `"qwen_sft"` / `(job_type="voice_lora_train", engine="qwen3_tts")` unconditionally with **`QWEN_SFT_PROHIBITED`**.
  - Normalizes canonical `job_type` (`voice_design`, `voice_synthesize`, `voice_cleanup`, `voice_lora_train`) + compound aliases, delegates to the exact section validator above, and validates optional `target_clip_duration_sec` / `target_num_frames` (`5s`/`10s`/`15s` = `124`/`243`/`362` frames).
- `validate_voice_meta(meta: Mapping[str, Any], *, require_timestamps: bool = False) -> Dict[str, Any]`
  - Validates all 15 mandatory `voice_meta.json` fields (`voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `duration_sec` in `[3.0, 30.0]`, `sample_rate` in `(24000, 48000)`, `has_lora`, `lora_gcs_prefix` consistent with `has_lora`, `qwen_prompt_model_size` in `(None, "1b7", "0b6")`, `default_character_ref` `None` or `refs/people/<file>`, `cleanup_applied`, `created_at`, `updated_at`).
- `measure_wav_duration_exact(data: Optional[bytes] = None, *, sample_count: Optional[int] = None, sample_rate: Optional[int] = None, filename: str = "audio.wav") -> Dict[str, Any]`
  - If `sample_count` and `sample_rate` are provided: computes exact unrounded `float(sample_count) / float(sample_rate)`.
  - Else if `data` is RIFF/WAVE bytes: parses `fmt ` and `data` chunks via pure stdlib and returns exact unrounded `float(data_chunk_size) / float(byte_rate)`, `sample_rate`, `channels`, `bits_per_sample`, `sample_count`.
  - Else falls back to `ffprobe` (unrounded float) for non-WAV formats, failing fast with `INVALID_AUDIO_FORMAT` if unmeasurable.
- `validate_dialogue_clip_duration(audio_duration_sec: float, *, target_clip_duration_sec: Optional[float] = None, target_num_frames: Optional[int] = None) -> Dict[str, Any]`
  - Resolves exact MiniMax-H3 tier `(5.0s=124f, 10.0s=243f, 15.0s=362f)` and `max_allowed_sec = round(target_sec - 0.15, 6)` (`4.85s`, `9.85s`, `14.85s`).
  - If `audio_duration_sec > max_allowed_sec`: raises `FilmsValidationError("DIALOGUE_EXCEEDS_CLIP_DURATION", status_code=400)` with `details` containing `audio_duration_sec`, `target_clip_duration_sec`, `target_num_frames`, `max_allowed_sec`, `safety_margin_sec: 0.15`, `excess_sec`, `recommended_clip_duration_sec`, `recommended_num_frames`, and actionable recommendation text.

#### Section G — `VoiceStudioGCSStore` Orchestrator
Constructor: `VoiceStudioGCSStore(gcs: Optional[FilmsGCSStore] = None, *, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, now_fn: Optional[Callable[[], float]] = None)`.

| Method | Exact Responsibility & GCS I/O Contract |
|---|---|
| `get_session_status(*, reconcile_stale_jobs=True)` | Reads `voice_studio/session/active.json`; detects `> 45.0s` staleness -> `effective_state="stale"` + runs `_reconcile_lost_worker_jobs()`; counts `voice_studio/inbox/`; merges `get_voice_studio_colab_autorun_status()` + `inspect_colab_drive_auth_status()`. |
| `update_session_heartbeat(session_id, *, state, gpu_name=None, gpu_vram_gib=None, gpu_tier=None, active_engine=None, active_job_id=None, details=None)` | OCC CAS update on `voice_studio/session/active.json` with session fencing (`state="booting"` claims ownership; non-booting heartbeat from a displaced `session_id` raises `409 SESSION_SUPERSEDED`). |
| `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None)` | Lazy-imports and calls `platodoom.films_colab.launch_voice_studio_on_colab(...)`. |
| `request_shutdown(*, session_id=None, stop_autorun=False)` | Writes atomic shutdown payload to `voice_studio/session/control.json`; optionally calls `stop_voice_studio_colab_autorun(wait_sec=0.0)`. |
| `upload_raw_voice_audio(data, filename, *, purpose="clone_ref")` | Validates audio bytes (`3.0–30.0s` for `clone_ref`/`lora_clip` via `channels.inspect_voice_audio_payload(..., min_duration_sec=3.0, max_duration_sec=30.0, tolerance_sec=0.0)`, or extended audio up to `50 MiB` for `long_raw_for_slicing`); uploads to `voice_studio/uploads/<upload_id>/<clean_name>`. |
| `create_job(payload)` | Runs zero-RTT `validate_voice_studio_job_request()` first; resolves optional `voice_id` from `refs/voices/<voice_id>/`; verifies referenced GCS objects via `head_object()`; commits `jobs/<job_id>/job.json` (`if_generation_match=0`) FIRST, then `inbox/<job_id>.json` (`if_generation_match=0`) SECOND. |
| `claim_next_job(session_id)` | Lists `voice_studio/inbox/` in ascending FIFO order, fences against superseded `active.json`, and atomically transitions the earliest `queued` job to `running` via `cas_update_json()`. |
| `get_job(job_id)` / `list_jobs(*, limit=50)` | Reads single `job.json` (`404 JOB_NOT_FOUND` if missing) or lists newest-first via single `delimiter="/"` listing + bounded `ThreadPoolExecutor(max_workers=8)`. |
| `cancel_job(job_id)` | OCC CAS: `queued -> cancelled` + inbox delete; `running -> cancel_requested=True`; `cancelled -> idempotent`; `completed/failed -> 409 JOB_ALREADY_TERMINAL`. |
| `delete_job(job_id)` | Reverse-topological delete of `inbox/<job_id>.json`, all outputs under `voice_studio/jobs/<job_id>/`, and `job.json` last; never touches `refs/voices/` or `voice_studio/uploads/`. |
| `lock_voice_from_job(job_id, *, voice_id, display_name, output_index=0, ref_text=None, language=None, default_character_ref=None, raw_upload_gcs_path=None, overwrite=False)` | Server-side GCS `copy_or_move_object(..., delete_source=False)` of winning output WAV into `refs/voices/<voice_id>/master_ref.wav` (+ optional sidecars), then commits validated `refs/voices/<voice_id>/voice_meta.json`; fails fast with `409 VOICE_ALREADY_EXISTS` unless `overwrite=True`. |
| `save_structured_voice(*, voice_id, display_name, master_wav_bytes, origin, language, ref_text, design_instruct="", default_character_ref=None, cleanup_applied=False, raw_upload_bytes=None, raw_upload_filename=None, overwrite=False)` | Validates WAV bytes + exact duration + `voice_meta.json`; uploads `master_ref.wav` (with covering metadata) + optional `raw_upload.<ext>` FIRST, then `voice_meta.json` SECOND. |
| `list_voices()` / `get_voice(voice_id_or_path)` | Single `list_objects("refs/voices/")` pass (zero `head_object()` calls) discovering BOTH structured `refs/voices/<voice_id>/master_ref.wav` (+ sidecars + parallel `voice_meta.json` hydration) AND legacy flat `refs/voices/*.{wav,mp3,m4a,flac,ogg}`. |
| `update_voice_meta(voice_id, updates)` | OCC CAS update on `refs/voices/<voice_id>/voice_meta.json` preserving schema validity and updating `updated_at`. |
| `delete_voice(voice_id_or_path)` | Reverse-topologically removes structured `refs/voices/<voice_id>/*` or legacy flat `refs/voices/<name>.<ext>`, strictly confined to `refs/voices/`. |
| `read_media_bytes(object_path)` | Enforces `validate_voice_media_proxy_path()` (`voice_studio/` or `refs/voices/` only) and reads up to `MAX_UPLOAD_FILE_BYTES`. |

---

### 3.3 Module 3 — `platodoom/channels.py` (EDIT — Backward-Compatible Flat + Structured `refs/voices/`)
Exact 5 targeted edits preserving 100% existing MiniMax-H3 behavior and zero `head_object()` calls during listing:

1. **`inspect_voice_audio_payload()` (`L6155-L6194`):**
   - Add optional keyword-only duration bounds with defaults preserving existing MiniMax-H3 semantics verbatim:
     `min_duration_sec: float = MIN_VOICE_DURATION_SEC` (`2.0`), `max_duration_sec: float = MAX_VOICE_DURATION_SEC` (`15.0`), `tolerance_sec: float = VOICE_DURATION_TOLERANCE_SEC` (`0.25`).
   - Allows `voice_studio.py` to reuse the exact magic-byte/ffprobe validator for `3.0–30.0s` Voice Studio uploads with zero duplicated parsing code.
2. **`clean_voice_label()` (`L2574-L2590`):**
   - Precedence order:
     1. `ref.get("voice_label")`
     2. `ref.get("display_name")`
     3. `ref.get("label")` (unless generic `voice N` / `audio N`)
     4. If `object_path` matches `^refs/voices/([^/]+)/master_ref\.wav$` OR (`fname.lower() == "master_ref.wav"` and `ref.get("voice_id")`): humanize `<voice_id>` (`_` / `-` -> spaces), preventing every structured voice from degrading to `"master ref"`.
     5. Existing basename stem fallback for flat files.
3. **`_extract_canonical_ref_coords()` (`L1546-L1606`) & `ChannelGCSStore._collect_object_path_from_ref()` (`L10415-L10430`):**
   - Preserve explicit `refs/voices/<voice_id>/master_ref.wav` paths verbatim (already works for `object_path`, `gcs_uri`, and URL-encoded `id`).
   - When `object_path` is omitted and `default_gcs_prefix.rstrip("/") == "refs/voices"`: if `voice_id` matches `^[a-z0-9][a-z0-9_-]{1,63}$` AND (`ref.get("structured") is True` OR `name.lower() == "master_ref.wav"` OR (`not name` and not generic `voice_\d+`)), reconstruct `refs/voices/<voice_id>/master_ref.wav` (and set `name = name or "master_ref.wav"`). Legacy flat dicts like `{"voice_id": "voice_1", "name": "knight_voice.wav"}` continue reconstructing `refs/voices/knight_voice.wav`.
4. **`ChannelGCSStore._item_from_gcs_ref_meta()` (`L9703-L9816`):**
   - Add optional keyword-only parameters `structured_voice_id: Optional[str] = None`, `voice_meta: Optional[Mapping[str, Any]] = None`, `voice_sidecars: Optional[Mapping[str, Any]] = None`.
   - For `category == "voices"`:
     - Flat file (`structured_voice_id is None`): sets `item["structured"] = False` alongside all existing keys (100% backward compatible).
     - Structured voice (`structured_voice_id` set): populates `structured=True`, `voice_id`, `display_name`, `voice_label` (from `voice_meta.display_name` -> `custom_md.display_name` -> humanized `voice_id`), `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `meta_object_path`, `raw_upload_object_path`, `qwen_prompt_object_path`, overriding `duration_sec`/`sample_rate` from authoritative `voice_meta` when present.
5. **`ChannelGCSStore.list_reference_files()` (`L9818-L9902`):**
   - For `cat == "voices"`:
     - Partition listed items under `refs/voices/` into:
       - **Flat (`len(parts) == 3`):** Keep ONLY items whose extension is in `_EXTENDED_VOICE_AUDIO_EXTS` (ignoring hidden/non-audio artifacts) -> emit via `_item_from_gcs_ref_meta(..., category="voices")`.
       - **Structured (`len(parts) >= 4`):** Group by `voice_id = parts[2]`. Identify `master_ref.wav` (`parts[3].lower() == "master_ref.wav"` and `len(parts) == 4`), `voice_meta.json`, `raw_upload.*`, `qwen_prompt_1b7.pt` / `qwen_prompt_0b6.pt`, and `lora/lora_weights.safetensors` + `lora/lora_config.json`.
     - **Sidecar Suppression:** NEVER emit `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, or `lora/*` as standalone voice items. Ignore orphan folders lacking `master_ref.wav`.
     - **Zero `head_object()` Guarantee:** Hydrate existing `voice_meta.json` objects via bounded `ThreadPoolExecutor(max_workers=8)` calling `gcs.get_json(meta_path, default=None)` ONLY when structured `voice_meta.json` paths were discovered in the listing (`0` extra RTTs on flat-only buckets, **`0` `head_object()` calls ever**, preserving `tests/test_fs028_visual_styles_and_zero_lora.py:945`).

---

### 3.4 Module 4 — `platodoom/films_colab.py` (EDIT — Isolated Voice Studio Staging & Auto-Run)
Append a strictly isolated section paralleling the proven Image Studio section (`L4125-L5314`) with **zero shared mutable state** with MiniMax (`_AUTORUN_STATE`), Batch (`_BATCH_AUTORUN_STATE`), or Image Studio (`_IMAGE_STUDIO_AUTORUN_STATE`):

- **Constants:**
  - `VOICE_STUDIO_NOTEBOOK_NAME = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BACKING_NOTEBOOK = "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BROWSER_PROFILE_SLUG = "films_voice_studio"`
  - `VOICE_STUDIO_GCS_LAUNCHER_PATH = "voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`
  - `DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN = 30` (`5..180`), `DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC = 28800` (`60..86400`), `DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING = False`, `DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE = True`
- **Isolated State Globals:** `_VOICE_STUDIO_AUTORUN_LOCK`, `_VOICE_STUDIO_CANCEL_EVENT`, `_VOICE_STUDIO_WORKER_THREAD`, `_VOICE_STUDIO_AUTORUN_STATE`.
- **Discrete Functions (Exact Contracts):**
  1. `generate_voice_studio_session_id() -> str`: `voc_sess_<YYYYMMDD_HHMMSS>_<hex6>`.
  2. `validate_voice_studio_session_params(*, idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True) -> Tuple[int, int, bool, bool]`: Fail-fast `FilmsValidationError` (`INVALID_IDLE_TIMEOUT`, `INVALID_SESSION_SOFT_LIMIT`, `INVALID_LORA_FLAG`, `INVALID_VOXCPM_OPTIMIZE`).
  3. `build_configured_voice_studio_notebook_dict(*, gcs_bucket, gcs_project_id=DEFAULT_GCS_PROJECT_ID, session_id, idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True, repo_dir=None, env=None) -> Tuple[Dict[str, Any], str, str]`:
     - Loads template via `_resolve_notebook_template_path(VOICE_STUDIO_BACKING_NOTEBOOK, repo_dir=repo_dir, env=env)`, deep-copies in memory (zero disk mutation).
     - Stamps all **6 required `#@param` fields**: `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING` (raising `NOTEBOOK_STAMP_FAILED` if any of the 6 is missing), plus optional `VOXCPM_OPTIMIZE` if present in template.
     - Enforces `_assert_notebook_has_no_hardcoded_secrets(nb, nb_name)` (`NOTEBOOK_SECRET_LEAK`).
     - Preserves/sets `metadata.accelerator="GPU"`, `metadata.colab.name=VOICE_STUDIO_NOTEBOOK_NAME`, `metadata.colab.gpuType` defaulting to `"L4"` (recommended default per FS-041 §2.1).
  4. `resolve_staged_voice_studio_notebook_path(filename=VOICE_STUDIO_NOTEBOOK_NAME, *, env=None) -> Path`: Strictly validates filename (no `/`, `\`, `..`, control chars; `.ipynb` suffix) -> `<PLATODOOM_HOME>/staged_notebooks/voice_studio/<filename>`.
  5. `write_local_configured_voice_studio_notebook(notebook_obj, *, filename=VOICE_STUDIO_NOTEBOOK_NAME, env=None) -> Path`: Atomic `0o600` write inside `0o700` dirs (`os.open(..., 0o600)` + `fsync` + `os.replace`).
  6. `stage_voice_studio_colab_notebook(gcs, *, session_id=None, idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True, sync_to_drive=False, drive_sync_fn=None, config=None, repo_dir=None, env=None) -> Dict[str, Any]`:
     - Writes local `0o600` staged notebook, uploads to `VOICE_STUDIO_GCS_LAUNCHER_PATH`, emits `download_url = f"/api/voice-studio/notebook/{quote(nb_name, safe='')}"`.
     - When `sync_to_drive=True` (`open_tab`): syncs `.ipynb` shell to Drive `PLATODOOM_COLAB_LAUNCHERS/` via `_build_drive_launcher_filename(nb_name, "voice_studio", sid)` and `drive_sync_fn or sync_notebook_shell_to_drive`, failing fast on `401 DRIVE_AUTH_REQUIRED` and rejecting `#create=true` (`DRIVE_NOTEBOOK_SYNC_FAILED`).
  7. `parse_voice_studio_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]`: Parses latest valid JSON after `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:`.
  8. `get_voice_studio_colab_autorun_status() -> Dict[str, Any]` & `_update_voice_studio_autorun_state(run_id: str, **updates) -> bool`.
  9. `stop_voice_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]`: Stops ONLY `_VOICE_STUDIO_WORKER_THREAD` (never MiniMax/Batch/Image Studio).
  10. `_run_selenium_colab_voice_studio_worker(...) -> Dict[str, Any]`: Uses isolated `session_slug="films_voice_studio"` and enforces **Receipt-First Unassign Handling** (`parse_voice_studio_receipt_from_output()` executes strictly BEFORE `dialogErrors` so `google.colab.runtime.unassign()` transitions cleanly to `state="offline"`, `ok=True`, `error=None`).
  11. `launch_voice_studio_on_colab(gcs, *, mode="open_tab", ...) -> Dict[str, Any]`: Supports `open_tab` (Drive shell sync) and `autorun` (isolated `films_voice_studio` Selenium profile, zero Drive API calls).

---

### 3.5 Module 5 — `platodoom/bundle.py`, `bin/platodoom.mjs` & 6 Manifest-Count Tests (`180 -> 181`)
- Insert `"platodoom/voice_studio.py"` in exact alphabetical order (between `"platodoom/visual_styles.py"` and `"platodoom/watermark.py"`) in BOTH:
  - `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, line ~174)
  - `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`, line ~162)
- **Part 1 Guard:** Do **NOT** add `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` to `RUNTIME_BUNDLE_MANIFEST` or `package.json` in Part 1 because `compute_bundle_digest()` and `computeSourceDigest()` verify disk existence of every manifest entry (deferred to Part 2 when that `.ipynb` is created).
- Update hardcoded `180 -> 181` assertions in all 6 existing tests:
  1. `tests/test_fs015_local_control_plane.py:130`
  2. `tests/test_fs026_part1_afk_foundation.py:1432`
  3. `tests/test_fs026_part2_afk_factory_e2e.py:704`
  4. `tests/test_fs032_part1_manual_colab_launch.py:440`
  5. `tests/test_fs032_part2_engine_native_sizing.py:310`
  6. `tests/test_fs037_part1_image_studio_engine.py:1562`

---

### 3.6 Module 6 — `tests/test_fs041_part1_voice_studio_contracts_and_store.py` (NEW Comprehensive Verification Suite)
Use a real loopback HTTP fake GCS server (matching `tests/test_fs037_part1_image_studio_engine.py`) with generation-checked `ifGenerationMatch` OCC CAS, `rewriteTo` copy, `head_object` call counter, and `delete_object`:
1. **Cold Import & Zero Heavy Eager Imports:** Subprocess benchmark asserting `import platodoom.voice_studio` completes in `<= 500 ms` and `sys.modules` contains zero `torch`, `transformers`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `numpy`, `PIL`, `selenium`, or `yaml`.
2. **Colab GPU Tier & Dependency Coexistence Gates (EC-01..EC-04, EC-15):** CPU/low-VRAM `INSUFFICIENT_GPU_VRAM`, `< 25 GiB` `INSUFFICIENT_NVME_SPACE`, T4 `INSUFFICIENT_VRAM_FOR_LORA`, L4 `INSUFFICIENT_VRAM_FOR_FULL_SFT`, `torch 2.16.0` -> `UNSUPPORTED_TORCH_VERSION`, `transformers 5.0.0` -> `TRANSFORMERS_VERSION_CONFLICT`, `accelerate != 1.12.0` -> `ACCELERATE_VERSION_CONFLICT`, `voxcpm_has_seed=False` -> `OUTDATED_VOXCPM_BUILD`, `voxcpm_denoiser_loaded=True` -> `VOXCPM_DENOISER_FORBIDDEN`, `gcc_available=False` -> `effective_voxcpm_optimize=False` with warning.
3. **VoxCPM2 Modes 1/2/3 & Sanitization (EC-04..EC-06, EC-12):** Mode 1 `(control)text` zero-space formatting + inner ASCII/full-width `()（）` stripping + whitespace collapsing; Mode 2 controllable clone with/without control; Mode 3 ultimate clone plain text + same-WAV check; `INVALID_VOXCPM_MODE_CONFLICT` when `control` + `prompt_wav_path`/`prompt_text` combined; `normalize=True` rejected with `control`/tags/phonemes (`VOXCPM_NORMALIZE_UNSAFE`); `load_denoiser=True`/`denoise=True` rejected; all 11 case-sensitive inline tags accepted & wrong-case/unknown rejected (`INVALID_VOXCPM_INLINE_TAG`); `cfg_value`, `inference_timesteps`, `prefix + max_len < 8192` overflow; sentence chunking `1..3` sentences & `< 1s` short-word warning.
4. **VoxCPM2 LoRA Manifests, YAML & Hot-Swap (EC-10, EC-11):** Valid `train.jsonl` + `val.jsonl` generation (`>= 10%` / min `2` val clips, `30–50%` `ref_audio` pairing, `[3.0, 30.0]s` clip bounds, `>= 60.0s` total); negative tests for `< 60s` (`INSUFFICIENT_LORA_AUDIO`), ALL-CAPS transcript (`INVALID_LORA_TRANSCRIPT_CASE`), `>= 0.50s` trailing silence (`EXCESSIVE_TRAILING_SILENCE`); YAML locking `sample_rate: 16000` (rejecting `48000` with `INVALID_LORA_SAMPLE_RATE`), `out_sample_rate: 48000`, `batch_size: 2`, `grad_accum_steps: 8`, `r: 32`, `alpha: 32`, `enable_lm/dit: true`, `enable_proj: false`, `distribute: true`, `hf_model_id: 'openbmb/VoxCPM2'`, parsed back cleanly with `yaml.safe_load()`; `assert_voxcpm2_lora_loaded_clean` failing fast on non-empty `skipped_keys` (`LORA_WEIGHT_MISMATCH`).
5. **Qwen3-TTS VoiceDesign & Base Contracts (EC-07..EC-09, EC-13):** All 11 languages accepted case-insensitively & dialects/unknowns rejected (`INVALID_QWEN_LANGUAGE`); `VoiceDesign` empty/`> 500` char/celebrity `instruct` rejected (`MISSING_VOICE_DESIGN_INSTRUCT`/`INVALID_VOICE_DESIGN_INSTRUCT`), `audition_count` `1..4`, `non_streaming_mode=True`, `max_new_tokens=2048`; `Base` non-empty `instruct` fails fast (`QWEN_BASE_INSTRUCT_UNSUPPORTED`), ICL missing `ref_text` fails fast (`MISSING_REF_TEXT_FOR_ICL`), `0b6` vs `1b7` `.pt` mismatch fails fast (`QWEN_PROMPT_MODEL_MISMATCH`), `ensure_base64_audio_data_uri` prefixes raw base64, T4 batch `> 4` fails fast (`QWEN_BATCH_SIZE_EXCEEDED`), and `qwen3_sft` / `voice_lora_train` with `engine="qwen3_tts"` fails fast (`QWEN_SFT_PROHIBITED`).
6. **GCS Voice Library, `VoiceStudioGCSStore` OCC CAS & Wipe Protection:** Real HTTP loopback fake GCS testing: `voice_studio/` registered in `CANONICAL_GCS_PREFIXES` and preserved across `wipe_all_generated_videos()`; OCC CAS session boot/heartbeat/fencing (`409 SESSION_SUPERSEDED`); `> 45s` stale worker `WORKER_LOST` reconciliation; topological `job.json -> inbox/` creation for all 4 job types; `claim_next_job`, `cancel_job` (`queued`, `running`, `cancelled`, `409 JOB_ALREADY_TERMINAL`), reverse-topological `delete_job` (leaving `refs/voices/` & `uploads/` untouched); `lock_voice_from_job` (server-side copy + `voice_meta.json` + `409 VOICE_ALREADY_EXISTS`); `save_structured_voice` / `list_voices` / `get_voice` / `update_voice_meta` / `delete_voice`; media proxy `400` traversal & `403` cross-namespace rejection.
7. **MiniMax-H3 Clip-Duration Gate (EC-14):** Exact unrounded WAV measurement (`4.85s` passes `5s`; `4.854s` fails fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` recommending `10s`/`243f`; `9.86s` fails `10s` recommending `15s`/`362f`; `14.90s` fails `15s` recommending shorter wording).
8. **Backward-Compatible `channels.py` Structured + Flat `refs/voices/`:** Mixed bucket with legacy flat `refs/voices/hero.wav` AND structured `refs/voices/sir_galahad/{master_ref.wav, voice_meta.json, raw_upload.m4a, qwen_prompt_1b7.pt, lora/lora_weights.safetensors, lora/lora_config.json}` returns exactly 2 playable voices, **zero** sidecar leakage, **zero** `head_object()` calls, clean `voice_label="Sir Galahad"` (not `"master ref"`), and passes `normalize_voice_references()` + `validate_episode_assets_on_gcs()`.
9. **`films_colab.py` Voice Studio 6-Param Stamping, Drive Sync & Isolated Auto-Run:** Temp-dir mock `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` proving all 6 `@param`s stamped cleanly without mutating template, `NOTEBOOK_SECRET_LEAK` rejection, `0o600` atomic write, GCS launcher upload, Drive sync `open_tab` + `401 DRIVE_AUTH_REQUIRED` fail-fast (never `#create=true`), receipt-first unassign (`state="offline"`, `ok=True`, `error=None`), and zero state collision with `_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, or `_IMAGE_STUDIO_AUTORUN_STATE`.
10. **Bundle Parity (`181` Entries):** Exact list equality between `platodoom/bundle.py` and `bin/platodoom.mjs`, `"platodoom/voice_studio.py"` present, every manifest entry exists on disk, `compute_bundle_digest()` succeeds.

---

## 4. Module Dependency Graph & Execution DAG

### 4.1 Acyclic Runtime Import Graph (Enforcing `<= 500 ms` Cold Boot)
```mermaid
flowchart LR
    cfg["platodoom/config.py"]
    gcs["platodoom/gcs_storage.py\n(+ voice_studio/ prefix)"]
    films["platodoom/films.py\n(Read-only: FilmsError,\nsanitize_reference_filename)"]
    ch["platodoom/channels.py\n(+ flat/structured refs/voices/)"]
    fc["platodoom/films_colab.py\n(+ Voice Studio staging & Auto-Run)"]
    vs["platodoom/voice_studio.py\n(NEW Pure-Stdlib Engine & Store)"]
    bun["platodoom/bundle.py +\nbin/platodoom.mjs"]

    gcs --> cfg
    ch --> cfg
    ch --> films
    ch -. "lazy import" .-> gcs
    fc --> ch
    fc --> films
    vs --> ch
    vs --> films
    vs --> gcs
    vs -. "lazy import\n(session/boot/shutdown only)" .-> fc
    bun --> cfg
```

**Cycle Guarantee:** `platodoom/films_colab.py` MUST NEVER import `platodoom/voice_studio.py` (neither eagerly nor lazily). All Colab session parameter constants (`DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN`, etc.) live cleanly inside `platodoom/films_colab.py`, and `platodoom/voice_studio.py` lazy-imports `platodoom.films_colab` strictly inside `VoiceStudioGCSStore.{get_session_status, boot_session, request_shutdown}` — exact parity with `platodoom/image_studio.py`.

### 4.2 Stage 3 Implementation Execution DAG (`architecture-implementer`)
```mermaid
flowchart TD
    W1["Wave 1 (Sequential Foundation)\nT1: platodoom/gcs_storage.py\n(3-line voice_studio/ prefix + wipe protection)"]
    W2A["Wave 2A (Parallelizable)\nT2: platodoom/channels.py\n(inspect_voice_audio_payload bounds,\nstructured/flat refs/voices/ listing & labels)"]
    W2B["Wave 2B (Parallelizable)\nT3: platodoom/films_colab.py\n(Voice Studio 6-param staging, Drive sync,\nisolated films_voice_studio Auto-Run)"]
    W3["Wave 3 (Sequential Core)\nT4: platodoom/voice_studio.py\n(VoxCPM2 + Qwen3-TTS + LoRA + Clip Gate +\nVoice Library + VoiceStudioGCSStore)"]
    W4["Wave 4 (Sequential Packaging)\nT5: platodoom/bundle.py + bin/platodoom.mjs\n+ 6 manifest-count test updates (180 -> 181)"]
    W5["Wave 5 (Verification & Regression Gate)\nT6: tests/test_fs041_part1_voice_studio_contracts_and_store.py\n+ full pytest & cold-import verification"]

    W1 --> W2A
    W1 --> W2B
    W2A --> W3
    W2B --> W3
    W3 --> W4
    W4 --> W5
```

| Wave | Execution Mode | Task & Target Files | Hard Dependency | Exit Criterion |
|---|---|---|---|---|
| **Wave 1** | Sequential | **T1:** Add `"voice_studio/"` to `CANONICAL_GCS_PREFIXES`, `protected_prefixes`, and `_audit_preserved_counts()` in `platodoom/gcs_storage.py`. | None | `validate_gcs_object_path("voice_studio/session/active.json")` succeeds; `_is_safe_wipe_target("voice_studio/jobs/x/job.json")` is `False`. |
| **Wave 2** | Parallelizable (independent modules) | **T2:** Upgrade `platodoom/channels.py` (`inspect_voice_audio_payload`, `clean_voice_label`, `_extract_canonical_ref_coords`, `_collect_object_path_from_ref`, `_item_from_gcs_ref_meta`, `list_reference_files`).<br>**T3:** Add isolated Voice Studio staging, Drive sync, receipt parser, and `films_voice_studio` Selenium Auto-Run section to `platodoom/films_colab.py`. | T1 | `channels.py` lists mixed flat+structured voices with `0` `head_object()` calls; `films_colab.py` stages 6-param template cleanly with isolated globals. |
| **Wave 3** | Sequential | **T4:** Create `platodoom/voice_studio.py` implementing all Sections A–G (§3.2). | T1, T2, T3 | Cold import `<= 500 ms` with zero heavy eager imports; all domain validators and `VoiceStudioGCSStore` methods complete. |
| **Wave 4** | Sequential | **T5:** Register `"platodoom/voice_studio.py"` in `platodoom/bundle.py` & `bin/platodoom.mjs` (`180 -> 181`) and update the 6 hardcoded manifest-count tests. | T4 | `compute_bundle_digest()` succeeds; Python & `.mjs` manifests are byte-for-byte identical (`181` entries, all on disk). |
| **Wave 5** | Sequential Gate | **T6:** Create `tests/test_fs041_part1_voice_studio_contracts_and_store.py` and run full verification + regression suite. | T5 | 100% tests pass, cold import `<= 500 ms`, `git diff --stat` confirms zero out-of-scope edits. |

---

## 5. Measurable `{correct required outputs}` & Stage 3 Verification Gate

Part 1 implementation is **`{sufficient}`** ONLY when ALL of the following objectively measurable checks pass in the Stage 3 workspace:

1. **New Part 1 Test Suite Passes 100%:**
   ```bash
   python3 -m pytest tests/test_fs041_part1_voice_studio_contracts_and_store.py -v
   ```
2. **Zero Regressions Across Existing Affected & Adjacent Suites:**
   ```bash
   python3 -m pytest \
     tests/test_colab_drive_notebook_sync.py \
     tests/test_fs031_per_clip_dialogue_controls.py \
     tests/test_fs028_visual_styles_and_zero_lora.py \
     tests/test_fs033_wipe_and_metadata.py \
     tests/test_fs015_local_control_plane.py \
     tests/test_fs026_part1_afk_foundation.py \
     tests/test_fs026_part2_afk_factory_e2e.py \
     tests/test_fs032_part1_manual_colab_launch.py \
     tests/test_fs032_part2_engine_native_sizing.py \
     tests/test_fs037_part1_image_studio_engine.py -q
   ```
3. **Cold-Import Latency & Zero Heavy Imports Subprocess Proof (`<= 500 ms`):**
   ```bash
   python3 -c 'import sys, time; t0=time.perf_counter(); import platodoom.voice_studio; ms=(time.perf_counter()-t0)*1000; bad=[m for m in ("torch","transformers","voxcpm","qwen_tts","librosa","soundfile","numpy","scipy","PIL","selenium","yaml") if m in sys.modules]; print(f"import_ms={ms:.2f} bad={bad}"); assert ms <= 500.0 and not bad'
   ```
4. **Bundle Digest & Node/Python Manifest Parity (`181` Entries, All On Disk):**
   ```bash
   python3 -c 'from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST, compute_bundle_digest; assert len(RUNTIME_BUNDLE_MANIFEST) == 181; assert "platodoom/voice_studio.py" in RUNTIME_BUNDLE_MANIFEST; assert "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb" not in RUNTIME_BUNDLE_MANIFEST; print("digest=", compute_bundle_digest())'
   ```
5. **Strict Scope Audit (`git diff --stat`):**
   - Modified/created files are strictly confined to:
     - `platodoom/voice_studio.py` (new)
     - `platodoom/gcs_storage.py` (3-line additive `"voice_studio/"` registration only)
     - `platodoom/channels.py` (structured/flat `refs/voices/` compatibility + optional duration kwargs)
     - `platodoom/films_colab.py` (isolated Voice Studio staging & Auto-Run section)
     - `platodoom/bundle.py` & `bin/platodoom.mjs` (`180 -> 181`)
     - `tests/test_fs041_part1_voice_studio_contracts_and_store.py` (new) + the 6 hardcoded manifest-count tests (`180 -> 181`).
   - Zero edits to `platodoom/films.py`, `notebooks/`, `package.json`, `platodoom/image_studio.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, or `.sandcastle/`.

