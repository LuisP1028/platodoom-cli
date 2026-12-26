# Refined Specification (Auto-Bridged Stage 1 for FS-038 Part 2 Run `20261226T211759-124-gh6z`)

## Active FS-038 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T211759-124-gh6z/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261226T211759-124-gh6z/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns Cells 2/4/5 of the 3 episode notebooks and Part 2 notebook graph/crop pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261226T211759-124-gh6z` for merge before running `scan-plan-implement-fs038-part3.mts`.

## FS-038 PART 2 OF 3 Governance, Notebook Graph Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). Zero wheel-reinvention, zero custom diffusion hacks, fail-fast on missing/insufficient VRAM, and empirical AST/graph/Pillow verification.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Part 3 Audio Mastering Deferred):**
  - **IN SCOPE (ALL 3 EPISODE NOTEBOOKS: `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`):**
    1. **Unconditional Removal of `MiniMaxH3ContextWindows` for `<= 362f` Passes (§2.1, EC-08):**
       - Set `context_windows_for_long = False` across ALL supported GPU tiers (`>= 21.0 GiB`: L4-24GB, A100-40GB, A100/H100-80GB) in `resolve_minimax_precision_and_vae` while strictly preserving the 3-tier quantized checkpoint/VAE selection (`< 21 GiB` hard fail, `21–34.9 GiB` `w6a8` / `fp8_scaled` fallback, `35–69.9 GiB` `int8_convrot` / `fp8_scaled` fallback, `>= 70 GiB` `bf16` + `fp16`) and the `< 64 GiB` host-RAM guard for `> 720f` `768p` chains.
       - Update startup log banner to print `ContextWindows=OFF (native single-pass <= 362f)` and remove `MiniMaxH3ContextWindows` from required startup `/object_info/` node lists (keep `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`).
       - Remove ALL `MiniMaxH3ContextWindows` node injection from single-clip AND chained segment graph builders (`should_enable_context_windows` returns `False` / omitted; zero `MiniMaxH3ContextWindows` nodes for `124f`, `141f`, `243f`, `260f`, `362f` on 24 GiB, 40 GiB, and 80 GiB GPUs). Never use `sequential_steps > 0` workarounds.
    2. **Fail-Fast GPU VRAM Telemetry Gate (§2.1, EC-09):**
       - Remove every silent `or 80.0` default fallback for `VRAM_GB` / `vram_gb` in Cell 5 graph builders and segment loops; require explicit numeric `VRAM_GB >= 21.0` (either passed explicitly as parameter or populated by Cell 1 in globals) and raise an actionable `RuntimeError` if missing, non-numeric, or `< 21.0`.
    3. **Shared Chain Seed Across Chained Segment Passes (§2.2, EC-05/EC-07):**
       - In every chained segment graph builder (`len(segment_clips) >= 2`), share `C_start` (`segment_clips[0]`)'s exact positive integer `seed` across ALL continuation passes in that continuous chain run (`RandomNoise(noise_seed=chain_root_seed)`), matching `ttulttul/ComfyUI-Minimax-H3-Continuation`'s validated continuation contract. Unchained single-clip segments continue using each clip's own seed.
    4. **1:1 Pre-Staged Aspect-Ratio Center-Crop for Pinned Keyframes (§2.4, EC-11):**
       - When staging visual reference images into ComfyUI's `input/` directory before graph submission, inspect each ref's `frame_role` (`start_frame`, `middle_frame`, `end_frame` vs `reference`).
       - For pinned keyframes (`frame_role in {'start_frame', 'middle_frame', 'end_frame'}`), if source aspect ratio differs from target canvas `width / height` by `> 1%` (`abs(src_ar - target_ar) / target_ar > 0.01`), write a center-cropped staged image (EXIF-orientation normalized via Pillow, zero stretching/squishing/letterboxing, lossless/high-quality save) matching exact `width : height` aspect ratio into `comfy_input / dst_name` so **both** `MiniMaxH3ReferenceToVideo` (Qwen3-VL + visual ref latents) and `MiniMaxH3AddGuide` receive identical 1:1 framing.
       - For unpinned `frame_role == 'reference'` images, copy unchanged without cropping.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Zero edits to Cell 6 / `stitch_episode_with_music_bed` / `_apply_platodoom_watermark_standalone` audio filtergraphs (deferred to Part 3), zero edits to `notebooks/MiniMax_H3_Character_Swap*.ipynb`, zero edits to `platodoom/*.py`, `web/`, `bin/`, existing `.sandcastle/scan-plan-implement-fs003..037*.mts`, `.sandcastle/scan-plan-implement-fs038-part1.mts`, `.sandcastle/scan-plan-implement-fs038-part3.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 notebook edits and verification tests.
- **Runtime Verification Hygiene:** Validate every edited `.ipynb` parses cleanly as JSON and every code cell compiles cleanly via Python `ast.parse`; write and run comprehensive `tests/test_fs038_part2_colab_graphs.py` extracting and executing the real notebook functions across all 3 episode notebooks to prove: (a) ZERO `MiniMaxH3ContextWindows` nodes for `124f`, `141f`, `243f`, `260f`, `362f` on 24 GiB, 40 GiB, and 80 GiB GPUs (both single-clip and chained graphs), (b) `< 21 GiB` and missing/None `VRAM_GB` fail fast loudly (no silent `80.0` fallback), (c) chained 2-clip and 3-clip segment graphs reuse `C_start.seed` on every pass's `RandomNoise` node, (d) staging a `1170x1511` `start_frame` / `middle_frame` / `end_frame` for `768x1344` (`9:16`) or `1344x768` (`16:9`) produces a center-cropped image within `1%` of target aspect ratio while leaving unpinned `reference` images uncropped, and (e) update & pass `tests/test_fs036_long_clips_keyframes_chaining.py` + `tests/test_fs038_part1_compiler_and_studio.py` + `tests/test_batch_architecture_and_ui.py`.

## Seed Specification (`functional_specification_038.md`)
# Functional Specification 038: Remediation of Chained-Clip Rendering, Reference Slot Integrity, Keyframe Bridging Continuity & Colab Audio Mastering Defects

**Document ID:** `functional_specification_038`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio UI & `{Custom Clip Builder}`, Single-Clip Re-Roll, Full/Verbatim Episode Compilers, Ref2VA Prompt Validators, `{Public TikTok-Style Website}` `+ Create` & Web API, `{Direct Studio Notebook}` Engine / Turbo8 / Character Swap, `{FIFO Batch Notebook}` Episode Batch / Character Swap Batch, and Local Watermarking)  
**Builds On & Remediates Defects Surfaced After:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture, Visual Styles & Base Zero-LoRA Routing)
- [functional_specification_030.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_030.md) (Per-Image Visual Retention Mode Controls & Physics Advisories)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (`{Public TikTok-Style Website}` `+ Create` Parity & On-Demand Colab Batch Rendering)
- [functional_specification_036.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_036.md) (15-Second Native MiniMax-H3 Clips, Per-Image Keyframe Bridging & Seamless Latent-Tail Clip Chaining)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

---

## 1. Empirical Forensic Baseline (`ep_20261226042703` "RUNNING") & Scope Mandate

### 1.1 Verified Empirical `{errors}` Observed in Live End-to-End Testing
Live inspection of `gs://platodoom-films/channels/red-blue-surrealism/episodes/ep_20261226042703/` (`episode.json`, raw `chain_01_to_02.mp4`, raw `draft_chain_01_to_02.mp4`, mastered `master_ep_20261226042703.mp4`, mastered `draft_master_ep_20261226042703.mp4`, all 5 reference images, and the staged Colab notebooks) paired with upstream `Comfy-Org/ComfyUI`, `ttulttul/ComfyUI-Minimax-H3-Continuation`, and `FFmpeg 6.1.1` source audits empirically proved **seven compounding root-cause defects**:

