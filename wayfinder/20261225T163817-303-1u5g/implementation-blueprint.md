# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261225T163817-303-1u5g`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_036.md`
- Refined Specification & Codebase Map: `wayfinder/20261225T163817-303-1u5g/refined-specification.md`, `wayfinder/20261225T163817-303-1u5g/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261225T163817-303-1u5g/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-036 System Architecture, Dataflow, Module Contracts & Execution DAG

**Run ID:** `20261225T163817-303-1u5g`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; unified handoff to sole Stage 3 implementer `architecture-implementer`)  
**Target Specification:** [functional_specification_036.md](file:///Users/diesel/Desktop/platodoom-cli/functional_specification_036.md) — 15-Second Native MiniMax-H3 Clips (`5s` / `10s` / `15s`), Per-Image Keyframe Bridging (`Reference` / `Start Frame` / `Middle Frame` / `End Frame`), & Seamless Native Latent-Tail Clip Chaining (`<= 60.0s` / `<= 1,440f`)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Governance, Scope Boundaries & Preserved Invariants

### 1.1 Architectural Mandates (Zero Guesswork, Zero Wheel-Reinvention, Fail Fast)
1. **Zero New Runtime Python Modules (177-File Bundle Parity):** All new domain constants, slot-layout helpers, keyframe/chaining validators, shot-timecode validators, and segment partitioners live strictly inside existing runtime modules (`platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/web_api.py`). This keeps `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` at their exact 177-file parity verified by `tests/test_fs032_part2_engine_native_sizing.py:test_notebook_byte_identity_ast_and_177_file_bundle_parity`.
2. **Zero Wheel-Reinvention on Colab:** All three episode notebooks reuse official `Comfy-Org/ComfyUI` built-in nodes (`MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`), official `Comfy-Org/MiniMax-H3` pruned precision checkpoints (`pruned_bf16`, `pruned_int8_convrot`, `pruned_fp8_scaled`, `pruned_w6a8`) and video VAEs (`video_vae_fp16`, `video_vae_int8_convrot`), and `ttulttul/ComfyUI-Minimax-H3-Continuation` (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`). Zero custom diffusion math, zero model monkey-patching, zero custom `> 60s` latent-flush/tail-slicing, and zero intermediate `.safetensors` latent serialization/reload.
3. **Hard Temporal Envelopes (Fail Fast, Never Silently Clamp):**
   - **Single-Pass Trained Ceiling (`<= 362f` / `15.08s`):** Any unchained `num_frames > 362` OR any chained `overlap_frames + extension_frames > 362` MUST fail fast with HTTP `400` `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
   - **Continuous Chain-Run Ceiling (`<= 1,440f` / `60.0s`):** Any consecutive chain run (`C_start.num_frames + sum(C_i.continuation.extension_frames)`) exceeding `1,440` visible frames MUST fail fast with HTTP `400` `CHAIN_RUN_DURATION_EXCEEDED`.
4. **Live Route Parity (`web_api.py`):** Preserve live `POST /api/web/submit/scene` (used by `web/js/api-client.js` and FS-035 tests) AND register `POST /api/submissions/scene` as an exact alias routing to `svc.submit_custom_scene(body)`.
5. **Backward Compatibility & Untouched Subsystems:**
   - **Untouched:** `Seed Bank Montage` UI/prompting (`kcMontageComposerWrap`, `compile_episode_prompts`), Character Swap (`platodoom/character_swap.py`, `/swap/*`, `/api/web/submit/swap`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`), `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`.
   - **Legacy Manifest Compatibility:** `validate_episode_manifest` continues accepting legacy Seed Bank Montage frame counts `(56, 73, 90, 107)` alongside canonical presets `(124, 243, 362)`, and defaults missing `frame_role -> "reference"`, `keyframe_time_sec -> None`, `chain_from_previous -> False`, `continuation -> None`.
   - **Existing Notebook Test Compatibility:** `tests/test_fs028_visual_styles_and_zero_lora.py` and `tests/test_fs035_social_full_parity.py` AST-extract `build_realism_production_graph` (`Episode_Engine` Cell 5) and `build_episode_clip_graph` (`Episode_Batch` Cell 5) and call them with legacy signatures expecting a `dict` return (`graph`) with node IDs `"6"`, `"7"`, `"8"`, `"9"`, `"17"`, `"18"` and global `VIDEO_VAE_FILE`. Preserve those exact single-clip signatures & return types (adding only optional kwargs + fallback `ACTIVE_VIDEO_VAE_FILE = globals().get("ACTIVE_VIDEO_VAE_FILE") or VIDEO_VAE_FILE`), and introduce companion `build_*_segment_graph(...) -> tuple[dict, str]` functions for segment/chain orchestration.
   - **Explicit FS-035 Test Reconciliation:** Update `tests/test_fs035_social_full_parity.py` L392 (`lib["frame_options"] == [124, 243, 362]`) and L509/L529 (`num_frames: 243` instead of legacy `90`) to reflect FS-036's canonical `{124, 243, 362}` Public `+ Create` preset contract while preserving every FS-035 parity assertion.

---

## 2. System Architecture & End-to-End Runtime Dataflow

### 2.1 High-Level Dataflow Diagram

```mermaid
flowchart TD
    subgraph LocalStudio["Local Studio: platodoom films (Custom Clip Builder)"]
        UI_CC["Custom Clip Composer & Draft Cards<br/>5s/10s/15s · Role (Ref/Start/Mid/End) · Chain ON/OFF (&le;60s)"]
        API_CC["POST /api/channels/&lt;cid&gt;/clips/compile<br/>POST /api/channels/&lt;cid&gt;/reroll-clip"]
        EC["episode_compiler.py<br/>compile_single_custom_clip &amp; reroll_single_clip<br/>(agy-local | qwen3.8-27b | Verbatim &le;200ms)"]
        API_PUB["POST /api/channels/&lt;cid&gt;/episodes/publish<br/>films_colab.py: _align_manifest_for_target_profile"]
    end

    subgraph PublicWeb["Public TikTok-Style Website (+ Create)"]
        WEB_UI["web/js/create-deck.js + api-client.js<br/>5s/10s/15s Pills · Role (Ref/Start/Mid/End) · Zero Chaining"]
        WEB_API["platodoom/web_api.py<br/>POST /api/web/submit/scene &amp; /api/submissions/scene<br/>(Rejects chain_from_previous / multi-clip -> 400)"]
        GEM["platodoom/gemini_compiler.py<br/>compile_website_custom_scene_submission<br/>(Delegates to compile_single_custom_clip gemini)"]
    end

    subgraph DomainCore["Shared Domain & Validation Core"]
        CH["platodoom/channels.py<br/>Frame Grid &amp; Ceilings (&le;362f, &le;1440f)<br/>compute_visual_slot_layout (&lt;Picture 1..K&gt; vs &lt;Subject 1..S&gt;)<br/>validate_clip_frame_roles · validate_shot_timecodes<br/>format_ref2va_prompt · validate_ref2va_prompt<br/>partition_episode_render_segments · validate_episode_manifest"]
        VS["platodoom/visual_styles.py<br/>Keyframe Auto Retention (fully_preserved)<br/>&amp; Keyframe Explanations"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://&lt;bucket&gt;/)"]
        GCS_STUDIO["channels/&lt;cid&gt;/episodes/&lt;ep_id&gt;/<br/>episode.json · clip_NN.mp4 · chain_SS_to_EE.mp4"]
        GCS_SOCIAL["platodoomsocial/&lt;YYYY-MM-DD&gt;/&lt;ep_id&gt;/<br/>metadata.json · episode.json · clip_01.mp4<br/>+ platodoomsocial/queue/&lt;job_id&gt;.json"]
        GCS_FEED["feeds/catalog.json + Web Delivery Packaging<br/>(master_*.mp4, web_*.mp4, poster_*.jpg, video_meta.json)"]
    end

    subgraph Colab["Colab GPU Renderers (Engine · Turbo8 · Episode Batch)"]
        C12["Cell 1-2: VRAM Gate (&ge;21 GiB)<br/>Clone ComfyUI-Minimax-H3-Continuation<br/>Dual Kernel Probe (int8_convrot &amp; w6a8)<br/>3-Tier Precision Matrix + VAE Selection"]
        C34["Cell 3-4: Conditional HF Download<br/>Startup /object_info/&lt;node&gt; Probe (All Required Nodes)"]
        C5_PRE["Cell 5 Pre-Flight: partition_episode_render_segments<br/>Host-RAM Gate (&lt;64 GiB + 768p + &gt;720f chain -> Fail Fast)"]
        C5_RUN["Cell 5 Render Loop: GCS Segment Crash-Resume<br/>Single-Clip or Native Single-Graph Chained Continuation<br/>MiniMaxH3AddGuide + Conditional MiniMaxH3ContextWindows<br/>Dynamic SaveVideo + Bounded 5-Retry Poll + Lease Heartbeat"]
        C6["Segment-Aware stitch_episode_with_music_bed<br/>(Acrossfade strictly on unchained segment boundaries)<br/>CRT Watermark + package_and_publish_web_delivery"]
    end

    UI_CC --> API_CC --> EC --> CH
    EC --> VS
    UI_CC --> API_PUB --> CH --> GCS_STUDIO
    WEB_UI --> WEB_API --> CH
    WEB_API --> GEM --> EC
    GEM --> GCS_SOCIAL
    GCS_STUDIO --> C12
    GCS_SOCIAL --> C12
    C12 --> C34 --> C5_PRE --> C5_RUN --> C6 --> GCS_FEED
```

### 2.2 Canonical Temporal Grid & Chaining Math (Single Source of Truth)

MiniMax-H3 Visual VAE (`vae_clip_length = 17`, `vae_token_drop = 3`, `FRAME_PER_TOKEN = (1, 4, 4, 4, 4)`) and 40 Hz stereo Audio VAE:
- Unchained frame count `N = 17k + 5`, `T_video = 5k + 2`, `T_audio = round(N * 40 / 24)`.
- Chained pass window `W = overlap_frames + extension_frames` (`overlap_frames = 22 = 17*1 + 5`, `extension_frames = 17m`), strictly enforcing `W <= 362`.

| Preset | `num_frames` | Unchained Visible `duration_sec` | Default Middle Keyframe (Unchained) | Chained `overlap_frames` | Chained `extension_frames` | Chained `window_frames` | Chained Visible `duration_sec` | Default Middle Keyframe (Chained) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`5s`** *(default)* | `124` | `5.0` | `2.5` | `22` | `119` | `141` | `4.96` | `2.5` |
| **`10s`** | `243` | `10.12` | `5.0` | `22` | `238` | `260` | `9.92` | `5.0` |
| **`15s`** *(max)* | `362` | `15.08` | `7.5` | `22` | `340` | `362` | `14.17` | `7.0` |

### 2.3 Canonical External Data Contracts

#### A. Per-Reference Visual Entry (`clip.references[i]`)
```json
{
  "picture_slot": 1,
  "kind": "person | prop | weapon | vehicle | set | style",
  "category": "people | assets | sets | scenes | styles",
  "retention_mode": "auto | fully_preserved | partially_preserved | attribute_transfer | weak_reference",
  "frame_role": "reference | start_frame | middle_frame | end_frame",
  "keyframe_time_sec": null
}
```
- `frame_role`: optional on input, normalized on output; default `"reference"`. Locked to `"reference"` when `kind == "style"` (`INVALID_STYLE_FRAME_ROLE`).
- `keyframe_time_sec`: float rounded to 2 decimals strictly within `[0.5, visible_duration_sec - 0.5]` when `frame_role == "middle_frame"` (auto-defaults to clip midpoint if omitted); strictly `null` for all other roles (`INVALID_KEYFRAME_TIMESTAMP`).

#### B. Per-Clip Entry (`episode.json -> clips[i]`)
```json
{
  "clip_index": 2,
  "num_frames": 362,
  "duration_sec": 14.17,
  "fps": 24,
  "chain_from_previous": true,
  "continuation": {
    "overlap_frames": 22,
    "extension_frames": 340,
    "window_frames": 362
  },
  "prompt": "...",
  "references": ["..."],
  "voice_references": ["..."]
}
```
- `chain_from_previous`: boolean, default `false`. Unconditionally `false` on Clip #1 (`INVALID_CHAIN_ON_FIRST_CLIP`), on non-`custom_clip_builder` episodes, and on public `+ Create` (`PUBLIC_CHAINING_NOT_SUPPORTED`).
- `continuation`: `null` when `chain_from_previous == false`; exact `{overlap_frames: 22, extension_frames, window_frames}` dict when `chain_from_previous == true`.
- `duration_sec`: validated against effective visible duration (`clip_duration_for_frames(continuation["extension_frames"])` when chained, else `clip_duration_for_frames(num_frames)`).

#### C. Render Segment Descriptor (Derived Deterministically — Never Stored Redundantly)
```json
{
  "kind": "single | chain",
  "start_clip_index": 1,
  "end_clip_index": 2,
  "clip_indices": [1, 2],
  "clips": ["<clip 1>", "<clip 2>"],
  "total_visible_frames": 243,
  "checkpoint_filename": "chain_01_to_02.mp4",
  "draft_checkpoint_filename": "draft_chain_01_to_02.mp4"
}
```
- Unchained clip `i`: `checkpoint_filename = f"clip_{i:02d}.mp4"`, `draft_checkpoint_filename = f"draft_clip_{i:02d}.mp4"`.
- Chained run `s..e`: `checkpoint_filename = f"chain_{s:02d}_to_{e:02d}.mp4"`, `draft_checkpoint_filename = f"draft_chain_{s:02d}_to_{e:02d}.mp4"`.

---

## 3. Discrete Modules & Exact Function Responsibilities

### Module 1: `platodoom/channels.py` (Authoritative Domain Core & Manifest Validator)

#### 1.1 New & Updated Constants
- `CANONICAL_CLIP_NUM_FRAMES: Tuple[int, ...] = (124, 243, 362)`
- `LEGACY_MONTAGE_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124)`
- `VALID_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124, 243, 362)`
- `MAX_CLIP_NUM_FRAMES: int = 362`
- `MAX_CHAIN_RUN_FRAMES: int = 1440`
- `CONTINUATION_OVERLAP_FRAMES: int = 22`
- `CHAIN_CONTINUATION_PRESETS: Dict[int, Dict[str, int]] = {124: {"overlap_frames": 22, "extension_frames": 119, "window_frames": 141}, 243: {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}, 362: {"overlap_frames": 22, "extension_frames": 340, "window_frames": 362}}`
- `VALID_FRAME_ROLES: Tuple[str, ...] = ("reference", "start_frame", "middle_frame", "end_frame")`
- `PINNED_KEYFRAME_ROLES: Tuple[str, ...] = ("start_frame", "middle_frame", "end_frame")`
- `KEYFRAME_EDGE_MARGIN_SEC: float = 0.5`
- `SHOT_END_MIN_REMAINING_SEC: float = 0.5`
- `_SUMMARY_TASK_PREFIX_RE`: generalize from `\[reference generation...\]` to match any leading bracket `^\s*\[(?:\s*(?:video\s+continuation|reference\s+generation|keyframe\s+completion|audio\s+reference)\s*(?:\+\s*(?:video\s+continuation|reference\s+generation|keyframe\s+completion|audio\s+reference)\s*)*)\]\s*` (case-insensitive).

#### 1.2 New Pure Helper Functions

| Function | Exact Signature | Exact Responsibility & I/O Contract |
|---|---|---|
| `validate_clip_num_frames` | `(raw_value: Any, *, allowed_frames: Sequence[int] = CANONICAL_CLIP_NUM_FRAMES, default: int = CLIP_NUM_FRAMES, allow_default_if_none: bool = True) -> int` | Strict fail-fast frame validator (zero silent snapping). If `None`/`""` and `allow_default_if_none`, returns `default`. Rejects `bool`/non-integer/NaN/inf with `INVALID_NUM_FRAMES` (`400`). **First** checks `n > MAX_CLIP_NUM_FRAMES` (`> 362`) -> raises `FilmsValidationError("CLIP_DURATION_EXCEEDS_TRAINED_LIMIT", status_code=400)`. Next checks `n not in allowed_frames` -> raises `FilmsValidationError("INVALID_NUM_FRAMES", status_code=400)`. |
| `resolve_clip_continuation` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, int]]` | Returns `None` if `not chain_from_previous`. If `chain_from_previous`: verifies `num_frames in CHAIN_CONTINUATION_PRESETS` (else raises `INVALID_NUM_FRAMES` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` if `> 362`). If `raw_continuation` is provided, checks `overlap_frames + extension_frames <= MAX_CLIP_NUM_FRAMES` and `window_frames <= MAX_CLIP_NUM_FRAMES` -> raises `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` (`400`) on any breach (e.g., `22 + 357 = 379`), and verifies exact match with preset `{overlap_frames: 22, extension_frames, window_frames}` (raises `INVALID_VIDEO_SPEC` on mismatch). Returns fresh dict `{overlap_frames, extension_frames, window_frames}`. |
| `effective_clip_visible_frames` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> int` | Returns `int(continuation["extension_frames"])` when `chain_from_previous` (resolving via `resolve_clip_continuation` if `continuation is None`), else `int(num_frames)`. |
| `effective_clip_visible_duration_sec` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> float` | Returns `clip_duration_for_frames(effective_clip_visible_frames(...))` (`5.0` / `10.12` / `15.08` unchained; `4.96` / `9.92` / `14.17` chained). |
| `default_middle_keyframe_sec` | `(num_frames: int, *, chain_from_previous: bool = False) -> float` | Deterministic 0.5s-grid midpoint: unchained `124 -> 2.5`, `243 -> 5.0`, `362 -> 7.5`; chained `124 (4.96s) -> 2.5`, `243 (9.92s) -> 5.0`, `362 (14.17s) -> 7.0`; general fallback `max(0.5, min(vis_dur - 0.5, round((vis_dur / 2.0) * 2.0) / 2.0))`. |
| `normalize_frame_role` | `(raw_role: Any, *, field_label: str = "frame_role") -> str` | Missing/`None`/`""` -> `"reference"`. Must match `VALID_FRAME_ROLES`, else raises `FilmsValidationError("INVALID_FRAME_ROLE", status_code=400)`. |
| `validate_clip_frame_roles` | `(visual_refs: Sequence[Mapping[str, Any]], *, visible_duration_sec: float, num_frames: int = CLIP_NUM_FRAMES, chain_from_previous: bool = False, clip_index: Optional[int] = None) -> List[Dict[str, Any]]` | Returns shallow-normalized list with `frame_role` & `keyframe_time_sec`. Enforces: (1) `kind == "style"` with `frame_role != "reference"` -> `INVALID_STYLE_FRAME_ROLE` (`400`); (2) at most 1 each of `start_frame`, `middle_frame`, `end_frame` -> `DUPLICATE_KEYFRAME_ROLE` (`400`); (3) `chain_from_previous and frame_role == "start_frame"` -> `CHAIN_START_FRAME_CONFLICT` (`400`); (4) `middle_frame`: auto-defaults `keyframe_time_sec` to `default_middle_keyframe_sec(...)` when `None`/`""`, else validates numeric float in `[0.5, visible_duration_sec - 0.5 + 1e-6]` -> `INVALID_KEYFRAME_TIMESTAMP` (`400`); (5) non-`middle_frame`: rejects non-null/non-empty `keyframe_time_sec` with `INVALID_KEYFRAME_TIMESTAMP` (`400`) and normalizes to `None`. |
| `compute_visual_slot_layout` | `(references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]` | **Single source of truth for independent `<Picture 1..K>` vs `<Subject 1..S>` numbering.** Assigns `picture_slot = 1..K` in exact attachment order; assigns sequential `subject_slot = 1..S` **ONLY** to entries with `normalize_frame_role(r.get("frame_role")) == "reference"`; pinned keyframes have `subject_slot = None`. Returns `{entries, pic_count, subject_count, pic_to_subject, subject_to_pic, keyframe_pic_slots, keyframe_slots_set, style_subject_slots, style_pic_slots}`. |
| `build_expected_summary_task_tags` | `(*, chain_from_previous: bool, has_normal_references: bool, has_keyframes: bool, has_voices: bool) -> List[str]` | Deterministic ordered tag list with zero duplicates: `["video continuation"]` (if chained) + `["reference generation"]` (if `has_normal_references` or neither continuation nor keyframes) + `["keyframe completion"]` (if `has_keyframes`) + `["audio reference"]` (if `has_voices`). Joined as `"[" + " + ".join(tags) + "]"`. |
| `validate_detailed_description_shot_timecodes` | `(detailed_description: str, *, visible_duration_sec: Optional[float] = None, clip_index: Optional[int] = None) -> List[Dict[str, Any]]` | Parses every `[Shot N]` marker in `detailed_description:`. Enforces: (1) first shot is `[Shot 1]` and MUST NOT carry `At ...` timestamp; (2) every subsequent `[Shot N]` (`N >= 2`) has strictly sequential `N = prev + 1` and exact `At MM:SS.mmm` (`MM` 2 digits, `SS` `00..59`, `mmm` 3 digits; malformed timecode like `At 1:5` or missing `At` on `[Shot 2]` fails); (3) timestamps strictly monotonically increasing (`t_N > t_{N-1}` and `t_2 > 0.0`); (4) if `visible_duration_sec is not None`, every `t_N` satisfies `t_N < visible_duration_sec` AND `visible_duration_sec - t_N >= 0.50 - 1e-6`. Any violation raises `FilmsValidationError("INVALID_SHOT_TIMECODE", status_code=400)`. Returns parsed shot descriptors `[{shot_index, time_sec, raw_timecode}]`. |
| `partition_episode_render_segments` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]` | Deterministically partitions clips `1..N` into ordered `single` (`clip_<NN>.mp4`) and maximal `chain` (`chain_<SS>_to_<EE>.mp4`) render segments. Rejects Clip #1 with `chain_from_previous == True` (`INVALID_CHAIN_ON_FIRST_CLIP`, `400`), rejects any single pass `> 362f` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, `400`), and rejects any continuous chain run `> 1,440` visible frames (`CHAIN_RUN_DURATION_EXCEEDED`, `400`). Identical algorithm mirrored in Colab notebooks. |

#### 1.3 Extensions to Existing Functions in `platodoom/channels.py`
1. **`normalize_voice_references(raw_voices, *, visual_references=())`:**
   - Compute `layout = compute_visual_slot_layout(visual_references)`.
   - Build `person_slots` and `person_slots_by_fid` strictly from normal person references (`frame_role == "reference"` and `kind == "person"`), mapping to their **independent `subject_slot` (`1..S`)** rather than raw `picture_slot` (`1..K`).
   - Validate explicit `raw_target_slot` against `1..S` (valid normal `subject_slot`s); if none match, bind to first unbound person `subject_slot` or fall back cleanly to `"narrator"`.
2. **`format_ref2va_prompt(..., chain_from_previous: bool = False, visible_duration_sec: Optional[float] = None)`:**
   - Compute `layout = compute_visual_slot_layout(refs_list)`.
   - Replace naive `<Picture k> -> <Subject k>` conversion in `_to_subject_tokens`:
     - If `k in layout["keyframe_slots_set"]`: **preserve `<Picture k>` verbatim!**
     - If `k in layout["pic_to_subject"]`: translate `<Picture k>` -> `<Subject {pic_to_subject[k]}>` in `summary`/`detailed_description`; preserve `<Subject s>` for `1 <= s <= S`.
     - Translate `<set_m>` / `<item_m>` strictly to their `subject_slot` among normal references.
   - Build `task_prefix = "[" + " + ".join(build_expected_summary_task_tags(...)) + "]"`.
   - `subject_definitions:`: iterate `layout["entries"]` in `picture_slot = 1..K` order:
     - Normal ref (`subject_slot = s`, `picture_slot = k`): preserve LLM line keyed by `subject_slot = s` (ensuring both `<Subject s>` and `<Picture k>` appear), or emit canonical default `<Subject s> is the ... in <Picture k>, ...`.
     - Pinned keyframe (`subject_slot = None`, `picture_slot = k`): preserve LLM standalone line matching `^<\s*Picture\s+{k}\s*>` (NEVER wrapped in `<Subject ...>`), or emit canonical default:
       - `start_frame`: `<Picture k> is the first frame of [Shot 1], establishing the opening framing, subject pose, and lighting.`
       - `middle_frame`: `<Picture k> is the keyframe of [Shot 1], establishing the mid-clip composition and spatial transition at {t:.1f}s.`
       - `end_frame`: `<Picture k> is the last frame of [Shot {last_shot}], establishing the concluding framing and destination state.`
     - Append `<Audio 1..M>` lines citing independent `<Subject s>`.
   - `retention_analysis:`: iterate `layout["entries"]` in `picture_slot = 1..K` order:
     - Normal ref: `<Subject s> (appears in {shot_list_str}): {locked_marker} - {expl}`.
     - Pinned keyframe: `<Picture k> ([Shot {shot_n}] {first frame|keyframe|last frame}): {locked_marker} - {expl}` (where `shot_n` is `1` for `start_frame`, LLM's or `1` for `middle_frame`, `last_shot` for `end_frame`).
     - Audio ref: `<Audio j>: reference - {expl}` (unchanged).
   - Zero-ghost safety net: ensure every `<Subject s>` is cited in `summary`/`detailed_description`, and every pinned `<Picture k>` is cited in `detailed_description` with its official anchor phrase (`the shot begins from <Picture s>`, `the shot's keyframe corresponds to <Picture m>`, `the shot ends on <Picture e>`) if absent.
3. **`validate_ref2va_prompt(..., chain_from_previous: bool = False, visible_duration_sec: Optional[float] = None)`:**
   - Compute `layout = compute_visual_slot_layout(refs_list)`.
   - Bounds checks:
     - Every `<Picture k>` in prompt: `1 <= k <= K` (`INVALID_PICTURE_SLOT`).
     - Every `<Subject s>` in prompt: `1 <= s <= S` (`INVALID_PICTURE_SLOT`; if `S == 0`, ANY `<Subject N>` fails fast).
     - Every `<Audio j>` in prompt: `1 <= j <= M` (`INVALID_AUDIO_SLOT`).
   - Exact bijection in `subject_definitions:`, `retention_analysis:`, and `summary:`/`detailed_description:`:
     - Normal ref `(s, k)`: MUST have line in `subject_definitions:` with `<Subject s>` AND `<Picture k>` (and not standalone `<Picture k>` head), MUST be cited in scene body, MUST have `<Subject s>` line in `retention_analysis:` with valid visual marker.
     - Pinned keyframe `k`: MUST have standalone line in `subject_definitions:` whose leading label is `<Picture k>` (`re.match(rf"^<\s*Picture\s+{k}\s*>\b", ln, re.I)`) — **note:** the prose *after* `<Picture k>` MAY validly cite `<Subject 1>` (as in FS-036 Template A: `<Picture 1> is the first frame of [Shot 1], showing <Subject 1>...`)! MUST NOT be defined by a `<Subject N>` line (`GHOST_REFERENCE_IMAGE` / `INVALID_REF2VA_SCHEMA`). MUST be cited via `<Picture k>` in `detailed_description:` (or scene body). MUST have `<Picture k>` head line in `retention_analysis:` with valid visual marker (`fully_preserved` allowed even under active stylization because `MiniMaxH3AddGuide` pixel-locks the keyframe!).
   - Dynamic `summary:` task-type bracket check: parse leading `[...]` tag list, split by `+`, reject duplicate tags, verify exact tag set equals `build_expected_summary_task_tags(...)` (`INVALID_REF2VA_SCHEMA`).
   - Call `validate_detailed_description_shot_timecodes(sections["detailed_description"], visible_duration_sec=visible_duration_sec, clip_index=clip_index)` -> enforces `INVALID_SHOT_TIMECODE`!
4. **`normalize_clip_picture_tokens` & `validate_picture_tokens`:**
   - Respect `layout["subject_count"]` (`S`) for `<Subject N>` bounds and never rewrite pinned `<Picture k>` tokens into `<Subject k>`.
5. **`validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None)`:**
   - Top-level `video_spec.num_frames`: validate via `validate_clip_num_frames(..., allowed_frames=VALID_CLIP_NUM_FRAMES)` (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, invalid -> `INVALID_VIDEO_SPEC` / `INVALID_NUM_FRAMES`).
   - Per clip `expected_idx = 1..clip_count`:
     - Validate `c_frames` via `validate_clip_num_frames(raw_clip.get("num_frames", num_frames), allowed_frames=VALID_CLIP_NUM_FRAMES)` (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
     - Parse `chain_from_previous = bool(raw_clip.get("chain_from_previous", False))`.
       - If `expected_idx == 1` and `chain_from_previous`: raise `INVALID_CHAIN_ON_FIRST_CLIP` (`400`).
       - If `chain_from_previous` and `episode_mode != "custom_clip_builder"`: raise `INVALID_CHAIN_MODE` (`400`).
     - Resolve `continuation = resolve_clip_continuation(c_frames, chain_from_previous=chain_from_previous, raw_continuation=raw_clip.get("continuation"))`.
     - Compute `expected_c_dur = effective_clip_visible_duration_sec(c_frames, chain_from_previous=chain_from_previous, continuation=continuation)`.
     - Compare `c_dur = float(raw_clip.get("duration_sec", expected_c_dur))` against `expected_c_dur` (`abs(c_dur - expected_c_dur) <= 0.35`, so chained `15s` at `14.17s` passes cleanly!).
     - Normalize and validate `norm_refs` including `frame_role` & `keyframe_time_sec` via `validate_clip_frame_roles(norm_refs, visible_duration_sec=expected_c_dur, num_frames=c_frames, chain_from_previous=chain_from_previous, clip_index=expected_idx)`.
     - Pass `chain_from_previous=chain_from_previous` and `visible_duration_sec=expected_c_dur` to `validate_ref2va_prompt`.
     - Emit `"chain_from_previous": chain_from_previous` and `"continuation": continuation` on `clip_out`.
   - After normalizing all clips: call `partition_episode_render_segments(normalized_clips)` to enforce the `<= 1,440f` continuous chain-run cap (`CHAIN_RUN_DURATION_EXCEEDED`).
   - Set `out_ep["zero_cross_clip_carryover"] = not any(c.get("chain_from_previous") for c in normalized_clips)`.

---

### Module 2: `platodoom/visual_styles.py` (Keyframe Retention & Explanation Support)

- **`resolve_effective_visual_retention(ref, visual_style)`:**
  - Read `frame_role = str(ref.get("frame_role") or "reference").strip().lower()`.
  - If `frame_role in ("start_frame", "middle_frame", "end_frame")`:
    - `auto_marker = "fully_preserved"` (pixel-locked keyframe via `MiniMaxH3AddGuide` per FS-036 §2.2.4).
    - Still respects explicit FS-030 manual `retention_mode` override when set (`mode != "auto"`).
    - Suppresses `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` conflict advisory when `is_manual` is `False` (Auto keyframe lock is intentional).
- **`build_default_retention_explanation(kind, marker, prov_info=None, is_stylized=False, *, frame_role="reference")`:**
  - Add optional keyword `frame_role: str = "reference"` (100% backward-compatible with all existing callers).
  - When `frame_role == "start_frame"`: returns concise positive explanation tailored to `marker` (e.g. for `fully_preserved`: `"matches the opening framing, lighting, and initial subject posture directly as the first frame."`).
  - When `frame_role == "middle_frame"`: `"anchors the mid-clip spatial layout, subject posture, and framing cleanly at the target keyframe timestamp."`
  - When `frame_role == "end_frame"`: `"resolves the concluding framing, environment, and final posture cleanly onto the final frame."`

---

### Module 3: `platodoom/episode_compiler.py` (All 4 Compilers: `agy-local`, `qwen3.8-27b`, `gemini`, Verbatim)

1. **`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`:**
   - Document independent `<Picture 1..K>` vs `<Subject 1..S>` numbering (`frame_role == "reference"` -> `<Subject s>` citing `<Picture k>`; pinned keyframes -> standalone `<Picture k>` lines with NO `<Subject>` wrapper).
   - Document official keyframe anchor phrases in `detailed_description:` (`the shot begins from <Picture s>`, `the shot's keyframe corresponds to <Picture m>`, `the shot ends on <Picture e>`).
   - Document `[Shot N] At MM:SS.mmm` multi-shot rules (no timestamp on `[Shot 1]`, strictly sequential monotonic timestamps strictly `< visible_duration_sec - 0.50s`, default `[Shot 1]` for smooth continuous action/bridges).
   - Document duration-proportional detail (`~350–500` words for multi-beat `10s`/`15s` clips) and continuation opening prose when `chain_from_previous = true`.
   - State explicitly: never write leading `[reference generation]` / `[video continuation]` / `[keyframe completion]` brackets in `summary` — the structural wrapper constructs the deterministic bracket.
2. **`_CLIP_ITEM_SCHEMA`:**
   - Expand `"num_frames": {"type": "integer", "enum": [56, 73, 90, 107, 124, 243, 362]}` so Gemini, `agy-local`, and `qwen3.8-27b` structured JSON outputs accept `243` (`10s`) and `362` (`15s`).
3. **`_format_ref_slot_for_llm(slot, r, *, visual_style=None, subject_slot=None)`:**
   - When `frame_role == "reference"`: use `s_ord = subject_slot if subject_slot is not None else slot`, formatting `- <Subject {s_ord}> (bound to <Picture {slot}>): ...`.
   - When `frame_role in ("start_frame", "middle_frame", "end_frame")`: format as standalone keyframe instruction, e.g.:
     - `start_frame`: `- <Picture {slot}> [PINNED START FRAME — standalone <Picture {slot}> line in subject_definitions & retention_analysis, NO <Subject> wrapper; anchor with "the shot begins from <Picture {slot}>"] {lock_clause}`
     - `middle_frame`: `- <Picture {slot}> [PINNED MIDDLE FRAME @ {t:.1f}s — standalone <Picture {slot}> line, NO <Subject> wrapper; anchor with "the shot's keyframe corresponds to <Picture {slot}>"] {lock_clause}`
     - `end_frame`: `- <Picture {slot}> [PINNED END FRAME — standalone <Picture {slot}> line, NO <Subject> wrapper; anchor with "the shot ends on <Picture {slot}>"] {lock_clause}`
4. **`_dialogue_word_pacing_hint(num_frames, *, chain_from_previous=False)`:**
   - Compute `vis_frames = effective_clip_visible_frames(num_frames, chain_from_previous=chain_from_previous)` and `vis_dur = clip_duration_for_frames(vis_frames)`.
   - Scale pacing linearly:
     - `<= 56f`: `~4-7 spoken words (1 short punchy line)`
     - `<= 73f`: `~6-10 spoken words (1 crisp line)`
     - `<= 90f`: `~8-13 spoken words (1 line or quick 2-beat exchange)`
     - `<= 107f`: `~10-16 spoken words (1-2 crisp lines)`
     - `<= 124f` (`5s`: `119–124f`): `~12-18 spoken words (1-2 crisp lines)`
     - `<= 243f` (`10s`: `238–243f`): `~22-34 spoken words (2-4 natural lines/exchanges)`
     - `<= 362f` (`15s`: `340–362f`): `~32-50 spoken words (3-6 natural lines/exchanges)`
5. **`_remap_episode_slots_to_clip_slots(...)`:**
   - When `clip_refs` contains any pinned keyframes (`frame_role != "reference"`), preserve `<Picture k>` tokens for pinned keyframe slots untouched and remap only normal reference slots onto their independent `subject_slot` (`1..S`) so Template A is never corrupted!
6. **`_build_clip_ref2va_prompt(..., chain_from_previous: bool = False, visible_duration_sec: Optional[float] = None)`:**
   - Forward `chain_from_previous` and `visible_duration_sec` to `format_ref2va_prompt` and `validate_ref2va_prompt`.
7. **`_normalize_single_clip_visual_references(visual_references, *, channel_id, visible_duration_sec, num_frames, chain_from_previous)`:**
   - Copy and validate `frame_role` and `keyframe_time_sec` via `validate_clip_frame_roles(...)` (rejecting `INVALID_STYLE_FRAME_ROLE`, `DUPLICATE_KEYFRAME_ROLE`, `CHAIN_START_FRAME_CONFLICT`, `INVALID_KEYFRAME_TIMESTAMP`, `INVALID_FRAME_ROLE`).
8. **`compile_single_custom_clip(...)`:**
   - New optional parameters (all backward-compatible defaults):
     - `chain_from_previous: bool = False`
     - `previous_clip: Optional[Mapping[str, Any]] = None`
     - `chain_run_prior_frames: int = 0`
     - `strict_canonical_frames: bool = True` (allows `{124, 243, 362}` on Custom Clip Builder & Public `+ Create`; fails fast `> 362` with `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, non-preset with `INVALID_NUM_FRAMES`).
   - Validation order (all fail fast BEFORE any LLM call!):
     1. `validate_clip_num_frames(num_frames, allowed_frames=CANONICAL_CLIP_NUM_FRAMES if strict_canonical_frames else VALID_CLIP_NUM_FRAMES)`
     2. If `c_idx == 1` and `chain_from_previous`: raise `INVALID_CHAIN_ON_FIRST_CLIP` (`400`).
     3. `continuation = resolve_clip_continuation(c_frames, chain_from_previous=chain_from_previous)`.
     4. If `chain_from_previous`: check `int(chain_run_prior_frames) + int(continuation["extension_frames"]) <= MAX_CHAIN_RUN_FRAMES` (`1,440`) -> else raise `CHAIN_RUN_DURATION_EXCEEDED` (`400`).
     5. Compute `visible_dur = effective_clip_visible_duration_sec(c_frames, chain_from_previous=chain_from_previous, continuation=continuation)`.
     6. `validate_clip_reference_caps(visual_references, voice_references)` + `_normalize_single_clip_visual_references(..., visible_duration_sec=visible_dur, num_frames=c_frames, chain_from_previous=chain_from_previous)`.
     7. `layout = compute_visual_slot_layout(bound_refs)` + `normalize_voice_references(voice_references, visual_references=bound_refs)`.
   - **Verbatim Fast Path (`<= 200 ms`, `0` LLM calls):**
     - Preserves user's exact text; ensures missing normal `<Subject s>` tags and pinned keyframe `<Picture k>` anchor clauses are cleanly bound; emits `[video continuation ...]` / `[keyframe completion]` in `summary:` via `_build_clip_ref2va_prompt(..., chain_from_previous=chain_from_previous, visible_duration_sec=visible_dur, verbatim=True)`.
   - **LLM Path (`agy-local`, `qwen3.8-27b`, `gemini` — strictly 1 LLM call):**
     - Passes exact slot table using `layout["entries"]` (distinguishing `<Subject s> (bound to <Picture k>)` vs standalone pinned `<Picture k>`).
     - When `chain_from_previous == True`: appends a `PRECEDING CLIP CONTINUITY CONTEXT (CLIP #{c_idx - 1})` block containing Clip `i-1`'s `detailed_description` (extracted via `parse_ref2va_sections` if 6-section, else `prompt`), `overall_soundscape`, visual reference names/kinds, and duration, instructing the compiler to open `[Shot 1]` continuously from Clip `i-1`'s ending pose/motion/lighting/ambience.
     - Passes effective visible duration `visible_dur` and max allowed shot timecode (`visible_dur - 0.50`) explicitly in the clip specification block.
     - Attaches `chain_from_previous`, `continuation`, and effective `duration_sec = visible_dur` to returned `clip_dict`.
9. **`_preserve_existing_clip_retention_modes`, `_build_reroll_compiler_prompt`, `reroll_single_clip`:**
   - Preserve `frame_role` and `keyframe_time_sec` alongside `retention_mode` during re-roll.
   - Replace `snap_clip_num_frames` on explicit `request.get("num_frames")` with `validate_clip_num_frames(..., allowed_frames=VALID_CLIP_NUM_FRAMES)` so `> 362` fails fast (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) on re-roll too!
   - When `target_idx >= 2` and target clip has `chain_from_previous == True`:
     - Extract `prev_clip = validated_draft["clips"][target_idx - 2]` and inject continuity context into `_build_reroll_compiler_prompt`.
     - Recompute `continuation` and effective `duration_sec` if `num_frames` changed, and re-validate entire draft (including `<= 1,440f` chain run ceiling via `validate_episode_manifest`).
10. **`reindex_custom_clips(clips)`:**
    - Renumber `clip_index = 1..N`.
    - For `new_idx == 1`: unconditionally set `clip["chain_from_previous"] = False`, `clip["continuation"] = None`, `clip["duration_sec"] = clip_duration_for_frames(clip["num_frames"])`.
    - Track cumulative continuous chain visible frames across `1..N`: if any chained clip pushes cumulative frames `> MAX_CHAIN_RUN_FRAMES` (`1,440`), flip `clip["chain_from_previous"] = False`, `clip["continuation"] = None`, `clip["duration_sec"] = clip_duration_for_frames(clip["num_frames"])`, starting a fresh unchained segment cleanly.

---

### Module 4: `platodoom/gemini_compiler.py` (Personal Gemini API Compiler for Public `+ Create`)

- **`_extract_visual_refs_from_submission(submission)`:**
  - Preserve `frame_role` and `keyframe_time_sec` on every extracted visual ref dict (locking `kind == "style"` to `frame_role = "reference"` after fail-fast check).
- **`compile_website_custom_scene_submission(store, submission, ...)`:**
  1. Fail fast with HTTP `400` `PUBLIC_CHAINING_NOT_SUPPORTED` if `submission.get("chain_from_previous")` is truthy, OR `isinstance(submission.get("clips"), list)` with `len > 1` or any clip having `chain_from_previous` truthy, OR `int(submission.get("clip_count") or 1) > 1`.
  2. Replace `VALID_CLIP_NUM_FRAMES` check with `validate_clip_num_frames(submission.get("num_frames"), allowed_frames=CANONICAL_CLIP_NUM_FRAMES)` (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, other invalid -> `INVALID_NUM_FRAMES`).
  3. Validate visual ref roles via `validate_clip_frame_roles(visual_refs, visible_duration_sec=clip_duration_for_frames(num_frames), num_frames=num_frames, chain_from_previous=False)`.
  4. Delegate to `compile_single_custom_clip(..., chain_from_previous=False, strict_canonical_frames=True, compiler_backend="gemini")`.
  5. Preserve FS-035 `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` output prefix and `validate_episode_manifest` / `validate_episode_assets_on_gcs` checks untouched.

---

### Module 5: `platodoom/films.py` (Local `platodoom films` Server & SPA UI)

#### 5.1 Backend Routes
- **`POST /api/channels/<cid>/clips/compile` (`L18607-18657`):**
  - Read raw `num_frames` WITHOUT truthy fallback (`body.get("num_frames")` if `"num_frames" in body and body.get("num_frames") not in (None, "")` else `124`) so `379`, `0`, or invalid values trigger fail-fast HTTP `400`.
  - Forward `chain_from_previous=bool(body.get("chain_from_previous", False))`, `previous_clip=body.get("previous_clip") if isinstance(body.get("previous_clip"), Mapping) else None`, `chain_run_prior_frames=int(body.get("chain_run_prior_frames") or 0)`, `strict_canonical_frames=True`.
- **`POST /api/channels/<cid>/reroll-clip` (`L19016-19081`):**
  - Already forwards full `body` to `reroll_single_clip`; verify HTTP `400` `FilmsValidationError` codes (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, `CHAIN_RUN_DURATION_EXCEEDED`, etc.) propagate verbatim.

#### 5.2 Embedded SPA Frontend (`{Custom Clip Builder}` ONLY — `Seed Bank Montage` & Character Swap UNTOUCHED)
1. **Separated Frame Presets & Chaining Helpers (JS):**
   - `KC_CUSTOM_FRAME_PRESETS = [{ frames: 124, label: "5s (124f)", sec: 5.0 }, { frames: 243, label: "10s (243f)", sec: 10.12 }, { frames: 362, label: "15s (362f)", sec: 15.08 }]` (used by `#ccFramesSelect` and Draft Clip Cards when `draft.episode_mode === "custom_clip_builder"`).
   - Keep `KC_FRAME_LADDER` (`56/73/90/107/124`) strictly for `Seed Bank Montage` Draft Clip Cards (`draft.episode_mode !== "custom_clip_builder"`).
   - `KC_CHAIN_CONTINUATION = { 124: { overlap_frames: 22, extension_frames: 119, window_frames: 141 }, 243: { overlap_frames: 22, extension_frames: 238, window_frames: 260 }, 362: { overlap_frames: 22, extension_frames: 340, window_frames: 362 } }`.
   - `kcVisibleFramesForClip(frames, chained)`, `kcVisibleDurationForClip(frames, chained)`, `kcDefaultMiddleSec(frames, chained)`, `kcComputeVisualSlotLayout(refs)`, `kcComputeTrailingChainFrames(clips)`, `kcComputeChainRunFramesIfEnabled(clips, clipArrIdx)`.
2. **Custom Clip Composer (`#kcCustomClipComposer`):**
   - `#ccFramesSelect`: ONLY 3 options (`124 -> "5s (124f)"`, `243 -> "10s (243f)"`, `362 -> "15s (362f)"`). Changing it updates untouched `middle_frame` timestamp to the new midpoint, clamps edited timestamps to `[0.5, visibleDur - 0.5]`, and re-checks the 60s chain cap.
   - Add `chainFromPrevious: false` to `kcState.customClip`.
   - Add `#ccChainLabel` / `#ccChainCheck` ("Chain from previous clip") in `.cc-controls-row`:
     - Hidden/disabled when `existingClips.length === 0` (Clip #1).
     - When `existingClips.length >= 1`: check `kcComputeTrailingChainFrames(existingClips) + KC_CHAIN_CONTINUATION[cc.frames].extension_frames <= 1440`. If `> 1440`: disable checkbox, force `cc.chainFromPrevious = false`, display concise `"Chain limit 60s reached — leave OFF for a fresh cut"` note.
     - Toggling Chain ON resets any `cc.visualRefs` item with `frame_role === "start_frame"` back to `"reference"` (`keyframe_time_sec = null`), disables `"start_frame"` option in chip role selects, and updates `middle_frame` bounds against chained visible duration.
     - After `compileAndAddCustomClip()` succeeds: reset `cc.chainFromPrevious = false` (alongside clearing `cc.visualRefs` / `cc.voiceRefs`).
   - Visual Reference Chips in `#ccSelectedSlotsStrip`:
     - Render `<Picture k>` + (`<Subject s>` if `frame_role === "reference"`, else role tag `START` / `MID` / `END`).
     - Render compact **Role** `<select class="cc-role-select">` (`Reference`, `Start Frame` [disabled when `cc.chainFromPrevious`], `Middle Frame`, `End Frame`). For `kind === "style"`, render fixed `Reference` badge (non-editable).
     - Selecting `start_frame`, `middle_frame`, or `end_frame` atomically resets any previous holder of that role to `"reference"` (`keyframe_time_sec = null`).
     - When `frame_role === "middle_frame"`: render compact numeric `<input type="number" class="cc-kf-time-input" step="0.5" min="0.5" max="...">` auto-filled with `kcDefaultMiddleSec(cc.frames, cc.chainFromPrevious)`.
   - `compileAndAddCustomClip()` payload adds:
     - `chain_from_previous: Boolean(cc.chainFromPrevious)`
     - `previous_clip: (cc.chainFromPrevious && existingClips.length > 0) ? existingClips[existingClips.length - 1] : null`
     - `chain_run_prior_frames: cc.chainFromPrevious ? kcComputeTrailingChainFrames(existingClips) : 0`
     - Each `visual_references[i]` includes `frame_role` and `keyframe_time_sec`.
3. **Draft Clip Cards, Reorder/Delete Cleanup & Runtime Advisory (`renderKcDraft`, `reindexKcDraftClips`):**
   - `reindexKcDraftClips()`:
     - Forces `clips[0].chain_from_previous = false; clips[0].continuation = null; clips[0].duration_sec = kcDurationForFrames(clips[0].num_frames);` (handles Move Up to #1 & Delete Clip #1).
     - Walks clips `1..N` enforcing `<= 1,440` cumulative visible frames per continuous chain run; any clip that would cross `1,440` resets cleanly to `chain_from_previous = false; continuation = null; duration_sec = kcDurationForFrames(clip.num_frames)`.
     - Zero nagging stale-chain warning badges or forced cascade re-rolls.
   - Custom-builder Draft Clip Cards (`draft.episode_mode === "custom_clip_builder"`):
     - Duration `<select>` uses `KC_CUSTOM_FRAME_PRESETS` (`5s/10s/15s`), updating `continuation`, `duration_sec`, clamping `middle_frame` timestamp, and running chain-cap reconciliation on change.
     - Clips `2..24` render editable `Chain from previous clip` toggle (disabled with 60s limit tooltip when enabling would push the merged continuous run `> 1,440f`; toggling ON resets any `start_frame` on that clip back to `"reference"` and sets `continuation` + chained `duration_sec`).
     - Visual reference pills on custom-builder cards expose the same Role `<select>` (locked on `style`, `Start Frame` disabled when chained) + `Middle Frame` timestamp input, and display `<Picture k>` + independent `<Subject s>` (or `START`/`MID`/`END`).
     - Arc strip & clip timecodes reflect effective visible durations (`continuation.extension_frames / 24.0` when chained) and show a subtle `CHAIN` pill on chained clips.
   - Duration-Weighted Colab Wall-Clock Advisory (`#kcColabWallClockWarn`):
     - Compute per-clip attention scale weight (`<= 124f -> 1.0`, `243f -> 3.47`, `362f -> 7.43` — or window-scaled for chained passes), estimating Hero 30-step (`~11m * sum(weight)`) and Turbo 8-step (`~0.85m * sum(weight)`). Show banner whenever `clips.length > 8` OR any clip has `num_frames > 124` OR any clip has `chain_from_previous === true`.
4. **Client-Side Prompt Guards & Mutators (`films.py` JS):**
   - `syncDraftPromptsForProfile`: generalize bracket match from `/^(\[reference generation[^\]]*\])\s*(.*)$/is` to `/^(\[[^\]]*\])\s*(.*)$/is` (and compute fallback prefix from clip's roles/chaining/voices).
   - `checkRef2vaTechnicalGuards`: use `kcComputeVisualSlotLayout(refs)` to check `<Picture 1..K>` and `<Subject 1..S>` bounds, exact bijection (normal refs -> `<Subject s>` + `<Picture k>`, pinned keyframes -> standalone `<Picture k>`), dynamic `summary:` tags (`video continuation`, `reference generation`, `keyframe completion`, `audio reference`), and `[Shot N] At MM:SS.mmm` sequential monotonic bounds strictly `< visibleDur - 0.50s`!
   - `updateClipRetentionLineInPlaceJS` & `recompactClipReferencesAndPrompt`: preserve `frame_role`, `keyframe_time_sec`, standalone `<Picture k>` lines, independent `<Subject 1..S>` numbering, and dynamic `[...]` summary brackets.

---

### Module 6: `platodoom/films_colab.py` (Colab Staging & Profile Alignment)

1. **`_align_manifest_for_target_profile(manifest, target_profile)` (`L1203-1248`):**
   - Generalize summary bracket regex on L1241 from `r"(?im)(^summary:\s*\n)(\[reference generation[^\]]*\][ \t]*)?"` to `r"(?im)(^summary:\s*\n)(\[[^\]]*\][ \t]*)?"` and compute fallback `ref_prefix` using `build_expected_summary_task_tags` from the clip's actual `chain_from_previous`, `references`, and `voice_references` so `r34l1sm` is inserted strictly AFTER `[video continuation + reference generation + keyframe completion + audio reference]` without corrupting it!
2. **`build_configured_batch_notebook_dict` & `stage_batch_colab_notebook` (`L2841-3115`):**
   - Change `precision` default from `"bf16"` to `"auto"`.
   - Expand allowed precision tuple from `("auto", "int8_convrot", "fp8_scaled", "bf16")` to `("auto", "int8_convrot", "fp8_scaled", "bf16", "w6a8")`.

---

### Module 7: `platodoom/web_api.py` (SSH Server Mac Public Web API)

1. **`WebApiHTTPHandler.do_POST` (`L2733`):**
   - Change `if route == "/api/web/submit/scene":` to `if route in ("/api/web/submit/scene", "/api/submissions/scene"):` so both live frontend and FS-036 canonical path invoke the exact same `svc.submit_custom_scene(body)` handler.
2. **`WebApiService.get_library` (`L1356`):**
   - Return `"frame_options": list(CANONICAL_CLIP_NUM_FRAMES)` (`[124, 243, 362]`).
   - Return `"frame_roles": [{"id": "reference", "label": "Reference"}, {"id": "start_frame", "label": "Start Frame"}, {"id": "middle_frame", "label": "Middle Frame"}, {"id": "end_frame", "label": "End Frame"}]`.
3. **`WebApiService._normalize_scene_submission_payload` (`L1569-1818`):**
   - **Public Chaining / Multi-Clip Rejection Gate (First):**
     - If `bool(payload.get("chain_from_previous"))`: raise `WebApiValidationError("PUBLIC_CHAINING_NOT_SUPPORTED", ..., status_code=400)`.
     - If `isinstance(payload.get("clips"), list)` and (`len(payload["clips"]) > 1` or any `isinstance(c, Mapping) and bool(c.get("chain_from_previous"))` for `c` in `payload["clips"]`): raise `WebApiValidationError("PUBLIC_CHAINING_NOT_SUPPORTED", ..., status_code=400)`.
     - If `payload.get("clip_count") not in (None, "")`: parse int; if `> 1`, raise `WebApiValidationError("PUBLIC_CHAINING_NOT_SUPPORTED", ..., status_code=400)`.
   - **Strict Canonical Frame Gate:**
     - Validate `payload.get("num_frames")` via `validate_clip_num_frames(..., allowed_frames=CANONICAL_CLIP_NUM_FRAMES, default=CLIP_NUM_FRAMES)` -> catches `FilmsValidationError` and re-raises `WebApiValidationError(exc.code, exc.message, status_code=400, details=exc.details)` so `> 362` returns HTTP `400` `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` and non-preset returns `INVALID_NUM_FRAMES`!
   - **Per-Image Bridging Role Gate:**
     - Validate `visual_refs` via `validate_clip_frame_roles(visual_refs, visible_duration_sec=clip_duration_for_frames(num_frames), num_frames=num_frames, chain_from_previous=False)` -> maps `INVALID_STYLE_FRAME_ROLE`, `DUPLICATE_KEYFRAME_ROLE`, `INVALID_KEYFRAME_TIMESTAMP`, `INVALID_FRAME_ROLE` to HTTP `400` `WebApiValidationError`.
   - Preserve FS-035 `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` prefix, `platodoomsocial/queue/` namespace, and `_dispatch_ondemand_orchestrator("episodes")` completely untouched.

---

### Module 8: `{Public TikTok-Style Website}` Frontend (`web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css`)

1. **`web/js/create-deck.js`:**
   - Replace `DEFAULT_FRAME_OPTIONS = [56, 73, 90, 107, 124]` with `DEFAULT_FRAME_OPTIONS = [124, 243, 362]` and exact preset metadata `[{ frames: 124, pill: '5s', label: '5s (124f)', visibleSec: 5.0, midpointSec: 2.5 }, { frames: 243, pill: '10s', label: '10s (243f)', visibleSec: 10.12, midpointSec: 5.0 }, { frames: 362, pill: '15s', label: '15s (362f)', visibleSec: 15.08, midpointSec: 7.5 }]`.
   - Replace `<select id="create-frames-select">` with a compact 3-button **`5s / 10s / 15s`** pill selector (`role="group"`, `id="create-frames-pills"`, buttons `data-action="scene-frames"` with `data-frames="124|243|362"`, `aria-pressed`). Default `124` (`5s`). Zero chaining UI anywhere in `web/`.
   - Switching duration preset updates any chip with `frame_role === 'middle_frame'`: if `!chip._middleTimeTouched`, updates `keyframe_time_sec` to new preset midpoint (`2.5` / `5.0` / `7.5`); otherwise clamps to `[0.5, visibleSec - 0.5]`.
   - On each visual chip in `_renderSelectedChipsHtml()`:
     - Keep slot badge (`P1..PK`) and retention selector (locked `TRANSFER` for style refs).
     - Add compact **Role** `<select class="chip-role-select" data-action="chip-role" data-path="...">` with options `Reference` (`reference`), `Start Frame` (`start_frame`), `Middle Frame` (`middle_frame`), `End Frame` (`end_frame`). For `isStyleReferenceItem(r)`: render fixed `<span class="chip-role-fixed">REF</span>` (locked to `reference`).
     - Selecting `start_frame`, `middle_frame`, or `end_frame` atomically resets any prior holder in `this.sceneDraft.visualRefs` back to `frame_role = 'reference'`, `keyframe_time_sec = null`, `_middleTimeTouched = false`.
     - When `r.frame_role === 'middle_frame'`: render `<input type="number" class="chip-keyframe-time-input" data-action="chip-keyframe-time" data-path="..." step="0.5" min="0.5" max="${maxSec}" value="${r.keyframe_time_sec}">` with unit suffix `s`.
   - Preserve all existing FS-035 controls (Visual Style, 3-Way Render Profile, Dialogue toggle + voice lock, Aspect Ratio, Metadata, Character Swap untouched, zero secrets).
2. **`web/js/api-client.js`:**
   - In `submitCustomScene`: for each `cleanVisuals` item, set `copy.frame_role = isStyle ? 'reference' : String(copy.frame_role || 'reference').trim().toLowerCase()`, set `copy.keyframe_time_sec = (copy.frame_role === 'middle_frame' && copy.keyframe_time_sec !== undefined && copy.keyframe_time_sec !== null && copy.keyframe_time_sec !== '') ? Number(copy.keyframe_time_sec) : null`, and delete client-only helper flags (`_middleTimeTouched`). Keep endpoint `'/api/web/submit/scene'` (live Server Mac route; server also aliases `'/api/submissions/scene'`).
3. **`web/css/create.css`:**
   - Add mobile-first styles for `.prod-frames-pills` (3-column grid matching `.prod-profile-seg`), `.chip-role-select`, `.chip-role-fixed`, and `.chip-keyframe-time-input` so chips wrap cleanly at `375px` mobile viewport width without horizontal overflow.

---

### Module 9: Colab Episode Notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`)

#### 9.1 Verified Authoritative ComfyUI Node Contracts (Ground Truth from Primary Source Code)

Every input key and 0-based output index below was verified directly against `Comfy-Org/ComfyUI` (`comfy_extras/nodes_minimax_h3.py`, `comfy_extras/nodes_context_windows.py`, `comfy/quant_ops.py`) and `ttulttul/ComfyUI-Minimax-H3-Continuation` (`continuation_nodes.py`):

| Node `class_type` | Exact Required & Used Inputs | Exact 0-Based Output Slots | Critical Invariants |
|---|---|---|---|
| `MiniMaxH3ReferenceToVideo` | `clip`, `vae`, `audio_vae`, `prompt`, `width`, `height`, `length` (INT or `[win, 1]`), `ref_image_size` (`"match"`/`"max"`), `ref_images.ref_image_0..`, `ref_audios.ref_audio_0..` | `0`: `positive` (`CONDITIONING`)<br/>`1`: `latent` (`LATENT`) | Attach ALL `1..K` visual refs (both `reference` and pinned keyframes) in exact 1-based slot order so Qwen3-VL sees every `<Picture k>`. On chained follow-ups, ignore output `[1]`! |
| `MiniMaxH3AddGuide` | `positive` (`CONDITIONING`), `latent` (`LATENT`), `frame_idx` (`INT`, `-9999..9999`), `vae` (`VAE`), `image` (`IMAGE`) | `0`: `positive` (`CONDITIONING`) | Built-in `_resize(..., "center")` performs Lanczos aspect-preserving center-crop automatically. On chained follow-ups, `latent` MUST be `[win_node, 0]` (NOT `[ref2va, 1]`), `middle_frame` uses `frame_idx = 22 + round(t*24)` (`>= 34 >= 22`), `end_frame` uses `frame_idx = -1`. |
| `MiniMaxH3ContextWindows` | `model` (`MODEL`), `context_length` (`124`), `context_overlap` (`39`), `fuse_method` (`"pyramid"`), `freenoise` (`True`), `split_conds_to_windows` (`False`) | `0`: `model` (`MODEL`) | **`split_conds_to_windows` is non-optional in ComfyUI V3 schema — ALWAYS include `False`!** Emit ONLY when `vram_gb < 70.0` AND `pass_window_frames > 141`. Never wire onto `<= 141f` passes. |
| `MiniMaxH3GuidedContinuationWindow` | `previous_av_latent` (`LATENT`), `overlap_frames` (`22`), `extension_frames` (`119 \| 238 \| 340`) | `0`: `latent` (fresh AV target)<br/>`1`: `window_length` (`INT`)<br/>`2`: `overlap_video_tokens` (`INT`)<br/>`3`: `overlap_audio_tokens` (`INT`)<br/>`4`: `transition_video_tokens` (`0`)<br/>`5`: `transition_audio_tokens` (`0`) | Allocates fresh zero AV target aligned to the global 40 Hz audio timeline. |
| `MiniMaxH3LatentTailGuide` | `positive` (`CONDITIONING`), `previous_av_latent` (`LATENT`), `target_av_latent` (`[win, 0]`), `overlap_video_tokens` (`[win, 2]`), `overlap_audio_tokens` (`[win, 3]`) | `0`: `positive` (`CONDITIONING`) | MUST sit on the active conditioning edge into `BasicGuider`. Rejects any guide inside `[0, 22)` (prevented by `CHAIN_START_FRAME_CONFLICT` and `+22` offset on `middle_frame`). |
| `MiniMaxH3AppendContinuation` | `previous_av_latent` (`LATENT`), `sampled_window` (`[sampler, 0]`), `overlap_video_tokens` (`[win, 2]`), `overlap_audio_tokens` (`[win, 3]`), `transition_video_tokens` (`[win, 4]`), `transition_audio_tokens` (`[win, 5]`) | `0`: `latent` (cumulative extended AV latent)<br/>`1`: `total_length` (`INT`) | Trims hidden 22-frame overlap cleanly using global 40 Hz audio boundary math (zero AV drift). |

#### 9.2 Cell-by-Cell Architecture Across All Three Episode Notebooks

1. **Cell 1 (`@param` + Hardware Telemetry & Hard `< 21 GiB` VRAM Gate):**
   - Change `PRECISION` param in all 3 notebooks to:
     `PRECISION = "auto"  #@param ["auto", "bf16", "int8_convrot", "fp8_scaled", "w6a8"]`
   - Keep `VRAM_GB < 21.0` (`vram_gb < 21.0`) hard fail-fast `RuntimeError`.
   - Record `VRAM_GB` (with `vram_gb = VRAM_GB` alias) and `RAM_GB = psutil.virtual_memory().total / (1024 ** 3)` (`ram_gb = RAM_GB`).
   - Remove the buggy `vram_gb < 38.0` -> `fp8_scaled` (which loaded 40.2 GB `bf16` on A100-40GB!). Defer `ACTIVE_PRECISION` & `ACTIVE_VIDEO_VAE_FILE` resolution to Cell 2 after cloning ComfyUI and probing kernels.
2. **Cell 2 (`ComfyUI-Minimax-H3-Continuation` Install + Independent `int8_convrot` & `w6a8` Probe + 3-Tier Precision Matrix):**
   - Clone/update `https://github.com/ttulttul/ComfyUI-Minimax-H3-Continuation.git` into `/content/ComfyUI/custom_nodes/ComfyUI-Minimax-H3-Continuation` and verify `continuation_nodes.py` exists.
   - Define `probe_minimax_quant_kernels(comfy_dir: str = COMFY_DIR) -> dict`:
     - Verifies `torch.cuda.get_device_capability(0)[0] >= 8` (`sm >= 8.0`).
     - Imports `comfy_kitchen` and verifies CUDA backend availability (`list_backends()["cuda"]["available"]`).
     - **Independent `int8_convrot_ok`:** `sm >= 8.0` AND `cuda_avail` AND (`hasattr(ck, "quantize_per_tensor_int8")` or `hasattr(ck, "scaled_mm")` or `hasattr(ck, "apply_int8_linear")` or real non-stub `TensorWiseINT8Layout` in `comfy_kitchen.tensor` + `"int8_tensorwise"` in `comfy.quant_ops.QUANT_ALGOS`).
     - **Independent `w6a8_ok`:** `sm >= 8.0` AND `cuda_avail` AND `"w6a8_int8"` in `comfy.quant_ops.QUANT_ALGOS` AND `AsymW4A8Int8Layout` importable from `comfy_kitchen.tensor` (`getattr(AsymW4A8Int8Layout, "__module__", "").startswith("comfy_kitchen")` so ComfyUI's fallback dummy stub NEVER produces a false positive).
   - Define `resolve_minimax_precision_and_vae(requested_precision: str, vram_gb: float, kernel_probe: dict) -> dict`:
     - `< 21.0 GiB` -> `raise RuntimeError(...)`
     - `"auto"`:
       - `>= 70.0 GiB` -> `precision="bf16"`, `video_vae="vae/minimax_h3_video_vae_fp16.safetensors"`, `context_windows_for_long=False`
       - `35.0 <= vram_gb < 70.0` -> `int8_convrot` + `video_vae_int8_convrot` if `kernel_probe["int8_convrot_ok"]`, else deterministic fallback `fp8_scaled` + `video_vae_fp16`; `context_windows_for_long=True`
       - `21.0 <= vram_gb < 35.0` -> `w6a8` + (`video_vae_int8_convrot` if `int8_convrot_ok` else `video_vae_fp16`) if `kernel_probe["w6a8_ok"]`, else deterministic fallback `fp8_scaled` + `video_vae_fp16`; `context_windows_for_long=True`
     - Explicit `"bf16"` on `< 70.0 GiB`, explicit `"int8_convrot"` without `int8_convrot_ok`, or explicit `"w6a8"` without `w6a8_ok` -> fail fast with actionable `RuntimeError`.
   - Set `ACTIVE_PRECISION`, `ACTIVE_VIDEO_VAE_FILE`, `VIDEO_VAE_FILE = ACTIVE_VIDEO_VAE_FILE`, and print full probe + precision + VAE + Context Windows policy telemetry.
3. **Cell 3 (Conditional HF Downloads):**
   - `DIFFUSION_FILES` maps all 4 official pruned checkpoints (`bf16`, `int8_convrot`, `fp8_scaled`, `w6a8`).
   - `VIDEO_VAE_FILES` maps `fp16` and `int8_convrot`.
   - Download `ACTIVE_VIDEO_VAE_FILE` and `DIFFUSION_FILES[ACTIVE_PRECISION]`.
4. **Cell 4 (ComfyUI Startup `/object_info/<node>` Probe):**
   - Expand `REQUIRED_EPISODE_NODES` across all 3 notebooks to verify HTTP 200 `/object_info/<node>` for every required node, explicitly including:
     `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3ContextWindows`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler` (or `ManualSigmas` in Turbo8), `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`, `VAEDecodeAudio`, `CreateVideo`, `SaveVideo`.
   - Fail fast before rendering with exact missing node IDs if any probe fails.
5. **Cell 5 (Render Loop, Native Single-Graph Chaining, Host-RAM Gate & Segment Crash-Resume):**
   - Fix `ensure_realism_trigger_in_prompt` regex to match any leading `[...]` task bracket (`r"(?im)(^summary:\s*\n)(\[[^\]]*\][ \t]*)?"`).
   - Mirror `partition_episode_render_segments(clips)` + `resolve_clip_continuation(...)` + `should_enable_context_windows(pass_window_frames, vram_gb)` (`vram_gb < 70.0 and pass_window_frames > 141`).
   - Implement `check_host_ram_preflight(segments, *, width, height, ram_gb)`:
     - When `ram_gb < 64.0` and `min(width, height) >= 768`: fail fast with `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` (`RuntimeError` in Engine/Turbo8; `StructuralJobError` in Batch) if any chained segment has `total_visible_frames > 720`.
   - Keep existing single-clip graph builders (`build_realism_production_graph`, `build_turbo_clip_graph`, `build_episode_clip_graph`) backward-compatible (returning `graph` dict with optional `ref_guides=None`, `vram_gb=None` -> adds `MiniMaxH3AddGuide` and conditional `MiniMaxH3ContextWindows` cleanly without breaking `test_fs028`/`test_fs035`).
   - Add `build_realism_segment_graph`, `build_turbo_segment_graph`, `build_episode_segment_graph` returning `(graph, save_node_id)`:
     - Single unchained segment (`len(seg["clips"]) == 1`): delegates to single-clip builder and returns `(graph, "15")`.
     - Chained segment (`len(seg["clips"]) >= 2`): constructs ONE continuous native ComfyUI graph with shared loader/LoRA/SigmaShift + conditional `MiniMaxH3ContextWindows` node (wired ONLY to passes with `window_frames > 141` on `< 70 GiB`), sequential passes using `MiniMaxH3GuidedContinuationWindow` -> `MiniMaxH3ReferenceToVideo` -> optional `MiniMaxH3AddGuide` (`latent=[win, 0]`, `+22` offset on `middle_frame`, `-1` on `end_frame`) -> `MiniMaxH3LatentTailGuide` on active conditioning edge -> `BasicGuider` -> `SamplerCustomAdvanced` -> `MiniMaxH3AppendContinuation`, and ONE terminal `VAEDecode` + `VAEDecodeAudio` -> `CreateVideo` -> `SaveVideo` returning `(graph, save_node_id)`.
   - Update `submit_comfyui_clip` (Engine, Turbo8) & `submit_comfyui_clip_fenced` (Batch):
     - Accept optional `save_node_id: Optional[str] = None` (auto-discovered from `graph` where `class_type == "SaveVideo"` if omitted — zero hardcoded `"15"` dependency!).
     - Add bounded retry (up to `5` consecutive transient `URLError`/`TimeoutError`/`OSError`/`ConnectionError`/`HTTPException` errors with `min(10.0, 1.5 * err_count)` backoff) on `/history/{prompt_id}` polling; zero short per-clip timeout; `BatchLeaseHeartbeat` continues renewing lease continuously in Batch notebook and respects `heartbeat.is_cancelled` / `heartbeat.lease_lost` on every iteration and retry sleep.
   - Segment-level GCS crash-resume:
     - For each segment in `partition_episode_render_segments(clips)`: check GCS for `seg["checkpoint_filename"]` (`clip_<NN>.mp4` or `chain_<SS>_to_<EE>.mp4`, or `draft_*` in Turbo8). If present and passes `is_valid_rendered_clip` (`ffprobe`), skip segment cleanly. If absent/corrupt, render the full segment from `C_start` to `C_end` (NEVER silently degrading a chained clip into an unchained cut!) and upload its write-ahead checkpoint MP4 immediately upon completion.
6. **Segment-Aware Episode Assembly (Engine Cell 6, Batch Cell 5 `stitch_episode_with_music_bed`, Turbo8 Cell 5 concat):**
   - Derive ordered segment paths from `partition_episode_render_segments(episode.get("clips") or [])` (`[clip_01.mp4, chain_02_to_03.mp4, clip_04.mp4, ...]`).
   - Apply FFmpeg concatenation and `0.15s` audio `acrossfade` strictly across unchained segment boundaries (zero internal cuts/crossfades inside any chained MP4!).
   - Preserve external music sidechain ducking, CRT watermark, and `{Web Delivery Packaging}` (`package_and_publish_web_delivery` -> `web_<id>.mp4`, non-black `poster_<id>.jpg`, `video_meta.json`, atomic `feeds/catalog.json` update) completely intact.

---

## 4. Complete Error Code & Edge-Case Resolution Matrix

| Error Code | HTTP | Owning Module(s) | Exact Trigger & Behavior |
|---|---:|---|---|
| `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` | 400 | `channels.py`, `episode_compiler.py`, `gemini_compiler.py`, `web_api.py`, notebooks | `num_frames > 362` OR chained `overlap_frames + extension_frames > 362` (never silently clamped). |
| `INVALID_NUM_FRAMES` | 400 | `channels.py`, `episode_compiler.py`, `gemini_compiler.py`, `web_api.py` | Non-integer/bool/NaN or value `<= 362` outside allowed set (`{124, 243, 362}` on strict Studio Custom Builder & Public `+ Create`; `{56, 73, 90, 107, 124, 243, 362}` on manifest validation). |
| `CHAIN_RUN_DURATION_EXCEEDED` | 400 | `channels.py`, `episode_compiler.py`, `films.py` UI, notebooks | Continuous chain run `C_start + sum(extension_frames) > 1,440` visible frames (`> 60.0s`). |
| `INVALID_CHAIN_ON_FIRST_CLIP` | 400 | `channels.py`, `episode_compiler.py` | Clip #1 sets `chain_from_previous: true`. UI hides/disables on Clip #1 and auto-resets on Move Up / Delete #1. |
| `INVALID_CHAIN_MODE` | 400 | `channels.py` | `chain_from_previous: true` set on non-`custom_clip_builder` episode manifest. |
| `CHAIN_START_FRAME_CONFLICT` | 400 | `channels.py`, `episode_compiler.py` | Clip has both `chain_from_previous: true` AND an image with `frame_role == "start_frame"`. UI disables `Start Frame` when Chain ON and resets any existing `Start Frame` -> `Reference`. |
| `DUPLICATE_KEYFRAME_ROLE` | 400 | `channels.py`, `episode_compiler.py`, `web_api.py` | Clip assigns `> 1` `start_frame`, `> 1` `middle_frame`, or `> 1` `end_frame`. UI atomically swaps prior holder back to `Reference`. |
| `INVALID_STYLE_FRAME_ROLE` | 400 | `channels.py`, `episode_compiler.py`, `gemini_compiler.py`, `web_api.py` | Visual ref with `kind == "style"` assigned `start_frame` / `middle_frame` / `end_frame`. |
| `INVALID_FRAME_ROLE` | 400 | `channels.py`, `episode_compiler.py`, `web_api.py` | Unknown `frame_role` outside `{"reference", "start_frame", "middle_frame", "end_frame"}`. |
| `INVALID_KEYFRAME_TIMESTAMP` | 400 | `channels.py`, `episode_compiler.py`, `gemini_compiler.py`, `web_api.py` | `middle_frame` `keyframe_time_sec` outside `[0.5, visible_duration_sec - 0.5]`, non-numeric, OR non-null `keyframe_time_sec` provided on non-`middle_frame` role. |
| `INVALID_SHOT_TIMECODE` | 400 | `channels.py`, `films.py` JS | `[Shot 1]` carries timestamp, non-sequential `[Shot N]`, malformed `At MM:SS.mmm`, non-increasing timestamps, or `t_N >= visible_duration_sec - 0.50s`. |
| `PUBLIC_CHAINING_NOT_SUPPORTED` | 400 | `web_api.py`, `gemini_compiler.py` | Public `+ Create` (`POST /api/web/submit/scene` or `POST /api/submissions/scene`) supplies `chain_from_previous: true`, `clip_count > 1`, or `len(clips) > 1`. |
| `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` | Runtime / Structural | Colab Episode Notebooks Cell 5 | Machine host RAM `< 64.0 GiB` AND episode contains a `768p` (`min(w, h) >= 768`) continuous chain run `> 720` visible frames (`> 30.0s`). Fails fast at pre-flight before rendering. |

---

## 5. Dependency Graph & Phased Execution DAG

### 5.1 Module Dependency Graph

```mermaid
flowchart TD
    P1_VS["Phase 1A: platodoom/visual_styles.py<br/>Keyframe Auto Retention &amp; Explanations"]
    P1_CH["Phase 1B: platodoom/channels.py<br/>Frame Grid, Ceilings, Slot Layout,<br/>Keyframe/Chain/Timecode Validators,<br/>format/validate_ref2va_prompt,<br/>partition_episode_render_segments,<br/>validate_episode_manifest"]

    P2_EC["Phase 2A: platodoom/episode_compiler.py<br/>System Prompt, Schema Enum, Slot Formatting,<br/>compile_single_custom_clip, reroll_single_clip,<br/>reindex_custom_clips, Verbatim &le;200ms"]
    P2_FC["Phase 2B: platodoom/films_colab.py<br/>Summary Bracket Regex + w6a8/auto Precision"]

    P3_GEM["Phase 3A: platodoom/gemini_compiler.py<br/>Public Keyframe + 5s/10s/15s + Chain Ban"]
    P3_WEBAPI["Phase 3B: platodoom/web_api.py<br/>/api/submissions/scene Alias, Library Presets,<br/>Submission Normalization &amp; Fail-Fast Gates"]
    P3_FILMS["Phase 3C: platodoom/films.py<br/>Backend Routes + Custom Clip Builder UI +<br/>Draft Cards + JS Guards/Mutators"]
    P3_WEBUI["Phase 3D: web/js/create-deck.js,<br/>web/js/api-client.js, web/css/create.css<br/>5s/10s/15s Pills + Role Controls (Zero Chaining)"]

    P4_NB1["Phase 4A: notebooks/MiniMax_H3_Episode_Engine.ipynb"]
    P4_NB2["Phase 4B: notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"]
    P4_NB3["Phase 4C: notebooks/MiniMax_H3_Episode_Batch.ipynb"]

    P5_TESTS["Phase 5: Reconcile test_fs035 + Add test_fs036 Suite<br/>(Core, Compilers, Web API, Notebook AST/Graph/Probe/Stitcher)<br/>+ Full Regression pytest + node --check + Secret Audit"]
    P6_LIVE["Phase 6: Live Local Playwright Verification<br/>(FilmsLocalServer Studio + Seed Bank Regression +<br/>Server Mac web_api &amp; static web/ + Create; 0 Console Errors)<br/>+ Clean Shutdown &amp; Worktree Hygiene"]

    P1_VS --> P1_CH
    P1_CH --> P2_EC
    P1_CH --> P2_FC
    P2_EC --> P3_GEM
    P3_GEM --> P3_WEBAPI
    P1_CH --> P3_WEBAPI
    P2_EC --> P3_FILMS
    P1_CH --> P3_FILMS
    P3_WEBAPI --> P3_WEBUI
    P1_CH --> P4_NB1
    P1_CH --> P4_NB2
    P1_CH --> P4_NB3
    P2_FC --> P4_NB3
    P3_FILMS --> P5_TESTS
    P3_WEBAPI --> P5_TESTS
    P3_WEBUI --> P5_TESTS
    P4_NB1 --> P5_TESTS
    P4_NB2 --> P5_TESTS
    P4_NB3 --> P5_TESTS
    P5_TESTS --> P6_LIVE
```

### 5.2 Ordered Execution DAG for `architecture-implementer` (Sequential Barriers vs Parallel Batches)

| Phase | Mode | Targets | Exit Gate (Must Pass Before Next Phase) |
|---|---|---|---|
| **Phase 1: Domain Core** | Sequential (`visual_styles.py` -> `channels.py`) | `platodoom/visual_styles.py`, `platodoom/channels.py` | Quick Python unit probe verifying `CANONICAL_CLIP_NUM_FRAMES`, `resolve_clip_continuation`, `compute_visual_slot_layout` (Template A interleaved + pure keyframe `S=0`), `format_ref2va_prompt`, `validate_ref2va_prompt` (`INVALID_SHOT_TIMECODE`, dynamic `summary:` tags, bijection), `partition_episode_render_segments`, and `validate_episode_manifest`. |
| **Phase 2: Compilers & Staging** | Parallel (`episode_compiler.py` \|\| `films_colab.py`) | `platodoom/episode_compiler.py`, `platodoom/films_colab.py` | Existing `test_fs028_visual_styles_and_zero_lora.py`, `test_fs030_visual_retention_controls.py`, `test_fs031_per_clip_dialogue_controls.py` pass cleanly. |
| **Phase 3: Studio & Public Web** | Batch A: `gemini_compiler.py` -> `web_api.py` \|\| `films.py` <br/>Batch B: `web/js/api-client.js`, `web/js/create-deck.js`, `web/css/create.css` | `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/films.py`, `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css` | `node --check` passes on all `web/js/*.js` AND extracted embedded `<script>` from `platodoom/films.py` parses cleanly with `node --check`; zero leaked secrets in `web/`. |
| **Phase 4: Colab Episode Notebooks** | Parallel (all 3 notebooks share identical verified topology patterns) | `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` | All code cells in all 3 notebooks parse via `json.loads` + `ast.parse`; zero hardcoded secrets; `test_fs028` and `test_fs035` notebook graph tests pass without signature regression. |
| **Phase 5: Comprehensive Automated Verification** | Sequential | Update `tests/test_fs035_social_full_parity.py` (L392/L509/L529 for `{124, 243, 362}`); create `tests/test_fs036_long_clips_keyframes_chaining.py` | All suites pass with 0 failures: `pytest tests/test_fs036_long_clips_keyframes_chaining.py tests/test_fs028_visual_styles_and_zero_lora.py tests/test_fs030_visual_retention_controls.py tests/test_fs031_per_clip_dialogue_controls.py tests/test_fs032_part2_engine_native_sizing.py tests/test_fs033_wipe_and_metadata.py tests/test_fs034_studio_declutter_and_previews.py tests/test_fs035_social_full_parity.py tests/test_web_api.py tests/test_batch_architecture_and_ui.py tests/test_batch_storage_and_compiler.py`. |
| **Phase 6: Live Local Runtime & Playwright E2E Verification** | Sequential (Local Servers + Scoped Playwright MCP) | Boot live local `FilmsLocalServer` (`platodoom films`) AND live local Server Mac `web_api` + static `web/` server | Verify live in Chromium via Playwright (`0` console errors, `0` uncaught exceptions):<br/>1. Local `{Custom Clip Builder}`: `5s/10s/15s` options only, per-chip Role + atomic swap + Style lock + Middle Frame midpoint auto-update/clamp, Clip #1 Chain hidden/disabled, Clip #2 Chain default OFF -> toggle ON disables `Start Frame`, reset OFF after Add Clip, Move Up to #1 / Delete #1 resets Chain to OFF, `> 1,440f` disables Chain with 60s limit note, runtime advisory banner updates.<br/>2. Local `Seed Bank Montage` tab: unchanged legacy controls & zero visual/functional regressions.<br/>3. Public `+ Create` (`375×812` mobile viewport): `5s/10s/15s` pills, per-chip Role + Middle Frame timestamp, zero chaining controls, live submit to `/api/web/submit/scene` (and verified alias `/api/submissions/scene`).<br/>4. Close Playwright browser, shut down temporary servers, delete any `.playwright-mcp/` scratch artifacts, verify `git status` clean of untracked clutter. |

---

## 6. Objectively Measurable `{correct required outputs}` Checklist for `test_fs036_long_clips_keyframes_chaining.py`

The Stage 3 implementer's test suite MUST directly prove every requirement in FS-036 §5–§7:
1. **Frame Grid, Ceilings & Chaining Math (§7.1):**
   - `num_frames = 379` (and `480`) -> HTTP `400` `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` across `compile_single_custom_clip`, `reroll_single_clip`, `validate_episode_manifest`, `POST /api/web/submit/scene`, and `POST /api/submissions/scene`.
   - Chained `5s -> {22, 119, 141}` (`4.96s`), `10s -> {22, 238, 260}` (`9.92s`), `15s -> {22, 340, 362}` (`14.17s`); raw chained manifest with `22 + 357 = 379f` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
   - 4 chained `15s` clips (`362 + 3*340 = 1,382f <= 1,440f`) validate cleanly; 5th chained `15s` clip (`1,722f > 1,440f`) -> `CHAIN_RUN_DURATION_EXCEEDED`; inserting an unchained clip #5 starts a new chain run cleanly up to 24 clips.
2. **Official Ref2VA Grammar Across All 4 Compilers (`agy-local`, `qwen3.8-27b`, `gemini`, Verbatim) (§7.2):**
   - Interleaved Template A (`Slot 1 = start_frame`, `Slot 2 = person reference`, `Slot 3 = middle_frame`, `Slot 4 = end_frame`) validates with standalone `<Picture 1>/<Picture 3>/<Picture 4>`, `<Subject 1>` citing `<Picture 2>`, `[reference generation + keyframe completion]`, zero `(Sx)` in `retention_analysis:`, and official keyframe anchors.
   - Pure keyframe bridge (`S = 0`: `start_frame` `<Picture 1>` + `end_frame` `<Picture 2>`) validates cleanly with `[keyframe completion]` and zero `<Subject N>` tags.
   - Voice ref binding when Slot 1 is `start_frame` and Slot 2 is `person` maps `target_subject_slot == 1` (`<Subject 1>`), NOT `2`!
   - Template B chained `15s` clip validates cleanly at `14.17s` visible duration with `[video continuation + reference generation + keyframe completion + audio reference]`.
   - `[Shot 2] At 00:05.000` / `[Shot 3] At 00:10.500` on `15s` (`15.08s`) passes; `[Shot 1] At 00:00.000`, non-monotonic `[Shot 3] At 00:04.000`, `At 00:14.800` (`< 0.50s` remaining), and `At 00:16.000` (`>= 15.08s`) all fail fast with `INVALID_SHOT_TIMECODE`.
   - Verbatim compile latency `< 200 ms`; 24-clip episode validation latency `< 20 ms`.
3. **API & Role State Transitions (§7.3):**
   - All error codes (`INVALID_CHAIN_ON_FIRST_CLIP`, `CHAIN_START_FRAME_CONFLICT`, `DUPLICATE_KEYFRAME_ROLE`, `INVALID_STYLE_FRAME_ROLE`, `INVALID_KEYFRAME_TIMESTAMP`, `PUBLIC_CHAINING_NOT_SUPPORTED`) tested against live HTTP handlers (`FilmsLocalServer` + `WebApiHTTPHandler` on BOTH `/api/web/submit/scene` and `/api/submissions/scene`).
   - `reindex_custom_clips` resets `chain_from_previous` when moving/deleting into Clip #1 or crossing `1,440f`.
4. **Colab Notebook AST, Kernel Probe, Precision Matrix, Host-RAM Gate, Graph Topology, Poll Retry & Stitcher (§7.4 static + local execution proof):**
   - All 3 episode notebooks parse cleanly, clone `ComfyUI-Minimax-H3-Continuation`, and probe all required `/object_info/<node>` classes in Cell 4.
   - Executed Cell 2 probe + precision resolver proves: `< 21 GiB` hard fail; `24 GiB` L4 -> `w6a8` (or `fp8_scaled` fallback when `w6a8_ok=False`); `40 GiB` A100 -> `int8_convrot` (or `fp8_scaled` fallback when `int8_convrot_ok=False`, NEVER `bf16`!); `80 GiB` A100/H100 -> `bf16` + `video_vae_fp16` + Context Windows OFF.
   - Executed Cell 5 graph builders prove:
     - `MiniMaxH3ContextWindows` (including `split_conds_to_windows=False`) is ON iff `vram_gb < 70.0` AND `pass_window_frames > 141` (OFF for `124f` / `141f` and OFF on `80 GiB`).
     - Chained 2-clip + 3-clip segment graph wires `MiniMaxH3GuidedContinuationWindow` -> `MiniMaxH3ReferenceToVideo` -> `MiniMaxH3AddGuide` (`latent=[win, 0]`, `middle_frame` at `22 + round(t*24)`, `end_frame` at `-1`) -> `MiniMaxH3LatentTailGuide` on active conditioning edge into `BasicGuider` -> `SamplerCustomAdvanced` -> `MiniMaxH3AppendContinuation` -> single terminal `VAEDecode`/`VAEDecodeAudio`/`CreateVideo`/`SaveVideo`, returning dynamic `save_node_id`.
     - Host-RAM pre-flight gate raises `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` on `53 GiB` RAM + `768p` `> 720f` chain, passes on `83.5 GiB` RAM + `768p` `1,382f` chain, and passes on `53 GiB` RAM + `544×960` Turbo `1,382f` chain.
     - `submit_comfyui_clip` / `submit_comfyui_clip_fenced` recovers from 3 consecutive transient `/history/` errors, fails fast on 6th consecutive error, and resolves dynamic `save_node_id`.
     - Segment-level crash-resume skips verified `chain_01_to_02.mp4` and renders only `clip_03.mp4`; missing `chain_01_to_02.mp4` restarts cleanly from Clip #1.
     - Segment-aware `stitch_episode_with_music_bed` runs live `ffmpeg` against real synthesized segment MP4s (`chain_01_to_02.mp4` + `clip_03.mp4`) and verifies output `ffprobe` duration, stereo audio, and zero internal cuts inside chained segments.

