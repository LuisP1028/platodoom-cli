# Refined Specification (Auto-Bridged Stage 1 for Run `20261225T163817-303-1u5g`)

## Active FS-036 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261225T163817-303-1u5g/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261225T163817-303-1u5g/architecture-and-dag.md`) across all sections of `functional_specification_036.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-036 `platodoom/` + `web/` + 3 Colab episode notebook edits, live local Playwright UI verification across both `platodoom films` Studio and Public `+ Create`, and comprehensive unit/integration/notebook-topology tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261225T163817-303-1u5g` for human review and live Colab GPU verification before merging.

## FS-036 Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution (never silently clamp invalid durations, silently drop keyframes, or silently degrade a chained clip into an unchained cut), and runtime-reality verification.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-036 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/films.py`, `platodoom/films_colab.py` if needed, `platodoom/web_api.py`, `platodoom/gcs_storage.py` / `platodoom/batch_queue.py` if needed, `web/index.html`, `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, bundle manifest sync in `platodoom/bundle.py` & `bin/platodoom.mjs` if any new module is introduced, and comprehensive tests).
- **Live Route Discrepancy Alignment (`web_api.py` & `api-client.js`):** The live Server Mac API and `web/js/api-client.js` use `POST /api/web/submit/scene`, whereas FS-036 text refers to `POST /api/submissions/scene`. Implement all FS-036 validations and behaviors on the live `POST /api/web/submit/scene` route (preserving `web/js/api-client.js` and FS-035 parity) AND register `POST /api/submissions/scene` as a clean alias to the exact same handler so both contract paths behave identically.
- **Mandatory FS-036 Functional, Schema & Colab Contracts (§1–§7):**
  1. **Native `17k + 5` Temporal Grid, Trained Ceiling (`<= 362f`) & 60s Continuous Chain Cap (`<= 1,440f`) (§1, §2.1, §4.2):** Expose ONLY three presets (`5s = 124f`, `10s = 243f`, `15s = 362f`) in local `{Custom Clip Builder}` & Public `+ Create`, while preserving legacy Seed Bank Montage frame counts (`56/73/90/107/124`) in manifest validation for backward compatibility. Hard-reject any `num_frames > 362` or chained `overlap + extension > 362` with HTTP `400` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) — NEVER silently snap/clamp `> 362`. Deterministically resolve `continuation = {overlap_frames: 22, extension_frames: 119|238|340, window_frames: 141|260|362}` (`<= 362f`, so chained 15s uses `340f` extension / `14.17s` visible). Hard-reject any continuous chain run exceeding `1,440` cumulative visible frames (`60.0s`) with HTTP `400` (`CHAIN_RUN_DURATION_EXCEEDED`). Compare `duration_sec` against effective visible duration (`continuation.extension_frames / 24.0` when chained).
  2. **Per-Image Bridging Roles & Chaining State Rules (§3.1–§3.3, §4.1, §6):** Support `frame_role` (`reference` default, `start_frame`, `middle_frame`, `end_frame`) and `keyframe_time_sec` (required/auto-defaulted to clip midpoint `2.5s`/`5.0s`/`7.5s` for `middle_frame`, `null` otherwise, bounded strictly to `[0.5, visible_duration_sec - 0.5]` -> `INVALID_KEYFRAME_TIMESTAMP`). Enforce `<= 1` per keyframe role (`DUPLICATE_KEYFRAME_ROLE`; UI atomically swaps prior holder back to `Reference`), lock `kind == 'style'` to `reference` (`INVALID_STYLE_FRAME_ROLE`), forbid `chain_from_previous: true` on Clip #1 (`INVALID_CHAIN_ON_FIRST_CLIP`), forbid `chain_from_previous: true` + `start_frame` (`CHAIN_START_FRAME_CONFLICT`), reject `chain_from_previous: true` or multi-clip arrays on Public `+ Create` (`PUBLIC_CHAINING_NOT_SUPPORTED`), preserve `<= 9` visual / `<= 3` voice / `<= 12` combined caps across all roles, reset Chain toggle to OFF after Add Clip, auto-reset `chain_from_previous` to `false` when moving/deleting into Clip #1 or crossing the `1,440f` chain cap, and keep `Seed Bank Montage` & Character Swap completely untouched (no nagging stale-chain banners or forced cascade re-rolls).
  3. **Official MiniMax-H3 `Ref2VA` 6-Section Prompt Contract Across All 4 Compilers (`agy-local`, `qwen3.8-27b`, `gemini`, Verbatim) & Validator (§2.2):** Strict `<Picture 1..K>` 1-based attachment order; independent sequential `<Subject 1..S>` for `role == 'reference'` ONLY; standalone `<Picture k>` lines for pinned keyframes ONLY (exact bijection, zero artificial `<Subject>` wrappers on pinned frames, zero ghost slots — e.g. interleaved Template A MUST validate cleanly); deterministic `summary:` tag prefix (`video continuation`, `keyframe completion`, `reference generation`, `audio reference`); `retention_analysis:` preserving exact labels and zero `(Sx)` IDs; `detailed_description:` with untimed `[Shot 1]`, strictly sequential monotonic `[Shot N] At MM:SS.mmm` strictly `< visible_duration_sec` with `>= 0.50s` remaining (`INVALID_SHOT_TIMECODE`), official keyframe anchors (`the shot begins from <Picture s>`, `the shot's keyframe corresponds to <Picture m>`, `the shot ends on <Picture e>`), continuation opening prose aligned with Clip `i-1`'s ending state, duration-scaled dialogue pacing (`5s: 12-18w`, `10s: 22-34w`, `15s: 32-50w`), positive-only CFG=1.0 & `r34l1sm` hygiene, and `<= 200 ms` Verbatim latency / `<= 20 ms` 24-clip validation budget.
  4. **Colab Episode Notebooks — Official Precision Matrix, Host-RAM Gate & Native Continuation Graph (§3.2, §3.4, §4.3, §5.2):** Update all 3 episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) with zero wheel-reinvention: clone/install `ttulttul/ComfyUI-Minimax-H3-Continuation` and fail-fast verify HTTP 200 `/object_info/<node>` for `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, and `MiniMaxH3AppendContinuation`; fix the `vram_gb >= 38.0` A100-40GB OOM bug with the exact VRAM matrix (`< 21 GiB` hard fail; `21-34.9 GiB` L4 `pruned_w6a8`; `35-69.9 GiB` A100-40GB `pruned_int8_convrot`; `>= 70 GiB` A100/H100-80GB `pruned_bf16`) + independent `int8_convrot` and `w6a8` kernel probes (modeled on `MiniMax_H3_Character_Swap.ipynb` Cell 2, deterministic `pruned_fp8_scaled` + `video_vae_fp16` fallback with telemetry) + `MiniMaxH3ContextWindows` (`context_length=124, context_overlap=39, fuse_method='pyramid', freenoise=True`) ON strictly for `> 141f` on `< 70 GiB` GPUs and OFF for `<= 141f` + `< 64 GiB` host-RAM pre-flight gate (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` for `> 720f` `768p` chains). Partition episodes into ordered render segments (`clip_<NN>.mp4` unchained; `chain_<SS>_to_<EE>.mp4` chained `<= 1,440f` as ONE native ComfyUI graph passing `MiniMaxH3GuidedContinuationWindow`'s fresh latent into `MiniMaxH3AddGuide` with `+22` middle-frame offset and `frame_idx=-1` end frame, routing positive conditioning through `MiniMaxH3LatentTailGuide` on the active edge into `BasicGuider`, appending via `MiniMaxH3AppendContinuation`, and resolving the terminal `SaveVideo` output node dynamically). Support clean segment-level GCS crash-resume (never silently degrading chained clips to unchained cuts), segment-aware `stitch_episode_with_music_bed` (crossfading strictly across unchained segment boundaries), bounded 5-retry transient `/history/{prompt_id}` polling, and continuous `BatchLeaseHeartbeat` renewal with no short per-clip poll timeout.
- **Runtime Verification Hygiene:** Run `node --check` on all `web/` JS modules (and syntax-check embedded `films.py` JS), audit `web/` for zero leaked secrets, run comprehensive `pytest` suites covering every §7.1–§7.3 contract plus notebook JSON/AST/graph-topology/VRAM-matrix/host-RAM-gate/segment-resume/stitcher tests AND regression suites (`test_fs028..035`, `test_web_api.py`, `test_batch_*`), AND boot BOTH a real local `FilmsLocalServer` (`platodoom films`) AND a real local Server Mac `web_api` + static `web/` server to live-verify all `{Custom Clip Builder}` + untouched `Seed Bank Montage` + Public `+ Create` controls and state transitions via scoped `playwright` MCP (`0` JS console errors). Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed. (Note: live remote multi-hour Colab GPU renders from §7.4 are verified post-run on `agent/plan-<runId>` by the operator before merging to `main`.)
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..035*.mts`, or stock `.sandcastle/*.md` files.

## Seed Specification (`functional_specification_036.md`)
# Functional Specification 036: 15-Second Native MiniMax-H3 Clips, Per-Image Keyframe Bridging & Seamless Latent-Tail Clip Chaining

**Document ID:** `functional_specification_036`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio `{Custom Clip Builder}`, Ref2VA Prompt Compilers & Manifest Validators, `{Public TikTok-Style Website}` `+ Create` & SSH Server Mac Web API, `{GCS Single Source of Truth}` Episode/Checkpoint Storage, `{Direct Studio Notebook}`, and `{FIFO Batch Notebook}`)  
**Builds On:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture, Visual Styles & Base Zero-LoRA Routing)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_033.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_033.md) (Clean `Creator`, `Title`, `Description` Metadata)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Studio UI Utility-Only Layout)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (Platodoom Social `+ Create` Full Films Control Parity, Personal Gemini API & On-Demand Colab Rendering)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Authoritative Primary Sources:**
- `MiniMaxAI/MiniMax-H3` (Official Hugging Face Repository):
  - `README.md` (Output duration `4–15 seconds` at `24 FPS`, `32 kHz` stereo audio at `40 Hz` latent rate, `768p` short edge, Ref2VA caps `<= 9` images / `<= 3` videos / `<= 3` audios / `<= 12` combined)
  - `Ref2VA/video_vae/config.json` (`vae_clip_length: 17`, `vae_token_drop: 3`)
  - `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (§1–§7: 6-section `Ref2VA` schema, standalone `<Picture N>`, `<Video N>`, `[keyframe completion]`, `[video continuation]`, `[Shot N] At MM:SS.mmm`, anchor phrasing)
  - `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` (§4.2 shots/cuts, §4.4 dialogue/continuity markers)
  - `MiniMax-AI/MiniMax-H3` (`skills/h3-prompt-writing/SKILL.md`: strict timeline-to-duration matching across `4–15s`)
- `Comfy-Org/ComfyUI` & `Comfy-Org/MiniMax-H3` (Official Open-Weights ComfyUI Integration):
  - `comfy_extras/nodes_minimax_h3.py` (`17k + 5` grid, `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, trained range `124–362` frames)
  - `comfy/model_base.py` (`MiniMaxH3._window_payload` verifying native keyframe/AV-tail + reference preservation under `MiniMaxH3ContextWindows`)
  - `docs.comfy.org/tutorials/video/minimax/minimax-h3` & `workflow_templates/templates/video_minimax_h3_r2v.json` / `video_minimax_h3_multiframe_reference.json` (official checkpoint precision tiers `pruned_w6a8` / `pruned_int8_convrot` / `pruned_fp8_scaled` / `pruned_bf16` and built-in `MiniMaxH3ContextWindows` for limited VRAM)
- `ttulttul/ComfyUI-Minimax-H3-Continuation` (Validated Native Latent-Tail Continuation Nodes built directly on ComfyUI's arbitrary-frame H3 AV guide API: `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `docs/LEARNINGS.md`)

---

## 1. Non-Negotiable Mandate, Scope Boundaries & Preserved Invariants

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements:** This specification exhaustively defines desired `{functionality}`, external model/node contracts, data/manifest schemas, state transitions, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper signatures, regex implementations, and mechanical diffs.
> 2. **Zero Wheel-Reinvention Mandate:** Rendering on Colab MUST reuse official, maintained ComfyUI & community building blocks directly — specifically ComfyUI's built-in `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, and `MiniMaxH3ContextWindows` nodes, Comfy-Org's official pruned precision checkpoints (`pruned_bf16`, `pruned_int8_convrot`/`pruned_fp8_scaled`, `pruned_w6a8`), and the existing `ComfyUI-Minimax-H3-Continuation` node package (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`). Zero custom diffusion math, zero model monkey-patching, zero custom `> 60s` latent-flush/tail-slicing workarounds, zero custom mid-chain latent serialization/reload plumbing, and zero `vLLM`/`llama.cpp` runtime replacement.
> 3. **Hard Temporal Envelopes:**
>    - **Single-Pass Trained Ceiling (`<= 362f` / `15.08s`):** MiniMax-H3's trained temporal ceiling is **362 frames (`15.08s` at `24 FPS`)** on its native `17k + 5` grid. Every single generation pass — **including the total sampled window of a chained continuation clip (`overlap_frames + extension_frames`)** — MUST strictly satisfy `<= 362` frames.
>    - **Continuous Chain-Run Ceiling (`<= 1,440f` / `60.0s`):** Any single continuous chain run (consecutive clips linked with `chain_from_previous = true`) MUST strictly satisfy `<= 1,440` cumulative visible frames (`<= 60.0s` at `24 FPS`) so ComfyUI decodes the entire chain run natively in one pass inside Colab host RAM with zero custom splitting logic. Longer episodes (up to `24` clips) simply place a normal unchained cut (`chain_from_previous = false`) between chain runs.
>    - Any request breaching either ceiling MUST fail fast with an actionable HTTP `400` validation error.
> 4. **Fail Fast, Never Mask Failures:** Exceeding the `362f` clip ceiling or `1,440f` chain-run ceiling, out-of-range cut timestamps, conflicting `Chain ON + Start Frame` configurations, or insufficient GPU VRAM (`< 21 GiB`) MUST fail loudly or recover deterministically per §6–§7 — NEVER silently degrade a chained clip into an unchained cut, silently drop a pinned keyframe, or silently clamp an invalid duration without explicit contract compliance.

### 1.1 Exact Feature Surface Matrix

| Surface | `5s / 10s / 15s` Presets | Per-Image Bridging Roles (`Reference` / `Start` / `Middle` / `End`) | Clip Chaining (`Chain from previous clip` ON/OFF) |
|---|---|---|---|
| **Local `platodoom films` → `{Custom Clip Builder}` (`1–24` clips)** | **YES** (`5s`, `10s`, `15s`) | **YES** (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) | **YES** (Clips `2..24`, default **OFF**, native 22-frame AV overlap, max **`<= 60s` / `<= 1,440f`** per continuous chain run) |
| **Local `platodoom films` → `Seed Bank Montage`** | **UNTOUCHED** (preserved as-is) | **UNTOUCHED** (preserved as-is) | **UNTOUCHED** (preserved as-is) |
| **`{Public TikTok-Style Website}` → `+ Create` (Single Native Clip)** | **YES** (`5s`, `10s`, `15s`) | **YES** (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) | **NO** (single native clip up to `15s` only — protects shared Colab queue) |
| **Character Swap Mode (Local Studio & Public Website)** | **UNTOUCHED** (existing `<= 15.0s` source-video swap cap preserved) | **UNTOUCHED** | **UNTOUCHED** |

### 1.2 Explicit Non-Goals & Preserved Subsystems
- **Out of Scope:** Modifying `Seed Bank Montage` UI/prompting/clip generation; adding multi-clip chaining to `{Public TikTok-Style Website}` `+ Create`; supporting single unbroken chains longer than `60s` (`1,440` frames) or building custom latent-flush/tail-slicing workarounds; adding mid-chain raw AV latent `.safetensors` serialization/reload plumbing between ComfyUI runs; adding an automatic Gemini "Generate Matching Bridge Image" button inside the clip composer; adding nagging stale-chain warning badges or forced cascade re-rolls when editing Clip #1; switching inference engines away from ComfyUI; downloading a separate 40 GB `FL2VA` base checkpoint (all features execute natively on the existing `Ref2VA` checkpoint).
- **Backward Compatibility Preserved (Zero Regression):**
  - Existing published `episode.json` manifests (including legacy `56`/`73`/`90`/`107`/`124` frame counts from `Seed Bank Montage` or prior runs, and clips lacking chaining or image-role fields) MUST continue to validate, load, render, and stitch without breaking.
  - Existing FS-028 visual styles / Base Zero-LoRA routing / `Styles` references, FS-030 per-image retention mode controls, FS-031 per-clip dialogue controls, FS-033 metadata (`Creator`, `Title`, `Description`), FS-034 decluttered Studio UI, FS-035 `+ Create` parity + on-demand Server Mac Colab orchestration, `{Web Delivery Packaging}`, and all three compiler backends (`agy-local`, warm `qwen3.8-27b`, `gemini`) MUST remain fully intact.

---

## 2. Authoritative MiniMax-H3 Temporal Grid, Prompt Syntax & Continuation Contracts

### 2.1 Native `17k + 5` Temporal Grid & Exact Preset Table
MiniMax-H3's Visual VAE (`vae_clip_length = 17`, `vae_token_drop = 3`, `FRAME_PER_TOKEN = (1, 4, 4, 4, 4)`) and 40 Hz stereo Audio VAE mandate exact temporal alignment at `24 FPS`:

$$\text{frames}(k) = 17k + 5, \qquad T_{\text{video\_latent}}(k) = 5k + 2, \qquad T_{\text{audio\_latent}}(\text{frames}) = \text{round}\!\left(\frac{\text{frames}}{24} \times 40\right)$$

#### Canonical User-Facing Clip Length Presets (`{Custom Clip Builder}` & Public `+ Create`)

| Preset Label | Unchained Sampled Frames | Unchained Visible Duration (`@24fps`) | Video Latents (`T`) | Audio Latents (`T_40`) | Chained (`overlap = 22f`) Extension Frames (`17m`) | Chained Total Sampled Window (`22 + ext`) | Chained Net Added Visible Duration |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`5s`** *(default)* | **`124f`** (`k=7`) | `5.17s` (display `5.0s`) | `37` | `207` | **`119f`** (`17×7`) | **`141f`** (`5.88s`) | `4.96s` |
| **`10s`** | **`243f`** (`k=14`) | `10.12s` (display `10.0s`) | `72` | `405` | **`238f`** (`17×14`) | **`260f`** (`10.83s`) | `9.92s` |
| **`15s`** *(hard max)* | **`362f`** (`k=21`) | `15.08s` (display `15.0s`) | `107` | `603` | **`340f`** (`17×20`) | **`362f`** (`15.08s`) | `14.17s` |

**Critical Mathematical Invariant (Trained Ceiling Protection on Chained 15s Clips):**
- Because `MiniMaxH3GuidedContinuationWindow` allocates a fresh sampled window of `window_length = overlap_frames + extension_frames` (where `overlap_frames = 22` and `extension_frames` MUST be a multiple of `17`), requesting `extension_frames = 357` (`17×21`) on a chained 15s clip would produce `window_length = 22 + 357 = 379f` (`15.79s`), **breaching MiniMax-H3's `362f` trained ceiling**.
- Therefore, for a chained `15s` clip, the continuation extension MUST be **`340f` (`17×20`, `14.17s` net visible)** so the total sampled window is **`22 + 340 = 362f` (`15.08s`) — strictly within the trained ceiling**.
- Any unchained `num_frames > 362` OR any chained `window_length > 362` MUST be hard-rejected as an explicit `{errors}` violation (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
- **Legacy Compatibility Note:** Internal manifest validation MUST continue accepting legacy Seed Bank Montage frame counts `(56, 73, 90, 107)` alongside the canonical preset set `(124, 243, 362)` so untouched Seed Bank Montage episodes and historical GCS manifests continue functioning identically. `{Custom Clip Builder}` and `{Public TikTok-Style Website}` `+ Create` expose ONLY the three clean presets: **`5s` (`124f`)**, **`10s` (`243f`)**, and **`15s` (`362f`)**.

### 2.2 Verbatim Official MiniMax-H3 `Ref2VA` Prompt Rules & Canonical Templates (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`)
All prompt compilers (local headless `agy`, warm `qwen3.8-27b`, personal Gemini API for `+ Create`, and Verbatim wrapper) and technical prompt validators MUST conform strictly to the following official `MiniMaxAI/MiniMax-H3` `Ref2VA` grammar (`docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` §1–§7):

1. **Six Canonical Lowercase Sections in Strict Order:**
   `subject_definitions:` → `summary:` → `retention_analysis:` → `detailed_description:` → `overall_soundscape:` → `non_diegetic_music:`.
2. **Independent Label Semantics & Numbering in `subject_definitions:` (Official §2.1–§2.5):**
   - **`<Picture 1..K>` (Strict 1-Based Attachment Order):** Every attached visual image (whether `reference` or pinned keyframe) receives its exact 1-based `<Picture k>` ordinal matching `MiniMaxH3ReferenceToVideo`'s `ref_images` connection order so the Qwen3-VL text encoder sees every referenced picture. Total visual slots MUST obey `1 <= K <= 9`, voice slots `0 <= M <= 3` (`total <= 15.0s`), and combined `K + M <= 12`.
   - **`<Subject 1..S>` (Independent Sequential Subject Numbering for `role = "reference"` ONLY):** Normal visual references (characters, animals, props, weapons, vehicles, sets, styles) receive **sequential `<Subject 1>`, `<Subject 2>`, ..., `<Subject S>`** labels citing their source `<Picture k>` (e.g., `<Subject 1> is the armored knight in <Picture 2>, ...`). `<Subject s>` is numbered independently of `<Picture k>` — its number does **NOT** need to equal `k` when pinned keyframes precede or interleave with references. Normal references MUST NOT create a separate standalone `<Picture k>` line.
   - **Standalone `<Picture k>` Entries (Pinned Keyframes `role` in `{"start_frame", "middle_frame", "end_frame"}` ONLY):** Each pinned keyframe creates a **standalone `<Picture k>` line** stating its exact timeline role (e.g., `<Picture 1> is the first frame of [Shot 1], showing ...`, `<Picture 3> is the keyframe of [Shot 1], showing ...`, or `<Picture 4> is the last frame of [Shot N], showing ...`) and MUST NOT be wrapped in an artificial `<Subject>` label.
   - **Voice Reference (`<Audio 1..M>`):** Unchanged from FS-031 (`<Audio j> is the voice-timbre reference for <Subject s> (Sx)...`), citing the bound speaker's sequential `<Subject s>` label and global `(Sx)` speaker ID.
   - **Exact Bijection Contract for Validators:** Every `<Picture 1..K>` attached to the clip MUST be bound once: every `reference` slot `k` MUST be cited inside its corresponding `<Subject s>` definition, and every pinned keyframe slot `k` MUST appear as a standalone `<Picture k>` entry. Zero unreferenced ghost slots and zero out-of-range `<Picture>`, `<Subject>`, or `<Audio>` indices are permitted.
3. **Dynamic Task-Type Prefix in `summary:` (Official §3):**
   - Constructed deterministically with ` + ` separators and zero duplicate tags based on the clip's active capabilities:
     - Include `video continuation` whenever `chain_from_previous` is `true` (Clip `i >= 2`).
     - Include `keyframe completion` whenever `>= 1` visual reference has role `start_frame`, `middle_frame`, or `end_frame`.
     - Include `reference generation` whenever `>= 1` visual reference has role `reference` (or if neither continuation nor keyframe completion is active).
     - Include `audio reference` whenever `>= 1` voice reference (`<Audio 1..M>`) is attached.
   - Examples:
     - Unchained standard clip with only `reference` images: `[reference generation]` (100% backward-compatible).
     - Single clip bridging Start Frame → End Frame with character ref: `[reference generation + keyframe completion]`.
     - Chained Clip 2 continuing from Clip 1 into Scene Y End Frame with character ref + voice: `[video continuation + reference generation + keyframe completion + audio reference]`.
4. **Retention Analysis Entries (`retention_analysis:`, Official §4.1–§4.2):**
   - One line per defined label, strictly preserving the exact labels established in `subject_definitions:`:
     - For every defined normal reference `<Subject s>` (`1 <= s <= S`): `<Subject s> (appears in [Shot ...]): <official_visual_marker> - <explanation>` (preserving FS-030 manual/auto retention markers: `fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`).
     - For every standalone pinned keyframe `<Picture k>`: `<Picture k> ([Shot ...] first frame | keyframe | last frame): <official_visual_marker> - <explanation>` (defaults to `fully_preserved` unless overridden via FS-030 manual retention control).
     - For every `<Audio j>` (`1 <= j <= M`): `<Audio j>: reference - <explanation>` (unchanged).
   - Zero `(Sx)` speaker IDs permitted anywhere in `retention_analysis:`.
5. **Detailed Description (`detailed_description:`, Official §5.1–§5.4):**
   - Begins with 1–2 positive plain-English visual-style opening sentences **before** `[Shot 1]`.
   - `[Shot 1]` has **NO timestamp**.
   - **Multi-Shot Timed Cuts (Allowed on `10s` / `15s` — and `5s` if warranted):** Subsequent shots MUST use exact notation `[Shot N] At MM:SS.mmm, ...` where:
     - Shot indices are strictly sequential (`[Shot 2]`, `[Shot 3]`, ...).
     - Timestamps are strictly monotonically increasing (`t_2 < t_3 < ...`).
     - **Every cut timestamp MUST be strictly less than the clip's effective visible duration** (`t_k < clip_visible_duration_sec`, with at least `0.50s` remaining before clip end so no zero-length shot is authored — using `continuation.extension_frames / 24.0` when `chain_from_previous == true`, e.g., `14.17s` for chained `15s`).
     - Single continuous scenes and smooth Start → End motion bridges default to `[Shot 1]` only; timed cuts are inserted when the user's situation describes distinct shots/angles/beats.
   - **Official Keyframe Anchor Phrasing (Official §5.3):**
     - `start_frame` (`<Picture s>`): explicitly state `the shot begins from <Picture s>` near the start of `[Shot 1]`.
     - `middle_frame` (`<Picture m>` at `T.TT`s): explicitly state `the shot's keyframe corresponds to <Picture m>` at the matching beat in the timeline.
     - `end_frame` (`<Picture e>`): explicitly state `the shot ends on <Picture e>` at the conclusion of the final shot.
   - **Continuation Opening (`chain_from_previous = true`):** Explicitly open `[Shot 1]` by continuing directly from the preceding clip's ending pose, camera motion, lighting, and spatial position before progressing into the new beat/location.
   - **Duration-Matched Word & Dialogue Pacing (`h3-prompt-writing/SKILL.md`):**
     - Narrative detail distributes proportionally across the requested `5s`, `10s`, or `15s` timeline (target `~350–500` English words for multi-beat `10s`/`15s` clips without padding).
     - Spoken dialogue word pacing hint (when Dialogue is ON) scales linearly with visible duration:
       - `5s` (`119–124f`): `~12–18` spoken words (1–2 crisp lines).
       - `10s` (`238–243f`): `~22–34` spoken words (2–4 natural lines/exchanges).
       - `15s` (`340–362f`): `~32–50` spoken words (3–6 natural lines/exchanges).
   - **Positive-Only CFG = 1.0 Rule & Realism Trigger Hygiene:** Unchanged from FS-028 (zero negative phrasing; `r34l1sm` injected ONLY when Realism LoRA is active, stripped when Base Zero-LoRA or Turbo is active).

#### Official MiniMax-H3 `Ref2VA` Canonical Templates (Authoritative Reference for All Compilers & Validators)

**Template A — Mixed Interleaved Keyframes + Normal Reference** *(e.g., Slot 1 = `Start Frame` `<Picture 1>`, Slot 2 = Character `Reference` `<Picture 2>`, Slot 3 = `Middle Frame` `<Picture 3>`, Slot 4 = `End Frame` `<Picture 4>` — illustrating independent `<Subject 1>` numbering)*:

```text
subject_definitions:
<Picture 1> is the first frame of [Shot 1], showing <Subject 1> standing at the opening location and framing.
<Subject 1> is the [character/object] in <Picture 2>, featuring [concrete facial, wardrobe, and material details].
<Picture 3> is the keyframe of [Shot 1], showing <Subject 1> reaching the mid-clip pose and spatial composition.
<Picture 4> is the last frame of [Shot 1], showing the final destination framing and concluding pose.

summary:
[reference generation + keyframe completion] The target video follows <Subject 1> moving continuously from the opening frame <Picture 1>, passing through the midpoint state of <Picture 3>, and arriving cleanly at the final composition of <Picture 4>.

retention_analysis:
<Picture 1> ([Shot 1] first frame): fully_preserved - the opening framing, lighting, and initial subject posture match <Picture 1> exactly.
<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1>'s facial identity, hair, and wardrobe from <Picture 2> remain consistent throughout the motion.
<Picture 3> ([Shot 1] keyframe): fully_preserved - the mid-clip spatial layout, subject action, and framing match <Picture 3>.
<Picture 4> ([Shot 1] last frame): fully_preserved - the concluding framing, environment, and final posture resolve cleanly onto <Picture 4>.

detailed_description:
The target video uses a grounded live-action photographic style with natural depth of field and consistent practical lighting.
[Shot 1] A continuous tracking shot; the shot begins from <Picture 1> as <Subject 1> pushes forward into motion... Midway through the move, the shot's keyframe corresponds to <Picture 3> as <Subject 1> turns and crosses the threshold... Camera motion settles cleanly as the shot ends on <Picture 4>.

overall_soundscape:
Continuous natural ambience, footsteps, and physical contact sounds synchronized with the movement across the space.

non_diegetic_music:
N/A
```

**Template B — Chained Continuation Clip (`chain_from_previous = true`) Bridging into a Target End Frame + Voice Reference** *(e.g., Slot 1 = Character `Reference` `<Picture 1>`, Slot 2 = Scene Y `End Frame` `<Picture 2>`, Audio 1 = `<Audio 1>`)*:

```text
subject_definitions:
<Subject 1> is the [character] in <Picture 1>, featuring [concrete appearance details].
<Picture 2> is the last frame of [Shot 1], showing the destination Scene Y framing and lighting.
<Audio 1> is the voice-timbre reference for <Subject 1> (S1), providing a clear spoken vocal timbre.

summary:
[video continuation + reference generation + keyframe completion + audio reference] Continuing seamlessly from the preceding clip's ending motion and atmosphere, <Subject 1> transitions into the new environment, delivers one brief line guided by <Audio 1>, and resolves onto <Picture 2>.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1>'s identity and wardrobe from <Picture 1> remain consistent across the continuation.
<Picture 2> ([Shot 1] last frame): fully_preserved - the concluding camera framing and environment resolve cleanly onto <Picture 2>.
<Audio 1>: reference - its vocal timbre and pacing guide <Subject 1>'s speech without copying the original recording.

detailed_description:
The target video maintains the realistic live-action cinematography and natural lighting established in the preceding clip.
[Shot 1] Continuing directly from the previous clip's ending pose and forward camera momentum, <Subject 1> (S1) steps cleanly into the adjoining space and says, <d>[English] We made it inside.</d> The camera glides smoothly forward until the shot ends on <Picture 2>.

overall_soundscape:
Room tone and footsteps transition organically from the previous environment into the reverberant interior ambience.

non_diegetic_music:
N/A
```

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Feature A — Per-Image Bridging Roles (`Reference` / `Start Frame` / `Middle Frame` / `End Frame`)
Available in **both** local `platodoom films` `{Custom Clip Builder}` (and Draft Clip Cards) **and** `{Public TikTok-Style Website}` `+ Create` Custom Scene mode:

1. **Role Selection Control:**
   - Every visual reference chip attached to a clip displays a compact **Role** selector offering exactly four values:
     - `Reference` (`"reference"`, **default** — identical behavior to today for characters, props, weapons, vehicles, styles, and empty location/set photos)
     - `Start Frame` (`"start_frame"` — pins the image as the clip's opening frame at visible `0.00s`)
     - `Middle Frame` (`"middle_frame"` — pins the image at a chosen timestamp inside the clip)
     - `End Frame` (`"end_frame"` — pins the image as the clip's final frame)
   - **Style References (`kind = "style"`):** Style references are global visual-treatment anchors (`attribute_transfer`) and remain `Reference` only (cannot be assigned as pixel `Start`/`Middle`/`End` frames).
2. **Cardinality & Mutual-Exclusion Rules (Enforced in UI and Backend Validation):**
   - At most **1** `Start Frame`, at most **1** `Middle Frame`, and at most **1** `End Frame` per clip.
   - Selecting `Start Frame` (or `Middle Frame`, or `End Frame`) on a second image while another image already holds that role either cleanly swaps the prior image back to `Reference` in the UI OR fails fast with HTTP `400` (`DUPLICATE_KEYFRAME_ROLE`) if submitted raw via API.
   - When `chain_from_previous = true` on a clip, `Start Frame` is disabled/unavailable in the UI and rejected via API (`CHAIN_START_FRAME_CONFLICT`), because the previous clip's 22-frame raw latent tail occupies the opening of the clip.
3. **Middle Frame Timestamp Control:**
   - When a visual chip is assigned `Middle Frame`, a compact numeric timestamp input (seconds, step `0.5s`, 1 decimal precision) appears alongside it.
   - **Default Value:** Automatically initializes to the exact midpoint of the active clip's visible duration (`2.5s` for `5s`, `5.0s` for `10s`, `7.5s` for `15s`). Changing the clip's duration preset (`5s` ↔ `10s` ↔ `15s`) updates an unedited default midpoint automatically and clamps any custom timestamp strictly inside the valid interior window `[0.5s, visible_duration_sec - 0.5s]`.
   - API/manifest validation rejects any `middle_frame_sec` outside `[0.5, visible_duration_sec - 0.5]` with HTTP `400` (`INVALID_KEYFRAME_TIMESTAMP`).
4. **Aspect-Ratio Mismatch Handling:**
   - Any pinned `Start Frame`, `Middle Frame`, or `End Frame` image whose aspect ratio differs from the target video canvas (`9:16` or `16:9`) MUST be **automatically center-cropped** to fill the target dimensions cleanly with zero stretching, squishing, or letterboxing (matching `MiniMaxH3AddGuide`'s native center-crop resize contract).
5. **Combined Reference Cap Accounting:**
   - All attached visual images on a clip — `Reference`, `Start Frame`, `Middle Frame`, and `End Frame` combined — count toward MiniMax-H3's hard **`<= 9` visual images** and **`<= 12` combined visual + voice references** limits, and are passed into `MiniMaxH3ReferenceToVideo` in deterministic slot order `1..K` so the Qwen3-VL text encoder sees every `<Picture N>` referenced in the prompt, while pinned frames are *additionally* wired through `MiniMaxH3AddGuide` at their exact frame index.

### 3.2 Feature B — Clip Chaining (`Chain from previous clip`) in Local `{Custom Clip Builder}`
Available **exclusively** inside local `platodoom films` `{Custom Clip Builder}` (`1–24` clips); `Seed Bank Montage` and public `+ Create` do NOT expose multi-clip chaining:

1. **Per-Clip Chain Switch & 60-Second Continuous Chain Cap:**
   - When authoring Clip `2..24` in `{Custom Clip Builder}` (and editable on Draft Clip Cards for Clips `2..24`), expose a clean **Chain from previous clip** toggle (`chain_from_previous: boolean`).
   - **Default State:** **`false` (OFF)** by default whenever adding a new clip, so clips behave as independent cuts unless the operator intentionally enables chaining.
   - **Clip #1 Invariant:** Clip #1 can never be chained (`chain_from_previous` is hidden/disabled in the UI and unconditionally `false` on Clip #1; API rejects `chain_from_previous: true` on Clip #1 with HTTP `400` `INVALID_CHAIN_ON_FIRST_CLIP`).
   - **Hard 60-Second (`<= 1,440` Frames) Cap Per Continuous Chain Run:** Any single unbroken chain run (`first_clip_frames + sum(extension_frames)`) MUST NOT exceed **`1,440` cumulative visible frames (`60.0s` at `24 FPS`)** — e.g. up to four chained `15s` clips (`362 + 3×340 = 1,382f`), six chained `10s` clips (`243 + 5×238 = 1,433f`), or twelve chained `5s` clips (`124 + 11×119 = 1,433f`). When enabling Chain would exceed `1,440` frames for the active chain run, the UI disables the Chain toggle with a clear 60-second limit note (the operator simply leaves Chain OFF to start a fresh cut for longer episodes), and raw API / manifest validation fails fast with HTTP `400` (`CHAIN_RUN_DURATION_EXCEEDED`).
   - **Reset After Add:** After **Compile & Add Clip** succeeds, the composer's Chain toggle resets back to **OFF** for the next clip (preventing accidental unintended chaining).
2. **Minimal Reorder & Delete Cleanup (Zero Overengineering):**
   - If a chained clip is moved up into position #1 (via Move Up) or becomes position #1 after Clip #1 is deleted, its `chain_from_previous` flag automatically flips to **`false`** cleanly.
   - If reordering clips or changing a clip's duration preset would push an existing chain run past `1,440` frames, the UI cleanly resets `chain_from_previous` to `false` on the clip that crosses the 60-second boundary (or blocks the toggle), and manifest validation always enforces `<= 1,440` frames per chain run (`CHAIN_RUN_DURATION_EXCEEDED`).
   - Do **NOT** add nagging stale-chain banners, warning badges, or automatic downstream re-roll popups when an operator edits or re-rolls an earlier clip.
3. **Cross-Clip Continuity Compilation:**
   - When compiling Clip `i` (`i >= 2`) with `chain_from_previous = true`, the compile request includes the immediately preceding clip (`Clip i-1`)'s compiled `detailed_description`, `overall_soundscape`, visual references summary, and duration.
   - The compiler LLM authors Clip `i`'s 6-section `Ref2VA` prompt with:
     - `[video continuation ...]` in `summary:`
     - Seamless opening continuity in `[Shot 1]` picking up directly from Clip `i-1`'s ending character position, motion direction, lighting, and ambience (e.g., walking out of Scene X's doorway and stepping into Scene Y's interior)
     - Full Master Reference fidelity for Clip `i`'s attached `<Subject N>` references (preventing identity/wardrobe drift across multi-clip chains)
     - Aligned anchor phrasing if Clip `i` also pins a `Middle Frame` or `End Frame` (e.g., bridging smoothly from Clip `i-1`'s tail into Scene Y's `End Frame`).
   - In **Verbatim mode**, when `chain_from_previous = true`, the thin structural wrapper still emits `[video continuation ...]` in `summary:` and preserves the operator's exact text cleanly without calling the LLM (`<= 200 ms`).
4. **100% Native Single-Graph Chain Execution on Colab (Zero Custom Latent Save/Load or Flush Workarounds):**
   - All three episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) install `ttulttul/ComfyUI-Minimax-H3-Continuation` (zero external dependencies) alongside ComfyUI and verify all required continuation + guide + context-window nodes at ComfyUI startup before rendering.
   - Consecutive clips in the episode manifest are partitioned deterministically into ordered **render segments**:
     - An **unchained segment** is a single clip `[C_i]` (checkpointed to GCS as `clip_<NN>.mp4`, identical to existing behavior).
     - A **chained segment** is a maximal consecutive chain run `[C_start → ... → C_end]` where `C_start` has `chain_from_previous = false`, every subsequent clip `C_start+1 .. C_end` has `chain_from_previous = true`, and the cumulative visible span is strictly `<= 1,440` frames (`<= 60.0s`).
   - Each **chained segment** executes as **one continuous native ComfyUI workflow graph** matching `ComfyUI-Minimax-H3-Continuation`'s official validated topology (zero intermediate latent file export/re-import, zero custom splitting):
     - **First clip (`C_start`):** Samples `num_frames` (`124` / `243` / `362`) via `MiniMaxH3ReferenceToVideo` + optional `MiniMaxH3AddGuide` nodes (`Start Frame` at `frame_idx = 0`, `Middle Frame` at `frame_idx = round(middle_frame_sec * 24)`, `End Frame` at `frame_idx = -1`) → `SamplerCustomAdvanced`, producing the initial cumulative AV latent in memory.
     - **Each chained follow-up clip (`C_i`, `C_start < C_i <= C_end`):**
       - Feeds the preceding cumulative AV latent directly into `MiniMaxH3GuidedContinuationWindow` with **`overlap_frames = 22`** and `extension_frames` from §2.1 (`119` for `5s`, `238` for `10s`, `340` for `15s` → `window_length` strictly `141` / `260` / `362 <= 362`).
       - Builds `MiniMaxH3ReferenceToVideo` positive conditioning carrying **all of Clip `C_i`'s Master References + voice refs + pinned Middle/End `<Picture N>`** at `length = window_length` (ignoring its empty latent output and using the continuation window's fresh latent).
       - Wires any pinned `Middle Frame` at **`frame_idx = 22 + round(middle_frame_sec * 24)`** (strictly `>= 22` and `< window_length - 1`) and any pinned `End Frame` at **`frame_idx = -1`** via `MiniMaxH3AddGuide`, passing **`MiniMaxH3GuidedContinuationWindow`'s fresh target latent** (NOT `MiniMaxH3ReferenceToVideo`'s empty latent) into `MiniMaxH3AddGuide`'s `latent` input so guide bounds match the exact global 40 Hz audio timeline.
       - Routes that positive conditioning through **`MiniMaxH3LatentTailGuide`** on the active conditioning edge into `BasicGuider` (never bypassed or disconnected), passing the preceding cumulative AV latent and `overlap_video_tokens` / `overlap_audio_tokens`.
       - Samples the bounded window, then appends ONLY the newly generated suffix via **`MiniMaxH3AppendContinuation`** (discarding the 22-frame hidden overlap cleanly with exact global 40 Hz audio boundary math — zero audio/video rounding drift).
     - **Single Native Decode & Write-Ahead Segment Checkpoint:** Once `C_end` is appended, ComfyUI's built-in `VAEDecode` + `VAEDecodeAudio` → `CreateVideo` → `SaveVideo` (resolved via the graph's dynamic terminal output node ID rather than a hardcoded node ID) decodes the complete cumulative AV latent (`<= 1,440` frames) once into a single seamless segment MP4 (`chain_<SS>_to_<EE>.mp4`, zero internal cuts or audio clicks) and uploads it immediately to `{GCS Single Source of Truth}` as a durable write-ahead checkpoint.
   - **Simple Segment-Level Crash-Resume & FFmpeg Assembly:**
     - On Colab restart, every already-checkpointed segment MP4 (`clip_<NN>.mp4` for unchained clips, `chain_<SS>_to_<EE>.mp4` for completed chain runs) present in GCS and passing `ffprobe` validation is skipped automatically. If Colab disconnects mid-way through an unfinished chain run, that unfinished chain run restarts cleanly from `C_start` (never silently degrading a chained clip into an unchained cut). No custom mid-chain partial re-roll logic is added; re-rendering a chained run re-runs the whole episode/chain cleanly.
     - FFmpeg episode assembly (`stitch_episode_with_music_bed`) operates on the ordered list of rendered **segment MP4s** (rather than assuming 1 MP4 per clip index), applying FFmpeg concatenation and `0.15s` audio crossfading strictly across **unchained segment boundaries** (zero cuts/crossfades inside any chained run), mixing any external music bed with sidechain ducking, applying the optional CRT watermark, and generating full `{Web Delivery Packaging}` (`web_<id>.mp4`, non-black `poster_<id>.jpg`, `video_meta.json`, atomic `feeds/catalog.json` update).

### 3.3 Feature C — 15-Second Native Clips (`5s` / `10s` / `15s`) Across Studio & Public `+ Create`
1. **Local `{Custom Clip Builder}` & Draft Clip Cards:**
   - Frame/duration dropdown replaces the legacy 5-option `<= 5s` ladder with three crisp presets:
     - `5s (124f)` *(default)*
     - `10s (243f)`
     - `15s (362f)`
   - Timeline arc bar, clip timecodes (`0.00s → 15.08s`, etc.), and runtime estimate banner reflect exact durations (using net visible duration for chained clips and quadratic-aware Colab time estimates for `10s` / `15s`).
   - Draft clip cards allow changing a clip's preset (`5s` / `10s` / `15s`), toggling `Chain from previous clip` (on Clips `2..24`), and editing image roles before publishing or re-rolling.
2. **`{Public TikTok-Style Website}` (`+ Create` Custom Scene Mode):**
   - Adds a compact **`5s / 10s / 15s`** duration pill selector (default **`5s`**, hard-capped at `15s` / `362f`; single native clip only — zero multi-clip UI).
   - Adds the per-image **Role** selector (`Reference`, `Start Frame`, `Middle Frame` + timestamp input, `End Frame`) on attached visual reference chips in the Create Deck (respecting all cardinality rules in §3.1 and `<= 9` visual / `<= 12` combined caps).
   - SSH Server Mac Web API (`POST /api/submissions/scene`) validates `num_frames` in `{124, 243, 362}` (default `124`), validates per-image roles & `middle_frame_sec`, forwards them to the personal Gemini API prompt compiler (which generates the official 6-section `Ref2VA` prompt with duration-matched pacing, timed cuts if warranted, and `[keyframe completion]` `<Picture N>` anchors), writes the validated 1-clip `episode.json` to `platodoomsocial/<YYYY-MM-DD>/<episode_id>/`, and enqueues it on `{GCS Single Source of Truth}` under FS-035's **`platodoomsocial/queue/`** namespace for on-demand Colab rendering via `{FIFO Batch Notebook}` (which drains both `platodoomsocial/queue/` and studio `queue/episodes/`).

### 3.4 Official Colab GPU Precision Tiering & Built-In Context Windows Matrix
All three episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) MUST adopt this exact official Comfy-Org VRAM sizing matrix — fixing the existing root-cause bug where `vram_gb >= 38.0` loads a `40.2 GB` `bf16` checkpoint onto a `40 GB` A100:

| Detected GPU VRAM (`vram_gb`) | Typical Colab Tier | Official `Comfy-Org/MiniMax-H3` Ref2VA Diffusion Checkpoint | Video VAE | `5s` Clips (`<= 141f` window) | `10s` & `15s` Clips (`> 141f` window, up to `362f`) |
|---|---|---|---|---|---|
| **`< 21.0 GiB`** | T4 (16 GB) / unsupported | **HARD FAIL FAST** (abort immediately with clear GPU requirement error) | — | Blocked | Blocked |
| **`21.0 – 34.9 GiB`** | **L4 (24 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors` (~16 GB; `pruned_fp8_scaled` fallback if CUDA/PyTorch lacks INT8/W6A8 kernel) | `vae/minimax_h3_video_vae_int8_convrot.safetensors` *(or `fp16` fallback)* | Context Windows **OFF** | **`MiniMaxH3ContextWindows` ON** (`context_length = 124`, `context_overlap = 39`, `fuse_method = "pyramid"`, `freenoise = True`) |
| **`35.0 – 69.9 GiB`** | **A100 (40 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors` (~21 GB; `pruned_fp8_scaled` fallback if CUDA/PyTorch lacks INT8 convrot kernel) | `vae/minimax_h3_video_vae_int8_convrot.safetensors` *(or `fp16` fallback)* | Context Windows **OFF** | **`MiniMaxH3ContextWindows` ON** (`context_length = 124`, `context_overlap = 39`, `fuse_method = "pyramid"`, `freenoise = True`) |
| **`>= 70.0 GiB`** | **A100 (80 GB) / H100 (80 GB)** | `diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors` (~40 GB) | `vae/minimax_h3_video_vae_fp16.safetensors` | Context Windows **OFF** | Context Windows **OFF** (full native global attention across all `243f–362f`) |

**Additional Official Compatibility Rules:**
- **Deterministic Kernel Probe & LoRA Compatibility:** Verified against `docs.comfy.org/tutorials/video/minimax/minimax-h3` — Realism People LoRA (`fal/MiniMax-H3-Realism-People-LoRA`) and LightX2V Ref2V 8-Step Turbo LoRA target attention projections and work across pruned builds. All three episode notebooks MUST run an expanded deterministic `comfy-kitchen` + `comfy.quant_ops` + CUDA compute-capability (`sm >= 8.0`) startup probe (extending `MiniMax_H3_Character_Swap.ipynb` Cell 2's INT8 check to probe **both `int8_convrot` AND `w6a8` quantized kernel support independently**) before downloading weights — deterministically selecting `pruned_fp8_scaled` (and `video_vae_fp16`) whenever the target quantized format is unsupported by the active Colab PyTorch/CUDA build, and logging exact probe and selection telemetry.
- **No Unsolicited Context Windows on `<= 141f` Clips:** When a `5s` clip (unchained `124f` or chained `141f` window) runs, `MiniMaxH3ContextWindows` MUST remain **OFF** so 5s renders experience zero regression in latency or quality.
- **No Silent Resolution Downgrades:** Production profiles retain `768×1344` / `1344×768`; 8-Step Turbo retains `544×960` / `960×544` (matching FS-028).

---

## 4. Data & Interface Contract Changes (External Schemas Only)

### 4.1 Per-Reference Visual Entry (`clip.references[i]`)
Extend each visual reference entry in `episode.json`, `POST /api/channels/<cid>/clips/compile`, `POST /api/channels/<cid>/reroll-clip`, and `POST /api/submissions/scene` with two optional backward-compatible fields:
- **`frame_role`** *(string, optional, default `"reference"`)*: Enum `{"reference", "start_frame", "middle_frame", "end_frame"}`. Missing or null defaults to `"reference"`.
- **`keyframe_time_sec`** *(number | null, optional, default `null`)*: Required (or auto-defaulted to clip midpoint) ONLY when `frame_role == "middle_frame"`; MUST be `null` / omitted for all other roles. Bounded strictly to `[0.5, visible_duration_sec - 0.5]`, where `visible_duration_sec` is derived from `continuation.extension_frames / 24.0` when `chain_from_previous == true` (e.g., `14.17s` for chained `15s`) and `num_frames / 24.0` when unchained.

### 4.2 Per-Clip Entry (`episode.json -> clips[i]`)
Extend each clip entry with optional backward-compatible chaining fields:
- **`num_frames`** *(integer)*: Canonical presets `{124, 243, 362}` for `{Custom Clip Builder}` & Public `+ Create` (legacy `{56, 73, 90, 107}` preserved for Seed Bank Montage & existing manifests). Hard ceiling `<= 362`; any request or manifest supplying `> 362` (or an invalid non-preset value on strict API endpoints) MUST fail fast with HTTP `400` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` / `INVALID_NUM_FRAMES`) rather than being silently snapped/clamped.
- **`duration_sec`** *(number)*: Effective visible clip duration (`5.0` / `10.12` / `15.08` unchained, or `4.96` / `9.92` / `14.17` chained — exact `visible_frames / 24.0` rounded to 2 decimals, with legacy `5.0` preserved for unchained `124f`). Manifest validation MUST compare `duration_sec` against the clip's effective visible duration (`continuation.extension_frames / 24.0` when chained, so chained `15s` validates cleanly at `14.17s` rather than failing against unchained `15.08s`).
- **`chain_from_previous`** *(boolean, optional, default `false`)*: `true` only permitted for `clip_index >= 2` in `custom_clip_builder` mode; unconditionally `false` on Clip #1 and on public single-clip submissions.
- **`continuation`** *(object | null, derived deterministically when `chain_from_previous == true`)*:
  - `overlap_frames`: `22`
  - `extension_frames`: `119` (`5s`) | `238` (`10s`) | `340` (`15s`)
  - `window_frames`: `141` (`5s`) | `260` (`10s`) | `362` (`15s`) — strictly `<= 362`.

### 4.3 GCS Segment Checkpoints (`{GCS Single Source of Truth}`)
Each completed render segment uploads a single durable write-ahead MP4 checkpoint under the episode's GCS prefix (`channels/<cid>/episodes/<ep_id>/` or `platodoomsocial/<date>/<ep_id>/`), with **zero** raw AV latent `.safetensors` sidecar files:
- **Unchained clip `c_idx`:** `clip_<NN>.mp4` (unchanged from existing behavior).
- **Chained run spanning `c_start..c_end` (`<= 1,440` cumulative visible frames):** `chain_<SS>_to_<EE>.mp4` (e.g., `chain_01_to_02.mp4`), decoded natively in one pass by ComfyUI at the end of the chained graph.

---

## 5. Operational & Performance Budgets

### 5.1 Local Studio & Web API Latency Budgets
- **Local Verbatim Compile (unchained or chained, any duration):** `<= 200 ms` per clip (zero LLM calls, zero network roundtrips).
- **Single-Clip LLM Compile (`agy-local` / warm `qwen3.8-27b` / personal Gemini API):** Strictly `1` LLM call per clip compile (`<= 95s` hard timeout local; `<= 45s` hard timeout on Server Mac Gemini compiler for `+ Create`). Zero multi-hop critic loops.
- **Manifest & Prompt Structural Validation (including cut-timestamp bounds, slot bijection, `<= 1,440f` chain-run ceiling, and chain/keyframe conflict checks):** `<= 20 ms` for a 24-clip episode.
- **Public `+ Create` Queue Protection:** Single native clip (`<= 362f` / `15.08s`) maximum per public submission; no multi-clip chains permitted on the public endpoint.

### 5.2 Colab GPU VRAM, Host RAM & Runtime Budgets
- **DiT Sequence Length & Attention Scaling (Empirically Modeled for `768×1344` Production / `544×960` Turbo):**
  - `124f` (`5s`): `37,296` target video tokens (`768×1344`) / `18,870` (`544×960`) → baseline `1.00×`.
  - `243f` (`10s`): `72,576` target video tokens (`768×1344`) / `36,720` (`544×960`) → `3.47×` full-attention compute.
  - `362f` (`15s`): `107,856` target video tokens (`768×1344`) / `54,570` (`544×960`) → `7.43×` full-attention compute.
  - On `< 70 GiB` GPUs (L4 24 GB / A100 40 GB), enabling `MiniMaxH3ContextWindows` (`context_length = 124`, `context_overlap = 39`) bounds peak attention memory per step to the `124f` window (`~1.0×` VRAM footprint) regardless of `10s` or `15s` duration.
- **Host-RAM Bounded Native Chain Decoding Budget (Empirically Verified 3-Channel Float32 RGB):**
  - ComfyUI's `MiniMaxH3VideoVAE` streams 17-frame temporal chunks out of VRAM (`handles_tiling = True`) into a single CPU `float32` RGB output buffer, and `SaveVideo` encodes frame-by-frame without duplicating the full tensor.
  - Exact 3-channel `float32` RGB host-RAM footprint (`W × H × 3 × 4` bytes):
    - **Production `768×1344` / `1344×768`:** `12.39 MB/frame` (`11.81 MiB/frame`) → **`17.84 GB` (`16.61 GiB`)** at the `1,440`-frame (`60.0s`) continuous chain cap (`8.31 GiB` at `720f` / `30.0s`).
    - **8-Step Turbo `544×960` / `960×544`:** `6.27 MB/frame` (`5.98 MiB/frame`) → **`9.03 GB` (`8.41 GiB`)** at `1,440` frames (`60.0s`).
  - **Runtime Host-RAM Pre-Flight Gate:**
    - On `>= 64 GiB` host-RAM machines (Colab A100 40 GB `83.5 GiB` / A100-H100 80 GB `167 GiB`), full `<= 1,440f` (`60.0s`) chains decode natively in one pass at `768p` with comfortable headroom alongside CPU-offloaded weights (`~37–45 GiB`).
    - On `< 64 GiB` host-RAM machines (e.g., standard Colab L4 `53 GiB`), `544×960` Turbo chains decode up to `60.0s` (`~8.41 GiB`), whereas **full-resolution `768p` continuous chains exceeding `720` cumulative visible frames (`30.0s`)** MUST fail fast at pre-flight startup (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`) advising either an A100 / High-RAM Colab runtime or splitting into `<= 30s` chain runs — preventing multi-hour runs from being OOM-killed at final decode.
- **Batch Lease Heartbeat, Poll Resilience & Watchdog Continuity (`{FIFO Batch Notebook}` & `{Direct Studio Notebook}`):**
  - Because a single `15s` 30-step hero clip (`~30–45m`) or a `60s` (`4×15s`) chained run (`~2–3h`) on Colab executes inside one ComfyUI `/prompt` invocation, the `{FIFO Batch Notebook}` background lease heartbeat thread (`BatchLeaseHeartbeat`, 60s interval / 900s TTL) MUST continue renewing the GCS queue lease continuously while polling ComfyUI, MUST NOT impose a premature short per-clip poll timeout, and all episode notebooks MUST apply bounded retry (e.g., up to 5 consecutive transient localhost HTTP/socket errors with short backoff) on `/history/{prompt_id}` polling so a brief transient socket hiccup never aborts an active multi-hour render.
  - Local Studio runtime advisory banner MUST reflect duration-weighted estimates (scaling nonlinearly for `10s` and `15s` clips rather than flat `clips × 11m`).

---

## 6. Edge Cases, Failure Modes & Deterministic Recovery Requirements

| # | Edge Case / Failure Mode | Required Deterministic Behavior (`{correctness}` / Fail-Fast) |
|---|---|---|
| 1 | Raw API / manifest supplies `num_frames > 362` (e.g., `379`, `480`) | **Hard reject** with HTTP `400` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) citing MiniMax-H3's `362f` (`15.08s`) trained maximum. Never silently snap/clamp `> 362` down to `362` or pass `> 362` to ComfyUI. |
| 2 | Chained `15s` clip attempts `22 + 357 = 379f` | **Prevented by canonical table (§2.1):** Chained `15s` resolves strictly to `overlap = 22f`, `extension = 340f`, `window = 362f` (`15.08s`). Any raw manifest with `overlap + extension > 362` fails fast (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`). |
| 3 | Continuous chain run exceeds `1,440` cumulative visible frames (`> 60.0s`, e.g., a 5th chained `15s` clip = `1,722f`) | UI disables the Chain toggle (with clear 60-second limit note) or resets `chain_from_previous` to `false` on the overflowing clip after a reorder/duration edit. Raw API / manifest validation **hard rejects** with HTTP `400` (`CHAIN_RUN_DURATION_EXCEEDED`). |
| 4 | Clip #1 sets `chain_from_previous: true` | UI disables/hides chaining on Clip #1; moving a chained clip to Clip #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`. Raw API submission fails fast with HTTP `400` (`INVALID_CHAIN_ON_FIRST_CLIP`). |
| 5 | Clip has BOTH `chain_from_previous: true` AND an image with `frame_role: "start_frame"` | UI disables `Start Frame` option when Chain is ON (and resets any existing `Start Frame` on that clip back to `Reference` if Chain is toggled ON). Raw API / manifest fails fast with HTTP `400` (`CHAIN_START_FRAME_CONFLICT`). |
| 6 | Clip assigns `> 1` `Start Frame`, `> 1` `Middle Frame`, or `> 1` `End Frame` | UI atomically swaps the prior holder of that role back to `Reference`. Raw API / manifest fails fast with HTTP `400` (`DUPLICATE_KEYFRAME_ROLE`). |
| 7 | `Middle Frame` timestamp outside `[0.5s, visible_duration_sec - 0.5s]` (or colliding with the 22-frame hidden overlap on a chained clip) | UI clamps input within `[0.5, visible_duration_sec - 0.5]`. Raw API / manifest fails fast with HTTP `400` (`INVALID_KEYFRAME_TIMESTAMP`). On chained clips, Colab offsets `frame_idx` by `+22` so the guide always lands inside `[22 + 12, window_length - 12]` and never inside `[0, 22)`. |
| 8 | `Style` reference (`kind = "style"`) assigned `start_frame` / `middle_frame` / `end_frame` | UI restricts style chips to `Reference` only. Raw API / manifest fails fast with HTTP `400` (`INVALID_STYLE_FRAME_ROLE`). |
| 9 | Compiled 6-section prompt contains `[Shot N] At MM:SS.mmm` with timestamp `>= visible_duration_sec`, non-increasing timestamps, or `[Shot 1]` with a timestamp | Prompt validator fails fast with `INVALID_SHOT_TIMECODE` (HTTP `400` / compile retry/rejection). Never allows an out-of-bounds shot cut to reach Colab. |
| 10 | Pinned `Start` / `Middle` / `End` image has mismatched aspect ratio (e.g., `1:1` or `16:9` photo on `9:16` clip) | Automatically center-cropped cleanly to match target canvas (`768×1344` / `1344×768` / draft equivalents) with zero stretching. |
| 11 | Colab disconnects mid-episode during an episode containing chained segments | On restart, every completed segment checkpoint MP4 in GCS (`clip_<NN>.mp4` for unchained clips, `chain_<SS>_to_<EE>.mp4` for completed chain runs) that passes `ffprobe` validation is skipped automatically. Any unfinished chain run restarts cleanly from its first clip (`C_start`) — NEVER silently degrading a chained clip into an unchained hard cut. |
| 12 | `ComfyUI-Minimax-H3-Continuation` or `MiniMaxH3AddGuide` / `MiniMaxH3ContextWindows` node fails to register at ComfyUI startup | Notebook Cell 4 startup probe fails fast immediately with an actionable error listing the missing node ID(s) before downloading/rendering clips. |
| 13 | Colab GPU has `< 21.0 GiB` VRAM, OR CUDA runtime lacks `int8_convrot` or `w6a8` kernel support | `< 21.0 GiB` fails fast immediately at Cell 1. On `21.0–69.9 GiB`, the deterministic startup probe verifies `int8_convrot` and `w6a8` kernel support independently (`comfy-kitchen` + `comfy.quant_ops` + `sm >= 8.0`) and deterministically falls back to `pruned_fp8_scaled` + `video_vae_fp16` when the target quantized format is unsupported, printing explicit telemetry. |
| 14 | Public `+ Create` submission attempts multi-clip array or `chain_from_previous: true` | SSH Server Mac Web API fails fast with HTTP `400` (`PUBLIC_CHAINING_NOT_SUPPORTED`), keeping public submissions strictly single-clip `<= 15s`. |
| 15 | Existing Seed Bank Montage episodes or pre-FS-036 `episode.json` manifests (with `56/73/90/107/124` frames, no `frame_role`, no `chain_from_previous`) | All default seamlessly (`frame_role = "reference"`, `chain_from_previous = false`) with 100% backward compatibility and zero visual or behavioral change to Seed Bank Montage. |
| 16 | Pinned keyframe precedes or interleaves with normal references (e.g., Slot 1 = `Start Frame` `<Picture 1>`, Slot 2 = Character `Reference` `<Picture 2>`, Slot 3 = `End Frame` `<Picture 3>`) | Compilers and validators strictly follow official MiniMax-H3 independent numbering (§2.2 Template A): `<Picture 1>` and `<Picture 3>` stand alone as keyframe anchors, while Slot 2 is `<Subject 1>` citing `<Picture 2>` (never falsely rejected for lacking `<Subject 1>` on `<Picture 1>`). |
| 17 | Full-resolution `768p` continuous chain `> 720f` (`> 30.0s`) scheduled on a `< 64 GiB` host-RAM machine (e.g., standard Colab L4 `53 GiB`) | Pre-flight startup gate fails fast (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`) before rendering begins, directing the operator to an A100 / High-RAM runtime (`>= 64 GiB`) or `<= 30s` L4 chain runs instead of OOM-killing at final VAE decode. |

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared complete until **all** of the following live, end-to-end verifiable `{correct required outputs}` pass with zero `{errors}`:

1. **Trained-Ceiling, Chain-Cap & Frame-Grid Contract Verification:**
   - Local `{Custom Clip Builder}` and `{Public TikTok-Style Website}` `+ Create` present exactly three clip-length presets: **`5s` (`124f`)**, **`10s` (`243f`)**, and **`15s` (`362f`)**.
   - Submitting `num_frames = 379` (or any value `> 362`) to local compile, manifest validation, or `POST /api/submissions/scene` returns HTTP `400` with error code `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
   - A chained `15s` clip deterministically resolves `continuation = {overlap_frames: 22, extension_frames: 340, window_frames: 362}` (`<= 362f`), while chained `5s` resolves `{22, 119, 141}` and chained `10s` resolves `{22, 238, 260}`.
   - A continuous chain run totaling `<= 1,440` visible frames (e.g., four chained `15s` clips = `1,382f`) validates cleanly, while a 5th chained `15s` clip (`1,722f > 1,440f`) returns HTTP `400` with error code `CHAIN_RUN_DURATION_EXCEEDED`.

2. **Official MiniMax-H3 Prompt Syntax Verification (All 4 Compilers: `agy-local`, `qwen3.8-27b`, `gemini`, Verbatim):**
   - Compiling a `15s` (`362f`) clip with a multi-beat situation produces a valid 6-section `Ref2VA` prompt whose `[Shot N] At MM:SS.mmm` timestamps are strictly increasing and strictly `< 15.08s`, and fails validation (`INVALID_SHOT_TIMECODE`) if an out-of-bounds timestamp (e.g., `At 00:16.000`) is injected.
   - Compiling a clip with **interleaved** roles — e.g., Slot 1 = `Start Frame` (`<Picture 1>`), Slot 2 = Character `Reference` (`<Picture 2>`), Slot 3 = `End Frame` (`<Picture 3>`) — strictly matches the official MiniMax-H3 template (§2.2 Template A):
     - `subject_definitions:` contains standalone `<Picture 1>` (first frame), `<Subject 1>` citing `<Picture 2>`, and standalone `<Picture 3>` (last frame) with zero artificial `<Subject>` wrappers on pinned frames.
     - `summary:` is prefixed with `[reference generation + keyframe completion]`.
     - `retention_analysis:` has valid visual markers for `<Picture 1>`, `<Subject 1>`, and `<Picture 3>` and zero `(Sx)` speaker IDs.
     - `detailed_description:` cites `the shot begins from <Picture 1>` and `the shot ends on <Picture 3>`.
   - Compiling Clip #2 with `chain_from_previous: true` (including a chained `15s` clip validating cleanly at its `14.17s` visible duration) matches §2.2 Template B with `[video continuation ...]` in `summary:` and continuity prose in `[Shot 1]` aligned with Clip #1's ending state.

3. **UI & API State-Transition Verification:**
   - Local `platodoom films` `{Custom Clip Builder}`:
     - Clip #1 hides/disables `Chain from previous clip`; Clip #2 defaults it to **OFF**.
     - Toggling `Chain ON` on Clip #2 disables `Start Frame` (resetting any prior `Start Frame` to `Reference`) while keeping `Reference`, `Middle Frame`, and `End Frame` selectable.
     - Moving chained Clip #2 up to position #1 (or deleting Clip #1) automatically resets its `chain_from_previous` to `false`; attempting to chain past `1,440` cumulative frames (`60s`) disables the toggle cleanly with a 60s limit note.
     - Selecting `Middle Frame` defaults the timestamp to `2.5s` (`5s`), `5.0s` (`10s`), or `7.5s` (`15s`) and accepts nudges within `[0.5s, visible_duration_sec - 0.5s]`.
     - `Seed Bank Montage` tab renders and compiles identically to pre-FS-036 behavior (zero regressions).
   - Public `{Public TikTok-Style Website}` `+ Create` + SSH Server Mac Web API:
     - Shows `5s / 10s / 15s` selector and per-image Role selector (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`) with zero chaining controls.
     - Validating and submitting a `15s` scene with a pinned `End Frame` creates a valid `episode.json` in `gs://<bucket>/platodoomsocial/<date>/<episode_id>/` and enqueues a valid FIFO batch job under `platodoomsocial/queue/` (preserving FS-035 routing).
     - Rejecting `chain_from_previous: true` on `POST /api/submissions/scene` returns HTTP `400` (`PUBLIC_CHAINING_NOT_SUPPORTED`).

4. **Live Colab End-to-End Runtime Verification (Across `{Direct Studio Notebook}` & `{FIFO Batch Notebook}`):**
   - **Startup Verification:** All three episode notebooks clone/install `ComfyUI` + `ComfyUI-Minimax-H3-Continuation` and verify HTTP 200 `/object_info/<node>` for `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, and `MiniMaxH3AppendContinuation`.
   - **GPU Sizing, Kernel Probe & Host-RAM Gate Telemetry:** Startup logs confirm independent `int8_convrot` and `w6a8` kernel probe results, exact precision selection, Context Windows policy (`>= 70 GiB` → `pruned_bf16` + Windows OFF; `35–69.9 GiB` → 21 GB `int8_convrot`/`fp8_scaled` + Windows ON for `> 141f`; `21–34.9 GiB` → 16 GB `pruned_w6a8`/`fp8_scaled` + Windows ON for `> 141f`), and the `< 64 GiB` host-RAM pre-flight guard for `> 720f` `768p` chains.
   - **Live 15s Render Proof:** A `15s` (`362f`) clip renders cleanly without OOM and passes `ffprobe` validation showing `~15.08s` (`362` frames @ `24 fps`) with synchronized stereo audio (`32/48 kHz`).
   - **Live Native Chained + Bridged Render Proof (Scene X → Scene Y + Unchained Cut):**
     - Clips #1–#2 form a single chained run (`Clip #1`: `5s` / `124f`, Character `Reference` + Scene X `Start Frame` or `Reference`; `Clip #2`: `5s` chained, `chain_from_previous = true`, `overlap = 22f`, `extension = 119f`, `window = 141f`, Character `Reference` + Scene Y `End Frame` via `MiniMaxH3AddGuide` at `frame_idx = -1`) executed in **one native ComfyUI graph** with `MiniMaxH3LatentTailGuide` on the active conditioning edge and decoded once into `chain_01_to_02.mp4` (`124 + 119 = 243` frames ≈ `10.12s`, zero duplicated 22-frame overlap, zero internal FFmpeg cuts/crossfades).
     - An optional unchained Clip #3 (`clip_03.mp4`) stitches cleanly after `chain_01_to_02.mp4` via segment-aware `stitch_episode_with_music_bed`, producing the final archival master MP4, non-black poster, faststart web MP4, and atomic `feeds/catalog.json` entry.
   - **Live Segment Crash-Resume Proof:** Simulating a restart after `chain_01_to_02.mp4` is uploaded to GCS verifies that Colab skips the already-completed chained segment (`chain_01_to_02.mp4`) and renders only remaining uncompleted segments (e.g., `clip_03.mp4`) cleanly, while an interrupted run without a completed `chain_01_to_02.mp4` restarts that chain cleanly from Clip #1.


## Discovery Artifact: `codebase-map.md`
# FS-036 Codebase & Runtime Dataflow Map

**Run ID:** `20261225T163817-303-1u5g`  
**Target Spec:** `functional_specification_036.md` (15-Second Native MiniMax-H3 Clips `[5s/10s/15s]`, Per-Image Keyframe Bridging `[Reference / Start / Middle / End]`, & Seamless Native Latent-Tail Clip Chaining `[<= 60s / <= 1,440f]`)  
**Domain Glossary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a dual-surface Python + static-Web video production studio backed by Google Cloud Storage (`{GCS Single Source of Truth}`) and executed on Google Colab GPUs via ComfyUI notebooks.

### Active Entry Points Relevant to FS-036

| Surface | Entry Point(s) | Responsibility |
|---|---|---|
| **Domain Core & Manifest Validation** | `platodoom/channels.py`, `platodoom/visual_styles.py` | Frame-grid constants, Ref2VA 6-section prompt assembler (`format_ref2va_prompt`) & technical validator (`validate_ref2va_prompt`), episode manifest validator (`validate_episode_manifest`), visual retention/style resolvers, and `ChannelGCSStore`. |
| **Prompt Compilers (4 Paths)** | `platodoom/episode_compiler.py` (`agy-local`, warm `qwen3.8-27b`, Verbatim wrapper) and `platodoom/gemini_compiler.py` (personal Gemini API) | Single-clip Custom Clip Builder compiler (`compile_single_custom_clip`), episode compiler (`compile_episode_prompts`), single-clip re-roll (`reroll_single_clip`), Verbatim fast wrapper (`compile_verbatim_episode` + verbatim branches), and website Gemini compiler (`compile_website_custom_scene_submission`). |
| **Local `platodoom films` Studio** | `platodoom/films.py` (embedded HTTP server + SPA HTML/CSS/JS), `platodoom/films_colab.py` (notebook staging & profile alignment) | Local `{Custom Clip Builder}` UI, `Seed Bank Montage` UI (MUST remain untouched), Draft Clip Cards, `/api/channels/<cid>/clips/compile`, `/api/channels/<cid>/reroll-clip`, `/api/channels/<cid>/episodes/publish`, and Colab notebook `@param` stamping. |
| **`{Public TikTok-Style Website}` + SSH Server Mac API** | `web/index.html`, `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css`, `platodoom/web_api.py` (`server/app.py`, `scripts/web_api_server.py`) | Public `+ Create` mobile deck (Custom Scene single native clip + Character Swap), CORS/multipart HTTP API (`GET /api/web/library`, `POST /api/web/submit/scene`, plus alias `POST /api/submissions/scene`), FS-035 `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` & `platodoomsocial/queue/` routing, and on-demand batch orchestrator trigger (`platodoom/batch_orchestrator.py`, `platodoom/batch_queue.py`). |
| **Colab GPU Renderers (3 Episode Notebooks + 1 Read-Only Reference)** | `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}` 30-step Realism / Base), `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` 8-step Turbo), `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`), and read-only reference `notebooks/MiniMax_H3_Character_Swap.ipynb` | ComfyUI setup & kernel probing, precision checkpoint downloads, `/object_info/` startup verification, workflow graph construction, ComfyUI execution & polling, per-segment GCS checkpointing, FFmpeg stitching + CRT watermark (`stitch_episode_with_music_bed`), and `{Web Delivery Packaging}` (`package_and_publish_web_delivery`). |

### Explicitly Preserved / Untouched Subsystems
- **Seed Bank Montage:** `kcMontageComposerWrap` / `compile_episode_prompts` multi-scenario montage workflow and legacy frame counts `(56, 73, 90, 107, 124)` remain untouched and backward-compatible.
- **Character Swap:** `platodoom/character_swap.py`, Character Swap channel routes (`/swap/*`, `/api/web/submit/swap`), `notebooks/MiniMax_H3_Character_Swap.ipynb` (read-only reference only), and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` remain untouched.
- **Out-of-Scope Modules Skipped:** `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`.

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Local `{Custom Clip Builder}` Flow (`platodoom films`)
1. **Compose Clip in Browser (`platodoom/films.py` HTML L6270-6335, JS L9013-9025, L9498-10035):**
   - Operator selects `1–9` visual refs (`cc.visualRefs`) and `0–3` voice refs (`cc.voiceRefs`, combined `<= 12`, voice total `<= 15.0s`), picks frames (`#ccFramesSelect`), camera style, Verbatim toggle, Dialogue toggle, and writes `situation`.
   - Clicking `Compile & Add Clip` sends `POST /api/channels/<cid>/clips/compile` (`compileAndAddCustomClip`, L9880-10035).
2. **Single-Clip Compile (`platodoom/films.py` L18607-18657 -> `platodoom/episode_compiler.py:compile_single_custom_clip` L3848-4246):**
   - Validates reference caps (`validate_clip_reference_caps`), binds visual refs in selection order (`_normalize_single_clip_visual_references`) and voices (`normalize_voice_references`), resolves visual style (`resolve_visual_style`) and render profile (`resolve_effective_render_profile_for_style`), conditions `aesthetics.md` for style and dialogue.
   - Routes to:
     - **Verbatim** (`verbatim=True`, `<= 10 ms`, 0 LLM calls) -> `_build_clip_ref2va_prompt(..., verbatim=True)`
     - **Headless `agy-local`** (`_invoke_headless_agy` with `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` + `SINGLE_CLIP_COMPILE_JSON_SCHEMA`)
     - **Warm `qwen3.8-27b`** (`_compile_via_warm_qwen` with Spec 880 lease)
     - **Personal `gemini`** (`invoke_gemini_structured_json`)
   - Post-assembles via `_build_clip_ref2va_prompt` -> `format_ref2va_prompt` -> `validate_ref2va_prompt`.
   - Returns `{ok, clip, visual_style, render_profile, ref_image_size, compile_ms, latency_ms, compiler_backend, verbatim, compiler_telemetry}`.
3. **Draft Assembly, Reorder, Delete & Re-Roll (`platodoom/films.py` L9792-9878, L12685-13250, L13938-13970):**
   - Draft clips live in `kcState.draft.clips` (`1..24` clips).
   - `moveKcDraftClip` / `removeKcDraftClip` call `reindexKcDraftClips()` and `renderKcDraft()`.
   - `Re-Roll Clip` sends `POST /api/channels/<cid>/reroll-clip` -> `platodoom/films.py` L19016-19081 -> `platodoom/episode_compiler.py:reroll_single_clip` (L3324-3701) -> validates full draft via `validate_episode_manifest`, replaces only `clips[target_idx - 1]`, and re-validates.
4. **Publish & Colab Launch (`platodoom/films.py` L14785-14820, L19083-19094 -> `platodoom/channels.py:ChannelGCSStore.publish_episode_manifest` L9169-9220 -> `platodoom/films_colab.py`):**
   - Runs `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)` and `validate_episode_assets_on_gcs(normalized)`.
   - Persists `gs://<bucket>/channels/<cid>/episodes/<episode_id>/episode.json`.
   - Staging/launching via `platodoom/films_colab.py:stage_episode_colab_notebook` calls `_align_manifest_for_target_profile` and `build_configured_episode_notebook_dict` to stamp `@param` values into `MiniMax_H3_Episode_Engine.ipynb` or `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`.

### 2.2 Public `{Public TikTok-Style Website}` `+ Create` Flow
1. **Library Bootstrap:** `GET /api/web/library?channel_id=<cid>` (`platodoom/web_api.py:WebApiService.get_library` L1211-1365) returns `people`, `assets`, `sets`, `styles`, `voices`, `music`, `videos`, `visual_style_presets`, `render_profiles`, `frame_options`, and `retention_modes`.
2. **Submission:** `web/js/create-deck.js:_handleSubmit()` -> `web/js/api-client.js:submitCustomScene()` -> **`POST /api/web/submit/scene`** (`platodoom/web_api.py` L2733 -> `WebApiService.submit_custom_scene` L1820-1980).
   - **CRITICAL ROUTE FINDING:** Live frontend (`web/js/api-client.js` L257) and existing tests (`tests/test_fs035_social_full_parity.py`, `tests/test_web_api.py`) call `POST /api/web/submit/scene`, whereas FS-036 §3.3/§4.1/§7 refers to `POST /api/submissions/scene`. Both paths MUST route to `svc.submit_custom_scene(body)` in `WebApiHTTPHandler.do_POST` so zero existing callers break while FS-036's canonical path works identically.
3. **Validation, Gemini Compilation & FS-035 Storage Routing:**
   - `_normalize_scene_submission_payload` (L1569-1818) validates channel, visual/voice refs, retention modes, visual style, 3-way render profile, aspect ratio, `num_frames`, dialogue mode, and human metadata.
   - Anchors `episode_id` and UTC date via `generate_social_episode_id()` -> `gcs_output_prefix = "platodoomsocial/<YYYY-MM-DD>/<episode_id>"`.
   - Writes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` (`status="compiling"`).
   - Enqueues `PENDING_COMPILE` job under `platodoomsocial/queue/<batch_job_id>.json` (`SOCIAL_QUEUE_NAMESPACE`).
   - Compiles 1-clip `episode.json` via `platodoom/gemini_compiler.py:compile_website_custom_scene_submission` (L572-884) -> delegates to `compile_single_custom_clip(..., compiler_backend="gemini")` -> validates via `validate_episode_manifest(..., strict_profile=True)` and `validate_episode_assets_on_gcs`.
   - Calls `transition_compiled_job_to_queued` which publishes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/episode.json` and transitions the queue ticket to `QUEUED`, then triggers `_dispatch_ondemand_orchestrator("episodes")` (`platodoom/batch_orchestrator.py`).

### 2.3 Colab Execution & GCS Storage Schema
- **Storage Roots (`{GCS Single Source of Truth}`):**
  - Shared refs: `refs/{people,assets/{props,weapons,vehicles},scenes,styles,voices,videos}/`
  - Channel packs & episodes: `channels/<cid>/{channel.json,sets/,music/,episodes/<ep_id>/episode.json}`
  - Public social episodes & queue (FS-035): `platodoomsocial/<YYYY-MM-DD>/<ep_id>/{metadata.json,episode.json,clip_01.mp4,master_<ep_id>.mp4,web_<ep_id>.mp4,poster_<ep_id>.jpg,video_meta.json}` and `platodoomsocial/queue/<batch_job_id>.json`
  - Studio FIFO queue: `queue/episodes/<batch_job_id>.json`
  - Public feed index: `feeds/catalog.json` (atomic CAS updates via `cas_update_json`)
- **Current Checkpoint Naming & Stitcher:**
  - `MiniMax_H3_Episode_Engine.ipynb` & `MiniMax_H3_Episode_Batch.ipynb`: currently assume 1:1 per-clip MP4 checkpoints `clip_<NN>.mp4` (`<ep_gcs_prefix>/clip_01.mp4 .. clip_N.mp4`), decoded individually from ComfyUI node `"15"`, then stitched in `stitch_episode_with_music_bed` with `0.15s` audio crossfade between every clip.
  - `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`: currently uses `draft_clip_<NN>.mp4`, decoded from ComfyUI node `"15"`, then concatenated via `ffmpeg -f concat -c copy` into `draft_master_<ep_id>.mp4`.

---

## 3. Existing Modules & Functions to Reuse and Extend

### 3.1 `platodoom/channels.py`
| Symbol & Location | Current Signature / Value | Current Behavior & Reuse Notes |
|---|---|---|
| `CLIP_NUM_FRAMES`, `VALID_CLIP_NUM_FRAMES`, `FAST_MONTAGE_NUM_FRAMES` (`L95-99`) | `124`, `(56, 73, 90, 107, 124)`, `(107, 124)` | Currently hard-caps valid frame counts at `124`. Must extend valid manifest frames to include `243` (`10s`) and `362` (`15s`), add canonical preset constant `(124, 243, 362)`, continuation frame lookup (`124 -> {22, 119, 141}`, `243 -> {22, 238, 260}`, `362 -> {22, 340, 362}`), and hard ceilings (`MAX_CLIP_NUM_FRAMES = 362`, `MAX_CHAIN_RUN_FRAMES = 1440`), while preserving `(56, 73, 90, 107)` for legacy/Seed Bank Montage manifests. |
| `snap_clip_num_frames` (`L688-710`) | `(raw_value: Any, *, default: int = CLIP_NUM_FRAMES) -> int` | Silently snaps ANY numeric input (including `379` or `480`) to the nearest value in `VALID_CLIP_NUM_FRAMES`. Reuse for Seed Bank Montage only if needed, OR add a strict validator (`validate_clip_num_frames` / `strict=True`) that raises HTTP `400` `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` for `> 362` and `INVALID_NUM_FRAMES` for non-preset values without silent clamping. |
| `clip_duration_for_frames` (`L712-715`) | `(num_frames: int) -> float` | Returns `5.0` if `124`, else `round(num_frames / 24.0, 2)` (`243 -> 10.12`, `362 -> 15.08`, `119 -> 4.96`, `238 -> 9.92`, `340 -> 14.17`). Reuse directly for unchained AND chained (`extension_frames`) effective durations! |
| `validate_clip_reference_caps` (`L912-1025`) | `(visual_refs, voice_refs=()) -> Dict[str, Any]` | Enforces `1..9` visual, `0..3` voice (`2–15s` each, `<= 15.0s` total), `<= 12` combined, and visual retention validation. Extend or compose with per-clip keyframe role validation (`frame_role`, `keyframe_time_sec`, uniqueness of `start_frame`/`middle_frame`/`end_frame`, style-ref exclusion, and `chain_from_previous` + `start_frame` conflict). |
| `normalize_voice_references` (`L1823-1976`) | `(raw_voices, *, visual_references=()) -> List[Dict]` | **CRITICAL SUBTLETY:** Currently computes `target_subject_slot` using `int(ref.get("picture_slot") or idx)` (i.e. `<Picture k>` index `1..K`). When pinned keyframes precede or interleave with person references, `target_subject_slot` MUST map to the person's independent sequential **`<Subject s>`** index (`1..S`) rather than raw `<Picture k>`! |
| `parse_ref2va_sections` (`L2020-2096`) | `(prompt: str) -> Dict[str, str]` | Parses exact 6 lowercase headers in order (`subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`, `overall_soundscape:`, `non_diegetic_music:`). Reuse as-is! |
| `_parse_retention_analysis_line` (`L2163-2214`) | `(line: str) -> Dict[str, Any]` | Splits on first `:` and parses scope, leading marker token, and `- <explanation>`. Note: `scope_match` currently requires `_SHOT_MARKER_RE` inside `(...)` (`[Shot 1] first frame` passes since `[Shot 1]` is inside parens!). Reuse cleanly! |
| `format_ref2va_prompt` (`L2217-2773`) | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", subject_definitions=None, retention_analysis=None, style_opening="", visual_style=None) -> str` | **MUST EXTEND CAREFULLY:** Currently assumes 1:1 `<Picture slot>` == `<Subject slot>`, rewrites ALL `<Picture N>` to `<Subject N>` in `_to_subject_tokens` (L2314), hardcodes `task_prefix` to `[reference generation]` or `[reference generation + audio reference]` (L2456), and parses/emits only `<Subject N>` lines in `subject_definitions:` and `retention_analysis:`. Must add `chain_from_previous: bool = False`, support independent `<Picture 1..K>` vs `<Subject 1..S>`, preserve standalone `<Picture k>` for pinned keyframes, build dynamic `summary:` task tags (`video continuation`, `reference generation`, `keyframe completion`, `audio reference`), and emit standalone `<Picture k> ([Shot ...] first frame | keyframe | last frame): <marker> - <explanation>` lines. |
| `validate_ref2va_prompt` (`L2775-3126`) | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only", visual_style=None, strict_style_sections=False, clip_index=None) -> Dict[str, str]` | **MUST EXTEND CAREFULLY:** Currently enforces `<Subject slot>` + `<Picture slot>` for every visual slot `1..K`, checks `<Subject N>` upper bound against `ref_count` (`K`) instead of normal-ref count (`S`), checks only `[reference generation]` / `[audio reference]` in `summary:`, and does not validate `[Shot N] At MM:SS.mmm` syntax/monotonicity/bounds. Must accept `chain_from_previous: bool = False`, `visible_duration_sec: Optional[float] = None`, enforce exact bijection (normal refs `-> <Subject 1..S>` citing `<Picture k>`, pinned keyframes `->` standalone `<Picture k>` without `<Subject>` wrapper), validate dynamic `summary:` tags, and enforce `INVALID_SHOT_TIMECODE` on `[Shot 1]` timestamp, non-sequential shots, non-increasing timestamps, or timestamps `>= visible_duration_sec - 0.50s` (or `>= visible_duration_sec`). |
| `normalize_clip_picture_tokens` (`L3128-3284`) & `validate_picture_tokens` (`L3287-3347`) | Ref token normalizer & flat-prompt validator | Reuse; ensure `<Subject s>` upper-bound check respects `S` (normal reference count) when pinned keyframes exist, and never collapses standalone `<Picture k>` keyframe tokens. |
| `validate_episode_manifest` (`L5006-5684`) | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` | Central manifest gate invoked by compilers, re-roll, `ChannelGCSStore.publish_episode_manifest`, and `gemini_compiler.py`. Must extend to normalize/validate `frame_role`, `keyframe_time_sec`, `num_frames` (`<= 362`, fail-fast `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), `chain_from_previous`, `continuation`, effective `duration_sec` (`extension_frames / 24.0` when chained), continuous chain-run cumulative frames `<= 1,440` (`CHAIN_RUN_DURATION_EXCEEDED`), Clip #1 chaining ban (`INVALID_CHAIN_ON_FIRST_CLIP`), `Chain ON + Start Frame` conflict (`CHAIN_START_FRAME_CONFLICT`), and pass `chain_from_previous` + `visible_duration_sec` to `validate_ref2va_prompt`. Also note L5644 (`zero_cross_clip_carryover: True`) — verify whether it stays `True` or reflects `not any(c.get("chain_from_previous") for c in normalized_clips)`. |
| `ChannelGCSStore.validate_episode_assets_on_gcs` (`L9066-9167`) & `publish_episode_manifest` (`L9169-9220`) | GCS pre-flight & manifest persistence | Already checks every `clip.references` object on GCS regardless of `frame_role`. Reuse directly! |

### 3.2 `platodoom/visual_styles.py`
| Symbol & Location | Current Role | Reuse / Extension Notes |
|---|---|---|
| `resolve_effective_visual_retention` (`L887-941`) | Single source of truth for per-ref retention marker (`Auto` vs manual override) | Reuse directly for normal references; for pinned keyframes (`frame_role` in `{"start_frame", "middle_frame", "end_frame"}`), default Auto marker is `fully_preserved` (per FS-036 §2.2.4) unless explicitly overridden via FS-030 manual retention control. |
| `build_default_retention_explanation` (`L944-1035`) | Positive-only `retention_analysis:` explanation generator | Reuse; add or branch concise keyframe explanations for `start_frame` / `middle_frame` / `end_frame` (`first frame`, `keyframe`, `last frame`). |
| `resolve_visual_style`, `build_default_style_opening`, `condition_aesthetics_markdown_for_style`, `condition_aesthetics_markdown_for_dialogue`, `translate_camera_style_for_style`, `resolve_ref_image_size` | Style & dialogue conditioning | Reuse directly; ensure `resolve_ref_image_size` still operates cleanly when pinned keyframes are present in `references`. |

### 3.3 `platodoom/episode_compiler.py` & `platodoom/gemini_compiler.py`
| Symbol & Location | Current Role | Required Extensions |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`episode_compiler.py:L111-161`) | Shared system prompt for `agy-local`, `qwen3.8-27b`, and `gemini` | Update to teach official MiniMax-H3 independent `<Picture 1..K>` vs `<Subject 1..S>` numbering, standalone keyframe lines (`<Picture k> is the first frame / keyframe / last frame of [Shot N]`), official keyframe anchor phrases (`the shot begins from <Picture s>`, `the shot's keyframe corresponds to <Picture m>`, `the shot ends on <Picture e>`), continuation opening prose (`chain_from_previous`), multi-shot timed cuts (`[Shot N] At MM:SS.mmm` strictly `< visible_duration_sec - 0.50s`), and proportional `10s`/`15s` narrative depth (~350–500 words). |
| `_CLIP_ITEM_SCHEMA` (`episode_compiler.py:L165-186`) | Structured JSON schema for all 3 LLM backends | **CRITICAL:** L169 currently restricts `"num_frames": {"type": "integer", "enum": [56, 73, 90, 107, 124]}`! Must expand enum to `[56, 73, 90, 107, 124, 243, 362]` so Gemini/agy/Qwen structured outputs accept `10s` (`243`) and `15s` (`362`)! |
| `_format_ref_slot_for_llm` (`episode_compiler.py:L1185-1261`) | Formats visual ref slot lines in user prompt | Must accept `subject_ordinal: Optional[int]` (or compute independent `<Subject s>` vs standalone `<Picture k>`), formatting normal references as `<Subject s> (bound to <Picture k>)` and pinned keyframes as standalone `<Picture k> [PINNED START FRAME / MIDDLE FRAME @ T.Ts / END FRAME — standalone <Picture k>, NO <Subject> wrapper]`. |
| `_dialogue_word_pacing_hint` (`episode_compiler.py:L1275-1288`) | Scales dialogue word count guidance by frames | Currently caps at `~12-18 spoken words` for all `> 107f`. Must scale for `10s` (`238–243f`: `~22–34` spoken words, 2–4 lines) and `15s` (`340–362f`: `~32–50` spoken words, 3–6 lines), accepting chained `extension_frames` when chained! |
| `_build_clip_ref2va_prompt` (`episode_compiler.py:L2203-2428`) | Shared structural post-assembly for all 4 compilers (including Verbatim & Gemini) | Must accept `chain_from_previous: bool = False` and `visible_duration_sec: Optional[float] = None`; MUST NOT rewrite pinned `<Picture k>` tokens to `<Subject k>` during slot remapping; pass `chain_from_previous` & `visible_duration_sec` to `format_ref2va_prompt` and `validate_ref2va_prompt`. |
| `_normalize_single_clip_visual_references` (`episode_compiler.py:L3722-3845`) | Normalizes single-clip visual refs in selection order | Must validate and preserve `frame_role` (default `"reference"`, rejecting non-reference on `kind == "style"` with `INVALID_STYLE_FRAME_ROLE`) and `keyframe_time_sec` (only for `"middle_frame"`, defaulting to clip midpoint or validating bounds), and assign independent `subject_slot` metadata for normal references while preserving 1-based `picture_slot = 1..K`. |
| `compile_single_custom_clip` (`episode_compiler.py:L3848-4246`) | Used by BOTH local `/clips/compile` (`agy-local` / `qwen3.8-27b` / Verbatim) AND `gemini_compiler.py` (`gemini`) | Add `chain_from_previous: bool = False`, `previous_clip: Optional[Mapping[str, Any]] = None` (or `previous_clip_context`), `chain_run_prior_frames: int = 0`. Enforce strict `num_frames` validation (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, canonical `{124, 243, 362}` or legacy if explicitly allowed), compute deterministic `continuation` (`{overlap_frames: 22, extension_frames, window_frames}`), reject Clip #1 chaining (`INVALID_CHAIN_ON_FIRST_CLIP`), reject `Chain ON + Start Frame` (`CHAIN_START_FRAME_CONFLICT`), reject `chain_run_prior_frames + extension_frames > 1440` (`CHAIN_RUN_DURATION_EXCEEDED`), inject Clip `i-1` continuity block (`detailed_description`, `overall_soundscape`, visual refs summary, duration) into LLM prompt when chained, handle Verbatim mode cleanly (`<= 200 ms`) with standalone `<Picture k>` + `[video continuation ...]` + `[keyframe completion]`, and attach `chain_from_previous`, `continuation`, and effective `duration_sec` onto returned `clip_dict`. |
| `_build_reroll_compiler_prompt` (`L1636-1780`) & `reroll_single_clip` (`L3324-3701`) | Single-clip re-roll in local Studio | Preserve `frame_role`, `keyframe_time_sec`, `chain_from_previous`, `continuation` (including inside `_preserve_existing_clip_retention_modes` L598-626); when `target_idx >= 2` and target clip has `chain_from_previous == True`, extract `validated_draft["clips"][target_idx - 2]` as Clip `i-1` continuity context and pass to `_build_reroll_compiler_prompt` and `_build_clip_ref2va_prompt`; validate `num_frames` strictly (no silent snap `> 362`); recompute `continuation` & effective `duration_sec` if `num_frames` changed on re-roll. |
| `reindex_custom_clips` (`L3704-3719`) | Renumbers clips `1..N` after delete/reorder | Flip `chain_from_previous = False` and `continuation = None` whenever a clip lands at `clip_index == 1`, and reset `chain_from_previous = False` on any clip whose cumulative continuous chain run would exceed `1,440` frames. |
| `compile_website_custom_scene_submission` (`gemini_compiler.py:L572-884`) | Personal Gemini API compiler for public `+ Create` | Currently checks `num_frames not in VALID_CLIP_NUM_FRAMES` (L638) — update to reject `> 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) and accept canonical `{124, 243, 362}` (and check backward-compat for legacy test expectations or update explicitly); reject `chain_from_previous: true` / multi-clip (`PUBLIC_CHAINING_NOT_SUPPORTED`); preserve/validate `frame_role` & `keyframe_time_sec` in `_extract_visual_refs_from_submission` (L534-569) and pass into `compile_single_custom_clip`. |

### 3.4 `platodoom/films.py` & `platodoom/films_colab.py`
| Symbol & Location | Current Role | Required Extensions |
|---|---|---|
| `POST /api/channels/<cid>/clips/compile` (`films.py:L18607-18657`) | Local Custom Clip Builder backend route | Forward `chain_from_previous`, `previous_clip` (Clip `i-1` context), `chain_run_prior_frames`, and raw `num_frames` (without coercing `0` or swallowing `> 362`) to `compile_single_custom_clip`. |
| `POST /api/channels/<cid>/reroll-clip` (`films.py:L19016-19081`) | Local single-clip re-roll backend route | Already forwards full `body` (including `draft`) to `reroll_single_clip`; ensure `chain_from_previous` / `num_frames` edits on draft card pass through cleanly. |
| `KC_FRAME_LADDER` & `kcDurationForFrames` (`films.py:L8919-8932`) | JS frame dropdown data for both composer & Draft Clip Cards | Split cleanly so `{Custom Clip Builder}` (`#ccFramesSelect`, HTML L6312-6318) and custom-builder Draft Clip Cards expose ONLY the 3 canonical presets: **`5s (124f)`**, **`10s (243f)`**, **`15s (362f)`**, while preserving legacy `(56, 73, 90, 107, 124)` for `Seed Bank Montage` Draft Clip Cards (`draft.episode_mode !== "custom_clip_builder"`). Add JS continuation duration helpers (`119f / 4.96s`, `238f / 9.92s`, `340f / 14.17s`). |
| Custom Clip Composer UI (`films.py` HTML L6270-6335, JS `kcState.customClip` L9013-9025, `renderCustomClipComposer` L9498-9790, `compileAndAddCustomClip` L9880-10035) | Visual chip strip, controls row, compile call | Add per-chip **Role** selector (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`; locked to `Reference` on `kind === "style"`; `Start Frame` disabled when `chainFromPrevious` is ON), atomic swap of prior role holder back to `Reference`, compact `keyframe_time_sec` numeric input (`step="0.5"`, auto-midpoint `2.5s` / `5.0s` / `7.5s`, clamped `[0.5, visibleDur - 0.5]`), display `<Picture k>` + independent `<Subject s>` badges, add **Chain from previous clip** toggle (hidden/disabled on Clip #1, default OFF, disabled with 60s limit note when active chain run + extension `> 1,440f`, resets to OFF after Compile & Add), and send `chain_from_previous` + `previous_clip` (last clip in `kcState.draft.clips`) in `/clips/compile` body. |
| Draft Clip Cards, Reorder/Delete & Runtime Banner (`films.py` L9792-9878, L12685-13250) | Arc strip, per-clip controls, runtime advisory | Update `reindexKcDraftClips` / `moveKcDraftClip` / `removeKcDraftClip` to flip `chain_from_previous = false` when a clip lands at #1 or crosses the `1,440f` continuous chain ceiling (zero nagging stale-chain warning badges). On custom-builder Draft Clip Cards: show `5s/10s/15s` preset selector, editable `Chain from previous clip` toggle (Clips `2..24`, respecting `<= 1,440f` and resetting `Start Frame` -> `Reference` if toggled ON), editable per-image Role + Middle Frame timestamp controls, and chained net visible durations on timeline arc strip & timecodes. Update `#kcColabWallClockWarn` (L12705-12714) to use duration-weighted nonlinear Colab estimates (`10s` ~3.5x, `15s` ~7.4x attention scaling) rather than flat `clips * 11m` and show banner whenever long `10s`/`15s` or chained clips warrant advisory. |
| JS Prompt Guards & Mutators (`films.py`: `syncDraftPromptsForProfile` L9382-9422, `updateClipRetentionLineInPlaceJS` L8838-8884, `checkRef2vaTechnicalGuards` L12283-12403, `recompactClipReferencesAndPrompt` L12498-12679) | Client-side validation & in-place prompt sync | **CRITICAL BUG PREVENTIONS:** (1) `syncDraftPromptsForProfile` & `recompactClipReferencesAndPrompt` regex `/^\[reference generation[^\]]*\]/i` MUST be generalized to handle `[video continuation ...]`, `[keyframe completion]`, etc. (2) `checkRef2vaTechnicalGuards`, `updateClipRetentionLineInPlaceJS`, and `recompactClipReferencesAndPrompt` MUST support independent `<Picture 1..K>` vs `<Subject 1..S>` numbering, standalone keyframe lines, and `[Shot N] At MM:SS.mmm` timecode checks. |
| `platodoom/films_colab.py` (`_align_manifest_for_target_profile` L1203-1248, `build_configured_batch_notebook_dict` L2841-2986, `stage_batch_colab_notebook` L3051-3115) | Colab notebook staging & profile alignment | **CRITICAL BUG PREVENTIONS:** (1) `_align_manifest_for_target_profile` L1241 regex `r"(?im)(^summary:\s*\n)(\[reference generation[^\]]*\][ \t]*)?"` MUST be generalized to match ANY leading `[...]` task-type bracket (`[video continuation + ...]`, `[keyframe completion]`, etc.) so `r34l1sm` is inserted *after* the full bracket instead of corrupting it. (2) `build_configured_batch_notebook_dict` L2852/L2885/L2889 currently allows only `("auto", "int8_convrot", "fp8_scaled", "bf16")` and defaults to `"bf16"` — add `"w6a8"` and default to `"auto"` so the VRAM tier matrix works cleanly. |

### 3.5 `{Public TikTok-Style Website}` (`web/` + `platodoom/web_api.py`)
| File & Location | Current Behavior | Required Extensions |
|---|---|---|
| `platodoom/web_api.py:WebApiHTTPHandler.do_POST` (`L2733-2737`) | Serves `POST /api/web/submit/scene` only | Keep `POST /api/web/submit/scene` AND alias `POST /api/submissions/scene` to the exact same `svc.submit_custom_scene(body)` handler. |
| `platodoom/web_api.py:WebApiService.get_library` (`L1356`) | Returns `"frame_options": list(VALID_CLIP_NUM_FRAMES)` (`[56, 73, 90, 107, 124]`) | Return canonical public presets `[124, 243, 362]` (and `frame_roles` metadata if helpful). **Note:** Coordinate with `tests/test_fs035_social_full_parity.py:L392` & `L509` which currently test `[56, 73, 90, 107, 124]` and `num_frames: 90`! |
| `platodoom/web_api.py:WebApiService._normalize_scene_submission_payload` (`L1569-1818`) | Validates `num_frames` against `VALID_CLIP_NUM_FRAMES`; strips/validates `retention_mode`; ignores `frame_role` / `keyframe_time_sec` / `chain_from_previous` | (1) Reject `chain_from_previous: true` or multi-clip `clips` (`len > 1` or any clip with `chain_from_previous: true`) with HTTP `400` `PUBLIC_CHAINING_NOT_SUPPORTED`. (2) Reject `num_frames > 362` with HTTP `400` `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`; accept `{124, 243, 362}` (default `124`; check whether legacy `(56, 73, 90, 107)` should be rejected or preserved for backward-compat with FS-035 tests — FS-036 §3.3.2 & §7.1 specify `{124, 243, 362}`). (3) Validate & preserve `frame_role` (`reference` / `start_frame` / `middle_frame` / `end_frame`; reject `style` non-reference -> `INVALID_STYLE_FRAME_ROLE`; reject duplicates -> `DUPLICATE_KEYFRAME_ROLE`) and `keyframe_time_sec` (`[0.5, visible_duration_sec - 0.5]` -> `INVALID_KEYFRAME_TIMESTAMP`). Preserve FS-035 `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` and `platodoomsocial/queue/` routing untouched! |
| `web/js/create-deck.js` (`L29`, `L53-57`, `L164`, `L362-365`, `L479-504`, `L1354-1365`, `L1397-1432`, `L1855-1880`) | Dropdown `#create-frames-select` with `[56, 73, 90, 107, 124]`, `formatFramesLabel` uses `(n-4)/24`, visual chips have retention `<select>` only | Replace legacy 5-frame dropdown with compact **`5s / 10s / 15s`** pill selector (`124` / `243` / `362`, default `5s` / `124f`; zero chaining UI). Add per-image **Role** `<select>` (`Reference`, `Start Frame`, `Middle Frame`, `End Frame`; `Style` chips locked to `Reference`) on visual chips with atomic role-swap, plus compact `Middle Frame` timestamp numeric input (auto-midpoint `2.5s` / `5.0s` / `7.5s`, updates on preset change unless manually edited, clamped to `[0.5, visibleDur - 0.5]`). Display `<Picture k>` + role badge cleanly. |
| `web/js/api-client.js` (`L202-261`) | `submitCustomScene` forwards `visual_refs` (`retention_mode`) and `num_frames` to `/api/web/submit/scene` | Forward `frame_role` (default `"reference"`, locked `"reference"` for styles) and `keyframe_time_sec` (numeric or `null`) on each `cleanVisuals` item cleanly. |
| `web/css/create.css` (`L580-750`) | Styles for `.selected-chip`, `.chip-retention-select`, `.prod-frames-wrap` | Add compact mobile-friendly styles for `5s / 10s / 15s` duration pill group, `.chip-role-select`, and `.chip-keyframe-time-input` inside `.selected-chip`. |

### 3.6 Colab Notebooks (All 3 Episode Notebooks + Read-Only Reference)

#### Shared Read-Only Reference (`notebooks/MiniMax_H3_Character_Swap.ipynb` — DO NOT MODIFY)
- **Cell 2 L48-87 (`probe_comfy_kitchen_support`):** Imports `comfy_kitchen`, inspects `quantize_per_tensor_int8` / `scaled_mm` / `apply_int8_linear`, falls back to `comfy.quant_ops.Int8Tensor`, checks `list_backends()["cuda"]["available"]`, and verifies `torch.cuda.get_device_capability(0)[0] >= 8`. **Extend this pattern in all 3 episode notebooks to probe BOTH `int8_convrot` AND `w6a8` quantized kernels independently** (e.g., checking `w6a8` / `W6A8` / `int8` ops in `comfy_kitchen` & `comfy.quant_ops`).
- **Cell 5 L462-471 (`MiniMaxH3AddGuide`):** Shows ComfyUI's built-in guide wiring (`positive`, `latent`, `frame_idx`, plus for image guides: `vae`, `image` per `comfy_extras/nodes_minimax_h3.py`).

#### Exact Edits Required Across All Three Episode Notebooks
1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb`** (7 cells: Cell 1 GCS/GPU, Cell 2 ComfyUI install, Cell 3 HF downloads, Cell 4 ComfyUI launch/probe, Cell 5 render loop, Cell 6 FFmpeg stitcher + watermark + web packaging):
   - **Cell 1 (L10, L870-878):** Fix root-cause 40 GB A100 bf16 OOM bug (`vram_gb < 38.0` at L874). Change `PRECISION` default to `"auto"` (`#@param ["auto", "bf16", "int8_convrot", "fp8_scaled", "w6a8"]`), keep `< 21.0 GiB` hard fail-fast, and defer precision resolution until after Cell 2 kernel probe (or probe in Cell 2):
     - `>= 70.0 GiB` -> `pruned_bf16` + `video_vae_fp16` (Context Windows OFF)
     - `35.0 – 69.9 GiB` -> `pruned_int8_convrot` + `video_vae_int8_convrot` (deterministic fallback `pruned_fp8_scaled` + `video_vae_fp16` if `int8_convrot` unsupported) + Context Windows ON for `> 141f`
     - `21.0 – 34.9 GiB` -> `pruned_w6a8` + `video_vae_int8_convrot` (deterministic fallback `pruned_fp8_scaled` + `video_vae_fp16` if `w6a8` unsupported) + Context Windows ON for `> 141f`
   - **Cell 2 (L1-27):** Clone/update `https://github.com/ttulttul/ComfyUI-Minimax-H3-Continuation.git` into `/content/ComfyUI/custom_nodes/ComfyUI-Minimax-H3-Continuation`; run independent `int8_convrot` + `w6a8` `comfy-kitchen` / `comfy.quant_ops` / `sm >= 8.0` startup probe; resolve `ACTIVE_PRECISION`, `ACTIVE_VIDEO_VAE_FILE`, and log explicit probe telemetry.
   - **Cell 3 (L53-59, L111-126):** Add `w6a8` (`diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors`), `int8_convrot` (`diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors`), and `vae/minimax_h3_video_vae_int8_convrot.safetensors` to download maps; download `ACTIVE_VIDEO_VAE_FILE` and `DIFFUSION_FILES[ACTIVE_PRECISION]`.
   - **Cell 4 (L11-57):** Expand `REQUIRED_EPISODE_NODES` to include `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, and `MiniMaxH3AppendContinuation`, failing fast with exact missing node IDs before rendering.
   - **Cell 5 (L91-414):**
     - Fix `ensure_realism_trigger_in_prompt` (L91-104) to match any leading `[...]` task-type bracket (`[video continuation + ...]`, `[keyframe completion]`, etc.).
     - Add host-RAM pre-flight gate: if `ram_gb < 64.0` and any `768p` continuous chain run exceeds `720` cumulative visible frames (`30.0s`), raise `RuntimeError("INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN: ...")` before rendering!
     - Partition `clips` into ordered render segments: unchained `[C_i]` (`clip_<NN>.mp4`) vs maximal chained run `[C_start..C_end]` (`chain_<SS>_to_<EE>.mp4`, validating `<= 1,440f` cumulative visible frames and `<= 362f` per pass).
     - Replace single-clip `build_realism_production_graph` with segment-capable graph builder returning `(graph, save_node_id)`:
       - Wires `MiniMaxH3ContextWindows` (`context_length=124`, `context_overlap=39`, `fuse_method="pyramid"`, `freenoise=True`) ONLY when `vram_gb < 70.0` AND active pass window `> 141` frames.
       - Wires `MiniMaxH3AddGuide` for `start_frame` (`frame_idx=0`), `middle_frame` (`frame_idx=round(t*24)` unchained or `22 + round(t*24)` chained), and `end_frame` (`frame_idx=-1`), passing `MiniMaxH3GuidedContinuationWindow`'s fresh target latent (NOT `MiniMaxH3ReferenceToVideo`'s empty latent) into `MiniMaxH3AddGuide.latent` on chained clips.
       - For chained follow-ups: wires `MiniMaxH3GuidedContinuationWindow` (`overlap_frames=22`, `extension_frames` in `{119, 238, 340}`) -> `MiniMaxH3ReferenceToVideo` (`length=window_length`) -> optional `MiniMaxH3AddGuide` -> **`MiniMaxH3LatentTailGuide`** on active conditioning edge into `BasicGuider` -> `SamplerCustomAdvanced` -> `MiniMaxH3AppendContinuation`.
       - Decodes cumulative AV latent once at `C_end` via `VAEDecode` + `VAEDecodeAudio` -> `CreateVideo` -> `SaveVideo` (resolved via dynamic `save_node_id`, NOT hardcoded `"15"`!).
     - Update `submit_comfyui_clip` (L240-265) to accept `save_node_id`, dynamically find `SaveVideo` outputs, and add bounded retry (up to 5 consecutive transient localhost HTTP/socket errors with short backoff) on `/history/{prompt_id}`.
     - Perform segment-level crash-resume via GCS (`clip_<NN>.mp4` / `chain_<SS>_to_<EE>.mp4`) and record `RENDERED_SEGMENT_PATHS` for Cell 6.
   - **Cell 6 (L396-607):** Update `stitch_episode_with_music_bed` to resolve ordered segment MP4s (`clip_<NN>.mp4` / `chain_<SS>_to_<EE>.mp4` derived deterministically from `episode["clips"]` chain partitioning, NOT assuming `clip_01..clip_N`), applying FFmpeg `acrossfade` ONLY across unchained segment boundaries!

2. **`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`** (6 cells: Cell 1 GCS/GPU, Cell 2 ComfyUI install, Cell 3 HF downloads, Cell 4 ComfyUI launch/probe, Cell 5 render loop + concat + watermark + web packaging):
   - Apply the exact same Cell 1/2/3/4 upgrades (fix `vram_gb < 38.0` bug at Cell 1 L798, add `ComfyUI-Minimax-H3-Continuation`, add independent `int8_convrot`/`w6a8` kernel probe, add `w6a8`/`int8_convrot` + `video_vae_int8_convrot` downloads, expand Cell 4 `/object_info/` probe from 2 nodes to all 12 required nodes).
   - **Cell 5 (L98-333, L695-750):** Add host-RAM pre-flight gate (`544×960` Turbo chains decode up to `60.0s` even on `< 64 GiB`, while `768p` override `> 720f` on `< 64 GiB` fails fast), segment partitioning (`draft_clip_<NN>.mp4` vs `draft_chain_<SS>_to_<EE>.mp4`), `MiniMaxH3ContextWindows` (`vram_gb < 70.0` and window `> 141f`), `MiniMaxH3AddGuide`, native chained single-graph topology (`MiniMaxH3GuidedContinuationWindow` / `MiniMaxH3LatentTailGuide` / `MiniMaxH3AppendContinuation`), dynamic `SaveVideo` node lookup (replacing hardcoded `"15"` at L319), bounded `/history/` poll retry (up to 5 transient errors), and segment-aware concat (`draft_clip_paths` populated with ordered segment files).

3. **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** (6 cells: Cell 1 GCS/OCC Queue/Heartbeat/GPU, Cell 2 ComfyUI install + precision, Cell 3 HF downloads, Cell 4 ComfyUI launch/probe, Cell 5 FIFO drain loop + stitcher + web publish):
   - Apply the exact same Cell 1/2/3/4 upgrades (fix `VRAM_GB < 38.0` bug in Cell 2 L26-28, set `PRECISION = "auto"`, add `ComfyUI-Minimax-H3-Continuation`, independent `int8_convrot` + `w6a8` kernel probe, `w6a8`/`int8_convrot` + `video_vae_int8_convrot` downloads, expand Cell 4 `REQUIRED_EPISODE_NODES`).
   - **Cell 5 (L37-50, L94-415, L550-725):**
     - Fix `ensure_realism_trigger_in_prompt` (L37-50) for dynamic leading `[...]` summary prefixes.
     - Add host-RAM pre-flight gate (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` -> `StructuralJobError`, non-retryable on that worker or clear actionable error).
     - Replace `build_episode_clip_graph` + `submit_comfyui_clip_fenced` with segment-capable graph builder returning `(graph, save_node_id)` supporting `MiniMaxH3ContextWindows`, `MiniMaxH3AddGuide`, and native single-graph chaining (`MiniMaxH3GuidedContinuationWindow` / `MiniMaxH3LatentTailGuide` / `MiniMaxH3AppendContinuation`).
     - In `submit_comfyui_clip_fenced` (L207-235): resolve dynamic `save_node_id` (remove hardcoded `"15"` at L229), add bounded retry (up to 5 consecutive transient localhost HTTP/socket errors with short backoff) on `/history/{prompt_id}` while preserving `heartbeat.is_cancelled` / `heartbeat.lease_lost` checks (`BatchLeaseHeartbeat` at Cell 1 L767-824 runs on a 60s daemon thread with 900s TTL and has no premature clip timeout).
     - Partition episode clips into ordered segments (`clip_<NN>.mp4` vs `chain_<SS>_to_<EE>.mp4`), perform segment-level crash-resume against GCS (`ep_gcs_prefix`), update `done_indices` / `update_job_progress_fenced` cleanly after each segment checkpoint, and update `stitch_episode_with_music_bed` (L237-414) to assemble ordered segment MP4s without inserting cuts/crossfades inside chained runs.
     - Preserve FS-035 dual-queue draining (`platodoomsocial/queue/` + `queue/episodes/`) and `ep_gcs_prefix` / `package_and_publish_web_delivery` untouched!

---

## 4. Required Code Edits, Additions & Callers Matrix

| File | Required Changes | Upstream Callers / Downstream Consumers Impacted |
|---|---|---|
| `platodoom/channels.py` | Add `CANONICAL_CLIP_NUM_FRAMES = (124, 243, 362)`, `MAX_CLIP_NUM_FRAMES = 362`, `MAX_CHAIN_RUN_FRAMES = 1440`, `CONTINUATION_OVERLAP_FRAMES = 22`, `CHAIN_EXTENSION_BY_PRESET`, `VALID_FRAME_ROLES`, frame/chain/keyframe validators, `[Shot N] At MM:SS.mmm` timecode validator; update `VALID_CLIP_NUM_FRAMES` (`(56, 73, 90, 107, 124, 243, 362)`), `normalize_voice_references` (independent `<Subject s>` slot), `format_ref2va_prompt` (independent `<Picture 1..K>` vs `<Subject 1..S>`, dynamic `summary:` tags, standalone keyframe lines, preserve `<Picture k>` tokens), `validate_ref2va_prompt` (exact bijection, dynamic `summary:`, `INVALID_SHOT_TIMECODE`), and `validate_episode_manifest` (frame_role, keyframe_time_sec, chain_from_previous, continuation, `<= 1,440f` chain runs, effective visible `duration_sec`). | Imported by `episode_compiler.py`, `gemini_compiler.py`, `films.py`, `films_colab.py`, `web_api.py`, `batch_queue.py`, and existing test suites (`test_fs028*`, `test_fs030*`, `test_fs031*`, `test_fs033*`, `test_fs035*`, `test_web_api.py`). |
| `platodoom/visual_styles.py` | Support `frame_role`-aware retention defaults (`start_frame`/`middle_frame`/`end_frame` default to `fully_preserved` under Auto) and concise keyframe explanations in `build_default_retention_explanation`. | Called by `channels.py`, `episode_compiler.py`, `web_api.py`. |
| `platodoom/episode_compiler.py` | Update `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `_CLIP_ITEM_SCHEMA` enum (`243, 362`), `_format_ref_slot_for_llm`, `_dialogue_word_pacing_hint`, `_normalize_single_clip_visual_references`, `_preserve_existing_clip_retention_modes`, `_build_clip_ref2va_prompt`, `compile_single_custom_clip` (strict frame validation, `chain_from_previous`, Clip `i-1` continuity context, Verbatim wrapper), `_build_reroll_compiler_prompt`, `reroll_single_clip`, and `reindex_custom_clips`. Keep `compile_episode_prompts` (Seed Bank Montage) behavior untouched. | Called by `films.py` (`/clips/compile`, `/reroll-clip`, `/compile`) and `gemini_compiler.py` (`compile_website_custom_scene_submission`). |
| `platodoom/gemini_compiler.py` | Update `_extract_visual_refs_from_submission` & `compile_website_custom_scene_submission` to preserve/validate `frame_role` & `keyframe_time_sec`, reject `num_frames > 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) and `chain_from_previous` (`PUBLIC_CHAINING_NOT_SUPPORTED`), accept `{124, 243, 362}`, and pass keyframe roles to `compile_single_custom_clip`. | Called by `web_api.py:submit_custom_scene` and `sweep_pending_compile_jobs`. |
| `platodoom/films.py` | Backend: update `/clips/compile` to forward `chain_from_previous`, `previous_clip`, `chain_run_prior_frames`, and strict `num_frames`. Frontend: update Custom Clip Builder composer (`5s/10s/15s` presets, per-chip Role + Middle Frame timestamp, `Chain from previous clip` switch with `<= 1,440f` guard), Draft Clip Cards (role/chain/duration editing, move/delete chain cleanup, duration-weighted Colab runtime advisory), and JS prompt helpers (`syncDraftPromptsForProfile`, `checkRef2vaTechnicalGuards`, `updateClipRetentionLineInPlaceJS`, `recompactClipReferencesAndPrompt`). Isolate `Seed Bank Montage` and Character Swap completely. | Served locally by `platodoom films`; calls `/clips/compile`, `/reroll-clip`, `/episodes/publish`. |
| `platodoom/films_colab.py` | Generalize `_align_manifest_for_target_profile` summary bracket regex for `[video continuation ...]` / `[keyframe completion]`; add `"w6a8"` and default `"auto"` precision in `build_configured_batch_notebook_dict` / `stage_batch_colab_notebook`. | Called by `films.py` launch routes and `batch_orchestrator.py`. |
| `platodoom/web_api.py` | Alias `POST /api/submissions/scene` -> `svc.submit_custom_scene(body)` alongside live `POST /api/web/submit/scene`; update `get_library` (`frame_options: [124, 243, 362]`) and `_normalize_scene_submission_payload` (reject `chain_from_previous` / multi-clip with `PUBLIC_CHAINING_NOT_SUPPORTED`, reject `> 362` with `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, validate `frame_role` & `keyframe_time_sec`). Preserve FS-035 `platodoomsocial/` & `platodoomsocial/queue/` routing. | Called by `web/js/api-client.js`, `tests/test_web_api.py`, `tests/test_fs035_social_full_parity.py`. |
| `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css` | Replace 5-frame `<select>` with `5s / 10s / 15s` duration pills (`124 / 243 / 362`), add per-image Role selector + `Middle Frame` timestamp input on visual chips (Style chips locked to `Reference`; zero chaining UI), and forward `frame_role` & `keyframe_time_sec` in `api-client.js:submitCustomScene`. | Deployed on GitHub Pages (`web/index.html`) talking to `platodoom/web_api.py`. |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` | Fix `vram_gb < 38.0` bug with official 3-tier VRAM matrix (`>= 70`, `35–69.9`, `21–34.9`), install `ttulttul/ComfyUI-Minimax-H3-Continuation`, add independent `int8_convrot` + `w6a8` kernel probe, expand Cell 4 `/object_info/` node probes, add `< 64 GiB` host-RAM gate for `> 720f` `768p` chains, implement segment partitioning + native single-graph chaining + `MiniMaxH3AddGuide` + conditional `MiniMaxH3ContextWindows`, dynamic `SaveVideo` node lookup (remove hardcoded `"15"`), bounded `/history/` poll retry (up to 5 transient errors), fix `ensure_realism_trigger_in_prompt`, and make `stitch_episode_with_music_bed` / Turbo concat segment-aware (`clip_<NN>.mp4` + `chain_<SS>_to_<EE>.mp4`). | Staged & executed via `platodoom/films_colab.py` and `platodoom/batch_orchestrator.py`. |
| `tests/` (Regression Awareness) | Note existing `tests/test_fs035_social_full_parity.py` (`L392` checks `frame_options == [56, 73, 90, 107, 124]`, `L509` submits `num_frames: 90`) — downstream implementer must reconcile FS-035 test assertions with FS-036's `{124, 243, 362}` public preset contract alongside adding comprehensive FS-036 unit/integration/notebook tests. | Verified by `unittest` / `pytest` suites. |