| Defect ID | Observed Live Symptom (`ep_20261226042703`) | Empirically Proven Architectural Root Cause | Blast Radius Across System |
|---|---|---|---|
| **ERR-01** | **Clip 2 loops the entire scene & spoken line 3×** (~`00:05.0`, ~`00:08.5`, ~`00:11.5`) in BOTH 30-step Base (`768×1344`) and 8-step Turbo (`544×960`). | All 3 episode notebooks auto-enable ComfyUI's `MiniMaxH3ContextWindows` (`context_length=124`, `context_overlap=39`, `split_conds_to_windows=False`, `sequential_steps=0`) whenever GPU VRAM `< 70.0 GiB` and `pass_window > 141f`. For Clip 2 (`260f`), this sliced the pass into 3 overlapping `5.17s` windows (`[0..124]`, `[85..209]`, `[136..260]`), duplicated the entire 4-shot + dialogue prompt into every window, reset MiniMax-H3's MM-RoPE temporal clock to `t=0` per window, stripped Clip 1's `MiniMaxH3LatentTailGuide` (`0..22f`) out of Windows 2 & 3, and provided **zero** VRAM reservation relief because ComfyUI's packed-latent sampler wrapper skips clamping on MiniMax-H3. | Every `10s` (`243f`/`260f`) and `15s` (`362f`) clip — **unchained or chained** — rendered on A100-40GB or L4-24GB across Engine, Turbo8, and Episode Batch notebooks. |
| **ERR-02** | **Dealer (`platodoom_angle.jpeg`, Slot 4) completely vanished**; poker table silhouette used as dealer instead. Clip 2's prompt defined `<Subject 3>` as "the dealer from `<Picture 3>`" (the poker table!) and `<Subject 4>` as "the poker table environment from `<Picture 4>`" (`platodoom_angle.jpeg`!). | Post-LLM prompt hydration unconditionally ran an episode-to-clip slot remapper on **already clip-local** LLM output, constructing synthetic episode slots in forced category order (`person -> item -> set -> style`). Because Clip 2 attached `[person, person, set, person]` with zero pinned keyframes, the remapper computed `{3: 4, 4: 3}` and inverted slots `3` and `4` across `subject_definitions`, `summary`, and `detailed_description`. Downstream formatting then silently overwrote the mismatched `retention_analysis` lines back to the real asset kinds, hiding the inversion from prompt validation. | **All 4 compiler entrypoints:** `{Custom Clip Builder}` (LLM + Verbatim), `{Public TikTok-Style Website}` `+ Create`, Single-Clip Re-Roll (which also drops `<Subject 4>` in scenario adaptation and collides on duplicate `set_1` IDs in top-level `assets`), and Full/Verbatim Episode Compile whenever unselected library items exist. |
| **ERR-03** | **Clip 1 → Clip 2 seam (`f123 → f124`) is a 1-frame hard jump cut** (30-step Base, `MAE = 85.79`) or **blue neon swirl-morph** (`f133..f145`, Turbo8) instead of a continuous continuation. | Upstream `ttulttul/ComfyUI-Minimax-H3-Continuation` node pins are wired accurately (Turbo8 frames `124..132` proved `MiniMaxH3LatentTailGuide` was read with `MAE = 3.97`). The seam broke due to four compounding faults: (a) **ERR-01** compressed Clip 2's Window 1 to `102` visible frames (`4.25s`), forcing instant abandonment of Clip 1's tail; (b) chained Clip 2 ignored Clip 1's front-facing camera framing and randomly drew a 180° opposite `"Behind-and-Side Handheld"` framing while teleporting straight into an incompatible room (`IMG_2608.jpg`); (c) `[Shot 1]` and timed cuts `[Shot N] At MM:SS.mmm` ignored the `+0.917s` (`22f`) hidden overlap window occupied by Clip 1's tail; and (d) Clip 2 minted an independent random seed (`506627515` vs Clip 1 `2097670040`) instead of sharing the chain's initial seed per upstream continuation contract. | Every chained clip (`chain_from_previous = true`) in `{Custom Clip Builder}`, Single-Clip Re-Roll, and all 3 episode notebooks. |
| **ERR-04** | **Clip 1's pinned `Start Frame` (`IMG_2606.jpg`) held for only 4 frames (`f0..f3`) then hard-cut to a plain white gridded studio (`f4..f52`)** during dialogue before cutting back to the blue tunnel (`f53..f123`) in 30-step Base. | Not a VAE, INT8, or `FRAME_PER_TOKEN` failure (`f0..f3` matched center-cropped `IMG_2606.jpg` to `MAD = 2.51`; cuts occurred cleanly mid-patch at `3→4` and `52→53`). Caused by: (a) toggling **"Keep as-is"** (`provenance_override="stylized"`) + **"Full (`fully_preserved`)"** on raw white-studio ortho photos (`me_suit.jpeg`, `brit_ortho.jpeg`) **silently suppressed** the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` physics warning because both UI and backend checked the overridden provenance instead of the underlying raw provenance; (b) the resulting prompt claimed the white-studio photos already carried dark surrealist styling while demanding immediate close-up lip-sync on characters shown only as ~25px distant silhouettes in `IMG_2606.jpg`, with no opening scale/identity bridge and reinforced by `"studio-like space"` soundscape wording. | Any stylized clip combining raw studio/ortho character photos with a pinned `Start Frame` or dark stylized environment in Local Studio and Public `+ Create`. |
| **ERR-05** | **Pinned keyframe geometry mismatch:** `IMG_2606.jpg` (`1170×1511`, AR `0.774`) entered `MiniMaxH3ReferenceToVideo` / Qwen3-VL uncropped (`896×1152`) while entering `MiniMaxH3AddGuide(frame_idx=0)` with a **26.2% horizontal center-crop** (`768×1344`). | Notebooks delegated keyframe cropping solely to `MiniMaxH3AddGuide`'s internal center-crop while staging the raw uncropped file for `MiniMaxH3ReferenceToVideo`, violating FS-036 §3.1 #4's uniform center-crop contract and feeding two conflicting geometries for the same `<Picture k>` anchor. | All pinned `Start Frame`, `Middle Frame`, and `End Frame` images whose source aspect ratio differs from target `9:16` or `16:9` across all 3 episode notebooks. |
| **ERR-06** | **Final mastered audio deterministically cut off `0.612s` early** (`15.075s` raw → `14.463s` mastered in BOTH `master` and `draft_master`), deleting the final spoken word (`"cards"`), fade-out, and CRT shutdown SFX while leaving an audible end click. | Upstream **FFmpeg 6.1.1** (`Lavf60.16.100`, preinstalled on Ubuntu 24.04 / Google Colab) contains a confirmed bug in `libavfilter/af_amix.c` (`activate()`): when `[0:v]` (13 H.264 decoder threads on Colab's 12-vCPU VM) pulls ahead of `[3:a]` (`crt_sfx.wav`), Input 0 hits EOF with `0.612s` still in `amix`'s FIFO and `af_amix.c` immediately zeroes `input_state[0]` and discards the remaining audio. Empirically reproduced 1:1 to exact sample count (`694,224` samples, `679` AAC frames). A parallel early-EOF truncation (`-0.630s`) also hits `sidechaincompress` on FFmpeg 6.1.1, and stacking `alimiter` twice (default `level=true`) adds `+0.89 dB` unintended gain and `~10ms` A/V lag. | **All 6 mastering/watermarking surfaces:** Engine, Episode Batch, Turbo8, Character Swap, Character Swap Batch notebooks, and local watermarking (`platodoom/watermark.py`) on Linux/FFmpeg 6.x. |
| **ERR-07** | **Stray `[cite: 11]` citation tag** leaked into `visual_style.prompt` across channel config and compiled clips; plus silent `80.0 GiB` VRAM fallback in notebook Cell 5 if Cell 1 was skipped. | User-pasted citation text in custom visual styles was propagated unsanitized into prompts, and notebook rendering cells silently defaulted missing GPU VRAM telemetry to `80.0 GiB` instead of failing fast. | Custom Visual Style resolution across Studio/Web API and out-of-order notebook execution hygiene. |

### 1.2 Non-Negotiable Mandates & Scope Boundaries

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements (`DO NOT CODE YET`):** This specification exhaustively defines desired `{functionality}`, external manifest/API/ComfyUI/FFmpeg contracts, state transitions, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper method signatures, internal variable names, regex patterns, and mechanical diffs.
> 2. **Zero Wheel-Reinvention & Zero Hacky Workarounds:**
>    - Keep MiniMax-H3 execution strictly inside its native `<= 362`-frame (`15.08s`) trained single-pass ceiling using ComfyUI's native FlashAttention-2 + built-in async block prefetch — **never** re-introduce sliding context windows (`MiniMaxH3ContextWindows`), custom diffusion math, custom latent-flush hacks, or `sequential_steps` workarounds on `<= 362f` passes.
>    - Keep `ttulttul/ComfyUI-Minimax-H3-Continuation`'s validated native 3-node graph (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`) intact.
>    - Fix FFmpeg 6.1.1 audio truncation by replacing `amix` with standard FFmpeg deterministic stereo channel merging (`amerge` + unity-gain `pan`) on explicitly duration-aligned streams — **never** use `amix=duration=longest` (proven trap that leaves `ffprobe` looking healthy while silently muting the final `~0.6s` of dialogue to `-240 dB`!).
> 3. **Fail Fast, Never Mask Failures:** Every structural breach (slot inversion, kind/dialogue contradiction, locked retention marker mismatch, missing GPU telemetry, or post-encode A/V duration drift `> 0.10s`) MUST raise an explicit, actionable error instead of silently overwriting, dropping, or publishing corrupted artifacts.
> 4. **Preserved Invariants & Explicit Non-Goals:**
>    - **Unchanged:** FS-028 render profile registries (`realism_30step`, `base_30step`, `base_20step`, `turbo_8step`) and their existing step counts/samplers/schedulers (`beta` / `res_multistep` / `euler`) remain unchanged in this specification (any future `beta` vs `simple` Base scheduler evaluation is deferred to an isolated A/B test after these 7 root-cause defects are fixed).
>    - **Unchanged:** FS-036's canonical presets (`5s = 124f`, `10s = 243f`, `15s = 362f`), chained continuation presets (`22+119=141f`, `22+238=260f`, `22+340=362f`), hard `<= 362f` single-pass ceiling, hard `<= 1,440f` (`60.0s`) continuous chain-run ceiling, `< 64 GiB` host-RAM guard for `> 720f` `768p` chains, `Seed Bank Montage` UI/prompting, and `Character Swap` `<= 15.0s` cap remain fully intact (except Character Swap notebooks receive the ERR-06 audio mastering fix).

---

## 2. Functional Requirements

### 2.1 Requirement Area 1 — Native Single-Pass Execution Without `MiniMaxH3ContextWindows` (Fixes ERR-01 & ERR-07)

Supersedes FS-036 §3.4's `< 70 GiB` Context Windows auto-enable rule across all three episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`):

1. **Unconditional Removal of `MiniMaxH3ContextWindows` on Native Trained-Range Passes (`<= 362f`):**
   - `MiniMaxH3ContextWindows` MUST remain **OFF** (omitted from the ComfyUI prompt graph) for **all** unchained and chained passes `<= 362` frames across **all** supported GPU tiers (`>= 21.0 GiB`: L4-24GB, A100-40GB, A100/H100-80GB).
   - Every `5s` (`124f` / `141f`), `10s` (`243f` / `260f`), and `15s` (`362f`) pass executes with full native global temporal attention across its entire sampled window so:
     - Multi-shot timestamps (`[Shot N] At MM:SS.mmm`) execute once on a single global timeline,
     - Spoken dialogue (`<d>...</d>`) performs once without sliding-window repetition,
     - `MiniMaxH3LatentTailGuide` (frames `0..21`) and `MiniMaxH3AddGuide` (`start_frame` / `middle_frame` / `end_frame`) condition the entire pass coherently.
   - Startup node verification MUST continue validating `MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, and `MiniMaxH3AppendContinuation`, and MUST NO LONGER require or enable `MiniMaxH3ContextWindows` for `<= 362f` rendering.
2. **Revised Official 3-Tier Colab Precision & Memory Policy:**

| Detected GPU VRAM (`vram_gb`) | Typical Colab Tier | Official `Comfy-Org/MiniMax-H3` Ref2VA Diffusion Checkpoint | Video VAE | `5s`, `10s` & `15s` Passes (`<= 362f`) |
|---|---|---|---|---|
| **`< 21.0 GiB`** or unprobed | T4 (16 GB) / invalid | **HARD FAIL FAST** before download or graph build | — | Blocked |
| **`21.0 – 34.9 GiB`** | **L4 (24 GB)** | `pruned_w6a8` (~16 GB; deterministic `pruned_fp8_scaled` fallback if W6A8 kernel unsupported) | `video_vae_int8_convrot` *(or `fp16` fallback)* | **Context Windows OFF** — native single-pass + ComfyUI built-in block prefetch (retains `< 64 GiB` host-RAM guard for `> 720f` `768p` chains) |
| **`35.0 – 69.9 GiB`** | **A100 (40 GB)** | `pruned_int8_convrot` (~21 GB; deterministic `pruned_fp8_scaled` fallback if INT8 convrot kernel unsupported) | `video_vae_int8_convrot` *(or `fp16` fallback)* | **Context Windows OFF** — native full-resident single-pass (`~29–32.5 GiB` peak) |
| **`>= 70.0 GiB`** | **A100 / H100 (80 GB)** | `pruned_bf16` (~40 GB) | `video_vae_fp16` | **Context Windows OFF** — native full-resident single-pass |

3. **Fail-Fast GPU Telemetry Hygiene (No Silent `80.0 GiB` Default):**
   - Rendering cells MUST read the probed GPU VRAM value established at runtime initialization and fail fast with an actionable error if VRAM telemetry is missing, non-numeric, or `< 21.0 GiB` — NEVER silently fallback to `80.0 GiB`.
   - Precision-selection startup logs MUST explicitly report `ContextWindows=OFF (native single-pass <= 362f)`.

---

### 2.2 Requirement Area 2 — Chained-Clip Continuity: Camera Inheritance, Overlap-Aligned Timeline, Shared Chain Seed & Visual Transition Guidance (Fixes ERR-03)

Applies to `{Custom Clip Builder}`, Single-Clip Re-Roll, manifest validation, and all three episode notebooks whenever `chain_from_previous == true` on Clip `i` (`i >= 2`):

1. **Deterministic Camera Framing Inheritance on Chained Clips:**
   - When compiling a chained clip (`chain_from_previous == true`) and the operator leaves Camera Framing unset or set to `"auto"`, the compiler MUST **inherit `Clip i-1`'s `camera_style_id` and `camera_style_label`** (never draw a random contrasting camera style from the channel's camera bank!).
   - If the operator **explicitly** selects a different camera framing on a chained clip, the compiler MUST instruct the prompt author that `[Shot 1]` still opens from `Clip i-1`'s ending camera vantage/direction during the opening handoff (`00:00.000–00:00.917`) and transitions smoothly into the operator's requested camera framing via continuous camera motion or an intentional timed `[Shot 2]` cut strictly after the overlap.
   - Previous-clip continuity context passed into the prompt compiler MUST explicitly include `Clip i-1`'s `camera_motion` / `camera_style_label`, ending visual state, attached environment/keyframe descriptions, and soundscape.
2. **Exact Sampled-Window Time Axis (`+0.917s` / `22f` Overlap Offset) for Chained Prompts & Timed Cuts:**
   - On every chained clip, MiniMax-H3 samples a `window_frames` timeline (`141f = 5.88s`, `260f = 10.83s`, or `362f = 15.08s`) where:
     - **`00:00.000 .. 00:00.917` (`frames 0..21`)** is physically occupied by `Clip i-1`'s hidden latent tail guide (`MiniMaxH3LatentTailGuide` at `resolved_frame_index = 0`) and discarded during `MiniMaxH3AppendContinuation`.
     - **`00:00.917 .. window_duration_sec` (`frames 22..window_frames-1`)** is Clip `i`'s newly generated visible extension (`4.96s` / `9.92s` / `14.17s`).
   - **Authoring Contract:**
     - The compiler prompt for a chained clip MUST explicitly state both the hidden overlap window (`00:00.000–00:00.917`, carried from Clip `i-1`) and the full sampled window end (`window_duration_sec`), instructing `[Shot 1]` to continue directly inside `Clip i-1`'s ending pose, direction, lighting, and location across `00:00.000–00:00.917` before progressing into Clip `i`'s new beat/destination after `00:00.917`.
     - If Clip `i` attaches a **different location/set** than Clip `i-1` (e.g., moving from a tunnel into a poker room), the compiler MUST explicitly prohibit teleporting into the new room at `00:00.000`; instead, `[Shot 1]` MUST either carry the characters physically out of Clip `i-1`'s ending space into the new set after `00:00.917` OR sustain Clip `i-1`'s ending motion past `00:01.420` before cutting cleanly on an intentional timed `[Shot 2] At MM:SS.mmm` cut.
   - **Deterministic Timed-Cut Validation Bounds (`[Shot N] At MM:SS.mmm`, `N >= 2`):**
     - **Unchained clips (`chain_from_previous == false`):** Every cut timestamp `t_k` MUST satisfy `0.50s <= t_k <= visible_duration_sec - 0.50s` and strict monotonic ordering (`t_2 < t_3 < ...`).
     - **Chained clips (`chain_from_previous == true`):** Every cut timestamp `t_k` MUST live on the sampled window's exact time axis and satisfy:
       $$\text{overlap\_sec} + 0.50\text{s} \;\le\; t_k \;\le\; \text{window\_duration\_sec} - 0.50\text{s}$$
       where `overlap_sec = overlap_frames / 24.0` (`0.917s`), yielding exact valid interior cut ranges:
       - Chained `5s` (`window = 141f / 5.88s`): **`[1.42s, 5.38s]`**
       - Chained `10s` (`window = 260f / 10.83s`): **`[1.42s, 10.33s]`**
       - Chained `15s` (`window = 362f / 15.08s`): **`[1.42s, 14.58s]`**
     - Any `[Shot N] At MM:SS.mmm` on a chained clip with `t_k < 1.42s` (falling inside or colliding with Clip `i-1`'s `0.917s` discarded overlap!) or `t_k > window_duration_sec - 0.50s` MUST fail validation cleanly (`INVALID_SHOT_TIMECODE`).
     - *(Note: This brings `[Shot N]` timing onto the exact same sampled-window coordinate frame already used by `MiniMaxH3AddGuide` for chained `middle_frame` guides at `frame_idx = 22 + round(middle_frame_sec * 24)`.)*
   - **Verbatim Mode Note:** In Verbatim mode on a chained clip, preserve operator-authored prose while validating `[Shot N]` cut bounds against the same chained sampled-window envelope (`[1.42s, window_duration_sec - 0.50s]`).
3. **Shared Seed Inheritance Across Chained Runs:**
   - Matching `ttulttul/ComfyUI-Minimax-H3-Continuation`'s validated continuation contract (fixed seed shared across initial and continuation passes to preserve latent noise-field and condition-augmentation RNG continuity across the splice):
     - **At compile time:** When compiling Clip `i` with `chain_from_previous == true` and the operator does NOT explicitly specify a custom seed override, Clip `i` MUST inherit `previous_clip.seed` (tracing back to the chain run's root clip `C_start`).
     - **At Colab graph-build time (all 3 episode notebooks):** Within every chained segment `[C_start → ... → C_end]`, if a follow-up clip `C_i` lacks an explicit seed override (or matches legacy pre-FS-038 independent seeds — wait: let's be unambiguous! At compile/manifest time, `C_i.seed` is explicitly set to `C_start.seed`, and on Colab, every continuation pass in a chained segment MUST default to `C_start`'s seed unless a manifest explicitly sets an opt-in override field — even simpler and cleaner: **every chained clip in a run inherits `C_start`'s seed at compile time, manifest reorder/toggle time, AND Colab chained segment execution uses `C_start.seed` across all passes of that continuous chain segment!** That guarantees even re-rendering an existing manifest benefits immediately with zero ambiguity!).
     - Unchained clips (`chain_from_previous == false`) continue receiving distinct random positive integer seeds per clip.

---

### 2.3 Requirement Area 3 — Reference Slot Integrity & Fail-Fast Semantic Validation Across All 4 Compiler Paths (Fixes ERR-02)

Applies uniformly to `{Custom Clip Builder}` (LLM & Verbatim), `{Public TikTok-Style Website}` `+ Create` (`POST /api/submissions/scene`), Single-Clip Re-Roll (`POST /api/channels/<cid>/reroll-clip`), Full Episode Compile, and Verbatim Episode Compile:

1. **Zero Destructive Category Re-Mapping on Clip-Local Prompts:**
   - Whenever a clip prompt is compiled or wrapped directly against that clip's ordered `1..K` `references` list (true for `{Custom Clip Builder}` LLM & Verbatim, `{Public TikTok-Style Website}` `+ Create`, Single-Clip Re-Roll, and pre-assigned Episode Compile), the post-processing pipeline MUST **NEVER** re-map `<Subject N>` or `<Picture N>` tokens against a synthetic category-sorted (`person -> item -> set -> style`) slot map — regardless of whether the clip has `0` pinned keyframes or `>= 1` pinned keyframes.
   - Any non-canonical operator click order — including `[person, person, set, person]`, `[set, person]`, `[prop/weapon/vehicle, person]`, `[style, person]`, `[person, set, prop]`, `[person, style, set]`, `[style, prop]` — with **0 pinned keyframes** MUST preserve exact 1:1 identity between operator-attached `picture_slot`, sequential `<Subject 1..S>` ordinal, `subject_definitions`, `summary`, `retention_analysis`, and `detailed_description`.
   - In clip-local mode, token normalization may ONLY map a non-keyframe `<Picture k>` reference in scene body/summary to its exact corresponding `<Subject s>` ordinal from that clip's own layout, while leaving pinned keyframe `<Picture k>` tags untouched as `<Picture k>`.
2. **Legacy Episode-Subset Compaction Safety:**
   - If any legacy episode-level compile path compacts a subset of episode assets into a clip after prompt drafting, the source slot lookup MUST reflect **only** the exact asset slots that were actually presented to the prompt author — NEVER counting unselected GCS library items (e.g., `selected = false` catalog items) that shift subsequent `item`/`set`/`style` ordinals downward and cause slot collisions.
3. **Single-Clip Re-Roll & Top-Level `episode.json` `assets` Integrity:**
   - **Scenario Adaptation Fix:** When Single-Clip Re-Roll adapts operator `situation` text for attached references, any explicit `<Subject N>` / `Subject N` token where `1 <= N <= clip_subject_count` MUST be preserved intact against the clip's full `<Subject 1..S>` layout (NEVER replacing `<Subject 4>` with `"the other person"` solely because a `set` or `prop` occupied an earlier slot!).
   - **Clean Episode-Level `assets` Aggregation:** When `{Custom Clip Builder}` publishes or updates `episode.json -> assets`, aggregated asset lists (`subjects`, `items`, `sets`, `styles`, `voices`) MUST:
     - Strip clip-local fields (`picture_slot`, `frame_role`, `keyframe_time_sec`) so top-level `assets` never carries stale or duplicated clip slots (such as two different sets both claiming `picture_slot: 3`), and
     - Assign globally unique sequential episode-level IDs (`set_1..set_M`, `item_1..item_P`, `style_1..style_Q`) across distinct assets referenced across different clips (never duplicating `set_id: "set_1"` across `IMG_2606.jpg` and `IMG_2608.jpg`).
   - **Clip-Local Re-Roll Slot Binding:** Single-Clip Re-Roll MUST always build and validate its prompt using the target clip's own `references` list — NEVER feeding cross-clip union `episode.assets` into a slot remapper.
4. **Fail-Fast Semantic & Cross-Section Validator Guards (Zero Silent Masking):**
   - **Stop Silently Masking Retention Mismatches:** During prompt formatting, if the compiler emits an explicit `retention_analysis` marker for `<Subject s>` or `<Picture k>` that **contradicts** that slot's resolved locked retention marker (for example, emitting `partially_preserved` on a `fully_preserved` slot due to an upstream slot inversion), the formatter MUST NOT silently overwrite the marker and discard the contradictory prose before validation. Instead, it MUST surface the contradiction to fail-fast validation (`INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) so corrupted prompts abort loudly before saving or rendering. *(Filling default prose when a compiler omits `retention_analysis` entirely in Verbatim mode remains permitted.)*
   - **Complete Kind-vs-Definition Guard:** Reject `"location environment"` phrasing in `subject_definitions` for `kind == "person"` as well as `weapon`, `prop`, `vehicle`, and `style`.
   - **Non-Person Dialogue Guard:** Reject any prompt that assigns an on-screen spoken dialogue speaker ID (`<Subject s> (Sx)` paired with `<d>...</d>`) to a visual reference whose attached `kind` is `"set"` or `"style"` (`INVALID_SPEAKER_SLOT_KIND`).
   - **No Silent Ghost-Reference Papering Over Slot Collisions:** When a compiled LLM prompt omits a required attached `<Subject s>` from both `summary` and `detailed_description` (indicating a dropped reference or slot collision), validation MUST fail fast (`GHOST_REFERENCE_IMAGE`) rather than silently hiding the loss by auto-appending boilerplate sentences like `"Set inside <Subject 3>."` into `summary:` during LLM-compiled runs. *(Verbatim fast-path auto-anchoring of operator prose remains preserved.)*

