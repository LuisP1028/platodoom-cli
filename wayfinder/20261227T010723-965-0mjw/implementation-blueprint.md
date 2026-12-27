# Implementation Blueprint (Auto-Bridged Stage 2 for FS-041 Part 3 Run `20261227T010723-965-0mjw`)

## FS-041 PART 3 OF 3 Governance, Local Studio API, UI Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Keep the local Mac strictly lightweight (`<= 200 MiB` resident memory, `0` local ML model imports); enforce fail-fast HTTP `400`/`409` responses matching every FS-041 error code (`INVALID_VOXCPM_MODE_CONFLICT`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `INVALID_QWEN_LANGUAGE`, `INVALID_VOICE_DESIGN_INSTRUCT`, `MISSING_REF_TEXT_FOR_ICL`, `QWEN_SFT_PROHIBITED`, `DIALOGUE_EXCEEDS_CLIP_DURATION`, `INSUFFICIENT_LORA_AUDIO`).
- **STRICT PART 3 SCOPE ONLY (Builds on Merged Part 1 & Part 2):**
  - **IN SCOPE (`platodoom/films.py` + Part 3 verification suites):**
    1. **Loopback `/api/voice-studio/*` HTTP API Routes (`platodoom/films.py`):**
       - Inherit `127.0.0.1` loopback + session cookie + `X-Platodoom-CSRF` on all mutating routes.
       - `GET /api/voice-studio/status`: active Colab Voice Studio session state, GPU tier (`t4_fp16_infer_only` / `l4_bf16_lora` / `a100_bf16_full`), active engine, LoRA training availability, and queue summary.
       - `POST /api/voice-studio/session/boot` & `POST /api/voice-studio/session/shutdown`: launch/stop `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` via `films_colab.py` (with `idle_timeout_min` and `enable_lora_training` controls).
       - `GET /api/voice-studio/voices` & backward-compatible `GET /api/files?include_voices=1`: list BOTH legacy flat `refs/voices/*.wav` and structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json` (`origin`, `language`, `ref_text`, `has_lora`, `default_character_ref`, `cleanup_applied`, `duration_sec`).
       - `POST /api/voice-studio/jobs`, `GET /api/voice-studio/jobs`, `POST /api/voice-studio/jobs/<job_id>/cancel`: enqueue/poll/cancel `voice_design`, `voice_cleanup`, `voice_synthesize`, and `voice_lora_train` jobs via `VoiceStudioGCSStore`, validating all VoxCPM2 & Qwen3-TTS inputs fail-fast BEFORE writing to GCS.
       - `POST /api/voice-studio/voices/<voice_id>/lock`: promote a winning audition take (`1..4`) or cleaned recording into `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json`, optionally linking `default_character_ref` (`refs/people/<file>`).
       - Audio preview route streaming GCS WAV outputs cleanly for inline `<audio controls>` playback in the browser.
    2. **Utility-Only `Voice Studio` Tab & Cast Auto-Selection in `platodoom/films.py`:**
       - Top Colab Session Bar showing GPU tier, active engine, `Enable LoRA` toggle, Boot/Shutdown buttons.
       - **Create Voice from Text (Audition -> Lock):** Engine selector (`Qwen3-TTS 1.7B-VoiceDesign` | `VoxCPM2 Voice Design`), explicit 11-language dropdown (for Qwen3-TTS), `<= 500` char counter + Alibaba 5-part formula hint & `without laughing` helper, audition count (`1..4`), inline audio players for each take, and 1-click **Lock Voice to Character**.
       - **Clone & Clean Real Voice + Own-Voice LoRA:** Raw audio upload -> Colab audio hygiene cleanup job (`python-audio-separator` + `DeepFilterNet` + `FFmpeg`) -> editable verbatim `ref_text` -> optional **Train VoxCPM2 LoRA** panel (5–10 min clean clips, `>= 60s` client + server guard, clearly disabled with explanation on T4 `16 GiB`, zero Qwen3-TTS SFT option).
       - **Voice Line Synthesis & Clip-Duration Preview:** Select locked voice, choose **`VoxCPM2 Ultimate Cloning`** (default max likeness — hides/disables mood cue so `INVALID_VOXCPM_MODE_CONFLICT` cannot occur accidentally), **`VoxCPM2 Controllable Cloning`** (enables acting/mood cue `(whispering, faster)`), or **`Qwen3-TTS 1.7B-Base`** (hides/disables `instruct` with clear tooltip), plus target MiniMax-H3 clip window (`5s` / `10s` / `15s`) displaying live duration fit vs overflow warning.
       - **Default Character Voice Binding:** In `{Custom Clip Builder}`, when a character with a linked `default_character_ref` voice is attached, surface/pre-select that character's voice cleanly while still allowing operator per-clip override.
       - Preserve `Reference Library`, `Channels Studio`, and `Image Studio` tabs 100% untouched with zero regressions.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT re-architect `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, or `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`; do NOT edit `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{1,2}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` edits and Part 3 verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py` (`node --check`); write and run comprehensive `pytest` suites (`tests/test_fs041_part3_voice_studio_api_and_ui.py` covering all `/api/voice-studio/*` routes, CSRF enforcement, fail-fast HTTP 400 error codes, structured + legacy flat `refs/voices/` discovery, audition-to-lock flow, default character voice binding, clip-duration overflow response, and local Mac `< 200 MiB` zero-ML-import check); re-run `tests/test_fs041_part1_voice_studio_contracts_and_store.py`, `tests/test_fs041_part2_colab_voice_notebook.py`, and `tests/test_fs034_studio_declutter_and_previews.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): `Voice Studio` tab navigation, `Qwen3-TTS VoiceDesign` vs `VoxCPM2` mode switching, `<= 500` char counter, `Ultimate` vs `Controllable` vs `Qwen3-TTS Base` control guards, audition-to-lock UI, structured + flat voice cards, and untouched `Channels Studio` / `Image Studio` / `Reference Library` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_041.md`
- Primary-Source Research Notes: `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`
- Primary-Source Research Notes: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T010723-965-0mjw/refined-specification.md`, `wayfinder/20261227T010723-965-0mjw/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T010723-965-0mjw/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Design & Execution DAG — FS-041 Part 3 of 3

**Run ID:** `20261227T010723-965-0mjw`  
**Owner:** `architecture-planner` (sole Stage 2 planner; unified plan for single-owner Stage 3 `architecture-implementer`)  
**Target Branch:** `agent/plan-20261227T010723-965-0mjw`  
**Authoritative Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T010723-965-0mjw/wayfinder/20261227T010723-965-0mjw/refined-specification.md) (FS-041 Part 3 Governance + Seed `functional_specification_041.md`)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T010723-965-0mjw/wayfinder/20261227T010723-965-0mjw/codebase-map.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T010723-965-0mjw/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`)

---

## 1. Architectural Governance, First-Principles Modeling & Scope Lock

### 1.1 Physical & Operational Budget Model (Local Apple M1 `8 GiB` Host)
All heavy neural inference (`openbmb/VoxCPM2`, `Qwen/Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base}`), AI audio dereverb/denoise (`python-audio-separator` + `DeepFilterNet`), and `VoxCPM2` LoRA training execute exclusively on Google Colab GPU via merged Part 2 (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`). Part 3 runs strictly on the local Mac loopback server (`127.0.0.1`) and browser:

| Budget Dimension | Quantitative Target | Architectural Enforcement Mechanism |
|---|---|---|
| **Local Resident Memory (RSS)** | **`<= 200 MiB`** (`0` ML/SDK eager imports) | Lazy-import `platodoom.voice_studio` and `platodoom.films_colab` strictly inside route/store methods (never at top of `platodoom/films.py`). Stream audio previews via `FilmsGCSStore.open_range_stream` (`64 KiB` chunk buffer) instead of buffering `25–50 MiB` WAVs in RAM. Stream uploads to `0o600` temp files via `_stream_upload_to_temp_files`. |
| **CLI / Server Cold Boot** | **`<= 500 ms`** (`platodoom films voice --no-open --json`) | Zero remote GCS/Colab/ML calls at module import or `FilmsLocalServer.__init__`; `self._voice_studio_store` initialized lazily on first `/api/voice-studio/*` call. |
| **Fail-Fast Validation Cost** | **`0` GCS write RTTs** on any invalid job/voice payload | Validate all VoxCPM2, Qwen3-TTS, Audio Cleanup, LoRA, Clip-Duration, and T4 VRAM guards **before** committing `job.json`, `inbox/<job_id>.json`, or `refs/voices/<voice_id>/*`. |
| **Voice Library Read Complexity** | **`O(1)` GCS `LIST` calls, `0` `HEAD` calls** | Reuse `VoiceStudioGCSStore.list_voices()` -> `ChannelGCSStore.list_reference_files(category="voices", include_voices=True)` single-list pass (no N+1 `head_object` loops). |
| **Polling Network Overhead** | `<= 1` lightweight `GET` / `3s` (status) & `2s` (active job) **only while Voice Studio tab is active** | `pauseVoiceStudioPolling()` clears all timers immediately on tab switch away from `voice`; zero background polling while on `Reference Library`, `Channels Studio`, or `Image Studio`. |

### 1.2 Strict Scope & File Ownership Boundaries
| Category | Files | Ownership / Rule |
|---|---|---|
| **Primary Edit Target** | `platodoom/films.py` | Mode registry, CLI (`platodoom films voice`), `FilmsLocalServer` store/lifecycle/media streaming/structured-voice deletion fix, `/api/voice-studio/*` loopback HTTP API, 4th top-level `Voice Studio` UI tab, and backward-compatible structured/flat voice + default character binding UX in existing tabs. |
| **Secondary Ergonomics Target** | `platodoom/session.py` | Add `/films voice` REPL action + update `/help` line (mirrors FS-037 Part 2 `/films image`). |
| **Test & Verification Targets** | `tests/test_fs041_part3_voice_studio_api_and_ui.py` (new)<br>`tests/test_fs037_part2_films_api_and_ui.py` (3 pinned assertions at L117, L122, L182) | Full loopback API, security/CSRF, fail-fast HTTP `400`/`409` error codes, structured+flat discovery, audition-to-lock, default character binding, clip-duration overflow, RSS/zero-ML-import subprocess check, and live Playwright verification. |
| **FROZEN / REUSE-ONLY (DO NOT MODIFY)** | `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `platodoom/gcs_storage.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/` | Reuse existing public APIs verbatim. **Do NOT create any new `platodoom/*.py` module** so the 182-entry `RUNTIME_BUNDLE_MANIFEST` parity between `platodoom/bundle.py` and `bin/platodoom.mjs` remains 100% intact. |

### 1.3 Empirically Verified Architectural Reconciliations (Preventing Implementation Traps)
Direct inspection of merged Part 1 (`platodoom/voice_studio.py`), Part 2 (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`), and `platodoom/films.py` surfaced **five critical root-cause nuances** resolved explicitly in this architecture:

1. **GPU Tier Vocabulary Bridge (`t4`/`l4`/`a100_h100` <-> `t4_fp16_infer_only`/`l4_bf16_lora`/`a100_bf16_full`):**
   - Part 1 (`classify_colab_gpu_tier` at `voice_studio.py:437`) and Part 2 (`Voice_Studio_VoxCPM2_Qwen3TTS.ipynb:795-821`) emit short `session.gpu_tier` values `"t4"`, `"l4"`, `"a100_h100"` plus `session.details.allow_lora` and `session.gpu_vram_gib`.
   - Part 3 Governance specifies descriptive GPU tiers `t4_fp16_infer_only` / `l4_bf16_lora` / `a100_bf16_full` plus LoRA availability and queue summary on `GET /api/voice-studio/status`.
   - **Resolution:** Keep `res["session"]` 100% unmodified for Part 1/2 parity, and derive deterministic top-level fields on `GET /api/voice-studio/status` via `_normalize_voice_studio_gpu_status(res)`: `gpu_tier` (`"t4_fp16_infer_only"` | `"l4_bf16_lora"` | `"a100_bf16_full"` | `None`), `gpu_tier_short` (`"t4"` | `"l4"` | `"a100_h100"` | `None`), `gpu_name`, `gpu_vram_gib`, `active_engine`, `lora_training_available` (`bool`), `lora_unavailable_reason` (`Optional[str]`), and `queue_summary` (`{inbox_count, active_job_id, is_busy}`).
2. **Voice Lock Route Parity (`/voices/<voice_id>/lock` + `/jobs/<job_id>/lock-voice`):**
   - `refined-specification.md` specifies `POST /api/voice-studio/voices/<voice_id>/lock`; `codebase-map.md` notes `POST /api/voice-studio/jobs/<job_id>/lock-voice` (mirroring Image Studio `/jobs/<id>/promote`).
   - **Resolution:** Implement ONE shared handler (`FilmsLocalServer._lock_voice_from_job_enriched(...)`) exposed on **both** `POST /api/voice-studio/voices/<voice_id>/lock` (primary canonical route called by the Studio UI) and `POST /api/voice-studio/jobs/<job_id>/lock-voice` (exact-parity alias). Reject mismatched `voice_id` between URL and JSON body fail-fast with `400 INVALID_VOICE_ID`.
3. **Media Streaming Cap & HTML5 `<audio controls>` Range Scrubbing:**
   - `VoiceStudioGCSStore.upload_raw_voice_audio(..., purpose="long_raw_for_slicing")` permits up to `50 MiB` (`MAX_AUDIO_UPLOAD_BYTES`), whereas `VoiceStudioGCSStore.read_media_bytes()` caps reads at `25 MiB` (`MAX_UPLOAD_FILE_BYTES`) and loads full bytes into RAM.
   - **Resolution:** `GET|HEAD /api/voice-studio/media?path=...` validates scope via `validate_voice_media_proxy_path(raw_path)` (`400 INVALID_MEDIA_PATH` / `403 FORBIDDEN_MEDIA_PATH`) and streams directly via `FilmsLocalServer._stream_voice_studio_media_to_handler(...)` -> `FilmsGCSStore.open_range_stream(...)`, delivering `64 KiB` chunked RFC 9110 `200` / `206 Partial Content` / `416` seeking, optional `download=1` `Content-Disposition: attachment`, and full `50 MiB` preview support within `<= 200 MiB` local RAM.
4. **Root-Cause Deletion Bug for Structured Voices (`_delete_gcs_reference`):**
   - `FilmsLocalServer._delete_gcs_reference(encoded_id)` (`films.py:21134`) deletes only a single GCS object, which would orphan `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, and `lora/*` when a user deletes a structured voice from `Reference Library -> Voices` or `Channels Studio`.
   - **Resolution:** Detect `^refs/voices/([a-z0-9][a-z0-9_-]{1,63})/master_ref\.wav$` inside `_delete_gcs_reference()` and delegate to `self._get_voice_studio_store().delete_voice(obj_path)` (reverse-topological folder cleanup: `voice_meta.json` -> sidecars -> `master_ref.wav`).
5. **Pre-Enqueue T4 LoRA Gate & `use_lora` Hydration in `POST /api/voice-studio/jobs`:**
   - `VoiceStudioGCSStore.create_job()` hydrates `prompt_text`/`ref_text` from `voice_meta.json`, but does **not** automatically inject live-session T4 VRAM into LoRA requests or auto-hydrate `lora_gcs_prefix` from `use_lora: true`.
   - **Resolution:** In `POST /api/voice-studio/jobs`, before calling `store.create_job(job_payload)`:
     - If `job_type` is `voice_lora_train` / `voxcpm2_lora_train` and `gpu_vram_gib` is omitted, inspect `store.get_session_status(reconcile_stale_jobs=False)`: if `is_live` and active GPU is T4 (`< 21.0 GiB` or tier `"t4"`), fail fast with HTTP `400 INSUFFICIENT_VRAM_FOR_LORA` (zero GCS writes). If session is offline, allow queuing cleanly (notebook enforces VRAM gate on claim).
     - If `use_lora is True` (boolean) on `voice_synthesize` (`voxcpm2`) without explicit `lora_gcs_prefix`, resolve `voice_id`'s voice entry via `store.get_voice(voice_id)`: if `has_lora` & `lora_gcs_prefix`, inject `lora_gcs_prefix`; else fail fast with `400 LORA_NOT_AVAILABLE`.

---

## 2. System Architecture, Dataflow & Project Logic

### 2.1 End-to-End Runtime Dataflow Diagram

```mermaid
flowchart LR
    subgraph LocalMac["Local Mac (<= 200 MiB RSS, 0 ML Imports)"]
        CLI["CLI / REPL<br/>platodoom films voice<br/>/films voice"]
        UI["Embedded SPA (_render_studio_html)<br/>4 Tabs: Refs | Channels | Image | Voice Studio"]
        HTTP["FilmsLocalServer (127.0.0.1)<br/>_guard_api: Host + Origin + Cookie + CSRF"]
        VS["VoiceStudioGCSStore (Frozen Part 1)<br/>Pure Validators + OCC CAS Store"]
        FC["films_colab.py (Frozen Part 1)<br/>voice_studio Staging + Auto-Run"]
        CS["ChannelGCSStore (Frozen Part 1)<br/>Flat + Structured refs/voices/ List"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://bucket/)"]
        SESS["voice_studio/session/{active,control}.json"]
        UPL["voice_studio/uploads/<upload_id>/<file>"]
        QUEUE["voice_studio/jobs/<job_id>/job.json<br/>voice_studio/inbox/<job_id>.json"]
        OUTS["voice_studio/jobs/<job_id>/outputs/*.wav|.pt|lora/*"]
        VLIB["refs/voices/*.wav (legacy flat)<br/>refs/voices/<voice_id>/{master_ref.wav,voice_meta.json,lora/*}"]
    end

    subgraph Colab["Google Colab GPU Worker (Frozen Part 2)"]
        NB["Voice_Studio_VoxCPM2_Qwen3TTS.ipynb<br/>VoxCPM2 (48kHz) + Qwen3-TTS (24kHz) + Hygiene + LoRA"]
    end

    CLI -->|"launch?workspace=voice&token=..."| HTTP
    UI <-->|"JSON + Multipart + HTTP 206 Audio"| HTTP
    HTTP --> VS
    HTTP --> CS
    HTTP -->|"open_range_stream (64 KiB)"| GCS
    VS --> FC
    VS <-->|"OCC CAS + head_object + rewriteTo"| SESS
    VS <--> UPL
    VS <--> QUEUE
    VS <--> VLIB
    CS -->|"Single LIST (0 HEADs)"| VLIB
    FC -.->|"Drive Shell / Selenium / Download"| Colab
    Colab <-->|"Heartbeat + Claim FIFO + Upload Outputs"| SESS
    Colab <--> QUEUE
    Colab --> OUTS
    VS -->|"Zero-Download Server Copy (Lock Voice)"| OUTS
    OUTS -->|"copy_or_move_object -> master_ref.wav FIRST, voice_meta.json LAST"| VLIB
```

### 2.2 Detailed Core User & Data Flows

#### Flow A — Deep-Link Boot & Session Security (`127.0.0.1` Loopback)
1. Operator runs `platodoom films voice` (CLI) or `/films voice` (REPL) or clicks the `Voice Studio` tab in the Studio UI.
2. `FilmsLocalServer.build_launch_url(workspace="voice")` emits `http://127.0.0.1:<port>/launch?workspace=voice&token=<256-bit>`.
3. `GET /launch` validates `Host` and constant-time `bootstrap_token`, sets `platodoom_films_sid` (`HttpOnly; SameSite=Strict; Path=/`), and redirects `302` to `/?workspace=voice` (and `GET /auth/callback` similarly preserves `return_ws == "voice"` -> `/?auth_notice=...&workspace=voice`).
4. On SPA load, `initialWsParam === "voice"` invokes `setStudioWorkspace("voice")` -> reveals `#voiceStudioView`, highlights `#wsTabVoiceStudio`, calls `enterVoiceStudioWorkspace()` (loads `/api/voice-studio/status`, `/api/voice-studio/jobs`, `/api/voice-studio/voices`, and populates `refs/people/` for character binding; starts `3s` status poll + `2s` active-job poll only while active).
5. Every `/api/voice-studio/*` call passes through `FilmsRequestHandler._guard_api(require_csrf=method not in ("GET", "HEAD"))`: enforces loopback `Host`, `Origin`, `Sec-Fetch-Site`, `platodoom_films_sid` cookie, and `X-Platodoom-CSRF` header (`403` fail-fast on breach).

#### Flow B — Create Voice from Text (Audition `1..4` -> Lock to Character)
1. Operator chooses engine (`Qwen3-TTS 1.7B-VoiceDesign` or `VoxCPM2 Voice Design`), enters voice description (`instruct` / `control`), audition line (`6–10s` prose), language (explicit 11-enum for Qwen3), and `audition_count` (`1..4`).
2. UI runs live local validation/lint (500-char counter for Qwen3, `+ without laughing` helper, vague/celebrity checks, VoxCPM2 `()` stripping preview & 11 official inline non-verbal tag chips) and optionally invokes `POST /api/voice-studio/validate` (zero GCS writes).
3. Submit -> `POST /api/voice-studio/jobs` with `{job_type: "voice_design", engine, synthesis_mode: "voice_design", ...}` -> `VoiceStudioGCSStore.create_job()` validates fail-fast and writes `job.json` FIRST then `inbox/<job_id>.json` SECOND.
4. Active-job poll (`GET /api/voice-studio/jobs/<job_id>` every `2s`) updates progress banner until `completed`.
5. Job card renders `1..4` inline `<audio controls>` players streaming via `GET /api/voice-studio/media?path=voice_studio/jobs/<jid>/outputs/take_0X.wav` (HTTP `206` seekable).
6. Operator clicks **Lock Voice to Character** on winning take -> modal pre-populates `voice_id` slug, `display_name`, verbatim `ref_text`, `language`, optional `default_character_ref` (`refs/people/<file>` dropdown) -> `POST /api/voice-studio/voices/<voice_id>/lock` -> `VoiceStudioGCSStore.lock_voice_from_job()` performs server-side GCS `rewriteTo` copy (`master_ref.wav` FIRST, optional sidecars, `voice_meta.json` LAST) -> refreshes Voice Library AND Reference Library (`loadLibrary()`) AND Channels voice cache (`kcState.voices`).

#### Flow C — Clone & Clean Real Voice + Optional `VoxCPM2` Own-Voice LoRA
1. **Raw Upload & Audio Hygiene Cleanup:**
   - Operator drops/picks audio in `Clean & LoRA` panel -> `POST /api/voice-studio/uploads` (`purpose="clone_ref"`, `<= 25 MiB` / `3–30s`; or `purpose="long_raw_for_slicing"`, `<= 50 MiB`) -> returns `gcs_object_path` + `preview_url`.
   - Operator clicks **Clean Audio on Colab** -> `POST /api/voice-studio/jobs` (`job_type: "voice_cleanup"`, `engine: "audio_hygiene"`, `source_gcs_path`, optional `-18..-16 LUFS`, `true_peak_dbfs <= -1.5`, `highpass_hz: 80`, `lead_in_ms: 200`, `max_trailing_silence_sec: 0.35`).
   - Completed cleanup job displays cleaned `<audio controls>` + audio hygiene metrics pills (`LUFS`, `true peak`, `lead-in`, `trailing silence`) + editable verbatim `ref_text` + **Lock Cleaned Voice** (`POST /api/voice-studio/voices/<voice_id>/lock` passing `raw_upload_gcs_path` so untouched `raw_upload.<ext>` is archived alongside `master_ref.wav`!).
2. **Optional `VoxCPM2` Own-Voice LoRA Fine-Tuning:**
   - Strictly `VoxCPM2` (`sample_rate: 16000`, `out_sample_rate: 48000`) — **zero Qwen3-TTS SFT option exists in UI**, and any raw API call attempting Qwen SFT fails fast with `400 QWEN_SFT_PROHIBITED`.
   - Operator uploads clean `3–30s` clips (`purpose="lora_clip"`) and enters sentence-cased verbatim transcripts per clip. Live duration tally enforces `>= 60.0s` total clean speech (client + server `INSUFFICIENT_LORA_AUDIO`).
   - When live Colab session is T4 (`gpu_tier == "t4_fp16_infer_only"` / `lora_training_available == False`), LoRA submit controls are visibly disabled with explicit T4 `16 GiB` explanation, and server also rejects direct API calls with `400 INSUFFICIENT_VRAM_FOR_LORA`.
   - On L4/A100, `POST /api/voice-studio/jobs` (`job_type: "voice_lora_train"`, `engine: "voxcpm2"`, `voice_id`, `train_rows`, `auto_split_val: true`, `auto_populate_ref_pairs: true`, `lora_r`, `num_epochs`, `max_steps`) validates dataset + YAML fail-fast and enqueues training.

#### Flow D — Voice Line Synthesis & MiniMax-H3 Clip-Duration Gate
1. Operator selects any locked structured voice (`voice_id`) or legacy flat voice (`refs/voices/<file>`) from the unified voice selector.
2. Operator selects synthesis mode:
   - **`VoxCPM2 Ultimate Cloning` (default):** Mood/acting cue (`control`) input is **hidden/disabled** (`""` never sent), verbatim `ref_text` pre-filled (editable), optional `Use Trained LoRA` checkbox enabled only if `voice.has_lora === true`.
   - **`VoxCPM2 Controllable Cloning`:** Acting/mood cue (`control`, e.g. `whispering, slightly faster`) is **enabled**; `prompt_wav_path` & `prompt_text` are **strictly omitted** from payload so `INVALID_VOXCPM_MODE_CONFLICT` cannot occur accidentally.
   - **`Qwen3-TTS 1.7B-Base`:** Mood/acting `instruct` input is **hidden/disabled** with explicit tooltip (`1.7B-Base does not support instruct — switch to VoxCPM2 Controllable Cloning`); explicit 11-language dropdown + verbatim `ref_text` (or opt-in `x_vector_only_mode` with speaker-likeness warning).
3. Operator selects target MiniMax-H3 clip window (`None` / `5s (124f)` / `10s (243f)` / `15s (362f)`).
4. Submit -> `POST /api/voice-studio/jobs` (`job_type: "voice_synthesize"`, ...).
5. On completion (or live window toggle), `_enrich_voice_studio_job` attaches `clip_duration_check` per output and UI displays green fit pill (`Fits 5s (124f) · 0.65s headroom`) or red overflow banner (`DIALOGUE_EXCEEDS_CLIP_DURATION` with exact excess & recommended `10s`/`15s` tier). Direct server verification is also exposed via `POST /api/voice-studio/check-clip-duration`.

#### Flow E — Cross-Workspace Backward-Compatible Discovery & Default Character Voice Binding
1. `GET /api/files?include_voices=1` and `GET /api/channels/<cid>` already return BOTH flat `refs/voices/*.<ext>` (`structured: false`) and structured `refs/voices/<voice_id>/master_ref.wav` (`structured: true`, `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `has_lora`, `default_character_ref`, `cleanup_applied`, `duration_sec`, `sample_rate`).
2. **Reference Library -> `Voices`:** Displays `display_name || voice_label || name`, `@voice_id` slug, structured metadata pills (`origin`, `48 kHz`/`24 kHz`, `language`, `LoRA`, linked character), and deletes structured folders cleanly via `_delete_gcs_reference()`.
3. **`{Custom Clip Builder}` Character Auto-Binding:** When operator clicks a `person` ref in `#ccRefPickerGrid`, JS checks `kcState.voices` for `v.default_character_ref === person.object_path`. If found, not yet attached, and within `<= 3` voices / `<= 15.25s` combined duration / `<= 12` total refs, auto-attaches that voice to `cc.voiceRefs` (tagged `auto_bound_character_ref: person.object_path`, `target_role: "subject"`, `language: v.language || "English"`) while preserving the `×` detach button and full manual picker override.

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 `platodoom/films.py` — Backend Module Decomposition

#### A. Mode Registry, Launch Deep-Linking & CLI
| Symbol / Anchor | Exact Responsibility | Input / Output Contract |
|---|---|---|
| `CANONICAL_MODE_ORDER` (`L112`) | Canonical ordered studio modes tuple. | `("default", "swap", "image", "voice")` |
| `FILMS_MODES_REGISTRY["voice"]` (`L114-198`) | Mode metadata entry for Voice Studio. | `{mode: "voice", command: "/films voice", cli_command: "platodoom films voice", backing_notebook: "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", notebook_name: "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", workflow_engine: "Dual-Engine Colab Voice Studio (openbmb/VoxCPM2 48 kHz + Qwen3-TTS 1.7B VoiceDesign & Base 24 kHz + Audio Hygiene + VoxCPM2 LoRA)", sampling_profile: {label: "VoxCPM2 (48 kHz, CFG 2.0, 10 steps) / Qwen3-TTS (24 kHz, SDPA, max_new_tokens=2048)", ...}, active_adapter_stack: [], required_inputs: [...], sam_verification_required: False, primary_use_case: ...}` |
| `format_films_modes_text()` (`L646-669`) | Append `/films voice` / `platodoom films voice` to footer hint line. | Input: optional modes sequence -> Output: formatted text table string. |
| `format_films_status_text()` (`L24321`) | Render workspace line when `status.get("workspace") == "voice"`. | Appends `"  Workspace   : voice (VoxCPM2 + Qwen3-TTS Colab Voice Studio)"`. |
| `run_films_cli()` (`L24365-24625`) | Recognize `low == "voice"` -> `action = "voice"` -> `target_workspace = "voice"`. | `platodoom films voice [--no-open] [--json] [--port N]` returns `0` in `<= 500 ms` with `launch_url` containing `?workspace=voice&token=...` and `voice_studio_notebook`. |
| `FilmsLocalServer.build_launch_url()` (`L21143`) | Generate loopback launch URL preserving `workspace="voice"`. | `ws == "voice"` -> `http://127.0.0.1:<port>/launch?workspace=voice&token=<tok>` (omits `channel` param, mirroring `ws == "image"`). |
| `FilmsLocalServer.get_status_payload()` (`L21158-21226`) | Expose Voice Studio notebook path on `/api/status` and CLI status JSON. | Adds `"voice_studio_notebook": "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`. |
| `GET /launch` (`L21398`) & `GET /auth/callback` (`L21434`) | Preserve `workspace=voice` and `return_ws == "voice"` across bootstrap and OAuth redirects. | `ws_q in ("image", "voice")` -> `redir_params.append(("workspace", ws_q))`; same for `ret_ws`. |

#### B. Pure Backend Enrichment & Hardware-Tier Helpers (Module-Level in `platodoom/films.py`)
| Function | Exact Responsibility | Input -> Output |
|---|---|---|
| `_build_voice_studio_media_url(gcs_object_path: str, *, download: bool = False) -> str` | Construct loopback audio preview/download URL. | `gcs_object_path` -> `"/api/voice-studio/media?path=<url-encoded>[&download=1]"` |
| `_normalize_voice_studio_gpu_status(status_res: Mapping[str, Any]) -> Dict[str, Any]` | Bridge Part 1/2 short GPU tiers (`"t4"`, `"l4"`, `"a100_h100"`) and Part 3 descriptive tiers (`"t4_fp16_infer_only"`, `"l4_bf16_lora"`, `"a100_bf16_full"`), LoRA availability, and queue summary **without mutating `session`**. | Input: dict from `VoiceStudioGCSStore.get_session_status()`.<br>Output: shallow-copied dict augmented with:<br>• `gpu_tier`: `"t4_fp16_infer_only"` \| `"l4_bf16_lora"` \| `"a100_bf16_full"` \| `None`<br>• `gpu_tier_short`: `"t4"` \| `"l4"` \| `"a100_h100"` \| `None`<br>• `gpu_name`: `Optional[str]`<br>• `gpu_vram_gib`: `Optional[float]`<br>• `active_engine`: `Optional[str]`<br>• `lora_training_available`: `bool`<br>• `lora_unavailable_reason`: `Optional[str]`<br>• `queue_summary`: `{inbox_count: int, active_job_id: Optional[str], is_busy: bool}`<br>• `contracts`: `{voxcpm2_inline_tags: list[str], qwen3_languages: list[str], minimax_clip_tiers: list[dict], max_voice_design_instruct_chars: 500, min_lora_total_duration_sec: 60.0}` |
| `_enrich_voice_studio_job(job_doc: Mapping[str, Any]) -> Dict[str, Any]` | Non-mutating job clone attaching `preview_url` / `download_url` on `outputs[]` and `params` GCS refs, plus non-throwing `clip_duration_check` per output when `target_clip_duration_sec` is set. | Input: `job_doc` dict.<br>Output: enriched clone where each `outputs[i]` has `preview_url`, `download_url`, and (if `target_clip_duration_sec` and `duration_sec` exist) `clip_duration_check: {fits: bool, target_clip_duration_sec, target_num_frames, max_allowed_sec, headroom_sec? | (code: "DIALOGUE_EXCEEDS_CLIP_DURATION", message, excess_sec, recommended_clip_duration_sec, recommended_num_frames, recommendation)}`. |
| `_enrich_voice_studio_voice(voice_doc: Mapping[str, Any]) -> Dict[str, Any]` | Non-mutating voice clone ensuring consistent `preview_url`, `download_url`, `media_url`, and `display_label` across structured & flat voices. | Input: item from `list_voices()` / `get_voice()`.<br>Output: enriched clone adding `preview_url` (`_build_voice_studio_media_url(object_path)`), `download_url` (`download=True`), preserving `media_url` (`/api/files/<id>/media?v=...`), and `display_label = display_name or voice_label or name`. |

#### C. `FilmsLocalServer` Additions & Root-Cause Fixes (`platodoom/films.py`)
| Method | Exact Responsibility | Input / Output / Error Behavior |
|---|---|---|
| `__init__(..., voice_studio_worker_fn=None, voice_studio_now_fn=None)` | Store optional DI hooks + `self._voice_studio_store: Any = None`. | Zero eager imports; preserves `<= 500 ms` boot and `<= 200 MiB` RSS. |
| `_reset_gcs_clients()` | Clear `self._voice_studio_store = None` alongside `_gcs_store`, `_channel_store`, `_image_studio_store`. | Ensures GCS config updates immediately rebind Voice Studio store. |
| `_get_voice_studio_store()` | Lazy-import `VoiceStudioGCSStore` from `platodoom.voice_studio` and cache instance bound to `self._get_gcs_store()`, `config=self._config_override`, `env=self.env`, `now_fn=self._voice_studio_now_fn`. | Returns `VoiceStudioGCSStore`. |
| `stop()` | Also call `stop_voice_studio_colab_autorun(wait_sec=0.5)` inside existing `films_colab` teardown `try/except`. | Guarantees clean shutdown of isolated `films_voice_studio` Selenium Auto-Run thread. |
| `_delete_gcs_reference(encoded_id)` (**Root-Cause Fix**) | Decode `obj_path = decode_object_id(encoded_id)`. If `re.fullmatch(r"refs/voices/([a-z0-9][a-z0-9_-]{1,63})/master_ref\.wav", obj_path)` matches, delegate to `self._get_voice_studio_store().delete_voice(obj_path)` so `voice_meta.json`, sidecars, `lora/*`, and `master_ref.wav` are removed reverse-topologically; invalidate thumbnail cache and return `{ok: True, deleted: True, structured: True, voice_id, object_path, id: encoded_id, deleted_count, deleted_objects}`. Otherwise keep existing single-object deletion untouched. | Prevents orphaned `voice_meta.json` / `lora/*` / `raw_upload.*` when deleting from Reference Library or Channels Studio. |
| `_stream_voice_studio_media_to_handler(raw_path, handler, *, method="GET", range_header=None, if_range=None, download=False)` | 1. Validate `valid_path = validate_voice_media_proxy_path(raw_path)` (`400 INVALID_MEDIA_PATH` / `403 FORBIDDEN_MEDIA_PATH`).<br>2. Open `gcs.open_range_stream(valid_path, range_header=range_header, if_range=if_range)` (handling `416` with `Content-Range` + `Accept-Ranges: bytes`).<br>3. Send `200`/`206` with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Accept-Ranges: bytes`, `Cache-Control: private, max-age=300` (`voice_studio/`) or `private, max-age=60` (`refs/voices/`), optional `Content-Disposition: attachment; filename="..."` when `download=True`, and stream `64 KiB` chunks on `GET` (headers-only on `HEAD`). | Supports `50 MiB` audio previews and HTML5 `<audio controls>` seeking within `64 KiB` RAM overhead. |
| `_lock_voice_from_job_enriched(*, job_id, voice_id, body)` | Shared handler for BOTH `POST /api/voice-studio/voices/<voice_id>/lock` and `POST /api/voice-studio/jobs/<job_id>/lock-voice`. Parses `display_name`, `output_index` (int >= 0, default `0`; also accepts `take_index` alias if `output_index` omitted), `ref_text`, `language`, `default_character_ref`, `raw_upload_gcs_path`, `overwrite` (`bool`, default `False`). Calls `store.lock_voice_from_job(...)`, enriches response with `id = encode_object_id(master_ref_object_path)`, `media_url`, `preview_url`, `download_url`. | Single authoritative promotion path; returns HTTP `200` on success or `400`/`404`/`409` (`VOICE_ALREADY_EXISTS`, `JOB_NOT_FOUND`, `OUTPUT_NOT_FOUND`, `INVALID_VOICE_ID`, `INVALID_VOICE_META`). |

#### D. Complete Loopback `/api/voice-studio/*` HTTP Route Table (`FilmsRequestHandler._dispatch`)
Every route below sits inside `if route.startswith("/api/"):` after `self._guard_api(require_csrf=method not in ("GET", "HEAD"))`:

| # | Method & Route | Request Contract | Success (`200`) Response Contract | Fail-Fast Error Codes |
|---|---|---|---|---|
| 1 | `GET /api/voice-studio/status` | Query: none | `_normalize_voice_studio_gpu_status(store.get_session_status(reconcile_stale_jobs=True))` — includes `ok`, `configured`, `state`, `effective_state`, `is_live`, `is_stale`, `gpu_tier` (`t4_fp16_infer_only`\|`l4_bf16_lora`\|`a100_bf16_full`\|`null`), `gpu_tier_short`, `gpu_name`, `gpu_vram_gib`, `active_engine`, `lora_training_available`, `lora_unavailable_reason`, `queue_summary`, `inbox_count`, `session`, `autorun`, `drive_auth`, `contracts`. Clean `200` when unconfigured. | `403` guard |
| 2 | `POST /api/voice-studio/session/boot` | JSON: `{mode?: "open_tab"\|"autorun", idle_timeout_min?: int (5..180, default 30), session_soft_limit_sec?: int (60..86400, default 28800), enable_lora_training?: bool (default false), voxcpm_optimize?: bool (default true), headless?: bool (default false)}` | Result of `store.boot_session(..., worker_fn=owner._voice_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)` including `colab_url`, `download_url`, `notebook_name`, `gcs_launcher_path`, `mode`. | `400 INVALID_COLAB_MODE` / validation errors; `403` CSRF; `400`/`503` unconfigured GCS |
| 3 | `POST /api/voice-studio/session/shutdown` | JSON: `{stop_autorun_only?: bool, stop_autorun?: bool, session_id?: str}` | If `stop_autorun_only is True`: stops isolated `films_voice_studio` Auto-Run and returns `{ok: True, action: "stop_autorun", autorun_stopped: True, autorun}`. Else writes `voice_studio/session/control.json` via `store.request_shutdown(...)` (auto-setting `stop_autorun=True` if not live and autorun active, mirroring Image Studio). | `403` CSRF; `400` unconfigured GCS |
| 4 | `POST /api/voice-studio/validate` | JSON: any Voice Studio job payload AND/OR `{audio_duration_sec, target_clip_duration_sec?, target_num_frames?}`. | Pure side-effect-free validation (0 GCS writes): `{ok: True, valid: True, validated?: <job dict>, warnings: [...], clip_duration_check?: {...}}`. | `400` any FS-041 error (`INVALID_VOXCPM_MODE_CONFLICT`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `INVALID_QWEN_LANGUAGE`, `INVALID_VOICE_DESIGN_INSTRUCT`, `MISSING_VOICE_DESIGN_INSTRUCT`, `MISSING_REF_TEXT_FOR_ICL`, `QWEN_SFT_PROHIBITED`, `INSUFFICIENT_LORA_AUDIO`, `INSUFFICIENT_VRAM_FOR_LORA`, `DIALOGUE_EXCEEDS_CLIP_DURATION`, etc.) |
| 5 | `POST /api/voice-studio/check-clip-duration` | JSON: `{audio_duration_sec?: float, job_id?: str, output_index?: int, voice_id?: str, target_clip_duration_sec?: 5\|10\|15, target_num_frames?: 124\|243\|362}` | Resolves `audio_duration_sec` (direct or from job output / voice) and runs `validate_dialogue_clip_duration(...)` -> `{ok: True, fits: True, audio_duration_sec, target_clip_duration_sec, target_num_frames, max_allowed_sec, safety_margin_sec, headroom_sec, clip_duration_sec_exact}`. | `400 DIALOGUE_EXCEEDS_CLIP_DURATION` (with `details.recommended_clip_duration_sec`, `recommended_num_frames`, `excess_sec`, `recommendation`), `400 INVALID_CLIP_DURATION`, `400 INVALID_AUDIO_FORMAT`, `404 JOB_NOT_FOUND` / `VOICE_NOT_FOUND` |
| 6 | `POST /api/voice-studio/uploads` | Multipart `file` (+ optional `purpose` field) OR raw body (`X-Platodoom-Filename`, `X-Platodoom-Purpose` / `?purpose=`). `purpose` in `("clone_ref", "lora_clip", "long_raw_for_slicing")`, default `"clone_ref"`. | Purpose-tiered cap: `long_raw_for_slicing` allows `50 MiB` (`52 MiB` body); `clone_ref`/`lora_clip` allows `25 MiB` (`27 MiB` body). Streams via `_stream_upload_to_temp_files` -> `store.upload_raw_voice_audio(...)`, adds `preview_url` & `download_url`. | `400 MISSING_FILE`, `400 INVALID_UPLOAD_PURPOSE`, `400 INVALID_VOICE_DURATION`, `400 INVALID_AUDIO_FORMAT`, `413 FILE_TOO_LARGE` |
| 7 | `GET /api/voice-studio/jobs` | Query: `?limit=1..200` (default `50`) | If GCS unconfigured: `{ok: True, configured: False, jobs: [], count: 0, limit}`. Else `store.list_jobs(limit=eff_limit)` with every job run through `_enrich_voice_studio_job`. | `400 INVALID_LIMIT` |
| 8 | `POST /api/voice-studio/jobs` | JSON: `voice_design`, `voice_synthesize`, `voice_cleanup`, `voice_lora_train` (or compound aliases). Optional `use_lora: bool` (VoxCPM2) and `use_cached_prompt: bool` (Qwen3 Base). | Pre-write checks: (a) if LoRA job & `gpu_vram_gib` omitted & active live session is T4 (`< 21 GiB`), fail fast `400 INSUFFICIENT_VRAM_FOR_LORA`; (b) if `use_lora=True` with `voice_id`, resolve `lora_gcs_prefix` from voice metadata or fail fast `400 LORA_NOT_AVAILABLE`; (c) if `use_cached_prompt=True` with `voice_id` on Qwen Base, resolve `qwen_prompt_object_path` + `qwen_prompt_model_size`. Calls `store.create_job(job_payload)` -> enriches `res["job"]`. | `400` all FS-041 validation codes + `REFERENCE_NOT_FOUND` + `LORA_NOT_AVAILABLE` + `INSUFFICIENT_VRAM_FOR_LORA` (**0 GCS writes on failure**) |
| 9 | `GET /api/voice-studio/jobs/<job_id>` | Path: `<job_id>` | `store.get_job(jid)` with enriched `job`. | `400 INVALID_JOB_ID`, `404 JOB_NOT_FOUND` |
| 10 | `DELETE /api/voice-studio/jobs/<job_id>` | Path: `<job_id>` (drains optional body) | `store.delete_job(jid)` -> `{ok: True, job_id, deleted_count, deleted_objects}`. | `400 INVALID_JOB_ID`, `404 JOB_NOT_FOUND` |
| 11 | `POST /api/voice-studio/jobs/<job_id>/cancel` | Path: `<job_id>`, optional empty/JSON body (`_read_json_body()`) | `store.cancel_job(jid)` with enriched `job`. | `400 INVALID_JOB_ID`, `404 JOB_NOT_FOUND`, `409 JOB_ALREADY_TERMINAL` |
| 12a | `POST /api/voice-studio/voices/<voice_id>/lock` (**Primary Spec Route**) | Path: `<voice_id>`. JSON: `{job_id, display_name?, output_index?: 0, ref_text?, language?, default_character_ref?, raw_upload_gcs_path?, overwrite?: false}` | Calls `_lock_voice_from_job_enriched(...)` -> `{ok: True, voice_id, job_id, output_index, id, master_ref_object_path, master_ref_gcs_uri, voice_meta_object_path, sidecars, voice_meta, media_url, preview_url, download_url}`. | `400 INVALID_VOICE_ID` / `MISSING_JOB_ID` / `INVALID_VOICE_META` / `INVALID_OUTPUT_INDEX`, `404 JOB_NOT_FOUND` / `OUTPUT_NOT_FOUND`, `409 VOICE_ALREADY_EXISTS` |
| 12b | `POST /api/voice-studio/jobs/<job_id>/lock-voice` (**Parity Alias**) | Path: `<job_id>`. JSON: `{voice_id, display_name?, output_index?: 0, ref_text?, language?, default_character_ref?, raw_upload_gcs_path?, overwrite?: false}` | Exact same `_lock_voice_from_job_enriched(...)` response as 12a. | Same as 12a |
| 13 | `GET /api/voice-studio/voices` | Query: none | If GCS unconfigured: `{ok: True, configured: False, voices: [], count: 0, structured_count: 0, flat_count: 0}`. Else `store.list_voices()` with every voice run through `_enrich_voice_studio_voice`. | `403` guard |
| 14 | `GET /api/voice-studio/voices/<voice_id>` | Path: `<voice_id>` (URL-unquoted slug or flat filename) | `store.get_voice(key)` with enriched `voice`. | `400 INVALID_VOICE_ID`, `404 VOICE_NOT_FOUND` |
| 15 | `PATCH /api/voice-studio/voices/<voice_id>` | Path: `<voice_id>`. JSON: partial updates (`display_name`, `ref_text`, `language`, `design_instruct`, `default_character_ref`, etc.) | `store.update_voice_meta(vid, body)` -> `{ok: True, voice_id, voice_meta, generation}`. | `400 INVALID_VOICE_ID` / `INVALID_VOICE_META`, `404 VOICE_NOT_FOUND` |
| 16 | `DELETE /api/voice-studio/voices/<voice_id>` | Path: `<voice_id>` (slug or URL-encoded `refs/voices/...`; drains optional body) | `store.delete_voice(key)` -> `{ok: True, structured, deleted_count, deleted_objects, ...}`. | `400 INVALID_VOICE_ID`, `403 FORBIDDEN_MEDIA_PATH`, `404 VOICE_NOT_FOUND` |
| 17 | `GET\|HEAD /api/voice-studio/media` | Query: `?path=<gcs_object_path>[&download=1]`; Headers: optional `Range`, `If-Range` | `_stream_voice_studio_media_to_handler(...)`: `200` or `206 Partial Content` audio stream (`Accept-Ranges: bytes`, `Content-Range`, `X-Content-Type-Options: nosniff`). | `400 INVALID_MEDIA_PATH`, `403 FORBIDDEN_MEDIA_PATH`, `404 GCS_NOT_FOUND`, `416 GCS_RANGE_NOT_SATISFIABLE` |
| 18 | `GET\|HEAD /api/voice-studio/notebook/<filename>` | Path: `<filename>` | Resolves via `resolve_staged_voice_studio_notebook_path(fname, env=owner.env)` with GCS `voice_studio/launchers/<fname>` fallback; sends `application/x-ipynb+json` attachment. | `400 INVALID_FILENAME`, `404 NOTEBOOK_NOT_FOUND` |

*Route Ordering Requirement in `_dispatch`:** Place `/api/voice-studio/voices/([^/]+)/lock` **before** `/api/voice-studio/voices/([^/]+)`, and `/api/voice-studio/jobs/([^/]+)/cancel` + `/api/voice-studio/jobs/([^/]+)/lock-voice` **before** `/api/voice-studio/jobs/([^/]+)` so regexes never shadow sub-actions.

---

### 3.2 `platodoom/films.py` — Frontend SPA Module Decomposition (`_render_studio_html`)

**FS-034 Utility-Only Compliance Invariant:**
- Maintain **strictly ONE `<script>` block** passing `node --check`.
- Reuse existing Studio CSS tokens (`--bg-card`, `--bg-inset`, `--border`, `--border-strong`, `--text`, `--text-dim`, `--text-muted`, `--xenon`, `--mono`, `--sans`, `.panel`, `.panel-header`, `.panel-body`, `.status-pill`, `.dot`, `.btn-xs`, `.btn-sm`, `.btn-primary`, `.btn-colab`, `.btn-autorun`, `.btn-danger`, `.btn-ghost`, `.meta-chip`, `.modal-backdrop`, `.modal-card`) plus minimal scoped `.voc-*` layout classes (mirroring `.img-*` CSS around `L5592`).
- Zero banned clutter strings from `tests/test_fs034_studio_declutter_and_previews.py` (no `<footer>`, no decorative hero banners, no `"Loopback Isolated"`, no `"Target GCS Path:"`).

#### A. HTML Structure & Stable DOM IDs (for Accessibility & Live Playwright Selectors)
1. **Workspace Tab Bar (`L5985-5994`):**
   - Add `<button id="wsTabVoiceStudio" type="button" class="ws-tab" role="tab" aria-selected="false" data-ws="voice">Voice Studio</button>`.
2. **Main Section (`<section id="voiceStudioView" aria-label="Voice Studio Workspace" style="display:none;flex-direction:column;gap:14px;">`):**
   - **Top Colab Session Bar (`#vocSessionBar`):**
     - `#vocSessionStatusPill`, `#vocSessionDot`, `#vocSessionStatusText`, `#vocGpuTierBadge`, `#vocActiveEngineBadge`, `#vocLoraAvailBadge`, `#vocSessionMeta`
     - Controls: `#vocIdleTimeoutSelect` (`5/15/30/60/120/180`), `#vocEnableLoraCheck` (checkbox + label `#vocEnableLoraLabel`), `#vocOptimizeCheck` (default checked), `#vocBootOpenColabBtn`, `#vocBootAutorunBtn`, `#vocDownloadNotebookLink`, `#vocOpenColabTabLink`, `#vocStopAutorunBtn`, `#vocShutdownGpuBtn`.
   - **2-Column Studio Grid (`.voc-studio-grid`):**
     - **Left Column — Sub-Workflow Segmented Switcher (`#vocWorkflowTabs`):**
       - `#vocModeDesignBtn` (`data-voc-tab="design"` — **Create Voice from Text**)
       - `#vocModeSynthBtn` (`data-voc-tab="synthesize"` — **Synthesize & Clip Fit**)
       - `#vocModeCleanLoraBtn` (`data-voc-tab="clean_lora"` — **Clone, Clean & LoRA**)
     - **Panel 1 — Create Voice from Text (`#vocPanelDesign`):**
       - Engine selector (`#vocDesignEngineSelect` / segmented buttons `#vocDesignEngineQwenBtn` [`qwen3_tts`, default] & `#vocDesignEngineVoxBtn` [`voxcpm2`])
       - Language row (`#vocDesignLangWrap`, `#vocDesignLangSelect` — exact 11 official Qwen3-TTS languages, visible when `qwen3_tts` selected)
       - Voice description (`#vocDesignInstructInput`, live counter `#vocDesignCharCounter` showing `N / 500`, formula hint `#vocDesignFormulaHint` showing `Gender · Age · Pitch · Rate · Timbre/Emotion`, 1-click button `#vocNoLaughHelperBtn` (`+ without laughing`), live lint box `#vocDesignLintBar`)
       - Audition script (`#vocDesignTextInput`, VoxCPM2 11 inline tag chips container `#vocDesignTagChips` visible when `voxcpm2` selected)
       - Controls row: `#vocDesignTakesSelect` (`1..4` takes, default `2`), `#vocDesignSeedInput`, `#vocDesignAdvancedDetails` (`#vocDesignCfgInput`, `#vocDesignStepsInput`)
       - `#vocDesignSubmitBtn` (`Generate Audition Takes`)
     - **Panel 2 — Synthesize & Clip Fit (`#vocPanelSynthesize`):**
       - Voice picker (`#vocSynthVoiceSelect` populated from structured + flat `refs/voices/`, metadata readout `#vocSynthVoiceMeta` showing origin/SR/LoRA/linked character)
       - Mode selector (`#vocSynthModeSelect` or segmented buttons:
         - `#vocSynthModeUltimateBtn` (`ultimate_clone` — **VoxCPM2 Ultimate Cloning** [default max likeness])
         - `#vocSynthModeControllableBtn` (`controllable_clone` — **VoxCPM2 Controllable Cloning**)
         - `#vocSynthModeQwenBaseBtn` (`voice_clone` — **Qwen3-TTS 1.7B-Base**)
       - Acting/Mood Cue row (`#vocSynthControlWrap`, `#vocSynthControlInput`, `#vocSynthControlGuardNote`):
         - **`ultimate_clone`**: input **disabled + hidden/locked**, `#vocSynthControlGuardNote` explains `"Mood cue disabled in Ultimate Cloning (prevents VoxCPM2 from speaking control text aloud — switch to Controllable Cloning for acting cues)."`
         - **`controllable_clone`**: input **enabled**, placeholder `e.g. whispering, slightly faster, tense`
         - **`voice_clone` (Qwen3-TTS Base)**: input **disabled + hidden/locked**, `#vocSynthControlGuardNote` explains `"Qwen3-TTS 1.7B-Base does not support instruct mood steering — switch to VoxCPM2 Controllable Cloning."`
       - Verbatim `ref_text` field (`#vocSynthRefTextWrap`, `#vocSynthRefTextInput` — auto-hydrated from structured `voice_meta.json`, editable; hidden in `controllable_clone` since `prompt_text` is forbidden there!)
       - Language row (`#vocSynthLangWrap`, `#vocSynthLangSelect` — 11 Qwen3 languages; visible for `voice_clone`)
       - Qwen3 Base `x_vector_only_mode` opt-in (`#vocSynthXvecWrap`, `#vocSynthXvecCheck` + warning note)
       - VoxCPM2 LoRA toggle (`#vocSynthUseLoraWrap`, `#vocSynthUseLoraCheck` — visible/enabled only when selected voice has `has_lora === true` and engine is `voxcpm2`)
       - Dialogue line textarea (`#vocSynthTextInput`) + VoxCPM2 inline tag chips (`#vocSynthTagChips`)
       - Target MiniMax-H3 Clip Window (`#vocSynthClipTierSelect`: `""` None | `"5"` `5s (124f · max 4.85s)` | `"10"` `10s (243f · max 9.85s)` | `"15"` `15s (362f · max 14.85s)`) + live fit/overflow preview readout (`#vocSynthClipFitPreview`)
       - `#vocSynthSubmitBtn` (`Synthesize Voice Line`)
     - **Panel 3 — Clone, Clean & Own-Voice LoRA (`#vocPanelCleanLora`):**
       - Section A (**Audio Hygiene Cleanup**): upload dropzone `#vocCleanupUploadZone` + `#vocCleanupFileInput`, uploaded file indicator `#vocCleanupUploadedMeta`, `#vocCleanupRunBtn` (`Clean Audio on Colab`), cleaned audio preview + editable `ref_text` (`#vocCleanupRefTextInput`) + `#vocCleanupLockBtn` (`Lock Cleaned Voice`).
       - Section B (**Train `VoxCPM2` Own-Voice LoRA** — strictly `VoxCPM2`, zero Qwen SFT option):
         - T4 / VRAM guard banner `#vocLoraT4GuardBanner` (shown & disables `#vocLoraSubmitBtn` whenever live session reports T4 / `lora_training_available === false`)
         - Multi-clip upload dropzone `#vocLoraClipUploadZone` + `#vocLoraClipFileInput` (`purpose="lora_clip"`), clip rows table `#vocLoraClipsList` (each row: filename, duration, editable sentence-cased transcript input, remove button)
         - Total clean duration bar `#vocLoraDurationMeter` (enforces `>= 60.0s` client + server guard; shows `N.Ns / 60s min (recommended 5–10 min)`)
         - Config fields: `#vocLoraVoiceIdInput`, `#vocLoraEpochsSelect` (`1..3`), `#vocLoraStepsInput` (`100..500`), `#vocLoraRankSelect` (`8` / `16` / `32`), locked info badge `VoxCPM2 · 16 kHz in -> 48 kHz out`
         - `#vocLoraSubmitBtn` (`Train VoxCPM2 LoRA`)
     - **Right Column — Active Progress, Jobs/Audition Deck & Voice Library:**
       - `#vocActiveJobBanner` (`#vocActiveJobText`, `#vocActiveJobBarFill`, `#vocCancelActiveJobBtn`)
       - `#vocJobsPanel` (`#vocJobsCountBadge`, `#vocRefreshJobsBtn`, `#vocJobsList` — renders audition takes `1..4` with `<audio controls>`, duration/SR/seed/clip-fit/overflow pills, `Download WAV`, `Lock Voice to Character`, `Cancel`, `Delete`)
       - `#vocVoicesPanel` (`#vocVoicesCountBadge`, `#vocRefreshVoicesBtn`, `#vocVoicesList` — unified structured + flat voice cards with `<audio controls>`, badges, `Use in Synthesize`, `Edit`, `Delete`)
3. **Lock Voice to Character Modal (`#vocLockModal`):**
   - `#vocLockVoiceIdInput` (slug), `#vocLockDisplayNameInput`, `#vocLockRefTextInput` (verbatim transcript), `#vocLockLangSelect`, `#vocLockCharRefSelect` (populated from `state.library.people` / `refs/people/`), `#vocLockOverwriteCheck`, `#vocLockSubmitBtn`, `#vocLockCancelBtn`, `#vocLockCloseBtn`.
4. **Edit Structured Voice Metadata Modal (`#vocEditVoiceModal`):**
   - `#vocEditDisplayNameInput`, `#vocEditRefTextInput`, `#vocEditLangSelect`, `#vocEditCharRefSelect`, `#vocEditSaveBtn`, `#vocEditCancelBtn`, `#vocEditCloseBtn` -> `PATCH /api/voice-studio/voices/<voice_id>`.

#### B. Frontend JS State Machine & Function Responsibilities
| Function / State | Responsibility |
|---|---|
| `vocState` | Single structured state object: `{status, jobs, voices, activeTab: "design", designEngine: "qwen3_tts", synthMode: "ultimate_clone", activeJobId, statusPollTimer, jobPollTimer, uploading, submitting, cleanupUpload, loraClips: [], lockTarget: null, editTarget: null, lastDownloadUrl, lastColabUrl, peopleRefs: []}`. |
| `enterVoiceStudioWorkspace()` / `pauseVoiceStudioPolling()` | Mirror `enterImageStudioWorkspace` / `pauseImageStudioPolling`: hydrate UI controls, load status/jobs/voices/people, start `3s` status poll + `2s` active job poll; clear all timers immediately when switching away from `"voice"`. |
| `setStudioWorkspace(mode)` (`L10216`) | Extend with `norm === "voice" \|\| norm === "voice_studio"` -> `kcState.activeWorkspace = "voice"`; toggle `#voiceStudioView`, `#wsTabVoiceStudio`; pause non-active studio pollers; call `enterVoiceStudioWorkspace()`. |
| `renderVocSessionBar()` | Render GPU tier (`t4_fp16_infer_only` / `l4_bf16_lora` / `a100_bf16_full`), active engine, LoRA availability pill, toggle T4 LoRA guard (`#vocEnableLoraCheck`, `#vocLoraT4GuardBanner`, `#vocLoraSubmitBtn`), and notebook/Colab links. |
| `renderVocDesignPanel()` / `updateVocDesignLint()` | Toggle Qwen3 vs VoxCPM2 controls (11-lang dropdown, `<= 500` char counter with red overflow state, Alibaba 5-part formula hint, `+ without laughing` helper, VoxCPM2 `()` strip preview & 11 inline tag insert chips). |
| `renderVocSynthPanel()` / `renderVocClipFitPreview(durationSec)` | Enforce strict mode UI guards (`ultimate_clone` disables/hides `control`, `controllable_clone` enables `control` & hides `ref_text`, `voice_clone` disables/hides `instruct` with tooltip); hydrate `ref_text`/`language`/`has_lora` on voice selection; display live MiniMax-H3 clip fit vs `DIALOGUE_EXCEEDS_CLIP_DURATION` overflow badge. |
| `renderVocCleanLoraPanel()` | Render cleanup upload + job state and LoRA multi-clip table, total duration `>= 60s` guard, and T4 disabled state. |
| `submitVocDesignJob()` / `submitVocSynthJob()` / `submitVocCleanupJob()` / `submitVocLoraJob()` | Build strictly valid payloads (omitting forbidden keys by mode!), call `POST /api/voice-studio/jobs`, surface exact server error messages on `400`/`409` via `showAlert(..., "error")`, start active job poll on `200`. |
| `openVocLockModal(job, outIdx)` / `submitVocLockVoice()` | Open modal prefilled from job output, submit `POST /api/voice-studio/voices/${encodeURIComponent(voiceId)}/lock`, refresh `loadVoiceStudioVoices()`, `loadLibrary()`, and `kcState.voices`. |
| `renderVocJobsList()` / `renderVocVoicesList()` | Render job history with `<audio controls>` players, clip-duration badges, `Lock Voice to Character` button per take, and unified structured+flat voice cards. |

#### C. Cross-Workspace Existing-Tab Updates (`platodoom/films.py`)
| Existing Function | Exact Targeted Change |
|---|---|
| `renderLibrary()` (`L7966-8095`) | For `isVoiceItem`: display `const voiceTitle = item.display_name \|\| item.voice_label \|\| item.name;` and `const mentionSlug = item.voice_id \|\| String(item.name \|\| "").replace(/\.[^.]+$/, "");`; render compact chips for structured voices (`item.origin`, `${Math.round(item.sample_rate/1000)} kHz`, `item.language`, `LoRA` if `item.has_lora`, linked character basename if `item.default_character_ref`). Preserve flat voice rendering 100%. |
| `renderCustomClipComposer()` (`L10659-10825`) | 1. `<Voice N>` pill (`L10664`) & picker chip (`L10772`): prefer `display_name \|\| voice_label \|\| name` (+ `LoRA` tag if `has_lora`).<br>2. Voice click payload (`L10778-10795`): propagate `voice_id`, `display_name`, `structured`, `language: it.language \|\| "English"`, `ref_text`, `has_lora`, `default_character_ref`.<br>3. Person click (`L10796-10822`): look up `(kcState.voices \|\| []).find((v) => v && v.default_character_ref && v.default_character_ref === it.object_path)`. If found, not already attached, and within `<= 3` voices / `<= 15.25s` combined voice duration / `<= 12` total refs, auto-attach it with `target_role: "subject"`, `auto_bound_character_ref: it.object_path`, and surface a compact `"auto-linked"` cue on the `<Voice>` pill (removable via `×` for per-clip override). |
| `renderKcVoices()` (`L12047-12200`), `renderKcDraft()` (`L14551-14748`), `collectKcDraftAssets()` (`L15324-15375`) | Prefer `display_name \|\| voice_label \|\| name`, `@voice_id`, default `language: v.language \|\| "English"`, and preserve `object_path`, `gcs_uri`, `voice_id`, `display_name`, `structured` on attached draft clip voices. |
| Boot URL deep-link (`L20058-20077`) | Support `initialWsParam === "voice"`: `cleanUrlAfterNotice = initialWsParam === "image" ? "/?workspace=image" : (initialWsParam === "voice" ? "/?workspace=voice" : "/")`; invoke `setStudioWorkspace("voice")` and return early from `loadChannelList()` auto-switch. |

---

### 3.3 `platodoom/session.py` — Secondary Ergonomics Edit
| Anchor | Exact Change |
|---|---|
| `handle_slash_command` (`/films`, `L7703` & `L7807`) | Add `elif low_t == "voice": films_action = "voice"` and `elif films_action == "voice": target_workspace = "voice"`. |
| `/help` output (`L7921`) | Update `/films [open\|swap\|image\|status\|stop\|modes]` -> `/films [open\|swap\|image\|voice\|status\|stop\|modes]`. |

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module Dependency Graph

```mermaid
graph TD
    CLI["platodoom/cli.py (Unchanged)"] --> FILMS["platodoom/films.py (Part 3 Primary)"]
    SESS["platodoom/session.py (Part 3 Secondary)"] --> FILMS

    FILMS -.->|"Lazy Import"| VS["platodoom/voice_studio.py (Frozen Part 1)"]
    FILMS -.->|"Lazy Import"| FC["platodoom/films_colab.py (Frozen Part 1)"]
    FILMS -.->|"Lazy Import"| CH["platodoom/channels.py (Frozen Part 1)"]
    FILMS -.->|"Lazy Import"| GCS["platodoom/gcs_storage.py (Frozen)"]

    VS --> CH
    VS --> GCS
    VS -.->|"Lazy Import"| FC
    FC --> GCS
    FC -.->|"Stamps @params"| NB["notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb (Frozen Part 2)"]

    TEST_P3["tests/test_fs041_part3_voice_studio_api_and_ui.py (New)"] --> FILMS
    TEST_P3 --> VS
    TEST_P3 --> SESS
    TEST_37["tests/test_fs037_part2_films_api_and_ui.py (3 Pin Updates)"] --> FILMS
    TEST_37 --> SESS
    TEST_34["tests/test_fs034_studio_declutter_and_previews.py (Regression)"] --> FILMS
    TEST_40["tests/test_fs040_part2_prompt_compiler_api_and_ui.py (Bundle Parity)"] --> FILMS
```

### 4.2 Execution DAG (Sequential Core vs. Parallel Verification Paths)

Stage 3 executes under a **single owner (`architecture-implementer`)** in one worktree (`0` merge collision risk). Inside that worktree, code mutations are strictly ordered by dependency while independent validation suites and checks run cleanly in parallel:

```mermaid
flowchart TD
    S0["Stage 0: Baseline Snapshot<br/>Verify clean git tree + baseline tests pass"]
    S1["Stage 1: Backend Foundation (platodoom/films.py)<br/>• CANONICAL_MODE_ORDER + FILMS_MODES_REGISTRY['voice']<br/>• build_launch_url / GET /launch / /auth/callback / CLI 'voice'<br/>• FilmsLocalServer DI + _get_voice_studio_store + stop()<br/>• Root-cause fix: _delete_gcs_reference() structured folder delete<br/>• Pure helpers: _build_voice_studio_media_url, _normalize_voice_studio_gpu_status,<br/>  _enrich_voice_studio_job, _enrich_voice_studio_voice,<br/>  _stream_voice_studio_media_to_handler, _lock_voice_from_job_enriched"]
    S2["Stage 2: Loopback HTTP API (platodoom/films.py)<br/>• Wire all 18 /api/voice-studio/* routes inside _dispatch<br/>• Pre-enqueue T4 LoRA VRAM & use_lora guards<br/>• Range-capable /api/voice-studio/media + /notebook/<fname>"]
    S3A["Stage 3A: REPL Ergonomics (platodoom/session.py)<br/>• /films voice + /help text<br/>• Update 3 pins in test_fs037_part2_films_api_and_ui.py"]
    S3B["Stage 3B: Embedded SPA UI (platodoom/films.py)<br/>• #wsTabVoiceStudio + #voiceStudioView + .voc-* CSS<br/>• Session Bar, Design Voice, Synthesize & Clip Fit, Clean & LoRA, Modals<br/>• enterVoiceStudioWorkspace / pauseVoiceStudioPolling + ?workspace=voice"]
    S3C["Stage 3C: Cross-Workspace Voice UX (platodoom/films.py)<br/>• renderLibrary() structured voice display + chips<br/>• renderCustomClipComposer() default_character_ref auto-bind + override<br/>• renderKcVoices / renderKcDraft / collectKcDraftAssets"]
    S4["Stage 4: Static Gate (Sequential Gate Before Tests)<br/>• Extract single <script> -> node --check<br/>• py_compile films.py & session.py"]
    S5["Stage 5: Author Part 3 Test Suite<br/>• tests/test_fs041_part3_voice_studio_api_and_ui.py<br/>  (API, CSRF, all 400/409 error codes, Range 206, flat+structured discovery,<br/>   audition->lock, char binding, clip overflow, RSS <= 200 MiB & 0 ML imports)"]

    P1["Stage 6A (Parallel): Run Part 3 API/UI/RSS Suite"]
    P2["Stage 6B (Parallel): Run Regression Suites<br/>• test_fs041_part1, test_fs041_part2<br/>• test_fs034, test_fs037_part2, test_fs040_part2"]
    P3["Stage 6C (Parallel / After Server Boot): Live Playwright MCP Verification<br/>• Boot temp FilmsLocalServer + fake Range-capable GCS<br/>• Verify 0 console/page errors across all 4 tabs & Voice Studio flows<br/>• Close browser + stop server + confirm no .playwright-mcp/ artifacts"]

    S7["Stage 7: Final Clean Commit & Handoff<br/>• git status hygiene check -> commit -> handoff artifact"]

    S0 --> S1 --> S2
    S2 --> S3A
    S2 --> S3B
    S2 --> S3C
    S3A --> S4
    S3B --> S4
    S3C --> S4
    S4 --> S5
    S5 --> P1
    S5 --> P2
    S5 --> P3
    P1 --> S7
    P2 --> S7
    P3 --> S7
```

**Explicit Sequential vs. Parallel Boundary Summary:**
- **Strictly Sequential:** `S0 -> S1 -> S2 -> S3B -> S3C -> S4 -> S5 -> S7` (all edits to `platodoom/films.py` happen sequentially inside the single implementer worktree to avoid conflicting offsets; `node --check` gates all test runs).
- **Logically Independent / Parallelizable:** `S3A` (`session.py` + `test_fs037_part2` pins) is independent of `S3B`/`S3C` (`films.py` UI); during verification (`Stage 6`), pytest/unittest runs (`6A`, `6B`) and isolated live Playwright MCP verification (`6C`, using an ephemeral `--port 0` server) execute on independent loopback ports and temp directories with zero shared state.

---

## 5. Measurable `{correct required outputs}` & Live Verification Contract (Stage 3 Exit Gate)

Implementation is **`{sufficient}`** ONLY when ALL items below are objectively verified against live runtime execution (zero skipped checks, zero silent fallbacks):

1. **Embedded JS & FS-034 Hygiene:**
   - `_render_studio_html("tok", 8765)` emits strictly **1 `<script>` block** passing `node --check` with exit code `0`.
   - `tests/test_fs034_studio_declutter_and_previews.py` passes 100% (`0` banned clutter strings).
2. **Loopback API, Security & Fail-Fast Error Matrix (`tests/test_fs041_part3_voice_studio_api_and_ui.py`):**
   - Missing/invalid `Host`, `Origin`, `Sec-Fetch-Site`, session cookie, or `X-Platodoom-CSRF` on every mutating `/api/voice-studio/*` route returns HTTP `403`.
   - Every FS-041 error code returns exact HTTP `400`/`409` with **0 GCS writes**:
     - `INVALID_VOXCPM_MODE_CONFLICT` (`400` — `(control)` + `prompt_text`/`prompt_wav_path`)
     - `QWEN_BASE_INSTRUCT_UNSUPPORTED` (`400` — `instruct` sent to Qwen3 Base)
     - `INVALID_QWEN_LANGUAGE` (`400` — dialect or non-enum language)
     - `INVALID_VOICE_DESIGN_INSTRUCT` & `MISSING_VOICE_DESIGN_INSTRUCT` (`400` — `> 500` chars, celebrity name, or empty)
     - `MISSING_REF_TEXT_FOR_ICL` (`400` — Qwen3 Base ICL without `ref_text`)
     - `QWEN_SFT_PROHIBITED` (`400` — any Qwen SFT request)
     - `DIALOGUE_EXCEEDS_CLIP_DURATION` (`400` — `audio_duration_sec > target - 0.15s`, with `recommended_clip_duration_sec`)
     - `INSUFFICIENT_LORA_AUDIO` (`400` — LoRA dataset `< 60s`)
     - `INSUFFICIENT_VRAM_FOR_LORA` (`400` — LoRA job submitted while live session is T4 `< 21 GiB`)
     - `VOICE_ALREADY_EXISTS` (`409` — lock without `overwrite=True`) & `JOB_ALREADY_TERMINAL` (`409` — cancel completed job)
   - `GET /api/voice-studio/status` reports `gpu_tier` (`t4_fp16_infer_only` / `l4_bf16_lora` / `a100_bf16_full`), `active_engine`, `lora_training_available`, and `queue_summary` accurately across offline, T4, L4, and A100 heartbeats.
   - `GET /api/voice-studio/voices` AND `GET /api/files?include_voices=1` both return legacy flat `refs/voices/*.wav` alongside structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json`.
   - `POST /api/voice-studio/voices/<voice_id>/lock` (and alias `POST /api/voice-studio/jobs/<job_id>/lock-voice`) promotes a winning audition take (`output_index` `0..3`) or cleaned recording with `default_character_ref`, verifiable immediately in both voice listing endpoints.
   - `DELETE /api/files/<encoded_id>` on a structured voice removes `voice_meta.json`, sidecars, and `master_ref.wav` cleanly (`0` orphaned objects); legacy flat voice deletion remains single-object.
   - `GET /api/voice-studio/media?path=...` serves HTTP `200`, HTTP `206 Partial Content` (`Range: bytes=0-63`), HTTP `416` on out-of-bounds range, `400 INVALID_MEDIA_PATH` on `../` traversal, and `403 FORBIDDEN_MEDIA_PATH` on non-voice prefixes (`channels/...`, `refs/people/...`).
   - Fresh subprocess check verifies local Mac overhead: resident memory **`<= 200 MiB`**, `platodoom films voice --no-open --json` **`<= 500 ms`**, and **`0` forbidden ML imports** (`torch`, `transformers`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `numpy`, `scipy`, `PIL`, `selenium`, `yaml`, `google`).
3. **Zero-Regression Verification Suites:**
   - `tests/test_fs041_part1_voice_studio_contracts_and_store.py` -> PASS
   - `tests/test_fs041_part2_colab_voice_notebook.py` -> PASS
   - `tests/test_fs034_studio_declutter_and_previews.py` -> PASS
   - `tests/test_fs037_part2_films_api_and_ui.py` -> PASS (with updated `CANONICAL_MODE_ORDER`, `mode_names`, and `/help` assertions)
   - `tests/test_fs040_part2_prompt_compiler_api_and_ui.py` -> PASS (confirms 182-entry bundle manifest parity)
4. **Live Browser Verification via Scoped `playwright` MCP (`0` Console / Page Errors):**
   - Boot real local `FilmsLocalServer` with isolated loopback fake GCS (supporting `Range: bytes=...` `206` responses), seeded with `refs/people/hero_knight.png`, legacy flat `refs/voices/narrator_flat.wav`, a structured voice linked via `default_character_ref: "refs/people/hero_knight.png"`, and a completed 2-take audition job + a completed synthesis job.
   - Authenticate via `GET /launch?workspace=voice&token=...` and verify:
     1. `Voice Studio` tab active, Session Bar displays GPU tier/engine/LoRA controls, and T4 status disables LoRA training with clear explanation.
     2. `Design Voice`: toggle `Qwen3-TTS 1.7B-VoiceDesign` vs `VoxCPM2 Voice Design`, verify 11-language dropdown, live `<= 500` char counter + overflow warning, `+ without laughing` helper button, inline `<audio controls>` takes, and 1-click **Lock Voice to Character** flow.
     3. `Synthesize`: verify `VoxCPM2 Ultimate Cloning` disables/hides mood cue, `VoxCPM2 Controllable Cloning` enables mood cue, `Qwen3-TTS 1.7B-Base` disables/hides `instruct` with tooltip, and `5s`/`10s`/`15s` clip-duration selector displays live fit vs overflow warning.
     4. `Clean & LoRA`: verify upload/cleanup controls, `>= 60s` LoRA duration guard, T4 LoRA disabled explanation, and zero Qwen3-TTS SFT option.
     5. Structured + legacy flat voices render cleanly in `Voice Studio`, `Reference Library -> Voices`, and `{Custom Clip Builder}` (attaching `hero_knight.png` auto-binds its linked voice while clicking `×` detaches cleanly).
     6. `Reference Library`, `Channels Studio`, and `Image Studio` tabs navigate and render with zero regressions and **`0` JS console errors**.
   - Close Playwright browser cleanly, stop temp server, and confirm `git status` contains zero `.playwright-mcp/` or scratch files.

