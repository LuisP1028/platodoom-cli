# Refined Specification (Auto-Bridged Stage 1 for FS-038 Part 3 Run `20261226T214344-378-n5vd`)

## Active FS-038 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T214344-378-n5vd/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261226T214344-378-n5vd/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/watermark.py`, mastering/watermark audio cells across all 5 MiniMax notebooks, and Part 3 FFmpeg audio mastering pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261226T214344-378-n5vd` for merge to `main`.

## FS-038 PART 3 OF 3 Governance, FFmpeg 6.1.1 Audio Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Empirically verify every updated filtergraph with real `ffmpeg`/`ffprobe` execution — never trust paper syntax alone.
- **STRICT PART 3 SCOPE ONLY (Builds on Merged Part 1 & Part 2):**
  - **IN SCOPE (ALL 6 MASTERING/WATERMARKING SURFACES — §2.5, EC-13, §5.2):**
    - `platodoom/watermark.py` (`apply_platodoom_watermark`)
    - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cell 6 `stitch_episode_with_music_bed` + `_apply_platodoom_watermark_standalone` ONLY)
    - `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`stitch_episode_with_music_bed` + `_apply_platodoom_watermark_standalone` ONLY)
    - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`_apply_platodoom_watermark_standalone` ONLY)
    - `notebooks/MiniMax_H3_Character_Swap.ipynb` (`_apply_platodoom_watermark_standalone` ONLY)
    - `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (`_apply_platodoom_watermark_standalone` ONLY)
  - **MANDATORY AUDIO FILTERGRAPH & PARITY CONTRACTS:**
    1. **Eliminate `amix` Everywhere (ZERO `amix` Surviving Across All 6 Files):** Replace every `amix=inputs=2:...` (music-bed mix AND watermark-SFX mix) with deterministic stereo channel summing: `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`. STRICTLY FORBIDDEN: `amix=duration=longest` (proven trap on FFmpeg 6.1.1 that masks `ffprobe` duration while muting the final `~0.6s` of dialogue to `-240 dB`!).
    2. **Exact Full-Duration Alignment on Every Merged Branch:** Pad and trim EVERY stereo branch entering `amerge` to exact `total_video_dur` (`aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,...,apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS`) — specifically including `[abase]` in all standalone watermarkers AND `[mduck]` **immediately after `sidechaincompress`** (preventing FFmpeg 6.1.1's secondary `-0.630s` `sidechaincompress` early-EOF drop!).
    3. **Single Unity-Gain Final Limiter Pass:** Apply `alimiter=limit=0.95:level=false` **exactly once** at final `[aout]` (never stack two limiters when both stitch and watermark run in the same filtergraph, eliminating `+0.89 dB` unintended makeup boost and doubled `10ms` limiter lag).
    4. **Fail-Fast Post-Encode A/V Duration Parity Gate:** In `stitch_episode_with_music_bed`, `_apply_platodoom_watermark_standalone`, and `apply_platodoom_watermark`, probe the encoded temporary MP4 via `ffprobe` BEFORE `os.replace()` / GCS upload and raise an actionable `RuntimeError` if video or audio stream is missing OR if `abs(audio_duration - video_duration) > 0.10` seconds (clean up temp output on failure).
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT touch Cells 1–5 of the episode notebooks, `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/films.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `web/`, existing `.sandcastle/scan-plan-implement-fs003..037*.mts`, `.sandcastle/scan-plan-implement-fs038-part1.mts`, `.sandcastle/scan-plan-implement-fs038-part2.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 3 edits and audio verification suites.
- **Runtime Verification Hygiene:** Validate every edited `.ipynb` parses cleanly as JSON and every code cell compiles via `ast.parse`; assert ZERO occurrences of `amix` remain across all 6 target files; write and run comprehensive `tests/test_fs038_part3_audio_mastering.py` executing the REAL `apply_platodoom_watermark`, extracted `_apply_platodoom_watermark_standalone`, and extracted `stitch_episode_with_music_bed` (with watermark only AND with watermark + ducked music bed) on real H.264 24fps + 32 kHz AAC test MP4s (and ALSO test against FFmpeg 6.1.1 with `-threads 13` if `/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/scratch/agent5_audio/ff61_env/bin/ffmpeg` is available on the host!) verifying: `|audio_dur - video_dur| <= 0.10s`, end-of-clip audio energy preserved (NOT muted to silence), single `alimiter=limit=0.95:level=false`, AND negative test proving the post-encode parity gate raises cleanly on a >0.10s-short audio stream; also re-run `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_fs038_part2_colab_graphs.py`, and `tests/test_fs036_long_clips_keyframes_chaining.py`.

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
# Codebase & Dataflow Map — FS-038 Part 3 of 3 (Lossless FFmpeg 6.1.1 Audio Mastering, `amerge+pan`, Single Unity-Gain Limiter & Fail-Fast A/V Parity Gate)

**Run ID:** `20261226T214344-378-n5vd`  
**Branch:** `agent/codebase-mapper-20261226T214344-378-n5vd`  
**Authoritative Spec Scope:** `functional_specification_038.md` **§2.5 (ERR-06), EC-13, and §5.2 ONLY** (Part 3 of 3; builds on already-merged Part 1 compiler/studio fixes and Part 2 commit `b008c06` Colab video graph/VRAM/seed/keyframe-crop fixes).  
**Authoritative Domain Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`).

---

## 1. Current Project Shape, Scope Lock & Entry Points

### 1.1 Strict 6-Surface Edit Scope (and Hard Exclusion Boundaries)

Repo-wide search across `platodoom/`, `notebooks/`, `server/`, `scripts/`, `src/`, `bin/`, and `tests/` confirmed that **100% of `amix`, `sidechaincompress`, and `alimiter` audio mastering code in the entire repository** resides exclusively within the **6 target surfaces** below (zero occurrences in `Qwen_Image_2_1_Studio.ipynb`, `serve_sandcastle_vllm.ipynb`, `server/`, `scripts/`, or any other `platodoom/*.py` module):

| # | Target Surface | Role (`LANGUAGE.md`) | Target Cell(s) / Symbol(s) | Current `amix` Substrings | Current `sidechaincompress` | Current `alimiter` | Current `amerge` |
|---|---|---|---|---:|---:|---:|---:|
| 1 | `platodoom/watermark.py` | Local & GCS on-demand CRT watermark engine | `probe_video_for_watermark` (L206–L277), `apply_platodoom_watermark` (L820–L1034) | 1 | 0 | 1 | 0 |
| 2 | `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (30-step Realism / Base) | **Cell[6]** (`id=ep_cell_6`, 668 lines): `_apply_platodoom_watermark_standalone` (Cell L301–L367 / raw L2820–L2886), `_probe_media_info` (Cell L370–L393 / raw L2889–L2912), `stitch_episode_with_music_bed` (Cell L423–L628 / raw L2942–L3147) | **5** (`4` filter calls + `1` `"amix_pre_wm"` label) | 1 | 5 | 0 |
| 3 | `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (`queue/episodes/`) | **Cell[1]** (`id=None`, 1755 lines): `_apply_platodoom_watermark_standalone` (Cell L1330–L1396 / raw L1353–L1419); **Cell[5]** (`id=None`, 1495 lines): `_probe_media_info` (Cell L372–L392 / raw L2622–L2642), `stitch_episode_with_music_bed` (Cell L904–L1081 / raw L3154–L3331) | **5** (`4` filter calls + `1` `"amix_pre_wm"` label) | 1 | 5 | 0 |
| 4 | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-step Turbo draft) | **Cell[5]** (`id=lab_c5`, 1414 lines): `_apply_platodoom_watermark_standalone` (Cell L1284–L1350 / raw L2588–L2654) | 1 | 0 | 1 | 0 |
| 5 | `notebooks/MiniMax_H3_Character_Swap.ipynb` | `{Direct Studio Notebook}` (SAM 3.1 + H3 Relay 2.0) | **Cell[5]** (`id=None`, 1185 lines): `_apply_platodoom_watermark_standalone` (Cell L984–L1050 / raw L2391–L2457) | 1 | 0 | 1 | 0 |
| 6 | `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | `{FIFO Batch Notebook}` (`queue/swap/`) | **Cell[1]** (`id=None`, 1755 lines): `_apply_platodoom_watermark_standalone` (Cell L1330–L1396 / raw L1353–L1419) | 1 | 0 | 1 | 0 |

**Total across all 6 surfaces:** `14` `amix` substring occurrences (`12` filter invocations + `2` `"amix_pre_wm"` stream labels), `2` `sidechaincompress` invocations, `14` `alimiter` invocations (all missing `:level=false`, and `6` paths in episode stitchers stacking two limiters sequentially when watermarking is enabled).

**Hard Non-Touch Boundaries:**
- **DO NOT MODIFY** Cells 1–5 video graph construction, VRAM telemetry checks, shared chain seeds, or 1:1 keyframe pre-crop logic in `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb` (except Cell[1] `_apply_platodoom_watermark_standalone` and Cell[5] `_probe_media_info` + `stitch_episode_with_music_bed`), or `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (except Cell[5] `_apply_platodoom_watermark_standalone`).
- **DO NOT MODIFY** any `platodoom/*.py` file outside `platodoom/watermark.py`.
- **DO NOT MODIFY** ComfyUI graph code in Cells 1–5 of Character Swap notebooks (only `_apply_platodoom_watermark_standalone` in `MiniMax_H3_Character_Swap.ipynb` Cell[5] and `MiniMax_H3_Character_Swap_Batch.ipynb` Cell[1]).

### 1.2 Runtime Environment Telemetry (Empirically Observed)

- **Local macOS workspace:** `/opt/homebrew/bin/ffmpeg` (`9.0.1`), `/opt/homebrew/bin/ffprobe`, `/opt/homebrew/bin/python3`.
- **Docker CLI:** `/usr/local/bin/docker` exists on PATH, though the Docker daemon is currently stopped (`docker info` unavailable); note this for Part 3 verification planning if FFmpeg 6.1.1 container verification is executed.
- **FFmpeg Filter Option Verification (`ffmpeg -h filter=alimiter`, `amerge`, `pan`):**
  - `alimiter` supports `limit` (`0.0625..1`, default `1`) and boolean `level` (auto-level makeup gain, **default `true`**, which caused the `+0.446 dB/pass` = `+0.89 dB` double-pass unintended gain boost). Setting `alimiter=limit=0.95:level=false` disables auto-level makeup gain cleanly.
  - `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3` cleanly merges two `48 kHz fltp stereo` streams into exact unity-gain stereo summing (`L = c0 + c2`, `R = c1 + c3`).
  - Empirical scratch verification on local `ffmpeg 9.0.1` confirmed both the 2-stage (`-stream_loop -1` music + `sidechaincompress` + `apad` + watermark SFX + single `alimiter=limit=0.95:level=false`) and silent-source (`anullsrc` + watermark SFX) filtergraphs terminate cleanly with `v=4.000000s`, `a=4.000000s`, `delta=0.000000s`.
- **Colab Runtime Target:** Ubuntu 24.04 with `FFmpeg 6.1.1` (`Lavf60.16.100`) and 12 vCPUs (default `13` H.264 decoder threads), where `af_amix.c` drops `~0.612s` and `sidechaincompress` drops `~0.630s` on early input EOF.

---

## 2. End-to-End Audio Mastering & Watermarking Dataflow + Storage

### 2.1 Local / GCS On-Demand Watermarking Flow (`platodoom/watermark.py`)

```
Local Studio API (platodoom/films.py:19421,19569)
  └─► apply_watermark_on_gcs_object(gcs, source_object_path, ...) [platodoom/watermark.py:1066]
        ├─ 1. GCS HEAD & double-watermark guard (filename + custom metadata + video_meta.json)
        ├─ 2. Streams source MP4 from {GCS Single Source of Truth} into 0o700 tmp_dir
        ├─ 3. Resolves platodoom/assets/platodoom_logo.png (or downloads studio_assets/platodoom_logo.png)
        ├─ 4. apply_platodoom_watermark(local_src, local_out, ...) [platodoom/watermark.py:820]
        │       ├─ probe_video_for_watermark(in_path) -> checks video stream & duration >= 0.15s
        │       ├─ generate_watermark_stream_bundle(...) -> writes wm_logo.raw (RGBA), crt_shutdown.raw (RGB24), crt_sfx.wav (48 kHz stereo)
        │       ├─ Single-pass FFmpeg composite (-i in_path -i wm_logo.raw -i crt_shutdown.raw -i crt_sfx.wav)
        │       │    • Audio graph: [3:a]->[asfx], [0:a] (or anullsrc)->[abase], [abase][asfx] -> [aout]
        │       │    • Writes hidden temp file: .<name>.<pid>.<tid>.part.mp4
        │       ├─ Post-encode probe: probe_video_for_watermark(tmp_mp4)
        │       │    [CURRENT GAP: only checks has_audio; lacks stream=duration + |a_dur - v_dur| <= 0.10s gate]
        │       └─ Atomic os.replace(tmp_mp4, out_path)
        ├─ 5. gcs.put_file_streaming("<parent>/<stem>_watermarked.mp4", local_out, ...)
        └─ 6. For scene/swap videos: package_rendered_video_for_web(...) [platodoom/gcs_storage.py:3169]
                -> generates web_<id>.mp4, poster_<id>.jpg, video_meta.json, feeds/catalog.json ({Web Delivery Packaging})
```

### 2.2 Colab Notebook Mastering & Watermarking Flows (All 5 Notebooks)

1. **`MiniMax_H3_Episode_Engine.ipynb` (Cell[6] `id=ep_cell_6`):**
   - Caller at Cell[6] L631: `ASSEMBLY = stitch_episode_with_music_bed(ACTIVE_EPISODE_DIR, ACTIVE_EPISODE, music_path=RESOLVED_MUSIC_PATH, studio_root=None)`.
   - Resolves clip/chain segment MP4 paths via `_resolve_episode_segment_paths`, probes each via `_probe_media_info`, computes `total_video_dur = sum(ci["duration"] for ci in clip_infos)`.
   - Runs a single FFmpeg pass combining:
     - Video: per-segment scale/pad + `concat` (+ optional `overlay` for `wm_logo.raw` & `crt_shutdown.raw`) -> `[vout]`.
     - Audio: per-segment `aresample=48000,aformat=fltp:48000:stereo,atrim,apad,atrim,asetpts` -> `acopy` (1 segment) or `acrossfade` (N segments) -> `[adial]` -> optional music bed (`-stream_loop -1`) with optional `sidechaincompress` -> optional CRT SFX (`[asfx_wm]`) -> `[aout]`.
     - Writes `master_<episode_id>.mp4.part.mp4`, runs `_probe_media_info(tmp_master)`, checks `video` & `audio` exist (**CURRENT GAP:** no stream durations probed, no `|a_dur - v_dur| <= 0.10s` check, no `tmp_master` cleanup on failure), then `os.replace(tmp_master, master_path)`.
   - Cell[6] L639 calls `package_and_publish_web_delivery(GCS_CLIENT, local_master_mp4=MASTER_VIDEO_PATH, ...)` (defined in Cell[1] L569) to upload archival master + `{Web Delivery Packaging}` to `{GCS Single Source of Truth}`.
   - Cell[6] L301 also defines `_apply_platodoom_watermark_standalone` (not invoked by Cell[6]'s main flow when `stitch_episode_with_music_bed` runs, but exported in Cell[6] and asserted by `tests/test_fs038_part2_colab_graphs.py` L876 — MUST be remediated identically).

2. **`MiniMax_H3_Episode_Batch.ipynb` (Cell[1] + Cell[5]):**
   - Cell[1] L1330 defines `_apply_platodoom_watermark_standalone` (byte-for-byte identical to Engine Cell[6]).
   - Cell[5] L372 defines `_probe_media_info`; Cell[5] L904 defines `stitch_episode_with_music_bed(episode_dir, episode, *, music_path=None, watermark_override=None)`.
   - Caller at Cell[5] L1407 (inside FIFO drain loop): `assembly = stitch_episode_with_music_bed(str(job_work_dir), episode_doc, music_path=resolved_music_path, watermark_override=job_doc.get("watermark_enabled"))`, followed by `package_and_publish_web_delivery(...)` (L1416) and `mark_job_completed_fenced(...)` (L1434).
   - Error handling in FIFO loop (L1439–L1470): `JobAbortedByFenceOrCancel`, `StructuralJobError`, and generic `Exception` (which `RuntimeError` hits; see §4.4 regarding test AST namespace safety).

3. **`MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cell[5] `id=lab_c5`):**
   - Cell[5] L1284 defines `_apply_platodoom_watermark_standalone` (byte-for-byte identical across all 5 notebooks).
   - Cell[5] L1357–L1386: concatenates or copies draft clip(s) to `draft_master_<ep_id>.raw.mp4`, then when `wm_enabled` is True calls `_apply_platodoom_watermark_standalone(raw_preview_mp4, final_preview_mp4, logo_path=wm_logo_path, duration_sec=wm_dur_sec, crf=16.0)`, then calls `package_and_publish_web_delivery(...)` (L1389).

4. **`MiniMax_H3_Character_Swap.ipynb` (Cell[5]):**
   - Cell[5] L33 defines `_probe_mp4(path_str)`; Cell[5] L984 defines `_apply_platodoom_watermark_standalone` (byte-for-byte identical).
   - Cell[5] L1092–L1105: when `_wm_en` is True, calls `_apply_platodoom_watermark_standalone(produced_mp4, tmp_mp4, logo_path=_wm_logo, duration_sec=_wm_dur, crf=16.0)`, then `video_probe_info = _probe_mp4(tmp_mp4)`, then `os.replace(tmp_mp4, final_video_drive_path)`, then `package_and_publish_web_delivery(...)` (L1146).

5. **`MiniMax_H3_Character_Swap_Batch.ipynb` (Cell[1] + Cell[5]):**
   - Cell[1] L1330 defines `_apply_platodoom_watermark_standalone` (byte-for-byte identical).
   - Cell[5] L27 defines `_probe_mp4(path_str)`; Cell[5] L690–L695: when `wm_en` is True, calls `_apply_platodoom_watermark_standalone(produced_mp4, tmp_mp4, logo_path=wm_logo, duration_sec=wm_dur, crf=16.0)`, then `video_probe = _probe_mp4(tmp_mp4)`, then `os.replace(tmp_mp4, final_swap_mp4)`, then `package_and_publish_web_delivery(...)` (L704).

**Note on `package_and_publish_web_delivery` (all 5 notebooks Cell[1]) & `package_rendered_video_for_web` (`platodoom/gcs_storage.py`):**
- Downstream consumers only transcode the already-mastered single-audio-stream MP4 (`-map 0:v:0 -map 0:a:0 -c:a aac`) and extract a poster JPG; neither uses `amix`, `sidechaincompress`, or `alimiter`. All mastering defects originate upstream in the 6 target surfaces.

---

## 3. Forensic Inventory of Existing Filtergraph Labels, `amix`/`sidechaincompress`/`alimiter` Sites & Probe Gaps

### 3.1 Byte-for-Byte Identical Standalone Watermarker Across All 5 Notebooks + `platodoom/watermark.py`

Verified via SHA-256: all 5 notebook copies of `_apply_platodoom_watermark_standalone` are **100% identical** (`sha256[:12]=90cea81ed973`, 67 lines, 4,420 bytes), and match `platodoom/watermark.py:880–975` structurally:

| Audio Label / Stage | Current Implementation (All 6 Standalone Watermarkers) | Confirmed ERR-06 Defect(s) |
|---|---|---|
| `[asfx]` | `[3:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={d_ms}\|{d_ms},apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},asetpts=PTS-STARTPTS[asfx]` | Already padded/trimmed to exact target duration (`48 kHz fltp stereo`). Keep aligned. |
| `[abase]` (with audio) | `[0:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase]` | **MISSING `apad=whole_dur={dur:.6f}`!** If `[0:a]` is shorter than video duration (e.g. `15.075s` vs `15.083s`), `amerge` would stop early on the shorter input. Must add `apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},asetpts=PTS-STARTPTS` before `afade`. |
| `[abase]` (no audio) | `anullsrc=channel_layout=stereo:sample_rate=48000,atrim=0:{dur:.6f},asetpts=PTS-STARTPTS[abase]` | Missing `aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo` (keep `atrim=0:{dur:.6f}` BEFORE any `apad=whole_dur={dur:.6f},atrim=0:{dur:.6f}` so infinite `anullsrc` terminates cleanly). |
| `[aout]` | `[abase][asfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]` | **(1) Uses buggy FFmpeg 6.1.1 `amix`** (`-0.612s` truncation). **(2) Missing `:level=false` on `alimiter`** (`+0.446 dB` auto-makeup gain). Must become `[abase][asfx]amerge=inputs=2,pan=stereo\|c0=c0+c2\|c1=c1+c3,alimiter=limit=0.95:level=false[aout]`. |
| Post-encode probe | **5 notebooks:** NONE before `os.replace(tmp_out, output_mp4)`! **watermark.py:** `probe_video_for_watermark(tmp_mp4)` omits `stream=duration` and only checks `has_audio`. | **Missing fail-fast A/V parity gate:** must `ffprobe` `tmp_out`/`tmp_mp4` with `stream=codec_type,duration,...`, verify BOTH video and audio streams exist with positive finite durations AND `abs(audio_dur - video_dur) <= 0.10`, delete temp file on failure, and raise before `os.replace`. |
| Source duration reference | Reads `format.duration` (`dur = float((info.get("format") or {}).get("duration") or 0.0)` in notebooks; `fmt.get("duration") or v_stream.get("duration")` in `watermark.py`). | If an input has audio longer than video, `format.duration` reflects the longer audio stream while `[vout]` ends at `v_stream.duration`. Preferring `v_stream.duration` when valid (falling back to `format.duration`) aligns `total_dur` with the exact `[vout]` timeline. |

### 3.2 Episode Stitcher Filtergraph (`stitch_episode_with_music_bed` in Engine Cell[6] & Batch Cell[5])

Engine Cell[6] (Cell L500–L614 / raw L3019–L3133) and Batch Cell[5] (Cell L979–L1071 / raw L3229–L3321) share the exact same filtergraph topology across all 6 `(has_music, ducking_enabled, wm_bundle)` combinations:

| Audio Label / Stage | Current Filtergraph (`Engine Cell[6]` & `Batch Cell[5]`) | Confirmed ERR-06 Defect(s) |
|---|---|---|
| `[a{i}]` (`has_audio=False`) | `anullsrc=channel_layout=stereo:sample_rate=48000,atrim=0:{target_dur:.6f},asetpts=PTS-STARTPTS[{a_lbl}]` | Add `aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo` for strict format consistency with `has_audio=True` clips. |
| `[adial]` | `clip_count == 1`: `{a_labels[0]}acopy[adial]`; `clip_count > 1`: `acrossfade=d={xfade_sec:.3f}:c1=tri:c2=tri[adial]` | **MISSING final full-duration alignment!** After `acrossfade`, `[adial]` can drift by sample rounding. Must align via `aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[adial]` (so both `[adial]` and `asplit=2[adial_mix][adial_sc]` are exact `total_video_dur`). |
| `a_mix_target` | `a_mix_target = "amix_pre_wm" if wm_bundle is not None else "aout"` | **Literal `"amix"` substring inside label name!** Rename `"amix_pre_wm"` → `"apre_wm"` so §5.2 zero-`amix` codebase audit passes with 0 matches. |
| `[mbed]` | `[{music_idx}:a]aresample=48000,aformat=...,atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS,volume={music_gain_db:.2f}dB,afade=t=out:st={fade_start:.6f}:d={eff_fade:.6f}[mbed]` | **MISSING `apad=whole_dur={total_video_dur:.6f}`.** Note input uses `-stream_loop -1` (infinite), so keep `atrim=0:{total_video_dur:.6f},apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS` before `volume/afade`. |
| `[mduck]` | `[mbed][adial_sc]sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250[mduck]` | **CRITICAL FFmpeg 6.1.1 secondary bug (`-0.630s` truncation)!** Must append `,aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[mduck]` immediately after `sidechaincompress` before entering `amerge`. |
| Stage 1 mix (`ducking=True`) | `[adial_mix][mduck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[{a_mix_target}]` | **(1) Uses `amix`**. **(2) Applies `alimiter` even when `wm_bundle is not None` (causing double limiter!)**. **(3) Missing `:level=false`**. Replace with `[adial_mix][mduck]amerge=inputs=2,pan=stereo\|c0=c0+c2\|c1=c1+c3{pre_lim}[{a_mix_target}]` where `pre_lim = "" if wm_bundle is not None else ",alimiter=limit=0.95:level=false"`. |
| Stage 1 mix (`ducking=False`) | `[adial][mbed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[{a_mix_target}]` | Same 3 defects. Replace with `[adial][mbed]amerge=inputs=2,pan=stereo\|c0=c0+c2\|c1=c1+c3{pre_lim}[{a_mix_target}]`. |
| Stage 1 (`has_music=False`) | `[adial]alimiter=limit=0.95[{a_mix_target}]` | Applies `alimiter` twice when `wm_bundle is not None`, and lacks `:level=false`. Replace with `[adial]acopy[apre_wm]` when `wm_bundle is not None`, and `[adial]alimiter=limit=0.95:level=false[aout]` when `wm_bundle is None`. |
| `[abase_wm]` | `[{a_mix_target}]atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase_wm]` | **MISSING `apad=whole_dur={total_video_dur:.6f}`** and explicit `aformat` before `amerge`. Change to `[apre_wm]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase_wm]`. |
| `[asfx_wm]` | `[{wm_sfx_idx}:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={d_ms}\|{d_ms},apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[asfx_wm]` | Already duration-aligned at `48 kHz fltp stereo`. Keep aligned. |
| Stage 2 `[aout]` | `[abase_wm][asfx_wm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]` | **(1) Uses `amix`**. **(2) Missing `:level=false`**. Replace with `[abase_wm][asfx_wm]amerge=inputs=2,pan=stereo\|c0=c0+c2\|c1=c1+c3,alimiter=limit=0.95:level=false[aout]` (now the **sole** limiter pass in the entire graph). |
| Post-encode `_probe_media_info` | Requests `stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,nb_frames,sample_rate,channels` (NO `duration`!). Checks only `if not out_info["video"] or not out_info["audio"]:`. | Add `duration` to `stream=...` in `_probe_media_info` (returning additive `video_duration` / `audio_duration` floats), validate BOTH streams & positive finite durations & `abs(audio_dur - video_dur) <= 0.10`, unlink `tmp_master` on failure, and raise `RuntimeError` BEFORE `os.replace(tmp_master, master_path)`. |

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Return Contracts)

### 4.1 `platodoom/watermark.py`
- **`WatermarkError(code: str, message: str, *, status_code: int = 400, details: Optional[Dict[str, Any]] = None)`** (`L41–L69`):
  - Reuse for fail-fast parity gate errors (e.g., `WATERMARK_OUTPUT_INVALID` on missing stream/duration, `WATERMARK_AV_DURATION_MISMATCH` on `|audio_dur - video_dur| > 0.10`, `status_code=500`, populated `details`).
- **`probe_video_for_watermark(video_path: Path | str, *, source_name: Optional[str] = None) -> Dict[str, Any]`** (`L206–L277`):
  - Existing return keys: `path`, `width`, `height`, `even_width`, `even_height`, `fps`, `duration_sec`, `size_bytes`, `has_audio`, `video_codec`, `audio_codec`, `watermark_marker_present`, `already_watermarked`.
  - Extend `ffprobe -show_entries` `stream=` list to include `duration`, and add additive keys `video_duration_sec: Optional[float]` and `audio_duration_sec: Optional[float]` (parsed strictly from each stream's `"duration"`, never silently masked with `format.duration`).
- **`apply_platodoom_watermark(input_video, output_video, *, logo_path=None, duration_sec=3.0, crf=15.0, allow_double_watermark=False, progress_cb=None, env=None) -> Dict[str, Any]`** (`L820–L1034`):
  - Keep signature & return keys intact (`ok`, `output_path`, `width`, `height`, `fps`, `duration_sec`, `size_bytes`, `has_audio`, `watermark_window_sec`, `watermark_marker`, `elapsed_sec`; optionally add additive `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec`).
  - Downstream caller: `apply_watermark_on_gcs_object` (`platodoom/watermark.py:1229`), which is called by `platodoom/films.py:19569` (`_run_job`) and tested live by `tests/test_fs033_wipe_and_metadata.py:696`. Raising `WatermarkError` before `os.replace` guarantees `apply_watermark_on_gcs_object` never uploads a truncated video to GCS.

### 4.2 Colab Notebooks (All 5 Notebooks)
- **`_apply_platodoom_watermark_standalone(input_mp4: str, output_mp4: str, *, logo_path: str, duration_sec: float = _WM_DEFAULT_DURATION_SEC, crf: float = 16.0) -> dict`**:
  - Defined identically in: Engine Cell[6] L301, Batch Cell[1] L1330, Turbo8 Cell[5] L1284, Character Swap Cell[5] L984, Character Swap Batch Cell[1] L1330.
  - Keep exact signature & return dict (`enabled`, `applied`, `duration_sec`, `logo_path`, `marker`, `elapsed_sec`; additive `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec` safe).
  - Keep all 5 copies byte-for-byte identical after remediation.
- **`_probe_media_info(path: str) -> dict`**:
  - Defined in Engine Cell[6] L370 and Batch Cell[5] L372.
  - Existing return keys: `duration`, `bit_rate`, `video`, `audio`, `has_audio`.
  - Add `duration` to `stream=...` in `ffprobe` args and add additive `video_duration` / `audio_duration` keys (preserving all existing keys).
- **`stitch_episode_with_music_bed(...) -> dict`**:
  - Engine Cell[6] L423: `(episode_dir: str, episode: dict, *, music_path: str | None = None, studio_root: str | None = None) -> dict` — returns `ok`, `master_path`, `clip_count`, `segment_count`, `duration_sec`, `music_mixed`, `watermark_applied`, `watermark_duration_sec`, `elapsed_sec`.
  - Batch Cell[5] L904: `(episode_dir: str, episode: dict, *, music_path: str | None = None, watermark_override: bool | None = None) -> dict` — returns `master_path`, `duration_sec`, `music_mixed`, `watermark_applied`, `elapsed_sec`.
  - Keep both signatures and existing return keys intact!

### 4.3 Upstream Callers, Packaging & Critical Test-Harness Compatibility Invariants

| Consumer / Test File | Reference | Critical Constraint for Part 3 Implementation |
|---|---|---|
| `tests/test_fs036_long_clips_keyframes_chaining.py` (L1300–L1355) | Extracts Engine Cell[6] `["_wm_extract_config", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` and Batch Cell[5] `["resolve_clip_continuation_nb", "partition_episode_render_segments", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` via AST and runs real FFmpeg! | **DO NOT call any new top-level helper function from `stitch_episode_with_music_bed`** (e.g. a new top-level `_assert_av_parity` or `StructuralJobError`), or `test_fs036` will fail with `NameError`! Implement the parity check directly using `_probe_media_info` + inline checks inside `stitch_episode_with_music_bed` (raising `RuntimeError`), and inline inside `_apply_platodoom_watermark_standalone` (raising `RuntimeError`). |
| `tests/test_fs038_part2_colab_graphs.py` (L873–L886) | Asserts presence of `def stitch_episode_with_music_bed(`, `def _apply_platodoom_watermark_standalone(`, `# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark`, and `def _wm_extract_config(` in their exact cells. | Preserve all function names, signatures, header comment, and cell indices (`Engine=7`, `Turbo8=6`, `Batch=6`, `Swap=6`, `SwapBatch=6`). |
| `tests/test_fs033_wipe_and_metadata.py` (L610–L725) | Executes `apply_watermark_on_gcs_object` live against a real synthesized MP4. | Real local FFmpeg (`9.0.1`) runs the updated `platodoom/watermark.py` filtergraph & parity gate automatically during regression tests. |
| `platodoom/films.py` (`L19421`, `L19569`) | Calls `apply_watermark_on_gcs_object` in background thread and serializes `WatermarkError` to job error state. | No edits required; new `WatermarkError` parity codes propagate cleanly without touching `platodoom/films.py`. |
| `platodoom/films_colab.py`, `platodoom/bundle.py`, `bin/platodoom.mjs` | Package & stage `platodoom/watermark.py` and all 5 `.ipynb` notebooks by relative path (zero hardcoded checksums). | No edits required; notebooks must remain valid JSON with zero leaked secrets. |
| `notebooks/MiniMax_H3_Character_Swap.ipynb` Cell[5] L1094 & `MiniMax_H3_Character_Swap_Batch.ipynb` Cell[5] L692 | Call `_apply_platodoom_watermark_standalone(produced_mp4, tmp_mp4, ...)` followed by `_probe_mp4(tmp_mp4)` and `os.replace(tmp_mp4, final_swap_mp4)`. | Do NOT require audio in `_probe_mp4` (since unwatermarked `wm_en=False` swap outputs can legitimately be silent if the source video had no audio). Enforce the A/V parity gate inside `_apply_platodoom_watermark_standalone` before `os.replace(tmp_out, output_mp4)`. |

---

## 5. Summary of Required Edits & Missing Verification Artifacts

1. **Edit `platodoom/watermark.py`:**
   - Extend `probe_video_for_watermark` `ffprobe` query with `stream=...,duration` and return additive `video_duration_sec` / `audio_duration_sec`.
   - In `apply_platodoom_watermark`: align `[abase]` with `apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS` (and `aformat=...fltp:48000:stereo` + `atrim` on `anullsrc` branch); replace `amix=...alimiter=limit=0.95[aout]` with `[abase][asfx]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]`; enforce post-encode `ffprobe` A/V stream presence & `|audio_dur - video_dur| <= 0.10s` parity gate (unlinking `tmp_mp4` and raising `WatermarkError` before `os.replace`).
2. **Edit `_apply_platodoom_watermark_standalone` identically across all 5 Colab notebooks** (`Engine` Cell[6], `Episode_Batch` Cell[1], `Turbo8` Cell[5], `Character_Swap` Cell[5], `Character_Swap_Batch` Cell[1]):
   - Align `[abase]` (both audio and `anullsrc` branches) to exact `b["end"]` (`48 kHz fltp stereo`); replace `amix=...alimiter=limit=0.95[aout]` with `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]`; add post-encode `ffprobe` (`stream=codec_type,duration`) parity gate (`<= 0.10s`) with `tmp_out` cleanup on failure before `os.replace(tmp_out, output_mp4)`.
3. **Edit `_probe_media_info` and `stitch_episode_with_music_bed` in both `MiniMax_H3_Episode_Engine.ipynb` (Cell[6]) and `MiniMax_H3_Episode_Batch.ipynb` (Cell[5]):**
   - Add `duration` to `stream=...` in `_probe_media_info` and expose `video_duration` / `audio_duration`.
   - Align `[adial]`, `[mbed]`, `[mduck]` (immediately post-`sidechaincompress`), and `[abase_wm]` to exact `total_video_dur` (`48 kHz fltp stereo` via `apad=whole_dur` + `atrim=0:...` + `asetpts=PTS-STARTPTS`, keeping `atrim` before `apad` on looped `[mbed]`).
   - Rename `a_mix_target` `"amix_pre_wm"` → `"apre_wm"` (zero `amix` substrings anywhere).
   - Replace all 3 `amix` invocations (`[adial_mix][mduck]`, `[adial][mbed]`, `[abase_wm][asfx_wm]`) with `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`.
   - Apply **exactly one** `alimiter=limit=0.95:level=false` at final `[aout]` (never on `[apre_wm]`).
   - Enforce post-encode A/V duration parity gate (`|audio_dur - video_dur| <= 0.10s` + both streams present with valid positive durations) inline using `_probe_media_info(tmp_master)`, unlinking `tmp_master` and raising `RuntimeError` before `os.replace(tmp_master, master_path)`.
4. **Missing Verification Component (New Test Suite):**
   - No Part 3 test file exists yet (Part 1 has `tests/test_fs038_part1_compiler_and_studio.py`, Part 2 has `tests/test_fs038_part2_colab_graphs.py`). Downstream stages should add a dedicated `tests/test_fs038_part3_audio_mastering.py` covering static zero-`amix` / single-`alimiter(level=false)` / exact-label audits across all 6 surfaces, live FFmpeg mastering execution across all 6 `(music/ducking/watermark)` combinations + standalone watermarker (with both audio and silent inputs), RMS/gain/duration parity assertions, and negative fail-fast parity-gate tests (artificially truncated audio > `0.10s` rejected before atomic replace/publish).