---

### 2.4 Requirement Area 4 — Keyframe Bridging Continuity, Honest Physics Advisories & Style Hygiene (Fixes ERR-04, ERR-05 & ERR-07)

Applies to Local Studio UI, Public `+ Create`, prompt compilers, visual-style resolution, and all three episode notebooks:

1. **Honest Underlying-Provenance Physics Advisory (No Silent Suppression):**
   - Whenever the active visual style is **stylized** (`is_stylized == true`), both Studio UI and backend retention resolution MUST evaluate the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` high-conflict warning against each visual asset's **underlying stored provenance** (`provenance == "raw_photo"` / `already_stylized == false`) whenever the operator forces `retention_mode == "fully_preserved"` **OR** overrides provenance to `Keep as-is` (`provenance_override == "stylized"`).
   - Toggling `Keep as-is` on a raw studio/ortho photograph MUST NEVER silence this warning; the advisory MUST clearly state that forcing full pixel/lighting preservation on a raw photograph (especially studio/ortho portraits on white backdrops) can pull live-action lighting and white studio backgrounds into a stylized render.
2. **Start-Frame Scale & Identity Continuity Authoring:**
   - Whenever a clip combines a pinned `start_frame` (`<Picture k>`) with character `reference` images (`<Subject 1..S>`) — especially when dialogue is enabled — the compiler prompt MUST explicitly instruct the prompt author to:
     - Open `[Shot 1]` strictly inside `<Picture k>`'s exact environment, lighting, and palette (zero cutaways to plain studio backdrops),
     - Bind `<Subject 1..S>` directly onto the characters appearing/entering within `<Picture k>`'s space (bringing distant figures closer via continuous movement or camera push-in before or during spoken exchanges rather than solving scale mismatch with an unrequested cutaway),
     - Avoid injecting unrequested `"studio-like space"` or photo-studio environment phrasing into `overall_soundscape` when ortho character references are attached.
3. **1:1 Pre-Staged Aspect-Ratio Center-Crop for Pinned Keyframes (All 3 Episode Notebooks):**
   - Before staging any visual reference whose `frame_role` is `"start_frame"`, `"middle_frame"`, or `"end_frame"` into ComfyUI's input directory (across `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `MiniMax_H3_Episode_Batch.ipynb`), if the source image's aspect ratio differs from the target video canvas (`width : height`, tolerance `> 1%`), the notebook MUST **center-crop the staged copy** to exact `width : height` aspect ratio (zero stretching, squishing, or letterboxing) so **both** `MiniMaxH3ReferenceToVideo` (Qwen3-VL + visual ref latents) and `MiniMaxH3AddGuide` receive 1:1 identical framing for `<Picture k>`.
   - Non-keyframe `reference` images (`frame_role == "reference"`, e.g. character portraits, props, sets, styles) remain uncropped so full subject identity/silhouette is preserved.
