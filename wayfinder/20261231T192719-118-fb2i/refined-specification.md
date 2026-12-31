# Refined Specification (Auto-Bridged Stage 1 for FS-050 Part 5 Run `20261231T192719-118-fb2i`)

## Active FS-050 Part 5 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261231T192719-118-fb2i/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 5 plan (`wayfinder/20261231T192719-118-fb2i/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all 6 Colab media notebooks & Part 5 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 5 code stays cleanly on `agent/plan-20261231T192719-118-fb2i` for human review and merge.

## FS-050 PART 5 OF 7 Governance, Pure Native Video Notebooks, Direct Studio Unassign & Image Studio Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{GCS Single Source of Truth}`, `{Web Delivery Packaging}`). Every modified `.ipynb` MUST have valid JSON, valid Python AST across all code cells, `"outputs": []`, `0` hardcoded LLM system prompts, and byte-identical `_apply_platodoom_watermark_standalone` across all 5 MiniMax notebooks. Never touch `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` or `notebooks/serve_sandcastle_vllm.ipynb`.
- **STRICT PART 5 SCOPE ONLY (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb` & Part 5 pytest suites):**
  1. **100% Pure Native MiniMax-H3 Audio Across All 3 Video Notebooks (§3.4, §3.5, B-03, B-04, EC-14, EC-17):**
     - Permanently remove ALL `voice_swap` (`Plachtaa/seed-vc`, `RVC v2`, `Mel-Band RoFormer`, `WASAudioReverb`), `precision_override` (locked `dialogue_track` audio latent conditioning), and `legacy_timbre` / `<Audio 1..3>` / `voice_refs` downloads, helpers, and workflow branches from `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, and `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`.
     - Enforce fail-fast `RETIRED_VOICE_MODE` on any incoming manifest/job containing legacy `voice_mode` (`voice_swap`/`precision_override`/`legacy_timbre`), non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`, locked `dialogue_track`, or `<Audio N>` tokens.
     - Enforce strict **per-clip** Realism LoRA (`r34l1sm`) handling: talking clips (`realism_lora_active == False` or `<d>` spoken dialogue) bypass Realism LoRA via Base Zero-LoRA (`MiniMaxH3SigmaShift`) / Turbo, while silent photorealistic `realism_30step` clips render cleanly with Realism LoRA (`0.75`) in the same chapter.
  2. **All 3 `{Direct Studio Notebook}`s Fenced `5 s` `active.json` Heartbeats & Unconditional `finally` `runtime.unassign()` (§3.7.1, B-09, EC-22):**
     - Update `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `MiniMax_H3_Character_Swap.ipynb` to publish `5 s` OCC CAS heartbeats to `direct_studio/session/active.json` (fenced by `session_id` + `worker_token`).
     - Wrap execution in an unconditional `finally` teardown covering normal completion, runtime exception, and operator cancellation that emits `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`, transitions `direct_studio/session/active.json` to `state = "offline"` (fenced), and invokes `google.colab.runtime.unassign()`.
  3. **`{FIFO Batch Notebook}`s & `Qwen_Image_2_1_Studio.ipynb` Alignment (§3.3.3, §3.7.2, B-05, EC-21):**
     - Verify `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb` preserve `LEASE_TTL_SEC = 900`, `60 s` heartbeats, `NVME_MIN_FREE_GB >= 15.0`, `O(1)` decode RAM (`<= 4.2 GiB` CPU RGB buffer, `MIN_RELAY_HOST_RAM_GB >= 12.0 GiB`), fenced `36000 s` `SESSION_SOFT_LIMIT_HANDOFF` -> `runtime.unassign()`, `{Web Delivery Packaging}` (`web_<id>.mp4 <= 25%` +faststart, non-black `poster_<id>.jpg <= 150 KiB`, `video_meta.json`, atomic `feeds/catalog.json`), `PLATODOOM_BATCH_RECEIPT_JSON`, and `runtime.unassign() <= 30 s` of empty queue.
     - Verify `Qwen_Image_2_1_Studio.ipynb` accepts `refs/` (including `refs/state_variants/`) and `channels/<cid>/sets/` reads, enforces `num_images_per_prompt = 1` & `<= 10` refs/edit, preserves clean `failed/WORKER_LOST` handling for GCS-existence resume, emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), sets `image_studio/session/active.json` `offline`, and calls `runtime.unassign()`.
  - **STRICTLY OUT OF SCOPE FOR PART 5 (DO NOT TOUCH):** Do NOT edit `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, ANY `platodoom/*.py`, `curation/`, `scripts/`, `web/`, `server/`, `bin/`, `package.json`, `.sandcastle/scan-plan-implement-fs050-part{1..4,6,7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 6 Colab media notebooks and Part 5 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part5_colab_media_notebooks.py` verifying: valid JSON, valid Python AST, `"outputs": []`, `0` hardcoded LLM system prompts, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone`; `0` `seed-vc`/`ComfyUI_Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`precision_override`/`<Audio ` remnants across all 3 video notebooks; live execution of extracted fail-fast `RETIRED_VOICE_MODE` and per-clip Realism LoRA router helpers; live execution of extracted Direct Studio `active.json` OCC heartbeat + unconditional `finally` `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` + `offline` + `runtime.unassign()` teardown on both success and induced exception; `Qwen_Image_2_1_Studio.ipynb` prefix allowlist (`refs/state_variants/` + `channels/<cid>/sets/`) and receipt check; `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` untouched; and update superseded FS-046/FS-047 Part 3 voice-swap notebook tests so the suite stays 100% green.

## Seed Specification (`functional_specification_050.md`)
# Functional Specification 050: Parallel Live Director Production Room, Base-Anchored World Deltas, Pure Native MiniMax-H3 Audio, Universal Provider-Agnostic LLM Layer & Sequential 1-GPU Colab Orchestration

**Document ID:** `functional_specification_050`  
**Status:** Pure Functional Requirements Specification — **Strictly Descriptive & Implementation-Free (`DO NOT CODE YET`)**  
**Authoritative Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.  
**Primary Reference Documents:**
- [platodoom/films_prompts/README.md](file:///Users/diesel/desktop/platodoom-cli/platodoom/films_prompts/README.md) (Externalized System Prompt Suite)
- [docs/qwen_image_2_1_prompt_syntax_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/qwen_image_2_1_prompt_syntax_research.md) (`Qwen/Qwen-Image-2.1` T2I & Single-/Multi-Image Edit Contracts)
- [docs/voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voice_cloning_and_minimax_h3_research.md) (MiniMax-H3 Native Audio Limits & `fal/MiniMax-H3-Realism-People-LoRA` Speech Degradation Audit)

---

## 1. Executive Objective & Scope Boundaries

### 1.1 Desired `{functionality}`
Deliver an end-to-end, open-source-shippable `platodoom` / `platodoom films` narrative-to-video system with zero mandatory dependence on local `agy` (while defaulting cleanly to `agy-local` when `agy` is present on `PATH`) that turns any narrative input—from a concise film concept up to a full multi-chapter book on one shared channel—into rendered, web-packaged video across seven integrated capabilities:

1. **Externalized 12-Prompt Markdown Architecture & Synchronized Packaging:** Store all 7 Director prompts and all 5 LLM model-compiler prompts as raw affirmative `.md` files in `platodoom/films_prompts/` loaded dynamically from disk at runtime (zero hardcoded LLM system prompts in Python or Colab `.ipynb` notebooks), shipped identically across `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py`, with clean fresh workspace defaults (`compiler_backend: "auto"`, `colab.max_concurrent_sessions: 1`, zero `batch.compile_timeout_sec`).
2. **Parallel Live Director Production Room (`00`–`05c`):** Partition long inputs upfront with zero-tool `00_scene_marker`, then run concurrent live Director workers (`01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a`/`05b`/`05c`) over a single local atomic chapter workspace using fast-pathed `films_context` (read-only structured lookup) and `films_message` (async notes and non-blocking requests protected by a Single-Hop Reply Invariant), converging at quiescence and a deterministic Pre-Image Coherence Gate.
3. **Base Visual References & Open Base-Anchored World Deltas (Phase 2 — `Qwen-Image-2.1`):** Generate brand-new `v0_base` references (`05a` species-neutral natural-stance frontal orthographic subjects, `05b` establishing plates, `05c` isolated object sheets) and content-addressed, deduplicated Base-Anchored World-Delta variants (`refs/state_variants/<entity_id>/<state_hash>.png`) edited directly from immutable `v0_base` using open entity-scoped lowercase `snake_case` `delta_key` tracking (`SET` / `REPLACE` / `CLEAR`), with expanded `platodoom/image_studio.py` prefix/promotion gates and deterministic GCS object-existence resume after `WORKER_LOST`.
4. **100% Pure Native MiniMax-H3 Audio Only for Video:** Assign every speaking subject (including `appears_visually: false` off-screen/voiceover speakers) one immutable 6-key acoustic JSON `voice_profile` separate from momentary per-shot `delivery`. Remove all existing non-native video voice modes (`voice_swap`, `precision_override` / `dialogue_assembler.py` video coupling, and `legacy_timbre` / `<Audio 1..3>` / website `voice_refs`) across all video workflows, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`, Python modules, and all 3 MiniMax video notebooks, while keeping standalone `platodoom/voice_studio.py` + `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` intact for standalone audio.
5. **Immutable `ref_id` Registry & Stateless Zero-Halo MiniMax-H3 Compilation:** Assign every visual image an immutable unique `ref_id` mapped 1-to-1 to `<Picture K>` / `<Subject S>` (`1 <= count <= 9`) with fail-fast slot validation (eliminating silent slot-clamping in `channels.py`). Compile every Clip `N` statelessly for `"cut"`-based sequences by default, honoring Director `framing`/`motion` and explicit `already_visible_on_ref` vs. `occurs_in_this_shot` state without cross-clip prose bleeding, regex word-blocklists, or spoken-word stopwatch hints, and enforce Realism LoRA (`r34l1sm`) strictly **per clip** (100% OFF on talking clips, preserved on silent clips in the same photorealistic chapter).
6. **Universal Provider-Agnostic LLM Layer, 3-Tier Thinking Controls, Zero Arbitrary Compile Timeouts & Single-Owner Website Compilation:** Unify all creative LLM compilation surfaces behind one registry spanning Lane 1 HTTP APIs (Hugging Face Inference Router defaulting to `Qwen/Qwen4-35B-A3B` at `"high"`, generic OpenAI-compatible with presets, Direct Anthropic, Direct Gemini) and Lane 2 local CLIs (`agy`, `claude`, `codex`, `gemini`), governed by a 3-tier thinking capability contract. Remove all legacy `20s`–`75s` compile timeouts, run local compilations as cancellable async background jobs with POSIX process-group cleanup, convert `{Public TikTok-Style Website}` compile endpoints to immediate `HTTP 202 Accepted` + async background compilation + polling, and remove the duplicate `PENDING_COMPILE` compile sweep from `platodoom/batch_orchestrator.py` so `platodoom/web_api.py` is the sole website compile owner.
7. **Strictly Sequential 1-GPU Colab Orchestration (4-Plane Cross-Process Lock):** Enforce `<= 1` active Colab GPU across all 8 notebooks and all local processes via a 4-plane exclusivity lock (including updating all 3 `{Direct Studio Notebook}`s to publish fenced GCS `active.json` and call `runtime.unassign()` unconditionally, fixing `serve_sandcastle_vllm.ipynb`'s `0.0` idle default, and replacing the 4 isolated in-memory dicts in `platodoom/films_colab.py` with one shared cross-process lockfile). Execute Phase 1 → Phase 2 (`Qwen_Image_2_1_Studio.ipynb` + verified `runtime.unassign()`) → Phase 3 (100% GCS asset pre-flight lock → `{FIFO Batch Notebook}` `MiniMax_H3_Episode_Batch.ipynb` with per-clip checkpointing, multi-session continuation across `36000 s`, and `{Web Delivery Packaging}`).

### 1.2 Scope & Preservation Boundaries
- **Implementation-Free Contract (`DO NOT CODE YET`):** Defines strictly functional requirements, external contracts, schemas, operational budgets, edge cases, and measurable `{correct required outputs}`.
- **Preserved Existing Surfaces:** Retain without regression: `{Custom Clip Builder}` (with pure native MiniMax audio and preserved manual `start_frame` / `middle_frame` / `end_frame` uploads), `Seed Bank Montage`, `Character Swap`, `Qwen-Image-2.1` Image Studio, standalone `Voice Studio` (`platodoom/voice_studio.py` + `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`), zero-LLM `verbatim` / `raw` fast paths, `{Direct Studio Notebook}`s, `{FIFO Batch Notebook}`s, `{Web Delivery Packaging}`, and `{Public TikTok-Style Website}` (migrated to pure native audio + async `202` compilation).
- **Separate Non-LLM Builder:** `platodoom/person_ortho.py` (`build_person_ortho_prompts()`) is a deterministic direct Gemini image-generation prompt builder separate from the 12 externalized LLM system prompts.

---

## 2. Verified Codebase & Live Provider Baseline

Every removal, fix, and operational constraint in this specification is anchored directly to verified repository state on `/Users/diesel/desktop/platodoom-cli`, host measurements, and live read-only provider probes:

| ID | Verified Current State (Directly Inspected) | Required Action in Spec 050 |
|---|---|---|
| **B-01** | **Packaging Exclusion, 184-Entry Manifests & Fresh Defaults:** [package.json](file:///Users/diesel/desktop/platodoom-cli/package.json#L37) excludes `"!platodoom/films_prompts/**"`. [bin/platodoom.mjs](file:///Users/diesel/desktop/platodoom-cli/bin/platodoom.mjs#L15-L201) and [platodoom/bundle.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/bundle.py#L29-L215) list 184 identical runtime files (`13.13 MiB`) with `0` entries under `platodoom/films_prompts/`. Fresh config defaults set `colab.max_concurrent_sessions: 3`, `batch.compile_timeout_sec: 45.0`, `compiler_backend: "agy-local"`, and `default_compiler_backend` key drift on `character-swap` (`bin/platodoom.mjs:387` vs `config.py:129`). | Remove the `package.json` exclusion; add all 12 `.md` prompts and new modules identically to both `RUNTIME_BUNDLE_MANIFEST`s; unify fresh defaults to `compiler_backend: "auto"`, `colab.max_concurrent_sessions: 1`, and omit `batch.compile_timeout_sec`. |
| **B-02** | **Five Hardcoded LLM System Prompts & CLI Startup Overhead:** All 5 LLM model-compiler prompts live inline in Python (`episode_compiler.py:151`, `image_prompt_compiler.py:73,90`, `character_swap.py:868,883`); `0` LLM system prompts exist in `notebooks/*.ipynb`. Standard CLI dispatch executes 4× SHA-256 hashing over 184 files (`~244 ms`), `pythonHasCoreDeps()` (`~225 ms`), and imports 35,096-line `platodoom/films.py` (`~85 ms`, vs `~23 ms` pure Python stdlib). | Extract all 5 compiler prompts into `platodoom/films_prompts/*.md` and load all 12 `.md` prompts dynamically from disk (`PROMPT_FILE_MISSING` fail-fast). Fast-path `films context` / `films message` at the top of `bin/platodoom.mjs` and `platodoom/cli.py`. |
| **B-03** | **Legacy Video Voice Modes Across Video Engine & Website:** `channels.py`, `episode_compiler.py`, `films.py`, `films_colab.py`, `batch_queue.py`, `dialogue_assembler.py`, all 3 MiniMax video notebooks, AND `{Public TikTok-Style Website}` (`web/js/create-deck.js`, `web/js/api-client.js`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`) currently wire `voice_swap` (`Seed-VC`/`RVC`/`RoFormer`), `precision_override` (`dialogue_assembler.py`), `legacy_timbre` / `<Audio 1..3>` / `voice_refs`, and `default_character_ref` auto-stamping/promotion (`films.py:12250-12316,14021-14041`). [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md#L44) cites `<= 3 voice limits` under `{Custom Clip Builder}`. | Remove all 3 non-native video voice modes across every video workflow, website frontend/backend, and all 3 video notebooks; fail fast with `RETIRED_VOICE_MODE` on legacy payloads; update `{Custom Clip Builder}` in `LANGUAGE.md`; keep standalone `voice_studio.py` + `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` intact. |
| **B-04** | **MiniMax-H3 Validator, Compiler & Episode-Wide LoRA Defects:** `channels.py` enforces two lexical blocklists (`PROHIBITED_FABRICATED_ANATOMY_PATTERNS`, `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS`), silently rewrites/clamps out-of-range slots in `_to_subject_tokens()` (`L5955-6010`) to `"another character"` / slot `0`, injects `"Candid handheld view"` (`channels.py:6071`, `episode_compiler.py:6246`), and downgrades Realism LoRA (`r34l1sm`) **episode-wide** via `has_talking_clips` (`channels.py:7895-8015`, `films.py:29368-29452`) even though `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Episode_Engine.ipynb` already bypass it per talking clip. `episode_compiler.py` injects `_dialogue_word_pacing_hint()` (`L1378-1414`), `prev_desc[:1400]` (`L1530`), and random `camera_styles` draws (`L5160-6067`). | Delete both `PROHIBITED_FABRICATED_*` blocklists; replace all silent slot-clamping helpers with fail-fast `INVALID_PICTURE_SLOT`; remove `prev_desc[:1400]`, random `camera_styles`, `"Candid handheld view"`, and `_dialogue_word_pacing_hint()` on Director clips; switch Realism LoRA disablement strictly to per-clip talking detection (`realism_lora_active`). |
| **B-05** | **Image Studio Gates, Notebook Prefix Allowlists, Dual Provenance & `WORKER_LOST`:** All 3 Image Studio path/promotion gates live exclusively in `platodoom/image_studio.py` (`ALLOWED_MEDIA_PROXY_PREFIXES = ("image_studio/", "refs/")`, `derive_reference_source_kind()`, `promote_output_to_reference_library()`). All 5 MiniMax notebooks exclude `image_studio/` and already allow `refs/` and `channels/`. `visual_styles.py` (`resolve_effective_clip_provenance()`) requires **both** `provenance == "stylized"` and a matching non-empty `style_label`. `Qwen_Image_2_1_Studio.ipynb` marks interrupted jobs `failed/WORKER_LOST` and deletes their `image_studio/inbox/<job_id>.json` pointers. | Expand all 3 `image_studio.py` gates atomically for `channels/<cid>/sets/` reads and `refs/state_variants/<entity_id>/<state_hash>.png` zero-download promotion with persisted `provenance` + `style_label` metadata; reconcile Phase 2 resume directly against live GCS target object existence. |
| **B-06** | **Siloed Compilers, Hardcoded Effort Overrides & 3 Verified Thinking Bugs:** Backends are fragmented across 4 modules; `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`, and `curation/api_client.py` hardcode `DEFAULT_AGY_COMPILER_EFFORT = "medium"`, `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"`, and `enable_thinking = False`. Three concrete bugs were verified live: (1) `episode_compiler.py` & `image_prompt_compiler.py` pass both effort-suffixed `--model` and `--effort` to `agy`, crashing with Exit `1`; (2) `gemini_compiler.py:146-184` concatenates `part.thought == True` blocks into JSON and hardcodes `temperature: 0.4` (`0.3` in `image_prompt_compiler.py`); (3) `serve_sandcastle_vllm.ipynb` Cell 4 omits `"supports_enable_thinking"` from `GET /v1/models` and drops `"minimal"`, `"xhigh"`, `"max"`, and nested `reasoning` objects in `_extract_caller_thinking_flag`. | Unify all surfaces behind one provider registry with the 3-tier thinking capability contract; remove all hardcoded effort/thinking-off overrides; fix all 3 verified bugs. Reuse existing `0o600` `HF_TOKEN` store (`config.py`, `films.py`). |
| **B-07** | **Live Hugging Face Inference Router & Hub Metadata Behavior:** Live probes confirmed `router.huggingface.co/v1` is OpenRouter-backed: `GET /v1/models` exposes top-level `architecture.input_modalities` and `reasoning` plus per-provider `supported_parameters` (`0` list `chat_template_kwargs`) and heterogeneous `max_completion_tokens` (`Qwen/Qwen4-35B-A3B`: `8` live providers spanning `32,768`–`943,718`, `supported_efforts: ["xhigh","high","low","none"]`, default `"high"`, `"none"` disable—zero `"off"`). Single-model `GET /v1/models/{base_id}` requires stripped `:suffix` (alias `:featherless`→`featherless-ai`, `:fireworks`→`fireworks-ai`), omits `architecture.input_modalities` (supplemented authoritatively by `https://huggingface.co/api/models/{base_id}` `pipeline_tag` & `gated`), and returns HTTP `200` with `providers: []` for unhosted Hub models. | Implement exact Tier 1 live probing combining `/v1/models`, `/v1/models/{base_id}`, and Hub `/api/models/{base_id}`; reject `providers: []` / missing live pinned providers fail-fast; send strictly one wire control (`reasoning_effort` OR `reasoning` object); cap `max_tokens` safely against active provider ceilings; inspect HTTP `200` in-body/SSE errors and reasoning starvation. |
| **B-08** | **Legacy `20s`–`75s` Compile Timeouts & Dual Website Compile Ownership:** Legacy compile timeouts exist across 8 files (`config.py`, `gemini_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`, `episode_compiler.py`, `web_api.py`, `batch_orchestrator.py`, `web/js/api-client.js`). `web_api.py` blocks HTTP `POST` synchronously behind Cloudflare's `100s` HTTP `524` limit and its own `60s` socket timeout, while `batch_orchestrator.py` Step 2 runs a duplicate `sweep_pending_compile_jobs` sweep. | Remove all arbitrary LLM compile timeouts across all 8 files (retaining short non-LLM connect/probe/media/reap timeouts); execute local compilations as cancellable async jobs; convert `web_api.py` submissions to immediate `HTTP 202 Accepted` + async background compile + startup orphan reconciliation; remove `sweep_pending_compile_jobs` from `batch_orchestrator.py`. |
| **B-09** | **8 Colab Notebooks, 4 Isolated In-Memory Dicts & `8.0 GiB` Host Reality:** `Qwen_Image_2_1_Studio.ipynb`, `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, and both `{FIFO Batch Notebook}`s call `runtime.unassign()`, whereas all 3 `{Direct Studio Notebook}`s (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) lack both GCS `active.json` and `runtime.unassign()`, and `serve_sandcastle_vllm.ipynb` defaults `PLATODOOM_CELL6_MAX_IDLE_SEC = 0.0`. `platodoom/films_colab.py` isolates exclusivity across 4 separate in-memory dicts. Target host has `8.0 GiB` RAM (cold `agy --version` alone uses `138.9 MiB` RSS; live CLI agents use `250–450 MiB`). | Update all 3 `{Direct Studio Notebook}`s with fenced `5 s` `active.json` heartbeats, `offline` transitions, and unconditional `runtime.unassign()`; set `serve_sandcastle_vllm.ipynb` default idle ceiling to `1800.0 s`; replace the 4 isolated dicts as launch gates with `~/.platodoom/locks/colab_gpu_session.json` + 4-Plane Exclusivity Lock; bound Lane 2 CLI concurrency on `8.0 GiB` hosts. |

---

## 3. Functional Requirements (`{functionality}`)

### 3.1 Externalized 12-Prompt Markdown Architecture, 3-Manifest Packaging & Fresh Defaults

1. **Canonical 12-Prompt Directory (`platodoom/films_prompts/`):**
   Every LLM system prompt for `platodoom films` lives as raw UTF-8 Markdown (zero YAML frontmatter, zero commentary) dynamically loaded from disk under the active runtime root (`PLATODOOM_RUNTIME_ROOT` or package root):
   - **7 Director Production Room Prompts (present on disk):** `00_scene_marker.md`, `01_screenwriter.md`, `02_entity_finder.md`, `04_shot_director.md`, `05a_subject_visual_brief.md`, `05b_setting_visual_brief.md`, `05c_asset_visual_brief.md`.
   - **5 LLM Model-Compiler Prompts (extracted from Python):** `minimax_h3_ref2va.md` (`episode_compiler.py`), `qwen_image_2_1_t2i.md` & `qwen_image_2_1_edit.md` (`image_prompt_compiler.py`), `character_swap_true_replace.md` & `character_swap_refiner.md` (`character_swap.py`).
2. **Dynamic Loading & Zero Hardcoding:** Remove all 5 inline LLM system prompt constants from Python and forbid hardcoded LLM system prompts in Python modules and Colab `.ipynb` notebooks. Missing, unreadable, or empty prompt files MUST fail fast immediately with `PROMPT_FILE_MISSING` naming the filename and resolved path.
3. **Four Universal Prompt Authoring Invariants (All 12 Prompts):** Every prompt obeys: (1) zero examples or concrete sample nouns, (2) strictly affirmative phrasing with zero prohibitive rules, (3) zero stopwatch guessing (frame tiers, reference caps, slug normalization, and validation belong to deterministic Python), and (4) channel-agnostic, species-/appearance-neutral phrasing driven strictly by structured inputs.
4. **Three-Manifest Sync & Fresh Workspace Config Defaults:**
   - Remove `"!platodoom/films_prompts/**"` from `package.json`, and maintain exact 1:1 parity across `package.json`, `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`), and `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) including all 12 `.md` prompts and all new modules.
   - Fresh configs generated by `bin/platodoom.mjs` and `platodoom/config.py` MUST emit `compiler_backend: "auto"` uniformly across channels (eliminating `default_compiler_backend` key drift on `character-swap` while reading legacy keys cleanly on existing installs), `colab.max_concurrent_sessions: 1`, and omit `batch.compile_timeout_sec`.

---

### 3.2 Parallel Live Director Production Room (`00`–`05c`) & Multi-Chapter Continuity

#### 3.2.1 Upfront Scene Partitioning (`00_scene_marker.md`)
- Runs upfront with **zero tools** strictly on long or multi-scene source texts. Auto-bypasses on short inputs (`<= 4` non-empty paragraphs AND `<= 2,500` characters with no explicit multi-scene headers), launching `01_screenwriter` directly from turn one.
- Consumes `<NUMBERED_PARAGRAPHS>`, `<PARAGRAPH_COUNT>`, and optional `<REVISION_NOTE>`, returning strict JSON `{ "scenes": [{ "scene_index", "start_paragraph", "end_paragraph", "label" }] }`.
- Deterministic Python enforces exact contiguous coverage (`len(scenes) >= 1`, sequential 1-based `scene_index`, `scenes[0].start_paragraph == 1`, `start_k <= end_k <= PARAGRAPH_COUNT`, `start_{k+1} == end_k + 1`, `scenes[-1].end_paragraph == PARAGRAPH_COUNT`, non-empty `label`), retrying with `<REVISION_NOTE>` up to the configured retry limit on `SCENE_PARTITION_INVALID`.

#### 3.2.2 Concurrent Live Workers & Atomic Local Chapter Workspace
- Immediately after partitioning (or from turn one on auto-bypass), all live role pools (`01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a`/`05b`/`05c`) execute concurrently against one local atomic chapter workspace at `~/.platodoom/films/director/<channel_id>/<chapter_id>/` (`0o700`, temp-file + `fsync` + `os.replace`, optionally mirrored asynchronously to `{GCS Single Source of Truth}` under `channels/<channel_id>/director/<chapter_id>/`).
- **Optimistic Version-Checked Commits:** Every workspace JSON record carries a monotonic integer `version`. Commits verify `expected_version == current_version`; stale concurrent writers fail cleanly with `WORKSPACE_VERSION_CONFLICT`, refresh, and retry within the configured cap with zero lost overwrites.
- **Event-Driven Dispatch & Host-Bounded Concurrency:** Work dispatches immediately as upstream artifacts commit (`01` scene commits trigger incremental `02` reconciliation and `04` shot direction once scene entities lock; brand-new visual entities from `02` immediately trigger `05a`/`05b`/`05c` briefs concurrently with remaining scenes). Concurrency adapts to the active backend: Lane 2 local CLI workers cap at `<= 2` concurrent child subprocesses by default on `8.0 GiB` workstations (configurable up to hard max `<= 3`), Lane 1 cloud APIs cap to bounded async fan-out (`<= 4` default respecting provider RPM), and single-GPU self-hosted servers cap to their active slot budget (`<= 2`).

#### 3.2.3 Role Contracts (`01`–`05c`) & Multi-Shot `"cut"` Sequences
- **`01_screenwriter.md` (`films_context`, `films_message`):** Converts each assigned `<SCENE_SCOPE>` (or short concept) into scenes with unique scene-scoped `beat_id`s, shared `sequence_id` groupings for extended speeches and sustained action passages (`""` for standalone beats), four beat types (`on_screen_speech`, `off_screen_speech`, `voiceover`, `visual`), one speaker turn per beat, verbatim spoken wording across split beats, momentary `delivery`, visible-only `subjects`, and observable `visuals`/`sound`.
- **`02_entity_finder.md` (`films_context`, `films_message`):** Incrementally reconciles `subjects`, `settings`, and `assets` (`prop` / `weapon` / `vehicle`) across committed scenes and incoming registration requests. Emits `existing_entity_id` (`string | null`) for non-clobbering atomic upsert (deterministic Python mints canonical `entity_id`/`ref_id` for `null` entries and maintains the World-Delta ledger), matches `<CHANNEL_ROSTER>` (`refs/{people,scenes,assets}/`, `channels/<cid>/sets/`, chapter attachments, prior chapters), tracks monotonic `appears_visually: boolean` (`false` for voice-only/off-screen speakers), and locks one appearance-neutral 6-key JSON `voice_profile` per speaking subject (`null` for silent subjects).
- **`04_shot_director.md` (`films_context`, `films_message`):** Directs each committed scene into ordered `"cut"` shots (`transition_from_previous: "cut"`) specifying `beat_ids`, `sequence_id`, qualitative `pacing` (`"brief"` → `124f`, `"standard"` → `243f`, `"extended"` → `362f` at `24 fps` mapped deterministically in Python), `1..9` `visible_asset_ids` (`appears_visually == true` for all visible subjects, 1:1 parity with entities depicted in prose), pure text `framing` (shot scale, angle, framing geometry, placement/facing, lighting, entering state) and `motion` (this shot's action, reactions, and camera work alone), verbatim chronological `dialogue[]` (`speaker_id`, `speech_type`, `text`, momentary `delivery`), open entity-scoped `world_deltas[]`, diegetic `sound`, and factual `scene_end_state[]`.
- **`05a` / `05b` / `05c` Visual Designers (`films_context`, `films_message`):** Author `{ "visual_brief": "string" }` keyed by `<ENTITY_ID>` for brand-new visual entities (`matched_roster_id: null`, not user-uploaded, and `appears_visually: true` for subjects), keeping mid-chapter World Deltas separate. Whenever later scenes commit or incoming `films_message` advisories surface permanent baseline traits prior to Phase 2, the designer revises that entity's `v0_base` brief in place before image synthesis starts.

#### 3.2.4 Fast-Pathed `films_context`, `films_message`, Live UI & Pre-Image Coherence Gate
1. **`films_context` (Strictly Read-Only, Fast-Pathed `<= 50 ms`):**
   - Operations: `list` (inventory + IDs + versions), `search` (ranked field/text lookup returning exact `(kind, id)` excerpts), and `get` (complete schema-typed JSON record by `(kind, id)` with zero raw byte-slicing).
   - Fast-pathed at the top of both `bin/platodoom.mjs` and `platodoom/cli.py`, bypassing 4× manifest hashing, `yaml`/`pydantic` probes, and `platodoom/films.py` import into a pure-stdlib workspace tool module.
   - **Stall Detection:** Tracks normalized `(tool, op, args_hash)` calls; repeating an identical unchanged query returns a deduplication notice and aborts wedged turns after `3` consecutive non-advancing calls (`WORKER_TOOL_LOOP_STALL`).
   - **Tool-Less Model Behavior:** Fails fast pre-flight with `TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless the operator explicitly opts into **Direct-Context Mode** (which injects deterministic bounded workspace snapshots into role inputs and applies the identical validation gates).
2. **`films_message` (Async Peer Coordination & Anti-Deadlock):**
   - Persists structured messages (`message_id`, `from_role`, `to_role`, `needs_reply`, `reply_to_message_id`, `artifact_refs`, `body`, `created_at`, `status`) across all concurrent roles (`01`, `02`, `04`, `05a`/`05b`/`05c`).
   - Supports **fire-and-forget advisories (`needs_reply: false`)** and **non-blocking targeted requests (`needs_reply: true`)** that pause strictly the single dependent work item while the sender continues on independent work.
   - **Single-Hop Reply Invariant:** While servicing an incoming `needs_reply: true` request, a worker resolves it directly in one hop against the workspace via local edits and read-only `films_context` only; any nested `needs_reply: true` emission is blocked immediately at the tool boundary with `MESSAGE_RECURSION_BLOCKED`.
   - **Isolation, Redaction & Bounded Retries:** Both tools confine all reads/writes strictly to `<channel_id>/<chapter_id>` (plus read-only same-channel prior chapters), rejecting traversal or cross-channel probes (`WORKSPACE_SCOPE_VIOLATION`) and scrubbing all secrets before persistence or streaming. All repair/revision loops enforce configurable per-item retry bounds (`max_revisions`, default `3`), failing fast with `REVISION_LIMIT_EXCEEDED`.
3. **Live Production Room UI & Deterministic Pre-Image Coherence Gate:**
   - Streams live worker status, committed artifacts, `films_message` threads, and gate diagnostics, supporting inline operator **inspect**, **edit** (version bump + scoped downstream invalidation), and **cancel** (clean process termination preserving committed checkpoints).
   - Phase 1 concludes only at **quiescence** (`0` active workers, `0` open `needs_reply: true` requests) followed by the zero-LLM **Pre-Image Coherence Gate** validating: (1) contiguous paragraph/beat/verbatim-dialogue coverage, (2) valid `entity_id` / `appears_visually == true` / `1..9` `visible_asset_ids`, (3) valid 6-key `voice_profile`s & off-screen/voiceover exclusion from `visible_asset_ids`, (4) valid `delta_key` `SET`/`REPLACE`/`CLEAR` state machine, (5) complete `v0_base` briefs for all brand-new visual entities, and (6) clean `sequence_id` / `"cut"` / `pacing` bindings. Violations dispatch bounded targeted repairs or halt cleanly (`COHERENCE_GATE_FAILED`) before touching a Colab GPU.
4. **Multi-Chapter Sequential Book Continuity:** Completing Chapter `K` persists `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (mirrored to `{GCS Single Source of Truth}`) carrying canonical `entity_id`s, aliases, promoted `v0_base` refs, locked 6-key `voice_profile`s, closing `scene_end_state`, and surviving active World Deltas—automatically seeding Chapter `K+1`'s `<CHANNEL_ROSTER>`, `<ENTERING_STATE>`, and read-only `prior_chapters` lookup.

---

### 3.3 Base References, Open World Deltas & Phase 2 `Qwen-Image-2.1` Execution

#### 3.3.1 Baseline Reference Contracts (`05a` / `05b` / `05c` → `qwen_image_2_1_t2i.md`)
- **`05a` Subjects (`refs/people/<entity_slug>.png`):** Single isolated complete full-form figure centered in a strict `0°` frontal orthographic view, eye-level parallel framing, clean open backdrop margin on all four sides. Bipedal forms use an upright symmetrical natural neutral standing stance (arms resting naturally down leaving clear separation from torso and legs, feet flat shoulder-width apart pointing straight forward, head-to-foot intact); all other forms use a complete symmetrical frontal orthographic view with defining structural traits clearly separated. Smooth continuous solid `#FFFFFF` studio backdrop by default, or a contrasting plain solid neutral studio backdrop whenever the subject is predominantly white or luminous, under flat diffuse even studio light, rendered in full color matching `<CHANNEL_AESTHETIC>`. Studio params: `wh_ratio="1:1"`, `resolution_tier` in `{"1k", "2k"}`, `num_images_per_prompt=1`.
- **`05b` Settings (`refs/scenes/<entity_slug>.png`):** Standalone establishing environment plate depicting solely the setting and stationary elements organized across foreground/midground/background using explicit positional phrases, lighting/depth aligned with `<CHANNEL_AESTHETIC>`, canvas `wh_ratio` matching chapter framing.
- **`05c` Assets (`refs/assets/{props,weapons,vehicles}/<entity_slug>.png`):** Single complete object centered with clean margin on a contrasting plain solid neutral studio backdrop under even diffuse illumination (`wh_ratio="1:1"`, `resolution_tier` in `{"1k", "2k"}`).
- **T2I Compilation Invariants (`qwen_image_2_1_t2i.md`):** Third-person declarative present-tense English, zero imperative openers or quality buzzwords, straight double quotes `"..."` for literal visible text, zero `<imageK>` tags, `ratio_follow=""`, and zero unquoted aspect ratios, pixel dimensions, or resolution tiers (`1k`/`2k`/`4k`) inside prompt prose (`RATIO_OR_RES_IN_PROMPT`).

#### 3.3.2 Open World-Delta Tracking & Immutable `v0_base` Anchor Editing (`qwen_image_2_1_edit.md`)
- **Ephemeral vs. Persistent Separation:** Transient in-shot movement/expressions stay strictly in shot `motion` (`0` images generated). Lasting cross-shot visual mutations across subjects, settings, or assets emit `world_deltas[]` entries: `{ entity_id, delta_key, operation, visual_state }`, where `delta_key` is an open entity-scoped lowercase `snake_case` slug (`^[a-z][a-z0-9_]{1,47}$`), `operation` is `"SET"` (new key), `"REPLACE"` (update active key reusing exact slug), or `"CLEAR"` (remove active key reusing exact slug with `visual_state == ""`).
- **Deterministic Replay & Content-Addressed Deduplication:** Chronological replay computes each entity's active delta map per shot. Reducing the map to `{}` via `CLEAR` reverts to immutable `v0_base` (or active `v1_act_base`) with `0` GPU renders. Each non-empty cumulative state hashes `(anchor_ref_id + generation, sorted (delta_key, normalized visual_state), sorted equipped canonical asset ref_ids + generations)` via SHA-256 to one deduplicated destination `refs/state_variants/<entity_id>/<state_hash>.png`.
- **Immutable Anchor Law (Never Chain `v1 → v2 → v3`):** Every variant is edited **directly from immutable `v0_base`** (or explicit Act Base `v1_act_base`) applying all active deltas at once via `qwen_image_2_1_edit.md`:
  - **1-Image Edit (`reference_count == 1`):** Imperative action verb, **zero `<image1>` tag** in prose (`SINGLE_EDIT_EXPLICIT_TAG`), `ratio_follow="<image1>"`, `wh_ratio=""`, concrete description of active deltas only plus abstract preservation of identity, pose, untouched traits, framing, lighting, and backdrop.
  - **2-Image / Multi-Ref Edit (`reference_count == 2..10`):** Triggered when active deltas equip/attach tracked canonical assets by locked `entity_id`; `<image1>` = immutable base anchor (`ratio_follow="<image1>"`), `<image2>..<imageK>` = promoted canonical asset PNGs, every attached slot explicitly cited with zero-space lowercase tags.
- **Explicit Narrative Act Base Promotion (`v1_act_base`):** Wholesale permanent redesigns across story acts may promote a new named immutable Act Base (`refs/{people,scenes,assets/<sub>}/<entity_slug>_act<N>.png`), resetting active deltas to `{}` anchored to `v1_act_base`.
- **Transition-Shot vs. Downstream-Shot Binding:** The transition shot carrying `world_deltas[]` binds the entity's **prior entering-state `ref_id`** and depicts the change live in `motion`; all subsequent shots bind strictly the single active variant `ref_id` (never attaching both base and variant simultaneously).

#### 3.3.3 Phase 2 Sub-Batches, Atomic `image_studio.py` Gate Expansion & `WORKER_LOST` Resume
1. **Two Ordered Sub-Batches (`Qwen_Image_2_1_Studio.ipynb`, `num_images_per_prompt = 1`):**
   - **Sub-Batch 1:** Brand-new `v0_base` / `v1_act_base` PNGs → immediate zero-download GCS `rewriteTo` promotion to `refs/{people,scenes,assets/{props,weapons,vehicles}}/<slug>.png`.
   - **Sub-Batch 2:** Deduplicated Base-Anchored World-Delta variants (starts strictly after all required Sub-batch 1 anchors and equipped assets exist in GCS) → immediate zero-download promotion to `refs/state_variants/<entity_id>/<state_hash>.png`.
   - **Mandatory Dual Provenance Tagging:** Whenever `visual_style.is_stylized == true`, promotion MUST persist **both** `provenance = "stylized"` **and** a non-empty `style_label` verified by `style_label_matches_visual_style() == True` onto GCS custom metadata and the entity registry (`MISSING_STYLE_LABEL` fail-fast on omission); photorealistic channels persist `provenance = "raw_photo"` and `style_label = ""`.
2. **Atomic Expansion of All 3 Gates in `platodoom/image_studio.py`:**
   - **Gate 1 (`ALLOWED_MEDIA_PROXY_PREFIXES` / `validate_media_proxy_path()`):** Permit `image_studio/...`, `refs/...` (including `refs/state_variants/<entity_id>/<state_hash>.png`), and strictly `channels/<cid>/sets/<filename>` (rejecting non-set `channels/<cid>/*` with HTTP `403 FORBIDDEN_MEDIA_PATH` and any traversal/control chars with HTTP `400 INVALID_MEDIA_PATH`).
   - **Gate 2 (`derive_reference_source_kind()`):** Deterministically accept all Gate-1 read prefixes identically across `image_studio.py` and `image_prompt_compiler.py`.
   - **Gate 3 (`promote_output_to_reference_library()`):** Support zero-download `rewriteTo` promotion to `refs/{people,scenes,styles}/...`, `refs/assets/{props,weapons,vehicles}/...`, and `refs/state_variants/<entity_id>/<state_hash>.png` (strict slug/hex validation, `.png` extension, atomic `provenance` + `style_label` metadata persistence).
3. **Warm Operator Re-Roll, Anchor Cascade & `WORKER_LOST` Resume:**
   - Operators may inspect and selectively re-roll any individual asset while `Qwen_Image_2_1_Studio.ipynb` is warm; re-rolling a base anchor or equipped canonical asset automatically invalidates and queues selective re-renders of dependent `refs/state_variants/...` PNGs.
   - After a `WORKER_LOST` disconnect (where orphaned running jobs are marked `failed/WORKER_LOST` and their inbox pointers deleted), Phase 2 resume reconciles the chapter's Phase 2 manifest directly against live GCS object existence: skips already-promoted PNGs (`0` duplicate GPU renders), finishes zero-download promotion for any completed unpromoted `out_01.png`, and enqueues strictly missing targets in Sub-batch 1 → Sub-batch 2 order.
   - Phase 2 releases its GPU via `image_studio/session/control.json` shutdown and verified `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`) + `active.json` `state == "offline"` before Phase 3 may start.

---

### 3.4 100% Pure Native MiniMax-H3 Audio & Legacy Video Voice Mode Removal

1. **Canonical 6-Key JSON `voice_profile` Schema:**
   Every speaking subject carries an immutable 6-key JSON object (`null` for silent subjects):
   ```json
   {
     "language": "string",
     "pitch": "string",
     "timbre": "string",
     "pace": "string",
     "cadence": "string",
     "accent": "string"
   }
   ```
   - `language`: required non-empty canonical label from MiniMax-H3's 11 stable languages (`Arabic`, `Chinese`, `English`, `French`, `German`, `Italian`, `Japanese`, `Korean`, `Portuguese`, `Russian`, `Spanish`).
   - `pitch`, `timbre`, `pace`, `cadence`: required non-empty, permanent, purely acoustic, appearance-neutral baseline descriptors.
   - `accent`: populated strictly when stated in the script, `<CHANNEL_ROSTER>`, or `<CHANNEL_IDENTITY>` (`""` otherwise).
   - Enforces exact 6-key validation (`INVALID_VOICE_PROFILE` / `MISSING_VOICE_PROFILE`), cross-cut/cross-chapter immutability (`VOICE_PROFILE_DRIFT`), strict separation from momentary per-shot `delivery`, and `appears_visually: false` support for voice-only/off-screen speakers (`NON_VISUAL_ENTITY_IN_FRAME` if placed in `visible_asset_ids`).
2. **Deterministic Native Dialogue Rendering:**
   - `<d>[Language] ...</d>` tags and chronological speaker IDs `(S1)`, `(S2)`, ... appear exclusively inside `detailed_description:`.
   - Locked `voice_profile` acoustics and momentary `delivery` render in English prose outside `<d>...</d>`, with verbatim spoken words inside `<d>`.
   - On-screen speech binds `<Subject s> (Sx)` strictly to animate visual subjects (never `set`/`style`, `INVALID_SPEAKER_SLOT_KIND`).
   - Off-screen speech and voiceover omit the speaker from `visible_asset_ids` / visual slots and emit `Off-screen speaker (Sx)` + locked acoustic profile + delivery + `says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.`
3. **Complete App-Wide Removal of Legacy Video Voice Modes:**
   - Every video clip across Director chapters, Episode Studio, `{Custom Clip Builder}`, and `{Public TikTok-Style Website}` runs strictly in `"native"` audio mode (`dialogue_mode` in `{"non_verbal_only", "dialogue_allowed"}`, `1 <= visual_refs <= 9`, `0` audio refs).
   - Remove all video-pipeline support for `voice_swap` (`Seed-VC v2.0`, `RVC v2`, `Mel-Band RoFormer`, `WASAudioReverb`), `precision_override` (`platodoom/dialogue_assembler.py` video hooks, assembly route, queue lock flags, and packaging entries), `legacy_timbre` / `<Audio 1..3>` / `voice_references` / `voice_refs`, and `default_character_ref` auto-stamping/promotion across:
     - `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/batch_queue.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`;
     - `{Public TikTok-Style Website}` (`web/js/create-deck.js`, `web/js/api-client.js`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`);
     - All 3 MiniMax video notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`);
     - [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{Custom Clip Builder}` updated to `1..9` visual refs and pure native audio).
   - **Fail-Fast Rejection (`RETIRED_VOICE_MODE`):** Any manifest, API payload, website submission, queue job, or notebook input containing `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}`, non-empty `voice_swap` / `voice_references` / `voice_refs` / `voices`, locked `dialogue_track`, or `<Audio N>` tokens MUST fail fast (`HTTP 400` / hard job error). Returning characters whose standalone Voice Studio `voice_meta.json` still lists `default_character_ref` attach cleanly as pure visual references with zero promotion and zero `{errors}`.
   - **Standalone Voice Studio Preserved:** `platodoom/voice_studio.py` + `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`refs/voices/*`, `voice_studio/*`) remain 100% intact for standalone audio clip generation.

---

### 3.5 Immutable `ref_id` Registry, Fail-Fast Slot Bijection & Stateless MiniMax-H3 Compilation

1. **Immutable `ref_id` Registry:**
   Every visual image carries a globally unique immutable `ref_id` mapped 1-to-1 to `{ object_path (under refs/ or channels/<cid>/sets/), gcs_uri, generation, kind (person|set|prop|weapon|vehicle|style), frame_role (reference on all Director shots; manual start_frame/middle_frame/end_frame preserved in {Custom Clip Builder} & website), provenance (raw_photo|stylized), style_label, entity_id, state_hash, active_deltas, retention_mode }`. Rebinding an existing `ref_id` to a different `object_path` fails fast (`REF_ID_IMMUTABILITY_VIOLATION`). Stylized auto-preservation requires **both** `provenance == "stylized"` and `style_label_matches_visual_style() == True`.
2. **Deterministic Per-Clip Slot Table & Fail-Fast Tokenization (`1 <= count <= 9`):**
   - Sequential `<Picture 1..K>` maps 1-to-1 to attached visual refs (`0` fails `MISSING_VISUAL_REFS`; `> 9` fails `REF_CONTEXT_OVERFLOW`; duplicate `ref_id` fails `DUPLICATE_CLIP_REF_ID`). `"reference"` slots receive independent sequential `<Subject 1..S>`; manual `{Custom Clip Builder}` keyframes receive `subject_slot = null` and stand alone as `<Picture k>`.
   - Eliminate all silent slot-clamping / rewriting in `channels.py` (`_to_subject_tokens()` and sibling helpers rewriting out-of-range tokens to `"another character"`, `""`, or slot `0`). Every out-of-range, ghost, mispaired, or schema-invalid output fails fast (`INVALID_PICTURE_SLOT`, `GHOST_REFERENCE_IMAGE`, `SLOT_SEMANTIC_MISMATCH`, `INVALID_REF2VA_SCHEMA`, `INVALID_SHOT_TIMECODE`).
3. **Stateless Zero-Halo Per-Clip Compilation (`minimax_h3_ref2va.md`):**
   - Every Clip `N` compiles in a fresh isolated invocation receiving strictly: `framing`, `motion`, `sound`, `dialogue[]`, canonical frame tier (`124f`/`243f`/`362f`), clip-local slot table, clip-local `voice_profile` map (speakers in Clip `N` only), two-bucket World-Delta context (`already_visible_on_ref` as static entering state vs. `occurs_in_this_shot` as live in-shot motion), `<CHANNEL_AESTHETIC>`, and valid `episode_mode` (`VALID_EPISODE_MODES` expanded with `"director_chapter"`).
   - **Default `"cut"` Transitions:** `transition_from_previous = "cut"` and `chain_from_previous = false` by default; unproven chaining stays gated behind an explicit opt-in flag (`PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1`), rejecting unflagged chain requests with `CHAINING_DISABLED_UNPROVEN`.
   - **Removal of Existing Codebase Defects:** Delete both `PROHIBITED_FABRICATED_*` regex blocklists (`channels.py`), disable `_dialogue_word_pacing_hint()` on Director clips, remove `prev_desc[:1400]` cross-clip prose slicing, remove random `camera_styles` draws on Director clips, and remove hardcoded `"Candid handheld view"` fallbacks (`channels.py:6071`, `episode_compiler.py:6246`).
4. **Strict Per-Clip Realism LoRA (`r34l1sm`) Enforcement:**
   - Fix the episode-wide `has_talking_clips` downgrade in `channels.py`, `episode_compiler.py`, and `films.py` (and add talking-clip enforcement to `web_api.py` / `gemini_compiler.py`) so Realism LoRA is resolved strictly **per clip** via explicit `realism_lora_active: boolean`:
     - Photorealistic `realism_30step` + **silent clip** (`non_verbal_only`, `0` spoken turns) → `realism_lora_active: true`, `r34l1sm` required once in `summary:`, rendered with Realism LoRA (`0.75`).
     - **Talking clip** (`dialogue_allowed` / `>= 1` spoken line / `<d>` tag), OR stylized clip, OR `base_*` / `turbo_8step` → `realism_lora_active: false`, `r34l1sm` strictly forbidden (`FORBIDDEN_PROFILE_COMBO`), rendered via Base Zero-LoRA (`MiniMaxH3SigmaShift`) or Turbo.
     - Mixed photorealistic chapters keep `realism_30step` at the episode level so silent clips retain Realism LoRA while talking clips bypass it cleanly.
5. **Bounded Validation & Repair Routing:** Every clip must pass `validate_ref2va_prompt()`. Formatting/slot/syntax defects trigger up to `MAX_CLIP_COMPILE_RETRIES = 2` stateless clip retries with deterministic diagnostics; upstream shot-spec defects (`visible_asset_ids > 9`, `appears_visually: false` in frame, `set`/`style` speaker, or exhausted Tier 1 retries) route a structured repair note back to `04_shot_director` up to `MAX_DIRECTOR_REPAIR_HOPS = 2`, failing fast with `CLIP_COMPILE_VALIDATION_EXHAUSTED` (`HTTP 422`) when exhausted.

---

### 3.6 Universal Provider-Agnostic LLM Registry, 3-Tier Thinking Controls & Single-Owner Async Compilation

#### 3.6.1 Unified Registry, Runtime `"auto"` Resolution & Credential Security
- **Covered Surfaces:** Unify Image Studio (`image_prompt_compiler.py`), Video/`{Custom Clip Builder}` (`episode_compiler.py`), Character Swap (`character_swap.py`), Parallel Director Production Room, and `{Public TikTok-Style Website}` (`web_api.py` / `gemini_compiler.py`) behind one provider registry while preserving standalone `voice_studio.py` and zero-LLM `verbatim`/`raw` fast paths.
- **Two Lanes:**
  - **Lane 1 (HTTP APIs):** Hugging Face Inference Router (`https://router.huggingface.co/v1`, reusing existing `HF_TOKEN` store), Generic OpenAI-Compatible (arbitrary `base_url`, optional `api_key`, arbitrary `model_id`, with non-normative quick-fill presets for OpenRouter, OpenAI, xAI/Grok, Ollama, LM Studio, `llama.cpp`, MLX, Warm Colab Supervisor, Custom URL), Direct Anthropic Messages (`https://api.anthropic.com/v1/messages`), and Direct Google Gemini (`https://generativelanguage.googleapis.com/v1beta/models`).
  - **Lane 2 (Local Headless CLIs):** `agy`, `claude`, `codex`, `gemini` (auto-discovered on `PATH` without failing when any subset is absent; isolated `0o700` scratch dir, `stdin=DEVNULL`, `start_new_session=True`).
- **Runtime `"auto"` Resolution:** (1) Local `agy` if executable on `PATH` → `agy-local`; (2) else if `HF_TOKEN` is configured → HF Inference Router `Qwen/Qwen4-35B-A3B` at `"high"` effort; (3) else highest-priority configured Lane 1 API or installed Lane 2 CLI; (4) else fail fast (`HTTP 503`, `NO_LLM_COMPILER_CONFIGURED`).
- **Credentials & Redaction:** Persist API keys strictly in `~/.platodoom/config.json` (`0o600` atomic write; reuse `auth.hf_token` and `films.gemini_api_key`), strip all secret keys from project `.platodoom.json` (`_FORBIDDEN_PROJECT_SECRET_KEYS`), and scrub all tokens/keys (`hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, and exact configured secrets) from every status payload, error message, GCS record, Production Room message, and log.

#### 3.6.2 Canonical 3-Tier Thinking Capability, Wire Mapping & Extraction Contract
Operator intent normalizes to `"default"` (`"Model Default"`), `"off"`, or an effort tier (`"minimal"`, `"low"`, `"medium"`, `"high"`, `"xhigh"`, `"max"`). UI selectors populate strictly from cached per-model capability descriptors (`ttl <= 300 s`, refreshable), hiding controls on non-reasoning models, showing binary toggles on toggle-only models, disabling OFF when `mandatory: true`, and exposing exact supported effort lists (never offering unsupported `"medium"` or `"off"` on `Qwen/Qwen4-35B-A3B`).

1. **Tier 1 — Authoritative Live Probe:**
   - **HF Inference Router:** Query cached `GET /v1/models` (or strip `:provider` suffix—normalizing `:featherless`→`featherless-ai`, `:fireworks`→`fireworks-ai`—and call `GET /v1/models/{base_id}` + `GET https://huggingface.co/api/models/{base_id}` whenever `architecture.input_modalities` is absent to resolve vision `pipeline_tag` and `gated`). Fail fast on HTTP `200` with `providers: []` or zero `status == "live"` providers (`HF_ROUTER_MODEL_UNROUTABLE`) or missing pinned provider (`HF_ROUTER_PROVIDER_UNAVAILABLE`). Send **strictly one** wire control (`reasoning_effort` OR nested `reasoning` object per provider `supported_parameters`, never both, zero `chat_template_kwargs`), map `"off"` → `"none"` (fail fast if `mandatory: true`), and cap explicit `max_tokens` strictly to `<=` the pinned provider's `max_completion_tokens` (or minimum across live eligible providers when unpinned, or omit when unbounded).
   - **OpenRouter:** `GET /api/v1/models` → top-level `reasoning` + `supported_parameters` → unified `reasoning` object (`{"effort": ...}` / `{"enabled": false}`).
   - **Direct Anthropic:** `GET /v1/models/{id}` (`capabilities.thinking` + `capabilities.effort`) → adaptive `thinking: {"type": "adaptive"}` + `output_config: {"effort": ...}` vs. legacy `thinking: {"type": "enabled", "budget_tokens": N}` (`max_tokens > budget_tokens`); strictly omit `temperature`, `top_p`, and `top_k` whenever thinking is enabled.
   - **xAI:** `GET /v1/models/{id}` (`capabilities.reasoning_effort`) → emit `reasoning_effort` strictly within probed set.
   - **Ollama:** `POST /api/show` (`capabilities` + `thinking`) → emit `reasoning_effort` (`"none"` to disable) on `/v1/chat/completions` (never silently ignored `think: false`).
   - **LM Studio:** `GET /api/v1/models` (`reasoning.allowed_options`) → constrain controls strictly to probed options.
   - **`llama.cpp`:** `GET /props` (`chat_template_caps`, `reasoning_effort_levels`, `reasoning_effort_rejected`, `modalities`) → emit strictly supported controls.
   - **Colab Supervisor (`serve_sandcastle_vllm.ipynb` & `curation/colab_server.py`):** Fix `GET /v1/models` to export both `"reasoning"` and `"supports_enable_thinking"` (consistent with `Cell 1` catalog), update `_extract_caller_thinking_flag` to map all positive efforts (`minimal`/`low`/`medium`/`high`/`xhigh`/`max`) plus nested `reasoning` objects, and remove hardcoded `enable_thinking=False` overrides in `episode_compiler.py`, `character_swap.py`, and `curation/api_client.py`.
   - **Local `agy` CLI:** Cache `agy models` grouped into base slugs and effort suffixes. Fix the existing Exit `1` crash in `episode_compiler.py` & `image_prompt_compiler.py` by enforcing strict mutual exclusion (emit EITHER effort-suffixed `--model` OR base `--model` + `--effort`, never both), remove `DEFAULT_AGY_COMPILER_EFFORT = "medium"` and `PLATODOOM_SWAP_AGY_MODEL = "gemini-4-hydrogen-low"`, and always pass `--print-timeout 0s`.
2. **Tier 2 — Partial Probe + Versioned Family Rules:**
   - **Direct Gemini:** Probe `GET /v1beta/models/{id}` boolean `thinking`, map Gemini 2.5 to `thinkingConfig.thinkingBudget` and Gemini 3+ to `thinkingConfig.thinkingLevel` (never both). Fix `gemini_compiler.py` (`_extract_text_from_genai_response`) to exclude `part.thought == True` from visible JSON text and omit hardcoded low `temperature` (`0.4`/`0.3`) whenever thinking is enabled.
   - **Direct OpenAI:** Versioned `o`-series / `gpt-5*` rules (`max_completion_tokens`, omit `temperature`/`top_p`/`logprobs`, route reasoning + tools through `/v1/responses`). Unknown pasted OpenAI/Gemini model IDs default strictly to `"Model Default"` (omit thinking params).
3. **Tier 3 — Unprobed Custom OpenAI-Compat URLs, MLX & Remaining CLIs:**
   - **Custom URLs & MLX:** Default strictly to `"Model Default"` (omit thinking params) with an explicit opt-in manual wire-protocol override (`omit`, `reasoning_effort`, `reasoning_object`, `chat_template_kwargs_enable_thinking`).
   - **Remaining Lane 2 CLIs:** `claude` passes `--effort <level>`, strips host `CLAUDE_CODE_EFFORT_LEVEL` env, and pairs `--verbose` with `stream-json`; `codex` passes `-c 'model_reasoning_effort="<lvl>"'` + `--skip-git-repo-check --ephemeral` + strict `--output-schema`; `gemini` injects ephemeral `modelConfigs` `thinkingConfig` via `GEMINI_CLI_SYSTEM_SETTINGS_PATH` and enforces JSON schema validation in Python.
4. **Universal Extraction, Signatures & Fail-Fast Rules:**
   - Exclusive reasoning extraction precedence (first populated channel only, stripped prior to JSON parsing): (1) `message.reasoning`, (2) `message.reasoning_content`, (3) `message.reasoning_details`, (4) Anthropic `type == "thinking"` / Gemini `part.thought == True`, (5) fallback `<think>...</think>` stripping.
   - Echo opaque multi-turn signatures (`signature`, `redacted_thinking`, `thoughtSignature`, `/v1/responses` reasoning items) verbatim across tool turns.
   - Inspect HTTP `200` non-streaming bodies and SSE chunks for in-body errors (`error`, `response.error`, `finish_reason == "error"`); fail fast with `COMPLETION_TRUNCATED_LENGTH` when `finish_reason == "length"` yields empty visible `content` after consuming reasoning tokens; fail fast pre-flight with `UNSUPPORTED_THINKING_EFFORT` and on provider HTTP `400`/`422` with `THINKING_PARAM_REJECTED_BY_PROVIDER` (never silently dropping thinking and retrying).

#### 3.6.3 Zero Arbitrary LLM Compile Timeouts, Cancellable Async Jobs & Single-Owner Website Compilation
1. **Remove All Legacy LLM Compile Timeouts (8 Verified Files):** Remove all `20s`/`40s`/`45s`/`50s`/`60s`/`75s` LLM compile timeout constants, clamps, and finite `--print-timeout` values across `config.py`, `gemini_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`, `episode_compiler.py`, `web_api.py`, `batch_orchestrator.py`, and `web/js/api-client.js` (plus `ColabClient`'s fixed read timeout during compilation). Use bounded TCP/TLS connect (`<= 10 s`) with unbounded read/stream deadlines paired with active cancellation handles. Retain short non-LLM operational timeouts (TCP connect `<= 10 s`, capability/health probes `<= 5–10 s`, warm Colab discovery `<= 0.8 s`, `ffprobe`/`ffmpeg` `10–15 s`, GCS/Drive transfers, process reap `<= 5 s`).
2. **Cancellable Async Local Studio Jobs:** All local studio compilation endpoints return a `compile_job_id` streaming/polling live telemetry (`queued` | `compiling` | `repairing` | `completed` | `failed` | `cancelled`). Cancellation aborts active HTTP sockets immediately and terminates Lane 2 POSIX process groups (`os.killpg(pgid, SIGTERM)` → `<= 3 s` grace → `SIGKILL` → `<= 2 s` reap) with zero orphan PIDs and immediate `0o700` scratch cleanup.
3. **Single-Owner Async `{Public TikTok-Style Website}` Compilation:**
   - `POST /api/web/submit/scene`, `POST /api/submissions/scene`, and `POST /api/web/submit/swap` validate, reserve SQLite quota, stage GCS `metadata.json` + durable `PENDING_COMPILE` job, dispatch onto `web_api.py`'s background compile pool, and return **`HTTP 202 Accepted`** immediately (`<= 2.0 s` p95) for frontend polling via `GET /api/web/jobs/<batch_job_id>`.
   - On success, `web_api.py` atomically transitions `PENDING_COMPILE → QUEUED` (CAS), updates SQLite/`metadata.json`, and calls `trigger_ondemand_orchestrator`. On fatal server/provider compile `{errors}`, it transitions the job to `FAILED` with redacted diagnostics and atomically refunds the visitor's render quota.
   - **Remove Duplicate Sweep from `platodoom/batch_orchestrator.py`:** Delete Step 2 (`sweep_pending_compile_jobs` and `compile_timeout_sec`) from `batch_orchestrator.py` so `web_api.py` is the **sole owner** of website prompt compilation and `batch_orchestrator.py` strictly orchestrates GCS FIFO `QUEUED` jobs onto Colab GPUs (`0` LLM credentials needed).
   - **Startup Orphan Reconciliation (`web_api.py`):** On startup (and lightweight internal watchdog), `web_api.py` scans GCS for any `PENDING_COMPILE` jobs stranded by an unexpected server crash/restart, acquires per-job non-blocking `fcntl.flock` locks, and resumes compilation cleanly with zero double-compiling.

---

### 3.7 Strictly Sequential 1-GPU Colab Orchestration & Cross-Process 4-Plane Exclusivity Lock

#### 3.7.1 Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY`)
Set `colab.max_concurrent_sessions = 1` globally. Every Colab launch entrypoint (`launch_episode_on_colab()`, `launch_swap_on_colab()`, `launch_conditional_batch_on_colab()`, `launch_image_studio_on_colab()`, `launch_voice_studio_on_colab()`, `run_batch_orchestrator_tick()`, and `scripts/provision_colab_serving.py` — in both `autorun` and `open_tab` modes) MUST atomically verify all 4 planes before syncing a Drive launcher or booting a browser. Any active holder rejects immediately with **`COLAB_GPU_BUSY`** (`HTTP 409` / non-zero CLI exit naming `blocking_plane`, `holder`, and `remediation`; zero silent preemption):

1. **Plane 1 — GCS Fenced-Heartbeat `active.json`:** Inspect in parallel `image_studio/session/active.json`, `voice_studio/session/active.json`, and `direct_studio/session/active.json`. Update all 3 `{Direct Studio Notebook}`s (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) to publish `5 s` OCC CAS heartbeats to `direct_studio/session/active.json` and execute an unconditional `finally` teardown on completion, error, or cancellation: emit `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`, transition `active.json` to `state = "offline"` (fenced by `session_id` + `worker_token`), and call `google.colab.runtime.unassign()`. Busy iff live state AND heartbeat age `<= 45.0 s`.
2. **Plane 2 — GCS Active Batch Leases & Local Orchestrator Locks:** Inspect all three FIFO queue prefixes (`queue/episodes/`, `queue/swap/`, `platodoomsocial/queue/`) via `inspect_queues_demand()` (`<= 3.0 s`, `0` `get_json` reads) for unexpired `CLAIMED`/`RENDERING`/`POST_PROCESSING` leases (`lease_expires_epoch > now`), plus non-blocking `fcntl.flock` probes on `~/.platodoom/locks/batch_orchestrator.lock` and `<PLATODOOM_HOME>/locks/batch_supervisor_{episodes,swap}.lock`. Under 1-GPU exclusivity, `episodes` and `swap` queues drain strictly sequentially FIFO.
3. **Plane 3 — Local vLLM Endpoint Leases & Live `/health` (`serve_sandcastle_vllm.ipynb`):** Enumerate `~/.platodoom/leases/` via `leases.list_all_endpoint_leases()` (pruning dead/zombie PIDs and expired heartbeats) and run bounded `GET <origin>/health` (`<= 3.0 s`) on non-offline records. Busy if `/health` responds `200 OK`; if unreachable with `0` local leases, mark offline via `mark_endpoint_forced_offline()`. Update `serve_sandcastle_vllm.ipynb` (Cell 6) and `scripts/provision_colab_serving.py` default `PLATODOOM_CELL6_MAX_IDLE_SEC` from `0.0` to **`1800.0 s`** (`30 min`, `0.0` opt-in only).
4. **Plane 4 — Shared Cross-Process Local Lockfile:** Replace the 4 isolated in-memory dicts in `platodoom/films_colab.py` as concurrency authorities with one shared lockfile `~/.platodoom/locks/colab_gpu_session.json` (`0o600`, fields: `schema_version`, `session_id`, `owner_pid`, `owner_entrypoint`, `notebook_name`, `launch_mode`, `phase`, `channel_id`, `target_id`, `remote_state_ref`, `acquired_at`, `heartbeat_at`), serialized by exclusive `fcntl.flock(LOCK_EX)` on `~/.platodoom/locks/colab_gpu_session.lock`. If `owner_pid` is dead/zombie, Planes 1–3 MUST confirm zero live remote Colab GPU before reclaiming the lockfile. Clear the lockfile (fenced by `session_id`) only on pre-boot abort or verified terminal `offline` / `runtime.unassign()` receipt.

#### 3.7.2 Strictly Sequential 3-Phase Pipeline
1. **Phase 1 — Parallel Production Room (`0` Image/Video GPUs):** Reaches quiescence and passes the Pre-Image Coherence Gate. If optional Colab vLLM (`serve_sandcastle_vllm.ipynb`) was used, execute authenticated `POST /v1/internal/shutdown` (`{"unassign_runtime": true}`, `<= 6 s`) → verify `/health` unreachable (`<= 15 s`) → `mark_endpoint_forced_offline()` → clear Plane 4 before Phase 2.
2. **Phase 2 — Single-GPU Base & World-Delta Image Generation (`Qwen_Image_2_1_Studio.ipynb`):** Acquire 4-Plane Lock (`phase = "phase2_image"`) → execute Sub-batch 1 (`v0_base`) then Sub-batch 2 (deduplicated Base-Anchored World Deltas) with zero-download promotion and dual stylized provenance tagging → support warm operator re-roll → shutdown cleanly with verified `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`) & `active.json` `state == "offline"` → release Plane 4.
3. **Phase 3 — Stateless Compilation, 100% GCS Asset Pre-Flight Lock & Continuous FIFO Render (`MiniMax_H3_Episode_Batch.ipynb`):**
   - Compile `episode.json` statelessly (`0` GPUs).
   - **Mandatory 100% GCS Asset Pre-Flight Lock:** Verify every referenced visual object across all clips exists in `{GCS Single Source of Truth}` under `refs/` or `channels/` with `size_bytes > 0`; fail fast with **`MISSING_PREREQUISITE_IMAGES`** (listing exact `clip_index`, `slot`, `gs://` URI; `0` GPUs booted) on any gap.
   - Verify 4-Plane Lock clear (`COLAB_GPU_BUSY` if occupied), acquire Plane 4 (`phase = "phase3_video"`), and render continuously via `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`) with per-clip GCS checkpointing (`LEASE_TTL_SEC = 900`, `60 s` heartbeats, `NVME_MIN_FREE_GB >= 15.0`).
   - Across Colab's `36000 s` (`10 h`) soft limit, execute fenced `SESSION_SOFT_LIMIT_HANDOFF` → `runtime.unassign()` → release Plane 4 → `30–60 s` cooldown (`45 s` default) → re-verify 4-Plane Lock → resume seamlessly from next uncheckpointed clip (`3`-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` on zero-progress failures).
   - Assemble master MP4 with `O(1)` decode RAM, produce `{Web Delivery Packaging}` (`web_<id>.mp4 <= 25%` master with `+faststart`, non-black `poster_<id>.jpg <= 150 KiB`, `video_meta.json`, atomic `feeds/catalog.json` update), emit `PLATODOOM_BATCH_RECEIPT_JSON`, call `runtime.unassign()` within `<= 30 s` of empty queue, and release Plane 4.

---

## 4. Operational & Performance Constraints

| Dimension | Mandatory Budget / Invariant | Verified Physical / Codebase Grounding |
|---|---|---|
| **Host RAM & Lane 2 Concurrency** | `8.0 GiB` workstation ceiling; Lane 2 local CLI workers bounded to `<= 2` default (hard max `<= 3`, configurable); Lane 1 HTTP APIs bounded async (`<= 4` default); single-GPU local servers `<= 2`. | Host measured at `8.0 GiB` RAM (`8` cores); `agy --version` alone uses `138.9 MiB` RSS and live CLI agents allocate `250–450 MiB` each; bounding prevents macOS swap thrashing / OOM kills. |
| **Fast-Path CLI & Local Latency** | `films_context` / `films_message` cold CLI latency `<= 50 ms`; `lint_qwen_image_prompt()` `<= 5 ms`; `validate_ref2va_prompt()` `<= 15 ms`/clip; `verbatim` `<= 200 ms` (`< 10 ms` swap); `fast_non_hanging_exit` `<= 1.0 s`. | Bypasses `bin/platodoom.mjs` 4× manifest hashing (`~244 ms`), `yaml`/`pydantic` probe (`~225 ms`), and 35,096-line `films.py` import (`~85 ms`). |
| **Zero Arbitrary LLM Compile Timeouts** | `0` wall-clock kill timers on any LLM compile or Director turn; bounded short timeouts strictly for non-LLM ops (TCP connect `<= 10 s`, probes `<= 5–10 s`, GCS metadata `<= 3 s`, `ffprobe`/`ffmpeg` `10–15 s`, cancel reap `<= 5 s`). | Supports deep `"high"`/`"xhigh"` reasoning and complex scenes without premature aborts; `web_api.py` `HTTP 202` (`<= 2.0 s` p95) clears Cloudflare's `100 s` HTTP `524` cutoff. |
| **Arbitrary Narrative & Book Scale** | Unbounded total scenes, clips, and sequential book chapters on one channel; `O(1)` per-clip compiler prompt envelope (`<= 12 KiB` typical). | Hot GCS scans remain `O(active_hot_set)` (`<= 3 s`, `0` `get_json` reads); Phase 2 GCS reconciliation + Phase 3 per-clip checkpoints & `36000 s` continuation handle arbitrary length. |
| **1-GPU Colab Exclusivity** | Strictly `<= 1` active Colab GPU globally (`colab.max_concurrent_sessions = 1`); full 4-Plane check `<= 4.0 s`; empty-queue-to-unassign `<= 30 s`; vLLM default idle ceiling `1800.0 s`. | Eliminates dual-GPU collisions and idle compute-unit burn across all 8 notebooks and all local processes. |
| **MiniMax-H3 & Qwen-Image-2.1 Physical Invariants** | Video: `1..9` visual refs, **`0` video voice refs**, pure native audio, `"cut"` default, canonical `124f`/`243f`/`362f` @ `24 fps`, `ref_image_max_edge_px <= 1536`, `O(1)` decode RAM (`<= 4.2 GiB` CPU RGB buffer, `MIN_RELAY_HOST_RAM_GB >= 12.0 GiB`), per-clip `r34l1sm` OFF on talking clips.<br>Image: `num_images_per_prompt = 1`, `<= 10` refs/edit, multimodal staging `<= 1,048,576 px` in `0o700` scratch dir, multiple-of-32 dims in `[512, 2752]` (`<= 4,300,800 px`), server-side GCS `rewriteTo` promotion (`0` local image-byte roundtrip). | Directly verified against `channels.py`, `image_studio.py`, `image_prompt_compiler.py`, and all Colab notebooks. |

---

## 5. Edge Cases & Deterministic Failure Modes

Every condition below fails fast with structured diagnostics—never silently swallowing `{errors}`, mutating slots, stripping pixels, or downgrading requested behavior:

| ID | Edge Case / Failure Scenario | Mandatory Deterministic Behavior & Error Code |
|---|---|---|
| **EC-01** | Shipped `npm` user lacks `agy` on `PATH` vs. host with `agy` installed | Fresh configs emit `compiler_backend: "auto"`. Resolves to `agy-local` when installed; when absent, boots cleanly and resolves to HF Router (`Qwen/Qwen4-35B-A3B`, `"high"` effort) or configured API/CLI, or fails fast with `NO_LLM_COMPILER_CONFIGURED` (`503`). |
| **EC-02** | Missing/empty externalized `.md` prompt or out-of-sync 3-manifest bundle | Fails fast immediately with `PROMPT_FILE_MISSING` (zero inline fallback) or `MANIFEST_PARITY_MISMATCH`. |
| **EC-03** | Invalid, wrong-case, gated, unhosted (`providers: []`), or invalid pinned `:provider` HF model ID | Strips `:suffix` before `GET /v1/models/{base_id}` (normalizing `:featherless`/`:fireworks`), supplements unlisted vision/gated via Hub `/api/models/{base_id}`, fails fast on HTTP `404`/`403`/`422`, `0` live providers (`HF_ROUTER_MODEL_UNROUTABLE`), or unavailable pinned provider (`HF_ROUTER_PROVIDER_UNAVAILABLE`). |
| **EC-04** | Text-only model selected for multimodal `Qwen-Image-2.1` edit (`refs >= 1`) | Fails fast pre-flight with `VISION_NOT_SUPPORTED`; never strips attached images to compile blind. |
| **EC-05** | Non-tool-calling model selected for Parallel Production Room | Fails fast pre-flight with `TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless operator explicitly enables Direct-Context Mode. |
| **EC-06** | Unsupported thinking effort, disabling `mandatory: true` thinking, invalid wire param mix, or provider HTTP `400`/`422` rejection | Pre-flight fails fast with `UNSUPPORTED_THINKING_EFFORT` (normalizing `"off"`→`"none"` on HF Router, never offering `"medium"` on Qwen4, omitting `temperature`/`top_p`/`top_k` on Anthropic/OpenAI/Gemini 3+ thinking, sending `reasoning_effort: "none"` on Ollama `/v1/chat/completions`, defaulting unprobed custom URLs to `"Model Default"`). Provider HTTP `400`/`422` fails fast with `THINKING_PARAM_REJECTED_BY_PROVIDER` (never silently stripping thinking and retrying). |
| **EC-07** | HTTP `200` in-body/SSE router error, reasoning starvation (`finish_reason == "length"` with empty `content`), or heterogeneous HF `max_completion_tokens` (`32,768` vs `943,718`) | Inspects every non-streaming body and SSE chunk for errors; fails fast on empty-content length stop (`COMPLETION_TRUNCATED_LENGTH`); caps explicit `max_tokens` strictly to active/min eligible provider ceiling (or omits when unbounded). |
| **EC-08** | Missing/rejected provider credentials (`401`/`402`/`403`) or secret in message/error payload | Fails fast immediately (`0` retries) naming missing credential/provider; scrubs all secret tokens before disk write, GCS persistence, or UI broadcast. |
| **EC-09** | `00_scene_marker` paragraph gap/overlap/out-of-range, or short single-scene input | Invalid boundaries fail `SCENE_PARTITION_INVALID` and retry with `<REVISION_NOTE>` up to retry limit; short inputs (`<= 4` paras & `<= 2,500` chars) auto-bypass `00_scene_marker`. |
| **EC-10** | Concurrent workspace version race, nested `needs_reply: true` deadlock, wedged duplicate `films_context` loop, path traversal, or exhausted revision cap | Atomic OCC returns `WORKSPACE_VERSION_CONFLICT` (refresh + retry); nested `needs_reply: true` blocked with `MESSAGE_RECURSION_BLOCKED`; `3` consecutive unchanged calls abort with `WORKER_TOOL_LOOP_STALL`; out-of-scope paths fail `WORKSPACE_SCOPE_VIOLATION`; exhausted cap fails `REVISION_LIMIT_EXCEEDED`. |
| **EC-11** | Invalid `world_deltas[]` op (`SET` active / `REPLACE` or `CLEAR` inactive / bad `delta_key` / non-empty `CLEAR`), clearing all deltas, or `> 10` equipped refs | Invalid ops fail pre-Phase-2 validation; clearing all deltas reverts to immutable `v0_base`/`v1_act_base` (`0` GPU jobs); `> 10` refs fails `TOO_MANY_REFERENCE_IMAGES`. Simultaneous `v0_base` + variant binding on one shot fails fast. |
| **EC-12** | White/luminous subject in `05a`, stylized promotion missing/mismatched `style_label`, or unauthorized `channels/` media proxy path | `05a` selects a contrasting plain solid neutral backdrop; stylized promotion without matching `style_label` fails `MISSING_STYLE_LABEL`; non-set `channels/<cid>/*` returns `403 FORBIDDEN_MEDIA_PATH` and traversal returns `400 INVALID_MEDIA_PATH`. |
| **EC-13** | Operator re-rolls `v0_base` / canonical asset after dependent variants rendered, OR `WORKER_LOST` crash mid-Phase-2 | Base re-roll invalidates and selectively re-renders dependent variants while warm; `WORKER_LOST` resume reconciles against live GCS object existence (completing unpromoted `out_01.png` via `rewriteTo` and enqueuing strictly missing targets in Sub-batch 1 → 2 order). |
| **EC-14** | Legacy non-native video audio payload (`voice_swap`, `precision_override`, `legacy_timbre`, `voice_refs`, `<Audio N>`) or Voice Studio `default_character_ref` overlap | Legacy payloads fail fast with `RETIRED_VOICE_MODE` (including website submissions); characters matching standalone Voice Studio `default_character_ref` attach cleanly as pure visual refs with zero mode promotion. |
| **EC-15** | Malformed/drifting 6-key `voice_profile`, `appears_visually: false` speaker placed in `visible_asset_ids`, or `set`/`style` assigned as on-screen speaker `(Sx)` | Fails fast with `INVALID_VOICE_PROFILE` / `MISSING_VOICE_PROFILE` / `VOICE_PROFILE_DRIFT` / `NON_VISUAL_ENTITY_IN_FRAME` / `INVALID_SPEAKER_SLOT_KIND` (routed to bounded upstream repair during Director runs). |
| **EC-16** | Out-of-range `<Picture K>`/`<Subject S>`, ghost ref, semantic/marker mismatch, `> 9` visual refs, `r34l1sm` on talking clip, or unflagged `"chain"` transition | Zero silent clamping; fails fast with `INVALID_PICTURE_SLOT` / `GHOST_REFERENCE_IMAGE` / `SLOT_SEMANTIC_MISMATCH` / `REF_CONTEXT_OVERFLOW` / `FORBIDDEN_PROFILE_COMBO` / `CHAINING_DISABLED_UNPROVEN`, routing through bounded Tier 1 (`<= 2`) + Tier 2 (`<= 2` `04_shot_director`) repair before terminal `CLIP_COMPILE_VALIDATION_EXHAUSTED`. |
| **EC-17** | Mixed silent + talking clips in photorealistic `realism_30step` chapter, or ordinary narrative nouns (`man`, `hands`, `corridor`, `ceiling`) in shot prose | Episode keeps `realism_30step`; silent clip renders with `realism_lora_active: true` (`r34l1sm`), talking clip renders with `realism_lora_active: false` (zero `r34l1sm`). Ordinary narrative nouns pass cleanly (blocklists deleted). |
| **EC-18** | Operator cancels long async compile / Director run, or Lane 2 CLI flag/env hazards (`agy` suffix+effort, `claude` env, `codex` git check, `gemini` settings/JSON) | Cancellation aborts HTTP socket or kills entire POSIX process group (`SIGTERM` → `<= 3 s` → `SIGKILL` + reap, `0` orphans, scratch cleaned). `agy` never receives both suffixed `--model` and `--effort`; `claude` strips `CLAUDE_CODE_EFFORT_LEVEL` + pairs `--verbose` with `stream-json`; `codex` passes `--skip-git-repo-check --ephemeral`; `gemini` uses `GEMINI_CLI_SYSTEM_SETTINGS_PATH` + Python schema check. |
| **EC-19** | `{Public TikTok-Style Website}` compile exceeds `60 s` / Cloudflare `100 s` `524`, fatal provider auth/billing error, or `web_api.py` crash/restart mid-compile | Submit returns `HTTP 202 Accepted` immediately (`<= 2 s`) into `PENDING_COMPILE` for async polling; fatal server/provider faults mark `FAILED` and atomically refund visitor SQLite quota; restart triggers `web_api.py` startup orphan reconciliation with per-job flock (zero `batch_orchestrator.py` compile sweep). |
| **EC-20** | Cross-process Colab GPU race, remote GPU active on Plane 1/2/3, dead local lockfile PID with live remote GPU, or Phase 1 vLLM shutdown failure | Atomic 4-Plane Lock fails fast with `COLAB_GPU_BUSY` naming exact blocking plane and holder (`0` Drive syncs / `0` browser boots); crashed local lockfile is reclaimed ONLY after Planes 1–3 confirm zero live remote GPU; failed vLLM shutdown blocks Phase 2. |
| **EC-21** | Missing/zero-byte GCS PNG before Phase 3, Phase 3 hitting `36000 s` (`10 h`) soft limit mid-episode, or 3 consecutive zero-progress batch failures | Phase 3 pre-flight fails fast with `MISSING_PREREQUISITE_IMAGES` (`0` GPUs booted); `36000 s` limit triggers `SESSION_SOFT_LIMIT_HANDOFF` → `runtime.unassign()` → `30–60 s` cooldown → seamless checkpoint resume; 3 zero-progress sessions trip `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`. |
| **EC-22** | Runtime error or cancel inside any `{Direct Studio Notebook}`, or multi-chapter book run (`Chapter K+1`) | Unconditional `finally` teardown writes `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`, sets `direct_studio/session/active.json` `offline`, and calls `runtime.unassign()`. `Chapter K+1` inherits `entity_id`s, locked `voice_profile`s, `v0_base` refs, and surviving World Deltas from `channel_continuity.json`. |

---

## 6. Measurable `{correct required outputs}` & `{sufficient}` Verification Gate

Implementation achieves **`{sufficient}`** verification ONLY when ALL three live runtime verification tiers pass against real systems (unit tests with synthetic mocks alone are `{insufficient}`):

### 6.1 Packaging, Pure Native Audio, Universal LLM, 3-Tier Thinking & Single-Owner Async Web
1. **12 Externalized Prompts, 3-Manifest Sync & Fresh Defaults:** All 12 `.md` prompts exist in `platodoom/films_prompts/` satisfying all 4 authoring invariants with `0` hardcoded LLM system prompts in `platodoom/*.py` or `notebooks/*.ipynb` (deleting any `.md` fails fast with `PROMPT_FILE_MISSING`). Dry-run `npm pack` confirms `package.json`, `bin/platodoom.mjs`, and `platodoom/bundle.py` carry identical entries including all 12 prompts. Fresh configs emit `compiler_backend: "auto"` (zero `default_compiler_backend` drift), `colab.max_concurrent_sessions: 1`, and zero `batch.compile_timeout_sec`.
2. **Pure Native Audio, Blocklist Removal & Fail-Fast Slot Validation:** `voice_swap`, `precision_override` (`dialogue_assembler.py`), `legacy_timbre` / `<Audio 1..3>` / `voice_refs`, and `default_character_ref` auto-stamping are verified absent across all video code, `{Public TikTok-Style Website}` (`web/js/`, `web_api.py`, `gemini_compiler.py`), and all 3 video notebooks; `{Custom Clip Builder}` is updated in `LANGUAGE.md`; legacy payloads fail fast with `RETIRED_VOICE_MODE`; standalone `voice_studio.py` passes unchanged. Both `PROHIBITED_FABRICATED_*` blocklists, `_dialogue_word_pacing_hint()` on Director clips, `prev_desc[:1400]`, random `camera_styles` draws, and `"Candid handheld view"` fallbacks are removed; `_to_subject_tokens()` fails fast with `INVALID_PICTURE_SLOT`.
3. **Live Providers, 3-Tier Thinking Controls, Bug Fixes & Zero-Timeout Async Proof:**
   - `"auto"` resolves to `agy-local` when `agy` is on `PATH` and falls back cleanly to HF Router (`Qwen/Qwen4-35B-A3B`, `"high"` effort) when `agy` is hidden; `verbatim` (`<= 200 ms`) and `raw` (`<= 5 ms`) run offline with `0` network/subprocess calls; `~/.platodoom/config.json` is `0o600` with zero secret leakage across all outputs.
   - Live HF Router (`Qwen/Qwen4-35B-A3B` + alternate user-pasted ID + unhosted `providers: []` ID) and local `agy` runs verify: `supported_efforts == ["xhigh","high","low","none"]`, `"off"`→`"none"`, strictly one wire control, safe `max_tokens` ceiling, Hub `/api/models/{base_id}` fallback, `0` Exit `1` suffix+effort crashes on `agy`, `part.thought == True` filtered + low `temperature` omitted in `gemini_compiler.py`, `supports_enable_thinking` + full effort mapping in `serve_sandcastle_vllm.ipynb`, and exact fail-fast codes (`UNSUPPORTED_THINKING_EFFORT`, `THINKING_PARAM_REJECTED_BY_PROVIDER`, `COMPLETION_TRUNCATED_LENGTH`, `HF_ROUTER_MODEL_UNROUTABLE`, `VISION_NOT_SUPPORTED`).
   - All `20s`–`75s` compile timeouts are removed across all 8 files; a `> 90 s` reasoning compile completes cleanly; cancelling an active local compile kills its full POSIX process group within `<= 5 s` (`0` orphans).
   - Live `{Public TikTok-Style Website}` verification confirms `POST /api/web/submit/{scene,swap}` returns `HTTP 202 Accepted` in `<= 2.0 s` (`PENDING_COMPILE`), compiles solely in `web_api.py` to `QUEUED` (zero `sweep_pending_compile_jobs` in `batch_orchestrator.py`), refunds quota on fatal provider `{errors}`, and recovers stranded `PENDING_COMPILE` jobs on `web_api.py` restart.

### 6.2 0-GPU Parallel Production Room, Open World Deltas & Stateless Compilation
Executed against representative long-form stress inputs (extended monologue, sustained action passage, multi-scene chapter, and sequential Chapter 2 on the same channel):
1. `00_scene_marker` covers `1..<PARAGRAPH_COUNT>` with `0` gaps and `0` overlaps; short inputs auto-bypass `00_scene_marker`.
2. Fast-pathed `films_context` and `films_message` execute in `<= 50 ms` median cold latency (bypassing manifest hashing, `yaml`/`pydantic`, and `films.py` import); live telemetry verifies concurrent workers within `8.0 GiB` host bounds, real `needs_reply=false` notes and non-blocking `needs_reply=true` requests, `MESSAGE_RECURSION_BLOCKED` on nested replies, atomic OCC conflict recovery, and 100% pass across all 6 Pre-Image Coherence Gate invariants.
3. Open entity-scoped `delta_key` `SET`/`REPLACE`/`CLEAR` deltas operate across humanoid and non-humanoid entities, deduplicating identical states to shared `refs/state_variants/<entity_id>/<state_hash>.png` targets and reverting to `v0_base` on full `CLEAR` (`0` GPU renders).
4. Every speaking entity (including `appears_visually: false` off-screen/voiceover speakers) holds a valid immutable 6-key JSON `voice_profile`; Chapter 2 inherits `entity_id`s, locked voices, `v0_base` refs, and surviving World Deltas cleanly from `channel_continuity.json`.
5. Every clip compiles statelessly (`O(1)` prompt envelope, zero prior-clip prose, explicit `already_visible_on_ref` vs. `occurs_in_this_shot`) with `1..9` immutable `ref_id`s (`0` voice refs) passing `validate_ref2va_prompt()` (`<= 15 ms`), `realism_lora_active: false` on talking clips and `true` on silent clips in the same photorealistic chapter.

### 6.3 Live Sequential 1-GPU Colab End-to-End Proof (Phase 2 → 4-Plane Lock → Phase 3)
1. **Phase 2 (`Qwen_Image_2_1_Studio.ipynb`):** Verifies all 3 expanded `image_studio.py` gates (accepting `channels/<cid>/sets/`, `refs/`, and `refs/state_variants/`, rejecting non-set `channels/` with `403` and traversal with `400`); generates brand-new `v0_base` PNGs (`05a` neutral frontal ortho on `#FFFFFF` or contrasting neutral backdrop) and `>= 2` cumulative Base-Anchored World-Delta variants edited directly from immutable `v0_base` (preserving identity, zero chaining, dual stylized `provenance` + `style_label` metadata validated by `visual_styles.py`); proves `WORKER_LOST` resume reconciles against live GCS object existence with `0` duplicate GPU renders; verifies `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), `active.json` `state == "offline"`, and Plane 4 lock clearance.
2. **4-Plane Lock, Direct Studio Unassign & vLLM Idle Proof:** Confirms `COLAB_GPU_BUSY` (`HTTP 409`) rejection across all 4 planes (Plane 1 GCS `active.json`, Plane 2 all 3 batch queue scopes + orchestrator lock, Plane 3 live vLLM `/health` + clean `POST /v1/internal/shutdown`, Plane 4 concurrent cross-process race on `colab_gpu_session.lock`); confirms all 3 updated `{Direct Studio Notebook}`s publish `5 s` `direct_studio/session/active.json` heartbeats and execute `offline` + `runtime.unassign()` on both success and induced error/cancel; confirms `serve_sandcastle_vllm.ipynb` default idle ceiling is `1800.0 s`.
3. **Phase 3 (`MiniMax_H3_Episode_Batch.ipynb`):** Proves missing GCS PNG triggers `MISSING_PREREQUISITE_IMAGES` (`0` GPUs booted); with 100% assets locked and all 4 lock planes clear, renders a `"cut"`-based multi-shot chapter exercising multi-shot speech across cuts, an `off_screen_speech` listener cutaway (omitted from `visible_asset_ids`, on-camera lips closed), per-clip `r34l1sm` OFF on talking clips and ON on silent clips, a Base-Anchored World-Delta `ref_id` swap persisting across downstream cuts, checkpoint resume across a `SESSION_SOFT_LIMIT_HANDOFF`, `{Web Delivery Packaging}` artifacts + atomic `feeds/catalog.json` update, and verified `PLATODOOM_BATCH_RECEIPT_JSON` (`unassign_invoked: true`) within `<= 30 s` leaving `0` active Colab GPUs.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-050 Part 5 of 7 (All 6 Colab Media Notebooks)

**Run ID:** `20261231T192719-118-fb2i`  
**Branch:** `agent/codebase-mapper-20261231T192719-118-fb2i`  
**Authoritative Spec & Vocabulary:** [functional_specification_050.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/functional_specification_050.md) (§3.1, §3.3.3, §3.4, §3.5, §3.7.1, §3.7.2, B-02..B-05, B-09, EC-14, EC-17, EC-21, EC-22) and [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`).  
**Baseline:** Built on merged FS-050 Parts 1–4 (`9c67c7b` on `main`).

> [!IMPORTANT]
> **Strict Part 5 File Ownership Boundary:**
> - **IN SCOPE (6 Colab Media Notebooks ONLY + Part 5 tests if authored in later stages):**
>   1. `notebooks/MiniMax_H3_Episode_Engine.ipynb`
>   2. `notebooks/MiniMax_H3_Episode_Batch.ipynb`
>   3. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`
>   4. `notebooks/MiniMax_H3_Character_Swap.ipynb`
>   5. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
>   6. `notebooks/Qwen_Image_2_1_Studio.ipynb`
> - **STRICTLY EXCLUDED (DO NOT EDIT — owned by Parts 4, 6, 7 or preserved standalone):**
>   - `notebooks/serve_sandcastle_vllm.ipynb` (Part 4, verified SHA-256 prefix `e1218910a3c4471f`)
>   - `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (standalone Voice Studio, 100% untouched, verified SHA-256 prefix `b398ed2b5c599e49`)
>   - `platodoom/*.py`, `curation/`, `scripts/`, `web/`, `server/`, `bin/`, `package.json`

---

## 1. Current Project Shape & Entry Points

### 1.1 Notebook Inventory, Exact Cell Counts & Checksums

All 8 tracked Colab notebooks reside in `notebooks/` with **0 hardcoded LLM system prompts** across all 8 files (`§3.1` / `B-02` verified). Exact cell counts MUST be preserved across Part 5 edits because multiple existing test suites assert exact cell indices and lengths (`len(nb["cells"])`):

| Notebook | Role (`LANGUAGE.md`) | Total Cells (md / code) | Size (B) | SHA-256 (16) | Part 5 Scope |
|---|---|---:|---:|---|---|
| [MiniMax_H3_Episode_Engine.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Episode_Engine.ipynb) | `{Direct Studio Notebook}` (Base 20/30 + Realism 30) | **7** (1 md, 6 code) | 554,148 | `2bbcd614d2108dea` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, harden per-clip Realism LoRA, add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` |
| [MiniMax_H3_Episode_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Episode_Batch.ipynb) | `{FIFO Batch Notebook}` (`queue/episodes/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | 606,521 | `1d05ab8c43f09e3d` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, harden per-clip Realism LoRA, verify `36000 s` handoff & `{Web Delivery Packaging}` & `runtime.unassign()` |
| [MiniMax_H3_Prompt_Lab_Turbo8.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb) | `{Direct Studio Notebook}` (8-Step Turbo) | **6** (1 md, 5 code) | 510,285 | `5054c2289a94dc67` | **EDIT:** Remove all legacy voice modes, add `RETIRED_VOICE_MODE` gate, add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` |
| [MiniMax_H3_Character_Swap.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap.ipynb) | `{Direct Studio Notebook}` (SAM 3.1 + H3 Relay 2.0) | **6** (1 md, 5 code) | 145,678 | `bb3c3cf8a51c2dd8` | **EDIT:** Add fenced `5 s` `active.json` + unconditional `finally` `runtime.unassign()` (both `full_swap` & `mask_preview_only`); preserve `ref_audios.ref_audio_0` source-video audio window |
| [MiniMax_H3_Character_Swap_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap_Batch.ipynb) | `{FIFO Batch Notebook}` (`queue/swap/` + `platodoomsocial/queue/`) | **6** (1 md, 5 code) | 173,458 | `a132f2e0b52990d4` | **VERIFY / ALIGN:** Verify `36000 s` soft-limit boundary, `{Web Delivery Packaging}`, `PLATODOOM_BATCH_RECEIPT_JSON`, `runtime.unassign()`, `refs/`+`channels/` prefixes, and watermark byte-parity |
| [Qwen_Image_2_1_Studio.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Qwen_Image_2_1_Studio.ipynb) | Phase 2 Image Studio (Headless ComfyUI `Qwen-Image-2.1`) | **5** (1 md, 4 code) | 171,311 | `ebcefb7e5987b6cd` | **VERIFY / ALIGN:** Add/verify explicit reference path allowlist (`image_studio/`, `refs/` incl. `refs/state_variants/`, 4-segment `channels/<cid>/sets/<file>`), verify `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked: true`), `active.json` `offline`, and `WORKER_LOST` handling |
| [Voice_Studio_VoxCPM2_Qwen3TTS.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb) | Standalone Voice Studio | **6** (1 md, 5 code) | 312,481 | `b398ed2b5c599e49` | **UNTOUCHED (DO NOT EDIT)** |
| [serve_sandcastle_vllm.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/serve_sandcastle_vllm.ipynb) | Colab vLLM Serving | **7** (1 md, 6 code) | 730,910 | `e1218910a3c4471f` | **UNTOUCHED (Part 4)** |

### 1.2 Cell-by-Cell Architecture of the 6 Target Notebooks

- **`MiniMax_H3_Episode_Engine.ipynb` (7 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (currently documents retired Seed-VC v2.0 / RVC / RoFormer / WASAudioReverb / precision_override / `<Audio>`).
  - `Cell 1 [code]` (901L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `PRECISION`), `HeadlessGCSColabClient` (with `cas_update_json` / `ifGenerationMatch` at L344–353), `resolve_manifest_asset_gcs_path` (L463), `discover_episode_on_gcs` (L495), `resolve_episode_render_flags` (L527), `package_and_publish_web_delivery` (L590), GPU/VRAM (`>= 21 GiB`) & host RAM probes.
  - `Cell 2 [code]` (682L): ComfyUI install (`>= v0.49.1`), custom node clones (`ComfyUI-MiniMaxH3-Continuation` + **RETIRED** `TTS-Audio-Suite`, `was-node-suite-comfyui`, `Plachtaa/seed-vc`), preflight pack verifier, `probe_minimax_quant_kernels` (L497), `resolve_minimax_precision_and_vae` (L572).
  - `Cell 3 [code]` (178L): HF token resolution, base model downloads + conditional Realism LoRA download (skips when all clips are talking) + **RETIRED** `Kijai/MelBandRoFormer_comfy` prefetch (L169–178).
  - `Cell 4 [code]` (336L): ComfyUI server launch (`--cache-none`, `127.0.0.1:8188`), `REQUIRED_EPISODE_NODES` (L27–60, 29 nodes incl. `LoadAudio`), **RETIRED** `REQUIRED_VOICE_SWAP_NODES` (L62–70, 7 nodes), **RETIRED** `REQUIRED_HARD_AUDIO_LOCK_NODES` (L72–76, 3 nodes), **RETIRED** `verify_seed_vc_v2_runtime_preflight` (L88–178), `verify_comfyui_server_preflight` (L180–286).
  - `Cell 5 [code]` (6,766L): `@param`s (`REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`, `SCHEDULER`), **~2,800+ lines of RETIRED `dialogue_track`/`precision_override`/`voice_swap`/`Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`<Audio 1..3>`/`voice_refs` helpers**, Choice A Relay helpers (`relay_checkpoint_paths`, `partition_episode_render_segments`, `stage_reference_image_for_comfy`, `resolve_ref_image_max_edge_px`), `build_realism_production_graph` (L4308), `build_realism_relay_clip_graph` (L4526), `assemble_relay_chain_segment` (L5308), `resolve_relay_chain_execution_plan` (L5540), `_stage_engine_clip_assets` (L6122), and main per-clip/relay render loop (L6050–6766).
  - `Cell 6 [code]` (1,151L): Watermark helpers (`_apply_platodoom_watermark_standalone` L301–425), `stitch_episode_with_music_bed` (L549–1111 — has 3 legacy `voice_studio_locked`/`voice_swap`/`precision_override` lines at L587–590 alongside legitimate `dialogue_mode == "dialogue_allowed"` speech ducking), `package_and_publish_web_delivery` call (L1122–1136), inline preview (L1145–1151). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Episode_Batch.ipynb` (6 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (mentions retired Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override).
  - `Cell 1 [code]` (1,995L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, `PRECISION="auto"`), `HeadlessGCSColabClient`, OCC FIFO queue engine (`claim_next_fifo_job`, `BatchLeaseHeartbeat`, `release_job_for_session_soft_limit_fenced` recording `SESSION_SOFT_LIMIT_HANDOFF`, `mark_job_completed_fenced`, `fail_or_requeue_job_fenced`), `emit_batch_receipt_and_unassign` (L1132–1174), `resolve_manifest_asset_gcs_path` (L1179), byte-identical `_apply_platodoom_watermark_standalone` (L1486–1610), `package_and_publish_web_delivery` (L1613).
  - `Cell 2 [code]` (682L): Identical to Engine Cell 2 except `#@title` suffix `(1x Per Warm Session)`.
  - `Cell 3 [code]` (122L): Downloads base weights + Realism LoRA + conditional Turbo LoRA (`PRELOAD_TURBO_LORA` or queued demand scan). (Zero RoFormer/Seed-VC downloads here.)
  - `Cell 4 [code]` (336L): Identical to Engine Cell 4 except `COMFY_LOG = "/content/comfyui_episode_batch.log"` and ready print string.
  - `Cell 5 [code]` (7,764L): Same retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/`<Audio>` block as Engine Cell 5 (L140–L4228), `build_episode_clip_graph` (L4313), `build_episode_relay_clip_graph` (L4545), `stitch_episode_with_music_bed` (L6132), FIFO `while True:` drain loop (L6740–7754) with mid-episode `SESSION_SOFT_LIMIT_SEC` check (L6876–6896), `package_and_publish_web_delivery` (L7674), `mark_job_completed_fenced` (L7694), and `emit_batch_receipt_and_unassign(...)` (L7755–7764).

- **`MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells):**
  - `Cell 0 [md]` (6L): Header & architecture summary (mentions retired Seed-VC/RVC/RoFormer/WASAudioReverb/precision_override/`ref_audios`).
  - `Cell 1 [code]` (804L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`), `HeadlessGCSColabClient` (`cas_update_json` at L351), `resolve_manifest_asset_gcs_path` (L461), `package_and_publish_web_delivery` (L493), GPU/VRAM check. (Note: `EPISODE_ID` `@param` is in Cell 5!)
  - `Cell 2 [code]` (682L): Byte-identical to Engine Cell 2 (`sha=a752b77e887c`).
  - `Cell 3 [code]` (115L): Downloads base weights + `lightx2v/Minimax-h3-Turbo` (`minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors`). Already clean of legacy audio downloads.
  - `Cell 4 [code]` (336L): Identical to Engine Cell 4 except `COMFY_LOG = "/content/comfyui_prompt_lab.log"` and ready print string.
  - `Cell 5 [code]` (7,324L): `@param`s (`EPISODE_ID`, `REROLL_CLIP`, `DRAFT_RESOLUTION`, `STEPS`), same retired voice-swap/precision-override/Seed-VC/RVC/RoFormer/WASAudioReverb/`<Audio>` block (L150–4505), `concat_draft_clips_uniform` (L1166), `build_turbo8_clip_graph` (L4506 — already strips `r34l1sm`), `build_turbo8_relay_clip_graph` (L4687), `_stage_turbo8_clip_assets` (L6216), main render loop (L6150–6864), byte-identical `_apply_platodoom_watermark_standalone` (L7141–7265), concat + watermark + `package_and_publish_web_delivery` (L7268–7317), inline preview (L7319–7324). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Character_Swap.ipynb` (6 cells):**
  - `Cell 0 [md]` (5L): Header & architecture summary (already clean; needs mention of fenced `active.json` & unconditional `runtime.unassign()`).
  - `Cell 1 [code]` (898L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`), `HeadlessGCSColabClient` (`cas_update_json` at L356), `resolve_manifest_asset_gcs_path` (L466), `package_and_publish_web_delivery` (L496), GPU check, `discover_swap_job_on_gcs` (L807), `EXECUTION_MODE` (`full_swap` | `mask_preview_only`), `FORBIDDEN_PROFILE_COMBO` checks (forbids `r34l1sm` & Realism LoRA), parallel fetch of `<Video 1>` and `<Picture 1>`.
  - `Cell 2 [code]` (135L): ComfyUI + `akatz-ai/h3-relay` + FFmpeg + `comfy-kitchen` probe.
  - `Cell 3 [code]` (159L): Conditional downloads + strict Swap V1.5 LoRA SHA-256 verification.
  - `Cell 4 [code]` (135L): Start/reuse ComfyUI server & verify SAM 3.1 + H3 Relay 2.0 nodes.
  - `Cell 5 [code]` (1,243L): SAM 3.1 + H3 Relay 2.0 graph execution (`"ref_audios.ref_audio_0": ["window", 6]` at L433 is the **legitimate source-video audio window**, NOT a legacy voice ref!), mask preview contact sheet, byte-identical `_apply_platodoom_watermark_standalone` (L984–1108), `package_and_publish_web_delivery` (L1204, `full_swap` only), `run_receipt.json` upload (L1221), inline preview (L1236–1243). **Zero `active.json` or `runtime.unassign()` today.**

- **`MiniMax_H3_Character_Swap_Batch.ipynb` (6 cells):**
  - `Cell 0 [md]` (5L): Header & architecture summary.
  - `Cell 1 [code]` (1,839L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`, `NVME_MIN_FREE_GB=15.0`, `PRECISION="auto"`), OCC FIFO queue engine, `emit_batch_receipt_and_unassign` (L979–1018), `resolve_manifest_asset_gcs_path` (L1023), byte-identical `_apply_platodoom_watermark_standalone` (L1330–1454), `package_and_publish_web_delivery` (L1457).
  - `Cell 2–4 [code]` (85L / 136L / 65L): ComfyUI + `h3-relay` + SAM 3.1 + Swap V1.5 weights + server start.
  - `Cell 5 [code]` (839L): FIFO swap drain loop checking `SESSION_SOFT_LIMIT_SEC` between jobs (L375–379), `SAM_TARGET_NOT_FOUND` gate, `"ref_audios.ref_audio_0": ["window", 6]` (legitimate source-video audio window at L287), `mask_preview_only` + `full_swap` handling, `package_and_publish_web_delivery` (L711), `mark_job_completed_fenced` (L762), and `emit_batch_receipt_and_unassign(...)` (L831–839).

- **`Qwen_Image_2_1_Studio.ipynb` (5 cells):**
  - `Cell 0 [md]` (8L): Header & architecture summary.
  - `Cell 1 [code]` (1,044L): `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN=30`, `SESSION_SOFT_LIMIT_SEC=28800`, `WEIGHT_PRECISION="bf16"`), `HeadlessGCSColabClient`, hardware gates, `claim_image_studio_session` (L761), `SessionHeartbeatThread` (`5.0 s` OCC CAS on `image_studio/session/active.json`, L803–886), `check_shutdown_requested` (L888), `emit_image_studio_receipt_and_unassign` (`PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON`, `state="offline"`, `unassign_invoked=True`, L908–982), guarded by `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` (L985).
  - `Cell 2 [code]` (393L): ComfyUI install, `comfy-kitchen` probe, precision resolution.
  - `Cell 3 [code]` (541L): Official `Comfy-Org/Qwen-Image-2.1` weight download & headless ComfyUI startup (`127.0.0.1:8188`).
  - `Cell 4 [code]` (1,467L): `build_qwen_comfy_prompt_graph` (L358), `execute_single_image_studio_job` (L796 — reference download loop at L843–859 currently passes `ref.get("gcs_object_path")` straight to `gcs.download_cached` **without** an explicit prefix/traversal allowlist check!), `run_image_studio_worker_loop` (L1166 — `WORKER_LOST` orphan recovery & inbox pointer cleanup at L1297–1325, unconditional `finally:` calling `terminate_comfyui_server`, `heartbeat.stop()`, and `emit_image_studio_receipt_and_unassign(..., invoke_unassign=True)` at L1421–1448).

---

## 2. End-to-End Dataflow & Storage Contracts (Merged Part 4 Ground Truth)

### 2.1 Plane 1 `direct_studio/session/active.json` & `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` Contract

Directly inspected in [platodoom/leases.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/leases.py#L1290-L1830) and [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/films_colab.py#L95-L115):

1. **GCS Object Path:** `direct_studio/session/active.json` (`DIRECT_STUDIO_ACTIVE_PATH` in `films_colab.py:95`, `PLANE1_ACTIVE_JSON_PATHS` in `leases.py:1296`).
2. **Plane 1 Liveness Rules (`leases._probe_plane1_gcs_active`, L1732–1829):**
   - Reads `state = str(rec.get("state") or rec.get("status") or "").strip().lower()`.
   - Terminal states (`PLANE1_TERMINAL_STATES`, L1298): `{"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"}`.
   - Active (live) states that block Plane 1: e.g., `"booting"`, `"installing"`, `"downloading_model"`, `"loading_pipeline"`, `"running"`, `"rendering"`, `"assembling"`, `"shutting_down"`.
   - Timestamp field inspected: `rec.get("updated_at") or rec.get("heartbeat_at") or rec.get("started_at")` (ISO-8601 UTC `YYYY-MM-DDTHH:MM:SSZ` or `...fZ`).
   - Stale threshold: `PLANE1_HEARTBEAT_STALE_SEC = 45.0` seconds (`leases.py:1292`). Publishing every **`5.0 s`** via background daemon thread matches `Qwen_Image_2_1_Studio.ipynb`'s `SessionHeartbeatThread` and keeps age `<= 5–10 s` throughout execution.
   - Holder metadata extracted by `leases.py:1803–1812`: `notebook_name`, `session_id`, `state`, `updated_at`, `gpu_name`.
   - Open-tab terminal verification (`leases._open_tab_terminal_verified_in_plane1`, L2198–2224): clears Plane 4 open-tab lock once `direct_studio/session/active.json` has `state in PLANE1_TERMINAL_STATES` (specifically `"offline"`) AND either `rec["session_id"] == local_rec["session_id"]` OR `updated_at >= local_rec["acquired_at"] - 1.0`.
3. **OCC Fencing (`session_id` + `worker_token`):**
   - Mirror `Qwen_Image_2_1_Studio.ipynb` Cell 1 (`claim_image_studio_session` L761, `SessionHeartbeatThread` L803, `emit_image_studio_receipt_and_unassign` L908):
     - Generate `ACTIVE_SESSION_ID = str(SESSION_ID or "").strip() or f"ds_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"` and `ACTIVE_WORKER_TOKEN = f"wt_{secrets.token_hex(8)}"`.
     - **Important Staging Note:** `platodoom/films_colab.py` (`build_configured_episode_notebook_dict` L1315–1328 and `build_configured_swap_notebook_dict` L1850–1857) currently stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`/`JOB_ID`, etc., and does **NOT** require or stamp `SESSION_ID`. Therefore, Direct Studio notebooks MUST NOT fail if `SESSION_ID` is empty (auto-generate `ACTIVE_SESSION_ID` at Cell 1 boot; optionally accept `SESSION_ID = ""  #@param {type:"string"}` or read env/default gracefully).
     - Every heartbeat write and terminal `state = "offline"` transition MUST use `GCS_CLIENT.cas_update_json("direct_studio/session/active.json", _mut)` (backed by `ifGenerationMatch`) and abort silently (`_CASAbort`) without overwriting if `curr["session_id"] != session_id` or `curr["worker_token"] != worker_token` (superseded fencing).
4. **Canonical `direct_studio/session/active.json` Payload Schema:**
   ```json
   {
     "schema_version": "1.0",
     "session_id": "ds_20261231_193000_a1b2c3d4",
     "worker_token": "wt_0123456789abcdef",
     "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
     "channel_id": "knightcore",
     "target_id": "ep_...",
     "state": "running",
     "gpu_name": "NVIDIA A100-SXM4-40GB",
     "gpu_vram_gb": 40.0,
     "unassign_invoked": false,
     "stop_reason": null,
     "message": "Rendering clip 1/3...",
     "error": null,
     "started_at": "2026-12-31T19:30:00Z",
     "updated_at": "2026-12-31T19:30:05Z"
   }
   ```
   On terminal `finally` teardown: transition to `"state": "offline"` (fenced by `session_id` + `worker_token`), `"unassign_invoked": bool(invoke_unassign)`, `"stop_reason": stop_reason` (`"completed"` | `"error"` | `"cancelled"`), `"error": error_message`, `"finished_at": now_iso`, `"updated_at": now_iso`.
5. **Canonical `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` Format (`films_colab.py:96-115, 2430-2470, 2790-2805, 3055-3070`):**
   - Regex parsed by Selenium worker: `r"PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})"` (must be single-line compact JSON printed to stdout + `sys.stdout.flush()` + short `flush_sleep_sec` ~`0.5 s` **BEFORE** calling `google.colab.runtime.unassign()`).
   - Required fields checked by `films_colab.py`:
     - `"unassign_invoked": true` (CRITICAL: `films_colab.py:2442, 2794, 3059` requires `observed_receipt.get("unassign_invoked") is True` to mark `terminal_verified=True` and release Plane 4 local lock `colab_gpu_session.json` immediately!)
     - `"session_id"`, `"worker_token"`, `"notebook_name"`, `"channel_id"`, `"target_id"`, `"ok"` (`bool`), `"stop_reason"` (`"completed"` | `"error"` | `"cancelled"`), `"final_state"` (`"offline"`), `"error"` (if failed), `"elapsed_sec"`, `"finished_at"`.
   - **Note on `unassign_invoked` in Colab vs. local test harnesses:** Mirror `Qwen_Image_2_1_Studio.ipynb:C1:L962-982` (`emit_image_studio_receipt_and_unassign(..., invoke_unassign=True, unassign_fn=None)`) so tests can pass a mock `unassign_fn` and verify `receipt["unassign_invoked"] is True`, while live Colab calls `from google.colab import runtime as colab_runtime; colab_runtime.unassign()`.

### 2.2 Pure Native MiniMax-H3 Audio & Per-Clip Realism LoRA Contract (Merged Part 2 Ground Truth)

Directly inspected in [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py#L3439-L3575) (`assert_pure_native_video_audio`) and [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py#L4125-L4160) (`resolve_clip_realism_lora_active`):

1. **`RETIRED_VOICE_MODE` Fail-Fast Contract (All 3 MiniMax Video Notebooks — `§3.4`, `EC-14`):**
   - Any episode manifest OR clip containing ANY of the following MUST fail fast with an error carrying code **`RETIRED_VOICE_MODE`** (in `Episode_Batch`, raise `StructuralJobError("RETIRED_VOICE_MODE", ...)` so the job fails permanently without retry; in `Episode_Engine` & `Prompt_Lab_Turbo8`, raise `ValueError("RETIRED_VOICE_MODE: ...")` / custom error caught by `finally` teardown so GPU still unassigns cleanly!):
     - `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}` (only `None`, `""`, or `"native"` allowed; other unknown strings fail fast as `INVALID_VOICE_MODE`).
     - Non-empty `voice_swap` (dict or truthy).
     - Non-empty `voice_references`, `voice_refs`, `voices`, or `assets.voices`.
     - Locked `dialogue_track` (`mode == "voice_studio_locked"` OR non-empty `dialogue_track.lines` OR non-empty `dialogue_track` dict with audio lock fields).
     - Prompt / situation text matching `r"<\s*Audio\s+(\d+)\s*>"` (case-insensitive `<Audio N>` tokens).
   - **Preservation rule (`EC-14`):** NEVER reject or promote visual character refs merely because they contain `default_character_ref` or `voice_id` metadata; treat them as pure visual references.
   - **Visual ref cap:** Pure visual refs only (`1 <= len(visual_refs) <= 9`; `0` audio refs).

2. **Strict Per-Clip Realism LoRA (`r34l1sm`) Contract (`§3.5 #4`, `B-04`, `EC-17`):**
   - In `Episode_Engine` (`C3`, `C5`) and `Episode_Batch` (`C5`), resolve Realism LoRA **strictly per clip** (matching `channels.resolve_clip_realism_lora_active`):
     - A clip is talking if ANY of:
       1. `clip.get("realism_lora_active") is False` (explicit manifest flag from Part 2 `channels.py:10236`), OR
       2. `str(clip.get("dialogue_mode") or "").strip().lower() == "dialogue_allowed"`, OR
       3. non-empty spoken `clip.get("dialogue")` list, OR
       4. `re.search(r"<d\b[^>]*>", str(clip.get("prompt") or ""), flags=re.IGNORECASE)` (`<d>...</d>` tag present).
     - When episode profile enables Realism LoRA (`realism_30step`, non-stylized, non-turbo, non-base):
       - **Silent clip** (`not is_talking_clip` and `clip.get("realism_lora_active") is not False`): `eff_use_realism_lora = True` → load `LoraLoaderModelOnly` (`h3-realism-people-t2v-i2v-r2v.safetensors`, strength `0.75`), keep/ensure `r34l1sm` once in `summary:`.
       - **Talking clip** (or `clip.get("realism_lora_active") is False`): `eff_use_realism_lora = False` → bypass Realism LoRA, route through Base Zero-LoRA `MiniMaxH3SigmaShift` (`shift_video=12.0`, `shift_audio=3.0`), strip `r34l1sm` from prompt, log `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
     - In `Prompt_Lab_Turbo8`: always 8-step Turbo (`eff_use_realism_lora = False`), always strips `r34l1sm`.
     - In `Character_Swap` / `Character_Swap_Batch`: Realism LoRA and `r34l1sm` remain strictly forbidden (`FORBIDDEN_PROFILE_COMBO`).

### 2.3 Phase 2 `Qwen_Image_2_1_Studio.ipynb` Path & Receipt Contract (Merged Part 2 Ground Truth)

Directly inspected in [platodoom/image_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py#L63-L68) and [L494–L565](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py#L494-L565):
- **Allowed reference read prefixes (Gate 1 & Gate 2):**
  - `image_studio/<non-empty>` (uploads & job outputs)
  - `refs/<non-empty>` (including `refs/people/...`, `refs/scenes/...`, `refs/assets/...`, `refs/styles/...`, and **`refs/state_variants/<entity_id>/<state_hash>.png`**)
  - Strictly 4-segment `channels/<cid>/sets/<filename>` matching `^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$`
- **Rejected paths:** empty, control chars, `\`, leading/trailing `/`, `//`, `.` or `..` traversal (`INVALID_MEDIA_PATH`), and non-set `channels/<cid>/*` or nested `channels/<cid>/sets/a/b.png` (`FORBIDDEN_MEDIA_PATH`).
- **Receipt & Teardown:** `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` with `"unassign_invoked": true`, `image_studio/session/active.json` transitioned to `"state": "offline"` (fenced by `session_id` + `worker_token`), followed by `google.colab.runtime.unassign()`.
- **`WORKER_LOST` Behavior:** In `run_image_studio_worker_loop` (`Cell 4:L1297-1325`), orphaned `running` jobs from dead/superseded sessions are transitioned via OCC CAS to `status = "failed"`, `error.code = "WORKER_LOST"`, and their `image_studio/inbox/<job_id>.json` pointer is deleted (reconciled on Phase 2 resume by `platodoom/director_room.py` against live GCS object existence).

### 2.4 `{FIFO Batch Notebook}` `36000 s` Handoff & `{Web Delivery Packaging}` Contract

Verified in `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`:
- `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0`.
- `MiniMax_H3_Episode_Batch.ipynb` already implements mid-episode clip-boundary soft-limit check (`Cell 5:L6876-6896`) calling `release_job_for_session_soft_limit_fenced` (`Cell 1:L957-1019`) which records `"outcome": "SESSION_SOFT_LIMIT_HANDOFF"` in `attempts.history`, preserves `completed_clips`, returns job to `QUEUED`, and exits cleanly to `emit_batch_receipt_and_unassign` (`PLATODOOM_BATCH_RECEIPT_JSON` with `unassign_invoked: true` + `runtime.unassign()`).
- `MiniMax_H3_Character_Swap_Batch.ipynb` already checks `SESSION_SOFT_LIMIT_SEC = 36000` between swap jobs (`Cell 5:L375-379`), emits `PLATODOOM_BATCH_RECEIPT_JSON`, and calls `runtime.unassign()`.
- Both Batch notebooks and all 3 Direct Studio notebooks share `package_and_publish_web_delivery(...)` producing `web_<id>.mp4` (`+faststart`, `<= 25%` master), non-black `poster_<id>.jpg` (`<= 150 KiB`), CAS `video_meta.json`, and CAS `feeds/catalog.json` update, plus byte-identical `_apply_platodoom_watermark_standalone`.

---

## 3. Existing Modules & Functions to Reuse / Preserve Intact

### 3.1 Byte-Identical 5-Notebook Watermark Function (MUST REMAIN 100% BYTE-IDENTICAL)

Verified across all 5 MiniMax video notebooks (`sha256` prefix **`beafb6fe63d99a60`**, **7,249 bytes**, 125 lines):

| Notebook | Cell | Line Range | Function |
|---|---|---|---|
| `MiniMax_H3_Episode_Engine.ipynb` | Cell 6 | L301–L425 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Episode_Batch.ipynb` | Cell 1 | L1486–L1610 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | Cell 5 | L7141–L7265 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Character_Swap.ipynb` | Cell 5 | L984–L1108 | `def _apply_platodoom_watermark_standalone(...)` |
| `MiniMax_H3_Character_Swap_Batch.ipynb` | Cell 1 | L1330–L1454 | `def _apply_platodoom_watermark_standalone(...)` |

> [!WARNING]
> Do NOT modify a single byte of `_apply_platodoom_watermark_standalone` in any of the 5 notebooks. `tests/test_fs038_part3_audio_mastering.py` and `tests/test_fs042_part4_scalable_episode_assembly.py` enforce AST/byte hash equality across all 5 notebooks!

### 3.2 Reusable Existing Notebook Primitives

1. **OCC CAS GCS Client (`HeadlessGCSColabClient.cas_update_json`):**
   - Already present in **all 6 notebooks** (Cell 1):
     - `MiniMax_H3_Episode_Engine.ipynb` `C1:L161-462` (`cas_update_json` at `L353`)
     - `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` `C1:L161-460` (`cas_update_json` at `L351`)
     - `MiniMax_H3_Character_Swap.ipynb` `C1:L164-465` (`cas_update_json` at `L356`)
     - `MiniMax_H3_Episode_Batch.ipynb` `C1:L242-563`
     - `MiniMax_H3_Character_Swap_Batch.ipynb` `C1:L242-563`
     - `Qwen_Image_2_1_Studio.ipynb` `C1:L208-571`
   - Note: In the 3 `{Direct Studio Notebook}`s, `cas_update_json` does not yet catch a custom `_CASAbort` sentinel (unlike `Qwen_Image_2_1_Studio.ipynb:C1:L70,486-490`); reuse `Qwen_Image_2_1_Studio.ipynb`'s exact `_CASAbort` + `SessionHeartbeatThread` + `emit_*_receipt_and_unassign` design pattern for `direct_studio/session/active.json`.
2. **Fenced `5 s` Heartbeat & Receipt Template (`Qwen_Image_2_1_Studio.ipynb` Cell 1 L761–982):**
   - `claim_image_studio_session(...)` → model for `claim_direct_studio_session(...)` writing `direct_studio/session/active.json`.
   - `SessionHeartbeatThread` (`interval_sec=5.0`, `superseded_event`, OCC CAS fenced by `session_id` + `worker_token`) → model for `DirectStudioHeartbeatThread`.
   - `emit_image_studio_receipt_and_unassign(...)` (idempotent guard + fenced `offline` transition + `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:` stdout flush + `unassign_fn` / `colab_runtime.unassign()`) → model for `emit_direct_studio_receipt_and_unassign(...)`.
3. **Preserved MiniMax-H3 Core Pipeline Helpers (DO NOT delete when removing legacy voice modes!):**
   - `resolve_manifest_asset_gcs_path` (Cell 1 of all 5 MiniMax notebooks — already allows `refs/` incl. `refs/state_variants/`, `channels/`, `studio_assets/`; remove dead `cat == "voices"` branch in the 3 video notebooks if desired or reject via `RETIRED_VOICE_MODE` before resolution).
   - `resolve_episode_render_flags` (`Episode_Engine` C1:L527), `discover_episode_on_gcs`, `package_and_publish_web_delivery`.
   - `parse_comfyui_semver`, `_detect_installed_comfyui_version`, `probe_minimax_quant_kernels`, `resolve_minimax_precision_and_vae` (Cell 2).
   - `REQUIRED_EPISODE_NODES` (Cell 4 — keep 28 core MiniMax-H3 / Choice A Relay / Loader / Sampler nodes; drop `LoadAudio` since video clips have `0` audio inputs and zero voice-swap/hard-lock audio graphs — verified via call-site audit!).
   - Choice A Latent-Space Relay Race helpers (Cell 5 of all 3 video notebooks): `format_clip_index_token`, `relay_checkpoint_paths`, `expected_relay_clip_counts`, `relay_meta_checkpoint_path`, `load_relay_meta`, `save_relay_meta`, `record_clip_relay_meta` (simplified to pure native!), `should_reuse_standalone_clip_checkpoint` (simplified to pure native!), `resolve_clip_continuation_nb`, `partition_episode_render_segments`, `should_enable_context_windows`, `require_probed_vram_gb`, `check_host_ram_preflight`, `extract_clip_ref_guides`, `find_save_video_node_id`, `stage_reference_image_for_comfy`, `resolve_ref_image_max_edge_px`, `strip_realism_trigger_from_prompt`, `ensure_realism_trigger_in_prompt`, `is_valid_rendered_clip`, `submit_comfyui_clip`, `submit_comfyui_relay_pass`, `verify_safetensors_latent_file`, `verify_relay_video_part`, `verify_relay_audio_part`, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan`.
   - `stitch_episode_with_music_bed` (`Episode_Engine` C6:L549, `Episode_Batch` C5:L6132) and `concat_draft_clips_uniform` (`Prompt_Lab_Turbo8` C5:L1166) — preserve speech-ducked music bed & loudness mastering for native talking episodes (`dialogue_mode == "dialogue_allowed"` / `<d>` tags), stripping ONLY legacy `dialogue_track` / `voice_swap` / `precision_override` checks!
   - Character Swap `ref_audios.ref_audio_0: ["window", 6]` (`Character_Swap` C5:L433, `Character_Swap_Batch` C5:L287) — this feeds the **source `<Video 1>` audio window** into H3 Relay 2.0, NOT a legacy voice reference; MUST BE PRESERVED.

---

## 4. Required Code Edits, Additions & Callers (By Notebook)

### 4.1 Complete Removal Map of Legacy Video Voice Modes (All 3 MiniMax Video Notebooks)

Applies identically to:
- `notebooks/MiniMax_H3_Episode_Engine.ipynb`
- `notebooks/MiniMax_H3_Episode_Batch.ipynb`
- `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`

#### Cell 0 (Markdown)
- Remove all prose describing `Plachtaa/seed-vc` v2.0, `RVC v2`, `Mel-Band RoFormer`, `TTS-Audio-Suite`, `WAS-NS` / `WASAudioReverb`, `AudioMerge`, `Voice-Swap`, `Hard-Audio-Lock` / `precision_override` / `audio_denoise_mask`, and `ref_audios` / `<Audio 1..3>`.
- Update to describe: **100% Pure Native MiniMax-H3 Audio** (`0` voice refs, `1..9` visual refs, `RETIRED_VOICE_MODE` fail-fast), per-clip Realism LoRA bypass on talking clips, and (for the 2 Direct Studio video notebooks) fenced `5 s` `direct_studio/session/active.json` heartbeats + unconditional `finally` `runtime.unassign()`.

#### Cell 1 (GCS Backbone & Manifest Helpers)
- Add `assert_pure_native_video_audio_nb(episode_manifest)` (matching `platodoom/channels.py:3439-3575` semantics):
  - Checks both episode-level and per-clip fields: rejects `voice_mode` in `{"voice_swap", "precision_override", "legacy_timbre"}` (and any unknown non-`"native"` string), non-empty `voice_swap`, `voice_references`, `voice_refs`, `voices`, `assets.voices`, locked/non-empty `dialogue_track`, and `<Audio N>` tokens (`r"<\s*Audio\s+(\d+)\s*>"`) in `prompt` / `situation`.
  - Fails fast with `RETIRED_VOICE_MODE` (`StructuralJobError("RETIRED_VOICE_MODE", ...)` in `Episode_Batch`; `ValueError("RETIRED_VOICE_MODE: ...")` in `Episode_Engine` & `Prompt_Lab_Turbo8`).
  - Does NOT reject visual refs that carry `default_character_ref` or `voice_id`.
- In `Episode_Engine` & `Prompt_Lab_Turbo8` ONLY: add Direct Studio `direct_studio/session/active.json` claim, `5 s` `DirectStudioHeartbeatThread`, and idempotent `emit_direct_studio_receipt_and_unassign` (see §4.2 below).

#### Cell 2 (ComfyUI Install & Preflight — currently 682L in all 3 notebooks)
- **Update `#@title`** to remove `Authentic Seed-VC v2.0` reference.
- **DELETE** constants & repos:
  - `TTS_AUDIO_SUITE_REPO`, `WAS_SUITE_REPO`, `TTS_AUDIO_SUITE_DIR`, `WAS_SUITE_DIR` (L15–20)
  - `SEED_VC_V2_REPO`, `SEED_VC_V2_DIR`, `SEED_VC_V2_MINIMAL_PIP_PACKAGES` (L23–38)
- **DELETE** functions:
  - `_check_seed_vc_v2_yaml_speech_mode` (L84–125)
  - `verify_seed_vc_v2_repo_on_disk` (L126–172)
  - `patch_seed_vc_v2_compat` (L265–400)
- **CLEAN** `verify_comfyui_and_node_packs_preflight` (L173–264):
  - Remove `TTS-Audio-Suite`, `was-node-suite-comfyui`, and `seed_vc_v2_dir` checks; keep ComfyUI `>= v0.49.1` and `ComfyUI-MiniMaxH3-Continuation` (`continuation_nodes.py`) verification.
- **CLEAN** install/clone section (L423–485):
  - Keep `_clone_or_update_repo(CONTINUATION_NODE_REPO, CONTINUATION_NODE_DIR, "continuation_nodes.py")`.
  - Delete clones of `TTS_AUDIO_SUITE_REPO`, `WAS_SUITE_REPO`, `SEED_VC_V2_REPO`, call to `patch_seed_vc_v2_compat`, requirements install loop for `(TTS_AUDIO_SUITE_DIR, WAS_SUITE_DIR)`, and `_seed_vc_v2_pip` install.
- **KEEP** `parse_comfyui_semver`, `_detect_installed_comfyui_version`, `_clone_or_update_repo`, `probe_minimax_quant_kernels` (L497–571), `resolve_minimax_precision_and_vae` (L572–682).

#### Cell 3 (Model Downloads)
- **`MiniMax_H3_Episode_Engine.ipynb` (currently 178L):**
  - Clean `_boot_clip_is_talking(c)` (L128–138): remove `dialogue_track`, `voice_mode in ("voice_swap", "precision_override")`, and `voice_swap` checks; replace with pure-native per-clip check (`c.get("realism_lora_active") is False` OR `dialogue_mode == "dialogue_allowed"` OR non-empty `c.get("dialogue")` OR `<d>` tag in `prompt`). Also run `assert_pure_native_video_audio_nb(ACTIVE_EPISODE)` early!
  - Delete `all_clips_dialogue_locked` (L121–125) and `any_clip_needs_roformer` (L142–144).
  - **DELETE** `Kijai/MelBandRoFormer_comfy` / `MelBandRoformer_fp16.safetensors` download block (L169–178).
  - Keep Realism LoRA conditional skip when ALL clips are talking (downloads Realism LoRA whenever `BOOT_RENDER_FLAGS["use_realism_lora"]` is true and at least one clip is silent!).
- **`MiniMax_H3_Episode_Batch.ipynb` (122L) & `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (115L):**
  - Already have 0 RoFormer/Seed-VC/RVC weight downloads; clean only `verify_comfyui_and_node_packs_preflight(COMFY_DIR)` call if signature changed.

#### Cell 4 (ComfyUI Launch & Node Preflight — currently 336L in all 3 notebooks)
- **Update `#@title`** to remove `Voice-Swap, Hard-Lock & Seed-VC v2.0`.
- **DELETE:**
  - `SEED_VC_V2_DIR`, `SEED_VC_V2_REQUIRED_MODULES` (L15–25)
  - `REQUIRED_VOICE_SWAP_NODES` (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`, L62–70)
  - `REQUIRED_HARD_AUDIO_LOCK_NODES` (`VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask`, L72–76)
  - `verify_seed_vc_v2_runtime_preflight` (L88–178)
- **CLEAN** `REQUIRED_EPISODE_NODES` (L27–60):
  - Remove `"LoadAudio"` (L53) — 28 pure-native core nodes remain (verified zero callers of `LoadAudio` once voice refs / voice swap / hard lock are removed!).
- **CLEAN** `verify_comfyui_server_preflight` (L180–286) & call site (L323–336):
  - Probe strictly `REQUIRED_EPISODE_NODES` (28 core nodes) and ComfyUI `>= v0.49.1`; drop `required_voice_swap_nodes`, `required_hard_lock_nodes`, and `verify_seed_vc_v2`.

#### Cell 5 (Render Engine & Graph Builders) & `Episode_Engine` Cell 6 (Assembly)
Exact line ranges in **Episode Engine (`E`)**, **Episode Batch (`B`)**, and **Prompt Lab Turbo8 (`T`)**:

1. **DELETE retired constants (top of Cell 5):**
   - `MIN_VOICE_DURATION_SEC`, `MAX_VOICE_DURATION_SEC`, `MAX_TOTAL_VOICE_DURATION_SEC`, `MAX_VOICE_REFS_PER_CLIP`, `MAX_MIXED_REFS_PER_CLIP` (`E:L29-33`, `B:L16-20`, `T:L29-33`) — enforce `MAX_VISUAL_REFS_PER_CLIP = 9` instead.
   - `DIALOGUE_GUIDE_SAMPLE_RATE`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN`, `DIALOGUE_MASTER_SAMPLE_RATE`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN`, `STANDALONE_AUDIO_TOKENS_BY_FRAMES`, `CHAINED_AUDIO_TOKENS_BY_FRAMES` (`E:L49-54`, `B:L36-41`, `T:L49-54`) — note: check `RELAY_AUDIO_SAMPLE_RATE = 32000` is KEPT for Choice A Relay!
   - `VOICE_SWAP_*`, `DEFAULT_ROFORMER_MODEL`, `SEED_VC_V2_*`, `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC`, `VALID_CLIP_VOICE_MODES`, `VALID_ROOM_ACOUSTICS_PRESETS`, `ROOM_ACOUSTICS_PRESET_SPECS` (`E:L1693-1761`, `B:L1707-1775`, `T:L1927-1995`).
   - **KEEP** `REF_IMAGE_MAX_EDGE_PX = 1536` (`E:L1692`, `B:L1706`, `T:L1926`) and `resolve_ref_image_max_edge_px`!

2. **DELETE retired `precision_override` / locked `dialogue_track` functions:**
   - `_raise_dialogue_preflight_error`, `is_dialogue_track_locked`, `clip_dialogue_hash`, `resolve_clip_dialogue_spec`, `probe_wav_exact_samples`, `verify_dialogue_wav_pair`, `download_dialogue_wav_pair_hash_scoped` (`E:L150-514`, `B:L140-507`, `T:L150-514`).
   - `check_clip_dialogue_hash_match` (`E:L592-616`, `B:L585-609`, `T:L591-615`).
   - `encode_master_wav_to_relay_flac`, `resample_relay_flac_to_48k`, `remux_standalone_clip_with_master_audio`, `resample_standalone_clip_audio_to_48k` (`E:L702-1004`, `B:L695-997`, `T:L701-1003` — check `concat_draft_clips_uniform` in `T:L1166-1406` no longer needs `resample_standalone_clip_audio_to_48k` when `target_audio_sample_rate` is uniform or uses its own ffmpeg normalize pass!).

3. **DELETE retired `voice_swap` / `Seed-VC v2.0` / `RVC v2` / `Mel-Band RoFormer` / `WASAudioReverb` / Hard-Audio-Lock / `<Audio>` functions:**
   - `_raise_voice_swap_error` through `check_clip_audio_fingerprint_match` (KEEP ONLY `resolve_ref_image_max_edge_px`!):
     - `resolve_clip_voice_mode_nb`, `resolve_room_acoustics_nb`, `_evaluate_voice_ref_hygiene_nb`, `resolve_clip_voice_swap_spec`, `compute_voice_swap_spec_hash`, `verify_and_stage_voice_swap_assets`
     - `align_wav_32k_to_800_samples_nb`, `build_chained_guide_32k_window_wav`, `compute_hard_audio_mask_tokens`, `write_hard_audio_denoise_mask_png`
     - `offload_minimax_vram_for_voice_swap`, `SEED_VC_V2_REQUIRED_WEIGHTS`, `ensure_seed_vc_v2_weights_downloaded`, `run_seed_vc_v2_conversion`, `align_converted_vocal_to_source_stem`
     - `build_room_acoustics_reverb_inputs`, `build_voice_swap_stage1_separation_graph`, `_probe_audio_metrics_ffmpeg`, `assert_vocal_stem_audible`, `build_voice_swap_stage3_to_4_graph`, `build_voice_swap_stage2_to_4_graph`
     - `build_precision_override_acoustic_mix_graph`, `prepare_precision_override_ambient_bed`, `verify_output_audio_quality_and_parity`, `apply_headroom_limiter_and_package_clip_audio`, `submit_comfyui_audio_graph`, `_extract_lossless_clip_audio`, `execute_post_render_voice_swap_clip`, `execute_post_render_precision_override_audio`, `mux_standalone_clip_with_audio_lossless_video`, `check_clip_audio_fingerprint_match`
     - Exact spans: `E:L1762-4203` (keeping L1769–1785 `resolve_ref_image_max_edge_px`), `B:L1776-4217` (keeping L1783–1799), `T:L1996-4437` (keeping L2003–2019).
   - `probe_voice_duration_sec` (`E:L4237-4256`, `B:L4218-4228`, `T:L4486-4505`).

4. **SIMPLIFY preserved Relay/Checkpoint helpers (pure native):**
   - `record_clip_relay_meta` (`E:L617`, `B:L610`, `T:L616`): drop `dialogue_track_hash`, `voice_swap_hash`, `voice_swap_telemetry`, `precision_override_telemetry`; record `"voice_mode": "native"`.
   - `should_reuse_standalone_clip_checkpoint` (`E:L1005`, `B:L998`, `T:L1004`): drop `episode_has_dialogue_lock`, `dialogue_track_hash`, `desired_voice_swap_hash`, and `resample_standalone_clip_audio_to_48k` mismatch branches; keep file validity, dimensions, duration, and GCS checkpoint download reuse.
   - `resolve_relay_chain_execution_plan` (`E:L5540`, `B:L5560`, `T:L5659`): drop `dialogue_track_hash` and `voice_swap_hash` invalidation checks; keep segment/checkpoint/reroll resume logic.

5. **CLEAN ComfyUI Graph Builders & Enforce Per-Clip Realism LoRA + Zero `ref_audios` / Zero Hard-Lock:**
   - `Episode_Engine`: `build_realism_production_graph` (`E:L4308-4525`) & `build_realism_relay_clip_graph` (`E:L4526-4969`)
   - `Episode_Batch`: `build_episode_clip_graph` (`B:L4313-4537`) & `build_episode_relay_clip_graph` (`B:L4545-4995`)
   - `Prompt_Lab_Turbo8`: `build_turbo8_clip_graph` (`T:L4506-4686`) & `build_turbo8_relay_clip_graph` (`T:L4687-5089`)
   - In ALL 6 graph-builder functions:
     - Remove `audio_filenames` / `LoadAudio` / `ref_audios.ref_audio_*` node injection (if non-empty `audio_filenames` or `voice_refs` passed, fail fast with `RETIRED_VOICE_MODE`).
     - Remove `dialogue_guide_audio_filename`, `dialogue_denoise_mask_filename`, `dialogue_speech_token_spans`, `voice_mode`, `VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask` hard-audio-lock subgraph.
     - Remove `has_audio_refs` from `ensure_realism_trigger_in_prompt`.
     - In `Episode_Engine` & `Episode_Batch` (both standalone and relay builders): resolve `eff_use_realism_lora` **strictly per clip** honoring:
       - `realism_lora_active: bool | None` (if `False`, force `eff_use_realism_lora = False`),
       - `dialogue_mode == "dialogue_allowed"`,
       - non-empty `dialogue` list on `clip`,
       - `<d>` tag regex `r"<d\b[^>]*>"` in `prompt`.
       - When bypassed on a talking clip: emit `MiniMaxH3SigmaShift` (no `LoraLoaderModelOnly`), call `strip_realism_trigger_from_prompt(prompt)`, set scheduler (`raw_sched` if in `("simple", "beta")`, else `"simple"` when `int(steps) == 20 or is_talking_clip` else `"beta"`), and print `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
       - When active on a silent clip in photorealistic `realism_30step`: emit `LoraLoaderModelOnly` (`h3-realism-people-t2v-i2v-r2v.safetensors`, `strength_model=float(realism_strength)`) and `ensure_realism_trigger_in_prompt(prompt)`.

6. **CLEAN Asset Staging & Main Render Loop (Cell 5 of all 3 video notebooks) & Assembly (`Episode_Engine` Cell 6 / `Episode_Batch` Cell 5):**
   - Call `assert_pure_native_video_audio_nb(episode)` at the top of Cell 5 (`Episode_Engine`, `Prompt_Lab_Turbo8`) and immediately after loading `episode_doc` inside `Episode_Batch`'s `try:` block (so legacy batch jobs fail fast as `StructuralJobError("RETIRED_VOICE_MODE", ...)` without retrying!).
   - In `_stage_engine_clip_assets` (`E:L6122`), `_stage_batch_clip_assets` (`B:L6900`), and `_stage_turbo8_clip_assets` (`T:L6216`):
     - Delete `voice_refs` / `voice_references` staging, `<Audio N>` checks, `probe_voice_duration_sec` checks, `verify_and_stage_voice_swap_assets`, `download_dialogue_wav_pair_hash_scoped`, `build_chained_guide_32k_window_wav`, `write_hard_audio_denoise_mask_png`.
     - Enforce `1 <= len(visual_refs) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`).
     - Pass `realism_lora_active=seg_clip.get("realism_lora_active")`, `dialogue_mode=seg_clip.get("dialogue_mode")`, `has_spoken_dialogue=bool(seg_clip.get("dialogue"))` into the graph builders.
   - In main render loops: delete `execute_post_render_voice_swap_clip`, `execute_post_render_precision_override_audio`, `mux_standalone_clip_with_audio_lossless_video`, `resample_standalone_clip_audio_to_48k`, `resample_relay_flac_to_48k`, `episode_has_dialogue_lock`, and `staged_rvc_files` cleanup (`B:C5:L6770`).
   - In `stitch_episode_with_music_bed` (`Episode_Engine` C6:L583-595 & `Episode_Batch` C5:L6185-6196):
     - Replace `has_dialogue_locked_clips` legacy checks (`voice_studio_locked`, `voice_swap`, `precision_override`) with pure-native talking episode detection (`dialogue_mode == "dialogue_allowed"` OR non-empty `cl.get("dialogue")` OR `<d>` tag in `cl.get("prompt")`), preserving speech-ducked music-bed mixing (`sidechaincompress` + loudness normalization) for native talking episodes!
   - In `concat_draft_clips_uniform` (`Prompt_Lab_Turbo8` C5:L1166 & L7276): drop `episode_has_dialogue_lock` / `DIALOGUE_MASTER_SAMPLE_RATE` argument and pass `target_audio_sample_rate=None`.

---

### 4.2 Direct Studio Fenced `5 s` `active.json` Heartbeat & Unconditional `finally` `runtime.unassign()` (All 3 `{Direct Studio Notebook}`s)

Applies to:
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cells 1..6; 7 total cells)
2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cells 1..5; 6 total cells)
3. `notebooks/MiniMax_H3_Character_Swap.ipynb` (Cells 1..5; 6 total cells)

**Exact Architecture & Insertion Points (EC-22, §3.7.1 Plane 1, B-09):**

1. **Cell 1 (Define + Claim + Start `5 s` Heartbeat):**
   - Keep existing `#@param` names intact (`films_colab.py` stamps them via `_stamp_param_line`); optionally add `SESSION_ID = ""  #@param {type:"string"}` (auto-generates `ds_<utc>_<hex8>` if empty).
   - Add `_CASAbort` handling to `HeadlessGCSColabClient.cas_update_json` (identical to `Qwen_Image_2_1_Studio.ipynb:C1:L70,486-490`).
   - Add constants:
     - `DIRECT_STUDIO_SCHEMA_VERSION = "1.0"`
     - `DIRECT_STUDIO_ACTIVE_PATH = "direct_studio/session/active.json"`
     - `DIRECT_STUDIO_RECEIPT_PREFIX = "PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:"`
     - `DIRECT_STUDIO_NOTEBOOK_NAME = "<exact .ipynb filename>"`
   - Add functions (modeled directly on `Qwen_Image_2_1_Studio.ipynb:C1:L761-982`):
     - `claim_direct_studio_session(gcs, *, session_id, worker_token, notebook_name, channel_id, target_id, gpu_name, gpu_vram_gb, state="booting", message="") -> dict`
     - `class DirectStudioHeartbeatThread` (`interval_sec=5.0`, `superseded_event`, OCC CAS on `direct_studio/session/active.json` checking BOTH `session_id` AND `worker_token`, updating `updated_at` every `5 s`).
     - `emit_direct_studio_receipt_and_unassign(gcs, *, session_id, worker_token, notebook_name, channel_id, target_id, stop_reason, ok, started_mono, heartbeat=None, error_message=None, invoke_unassign=True, unassign_fn=None, flush_sleep_sec=0.5) -> dict`:
       - Guarded by idempotent `_DIRECT_STUDIO_TEARDOWN_DONE` flag so double-teardown never happens.
       - Stops `heartbeat` first (`heartbeat.stop()`).
       - Transitions `direct_studio/session/active.json` via fenced OCC CAS (`session_id` + `worker_token`) to `"state": "offline"`, `"unassign_invoked": bool(invoke_unassign)`, `"stop_reason": stop_reason`, `"error": error_message`, `"finished_at": now_iso`, `"updated_at": now_iso`.
       - Emits single-line `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:<json>` (`flush=True` + `sys.stdout.flush()` + `time.sleep(flush_sleep_sec)`).
       - Unconditionally invokes `unassign_fn()` or `from google.colab import runtime as colab_runtime; colab_runtime.unassign()` when `invoke_unassign=True`.
   - At the bottom of Cell 1 (after `GCS_CLIENT` init and GPU probe, wrapped in `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` for the new lifecycle boot OR guarded cleanly so notebook execution runs identically in Colab while unit tests can import the helpers cleanly!):
     - Create `DIRECT_STUDIO_SESSION_ID`, `DIRECT_STUDIO_WORKER_TOKEN`, `DIRECT_STUDIO_STARTED_MONO = time.monotonic()`.
     - Call `claim_direct_studio_session(...)` and start `DIRECT_STUDIO_HEARTBEAT = DirectStudioHeartbeatThread(..., interval_sec=5.0); DIRECT_STUDIO_HEARTBEAT.start()`.
     - If a post-claim gate fails inside Cell 1 (e.g., `Character_Swap` `FORBIDDEN_PROFILE_COMBO` or 0-byte asset fetch at L842–890), catch `BaseException` and call `emit_direct_studio_receipt_and_unassign(..., stop_reason="error", ok=False, error_message=str(exc))` before re-raising!

2. **Intermediate Cells (Cells 2, 3, 4 in all 3 Direct Studio notebooks + Cell 5 in `Episode_Engine`):**
   - Update `DIRECT_STUDIO_HEARTBEAT.set_state(state=..., message=...)` at cell start (`"installing"`, `"downloading_model"`, `"loading_pipeline"`, `"rendering"`).
   - Wrap executable body in `try: ... except BaseException as _ds_exc:` → call `emit_direct_studio_receipt_and_unassign(..., stop_reason=("cancelled" if isinstance(_ds_exc, KeyboardInterrupt) else "error"), ok=False, error_message=str(_ds_exc))` then `raise`!
   - **Why this is mandatory (`EC-22`):** In Colab `Run All`, an exception or user interrupt in Cell 2, 3, 4, or 5 halts execution immediately and NEVER runs the last cell. Without per-cell `except BaseException:` teardown, `direct_studio/session/active.json` would remain live until `45 s` stale expiry and the Colab GPU would NOT call `runtime.unassign()`!

3. **Final Cell (`Episode_Engine` Cell 6, `Prompt_Lab_Turbo8` Cell 5, `Character_Swap` Cell 5):**
   - Wrap the entire executable run block (after helper definitions) in:
     ```python
     _ds_ok = False
     _ds_stop_reason = "error"
     _ds_error = None
     try:
         # ... render / assemble / package / publish / inline display ...
         # (For Character_Swap: covers BOTH `full_swap` and `mask_preview_only` paths!)
         _ds_ok = True
         _ds_stop_reason = "completed"
     except KeyboardInterrupt as _ds_kb:
         _ds_stop_reason = "cancelled"
         _ds_error = f"Cancelled by operator: {_ds_kb}"
         raise
     except BaseException as _ds_exc:
         _ds_stop_reason = "error"
         _ds_error = f"{type(_ds_exc).__name__}: {_ds_exc}"
         raise
     finally:
         DIRECT_STUDIO_FINAL_RECEIPT = emit_direct_studio_receipt_and_unassign(
             GCS_CLIENT,
             session_id=DIRECT_STUDIO_SESSION_ID,
             worker_token=DIRECT_STUDIO_WORKER_TOKEN,
             notebook_name=DIRECT_STUDIO_NOTEBOOK_NAME,
             channel_id=...,
             target_id=...,
             stop_reason=_ds_stop_reason,
             ok=_ds_ok,
             started_mono=DIRECT_STUDIO_STARTED_MONO,
             heartbeat=globals().get("DIRECT_STUDIO_HEARTBEAT"),
             error_message=_ds_error,
             invoke_unassign=True,
         )
     ```
   - **CRITICAL Ordering:** Emit `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON` and call `runtime.unassign()` **AFTER** `package_and_publish_web_delivery(...)` and `run_receipt.json` upload complete (and inside `finally:` even on error/cancel), so GCS outputs are 100% durable before the VM disconnects!

---

### 4.3 `Qwen_Image_2_1_Studio.ipynb` Verification & Alignment Edits

Directly verified against [Qwen_Image_2_1_Studio.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/Qwen_Image_2_1_Studio.ipynb) (5 cells):
- **Already compliant:**
  - `PLATODOOM_NOTEBOOK_IMPORT_ONLY` guards on Cells 1, 2, 3, 4.
  - Fenced `5.0 s` `SessionHeartbeatThread` (`session_id` + `worker_token` OCC CAS on `image_studio/session/active.json`, `Cell 1:L803-886`).
  - `emit_image_studio_receipt_and_unassign` (`Cell 1:L908-982`) emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` with `"unassign_invoked": true`, sets `active.json` `"state": "offline"` (or `"error"` on crash), and invokes `google.colab.runtime.unassign()`.
  - `run_image_studio_worker_loop` (`Cell 4:L1166-1448`) recovers orphaned `running` jobs from superseded sessions as `failed` / `WORKER_LOST` and deletes stale inbox pointers (`L1297-1325`), and executes unconditional `finally:` teardown (`L1421-1448`).
  - `0` hardcoded LLM system prompts.
- **Identified Gaps to Align in Part 5:**
  1. **Explicit Reference Path Allowlist (`Cell 4:L843-845`):** Currently `execute_single_image_studio_job` passes `ref.get("gcs_object_path")` directly to `gcs.download_cached(ref_gcs_path, cache_dir)` with **zero** prefix/traversal validation. Add `validate_image_studio_reference_path(object_path: str) -> str` (mirroring `platodoom/image_studio.py:494-538` Gate 1/2):
     - Permits `image_studio/<non-empty>`, `refs/<non-empty>` (explicitly covering `refs/state_variants/<entity_id>/<state_hash>.png`), and 4-segment `channels/<cid>/sets/<filename>` (`^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$`).
     - Rejects traversal (`..`/`.`), backslashes, leading/trailing `/`, `//`, control chars (`INVALID_MEDIA_PATH`), and non-set `channels/<cid>/*` or nested `channels/<cid>/sets/a/b.png` (`FORBIDDEN_MEDIA_PATH`) before calling `gcs.download_cached(...)`!
  2. **Early Boot Failure Unassign (`Cell 2` & `Cell 3`):** Currently, if Cell 2 (`L375-384`) or Cell 3 (`L530-541`) raises an exception after Cell 1 claimed `active.json` and started `HEARTBEAT`, it marks `active.json` `"error"` and stops `HEARTBEAT` but does **not** emit `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` or call `runtime.unassign()` (leaving the GPU allocated on boot crash!). Wrapping Cell 2 & Cell 3's top-level runtime blocks (`if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):`) in `except BaseException:` calling `emit_image_studio_receipt_and_unassign(..., final_state="error", stop_reason="error", invoke_unassign=True)` closes this leak cleanly.
  3. **Verify `Cell 0` markdown & `Cell 4` docstring** reflect `refs/` (including `refs/state_variants/`) and `channels/<cid>/sets/` read support.

---

### 4.4 `MiniMax_H3_Character_Swap_Batch.ipynb` Verification & Alignment Check

Directly verified against [MiniMax_H3_Character_Swap_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/notebooks/MiniMax_H3_Character_Swap_Batch.ipynb) (6 cells):
- **Already compliant:**
  - `LEASE_TTL_SEC = 900`, `HEARTBEAT_INTERVAL_SEC = 60`, `SESSION_SOFT_LIMIT_SEC = 36000`, `NVME_MIN_FREE_GB = 15.0` (`Cell 1:L9-12`).
  - Checks `SESSION_SOFT_LIMIT_SEC` between jobs (`Cell 5:L375-379`), calls `package_and_publish_web_delivery` (`Cell 5:L711`), calls `mark_job_completed_fenced` (`Cell 5:L762`), emits `PLATODOOM_BATCH_RECEIPT_JSON` with `"unassign_invoked": bool(unassign_available)` (`Cell 1:L1010-1017`), and calls `_colab_runtime.unassign()` (`Cell 5:L831-839`).
  - `resolve_manifest_asset_gcs_path` (`Cell 1:L1023-1052`) already allows `refs/` (including `refs/state_variants/`), `channels/`, `studio_assets/`, `submissions/`, `platodoomsocial/`.
  - `_apply_platodoom_watermark_standalone` (`Cell 1:L1330-1454`) is 100% byte-identical (`beafb6fe63d99a60`).
  - `0` legacy `Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`voice_swap`/`precision_override` code; `"ref_audios.ref_audio_0": ["window", 6]` (`Cell 5:L287`) is the legitimate source-video audio window.
- **Minor Verification Item:** Confirm that if an unhandled error occurs inside the outer Cell 5 drain loop (outside the per-job `try/except`), `emit_batch_receipt_and_unassign(...)` is still guaranteed to run via an outer `try: ... finally:` around `while True:` (currently `emit_batch_receipt_and_unassign` at `Cell 5:L831` is bare after `while True:`, same in `Episode_Batch:C5:L7755` — wrapping the `while True:` drain loop in `try: ... finally: emit_batch_receipt_and_unassign(...)` in BOTH FIFO Batch notebooks guarantees zero GPU leak even on unexpected outer-loop errors!).

---

## 5. Upstream Callers, Downstream Consumers & Test Impact

### 5.1 Upstream Python Callers (READ-ONLY — Do NOT Edit in Part 5)
- [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/films_colab.py):
  - `build_configured_episode_notebook_dict` (L1218): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `SCHEDULER`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`; runs `_assert_notebook_has_no_hardcoded_secrets` and `_assert_episode_notebook_has_no_legacy_seed_vc_v1` (removing all Seed-VC cleanly satisfies this guard!).
  - `build_configured_swap_notebook_dict` (L1766): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`.
  - `build_configured_batch_notebook_dict` (L3780): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`.
  - `build_configured_image_studio_notebook_dict` (L6251): stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `WEIGHT_PRECISION`.
    - **Read-Only Upstream Defect Observation (DO NOT edit in Part 5):** Line 6365 of `platodoom/films_colab.py` contains a pre-existing pasted guard `if qkind == "episodes":` inside `build_configured_image_studio_notebook_dict` where `qkind` is undefined (`NameError` if called directly). Noted for awareness only; strictly outside Part 5's `notebooks/` file boundary.
  - `_run_selenium_colab_episode_worker` (L2243): parses `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:<json>` via `parse_direct_studio_receipt_from_output` (L99) BEFORE evaluating `dialogErrors`, and releases Plane 4 lock with `terminal_verified=True` when `observed_receipt.get("unassign_invoked") is True`.
  - `run_selenium_colab_batch_worker` (L4193): parses `PLATODOOM_BATCH_RECEIPT_JSON:<json>`.
  - `_run_selenium_colab_image_studio_worker` (L6633): parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>`.
- [platodoom/leases.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/leases.py):
  - `_probe_plane1_gcs_active` (L1732) & `_open_tab_terminal_verified_in_plane1` (L2198): reads `image_studio/session/active.json`, `voice_studio/session/active.json`, and `direct_studio/session/active.json` (`45.0 s` staleness window, terminal states `{"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"}`).
- [platodoom/director_room.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/director_room.py):
  - Phase 2 launches `Qwen_Image_2_1_Studio.ipynb` (`refs/state_variants/...` + `channels/<cid>/sets/...`), reconciles `WORKER_LOST`, waits for `unassign_invoked: true` + `active.json` `offline`, then Phase 3 launches `MiniMax_H3_Episode_Batch.ipynb`.
- [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/channels.py) & [platodoom/image_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T192719-118-fb2i/platodoom/image_studio.py):
  - Define canonical `assert_pure_native_video_audio`, `resolve_clip_realism_lora_active`, and `validate_media_proxy_path` / `derive_reference_source_kind` contracts mirrored in the 6 notebooks.

### 5.2 Existing Test Suites Touching the 6 Notebooks

- **Must continue passing (preserved invariants — cell counts, watermark byte-parity, relay, assembly, batch autocontinue, Image Studio, Part 4 4-plane lock):**
  - `tests/test_fs038_part2_colab_graphs.py` (cell counts, watermark, graph contracts)
  - `tests/test_fs038_part3_audio_mastering.py` (5-notebook byte-identical `_apply_platodoom_watermark_standalone`, cell counts, `stitch_episode_with_music_bed`)
  - `tests/test_fs042_part3_colab_relay_engine.py` (Choice A Relay engine, cell counts)
  - `tests/test_fs042_part4_scalable_episode_assembly.py` (O(1) assembly, watermark byte-parity, cell counts)
  - `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` (Batch `36000 s` `SESSION_SOFT_LIMIT_HANDOFF`, cell count = 6)
  - `tests/test_fs037_part1_image_studio_engine.py` & `tests/test_fs040_part1_comfyui_worker_and_store.py` (`Qwen_Image_2_1_Studio.ipynb`)
  - `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py` (4-plane lock, `direct_studio/session/active.json`, `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`)
  - `tests/test_colab_drive_notebook_sync.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_batch_architecture_and_ui.py`
- **Legacy pre-FS-050 voice-mode test suites (directly assert retired `Seed-VC`/`RVC`/`RoFormer`/`WASAudioReverb`/`precision_override`/`voice_swap` code that FS-050 §3.4 explicitly removes):**
  - `tests/test_fs043_part4_colab_audio_guided_rendering.py` (legacy `dialogue_track` / `voice_studio_locked`)
  - `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` (legacy `voice_swap` + hard-audio-lock)
  - `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py` (legacy `Plachtaa/seed-vc` v2.0 + `WASAudioReverb`)
  - *(Note: Part 5 implementation should add a dedicated `tests/test_fs050_part5_colab_media_notebooks.py` verifying all FS-050 Part 5 contracts—zero retired voice modes across all 3 video notebooks, `RETIRED_VOICE_MODE` fail-fast, per-clip Realism LoRA bypass, 5-notebook byte-identical watermark, exact cell counts, fenced `5 s` `direct_studio/session/active.json` + unconditional `finally` `runtime.unassign()` in all 3 Direct Studio notebooks, `Episode_Batch`/`Swap_Batch` `36000 s` handoff & teardown, `Qwen_Image_2_1_Studio.ipynb` reference path allowlist & receipt, and untouched `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` checksum.)*

