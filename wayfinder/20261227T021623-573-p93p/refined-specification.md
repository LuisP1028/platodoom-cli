# Refined Specification (Auto-Bridged Stage 1 for FS-042 Part 2 Run `20261227T021623-573-p93p`)

## Active FS-042 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3, Scoped Playwright on Stage 3 Only)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T021623-573-p93p/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261227T021623-573-p93p/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 2 pytest API/UI suites & live Playwright verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261227T021623-573-p93p` for human review and merge before running `scan-plan-implement-fs042-part3.mts`.

## FS-042 PART 2 OF 4 Governance, `{Custom Clip Builder}` UI/API Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero hardcoded arbitrary `24`-clip or `1,440f` (`60s`) UI ceilings; preserve fail-fast client + server validation; verify live in a real headless browser via Playwright.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Parts 3 & 4 Colab Notebooks Deferred):**
  - **IN SCOPE (`platodoom/films.py` + Part 2 verification suites):**
    1. **Remove Arbitrary `24`-Clip Cap in `{Custom Clip Builder}` UI & Routes (§3.1 #1, EC-01, EC-10):**
       - Remove `Max 24 Clips Reached`, `atMaxClips = curDraftLen >= 24`, `existingClips.length >= 24` guards, `/24 Clips` pill caps, and `1–24 Clips` copy across `{Custom Clip Builder}` HTML/JS/Python routes.
       - Display live dynamic counts cleanly (e.g., `Custom Clip Builder · 37 Clips`) without fixed denominator caps.
       - Ensure draft clip cards, timeline arc summary, and total runtime estimates remain responsive and cleanly scrollable at `30–100+` clips (zero fixed-width overflow or broken badge wrapping).
       - Keep `Seed Bank Montage` (`3..8` default single-LLM-pass montage bounds) and channel `default_clip_count` cleanly preserved without imposing any upper cap on `{Custom Clip Builder}`.
    2. **Remove `1`-Minute (`1,440f`) Continuous Chain Cap & Update `39f`/`51m` Presets (§2.1, §3.1 #2–#3, EC-01, EC-04, EC-05):**
       - Remove `KC_MAX_CHAIN_RUN_FRAMES = 1440`, `chainWouldExceedCap`, `chainDisabled`, and `> 1440` blocking logic from UI toggle gating, draft clip addition, clip duration edits, and drag/button reordering.
       - Update client-side continuation preset map from `22 / {119, 238, 340}` to exact **`39 / {102, 204, 306}`** (`window_frames = {141, 243, 345}`, net visible durations `4.25s`, `8.50s`, `12.75s`).
       - Display transparent chained net durations in duration selectors/badges whenever `Chain from previous clip` is ON (e.g., `5s (4.25s chained)`, `10s (8.50s chained)`, `15s (12.75s chained)`) while showing `5s`, `10s`, `15s` when OFF.
       - Update client-side `[Shot N]` cut timing validation/hints to **`1.625s` (`39f`) hidden overlap** and valid window **`[2.13s, window_duration_sec - 0.50s]`** (`[2.125s, window - 0.50s]`), and `Middle Frame` bounds to **`[0.5s, ext_visible_duration_sec - 0.5s]`**.
       - Preserve Clip #1 invariants: Clip #1 can never enable `chain_from_previous`; moving a chained clip to position #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`; new clips default `chain_from_previous` to OFF and reset to OFF after adding; `CHAIN_START_FRAME_CONFLICT` stays enforced (`start_frame` mutually exclusive with `chain_from_previous`, while `reference`/`middle_frame`/`end_frame` stay allowed); shared `C_start` seed synchronization across chained followers remains intact.
    3. **Zero Regressions Across Adjacent Studio Tabs:**
       - Leave `Reference Library`, `Channels Studio`, `Image Studio`, and `Voice Studio` tabs 100% intact and visually clean.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT re-architect `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, or `platodoom/films_colab.py` (Part 1); do NOT edit ANY `notebooks/*.ipynb` files (Parts 3 & 4), `platodoom/watermark.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `platodoom/bundle.py`, `bin/`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..041*.mts`, `.sandcastle/scan-plan-implement-fs042-part{1,3,4}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` edits and Part 2 verification suites.
- **Runtime Verification Hygiene:** Syntax-check ALL embedded JS in `platodoom/films.py` via `node --check`; write and pass `tests/test_fs042_part2_custom_clip_builder_ui.py` covering HTTP routes & UI state for `25+`/`40`-clip drafts, continuous chains past `60s` (`> 1,440f`), exact `39f`/`{102, 204, 306}` chained durations & labels, `[2.125s, window - 0.50s]` validation, Clip #1 auto-unchain on reorder/delete, and `Seed Bank Montage` preservation; re-run `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs034_studio_declutter_and_previews.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): (a) creating/loading a `28`-clip draft in `{Custom Clip Builder}` displays `Custom Clip Builder · 28 Clips` with zero `Max 24 Clips Reached` block and clean scrolling; (b) toggling `Chain from previous clip` ON across `8+` `15s` clips (`> 90s` continuous chain) succeeds with zero `60s`/`1,440f` cap disablement and displays `5s (4.25s chained)` / `10s (8.50s chained)` / `15s (12.75s chained)`; (c) moving a chained clip to position #1 auto-flips `chain_from_previous` OFF; and (d) `Channels Studio`, `Image Studio`, `Voice Studio`, and `Reference Library` tabs render cleanly. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Seed Specification (`functional_specification_042.md`)
# Functional Specification 042: Unlimited Variable-Length MiniMax-H3 Chaining via Official ComfyUI Latent-Space Relay Race & Removal of 1-Minute / 24-Clip Caps

**Document ID:** `functional_specification_042`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio `{Custom Clip Builder}`, Episode Manifest & Prompt Validators, Episode/Single-Clip Compilers, `{GCS Single Source of Truth}` Checkpoint & Batch Queue Schema, `{Direct Studio Notebook}` Engine & Turbo8, `{FIFO Batch Notebook}` Episode Batch, and Automated FFmpeg Assembly)  
**Builds On & Evolves:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture, Visual Styles & Base Zero-LoRA Routing)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (`{Public TikTok-Style Website}` `+ Create` Parity & On-Demand Colab Batch Rendering — **PLATODOOM WORLD `<= 15s` single-clip cap strictly preserved**)
- [functional_specification_036.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_036.md) (15-Second Native MiniMax-H3 Clips, Per-Image Keyframe Bridging & Latent-Tail Clip Chaining — **supersedes the `<= 1,440f` / `60.0s` continuous chain cap, `< 64 GiB` `720f` L4 host-RAM block, `22f` overlap, and monolithic single-graph chain execution**)
- [functional_specification_038.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_038.md) (Native Single-Pass Execution Without `MiniMaxH3ContextWindows`, Shared Chain Seed, Overlap-Aligned Chained Timelines, Reference Slot Integrity, Keyframe Pre-Crop, and Lossless FFmpeg 6.1.1 `amerge + pan` Audio Mastering — **all 7 remediations strictly preserved**)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Primary Sources Audited During Pre-Specification Research:**
- `Comfy-Org/ComfyUI` (`master`, audited through commit `a286ac2`):
  - `comfy_extras/nodes_lt.py` (`LTXVSeparateAVLatent` L978–1009 & `LTXVConcatAVLatent` L903–975 — docstrings explicitly declare multi-model AV `NestedTensor` support including MiniMax-H3)
  - `comfy_extras/nodes_lt_audio.py` (`LTXVAudioVAEDecode` L53–84 — unnormalized 32 kHz audio decode explicitly referenced by `MiniMaxH3AudioVAE.output_sample_rate`)
  - `comfy_extras/nodes_latent.py` (`LatentCut` L168–209 — 5D temporal `dim="t"` and 4D audio temporal `dim="x"` slicing via `torch.narrow`)
  - `nodes.py` (`SaveLatent` L510–564 & `LoadLatent` L565–602 — exact `float32` safetensors persistence with `latent_format_version_0` and `multiplier = 1.0`)
  - `comfy_extras/nodes_images.py` (`ImageFromBatch` L291–317 — exact frame-range slicing)
  - `comfy_extras/nodes_audio.py` (`TrimAudioDuration` L465–520, `SaveAudioAdvanced` L290–340 lossless FLAC, and `VAEDecodeAudio` L95–109 confirming independent per-call `std * 5.0` gain normalization)
  - `comfy_extras/nodes_video.py` (`CreateVideo` with optional `audio`, `SaveVideo`, `ConcatenateVideo`)
  - `comfy/ldm/minimax/vae.py` (`MiniMaxH3VideoVAE.decode_temporal` L597–605, L899–955 — 5-token chunk + 2-token overlap = 17f + 5f linear crossfade)
  - `comfy/ldm/minimax/audio_vae.py` (`MiniMaxH3AudioVAE` BigVGAN 32 kHz stereo vocoder, `hop_length = 800`, `40 Hz` latent rate, `output_sample_rate = 32000`)
  - `comfy/sd.py` (`VAE.decode` pre-allocated full-chain `float32` CPU RGB buffer L1430–1434; `MiniMaxH3AudioVAE` missing `extra_1d_channel` breaking tiled audio decode L548, L1159–1178, L1546–1565; `crop_input = True` open PR `#15972`)
  - `comfy_extras/nodes_minimax_h3.py`, `comfy_extras/nodes_context_windows.py`, `comfy/context_windows.py` (PR `#15439`, PR `#17425`, PR `#17993`, open PR `#17900`, open Issue `#15453`)
  - `server.py` (L1306–1315) & `main.py` (L449–460) (`POST /free` `free_memory=true` bug that implicitly triggers `unload_all_models()`, vs. `--cache-none` CLI flag in `comfy/cli_args.py`)
  - `execution.py` (`INPUT_TYPES()` refreshed per `POST /prompt` execution, enabling dynamic staging of `.latent` files into ComfyUI `input/` without server restart)
- `ttulttul/ComfyUI-Minimax-H3-Continuation` (Official Comfy Registry package `comfyui-minimax-h3-continuation`, `v0.6.3` @ `e1768d5`):
  - `continuation_nodes.py` (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `validate_h3_av_latent`, `audio_t_at_frame_boundary`), `README.md`, `docs/LEARNINGS.md`
- `docs.comfy.org/tutorials/video/minimax/minimax-h3` & `Comfy-Org/workflow_templates`

---

## 1. Executive Mandate, Research Synthesis & Architectural Decision (Choice A)

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements (`DO NOT CODE YET`):** This specification exhaustively defines the verified research findings, desired `{functionality}`, external ComfyUI/manifest/API/GCS/FFmpeg contracts, exact mathematical invariants, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper signatures, internal variable names, regexes, and mechanical diffs.
> 2. **Strict Zero-Hand-Rolled-ComfyUI-Code Mandate:** Rendering on Colab MUST use **ONLY** officially shipped `Comfy-Org/ComfyUI` core nodes paired with the existing Comfy Registry package `ttulttul/ComfyUI-Minimax-H3-Continuation` (`comfyui-minimax-h3-continuation`, already installed in all three episode notebooks). Zero custom ComfyUI nodes, zero custom diffusion/VAE math, and zero ComfyUI core monkey-patching are permitted.
> 3. **Arbitrary Caps Removed (Local Studio & Notebooks ONLY):**
>    - Remove the `1,440`-frame (`60.0s`) continuous chain ceiling (`MAX_CHAIN_RUN_FRAMES`) and remove the `< 64 GiB` `720`-frame (`30.0s`) L4 host-RAM block. Continuous chained runs of **any variable length** MUST execute in **`O(1)` constant CPU RAM (`<= 4.2 GiB` RGB peak) and `O(1)` constant GPU VRAM** on every supported GPU tier (`>= 21.0 GiB`: L4-24GB, A100-40GB, A100/H100-80GB).
>    - Remove the arbitrary `24`-clip episode cap (`MAX_EPISODE_CLIPS = 24`) from `{Custom Clip Builder}`, episode manifests, episode/single-clip compilers, batch queue records, all three episode notebooks, and automated FFmpeg assembly — supporting any `1..N` clip count cleanly.
> 4. **Preserved Hard Boundaries (Explicit Non-Goals):**
>    - **MiniMax-H3 Single-Pass Trained Ceiling (`<= 362f` / `15.08s`) Preserved:** Every individual sampling pass — unchained clip OR chained continuation window (`overlap_frames + extension_frames`) — MUST still strictly satisfy `<= 362` frames.
>    - **PLATODOOM WORLD (`{Public TikTok-Style Website}` `+ Create`) Locked to `<= 15s` Single Clip:** Public web submissions remain strictly single-clip (`clip_count == 1`, `num_frames in {124, 243, 362}`, `<= 15.08s`, `chain_from_previous == false`) to protect the shared Colab queue.
>    - **`Seed Bank Montage` & `Character Swap` Untouched:** `Seed Bank Montage` preserves its existing single-LLM-pass multi-clip montage bounds (`<= 8` default / existing behavior) and `Character Swap` preserves its existing `<= 15.0s` source-video swap cap.

### 1.1 Verified Pre-Specification Research Findings (Why the 1-Minute Cap Existed & Why Choice A Won)

Our read-only primary-source investigation audited `Comfy-Org/ComfyUI`, `docs.comfy.org`, `Comfy-Org/workflow_templates`, and `ttulttul/ComfyUI-Minimax-H3-Continuation`, proving:

1. **Root Cause of the 1-Minute Cap (Monolithic Final `VAEDecode` CPU RAM Wall, Not Sampling VRAM):**
   - Sampling VRAM per clip is already `O(1)` because each continuation pass samples at most `<= 362` frames.
   - However, executing an entire chained run inside **one monolithic ComfyUI graph** forces ComfyUI (`comfy/sd.py:1430-1434`, `comfy/ldm/minimax/vae.py:903-907`) to pre-allocate one contiguous `float32` CPU RGB buffer `[1, 3, total_frames, H, W]` at final `VAEDecode`: **`11.8125 MiB/frame`** at `768×1344` → **`16.53 GiB` at 60s**, **`33.20 GiB` at 2 min**, **`49.87 GiB` at 3 min**, **`99.68 GiB` at 6 min**, and **`166.16 GiB` at 10 min** (OOM-killing Colab A100-40GB `83.5 GiB` RAM past ~1 min, L4 `53 GiB` RAM past ~30s, and even A100-80GB `167 GiB` RAM by 10 min).
   - Compounding this, ComfyUI's active-workflow cache retained `O(N²)` intermediate concatenated cumulative latents across hops (`~12.2 GiB` by 6 min), and monolithic execution offered **zero mid-chain crash-resume** (losing hours of GPU work on any Colab disconnect).

2. **Evaluation of Official ComfyUI Alternatives & Selection of Choice A:**

| Evaluated Official Path | Official Support Status | Verdict | Empirically Verified Architectural Rationale |
|---|---|---|---|
| **Choice A (SELECTED): Latent-Space Relay Race** (`Comfy-Org/ComfyUI` core latent/video/audio nodes + existing Comfy Registry `ttulttul/ComfyUI-Minimax-H3-Continuation` 3 nodes) | **100% Official ComfyUI Core + existing Comfy Registry pack** *(0 hand-rolled nodes)* | **SELECTED (`{sufficient}`)** | Every required latent/slice/save/load/audio/video node already exists natively in ComfyUI core (`LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`). Achieves **`O(1)` constant RAM (`<= 4.2 GiB`)**, **zero VAE round-trip burn**, **bit-for-bit Video VAE seam parity**, **zero audio gain jumps**, **zero lip-sync drift across `1..∞` clips**, and **full per-clip GCS crash-resume + mid-chain re-roll**. |
| **Choice B (Rejected): Pixel/Audio-Space Relay Race via `MiniMaxH3AddGuide`** | 100% Pure `Comfy-Org/ComfyUI` Core *(no Registry packs)* | Rejected | Gives `O(1)` RAM and unlimited length, **but** forces a full Video+Audio VAE decode/encode round-trip on every clip boundary. Official `docs.comfy.org` explicitly warns this causes compounding generational burn (faces soften first; accelerated under 8-step Turbo), lacks authoritative 5-frame Video VAE seam blending, and requires lossless PNG+FLAC intermediates plus `39f` overlap to dodge unfixed PR `#15972` audio cropping. |
| **Pure-Core Masked Latent Inpaint (`SetLatentNoiseMask`)** | Core primitives exist; workflow unvalidated | Rejected | Unvalidated upstream for standalone relay without a joint multi-window finish; high risk of binary-mask seam flashing and brittle 5D/4D mask construction. |
| **`MiniMaxH3ContextWindows` (`sequential_steps` / `carry_frames`, PR `#17993`)** | 100% Pure `Comfy-Org/ComfyUI` Core | Rejected (`{insufficient}`) | Still allocates full-length `[1,3,T,H,W]` CPU RAM in monolithic `VAEDecode` (OOMs `> 60s` at `768p`), hard-caps at `3,600` frames (`150s`), breaks variable-length multi-clip Ref2VA prompts/refs via uniform center-ratio conditioning splits (`ERR-01` from FS-038), and has zero mid-episode crash-resume. |

3. **Four Critical Upstream ComfyUI Gotchas Discovered by Research (Mandatory Contract Guards):**
   - **Gotcha #1 — The `36` vs. `37` Audio-Token Boundary Crash & `-8.33 ms/clip` Lip-Sync Drift:**
     - `ttulttul`'s `validate_h3_av_latent()` enforces `audio_t == round(frame_count * 40 / 24)`. For a standalone `22`-frame tail (`22 * 40 / 24 = 36.667`), it hard-requires `37` audio tokens. Yet on a real timeline after a `362f` (`15s`) Clip 1 (`362 % 3 == 2`), the final 22 frames span `603 - 567 = 36` audio tokens — crashing `MiniMaxH3GuidedContinuationWindow` (`ValueError: expected 37, got 36`). Worse, relaying `119f` (`5s`) or `238f` (`10s`) extensions (`119 % 3 != 0`, `238 % 3 != 0`) drops `1/3` (`8.33 ms`) or `2/3` (`16.67 ms`) of an audio token per hop, drifting **`-500 ms` out of lip-sync over 5 minutes**.
     - **Proven Exact Fix:** Lock relay overlap to **`39` frames (`1.625s` = `12` video tokens = `65` audio tokens = `52,000` PCM samples @ 32 kHz EXACT)** — because `39 * 40 / 24 = 65.0` is an exact integer, ANY preceding clip length (`124f`, `243f`, `362f`, or any `51m` chained clip) has **exactly `65` audio tokens** in its final 39 frames — and lock all relay `extension_frames` to multiples of `lcm(17, 3) = 51` frames (`102`, `153`, `204`, `255`, `306`), each adding **exactly `85m` audio tokens (`68,000 * m` PCM samples)** with **zero cumulative A/V drift across `1..∞` clips** while staying strictly `<= 345f <= 362f`!
   - **Gotcha #2 — Video VAE 5-Frame Seam Crossfade Parity (`minimax_vae.py:899-955`):**
     - `MiniMaxH3VideoVAE.decode_temporal()` processes 7-latent-token chunks (`5` chunk + `2` overlap) with a `5`-frame linear pixel blend (`dec_overlap`) between consecutive chunks. A standalone clip's final `5` frames are emitted unblended.
     - **Proven Exact Fix:** In a chained run, every non-final clip (`C_i` where `C_{i+1}` has `chain_from_previous == true`) drops its last `5` unblended video frames via `ImageFromBatch`, while the follow-up clip decodes its bounded `MiniMaxH3AppendContinuation(tail_39f, sampled_window)` latent (`<= 345f`) and emits video starting at `batch_index = 39 - 5 = 34` (capturing the **exact** 5-frame VAE-blended crossfade `34..38` followed by new frames `39..end`). Because video holds back `5` frames (`0.208s`) while audio emits exact full-clip samples (`65`/`85m` token boundaries), intermediate relay video (`SaveVideo`, video-only) and lossless relay audio (`SaveAudioAdvanced`, `flac`, zero AAC priming delay) MUST be checkpointed as **separate elementary streams** per relay clip and concatenated independently into the final chain run — reconciling total video frames and total audio samples to the **exact single frame and exact single audio sample** with bit-for-bit Video VAE pixel parity to a monolithic decode!
   - **Gotcha #3 — `VAEDecodeAudio` Per-Clip Volume Jumps & Broken Tiled Audio Decode:**
     - Stock `VAEDecodeAudio` (`comfy_extras/nodes_audio.py:95-109`) divides every call by `max(1.0, 5.0 * torch.std(audio))`, causing audible loudness jumps at clip boundaries. Additionally, `MiniMaxH3AudioVAE` omits `extra_1d_channel` in `comfy/sd.py:1159-1178`, causing `VAEDecodeAudioTiled` (or OOM tiled fallback) to misroute into 2D spatial image tiling and crash.
     - **Proven Exact Fix:** Use official core **`LTXVAudioVAEDecode`** (`comfy_extras/nodes_lt_audio.py:53-84`, explicitly supported by `MiniMaxH3AudioVAE.output_sample_rate = 32000`), which skips `std * 5.0` rescaling completely, outputs raw BigVGAN `[-1, 1]` stereo waveforms with constant cross-clip gain, and runs per-clip (`<= 345f` → `~0.42 GB` VRAM) so it never approaches OOM.
   - **Gotcha #4 — `POST /free` Implicitly Unloads All Models (`server.py:1311-1314`, `main.py:451`):**
     - Sending `POST /free {"free_memory": true, "unload_models": false}` causes ComfyUI to drop the falsy `"unload_models"` flag and default `unload_models` to `free_memory` (`True`), unloading Qwen3-VL-32B + MiniMax-H3 DiT (`~40 GB`) between every clip!
     - **Proven Exact Fix:** Launch ComfyUI with its official **`--cache-none`** CLI flag (`comfy/cli_args.py:142`) and execute one clip per `POST /prompt` — automatically freeing intermediate clip tensors between passes while keeping all loaded models hot in VRAM/RAM.

---

## 2. Authoritative Mathematical Grid & Feature Surface Matrix

### 2.1 Exact Relay-Race Temporal Grid (`overlap_frames = 39`, `extension_frames = 51m`)

MiniMax-H3's `17k + 5` video grid (`24 FPS`, `5k + 2` video tokens) and `40 Hz` stereo audio grid (`800` PCM samples/token at `32 kHz`) align to exact integers on `lcm(17, 3) = 51`-frame strides and `39`-frame overlaps:

- **Universal Relay Overlap Baton (`overlap_frames = 39`):**
  - Visible span: `39 / 24 = 1.625s` exact
  - Video latent tail: `video_latent_t(39) = 12` tokens (`~4.43 MiB` `float32` at `768×1344`; `~2.24 MiB` at `544×960`)
  - Audio latent tail: `39 × 40 / 24 = 65` tokens exact (`16.6 KiB` `float32`; `52,000` PCM samples @ `32 kHz` exact)
  - Holds cleanly after **every** valid initial clip length (`124f`, `243f`, `362f`, or any chained `51m` clip) because `round(N * 5/3) - round((N - 39) * 5/3) == 65` for all integers `N >= 39`.

#### Canonical User-Facing Clip Presets (`{Custom Clip Builder}`) & Valid Manifest Extensions

| Preset Label | Unchained Sampled Frames | Unchained Visible Duration (`@24fps`) | Chained (`overlap = 39f`) Extension Frames (`51m`) | Chained Sampled Window (`39 + ext <= 362f`) | Chained Net Added Visible Duration | Chained Added Audio Tokens (`85m`, Exact) | Chained Added 32 kHz PCM Samples (Exact) | Valid Chained `[Shot N]` Cut Window (`[2.13s, win - 0.50s]`) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`5s`** *(default)* | **`124f`** (`k=7`) | `5.17s` *(display `5.0s`)* | **`102f`** (`51×2`) | **`141f`** (`5.88s`) | **`4.25s`** | **`170`** | `136,000` | **`[2.13s, 5.38s]`** |
| *(Optional API/Manifest `6.4s`)* | — | — | **`153f`** (`51×3`) | **`192f`** (`8.00s`) | **`6.38s`** | **`255`** | `204,000` | **`[2.13s, 7.50s]`** |
| **`10s`** | **`243f`** (`k=14`) | `10.12s` *(display `10.0s`)* | **`204f`** (`51×4`) | **`243f`** (`10.12s`) | **`8.50s`** | **`340`** | `272,000` | **`[2.13s, 9.62s]`** |
| *(Optional API/Manifest `10.6s`)* | — | — | **`255f`** (`51×5`) | **`294f`** (`12.25s`) | **`10.62s`** | **`425`** | `340,000` | **`[2.13s, 11.75s]`** |
| **`15s`** *(hard max)* | **`362f`** (`k=21`) | `15.08s` *(display `15.0s`)* | **`306f`** (`51×6`) | **`345f`** (`14.38s`) | **`12.75s`** | **`510`** | `408,000` | **`[2.13s, 13.88s]`** |

**Key Mathematical Invariants:**
1. Every canonical chained preset (`102f`, `204f`, `306f`) has a sampled window (`141f`, `243f`, `345f`) strictly **`<= 362f`** (MiniMax-H3's trained ceiling) and **`<=` prior FS-036 windows (`141f`, `260f`, `362f`)**, meaning compute and VRAM per clip never regress.
2. Any manifest/API request supplying `num_frames > 362` OR a chained `window_frames > 362` MUST fail fast (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
3. Any newly authored chained clip MUST use `overlap_frames = 39` and an exact `51m` extension from `{102, 153, 204, 255, 306}` (canonical UI presets map `124 -> 102`, `243 -> 204`, `362 -> 306`, displaying the exact chained net duration transparently in the UI whenever `Chain from previous clip` is ON, e.g. `5s (4.25s chained)`, `10s (8.50s chained)`, `15s (12.75s chained)`).

### 2.2 Feature Surface Matrix

| Surface | Clip Count Limit | Continuous Chain Length Limit | Chaining Mechanism | Duration Presets |
|---|---|---|---|---|
| **Local `platodoom films` → `{Custom Clip Builder}`** | **UNLIMITED (`>= 1`)** *(arbitrary `24`-clip cap removed)* | **UNLIMITED (`>= 1` clips, zero `60s`/`1,440f` cap, zero L4 `30s` block)** | Official Choice A Latent-Space Relay Race (`39f` overlap, `51m` extensions, per-clip GCS checkpointing) | Unchained: `5s (124f)` / `10s (243f)` / `15s (362f)`; Chained: `4.25s (102f)` / `8.50s (204f)` / `12.75s (306f)` *(plus optional manifest `153f` / `255f`)* |
| **Local `platodoom films` → `Seed Bank Montage`** | **UNTOUCHED** (`1..8` single-LLM-pass montage bounds preserved) | N/A (unchained montage) | Untouched | Untouched (`56/73/90/107/124f`) |
| **`{Public TikTok-Style Website}` (PLATODOOM WORLD) → `+ Create`** | **LOCKED TO `1` CLIP** | **NO CHAINING (`chain_from_previous == false`)** | Single native clip only | **`5s (124f)` / `10s (243f)` / `15s (362f)` (hard cap `<= 15s`)** |
| **Character Swap (Local Studio & PLATODOOM WORLD)** | **UNTOUCHED** | **UNTOUCHED** | **UNTOUCHED** (`<= 15.0s` source cap preserved) | **UNTOUCHED** |

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Removal of Arbitrary `24`-Clip & `1`-Minute Caps Across Studio, Compilers & APIs
1. **Unlimited Clip Count in `{Custom Clip Builder}` & Episode Manifests:**
   - Remove the `<= 24` upper bound (`MAX_EPISODE_CLIPS`) on episode `clip_count`, `clips[]` array validation, `clip_index` bounds, single-clip compile/add/reroll endpoints, `{FIFO Batch Notebook}` queue validation, and FFmpeg episode assembly.
   - Any positive integer `clip_count >= 1` with contiguous `clip_index == 1..clip_count` MUST validate cleanly across local Studio, GCS manifests, batch queues, and all three episode notebooks.
   - Local `{Custom Clip Builder}` UI MUST:
     - Remove `"Max 24 Clips Reached"` blocking states, `/24 Clips` pill caps, and `>= 24` add guards; display live counts cleanly (e.g., `Custom Clip Builder · 37 Clips`).
     - Keep draft clip cards, timeline arc summary, and total runtime estimates responsive and usable at `30–100+` clips (scrollable container, zero fixed-width overflow).
   - Channel preferences (`default_clip_count` used by Seed Bank Montage) remain cleanly bounded for single-pass LLM montage generation without imposing any upper cap on `{Custom Clip Builder}` episodes.
2. **Unlimited Continuous Chaining in `{Custom Clip Builder}`:**
   - Remove `MAX_CHAIN_RUN_FRAMES = 1440` (`60.0s`) enforcement from UI toggle gating, draft reordering, duration edits, manifest validation, prompt compilation, and all three episode notebooks.
   - Remove the `< 64 GiB` host-RAM pre-flight block (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` for `> 720f` `768p` chains on L4) because relay-race execution bounds peak decoded RGB RAM to `<= 4.2 GiB` regardless of chain length.
   - Preserved chaining invariants from FS-036 & FS-038:
     - Clip #1 can never set `chain_from_previous = true` (`INVALID_CHAIN_ON_FIRST_CLIP`); moving a chained clip into position #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`.
     - Chained clips default `chain_from_previous` to `false` (OFF) on new clips and reset to OFF after adding a clip.
     - `chain_from_previous = true` remains mutually exclusive with `frame_role = "start_frame"` (`CHAIN_START_FRAME_CONFLICT`), while allowing `Reference`, `Middle Frame`, and `End Frame`.
     - Chained clips inherit the chain run root's (`C_start`) `seed` and Auto `camera_style_id` (FS-038 §2.2), and propagate `C_start`'s seed cleanly across every contiguous chained follower (`2..N`).
     - Pinned `Middle Frame` timestamps on chained clips stay strictly inside `[0.5s, ext_visible_duration_sec - 0.5s]` and map on Colab to `frame_idx = 39 + round(keyframe_time_sec * 24)` (strictly inside `[39 + 12, window_frames - 12]`, never colliding with the 39-frame hidden overlap).
3. **Overlap-Aligned Chained Prompting (`1.625s` / `39f` Hidden Overlap):**
   - Update chained prompt authoring instructions and deterministic `[Shot N] At MM:SS.mmm` cut validation (evolving FS-038 §2.2 #2) to use the exact `39`-frame (`1.625s`) hidden overlap:
     - Compilers inform the LLM that `00:00.000–00:01.625` (`frames 0..38`) is occupied by `Clip i-1`'s hidden latent tail guide and discarded upon append, and that `[Shot 1]` MUST continue smoothly out of `Clip i-1`'s ending pose, camera motion, lighting, and location across `00:00.000–00:01.625` before advancing into Clip `i`'s new beat/destination after `00:01.625`.
     - Valid timed cuts `[Shot N] At MM:SS.mmm` (`N >= 2`) on chained clips MUST strictly satisfy **`overlap_sec + 0.50s <= t_k <= window_duration_sec - 0.50s`** (`2.125s <= t_k <= window_duration_sec - 0.50s` for `overlap_frames = 39`), rejecting earlier or late timestamps fail-fast with `INVALID_SHOT_TIMECODE`.
     - Spoken dialogue word pacing hints scale proportionally to the chained clip's net visible duration (`4.25s`, `8.50s`, `12.75s`).

### 3.2 Official Choice A Latent-Space Relay Race Execution on Colab (All 3 Episode Notebooks)

Applies identically to `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `notebooks/MiniMax_H3_Episode_Batch.ipynb`:

1. **ComfyUI Server Startup & Node Verification (Cells 2 & 4):**
   - Install official `ComfyUI` + official Comfy Registry package `ttulttul/ComfyUI-Minimax-H3-Continuation` (`comfyui-minimax-h3-continuation`). Zero hand-rolled custom nodes added.
   - Launch `ComfyUI/main.py` with **`--cache-none`** (alongside `--listen 127.0.0.1 --port 8188 --disable-auto-launch`). Notebooks MUST NOT invoke `POST /free` with `free_memory=true` between clips (avoiding the upstream model-unload trap).
   - Startup node verification (Cell 4) MUST fail fast before downloading weights or rendering if HTTP 200 `/object_info/<node>` fails for **any** of the required official nodes:
     - MiniMax-H3 & Continuation: `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`
     - Official Core Latent/Audio/Video Relay Nodes: `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`
     - Core Model/Sampling Loaders: `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`
   - Preserve FS-038's 3-tier precision matrix (`< 21 GiB` hard fail, L4 `pruned_w6a8`, A100-40GB `pruned_int8_convrot`, `>= 70 GiB` `pruned_bf16`, independent kernel probes, fail-fast VRAM telemetry, and `MiniMaxH3ContextWindows` unconditionally OFF for all `<= 362f` passes).

2. **Deterministic Per-Clip Relay Graph Execution (Four Exact Roles):**
   - Episodes partition into ordered render segments: unchained single clips `[C_i]` and contiguous chained runs `[C_start → ... → C_end]` of **any length `>= 2`**.
   - **Role 1 — Unchained Single Clip (`[C_i]`):**
     - Executes as one single-clip ComfyUI `/prompt` using `LTXVAudioVAEDecode` (consistent gain baseline across the entire episode) → `CreateVideo` → `SaveVideo` → write-ahead GCS checkpoint `clip_<NN>.mp4` (or `draft_clip_<NN>.mp4` in Turbo8). Unchanged external contract.
   - **Role 2 — Chain Run Root Clip (`C_start`, followed by chained `C_{start+1}`):**
     - Executes as one bounded ComfyUI `/prompt` (`num_frames` in `{124, 243, 362}`, seed = `chain_root_seed`):
       - **Baton Export:** `LTXVSeparateAVLatent` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent` (`relay_<NN>_tail_video.latent`) AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent` (`relay_<NN>_tail_audio.latent`).
       - **Video Stream (5-Frame Holdback):** `VAEDecode` → `ImageFromBatch(batch_index=0, length=num_frames - 5)` → `CreateVideo(audio=None, fps=24.0)` → `SaveVideo` (visually lossless H.264/MKV or MP4 at low CRF `<= 12` / matching production floor) → `relay_<NN>_video.mp4`.
       - **Audio Stream (Full Lossless):** `LTXVAudioVAEDecode` → `SaveAudioAdvanced(format="flac")` → `relay_<NN>_audio.flac` (exact `round(num_frames * 40 / 24) * 800` samples @ 32 kHz).
   - **Role 3 — Chain Run Interior Clip (`C_i`, `C_start < C_i < C_end`, followed by chained `C_{i+1}`):**
     - **Baton Staging:** Copy `relay_{i-1}_tail_video.latent` and `relay_{i-1}_tail_audio.latent` into ComfyUI's `input/` directory before submitting the `/prompt`.
     - Executes as one bounded ComfyUI `/prompt` (`window_frames = 39 + extension_frames <= 345 <= 362`, seed = `chain_root_seed`):
       - **Baton Load:** `LoadLatent(video)` + `LoadLatent(audio)` → `LTXVConcatAVLatent` → `tail_av` (`39f` / `12` video tokens / `65` audio tokens).
       - **Continuation Sampling:** `MiniMaxH3GuidedContinuationWindow(previous_av_latent=tail_av, overlap_frames=39, extension_frames=ext_f)` → `MiniMaxH3ReferenceToVideo(length=window_length, ...)` → optional `MiniMaxH3AddGuide` (`Middle Frame` at `39 + round(t*24)`, `End Frame` at `-1` on continuation window's fresh latent) → `MiniMaxH3LatentTailGuide` on the active positive conditioning edge → `BasicGuider` → `SamplerCustomAdvanced` → `MiniMaxH3AppendContinuation(previous_av_latent=tail_av, sampled_window=sampled)` → bounded `appended_av` (`39 + ext_f` frames).
       - **Next Baton Export:** `LTXVSeparateAVLatent(appended_av)` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent` (`relay_<NN>_tail_video.latent`) AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent` (`relay_<NN>_tail_audio.latent`).
       - **Video Stream (Exact 5-Frame Blended Seam + 5-Frame Holdback):** `VAEDecode(appended_av)` → `ImageFromBatch(batch_index=34, length=ext_f)` → `CreateVideo(audio=None, fps=24.0)` → `SaveVideo` → `relay_<NN>_video.mp4`.
       - **Audio Stream (Exact 1.625s Overlap Trim, Lossless):** `LTXVAudioVAEDecode(appended_av)` → `TrimAudioDuration(start_index=1.625, duration=ext_f / 24.0)` → `SaveAudioAdvanced(format="flac")` → `relay_<NN>_audio.flac`.
   - **Role 4 — Chain Run Terminal Clip (`C_end`, `chain_from_previous = true`, last clip of run):**
     - Identical to Role 3, **except**:
       - No next baton export is required.
       - Video slicing uses **`ImageFromBatch(batch_index=34, length=ext_f + 5)`**, keeping the final 5 closing frames of the chain run.

3. **Per-Clip Write-Ahead GCS Checkpointing, Multi-Session Crash-Resume & Mid-Chain Re-Roll:**
   - **Immediate Verification & Upload After Every Relay Clip:** Before starting Clip `i+1`, the notebook MUST verify locally:
     - `relay_<NN>_video.mp4` (`ffprobe` frame count strictly equals expected count: `N_1 - 5` for root, `ext_i` for interior, `ext_end + 5` for terminal),
     - `relay_<NN>_audio.flac` (`ffprobe` sample count strictly equals expected 32 kHz samples: `round(N_1 * 40 / 24) * 800` for root, `(ext_i // 51) * 68000` for follow-ups, tolerance `<= 2` samples),
     - Both `.latent` tail files (for non-terminal clips) exist, are non-empty safetensors matching exact expected tensor shapes (`[1, 24, 12, H/16, W/16]` and `[1, 32, 2, 65]`), and upload atomically to `{GCS Single Source of Truth}`.
   - **Zero-Loss Crash-Resume Across Colab Sessions:**
     - If a chain run's assembled segment MP4 (`chain_<SS>_to_<EE>.mp4`, or `draft_chain_<SS>_to_<EE>.mp4` in Turbo8) already exists on GCS and passes `ffprobe` validation (and no clip inside `SS..EE` is targeted by `REROLL_CLIP`), skip the entire chain run immediately.
     - Otherwise, walk `C_start .. C_end` in order: for each clip whose verified relay artifacts (`video`, `audio`, and `tail_{video,audio}.latent` if non-terminal) already exist on GCS, download/skip rendering that clip and advance directly to the first incomplete clip, staging the preceding clip's `relay_{i-1}_tail_{video,audio}.latent` baton into ComfyUI `input/`.
   - **Surgical Mid-Chain Re-Roll (`REROLL_CLIP = k`):**
     - If `REROLL_CLIP = k` targets Clip `k` inside chain run `C_start .. C_end`:
       - Preserve Clips `C_start .. C_{k-1}` untouched (verifying their checkpoints and `C_{k-1}`'s baton exist on GCS; failing fast if missing).
       - Invalidate and re-render ONLY `C_k .. C_end` (because downstream chained clips depend causally on `C_k`'s tail baton) and re-assemble `chain_<SS>_to_<EE>.mp4`.
   - **Deterministic Chain-Run Assembly (Exact Frame & Sample Reconciliation):**
     - Once all clips `C_start .. C_end` complete, FFmpeg assembles `chain_<SS>_to_<EE>.mp4` using two **`-f concat -safe 0`** playlist files (one for `relay_<NN>_video.mp4` video streams, one for `relay_<NN>_audio.flac` lossless audio streams — **`O(1)` open file descriptors** even for `100+` chained clips!), producing one seamless MP4 with zero internal cuts, zero crossfades, and zero AAC boundary clicks, verified by the FS-038 `|audio_dur - video_dur| <= 0.10s` parity gate and exact total frame count (`N_1 + sum(ext_i)`), then uploaded to GCS.
     - Optional post-assembly cleanup may remove local temporary NVMe relay files once `chain_<SS>_to_<EE>.mp4` is uploaded, while retaining GCS relay checkpoints (`relay/` prefix) so mid-chain `REROLL_CLIP = k` works later without re-rendering earlier clips.

4. **Scalable Final Episode Assembly (`1..N` Segments, Preserving FS-038 Lossless Mastering):**
   - Episode assembly (`stitch_episode_with_music_bed`) accepts **any** `clip_count >= 1` and **any** `segment_count >= 1` (removing the `1..24` guard).
   - Segment ordering MUST derive strictly from ordered `episode.json` clip indices (never lexicographic directory sorting, preventing `clip_100` from sorting ahead of `clip_20`).
   - All FS-038 audio mastering requirements remain strictly enforced: zero `amix` filters, `amerge + pan` on duration-aligned streams, single unity-gain `alimiter` (`level=false`), and fail-fast `|audio_dur - video_dur| <= 0.10s` post-encode parity gate.
   - To support arbitrarily large episodes (`50–200+` unchained segments) without hitting OS `ARG_MAX` or open file-descriptor limits, FFmpeg filtergraphs MUST be passed via `-filter_complex_script <temp_file>` (not raw CLI arguments), and very large unchained segment counts (`> 32` segments) MUST stitch in bounded hierarchical batches (e.g., groups of `<= 24` segments) before final mastering/watermarking.

---

## 4. Data & Interface Contract Changes (External Schemas Only)

### 4.1 Per-Clip Manifest Entry (`episode.json -> clips[i]`)
- **`clip_index`** *(integer `>= 1`)*: Contiguous `1..clip_count` with **no arbitrary upper limit** (previously capped at `24`).
- **`num_frames`** *(integer `<= 362`)*: Canonical unchained presets `{124, 243, 362}` (legacy Seed Bank Montage `{56, 73, 90, 107}` preserved).
- **`chain_from_previous`** *(boolean, optional, default `false`)*: Allowed for any `clip_index >= 2` in `custom_clip_builder` mode with **no cumulative frame cap**; unconditionally `false` on Clip #1 and on PLATODOOM WORLD public submissions.
- **`continuation`** *(object | null, derived deterministically when `chain_from_previous == true`)*:
  - `overlap_frames`: **`39`** *(exact `1.625s`, `12` video tokens, `65` audio tokens)*
  - `extension_frames`: **`102`** (`5s` preset, `4.25s` net) | **`204`** (`10s` preset, `8.50s` net) | **`306`** (`15s` preset, `12.75s` net) — plus optional valid `51m` manifest extensions **`153`** (`6.38s` net) and **`255`** (`10.62s` net)
  - `window_frames`: `39 + extension_frames` (`141` | `192` | `243` | `294` | `345`, strictly `<= 362`)
  - `overlap_video_tokens`: `12`
  - `overlap_audio_tokens`: `65`
  - `seam_video_holdback_frames`: `5`
- **`duration_sec`** *(number)*: Effective visible duration rounded to 2 decimals (`5.0`/`5.17`, `10.12`, `15.08` unchained; `4.25`, `6.38`, `8.50`, `10.62`, `12.75` chained — strictly `visible_frames / 24.0`).

### 4.2 GCS Checkpoint Layout (`{GCS Single Source of Truth}`)
Under the episode's GCS prefix (`channels/<cid>/episodes/<ep_id>/` or `platodoomsocial/<date>/<ep_id>/`):
- **Unchained Clip `c_idx`:** `clip_<idx>.mp4` (2-digit zero-padded for `1..99`, natural width for `>= 100`, resolved strictly by `clip_index`, never glob sort; prefixed `draft_` in Turbo8).
- **Completed Chained Run `c_start..c_end`:** `chain_<start>_to_<end>.mp4` (prefixed `draft_` in Turbo8).
- **Per-Clip Relay Checkpoints (inside `relay/` subfolder, or `draft_relay/` in Turbo8):**
  - `relay/relay_<idx>_video.mp4` *(video-only elementary stream: `N_1 - 5` frames for root, `ext_i` for interior, `ext_end + 5` for terminal)*
  - `relay/relay_<idx>_audio.flac` *(lossless 32 kHz stereo FLAC: exact full-clip samples)*
  - `relay/relay_<idx>_tail_video.latent` *(non-terminal chain clips only; exact `float32` safetensors `[1, 24, 12, H/16, W/16]`)*
  - `relay/relay_<idx>_tail_audio.latent` *(non-terminal chain clips only; exact `float32` safetensors `[1, 32, 2, 65]`)*

---

## 5. Operational & Performance Budgets

All budgets below are grounded directly in `MiniMaxH3VideoVAE` (`11.8125 MiB/f` @ `768×1344`), `MiniMaxH3AudioVAE` (`~29 MB/s` `fp32`), `SaveLatent` tensor sizing, and Colab Pro+ hardware envelopes:

| Dimension | Mandatory Operational Budget / Invariant | Empirical & Mathematical Basis |
|---|---|---|
| **Peak Decoded Video CPU RAM (ANY Chain Length — 1 min, 5 min, 30 min)** | **`<= 4.2 GiB`** (`768×1344`, `<= 362f` per clip) / **`<= 2.2 GiB`** (`544×960`, `<= 362f` per clip) — **strictly `O(1)` constant** | Each relay pass decodes at most `362f` (`4.18 GiB` on unchained/root `15s`) or `345f` (`3.98 GiB` on chained `12.75s`). Runs safely on L4 (`53 GiB` RAM), A100-40GB (`83.5 GiB` RAM), and A100/H100-80GB (`167 GiB` RAM). |
| **Peak Audio Decode VRAM (`LTXVAudioVAEDecode`)** | **`<= 0.45 GiB` VRAM** per clip (`<= 362f` / `15.08s`) — **strictly `O(1)` constant** | `MiniMaxH3AudioVAE` `estimate_decode_memory` = `~29 MB/s` in `fp32`; stays `> 50×` below OOM and never hits ComfyUI's broken tiled audio decode path. |
| **DiT Sampling Peak VRAM** | Identical to FS-038 (`~29–32.5 GiB` on A100-40GB `pruned_int8_convrot`; `~21.5 GiB` + async block prefetch on L4 `pruned_w6a8`; `~51.5 GiB` on 80GB `pruned_bf16`) — **strictly `O(1)` constant across clip index `1..∞`** | Every pass samples `<= 362f` with `MiniMaxH3ContextWindows = OFF` and `--cache-none` freeing prior pass outputs while keeping models loaded. |
| **Per-Clip Tail Baton Storage (NVMe & GCS)** | **`~4.45 MiB` per hop** at `768×1344` (`4.43 MiB` video `.latent` + `16.6 KiB` audio `.latent`); **`~2.26 MiB` per hop** at `544×960` | Exact `float32` safetensors sizes (`24 × 12 × 84 × 48 × 4` + `32 × 2 × 65 × 4` bytes). Upload time `< 1s` on Colab GCS backbone. |
| **Per-Clip Lossless Audio Intermediate (`FLAC`)** | **`~1.5–2.5 MiB`** per `4–15s` clip (`32 kHz` stereo FLAC); **`0`** AAC encoder priming delay samples | Eliminates `1024–2048`-sample AAC boundary clicks across multi-clip chains. |
| **Cumulative Audio/Video Lip-Sync Drift Across `1..100+` Chained Clips** | **`0.000 ms` drift (`0` dropped/gained audio samples)** | Exact integer divisibility: `39f = 65` audio tokens (`52,000` samples) and `51m = 85m` audio tokens (`68,000m` samples). |
| **Model Reload Overhead Between Chained Clips** | **`0` model unloads/reloads per clip** | `--cache-none` clears intermediate tensors while keeping DiT + Qwen3-VL + VAEs hot; `POST /free` with `free_memory=true` is strictly forbidden. |
| **Local Studio / API Validation Latency** | `<= 25 ms` for `50`-clip manifest validation; `<= 200 ms` Verbatim single-clip compile; **`0`** extra LLM calls | Pure in-memory linear validation over `1..N` clips. |
| **Colab Multi-Session Wall-Clock Resilience (`{FIFO Batch Notebook}` & `{Direct Studio Notebook}`)** | Per-clip GCS write-ahead checkpointing bounds maximum lost work on any unexpected Colab disconnect to **`< 1` single clip** (vs. losing entire multi-hour chain). `BatchLeaseHeartbeat` renews every `60s` (`900s` TTL) continuously across multi-hour episodes with no premature episode-length timeout. | Necessary for long 30-step films (e.g., 3 min `12×15s` ≈ `~6–9h`; 5 min `20×15s` ≈ `~10–15h` spanning 1–2 Colab sessions). |

---

## 6. Edge Cases & Deterministic Failure Modes

| # | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior (`{correctness}` / Fail-Fast) |
|---|---|---|
| **EC-01** | Operator chains `5`, `12`, `30`, or `60` clips continuously (e.g., `2 min`, `5 min`, `10+ min`, exceeding both old `60s` and `24`-clip caps) in `{Custom Clip Builder}`. | Validates cleanly with zero `CHAIN_RUN_DURATION_EXCEEDED` or `> 24` clip rejections; renders clip-by-clip on Colab in `<= 4.2 GiB` peak CPU RAM (including on L4 `53 GiB` RAM runtimes) and assembles one seamless `chain_<SS>_to_<EE>.mp4`. |
| **EC-02** | Clip #1 is `15s` (`362f`, where `362 % 3 == 2`) and Clip #2 is chained (`chain_from_previous = true`). | Clip #1 extracts exact `39f` (`12` video / `65` audio tokens — **NOT** `22f` which would yield `36` vs `37` mismatch). `validate_h3_av_latent` succeeds identically on `124f`, `243f`, and `362f` chain roots. |
| **EC-03** | Raw API or manifest requests a chained clip with `overlap_frames != 39`, a non-`51m` `extension_frames` (e.g., `119`, `238`, `340`), or `overlap + extension > 362` (e.g., `39 + 357 = 396f`). | For any new/compiled request: **fail fast** (`HTTP 400`, `INVALID_RELAY_CONTINUATION_GRID` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`). For pre-FS-042 published manifests on GCS: if `chain_<SS>_to_<EE>.mp4` is already checkpointed on GCS, reuse it cleanly; if an unrendered legacy manifest explicitly carries `overlap_frames = 22`, fail fast with an actionable `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` error (never silently shifting `22f -> 39f` over existing `[Shot N]` cut timestamps!). |
| **EC-04** | Chained clip prompt includes `[Shot 2] At 00:01.800` (inside or `< 0.50s` past the `1.625s` hidden overlap) OR `[Shot 2] At 00:14.100` on a `345f` (`14.38s`) chained clip. | Prompt validator **fails fast** (`INVALID_SHOT_TIMECODE`); valid chained cut window is strictly `[2.125s, window_duration_sec - 0.50s]`. |
| **EC-05** | Chained clip pins a `Middle Frame` at `t = 2.0s` (or `End Frame`). | Validates strictly within `[0.5s, ext_visible_duration_sec - 0.5s]` and maps on Colab to `frame_idx = 39 + round(2.0 * 24) = 87` (strictly outside `[0, 39)` hidden overlap) and `frame_idx = -1` for `End Frame`, with 1:1 pre-staged aspect-ratio center-crop (preserving FS-038 ERR-05 fix). |
| **EC-06** | Colab disconnects mid-chain after Clip 8 of a 15-clip continuous chain (`C_01..C_15`). | Clips `1..8` already committed verified `relay_<NN>_video.mp4`, `relay_<NN>_audio.flac`, and `relay_<NN>_tail_{video,audio}.latent` to GCS. On restart (even on a brand-new Colab VM), Clips `1..8` are skipped automatically, `relay_08_tail_{video,audio}.latent` (`~4.45 MiB`) is staged into ComfyUI `input/`, and rendering resumes directly at Clip 9. |
| **EC-07** | Corrupt or truncated `.latent` tail baton or missing `relay_<NN>_audio.flac` found on GCS during crash-resume at Clip 8. | Pre-stage shape/integrity check fails fast on the corrupt checkpoint for Clip 8, re-renders Clip 8 cleanly from Clip 7's valid baton (walking backward only as far as needed to find a verified intact checkpoint — never feeding a corrupt `.latent` tensor into ComfyUI). |
| **EC-08** | Operator sets `REROLL_CLIP = 6` on a 10-clip continuous chain (`C_01..C_10`). | Preserves Clips `1..5` untouched, stages `relay_05_tail_{video,audio}.latent` from GCS, re-renders ONLY Clips `6..10`, re-assembles `chain_01_to_10.mp4`, and re-stitches the episode. If `relay_05_tail_{video,audio}.latent` is missing from GCS, fails fast with an actionable diagnostic telling the operator which prerequisite clip baton is absent. |
| **EC-09** | Operator submits a `2`-clip or `chain_from_previous: true` request or `num_frames > 362` to PLATODOOM WORLD (`POST /api/submissions/scene`). | SSH Server Mac Web API **hard-rejects** with `HTTP 400` (`PUBLIC_CHAINING_NOT_SUPPORTED` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`); PLATODOOM WORLD remains strictly single-clip `<= 15s`. |
| **EC-10** | Episode contains `>= 100` clips (e.g., `105` clips: `clip_01..clip_105` or mixed long chains + unchained clips). | All manifest, checkpoint, and FFmpeg assembly paths resolve strictly by integer `clip_index` (never lexicographic glob order); FFmpeg uses `-f concat` playlists for chain runs and `-filter_complex_script` + bounded hierarchical staging for `> 32` unchained segments, avoiding `ARG_MAX` and `ulimit -n` failures. |
| **EC-11** | Startup node probe finds any required official ComfyUI node missing (e.g., older ComfyUI build lacking `LTXVSeparateAVLatent`, `LTXVAudioVAEDecode`, or `SaveAudioAdvanced`). | Cell 4 startup probe **fails fast** immediately before downloading weights or rendering, naming the exact missing node ID(s). |
| **EC-12** | An episode mixes multiple independent chains and unchained cuts (e.g., `Clip 1 [unchained]`, `Clips 2–6 [chained 5-clip run]`, `Clip 7 [unchained]`, `Clips 8–15 [chained 8-clip run]`). | Segment partitioner produces `[clip_01.mp4, chain_02_to_06.mp4, clip_07.mp4, chain_08_to_15.mp4]`. Each chain run executes via Choice A relay with zero internal cuts/crossfades; final episode assembly applies FFmpeg `0.15s` audio crossfades **strictly** across the 3 unchained segment boundaries. |

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared `{sufficient}` or complete until **all** of the following objectively measurable `{correct required outputs}` pass with zero `{errors}`:

1. **Automated Unit & Contract Verification Suite (Zero Regressions Across Existing FS-028..038 Suites + New FS-042 Coverage):**
   - **Cap Removal Verification:** Creating, validating, compiling, reordering, and segment-partitioning episodes with `25`, `40`, and `105` clips — including a continuous `10`-clip (`> 2 min`) and `30`-clip (`> 6 min`) chain run — succeeds with zero `MAX_EPISODE_CLIPS` or `CHAIN_RUN_DURATION_EXCEEDED` errors.
   - **PLATODOOM WORLD & Seed Bank Montage Protection:** `POST /api/submissions/scene` continues hard-rejecting `clip_count > 1`, `chain_from_previous: true`, and `num_frames > 362`; `Seed Bank Montage` continues operating identically to pre-FS-042.
   - **Exact `39f` / `51m` Relay Math & Prompt Timeline Verification:**
     - `resolve_clip_continuation` deterministically yields `overlap_frames = 39`, `overlap_video_tokens = 12`, `overlap_audio_tokens = 65`, and `extension_frames` in `{102, 204, 306}` (`window_frames` in `{141, 243, 345} <= 362`) for canonical presets `124 / 243 / 362` (plus optional `153 / 255`).
     - Chained `[Shot N]` cut timestamps `< 2.125s` or `> window_duration_sec - 0.50s` fail fast (`INVALID_SHOT_TIMECODE`); timestamps inside `[2.125s, window_duration_sec - 0.50s]` validate cleanly.
     - Chained `Middle Frame` guides map to `frame_idx = 39 + round(t * 24)` (`>= 51`, never colliding with `[0, 39)`).
   - **Notebook Graph & Startup Contract Assertions (All 3 Episode Notebooks):**
     - ComfyUI launch command includes `--cache-none` and contains **zero** `POST /free` calls with `free_memory=true`.
     - Zero custom Python ComfyUI node files are created or installed beyond official `ComfyUI` + `ttulttul/ComfyUI-Minimax-H3-Continuation`.
     - Cell 4 `REQUIRED_EPISODE_NODES` includes `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`.
     - Constructed per-clip relay graphs verify:
       - Root clip: `ImageFromBatch(0, N_1 - 5)`, `LTXVSeparateAVLatent` + `LatentCut(t, -12, 12)` + `LatentCut(x, -65, 65)` + `SaveLatent`, `LTXVAudioVAEDecode` + `SaveAudioAdvanced(flac)`.
       - Interior clip: `LoadLatent` + `LTXVConcatAVLatent` → `MiniMaxH3GuidedContinuationWindow(39, ext)` → `MiniMaxH3LatentTailGuide` (active conditioning edge) → `MiniMaxH3AppendContinuation` → `ImageFromBatch(34, ext)` + `LTXVAudioVAEDecode` + `TrimAudioDuration(1.625, ext / 24.0)` + next baton `SaveLatent`.
       - Terminal clip: `ImageFromBatch(34, ext + 5)` + `TrimAudioDuration(1.625, ext / 24.0)` + no baton export.
       - Zero `MiniMaxH3ContextWindows` and zero `VAEDecodeAudio` nodes inside relay graphs; `chain_root_seed` shared across all passes of a chain run; `check_host_ram_preflight` `720f` L4 block removed.

2. **Exact Mathematical & FFmpeg Assembly Verification (Local + Colab FFmpeg 6.1.1):**
   - Synthetic multi-part relay assembly test (`10`-clip and `30`-clip chains with `N_1 - 5` root, `ext_i` interior, `ext_end + 5` terminal video parts + exact `32 kHz` lossless FLAC parts):
     - Assembled `chain_01_to_<N>.mp4` has **exact total video frame count** `== N_1 + sum(ext_i)` (`0` dropped or duplicated frames).
     - Assembled audio has **exact expected sample count** (`round(total_frames * 40 / 24) * 800`, `0.000 ms` cumulative A/V drift across 30+ clips) and passes the FS-038 `|audio_dur - video_dur| <= 0.10s` parity gate on FFmpeg 6.1.1 (`-threads 13`) with zero `amix` filters.
   - `105`-clip index-resolution & `-filter_complex_script` stitch test verifies exact clip order (`1..105`, no `100` before `20`) and zero CLI `ARG_MAX` / file-descriptor failures.

3. **Live Colab End-to-End Runtime Reality Proof (Mandatory Before Sign-Off):**
   - Execute a **continuous `> 60s` chained episode** (e.g., `6`-clip or `8`-clip chained run totaling **`>= 75–90 seconds`** at `768×1344` Production or `544×960` Turbo8, including at least one `15s` `362f` Chain Root clip and a pinned `End Frame` / `Middle Frame` on a chained follow-up clip) on a Colab GPU runtime (including an **L4 `53 GiB` RAM** or **A100-40GB `83.5 GiB` RAM** runtime):
     - **Memory Telemetry Proof:** Live host-RAM telemetry confirms peak ComfyUI RSS remains flat (`O(1)`) across Clip 1 through Clip `N` with `<= 4.5 GiB` decode spike per clip (zero host-RAM OOM past 60s, and zero model reloads between clips).
     - **Seam & A/V Parity Proof:** `ffprobe` on `chain_01_to_<N>.mp4` and final `master_<ep_id>.mp4` confirms exact expected frame count, `|audio_dur - video_dur| <= 0.10s`, continuous smooth volume across clip seams (zero `std * 5` loudness steps), and exact lip-sync on the final clip.
     - **Crash-Resume & Mid-Chain Re-Roll Proof:** Interrupting a run after Clip 3 uploads its `relay_03_*` checkpoints + `.latent` baton, restarting the notebook fresh, and verifying Clips `1..3` are skipped cleanly while Clip 4 resumes directly from `relay_03_tail_{video,audio}.latent` on GCS; then verifying `REROLL_CLIP = 4` preserves Clips `1..3` and re-renders only Clips `4..N`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-042 Part 2 of 4 (`platodoom films` Local Studio `{Custom Clip Builder}` API, Unlimited Clip & Chain UI, Transparent `39f`/`51m` Chained Duration Labels & Live Playwright Verification)

**Run ID:** `20261227T021623-573-p93p`  
**Branch:** `agent/codebase-mapper-20261227T021623-573-p93p`  
**Authoritative Glossary:** `LANGUAGE.md` (`{Custom Clip Builder}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Authoritative Spec & Scope:** `functional_specification_042.md` §2.1–§2.2, §3.1 (Studio API & UI), EC-01, EC-04, EC-05, EC-10, EC-12 ONLY — building directly on merged Part 1 (`8c5b638`: `platodoom/channels.py` + `platodoom/episode_compiler.py`). Parts 3 & 4 Colab notebooks are strictly DEFERRED.

---

## 1. Current Project Shape, Active Entry Points & Scope Boundaries

### 1.1 Active Entry Points (Part 2 Surface)
- **CLI / Server Bootstrap (`platodoom/films.py`):**
  - `run_films_cli()` (`L27710`) → `ensure_films_server()` (`L27513`) → `FilmsLocalServer` (`L23970+`) serving loopback `127.0.0.1:<port>` with session-cookie + CSRF (`X-Platodoom-CSRF`) protection.
  - Embedded single-page Studio HTML/CSS/JS rendered by `_render_studio_html(csrf_token: str, port: int) -> str` (`L4307–L22550+`), with `<style>` (`L4318–L6100+`), `<body>` workspace tabs (`L6159–L8100+`), and single `<script>` block (`L8219–L22540+`).
  - Channel REST API dispatcher inside `FilmsLocalServer._build_handler_class()` (`L24738–L26000`):
    - `GET /api/channels/<cid>` (`L24762`) — loads channel manifest, GCS assets, preferences, compiler capabilities.
    - `POST /api/channels/<cid>/settings` (`L25014`) — persists channel settings (`default_clip_count` bounded to `1..8` for Seed Bank Montage, `aspect_ratio`, `episode_mode`, `render_profile`, etc.).
    - `POST /api/channels/<cid>/clips/compile` (`L25094–L25156`) — single-clip `{Custom Clip Builder}` compile endpoint calling `platodoom.episode_compiler.compile_single_custom_clip()`.
    - `POST /api/channels/<cid>/compile` (`L25420–L25511`) — multi-clip `Seed Bank Montage` / `Continuous Narrative` compile endpoint (untouched).
    - `POST /api/channels/<cid>/reroll-clip` (`L25513–L25608`) — single-clip re-roll calling `platodoom.episode_compiler.reroll_single_clip()`.
    - `POST /api/channels/<cid>/episodes/publish` (`L25610–L25621`) — publishes `episode.json` via `ChannelGCSStore.publish_episode_manifest()` (validating via `validate_episode_manifest()`).
    - `POST /api/channels/<cid>/colab/launch` (`L25844–L25890`) & `POST /api/channels/<cid>/batch/enqueue` (`L25915–L26000`) — direct Colab launch / FIFO batch enqueue from draft or published episode.

### 1.2 Merged Part 1 Domain Foundation (Already on `main` @ `8c5b638` — Reuse, Do NOT Re-Architect)
Part 1 already landed all authoritative Choice A `39f`/`51m` relay grid math, unlimited clip/chain validation, and compiler logic in:
- `platodoom/channels.py`
- `platodoom/episode_compiler.py`
- `tests/test_fs042_part1_relay_grid_and_caps.py` (and updated `tests/test_fs036_long_clips_keyframes_chaining.py` + `tests/test_fs038_part1_compiler_and_studio.py` Python assertions).

### 1.3 Strictly Protected / Untouched Boundaries (Part 2 MUST NOT Modify)
1. **Unrelated modules / repos (DO NOT EDIT):** `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.
2. **Untouched tabs & modes inside `platodoom/films.py`:**
   - **Reference Library tab:** `#wsTabRefs` (`L6161`), `#referenceLibraryView` (`L6209–L6421`).
   - **Seed Bank Montage mode & `default_clip_count` (`3..8`):** `#kcMontageComposerWrap` (`L6894–L6986`), `#kcClipCountGroup` (`L6957–L6964`: buttons `3, 4, 5, 6 · Default, 7, 8`), `kcClipCountGroup` click handler (`L16777–L16789` persisting `default_clip_count`), `KC_FRAME_LADDER` (`L10335–L10341`: `56, 73, 90, 107, 124f`), `compileKcEpisode()` (`L16129`).
   - **Character Swap workspace:** `#characterSwapWorkspaceBody` (`L7035–L7288`), `SWAP_PROFILES` (`L10539–L10565`), `renderSwapWorkspace()` (`L18450`).
   - **Image Studio tab:** `#wsTabImageStudio` (`L6166`), `#imageStudioView` (`L7289–L7535`), JS `L18862–L20990`, routes `/api/image-studio/*` (`L26726–L26802`).
   - **Voice Studio tab:** `#wsTabVoiceStudio` (`L6167`), `#voiceStudioView` (`L7536–L7890`), JS `L20996–L22370`, routes `/api/voice-studio/*` (`L27214–L27333`). Note: Voice Studio LoRA `60s min clean speech` (`L7805`, `L7810`, `L21462`) and Image Studio `1440p` regex (`L19075`) are completely unrelated to episode chaining and MUST NOT be touched.
   - **Channels Studio shared chrome & FS-034 declutter invariants:** Do not reintroduce any FS-034 banned markup or retired JS symbols verified by `tests/test_fs034_studio_declutter_and_previews.py` (`L350–L520`).

---

## 2. End-to-End Runtime Dataflow & Storage

```text
Browser UI (`_render_studio_html` in `platodoom/films.py`)
  1. Author clip in `#kcCustomClipComposer` (`kcState.customClip`):
       - Select 1..9 visual refs (`frame_role`: reference | start_frame | middle_frame [keyframe_time_sec] | end_frame)
       - Select 0..3 voice refs (<= 15s total; <= 12 combined)
       - Pick duration `#ccFramesSelect` (124 | 243 | 362) + optional `#ccChainCheck` (hidden on Clip #1; unlimited chain runs on Clip #2..N; mutually exclusive with `start_frame`)
       - Enter plain-English situation (`#ccSituationInput`) + optional Verbatim / Dialogue / Camera
  2. Click `#ccCompileAddBtn` -> `compileAndAddCustomClip()` (`L11717`):
       - POST `/api/channels/<cid>/clips/compile` (`L25094`)
       - Handler calls `platodoom.episode_compiler.compile_single_custom_clip()` (`platodoom/episode_compiler.py:4747`)
         -> validates via `platodoom/channels.py`: `validate_clip_num_frames`, `resolve_clip_continuation`, `validate_clip_frame_roles`, `validate_detailed_description_shot_timecodes`
       - Returns compiled clip dict (`clip_index`, `num_frames`, `duration_sec`, `chain_from_previous`, `continuation` [6-key dict], `seed`, `prompt`, `references`, `voice_references`)
       - Appends to `kcState.draft.clips[]`, runs `reindexKcDraftClips()`, `syncKcDraftAssetsAndMusic()`, `syncKcDraftDialogueMode()`, resets composer (including `chainFromPrevious = false`), calls `renderKcDraft()` + `renderCustomClipComposer()`
  3. Review / Edit / Reorder / Re-Roll in `#kcArcStrip` + `#kcClipList` (`renderKcDraft()` `L14788`):
       - Move Up/Down (`moveKcDraftClip` `L11620`), Remove (`removeKcDraftClip` `L11703`), Duration select (`frameSel` `L14937`), Per-clip Chain toggle (`clipChainCb` `L15061`), Per-clip Keyframe role & Middle Frame timestamp (`L15158–L15237`), Seed edit (`L14987`), Live prompt textarea edit (`checkRef2vaTechnicalGuards` `L14172`)
       - Re-Roll Clip (`rerollKcClip` `L16225`) -> POST `/api/channels/<cid>/reroll-clip` (`L25513`) -> `reroll_single_clip()` (`platodoom/episode_compiler.py:3927`)
  4. Publish / Launch:
       - `#kcPublishBtn` (`L17108`) -> POST `/api/channels/<cid>/episodes/publish` (`L25610`) -> `ChannelGCSStore.publish_episode_manifest()` -> `validate_episode_manifest()` -> writes `channels/<cid>/episodes/<ep_id>/episode.json` to `{GCS Single Source of Truth}`
       - `#kcOpenColabTabBtn` / `#kcAutorunColabBtn` -> `launchKcColabRun()` (`L13303`) -> POST `/api/channels/<cid>/colab/launch` (`L25844`)
```

---

## 3. Existing Part 1 Modules & Exports to Reuse / Mirror Exactly

### 3.1 `platodoom/channels.py` Authoritative Constants & Functions
- **Constants (`L83–L135`):**
  - `MIN_EPISODE_CLIPS = 1` (no `MAX_EPISODE_CLIPS`; no `MAX_CHAIN_RUN_FRAMES`)
  - `SEED_BANK_MONTAGE_MIN_CLIPS = 3`, `SEED_BANK_MONTAGE_MAX_CLIPS = 8` (bounded in `get_channel_preferences` `L5423` and `save_channel_preferences` `L5716–L5738`)
  - `CANONICAL_CLIP_NUM_FRAMES = (124, 243, 362)`, `MAX_CLIP_NUM_FRAMES = 362`, `CLIP_FPS = 24`
  - `CONTINUATION_OVERLAP_FRAMES = 39`, `LEGACY_CONTINUATION_OVERLAP_FRAMES = 22`
  - `CONTINUATION_OVERLAP_VIDEO_TOKENS = 12`, `CONTINUATION_OVERLAP_AUDIO_TOKENS = 65`
  - `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES = 5`, `CONTINUATION_EXTENSION_STRIDE_FRAMES = 51`
  - `VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`
  - `KEYFRAME_EDGE_MARGIN_SEC = 0.5`, `SHOT_END_MIN_REMAINING_SEC = 0.5`
  - `CHAIN_CONTINUATION_PRESETS` (`L102–L127`):
    - `124`: `{ overlap_frames: 39, extension_frames: 102, window_frames: 141, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `4.25s`, window `5.88s`, default middle `2.0s`, valid `[Shot N]` `[2.125s, 5.38s]`, valid `Middle Frame` `[0.50s, 3.75s]`
    - `243`: `{ overlap_frames: 39, extension_frames: 204, window_frames: 243, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `8.50s`, window `10.12s`, default middle `4.0s`, valid `[Shot N]` `[2.125s, 9.62s]`, valid `Middle Frame` `[0.50s, 8.00s]`
    - `362`: `{ overlap_frames: 39, extension_frames: 306, window_frames: 345, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `12.75s`, window `14.38s`, default middle `6.5s`, valid `[Shot N]` `[2.125s, 13.88s]`, valid `Middle Frame` `[0.50s, 12.25s]`
    - Optional manifest `51m` extensions preserved by `resolve_clip_continuation`:
      - `153f` → `window_frames = 192`, visible `6.38s`, window `8.00s`, default middle `3.0s`, valid `[Shot N]` `[2.125s, 7.50s]`, valid `Middle Frame` `[0.50s, 5.88s]`
      - `255f` → `window_frames = 294`, visible `10.62s`, window `12.25s`, default middle `5.5s`, valid `[Shot N]` `[2.125s, 11.75s]`, valid `Middle Frame` `[0.50s, 10.12s]`
- **Functions:**
  - `resolve_clip_continuation(num_frames, *, chain_from_previous, raw_continuation=None)` (`L842–L1035`) — fail-fast precedence: `> 362` → `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`; `overlap_frames == 22` → `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`; invalid grid/tokens → `INVALID_RELAY_CONTINUATION_GRID`.
  - `effective_clip_visible_frames(...)` (`L1038`), `effective_clip_visible_duration_sec(...)` (`L1057`), `effective_clip_window_duration_sec(...)` (`L1072`), `default_middle_keyframe_sec(...)` (`L1101`), `keyframe_time_to_frame_index(...)` (`L1124`).
  - `validate_clip_frame_roles(...)` (`L1158–L1308`) — enforces `[0.5, visible_duration_sec - 0.5]`, `CHAIN_START_FRAME_CONFLICT`, `DUPLICATE_KEYFRAME_ROLE`, `INVALID_STYLE_FRAME_ROLE`, `INVALID_KEYFRAME_TIMESTAMP`.
  - `validate_detailed_description_shot_timecodes(...)` (`L1386–L1560`) — enforces `min_cut_sec = round(39/24 + 0.5, 3) = 2.125` and `max_cut_sec = round(window_duration_sec - 0.5, 2)`.
  - `partition_episode_render_segments(clips)` (`L1674–L1774`) & `validate_episode_manifest(...)` — unlimited `1..N` clips and unlimited continuous chains, syncing root seed across each contiguous chain run.

### 3.2 `platodoom/episode_compiler.py` Functions Called by `platodoom/films.py`
- `compile_single_custom_clip(..., clip_index=1, chain_from_previous=False, previous_clip=None, chain_run_prior_frames=0, continuation=None, ...)` (`L4747–L4920`) — accepts `continuation` (optional explicit dict validated fail-fast by `resolve_clip_continuation`), unlimited `clip_index >= 1`, and ignores `chain_run_prior_frames` as a no-op.
- `reroll_single_clip(request, *, channel_manifest=None, ...)` (`L3927–L4550`) — accepts `request["continuation"]`, `request["num_frames"]`, `request["chain_from_previous"]`, preserves optional `153f`/`255f` extensions when `num_frames` unchanged, and propagates root seed across contiguous followers.
- `reindex_custom_clips(clips)` (`L4552–L4601`) — resets Clip #1 `chain_from_previous = False`, preserves unlimited chain runs, syncs root seed across each chain run, and fails fast on legacy `22f`.

---

## 4. Required Code Edits, Gaps & Exact Callers (Part 2 Implementation Checklist)

### 4.1 Critical Python HTTP Route Gap in `platodoom/films.py`
1. **`POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:25094–25156`):**
   - **Gap (Fail-Fast Breach — EC-03):** Currently does **NOT** forward `continuation` from `body` to `compile_single_custom_clip(...)` (`L25124–L25154`). As a result, a raw API request passing `continuation: {"overlap_frames": 22, ...}` or invalid non-`51m` `{"overlap_frames": 39, "extension_frames": 119, ...}` or `{"overlap_frames": 39, "extension_frames": 357, ...}` is silently overwritten with the default canonical preset instead of raising HTTP 400 (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` / `INVALID_RELAY_CONTINUATION_GRID` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), and valid optional `153f`/`255f` extensions sent to `/clips/compile` are silently clobbered!
   - **Required Edit:** Pass `continuation=body["continuation"] if "continuation" in body else None` to `compile_single_custom_clip(...)`.
   - **Also check `clip_index` parsing (`L25144`):** `int(body.get("clip_index") or 1)` silently coerces `0` to `1` and raises raw `ValueError` (HTTP 500) on malformed non-integer `clip_index`; parse safely (`1` when omitted/`None`/`""`, fail-fast `FilmsValidationError("INVALID_CLIP_INDEX", ..., status_code=400)` if `< 1` or boolean/non-int, while allowing any `>= 1` including `25`, `40`, `105`).
   - **Verify adjacent routes (already delegating to Part 1 unlimited validators):**
     - `POST /api/channels/<cid>/reroll-clip` (`L25513–L25608`) passes full `body` dict directly to `reroll_single_clip()` — no `24`-clip cap in handler (`L25542` uses `len(draft_obj["clips"])`).
     - `POST /api/channels/<cid>/episodes/publish` (`L25610–L25621`) passes `manifest_obj` directly to `ChannelGCSStore.publish_episode_manifest()` — unlimited `1..N` clips & chains already supported.
     - `POST /api/channels/<cid>/colab/launch` (`L25844–L25890`) & `POST /api/channels/<cid>/batch/enqueue` (`L25915–L26000`) — no `24`-clip or `1440f` caps.

### 4.2 Embedded JS Continuation Grid, Preset Math & Exact Precision Fixes (`platodoom/films.py`)
1. **Replace `KC_CHAIN_CONTINUATION` & Remove `KC_MAX_CHAIN_RUN_FRAMES` (`L10343–L10356`):**
   - Replace old `22 / {119, 238, 340}` map (`L10349–L10353`) with exact Choice A `39f`/`51m` constants & 6-key preset map:
     - `KC_CONTINUATION_OVERLAP_FRAMES = 39`
     - `KC_VALID_CHAIN_EXTENSION_FRAMES = [102, 153, 204, 255, 306]`
     - `KC_CHAIN_CONTINUATION`:
       - `124`: `{ overlap_frames: 39, extension_frames: 102, window_frames: 141, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
       - `243`: `{ overlap_frames: 39, extension_frames: 204, window_frames: 243, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
       - `362`: `{ overlap_frames: 39, extension_frames: 306, window_frames: 345, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
   - Add transparent chained labels to `KC_CUSTOM_FRAME_PRESETS` (`L10343–L10347`) or helper `kcCustomFrameOptionLabel(frames, chained)`:
     - Unchained: `5s (124f)`, `10s (243f)`, `15s (362f)`
     - Chained: `5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)` (clearly contains `5s (4.25s chained` / `10s (8.50s chained` / `15s (12.75s chained` and exact extension frames).
   - **Remove `KC_MAX_CHAIN_RUN_FRAMES = 1440`** (`L10355`) and dead cap helpers `kcComputeTrailingChainFrames` (`L10471–L10485`) and `kcComputeChainRunFramesIfEnabled` (`L10487–L10507`).
2. **Update `kcResolveContinuation`, `kcVisibleFramesForClip`, `kcVisibleDurationForClip`, `kcWindowDurationForClip` (`L10376–L10405`):**
   - Accept optional 3rd param `existingCont = null` so valid optional `51m` extensions (`153f`/`255f`) with `overlap_frames === 39` are preserved rather than overwritten, and always return all 6 canonical keys (`overlap_frames`, `extension_frames`, `window_frames`, `overlap_video_tokens`, `overlap_audio_tokens`, `seam_video_holdback_frames`).
   - Pass `clip.continuation` through callers (`reindexKcDraftClips`, `renderKcDraft`, `checkRef2vaTechnicalGuards`, `kcClampMiddleFramesForClip`, `rerollKcClip`).
3. **Fix `kcDefaultMiddleSec` (`L10407–L10421`) — Exact Parity with `platodoom/channels.py:1101`:**
   - Old hardcoded chained defaults (`2.5 / 5.0 / 7.0`) are STALE for `4.25s / 8.50s / 12.75s`!
   - Update chained defaults to match Python `default_middle_keyframe_sec()` identically:
     - `124` chained (`4.25s`) → `2.0`
     - `243` chained (`8.50s`) → `4.0`
     - `362` chained (`12.75s`) → `6.5`
     - Optional `153f` (`6.38s`) → `3.0`; `255f` (`10.62s`) → `5.5` (derived via `Math.round((vis / 2.0) * 2.0) / 2.0` clamped to `[0.5, vis - 0.5]`).
4. **CRITICAL Numeric Rounding Fix #1 — `Middle Frame` Upper Bound (`.toFixed(1)` → `.toFixed(2)`):**
   - **Empirically Verified V8 Bug:** In Node/Chromium, `(4.25 - 0.5).toFixed(1) === "3.8"` (exceeds Python strict max `3.75`!) and `(12.75 - 0.5).toFixed(1) === "12.3"` (exceeds Python strict max `12.25`!). Submitting either clamped value triggers `HTTP 400 INVALID_KEYFRAME_TIMESTAMP`!
   - **Exact 5 locations to fix:**
     - `kcClampMiddleFramesForClip` (`L10511`, `L10520`)
     - `renderCustomClipComposer` (`L11174`, `L11260`, `L11269`, `L11272`)
     - `renderKcDraft` (`L15149`, `L15213`, `L15221`, `L15224`)
   - Use `.toFixed(2)` for `maxMid` and clamped values (`3.75`, `8.00`, `12.25`, `5.88`, `10.12`, unchained `4.50`, `9.62`, `14.58`), and set `kfInp.step = "0.25"` (or `"any"` / `"0.05"` so HTML5 native validation accepts `3.75` and `12.25` as well as `0.5` increments).
5. **CRITICAL Numeric Rounding Fix #2 — Chained `[Shot N]` Lower Cut Bound (`.toFixed(2)` → `.toFixed(3)`):**
   - **Empirically Verified V8 Bug:** In `checkRef2vaTechnicalGuards` (`L14262–L14315`), `(39 / 24.0 + 0.5).toFixed(2) === "2.13"`, which falsely rejects `[Shot 2] At 00:02.125` even though `platodoom/channels.py:1414` uses `round(39/24 + 0.5, 3) = 2.125` and accepts `00:02.125`!
   - **Required Edit (`L14262–L14305`):**
     - Update comment `L14263` from `1.42s` to `2.125s`.
     - Fallback overlap `L14270`: `Number(clipCont.overlap_frames || 39)` (not `22`).
     - Compute `const minCutSec = isChainedClip ? Number(((ovFrames / 24.0) + 0.5).toFixed(3)) : 0.5;` (`2.125` exact).
     - Format early-cut error message with `minCutSec.toFixed(3)` when chained (`2.125s`) and `minCutSec.toFixed(2)` when unchained (`0.50s`).
     - Pass `clip && clip.continuation` into `kcResolveContinuation` and `kcWindowDurationForClip` so chained bounds `[2.125s, 5.38s|7.50s|9.62s|11.75s|13.88s]` match Python identically.

### 4.3 Removal of ALL `24`-Clip & `60s`/`1,440f` Chain Caps + Transparent Chained UI Labels (`platodoom/films.py`)
Every single site audited across `platodoom/films.py`:
- **HTML copy & tooltips:**
  - `L6494` (`#chEpisodeModeToggle`): `Custom Clip Builder (1&ndash;24 Clips)` → `Custom Clip Builder (Unlimited Clips)`
  - `L6498` (`#chEpisodeModeToggle` hint): `1&ndash;24 independent clips` → `unlimited independent or chained clips`
  - `L6801` (`#kcBuilderModeCustomBtn`): `Custom Clip Builder (1&ndash;24 Clips)` → `Custom Clip Builder` (or `Custom Clip Builder (Unlimited)`)
  - `L6875` (`#ccChainLabel` `title`): `22-frame latent tail (max 60s / 1,440f continuous chain run)` → `39-frame latent tail (unlimited continuous relay chain; net +4.25s / +8.50s / +12.75s)`
  - `L7002–L7003` (`#kcClipList` initial empty state) & `L14803` (`renderKcDraft` empty state): remove `1&ndash;24` cap wording (`Compile or Author a Ref2VA Episode` / `author unlimited independent or chained clips`).
  - `L7903` (`#newChannelModal` Ref2VA description): `1&ndash;24 clip Custom Builder` → `Unlimited Custom Clip Builder`.
- **Mode pill formatting (remove `/24 Clips`):**
  - `L11093` (`setKcBuilderMode`), `L11616` (`reindexKcDraftClips`), `L12018` (`updateKcComposerButtons`):
    - Change `` `Custom Clip Builder · ${cnt}/24 Clips` `` → `` `Custom Clip Builder · ${cnt} ${cnt === 1 ? "Clip" : "Clips"}` `` (e.g., `Custom Clip Builder · 37 Clips`).
- **Composer (`renderCustomClipComposer` `L11118–L11578` & `compileAndAddCustomClip` `L11717–L11880`):**
  - Remove `trailingChainFrames`, `nextExtFrames`, `chainWouldExceedCap`, `chainDisabled`, `"Chain limit 60s reached — leave OFF for a fresh cut"` (`L11141–L11168`). Keep ONLY `isFirstClip` gating (Clip #1 hides/disables Chain toggle; Clip #2..N ALWAYS allows toggling Chain ON with zero cap).
  - **Transparent chained duration labels on `#ccFramesSelect` (`L6866–L6870`):** Dynamically update `<option>` labels inside `renderCustomClipComposer()` whenever `Boolean(cc.chainFromPrevious)` is ON (`5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)`) vs OFF (`5s (124f)`, `10s (243f)`, `15s (362f)`), while keeping `<option value>` strictly `"124"`, `"243"`, `"362"`.
  - Remove `atMaxClips = curDraftLen >= 24` and `"Max 24 Clips Reached"` (`L11570–L11574`).
  - Remove `if (existingClips.length >= 24)` alert guard (`L11730–L11732`).
  - Remove `chain_run_prior_frames` from `/clips/compile` request body (`L11766`).
- **Draft Reindex & Card Rendering (`reindexKcDraftClips` `L11579`, `renderKcDraft` `L14788`):**
  - `reindexKcDraftClips` (`L11579–L11618`): Remove `curChainRunFrames + cont.extension_frames > KC_MAX_CHAIN_RUN_FRAMES` reset branch (`L11598–L11604`). Preserve Clip #1 reset (`idx === 0` → `chain_from_previous = false`, `continuation = null`), propagate `curChainRootSeed` across unlimited contiguous chained followers (`2..N`), and handle `clip_id` cleanly (`String(idx + 1).padStart(2, "0")` produces `clip_01..clip_99`, `clip_100`, `clip_105`).
  - `renderKcDraft` (`L14788–L15375`):
    - Update `#kcColabWallClockWarn` (`L14817–L14828`): replace stale `passWin <= 260` branch with exact FS-042 window tiers (`<= 124`, `<= 141`, `<= 243`, `<= 294`, else `<= 362`); format total runtime & multi-hour estimates cleanly (`Xh Ym` when `>= 60m`) and reference per-clip GCS relay checkpoints.
    - Update `#kcDraftEpisodeId` (`L14862`): display episode ID + live clip count & total visible runtime (e.g., `ep_... · 35 clips · 7m 28.6s (448.6s)`), using `totalSec` that is already computed at `L14842–L14860`.
    - Update per-clip `frameSel` (`L14937–L14954`): when `isCustomBuilderDraft && isChained`, display transparent chained labels (`5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)`) — and if a clip carries an optional `153f` or `255f` extension, reflect its exact net duration transparently; when unchained, display `5s (124f)`, `10s (243f)`, `15s (362f)`.
    - Update `chainBadge.title` (`L14969`): replace `overlap=22f` / `22 + cVisFrames` with `overlap=39f` / `(clip.continuation && clip.continuation.overlap_frames) || 39` and `39 + cVisFrames`.
    - Update per-clip `clipChainCb` (`L15053–L15069`): remove `mergedIfOn` and `chainDisabled` (`KC_MAX_CHAIN_RUN_FRAMES`) completely; update tooltip to `39-frame latent tail (unlimited continuous relay chain; disables Start Frame on this clip)`.
    - Update `clip-card-foot` `specSpan` (`L15360`): when `isChained`, show transparent chained frames/window (`+${cVisFrames}f / ${cDur.toFixed(2)}s chained · ${cWinFrames}f win @ 24fps`).
    - In `rerollKcClip` (`L16235–L16246`): include `continuation: targetClip && targetClip.chain_from_previous ? (targetClip.continuation || undefined) : undefined` so optional `153f`/`255f` extensions survive UI re-rolls.

### 4.4 Responsive Container Scrolling for `30–100+` Clips (`platodoom/films.py` CSS + JS)
- **`.clip-list` (`L5133`) & `.clip-card` (`L5134`):**
  - Currently `.clip-list` has NO `max-height` or `overflow-y: auto` (35 clips ≈ 16,870px tall; 105 clips ≈ 50,610px tall, pushing `.approve-bar` tens of thousands of pixels off-screen).
  - **Required CSS Edit:** Set `.clip-list { display: flex; flex-direction: column; gap: 12px; max-height: min(72vh, 860px); overflow-y: auto; overscroll-behavior: contain; padding-right: 4px; }` AND add **`flex-shrink: 0;`** on `.clip-card` (CRITICAL: without `flex-shrink: 0`, flex-column squashes all cards vertically instead of scrolling!).
- **`.arc-strip` (`L5114`) & `.arc-seg` (`L5116`, `L14887–L14891`):**
  - Currently `seg.style.flex = "${cVisFrames} 1 0"; seg.style.minWidth = "0";` squashes 30–100+ clips into unreadable `~4px` slivers inside `.arc-strip`.
  - **Required CSS + JS Edit:** Ensure `.arc-strip` stays `overflow-x: auto; max-width: 100%;` and when `draft.clips.length > 8` (or always via `.arc-seg` `min-width: 96px; flex-shrink: 0;` / proportional `flex: ${cVisFrames} 0 auto; min-width: 96px; max-width: 220px;`), every timeline segment remains readable and horizontally scrollable with zero page-level horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`).

### 4.5 Existing Test Suite Impacts & Proven Local Harnesses
1. **Existing Test That MUST Be Updated (`tests/test_fs038_part1_compiler_and_studio.py`):**
   - `test_07_studio_js_syntax_and_runtime_mirror_parity` (`L1083–L1253`) directly extracts `_extract_const("KC_MAX_CHAIN_RUN_FRAMES")` (`L1127`) and tests the old FS-038 `22f` chained timecode bounds (`00:01.420` & `00:10.330` accepted, `00:10.500` rejected at `L1158–L1189`).
   - Part 2 MUST update `test_07_studio_js_syntax_and_runtime_mirror_parity` to assert `KC_MAX_CHAIN_RUN_FRAMES` is removed, `KC_CHAIN_CONTINUATION` uses the `39f`/`51m` grid (`{102, 204, 306}` / `{141, 243, 345}`), and chained 10s (`243f`, window `10.12s`) accepts `00:02.125` and `00:09.620` while rejecting `00:01.800` and `00:09.800`!
2. **Existing Regression Suites to Re-Run Green (Must Not Break):**
   - `tests/test_fs042_part1_relay_grid_and_caps.py`
   - `tests/test_fs038_part1_compiler_and_studio.py`
   - `tests/test_fs036_long_clips_keyframes_chaining.py`
   - `tests/test_fs034_studio_declutter_and_previews.py`
   - `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part2_prompt_compiler_api_and_ui.py`, `tests/test_fs041_part3_voice_studio_api_and_ui.py`
3. **Proven Local Test Harness Patterns to Reuse for New Part 2 Verification Suite:**
   - **Fake GCS + `FilmsLocalServer` HTTP harness:** `tests/test_fs034_studio_declutter_and_previews.py` (`_FS034GCSState`, `_start_fs034_gcs_server`, `FilmsLocalServer(port=0, gcs_store=gcs, ...)`, session bootstrap via `films_srv.launch_url`) and `tests/test_fs036_long_clips_keyframes_chaining.py` (`_seed_knightcore_store`, `_http_json`, CSRF + session cookie headers).
   - **V8 JS syntax + Node helper mirror harness:** `tests/test_fs038_part1_compiler_and_studio.py` (`node --check` + `node -e` extracted functions; Node `v24.9.0` verified locally).
   - **Live Headless Chromium Playwright E2E Harness (Environment Fact):**
     - `/opt/homebrew/bin/python3` does NOT have `playwright` installed; **`/opt/anaconda3/bin/python3`** HAS `playwright` (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and cached Chromium binaries exist at `/Users/diesel/Library/Caches/ms-playwright/chromium-1260` & `chromium_headless_shell-1260`.
     - Reuse `_launch_playwright_chromium(pw)` fallback pattern from `tests/test_fs039_part3_profile_ui_and_e2e.py` (`L440–L452`) against live loopback `FilmsLocalServer` (`films_srv.launch_url`) to verify end-to-end in real Chromium:
       1. Switching to `Channels Studio` → `Custom Clip Builder` (zero `1–24` / `/24 Clips` / `Max 24 Clips Reached` / `Chain limit 60s` text).
       2. Authoring `30+` clips (including a continuous `> 60s` / `>= 6`-clip chained run AND EC-12 mixed unchained + chained segments AND `105`-clip stress/draft load) via real UI clicks/HTTP `/clips/compile` → verifying `#kcModePill`, `#kcDraftEpisodeId` runtime summary, transparent chained duration labels (`5s (4.25s chained`, `10s (8.50s chained`, `15s (12.75s chained`), `Middle Frame` default/clamped bounds (`2.0/4.0/6.5`, max `3.75/8.00/12.25`), chained `[Shot N]` guard chips (`00:01.800` error, `00:02.125` OK, `00:13.880` OK, `00:14.100` error), reorder/delete Clip #1 auto-resetting `chain_from_previous` + root seed propagation, scrollable `#kcClipList` (`scrollHeight > clientHeight`, `.approve-bar` reachable) & horizontally scrollable `#kcArcStrip` with zero page horizontal overflow (`scrollWidth <= innerWidth`), zero console/page errors, and live `Publish to GCS` succeeding!
       3. Verifying untouched tabs (`Reference Library`, `Seed Bank Montage` `3..8` clip buttons, `Image Studio`, `Voice Studio`) remain intact with zero JS console errors.