4. **Stray Citation-Tag Sanitization in Visual Style Prompts:**
   - Visual style prompt normalization MUST deterministically strip pasted citation tags (e.g. `[cite: 11]`, `[cite: 1, 2]`, case-insensitive) and clean trailing whitespace/punctuation before compiling prompts or computing style signatures, without altering any legitimate creative style prose.

---

### 2.5 Requirement Area 5 — Lossless FFmpeg 6.1.1 Audio Mastering & Fail-Fast A/V Duration Parity Gate (Fixes ERR-06)

Applies uniformly across **all 6 audio mastering and watermarking surfaces**:
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (episode stitch + standalone watermark)
2. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (episode stitch + standalone watermark)
3. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (draft standalone watermark)
4. `notebooks/MiniMax_H3_Character_Swap.ipynb` (standalone watermark)
5. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (standalone watermark)
6. `platodoom/watermark.py` (local standalone watermark)

Mandatory behavioral contracts:
1. **Complete Elimination of `amix` in Combined Video+Audio Mastering:**
   - Replace every `amix` filter in music-bed mixing and watermark-SFX mixing with deterministic stereo channel merging (`amerge` of 2 stereo streams followed by exact unity-gain stereo `pan` summing `L = c0 + c2`, `R = c1 + c3`).
   - **Prohibited Workaround:** `amix=duration=longest` is explicitly forbidden (empirically proven on FFmpeg 6.1.1 to mask duration truncation while still zeroing dialogue to `-240 dB` across the final `~0.6s`).
2. **Exact Full-Duration Alignment on Every Merged Audio Branch:**
   - **Every** stereo stream entering a merge — including `[abase]` in standalone watermarkers, `[adial]` / `[adial_mix]` in episode stitchers, `[mbed]`, `[mduck]` **immediately after `sidechaincompress`** (preventing FFmpeg 6.1.1's secondary `-0.630s` `sidechaincompress` early-EOF truncation), and `[asfx]` / `[asfx_wm]` — MUST be explicitly padded and trimmed to the exact target video duration (`whole_dur = total_video_dur`, `0..total_video_dur`, timestamps reset to `0`) at `48 kHz` stereo before entering `amerge`.
3. **Single Unity-Gain Final Limiter Pass:**
   - Apply peak limiting **exactly once** at the final mastered `[aout]` stream with auto-makeup gain disabled (`level=false`, ceiling `0.95`). Do NOT stack two sequential limiters when both dialogue/music assembly and watermarking execute in the same filtergraph (eliminating the measured `+0.89 dB` unintended gain boost and doubling of limiter latency from `5ms` to `10ms`).
4. **Fail-Fast Post-Encode A/V Duration Parity Gate:**
   - Every mastering and standalone watermarking step MUST probe the newly encoded MP4 (`ffprobe`) **before** atomically replacing the final output file or uploading to `{GCS Single Source of Truth}` and **fail fast** with an actionable diagnostic error if:
     - Either the video or audio stream is missing, OR
     - `|output_audio_duration_sec - output_video_duration_sec| > 0.10` seconds.

---

## 3. Operational & Performance Budgets

All budgets below are grounded in first-principles `MiniMaxH3Model` FlashAttention-2 token/VRAM math, empirical `FFmpeg 6.1.1` / `9.0.1` bisection, and live `ep_20261226042703` telemetry:

| Dimension | Mandatory Operational Budget / Invariant | Empirical Basis |
|---|---|---|
| **GPU VRAM — A100-40GB (`35–69.9 GiB`, `pruned_int8_convrot`)** | Native single-pass `<= 362f` with `ContextWindows = OFF`: `260f @ 768×1344` (`S ≈ 90.6K`) peak `~30.2 GiB` (`21 GB weights + 6.7 GiB DiT activations + ~2.5 GiB runtime`); `362f @ 768×1344` (`S ≈ 121K`) peak `~32.5 GiB` (fits resident or prefetches minor blocks from `83.5 GiB` host RAM). | `MiniMaxH3Model` FlashAttention-2 `O(S)` activation profile (`hidden=5376`, 50 blocks, 2-way MLP chunking `> 8192`). |
| **GPU VRAM — L4-24GB (`21–34.9 GiB`, `pruned_w6a8`)** | Native single-pass `<= 362f` with `ContextWindows = OFF`: Turbo8 `544×960` `260f` (`3.45 GiB` activations) / `362f` (`4.34 GiB` activations) fits comfortably (`~21.5 GiB` with minor prefetch); `768×1344` `243f–362f` runs via ComfyUI native async block prefetch (`0.32 GiB/block` from `53 GiB` host RAM). Existing `< 64 GiB` host-RAM pre-flight gate blocks `768p` chains `> 720f` (`> 30s`). | Verified `544×960` `260f` (`46.8K` tokens) is smaller than `768×1344` `141f` (`55.0K` tokens). |
| **GPU VRAM — A100 / H100-80GB (`>= 70 GiB`, `pruned_bf16`)** | Native single-pass `<= 362f` with `ContextWindows = OFF` (`40 GB weights + <= 9.0 GiB activations + ~2.5 GiB runtime ≈ 51.5 GiB`). | Full resident execution; zero sliding windows. |
| **Single-Pass & Chain Temporal Caps** | Single pass `<= 362f` (`15.08s`); continuous chain run `<= 1,440f` (`60.0s`). | Preserved unchanged from FS-036 §1. |
| **Prompt Compiler & Validator Overhead** | **`0`** additional LLM roundtrips, **`0`** additional GCS RPCs; Verbatim mode remains `<= 200 ms`; semantic validation adds `< 5 ms` CPU. | Purely in-memory slot/schema/semantic verification. |
| **Pinned Keyframe Pre-Crop Overhead** | `< 150 ms` per pinned keyframe image on Colab CPU (Pillow crop of staged local file prior to ComfyUI submission); **`0`** extra GCS transfers. | Operates strictly on the already-downloaded local staging file. |
| **Audio Mastering Fidelity & Parity (FFmpeg 6.1.1 & 7+/9+)** | `|audio_dur - video_dur| <= 0.10s` under `1..32` H.264 decoder threads (including Colab's 13-thread default); `0.00 dB` unintended limiter makeup boost; single-pass limiter latency `<= 5.0 ms`; final dialogue syllable & CRT shutdown SFX (`14.78–15.08s` on a `15.08s` video) preserved within `<= 0.5 dB` of raw input RMS. | Empirically verified in scratch on isolated FFmpeg `6.1.1` (`-threads 13`) and `9.0.1` (`amerge + pan` produced `15.083s`, `"cards"` `-12.8 dB` vs `-12.7 dB` ground truth, CRT shutdown `-26.1 dB`). |

---

## 4. Edge Cases & Deterministic Failure Modes

| # | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior |
|---|---|---|
| **EC-01** | Operator attaches Clip 2 refs in non-canonical order (`[person, person, set, person]`, `[set, person]`, `[style, person]`, `[prop, person]`, `[person, set, prop]`) with **0 pinned keyframes** (Custom Clip Builder LLM, Verbatim, or Public `+ Create`). | Exact operator slot order `1..K` is preserved across `references`, `subject_definitions`, `summary`, `retention_analysis`, and `detailed_description`. Zero slot swaps or collisions. |
| **EC-02** | Operator clicks **Single-Clip Re-Roll** on Clip 2 of a multi-clip custom draft where Clip 1 used `IMG_2606.jpg` (`set_1`) and Clip 2 used `[person1, person2, IMG_2608.jpg (set), person4]` with situation citing `<Subject 4>`. | Top-level `assets.sets` carries distinct `set_1` / `set_2` IDs with no clip-local `picture_slot`; scenario adaptation preserves `<Subject 4>` untouched; re-roll compiles strictly against Clip 2's 4-slot layout with zero slot collisions. |
| **EC-03** | Operator runs Full Episode Compile or Verbatim Episode Compile when GCS `refs/assets/` contains unselected items (`selected = false`) alongside selected `sets` or `styles`. | Unselected library items never enter the slot remapping table; selected `sets` and `styles` retain exact 1:1 slot tags without shifting downward onto earlier items. |
| **EC-04** | A broken/hallucinating LLM writes `<Subject 3>` (`kind="set"`) as `"the dealer"` and `<Subject 3> (S1) says <d>[English] ...</d>`, OR defines `<Subject 4>` (`kind="person"`) as `"the location environment"`, OR emits a `retention_analysis` marker contradicting a slot's locked marker. | Prompt validation **fails fast** with an explicit actionable validation error (`INVALID_SPEAKER_SLOT_KIND` / `INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) — NEVER silently overwritten by formatting defaults and NEVER published to GCS. |
| **EC-05** | Operator enables `Chain from previous clip` on Clip 2 with Camera Framing left on Auto after Clip 1 used `Handheld 3/4 Angled View`. | Clip 2 deterministically inherits `Handheld 3/4 Angled View` (and `Clip 1.seed`), and `[Shot 1]` opens continuously from Clip 1's front-facing framing during `00:00.000–00:00.917` before progressing. |
| **EC-06** | Operator enables `Chain from previous clip` on a `10s` Clip 2 (`window = 260f = 10.83s`, `overlap = 0.917s`) and the LLM or Verbatim prompt puts `[Shot 2] At 00:00.800` (inside the hidden overlap) or `[Shot 2] At 00:10.500` (`< 0.50s` before window end). | Rejected fail-fast (`INVALID_SHOT_TIMECODE`); valid chained `10s` cut range is strictly `[00:01.420, 00:10.330]`. |
| **EC-07** | Operator enables `Chain from previous clip` on Clip 2 and Clip 3 (3-clip chain run), then later moves Clip 2 to position #1 or deletes Clip 1. | While chained to Clip 1, Clips 2 & 3 share Clip 1's seed; if Clip 2 becomes Clip #1 (`chain_from_previous` flips to `false`), Clip 2 becomes the new chain root cleanly without breaking Clip 3's continuity contract. |
| **EC-08** | Operator runs a `10s` (`243f` / `260f`) or `15s` (`362f`) clip on Colab A100-40GB (`39.6 GiB`) or L4-24GB (`22.2 GiB`). | `MiniMaxH3ContextWindows` is **NOT** added to the ComfyUI graph; the clip renders natively in a single pass with zero sliding-window looping. |
| **EC-09** | Notebook Cell 5 is executed out of order before Cell 1 ran (GPU VRAM telemetry missing/unset). | Fails fast before graph construction with an actionable error instructing the operator to run Cell 1 GPU verification first (never silently assumes `80.0 GiB`). |
| **EC-10** | Operator attaches a raw white-studio ortho portrait (`provenance="raw_photo"`, `already_stylized=false`) under a stylized channel style and clicks **"Keep as-is"** (`provenance_override="stylized"`) and/or **"Full (`fully_preserved`)"**. | Both Studio UI and backend immediately surface the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` high-conflict warning (never suppressed by `provenance_override`). |
| **EC-11** | Operator pins a `3:4` or `4:3` image (e.g., `1170×1511`) as `Start Frame`, `Middle Frame`, or `End Frame` on a `9:16` (`768×1344`) or `16:9` (`1344×768`) episode. | Staged copy is center-cropped to exact `9:16` or `16:9` aspect ratio prior to ComfyUI loading so `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide` receive identical framing; unpinned `reference` images remain uncropped. |
| **EC-12** | Channel's saved Custom Visual Style contains pasted citation markup (e.g., `sleek cinematic framing[cite: 11].`). | Citation marker is stripped cleanly to `sleek cinematic framing.` during visual style resolution and prompt compilation. |
| **EC-13** | Colab Ubuntu 24.04 (`FFmpeg 6.1.1`, 12 vCPUs / 13 H.264 decoder threads) masters a `15.083s` chained MP4 with CRT watermark enabled (both with and without a ducked music bed), OR watermarks a Character Swap video. | Audio mixing executes via `amerge` + unity-gain `pan` on duration-padded/trimmed streams with a single `alimiter` (`level=false`). Output audio duration matches `15.083s ± 0.10s`, preserving final dialogue and full CRT shutdown SFX. If any future FFmpeg anomaly ever shortens audio by `> 0.10s`, the post-encode parity gate fails fast before publishing. |

---

## 5. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared `{sufficient}` or complete until **all** of the following objectively measurable `{correct required outputs}` pass with zero `{errors}`:

1. **Automated Unit & Contract Verification Suite (Zero Regressions Across Existing Tests + New FS-038 Coverage):**
   - **Slot Integrity Matrix:** Passing non-canonical visual reference arrays with **0 pinned keyframes** (`[person, person, set, person]`, `[set, person]`, `[prop, person]`, `[style, person]`, `[person, set, prop]`, `[person, style, set]`) through `{Custom Clip Builder}` (all compiler backends + Verbatim), `{Public TikTok-Style Website}` `+ Create`, Single-Clip Re-Roll, and Episode Compile (with unselected library items) yields exact 1:1 `<Subject>`/`<Picture>` slot fidelity across all 6 Ref2VA sections with zero swaps and zero collisions.
   - **Fail-Fast Semantic Validators:** Unit tests confirm hard rejection (`HTTP 400` / validation error) when: (a) `kind="person"` is defined as a `"location environment"`, (b) `kind="set"` or `kind="style"` is assigned `<Subject s> (Sx)` + `<d>...</d>`, (c) compiler `retention_analysis` markers contradict locked slot markers (verifying formatter no longer silently masks them), or (d) an LLM-compiled prompt drops an attached `<Subject s>`.
   - **Chained Continuity & Timeline Contracts:**
     - Chained Clip 2 with Auto camera inherits Clip 1's `camera_style_id` and `seed` verbatim.
     - Chained Clip 2 prompt explicitly describes the `00:00.000–00:00.917` hidden overlap and passes Clip 1's camera framing + ending state.
     - Chained `[Shot 2]` timestamps `< 1.42s` or `> window_duration_sec - 0.50s` fail fast (`INVALID_SHOT_TIMECODE`), while timestamps inside `[1.42s, window_duration_sec - 0.50s]` validate cleanly.
   - **Physics Advisory & Style Sanitization:**
     - Setting `provenance_override="stylized"` (`Keep as-is`) + `retention_mode="fully_preserved"` on a `raw_photo` under a stylized visual style still emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` in both backend payload and Studio UI state.
     - `[cite: 11]` is stripped cleanly from resolved `visual_style.prompt` and `signature`.
   - **Notebook Graph & Preflight Assertions (Engine, Turbo8, Batch):**
     - Constructed ComfyUI graphs for `124f`, `141f`, `243f`, `260f`, and `362f` on `24 GiB` (L4), `40 GiB` (A100-40GB), and `80 GiB` (A100-80GB) contain **ZERO** `MiniMaxH3ContextWindows` nodes.
     - Chained multi-pass segment graphs reuse `C_start`'s exact `seed` across all passes in the segment.
     - Missing/unset GPU VRAM telemetry fails fast instead of silently defaulting to `80.0 GiB`.
     - Staging a `1170×1511` pinned `start_frame` for a `768×1344` (`9:16`) episode writes a center-cropped `9:16` image (`abs(w/h - 768/1344) < 0.01`) used identically by both `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide`, while unpinned `reference` images retain their original dimensions.

2. **Empirical FFmpeg 6.1.1 Runtime Verification (Across All 6 Mastering/Watermarking Surfaces):**
   - Execute the updated mastering & standalone watermarking commands directly against `chain_01_to_02.mp4` (`15.083s` video / `15.075s` `32 kHz` audio) under **both** FFmpeg `6.1.1` (with `-threads 13`, matching Colab's 12-vCPU VM, both with watermark only AND with watermark + ducked music bed) and modern FFmpeg (`7+`/`9+`):
     - `ffprobe` confirms `|output_audio_duration - output_video_duration| <= 0.10s` (`~15.083s`, `~709` AAC frames @ `48 kHz`, zero `0.612s` truncation).
     - RMS telemetry confirms final spoken word (`14.48–14.80s`) stays within `<= 0.5 dB` of raw input (NOT muted to `-240 dB`), CRT shutdown SFX (`14.78–15.08s`) is present, unintended gain boost is `<= 0.1 dB`, and single-limiter A/V lag is `<= 5.0 ms`.
     - Negative test confirms the post-encode parity gate raises an explicit error and refuses to publish if an artificially shortened audio stream (`> 0.10s` short) is encountered.
   - Codebase audit confirms zero `amix` occurrences remain in any of the 5 Colab notebooks or `platodoom/watermark.py`.

3. **Live Colab End-to-End Re-Render Verification (Runtime Reality Proof):**
   - Re-compile and re-render a 2-clip chained episode matching the `ep_20261226042703` stress pattern (Clip 1 `5s` with `start_frame` + 2 character refs + dialogue; Clip 2 `10s` chained `chain_from_previous=true` with `[person1, person2, set (poker table), person4 (dealer)]` + timed multi-shot cuts + dialogue + CRT watermark) on a Colab `< 70 GiB` GPU (A100-40GB or L4-24GB):
     - **Zero looping in Clip 2:** Visually and audibly verified — Clip 2's scene and dialogue play **exactly once** across the `10s` continuation (zero 3.5s resets).
     - **Correct Cast & Set Binding:** `person4` (Slot 4) visibly appears as the dealer inside `set` (Slot 3); zero swapped `<Subject 3>`/`<Subject 4>` tokens in `episode.json`.
     - **Clean Start Frame & Seamless Handoff:** Clip 1 holds its pinned `start_frame` environment continuously without cutting away to a plain white studio backdrop; Clip 1 → Clip 2 transitions smoothly across Frame `123 → 124` without an unrequested 180° camera flip or violent morph.
     - **Full Unclipped Mastered Audio:** Both `master_<id>.mp4` and `web_<id>.mp4` verify `|audio_dur - video_dur| <= 0.10s`, with final spoken dialogue and full CRT shutdown audio cleanly intact.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-038 Part 2 of 3 (Colab Episode Video Graphs)

**Run ID:** `20261226T211759-124-gh6z`  
**Branch:** `agent/codebase-mapper-20261226T211759-124-gh6z`  
**Specification:** `functional_specification_038.md` (§2.1, §2.2 [Colab seed sharing], §2.4 [1:1 keyframe pre-crop], EC-08, EC-09, EC-11, and §5.1 notebook assertions ONLY)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`)  
**Prior Stage Baseline:** Commit `ac77b29` merged FS-038 Part 1 (compiler slot integrity, chained continuity, fail-fast validators, seed/camera inheritance in `platodoom/`, and `tests/test_fs038_part1_compiler_and_studio.py`).

---

## 1. Strict Part 2 Scope Lock & Deferral Boundaries

Per Blackboard Scope Override (`seq=#1`), FS-038 Part 2 is strictly limited to **Colab Episode Video Graphs** across the 3 tracked episode notebooks and their test suites:

- **IN SCOPE (Editable Targets):**
  1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **Cells 2, 4, and 5 ONLY**
  2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` — **Cells 2, 4, and 5 (video render/graph/staging lines 1–796) ONLY**
  3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **Cells 2, 4, and 5 (video render/graph/staging/drain lines 1–727 and 921–1197) ONLY**
  4. `tests/test_fs036_long_clips_keyframes_chaining.py` — update legacy FS-036 assertions expecting `context_windows_for_long=True` or `MiniMaxH3ContextWindows` presence on `< 70 GiB` GPUs to match FS-038 §2.1
  5. New dedicated FS-038 Part 2 verification suite (e.g., `tests/test_fs038_part2_colab_episode_graphs.py`) covering §5.1 notebook assertions, EC-08, EC-09, and EC-11
- **STRICTLY DEFERRED / DO NOT TOUCH:**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` **Cell 6** (`stitch_episode_with_music_bed`, `_apply_platodoom_watermark_standalone`) — Part 3
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` **Cell 5 lines 797–1218** (CRT watermarker / FFmpeg `amix`) — Part 3
  - `notebooks/MiniMax_H3_Episode_Batch.ipynb` **Cell 1** (watermark helper) and **Cell 5 lines 728–920** (`stitch_episode_with_music_bed`) — Part 3
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` — Part 3
  - `platodoom/watermark.py` and **all** Python application modules under `platodoom/` — Part 1 already merged; Part 3 deferred

---

## 2. Current Project Shape, Active Entry Points & Runtime Environment

### 2.1 Active Entry Points (Colab Episode Video Rendering)
All 3 tracked episode notebooks are packaged in `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST` lines 191–193), `bin/platodoom.mjs`, and `package.json`, and are stamped in memory (never mutating disk templates) by `platodoom/films_colab.py`:

| Notebook | Role (`LANGUAGE.md`) | Stamping Entrypoint (`platodoom/films_colab.py`) | Cell Layout (Must Preserve Indices) |
|---|---|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (`realism_30step`, `base_30step`, `base_20step`) | `build_configured_episode_notebook_dict` (L999–1130) | 7 cells: `C0` md, `C1` GCS+GPU (880L), `C2` Install+Precision (225L), `C3` Weights (133L), `C4` ComfyUI+Nodes (76L), `C5` Render (912L), `C6` Stitch+Watermark (668L, **DEFERRED**) |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (`turbo_8step` fast draft) | `build_configured_episode_notebook_dict` (L999–1130) | 6 cells: `C0` md, `C1` GCS+GPU (804L), `C2` Install+Precision (225L), `C3` Weights (112L), `C4` ComfyUI+Nodes (76L), `C5` Render (L1–796) + Watermark (L797–1218, **DEFERRED**) |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (warm `queue/episodes/` + `platodoomsocial/queue/` drainer; 3-way dispatch: Turbo / Realism / Base Zero-LoRA) | `build_configured_batch_notebook_dict` (L2850–2960) | 6 cells: `C0` md, `C1` GCS+OCC+GPU+Watermark (1755L, **DO NOT TOUCH**), `C2` Install+Precision (225L), `C3` Warm Weights (119L), `C4` ComfyUI+Nodes (76L), `C5` Graphs+Drain (L1–727, L921–1300) + Stitch (L728–920, **DEFERRED**) |

### 2.2 Stamped `@param` Contracts (Do Not Break)
- `build_configured_episode_notebook_dict` patches `@param` lines matching: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`.
- `build_configured_batch_notebook_dict` patches `@param` lines matching: `GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`.
- Tracked `.ipynb` structural invariants enforced by `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, and `tests/test_batch_storage_and_compiler.py`:
  - Every code cell must pass `ast.parse(src)` with empty `outputs: []` and zero hardcoded secrets (`AIzaSy...`, `hf_...`, `ya29.`, `-----BEGIN PRIVATE KEY-----`).

### 2.3 Local Verification Runtime Note (Empirical Finding)
- On this macOS host, default `/opt/homebrew/bin/python3` resolves to Homebrew Python 3.14, which lacks `PIL` (`Pillow`) and `numpy` and has a broken `pyexpat` dylib linkage.
- **`/opt/homebrew/bin/python3.13`** (Python `3.13.7`) has `Pillow`, `numpy`, and `ffmpeg`/`ffprobe` working cleanly — empirically verified running `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, and `tests/test_fs035_social_full_parity.py` (`Ran 27 tests in 9.208s — OK`). Downstream implementers and verifiers MUST use `/opt/homebrew/bin/python3.13` to run unittest suites.

---

## 3. End-to-End Runtime Dataflow & Storage

```text
{GCS Single Source of Truth} (gs://<bucket>/)
  ├── channels/<cid>/episodes/<eid>/episode.json   (or platodoomsocial/<sid>/episode.json)
  │     ├── video_spec: {width, height, aspect_ratio, fps=24, num_frames, video_crf}
  │     ├── render_profile: {profile_id, use_realism_lora, realism_lora_strength, steps, shift_video, shift_audio}
  │     ├── ref_image_size: "match" | "max"
  │     └── clips[1..24]:
  │           ├── clip_index, num_frames (124|243|362), seed (FS-038 Part 1 inherits C_start.seed on chained clips)
  │           ├── chain_from_previous: bool, continuation: {overlap_frames: 22, extension_frames, window_frames}
  │           ├── prompt (6-section Ref2VA grammar)
  │           ├── references[1..9]: {object_path, kind, frame_role ("reference"|"start_frame"|"middle_frame"|"end_frame"), keyframe_time_sec}
  │           └── voice_references[0..3]: {object_path, ...}
  └── refs/{people,items,sets,styles,voices,music}/...

        │
        ▼  Cell 1: Headless GCS Auth + GPU/RAM Telemetry Probe
           Sets globals: VRAM_GB (hard-fail < 21.0 GiB), RAM_GB, GCS_CLIENT, PRECISION
        │
        ▼  Cell 2: Clone ComfyUI + ComfyUI-Minimax-H3-Continuation + Kernel Probe + Precision Matrix
           probe_minimax_quant_kernels(COMFY_DIR) -> {int8_convrot_ok, w6a8_ok, diag}
           resolve_minimax_precision_and_vae(PRECISION, _DET_VRAM_GB, KERNEL_PROBE)
             -> Sets ACTIVE_PRECISION, ACTIVE_VIDEO_VAE_FILE, VIDEO_VAE_FILE
             [DEFECT ERR-01]: Currently sets ctx_for_long = vgb < 70.0 & prints ContextWindows(>141f)=ON!
             [DEFECT L32]: Engine & Turbo8 pip install omits "Pillow" (Batch already includes "Pillow").
        │
        ▼  Cell 3: Download Diffusion + VAE + Text Encoder (+ Conditional LoRA) to Local NVMe
        │
        ▼  Cell 4: Launch ComfyUI (127.0.0.1:8188) & Probe /object_info/<node>
           [DEFECT ERR-01]: REQUIRED_EPISODE_NODES currently requires "MiniMaxH3ContextWindows" (L15).
        │
        ▼  Cell 5: Segment Partitioning -> Preflight -> Asset Staging -> Graph Build -> ComfyUI /prompt
           1. partition_episode_render_segments(clips) -> [{"kind": "single"|"chain", "clips": [...], "checkpoint_filename": ...}]
           2. check_host_ram_preflight(segments, width, height, ram_gb) (blocks >720f 768p chains on <64 GiB RAM)
           3. [DEFECT ERR-07 / EC-09]: No fail-fast VRAM check at Cell 5 entry; silent `or 80.0` fallback in 3 places per notebook!
           4. GCS_CLIENT.download_many_parallel(vis_gcs_paths + aud_gcs_paths) -> local GCS cache (local_map)
           5. Stage visual refs into /content/ComfyUI/input/<dst_name>:
              [DEFECT ERR-05 / EC-11]: Raw `shutil.copy2(local_ref, comfy_input / dst_name)` stages uncropped
              pinned keyframes (`start_frame`/`middle_frame`/`end_frame`), causing AR mismatch between
              MiniMaxH3ReferenceToVideo (uncropped) and MiniMaxH3AddGuide (internal center-crop).
           6. Build ComfyUI prompt graph:
              - Single-clip: build_realism_production_graph / build_turbo8_clip_graph / build_episode_clip_graph
              - Chained segment: build_realism_segment_graph / build_turbo8_segment_graph / build_episode_segment_graph
              - Note: LoadImage node feeds BOTH MiniMaxH3ReferenceToVideo AND MiniMaxH3AddGuide identically!
              [DEFECT ERR-01 / EC-08]: Inline `if eff_vram_gb < 70.0 and int(num_frames) > 141:` (single-clip)
                and `if should_enable_context_windows(pass_window, eff_vram_gb):` (segment) inject node "19"
                (`MiniMaxH3ContextWindows`), slicing 10s/15s passes into looping 5.17s windows!
              [DEFECT ERR-03d]: Chained segment builders wire `c_seed = int(pc["seed"])` independently per pass
                instead of sharing `C_start`'s seed across all passes of the continuous chain segment!
           7. submit_comfyui_clip / submit_comfyui_clip_fenced -> ffprobe check -> GCS upload:
              channels/<cid>/episodes/<eid>/{clip_01.mp4 | chain_01_to_02.mp4 | draft_*.mp4}
```

---

## 4. Exact Inventory of Existing Functions & Defect Locations Across All 3 Notebooks

### 4.1 Cell 2 — Identical Logic Across Engine, Turbo8, and Batch (225 Lines Each)

| Symbol / Line | Engine (`C2`) | Turbo8 (`C2`) | Batch (`C2`) | Current Behavior | Required Part 2 Change |
|---|---|---|---|---|---|
| `pip install` | L32 | L32 | L32 | Engine & Turbo8 install `huggingface_hub[hf_transfer]`, `imageio-ffmpeg`; Batch also installs `Pillow` | Add `"Pillow"` to Engine & Turbo8 `C2:L32` for parity so Pillow is guaranteed available for Cell 5 pinned-keyframe center-crop. |
| `resolve_minimax_precision_and_vae(requested_precision: str, vram_gb: float, kernel_probe: dict) -> dict` | L128–210 | L128–210 | L128–210 | L149: `ctx_for_long = vgb < 70.0`; returns `{"precision", "diffusion_file", "video_vae_file", "context_windows_for_long": ctx_for_long, "fallback_reason"}` | Set `ctx_for_long = False` unconditionally across all valid GPU tiers (`>= 21.0 GiB`). Keep `"context_windows_for_long": False` key in returned dict for schema compatibility. Update docstring from FS-036 §3.4 to FS-038 §2.1. |
| `_DET_VRAM_GB` & precision telemetry | L213–215 | L213–215 | L213–215 | `_DET_VRAM_GB = float(globals().get("VRAM_GB") or globals().get("vram_gb") or 0.0)` -> passes `0.0` into `resolve_minimax_precision_and_vae` which raises `< 21.0 GiB` | Keep fail-fast `< 21.0 GiB` check; ensure missing/non-numeric `VRAM_GB` raises a clear `RuntimeError` directing operator to run Cell 1 GPU verification first. |
| Startup precision log | L222–225 | L222–225 | L222–225 | Prints `ContextWindows(>141f)={'ON' if PRECISION_SELECTION['context_windows_for_long'] else 'OFF'}` | Update to exact FS-038 §2.1 #3 format: `ContextWindows=OFF (native single-pass <= 362f)`. |

### 4.2 Cell 4 — ComfyUI Launch & Startup Node Verification (76 Lines Each)

| Symbol / Line | Engine (`C4`) | Turbo8 (`C4`) | Batch (`C4`) | Current Behavior | Required Part 2 Change |
|---|---|---|---|---|---|
| `REQUIRED_EPISODE_NODES` | L11–34 (L15) | L11–34 (L15) | L11–34 (L15) | Tuple of 22 node class names including `"MiniMaxH3ContextWindows"` at L15 | Remove `"MiniMaxH3ContextWindows"` (21 nodes remaining). Retain `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, and all standard ComfyUI loader/sampler/save nodes. |

### 4.3 Cell 5 — Graph Builders, VRAM Hygiene, Seed Sharing & Asset Staging

| Component | Engine (`C5`, 912L) | Turbo8 (`C5`, 1218L) | Batch (`C5`, 1300L) | Current Signature / Exact Defect Lines | Required Part 2 Change |
|---|---|---|---|---|---|
| `should_enable_context_windows(pass_window_frames: int, vram_gb: float) -> bool` | L121–123 | L120–122 | L109–111 | `return float(vram_gb) < 70.0 and int(pass_window_frames) > 141` | Always return `False` for native single-pass execution (`<= 362f`) across all GPUs (keep function symbol defined so existing AST-extraction tests continue resolving it cleanly; validate/reject `> MAX_CLIP_NUM_FRAMES` or return `False` unconditionally — see FS-038 §2.1 #1). |
| **NEW Helper (Reuse across Cell 5):** `require_probed_vram_gb(vram_gb: float \| None = None) -> float` | Insert near L125 | Insert near L124 | Insert near L113 | *Missing* — silent `or 80.0` fallbacks at 3 sites per notebook | Add self-contained fail-fast validator that resolves `vram_gb` (if provided) else `globals().get("VRAM_GB")` / `globals().get("vram_gb")` and raises an actionable `RuntimeError` (instructing operator to run Cell 1 GPU verification first) if missing/`None`, boolean, non-numeric, non-finite, or `< 21.0 GiB`. **Zero `or 80.0` defaults anywhere.** |
| **NEW Helper (Reuse across Cell 5):** `stage_reference_image_for_comfy(src_path, dst_path, *, frame_role="reference", target_width, target_height, ar_tolerance=0.01) -> dict` | Insert near L185 | Insert near L184 | Insert near L173 | *Missing* — raw `shutil.copy2` at staging loop | Add self-contained staging helper (importing `from PIL import Image, ImageOps` lazily inside the function so AST-extracted unit tests work without extra globals). If `frame_role` in `{"start_frame", "middle_frame", "end_frame"}`: apply `ImageOps.exif_transpose(im)`, compute `src_ar = w/h` vs `tgt_ar = target_width/target_height`; if `abs(src_ar - tgt_ar) / tgt_ar > ar_tolerance`: center-crop to exact `tgt_ar` (zero stretching/squishing/letterboxing) and save to `dst_path` (converting `RGBA`/`LA`/`P` -> `RGB` for `.jpg`/`.jpeg`; preserving PNG/WEBP lossless/q95; **never mutating `src_path` in the shared GCS cache!**). Otherwise (`frame_role == "reference"` or AR diff `<= 1%`), copy verbatim via `shutil.copy2(src_path, dst_path)`. |
| Single-clip graph builder | `build_realism_production_graph` L290–423 | `build_turbo8_clip_graph` L253–366 | `build_episode_clip_graph` L249–389 | Silent `or 80.0` at L322 / L279 / L275; inline `MiniMaxH3ContextWindows` node `"19"` block at L349–361 / L298–310 / L321–333 | 1. Remove inline `if eff_vram_gb < 70.0 and int(num_frames) > 141:` and node `"19"` (`MiniMaxH3ContextWindows`) completely.<br>2. Remove `or 80.0` fallback completely.<br>3. **CRITICAL LEGACY TEST COMPATIBILITY (see §5 below):** Keep `vram_gb: float \| None = None` optional parameter; if `vram_gb is not None` validate numeric & `>= 21.0` (fail fast if invalid/`< 21.0`), and if `vram_gb is None` check `VRAM_GB`/`vram_gb` if present in `globals()` (fail fast if present & invalid/`< 21.0`), **without** calling external helper names not extracted by `test_fs028`/`test_fs035` and **without** failing when `test_fs028`/`test_fs035` invoke the pure single-clip builder in an isolated namespace with no GPU globals. |
| Chained segment graph builder | `build_realism_segment_graph` L426–675 | `build_turbo8_segment_graph` L369–590 | `build_episode_segment_graph` L392–656 | 1. Silent `or 80.0` at L475 / L401 / L437.<br>2. `ctx_model_ref = None` + `if should_enable_context_windows(...)` node `"19"` block at L499, L545–561 / L418, L460–476 / L480, L526–542.<br>3. Per-pass independent `c_seed = int(pc["seed"])` wired to `RandomNoise` at L518, L624 / L433, L539 / L499, L605. | 1. Remove `ctx_model_ref`, `should_enable_context_windows(...)` branch, and node `"19"` (`MiniMaxH3ContextWindows`) completely; bind `pass_model_ref = base_model_ref` directly for every pass.<br>2. **Shared Chain Seed (§2.2 #3):** Compute `chain_seed = int(segment_clips[0]["seed"])` once before the `for pass_i, pc in enumerate(segment_clips):` loop and wire `"noise_seed": chain_seed` into **every** pass's `RandomNoise` node (so all passes in a chained segment reuse `C_start.seed` even on legacy manifests with distinct per-clip seeds).<br>3. **Fail-Fast VRAM Check (EC-09):** Remove `or 80.0` completely! Validate `vram_gb` (if provided) or `globals().get("VRAM_GB")` / `globals().get("vram_gb")` inline (so AST-extraction of the segment builder alone never hits `NameError`) and raise an actionable `RuntimeError` if missing, non-numeric, or `< 21.0 GiB` (telling operator to run Cell 1 first). |
| Cell 5 runtime preflight & render loop VRAM telemetry | L733–773 & L889 | L647–687 & L777 | L938–1048 & L1170 | Calls `build_*_segment_graph(..., vram_gb=float(globals().get("VRAM_GB") or globals().get("vram_gb") or 80.0))` | Call `ACTIVE_VRAM_GB = require_probed_vram_gb()` at Cell 5 execution entry (before discovery/render loop / before any graph build) so out-of-order execution fails fast immediately per EC-09, and pass `vram_gb=ACTIVE_VRAM_GB` into `build_*_segment_graph(...)`. |
| Cell 5 reference staging loop | L829–834 | L725–730 | L1106–1113 | Loops `for slot_i, g_path in enumerate(vis_gcs_paths, start=1): shutil.copy2(local_ref, comfy_input / dst_name)` (ignoring `refs[slot_i - 1]["frame_role"]`) | Iterate `for slot_i, (ref_obj, g_path) in enumerate(zip(refs, vis_gcs_paths), start=1):` and call `stage_reference_image_for_comfy(local_ref, dst_fp, frame_role=ref_obj.get("frame_role", "reference"), target_width=..., target_height=...)` using `(width, height)` in Engine/Batch and `(draft_w, draft_h)` in Turbo8. In Batch, preserve `staged_comfy_files.append(dst_fp)` for post-job cleanup! |
| Cell 5 `prepared_clips` seed normalization | L869 | L713, L764 | L1150 | `"seed": int(seg_clip.get("seed") or (secrets.randbelow(2**31 - 1) + 1))` independently per clip in segment | When `len(prepared_clips) > 0` (chained pass), inherit `prepared_clips[0]["seed"]` directly (belt-and-suspenders with segment graph builder's `chain_seed = int(segment_clips[0]["seed"])`). |

### 4.4 Preserved Functions to Reuse Unchanged (Do Not Duplicate or Regress)
- `resolve_clip_continuation_nb(...)` (Engine C5:L42, Turbo8 C5:L41, Batch C5:L30) — enforces `<= 362f` ceiling and `22+119=141f`, `22+238=260f`, `22+340=362f` presets.
- `partition_episode_render_segments(...)` (Engine C5:L60, Turbo8 C5:L59, Batch C5:L48) — enforces `<= 1,440f` chain cap and single vs chained checkpoint filenames (`clip_XX.mp4` vs `chain_XX_to_YY.mp4`).
- `check_host_ram_preflight(...)` (Engine C5:L126, Turbo8 C5:L125, Batch C5:L114) — enforces `< 64 GiB` RAM block on `> 720f` `768p` chains.
- `extract_clip_ref_guides(...)` (Engine C5:L139, Turbo8 C5:L138, Batch C5:L127) — emits `(ref_idx_0based, frame_idx)` for `start_frame` (`0`), `middle_frame` (`ov_frames + round(t*24)`), `end_frame` (`-1`), and blocks `chain_from_previous + start_frame`.
- `find_save_video_node_id(...)`, `submit_comfyui_clip(...)`, `submit_comfyui_clip_fenced(...)` — dynamic `SaveVideo` lookup & bounded transient `/history/` poll retry.
- `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation` node pin wiring in all 3 segment builders (empirically verified accurate in FS-038 §1.1 ERR-03).
- `strip_realism_trigger_from_prompt(...)` & `ensure_realism_trigger_in_prompt(...)` (Engine & Batch Cell 5).
- **LoadImage shared wiring (reuse — zero graph edit needed for ERR-05):** Both `MiniMaxH3ReferenceToVideo` (`ref_images.ref_image_{idx}`) and `MiniMaxH3AddGuide` (`image`) ALREADY point to the exact same `LoadImage` node ID (`str(100 + idx)` in single-clip builders, `img_node_ids[int(ref_idx)]` in segment builders). Therefore, pre-cropping the staged file at `comfy_input / dst_name` automatically gives both nodes 1:1 identical framing.

---

## 5. Critical Upstream / Downstream Callers & Legacy Test Compatibility Traps

### 5.1 Legacy Tests Extracting Single-Clip Builders WITHOUT `VRAM_GB` (HIGH-RISK TRAP!)
Two existing test suites AST-extract single-clip graph builders from Engine and Batch Cell 5 into minimal isolated namespaces **without** `VRAM_GB` / `vram_gb` globals and **without** passing `vram_gb=`:

1. **`tests/test_fs028_visual_styles_and_zero_lora.py`:**
   - **Lines 1160–1225:** Extracts ONLY `["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_realism_production_graph"]` from `MiniMax_H3_Episode_Engine.ipynb` Cell 5 (no `VRAM_GB` in `c5_ns`) and calls `build_realism_production_graph(...)` twice with `vram_gb` omitted.
   - **Lines 1282–1345:** Extracts ONLY `["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_episode_clip_graph"]` from `MiniMax_H3_Episode_Batch.ipynb` Cell 5 (no `VRAM_GB` in `b5_ns`) and calls `build_episode_clip_graph(...)` twice with `vram_gb` omitted.
2. **`tests/test_fs035_social_full_parity.py`:**
   - **Lines 1022–1065:** Extracts ONLY `{"strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_episode_clip_graph"}` from `MiniMax_H3_Episode_Batch.ipynb` Cell 5 (no `VRAM_GB` in `graph_ns`) and calls `build_episode_clip_graph(...)` three times with `vram_gb` omitted.

**Architectural Implication:**
- Neither `build_realism_production_graph` nor `build_episode_clip_graph` may call an unextracted module-level helper (would cause `NameError` in `test_fs028` and `test_fs035`) OR raise when `vram_gb=None` and `VRAM_GB` is not in `globals()` — **unless** those legacy tests are intentionally untouched and fail-fast VRAM enforcement lives at:
  1. Cell 5 top-level runtime entry via `ACTIVE_VRAM_GB = require_probed_vram_gb()` (blocks out-of-order Cell 5 execution before any graph build — satisfies EC-09!),
  2. `build_realism_segment_graph`, `build_turbo8_segment_graph`, `build_episode_segment_graph` (which `test_fs028` and `test_fs035` do NOT call; `test_fs036` ALREADY injects `"VRAM_GB": 40.0` and passes `vram_gb=vram_gb`; validate inline so AST-extracting the segment builder alone never triggers `NameError`!), AND
  3. Inside single-clip builders (`build_*_clip_graph`): validate `vram_gb` inline whenever `vram_gb is not None` (or whenever `"VRAM_GB"`/`"vram_gb"` IS present in `globals()`), raising fail-fast `RuntimeError` if invalid/`< 21.0 GiB`, with **zero `or 80.0` fallback** anywhere!
- This guarantees **100% green backward compatibility** with `test_fs028` and `test_fs035` while achieving strict fail-fast EC-09 enforcement everywhere at runtime and in all segment/VRAM helper tests!

### 5.2 Outdated FS-036 Assertions to Update in `tests/test_fs036_long_clips_keyframes_chaining.py`
Exact lines in `tests/test_fs036_long_clips_keyframes_chaining.py` that explicitly assert pre-FS-038 `MiniMaxH3ContextWindows` behavior and MUST be updated cleanly to FS-038 §2.1:

| Line(s) | Current Assertion (Pre-FS-038) | Required FS-038 Part 2 Update |
|---|---|---|
| L939 | `required_nodes` includes `"MiniMaxH3ContextWindows"` in Cell 4 check | Remove `"MiniMaxH3ContextWindows"` from `required_nodes` and assert `"MiniMaxH3ContextWindows"` is **NOT** in `cell4_src`. |
| L974 | `self.assertEqual((r24["precision"], r24["video_vae_file"], r24["context_windows_for_long"]), ("w6a8", int8_vae, True))` | Change `True` -> `False` (`context_windows_for_long` is `False` on L4-24GB). |
| L980 | `self.assertEqual((r40["precision"], r40["video_vae_file"], r40["context_windows_for_long"]), ("int8_convrot", int8_vae, True))` | Change `True` -> `False` (`context_windows_for_long` is `False` on A100-40GB). |
| L1057–1062 | `self.assertTrue(should_cw(243, 40.0))` and `self.assertTrue(should_cw(362, 24.0))` | Change both to `self.assertFalse(...)` (`should_enable_context_windows` always returns `False` for `<= 362f` across 24/40/80 GiB). |
| L1095–1144 | Loop `for vram_gb in (40.0, 80.0):` asserts `if vram_gb < 70.0: self.assertEqual(len(cw_nodes), 1)` (L1140–1144); also uses `clip1(seed=101), clip2(seed=102), clip3(seed=103)` | Expand to `(24.0, 40.0, 80.0)`, assert `len(cw_nodes) == 0` for **all** VRAM tiers, and assert all 3 `RandomNoise` nodes in the chained segment graph share `noise_seed == 101` (`clip1["seed"]`). |

### 5.3 Required New FS-038 Part 2 Test Coverage (`§5.1`, EC-08, EC-09, EC-11)
A dedicated `tests/test_fs038_part2_colab_episode_graphs.py` (mirroring Part 1's `tests/test_fs038_part1_compiler_and_studio.py`) should verify across **all 3 notebooks** (`engine`, `turbo8`, `batch`):
1. **Zero `MiniMaxH3ContextWindows` Everywhere (EC-08):**
   - Cell 2 `resolve_minimax_precision_and_vae` returns `context_windows_for_long == False` on `24.0`, `40.0`, and `80.0 GiB`, and Cell 2 startup log string contains `ContextWindows=OFF (native single-pass <= 362f)`.
   - Cell 4 `REQUIRED_EPISODE_NODES` excludes `MiniMaxH3ContextWindows` while still requiring `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`.
   - Single-clip graphs for `124f`, `243f`, `362f` AND chained segment graphs for `141f`, `260f`, `362f` across `24.0`, `40.0`, and `80.0 GiB` contain **ZERO** `MiniMaxH3ContextWindows` nodes.
2. **Fail-Fast GPU VRAM Telemetry Hygiene (EC-09):**
   - Source scan confirms **ZERO** `or 80.0` fallbacks in Cells 2, 4, or 5 of all 3 notebooks.
   - `require_probed_vram_gb()` and `build_*_segment_graph(..., vram_gb=None)` fail fast with actionable `RuntimeError` mentioning Cell 1 when `VRAM_GB` / `vram_gb` is missing, `None`, `0.0`, `16.0` (`< 21.0 GiB`), boolean, or non-numeric (`"bad"`), and pass cleanly for `24.0`, `40.0`, `80.0`.
3. **Chained Segment Seed Sharing (§2.2 #3):**
   - 2-clip and 3-clip chained segments with distinct input clip seeds (`[2097670040, 506627515, 999999]`) produce graphs where **every** `RandomNoise` node uses `noise_seed == 2097670040` (`C_start.seed`).
   - Single-clip segments still preserve each unchained clip's distinct `seed`.
4. **1:1 Pinned Keyframe Aspect-Ratio Center-Crop (EC-11):**
   - Staging a real Pillow-generated `1170×1511` JPEG (matching `IMG_2606.jpg`) with `frame_role` in `("start_frame", "middle_frame", "end_frame")` for `768×1344` (`9:16`) writes a center-cropped `9:16` image (`863×1511`, `abs(w/h - 768/1344) < 0.01`) without mutating the source file; same for `1344×768` (`16:9` -> `1170×669`, `abs(w/h - 1344/768) < 0.01`) and Turbo8 `544×960` (`856×1511`).
   - Staging an `RGBA` PNG as `.jpg` pinned keyframe converts cleanly to RGB without `OSError`; staging a JPEG with EXIF Orientation `6` transposes before center-cropping.
   - Staging a `1170×1511` image with `frame_role == "reference"` (unpinned) preserves exact original `1170×1511` dimensions untouched.
   - Staging a pinned keyframe already within `<= 1%` of target AR (`768×1344` for `768×1344`) copies verbatim without distortion.
   - Graph inspection verifies `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide` reference the exact same `LoadImage` node ID pointing to the staged cropped filename.
5. **Notebook Integrity & Zero Part 3 Drift:**
   - All code cells parse with `ast.parse`, have `outputs == []`, contain zero secrets, preserve all `films_colab.py` `@param` stamping hooks, and leave deferred Cell 6 / `stitch_episode_with_music_bed` / `_apply_platodoom_watermark_standalone` untouched.
   - Existing suites (`test_fs028_visual_styles_and_zero_lora.py`, `test_fs035_social_full_parity.py`, `test_fs036_long_clips_keyframes_chaining.py`, `test_batch_storage_and_compiler.py`, `test_batch_architecture_and_ui.py`) remain 100% green under `/opt/homebrew/bin/python3.13`.

