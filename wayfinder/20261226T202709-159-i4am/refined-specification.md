# Refined Specification (Auto-Bridged Stage 1 for FS-038 Part 1 Run `20261226T202709-159-i4am`)

## Active FS-038 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T202709-159-i4am/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261226T202709-159-i4am/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, and Part 1 pytest + Playwright verification).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261226T202709-159-i4am` for merge before running `scan-plan-implement-fs038-part2.mts`.

## FS-038 PART 1 OF 3 Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution (ZERO silent fallback/masking), and runtime-reality verification.
- **STRICT PART 1 SCOPE ONLY (Part 2 Colab Graphs & Part 3 FFmpeg Audio Mastering Deferred):**
  - **IN SCOPE:**
    1. **Reference Slot Integrity Across ALL 4 Compiler Paths (§2.3, EC-01..EC-03):**
       - Eliminate destructive category-sorted episode-to-clip slot remapping on already clip-local prompts (`compile_single_custom_clip` LLM & Verbatim, `reroll_single_clip`, `compile_episode_prompts` with pre-assigned `clip_refs_plan`, `compile_verbatim_episode`, and Public `+ Create` via `gemini_compiler.py`). Any non-canonical order (`[person, person, set, person]`, `[set, person]`, `[prop, person]`, `[style, person]`, `[person, set, prop]`, `[person, style, set]`) with 0 pinned keyframes MUST preserve exact 1:1 `<Subject>` / `<Picture>` slot fidelity.
       - If any legacy episode-subset compaction path remaps episode indices, include ONLY the slots actually presented to the LLM (never unselected `selected=False` library items).
       - Fix `_adapt_scenario_for_attached_refs` in `episode_compiler.py` so explicit `<Subject N>` / `Subject N` tags (`1 <= N <= clip_subject_count`) are preserved intact when a `set`/`prop` precedes a `person` (never replacing `<Subject 4>` with `'the other person'`).
       - Fix top-level `episode.json -> assets` aggregation in `platodoom/films.py` (`syncKcDraftAssetsAndMusic()`) AND normalize in `validate_episode_manifest` (`platodoom/channels.py`): strip clip-local `picture_slot`, `frame_role`, `keyframe_time_sec` and assign globally unique sequential episode-level `set_id` (`set_1..set_M`), `item_id`, `style_id`. Ensure `reroll_single_clip` binds slots strictly from the target clip's own `references`, never cross-clip `draft.assets`.
    2. **Fail-Fast Semantic & Cross-Section Validators (§2.3, EC-04):**
       - Stop silently masking explicit contradictory `retention_analysis` markers in `format_ref2va_prompt`: if the compiler emitted an explicit marker disagreeing with the slot's locked retention marker, surface the mismatch so `validate_ref2va_prompt` fails fast (`INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) instead of silently overwriting prose and hiding a slot inversion (filling defaults when `retention_analysis` is absent in Verbatim mode remains allowed).
       - Add `'person'` to the `'location environment'` rejection guard in both `format_ref2va_prompt` and `validate_ref2va_prompt`.
       - Reject on-screen spoken dialogue (`<Subject s> (Sx)` paired with `<d>...</d>`) assigned to a `kind == 'set'` or `kind == 'style'` visual slot (`INVALID_SPEAKER_SLOT_KIND`).
       - Stop silently papering over dropped/collided `<Subject s>` references in LLM-compiled prompts by auto-appending boilerplate to `summary:` — let `validate_ref2va_prompt` fail fast (`GHOST_REFERENCE_IMAGE`); keep Verbatim auto-anchoring intact.
    3. **Chained-Clip Continuity, Overlap-Aligned Timeline & Shared Chain Seed (§2.2, EC-05..EC-07):**
       - When `chain_from_previous == True` and Camera Framing is Auto/unset, deterministically inherit `previous_clip`'s `camera_style_id` and `camera_motion`/`camera_style_label` (never draw a random contrasting camera style). Pass `previous_clip`'s camera framing, ending state, visual refs, and soundscape into `_format_previous_clip_continuity_block`.
       - Align chained clip prompts & timed-cut validation (`[Shot N] At MM:SS.mmm`, `N >= 2`) to the sampled window's exact time axis (`overlap_sec = overlap_frames / 24.0 = 0.917s`, `window_duration_sec = window_frames / 24.0`): instruct `[Shot 1]` that `00:00.000–00:00.917` is occupied by Clip `i-1`'s ending 22 frames (forbidding instant room teleport or 180° flip at `t=0` when changing sets — require continuous motion/progression out of Clip `i-1`'s space or a clean timed `[Shot 2]` cut after the overlap), and enforce `overlap_sec + 0.50s <= t_k <= window_duration_sec - 0.50s` (`[1.42s, 5.38s|10.33s|14.58s]`) on chained clips while keeping `[0.50s, visible_duration_sec - 0.50s]` on unchained clips (update any existing FS-036 unit test that used chained cut `< 1.42s` only if strictly needed to reflect FS-038 §2.2).
       - Inherit `previous_clip.seed` (tracing back to chain root `C_start`) whenever compiling a chained clip without an explicit operator seed override, AND synchronize chain-run root seed cleanly during draft clip chaining/reordering in `episode_compiler.py` (`reindex_custom_clips`) and `films.py`.
    4. **Honest Physics Advisory, Start-Frame Scale Continuity & Style Citation Hygiene (§2.4, EC-10, EC-12):**
       - In BOTH `platodoom/visual_styles.py` and `platodoom/films.py`, evaluate `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` against the asset's **underlying stored provenance** (`provenance == 'raw_photo'` / `already_stylized == False`) whenever `is_stylized` is true AND the operator pins `retention_mode == 'fully_preserved'` OR sets `provenance_override == 'stylized'` (`Keep as-is`). Toggling `Keep as-is` MUST NEVER suppress this warning.
       - When a clip combines a pinned `start_frame` with character `reference` images, instruct `[Shot 1]` in the compiler prompt to open continuously inside `<Picture k>`'s exact environment, bind `<Subject s>` onto figures emerging/moving within `<Picture k>`'s space (via smooth motion/push-in rather than cutting away to a reference photo's white studio backdrop), and avoid injecting unrequested `'studio-like space'` cues in `overall_soundscape`.
       - Strip stray pasted citation markup (`[cite: 11]`, `[cite: 1, 2]`, case-insensitive) cleanly during `resolve_visual_style` in `platodoom/visual_styles.py`.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Zero edits to ANY `notebooks/*.ipynb` file, `platodoom/watermark.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `platodoom/image_studio.py`, `platodoom/films_colab.py`, `web/`, FS-028 render profile schedulers (`beta`/`simple`), existing `.sandcastle/scan-plan-implement-fs003..037*.mts`, `.sandcastle/scan-plan-implement-fs038-part2.mts`, `.sandcastle/scan-plan-implement-fs038-part3.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`, write and pass comprehensive `tests/test_fs038_part1_compiler_and_studio.py` covering every §5.1 Part 1 contract + regression suites (`test_fs028`, `test_fs030`, `test_fs031`, `test_fs034`, `test_fs035`, `test_fs036`, `test_web_api.py`), AND boot a real local `FilmsLocalServer` with an isolated fake/local store to live-verify via scoped `playwright` MCP (`0` JS console errors): (a) toggling `Keep as-is` + `fully_preserved` on a `raw_photo` under a stylized channel STILL displays the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` warning, (b) attaching non-canonical `[person, person, set, person]` refs preserves exact `1..4` slots and compiles cleanly, and (c) enabling `Chain from previous clip` on Clip 2 preserves clean draft `assets` (no duplicate `picture_slot`/`set_1`) and inherits Clip 1's seed/camera cleanly. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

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
# Codebase & Runtime Dataflow Map — FS-038 Part 1 of 3

**Target Specification:** [functional_specification_038.md](../../functional_specification_038.md) — **Part 1 of 3 Scope Override**:
- **In Scope:** Prompt Compiler Slot Integrity (§2.3), Chained-Clip Continuity — compiler/validator/UI (§2.2), Fail-Fast Semantic Validators (§2.3 #4), Honest Physics Advisories & Start-Frame Continuity Authoring & Style Citation Hygiene (§2.4 #1, #2, #4), Clean Draft Assets (§2.3 #3), Edge Cases `EC-01`–`EC-07`, `EC-10`, `EC-12`, and Automated Verification (§5.1).
- **Strictly Deferred (Parts 2 & 3 — DO NOT EDIT in Part 1):** All `notebooks/*.ipynb` files (§2.1, §2.2 Colab graph, §2.4 #3 keyframe pre-crop, §2.5 Colab mastering), `platodoom/watermark.py` (§2.5 local watermarking), and out-of-scope modules (`platodoom/afk/`, `platodoom/rsi/`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `platodoom/image_studio.py`, `platodoom/films_colab.py`, `web/`).

**Authoritative Vocabulary:** Aligned with [LANGUAGE.md](../../LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 In-Scope Module Architecture

| File | Lines | Architectural Role in FS-038 Part 1 |
|---|---:|---|
| `platodoom/episode_compiler.py` | 4,638 | Prompt authoring, slot binding, slot remapping, scenario adaptation, previous-clip continuity block, hydration, and all Ref2VA compilation entrypoints (`compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reindex_custom_clips`). |
| `platodoom/channels.py` | 10,872 | Canonical constants (`CONTINUATION_OVERLAP_FRAMES`, `CHAIN_CONTINUATION_PRESETS`, `SHOT_END_MIN_REMAINING_SEC`), independent `<Picture 1..K>` vs `<Subject 1..S>` slot layout (`compute_visual_slot_layout`), 6-section prompt assembler (`format_ref2va_prompt`), prompt validator (`validate_ref2va_prompt`), shot timecode validator (`validate_detailed_description_shot_timecodes`), manifest validator (`validate_episode_manifest`), channel prefs (`get_channel_preferences` / `save_channel_preferences`), and `ChannelGCSStore.publish_episode_manifest`. |
| `platodoom/visual_styles.py` | 1,177 | Pure-stdlib single source of truth for Visual Style normalization/resolution (`normalize_visual_style_input`, `resolve_visual_style`, `_make_style_spec`), per-clip provenance resolution (`resolve_effective_clip_provenance`), and visual retention + physics advisory resolution (`resolve_effective_visual_retention`, `build_default_retention_explanation`). |
| `platodoom/films.py` | 23,555 | Local Studio HTTP server (`FilmsLocalServer`) + embedded HTML/CSS/JS Studio SPA. Houses HTTP handlers (`POST /clips/compile`, `POST /compile`, `POST /reroll-clip`, `POST /episodes/publish`) and the JS mirrors for visual style (`cleanStyleWsJS`, `getActiveEpisodeVisualStyleJS`), provenance/retention/advisories (`resolveEffectiveClipProvenanceJS`, `resolveEffectiveVisualRetentionJS`, `collectPhysicsAdvisoriesJS`), Custom Clip Builder (`renderCustomClipComposer`, `compileAndAddCustomClip`), Draft Cards & reorder/chain/reroll/publish (`reindexKcDraftClips`, `moveKcDraftClip`, `removeKcDraftClip`, `syncKcDraftAssetsAndMusic`, `renderKcDraft`, `rerollKcClip`, `checkRef2vaTechnicalGuards`, `recompactClipReferencesAndPrompt`). |
| `platodoom/gemini_compiler.py` | 1,441 | Direct Gemini API structured JSON client + `{Public TikTok-Style Website}` submission compiler (`select_website_auto_seed_and_costar`, `compile_website_custom_scene_submission`, `sweep_pending_compile_jobs`) delegating single-clip compilation to `compile_single_custom_clip`. |
| `platodoom/web_api.py` | 2,908 | `{Public TikTok-Style Website}` HTTP server (`WebApiService._normalize_scene_submission_payload`, `submit_custom_scene`, `get_channel_catalog`) delegating validation to `visual_styles` / `channels` and compilation to `compile_website_custom_scene_submission`. |

### 1.2 Active Entry Points Across All 4 Compiler Paths

1. **`{Custom Clip Builder}` Single-Clip Compile (Local Studio):**
   - UI: `compileAndAddCustomClip()` (`platodoom/films.py:10808`) -> `POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:21322`) -> `compile_single_custom_clip()` (`platodoom/episode_compiler.py:4143`) [supports `agy-local`, `qwen3.8-27b`, `gemini`, and `verbatim=True`].
2. **Single-Clip Re-Roll (Local Studio):**
   - UI: `rerollKcClip()` (`platodoom/films.py:15185`) -> `POST /api/channels/<cid>/reroll-clip` (`platodoom/films.py:21742`) -> `reroll_single_clip()` (`platodoom/episode_compiler.py:3508`) [LLM & Verbatim].
3. **Full & Verbatim Episode Compile (Local Studio — Seed Bank Montage / Continuous Narrative):**
   - UI: `compileKcEpisode()` (`platodoom/films.py:15089`) + `buildKcSelectedAssets()` (`platodoom/films.py:14923`) -> `POST /api/channels/<cid>/compile` (`platodoom/films.py:21650`) -> `compile_episode_prompts()` (`platodoom/episode_compiler.py:3237`) / `compile_verbatim_episode()` (`platodoom/episode_compiler.py:2932`).
4. **`{Public TikTok-Style Website}` `+ Create` Custom Scene:**
   - HTTP: `POST /api/submissions/scene` (`platodoom/web_api.py`) -> `WebApiService.submit_custom_scene()` (`platodoom/web_api.py:1857`) -> `_normalize_scene_submission_payload()` (`platodoom/web_api.py:1580`) -> `compile_website_custom_scene_submission()` (`platodoom/gemini_compiler.py:572`) -> optional `select_website_auto_seed_and_costar()` (`platodoom/gemini_compiler.py:415`) -> `compile_single_custom_clip(..., compiler_backend="gemini")` (`platodoom/gemini_compiler.py:787`).
5. **Manifest Publish Gate:**
   - UI: `#kcPublishBtn` (`platodoom/films.py:16066`) -> `syncKcDraftAssetsAndMusic()` -> `POST /api/channels/<cid>/episodes/publish` (`platodoom/films.py:21809`) -> `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:10221`) -> `validate_episode_manifest()` (`platodoom/channels.py:6000`).

### 1.3 Relevant Existing Test Suites (7 Suites, 7,789 Lines Total)

- `tests/test_fs028_visual_styles_and_zero_lora.py` (1,527 lines)
- `tests/test_fs030_visual_retention_controls.py` (802 lines) — **CRITICAL IMPACT (see §4.7)**
- `tests/test_fs031_per_clip_dialogue_controls.py` (1,111 lines)
- `tests/test_fs035_social_full_parity.py` (1,079 lines)
- `tests/test_fs036_long_clips_keyframes_chaining.py` (1,367 lines)
- `tests/test_web_api.py` (967 lines)
- `tests/test_batch_storage_and_compiler.py` (946 lines)

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Path A — `{Custom Clip Builder}` Compile -> Draft State -> Publish (`ERR-02`, `ERR-03`, `ERR-04`, `ERR-07`)

```
renderCustomClipComposer() [films.py:10270]
  ├─ User clicks refs in arbitrary order -> cc.visualRefs[0..K-1] (e.g. [person, person, set, person])
  ├─ Prov toggle ("Keep as-is"/"Restyle") -> vr.provenance_override = "stylized" | "raw_photo" [films.py:10454]
  ├─ Retention select -> vr.retention_mode = "auto" | "fully_preserved" | ... [films.py:10461]
  ├─ Advisory strip -> collectPhysicsAdvisoriesJS(cc.visualRefs, effStyle) -> resolveEffectiveVisualRetentionJS()
  │    [BUG ERR-04]: checks prov.effective_provenance !== "stylized" instead of underlying rawProv!
  └─ compileAndAddCustomClip() [films.py:10808] -> POST /api/channels/<cid>/clips/compile [films.py:21322]
       └─ compile_single_custom_clip() [episode_compiler.py:4143]
            ├─ _normalize_single_clip_visual_references() -> preserves exact 1..K operator order
            ├─ compute_visual_slot_layout(bound_refs) -> independent <Picture 1..K> vs <Subject 1..S>
            ├─ resolve_visual_style() [BUG ERR-07: does NOT strip `[cite: N]`]
            ├─ Seed selection [line 4312]: [BUG ERR-03: mints random seed even when is_chained=True]
            ├─ Camera selection [line 4322]: [BUG ERR-03: draws random camera even when is_chained=True & Auto]
            ├─ Splits bound_refs by category into subjects_only/items_only/sets_only/styles_only [lines 4334-4337]
            ├─ Builds user_prompt:
            │    ├─ _format_previous_clip_continuity_block() [BUG ERR-03: omits prev camera & 00:00.000-00:00.917 overlap & diff-set rule]
            │    ├─ max_cut_sec computed from c_dur instead of window_duration_sec; omits >= 1.42s floor [line 4487]
            │    └─ [BUG ERR-04]: omits start_frame scale/identity continuity & anti-"studio-like space" soundscape rules
            └─ _build_clip_ref2va_prompt(rc, refs=bound_refs, subjects=subjects_only, ..., sets=sets_only) [lines 4371/4579]
                 ├─ [BUG ERR-02]: unconditionally runs _remap_episode_slots_to_clip_slots() when 0 keyframes!
                 │    Constructs episode_slots in forced category order [person->item->set->style],
                 │    computing ep_to_clip={3:4, 4:3} and INVERTING <Subject 3> <-> <Subject 4>!
                 ├─ format_ref2va_prompt() [channels.py:2916]
                 │    ├─ [BUG ERR-02]: lines 3155-3182 auto-append "Set inside <Subject N>." into summary: on LLM runs
                 │    ├─ [BUG ERR-02]: line 3392 omits "person" from "location environment" check & silently replaces bad defs
                 │    └─ [BUG ERR-02]: lines 3366-3385 & 3516-3535 silently overwrite contradictory retention_analysis markers!
                 └─ validate_ref2va_prompt() [channels.py:3622]
                      ├─ [BUG ERR-02]: line 3846 omits "person" from "location environment" check
                      ├─ [BUG ERR-02]: missing guard rejecting <Subject s> (Sx) + <d> on kind in ("set", "style")
                      └─ [BUG ERR-03]: line 3937 calls validate_detailed_description_shot_timecodes() with visible_duration_sec only
```

After returning `compiledClip` to the Studio SPA:
```
kcState.draft.clips.push(compiledClip) [films.py:10942]
  ├─ reindexKcDraftClips() [films.py:10685] -> [BUG ERR-03/EC-07: does NOT sync chained clip seeds to C_start.seed]
  ├─ syncKcDraftAssetsAndMusic() [films.py:10734]
  │    └─ [BUG ERR-02/EC-02]: pushes raw clip ref objects into draft.assets.{subjects,items,sets,styles},
  │         leaking clip-local `picture_slot`/`frame_role`/`keyframe_time_sec` AND duplicating `set_1`/`item_1`/`style_1` IDs!
  └─ #kcPublishBtn -> POST /episodes/publish -> ChannelGCSStore.publish_episode_manifest()
       └─ validate_episode_manifest() [channels.py:6000] -> writes `channels/<cid>/episodes/<ep_id>/episode.json` to GCS
```

### 2.2 Path B — Single-Clip Re-Roll (`ERR-02`, `ERR-03`)

```
rerollKcClip() [films.py:15185] -> POST /api/channels/<cid>/reroll-clip [films.py:21742]
  ├─ [BUG ERR-02]: lines 21772-21783 inject ALL unselected GCS refs/assets/ as `{**a, "selected": False}` when draft.assets.items is empty!
  └─ reroll_single_clip() [episode_compiler.py:3508]
       ├─ Extracts cross-clip union subjects/items/sets/styles from validated_draft["assets"] + request["items"] [lines 3569-3578]
       ├─ [BUG ERR-03]: lines 3726-3732 draw random camera avoiding prev_cam_id even when target_chained=True (and never persist camera_style_id on new_clip!)
       ├─ _build_reroll_compiler_prompt() [episode_compiler.py:1756]
       │    ├─ Displays target clip's prev_refs in exact prev_layout order [lines 1837-1846]
       │    ├─ Calls _adapt_scenario_for_attached_refs(raw_scenario, prev_refs, prev_voices) [line 1896]
       │    │    └─ [BUG ERR-02/EC-02]: lines 1483-1499 map `<Subject N>` ONLY against `person_slots`!
       │    │         On `[p1, p2, set3, p4]`, `<Subject 4>` -> `"the other person"`, `<Subject 3>` -> `<Subject 4>`!
       │    └─ [BUG ERR-03]: line 1916 computes max_cut_sec from vis_dur; _format_previous_clip_continuity_block omits camera/overlap/diff-set rules
       ├─ [BUG ERR-02]: lines 3839-3855 if LLM returns subject_labels/item_ids/set_ids, re-runs _assign_clip_references against cross-clip assets!
       ├─ [BUG ERR-02]: lines 3682 & 3866 pass cross-clip/unselected subjects/items/sets/styles to _build_clip_ref2va_prompt() -> _remap_episode_slots_to_clip_slots()!
       └─ [BUG ERR-03]: lines 3655 & 3889 always mint a fresh random seed even when target_chained=True (and don't resync chained followers if Clip 1 rerolls)!
```

### 2.3 Path C — Full & Verbatim Episode Compile (`ERR-02`, `EC-03`)

```
compileKcEpisode() [films.py:15089]
  ├─ buildKcSelectedAssets() [films.py:14923] -> sends ALL non-excluded GCS items with `selected: true | false`
  └─ POST /api/channels/<cid>/compile [films.py:21650]
       ├─ If body lacks items, lines 21673-21686 inject ALL non-excluded GCS assets with `selected: False`
       └─ compile_episode_prompts() [3237] / compile_verbatim_episode() [2932]
            ├─ compile_episode_prompts builds clip_refs_plan via _preassign_clip_references() [line 3369] (only selected/seed-bound items)
            ├─ compile_verbatim_episode authors prepared_clips using bound_items only [lines 3022-3078]
            ├─ [BUG ERR-02/EC-03]: compile_episode_prompts line 3466 strips `"selected"` from `items` and passes ALL items (including unselected!)
            │    to _validate_and_hydrate_compiled_clips(); compile_verbatim_episode line 3124 ALSO passes ALL items (including unselected!)
            └─ _validate_and_hydrate_compiled_clips() [2615] -> _build_clip_ref2va_prompt() [2784]
                 └─ Runs _remap_episode_slots_to_clip_slots() with ALL unselected items in `episode_slots`,
                      inflating `ep_idx` before `sets` and `styles` and shifting `<Subject N>` tags onto wrong slots!
```

### 2.4 Path D — `{Public TikTok-Style Website}` `+ Create` (`ERR-02`, `ERR-04`, `ERR-07`)

```
POST /api/submissions/scene -> WebApiService.submit_custom_scene() [web_api.py:1857]
  ├─ _normalize_scene_submission_payload() [web_api.py:1580]
  │    ├─ Enforces single-clip (`PUBLIC_CHAINING_NOT_SUPPORTED`)
  │    ├─ Locks kind=="style" to retention_mode="attribute_transfer"; normalizes retention_mode on other refs
  │    ├─ Calls resolve_visual_style() [line 1731] -> benefits directly from `[cite: N]` sanitization
  │    └─ Writes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` & enqueues PENDING_COMPILE
  └─ compile_website_custom_scene_submission() [gemini_compiler.py:572]
       ├─ Pre-validates caps & frame_roles [lines 681-689]
       ├─ Computes style_slots & eff_visual_style [lines 656-698] BEFORE auto-costar insertion!
       ├─ If scenario blank: select_website_auto_seed_and_costar() [line 748 -> 415]
       │    ├─ Inserts co-star right after first person ref (`updated_refs.insert(first_person_idx + 1, costar_ref)` [line 526])
       │    ├─ Can produce non-canonical order (e.g. `[set, person1, costar]`) AND shift any trailing `style` ref slot by +1!
       │    └─ [SUBTLE BUG]: If `[person1, style_ref]` became `[person1, costar, style_ref]`, `eff_visual_style`
       │         computed at line 692 still cites `<Subject 2>` instead of `<Subject 3>` because resolve_visual_style()
       │         at compile_single_custom_clip:4282 returns an already-stylized `style_ref` spec without re-evaluating slots!
       ├─ Delegates to compile_single_custom_clip(..., chain_from_previous=False, compiler_backend="gemini") [line 787]
       │    └─ Previously hit ERR-02 whenever visitor attached `[set, person]` / `[prop, person]` / `[style, person]` with 0 keyframes!
       ├─ Builds raw_manifest["assets"] by deep-copying bound_refs [lines 824-828] -> leaks clip-local picture_slot/frame_role/keyframe_time_sec!
       └─ validate_episode_manifest() [line 891] -> transition_compiled_job_to_queued() -> GCS `{GCS Single Source of Truth}`
```

### 2.5 Storage Schemas Touched by FS-038 Part 1

1. **`episode.json` (`channels/<cid>/episodes/<ep_id>/episode.json` and `platodoomsocial/<date>/<ep_id>/episode.json`):**
   - `visual_style`: `{preset, label, prompt, is_stylized, triggered_by_style_ref, signature}` — `prompt`, `label`, `signature` must be free of `[cite: ...]` tags.
   - `assets`: `{subjects[], items[], sets[], styles[], voices[], music}` — episode-level catalog ONLY; MUST NOT carry clip-local `picture_slot`, `frame_role`, `keyframe_time_sec`, and MUST carry globally unique sequential IDs (`set_1..set_M`, `item_1..item_P`, `style_1..style_Q`).
   - `clips[i]`: `{clip_index, beat_role, shot_scale, camera_motion, camera_style_id, camera_style_label, sfx_notes, duration_sec, num_frames, fps, chain_from_previous, continuation: {overlap_frames, extension_frames, window_frames} | None, seed, prompt, dialogue_mode, situation, spoken_dialogue, spoken_word_count, references[], voice_references[], style_signature}`.
2. **Channel Config & Preferences (`channels/<cid>/channel.json` on GCS & `~/.platodoom/config.json` locally):**
   - `default_visual_style` hydrated through `normalize_visual_style_input()` & `resolve_visual_style()` (`channels.py:4950, 4964`).

---

## 3. Existing Modules & Functions to Reuse

Do **not** create duplicate shadow slot mappers, prompt parsers, or style resolvers. Reuse and extend these canonical functions directly:

### 3.1 `platodoom/channels.py`

| Function / Constant | Line | Signature & Contract |
|---|---:|---|
| Constants | `97-113` | `CANONICAL_CLIP_NUM_FRAMES=(124,243,362)`, `MAX_CHAIN_RUN_FRAMES=1440`, `CONTINUATION_OVERLAP_FRAMES=22`, `CHAIN_CONTINUATION_PRESETS={124:{22,119,141}, 243:{22,238,260}, 362:{22,340,362}}`, `SHOT_END_MIN_REMAINING_SEC=0.5`, `CLIP_FPS=24`. |
| `resolve_clip_continuation` | `816` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation=None) -> Optional[Dict[str, int]]` returning `{overlap_frames, extension_frames, window_frames}` or `None`. |
| `effective_clip_visible_frames` / `effective_clip_visible_duration_sec` | `892` / `910` | Returns visible frames (`119/238/340` chained, `num_frames` unchained) and duration (`4.96/9.92/14.17s` chained, `5.0/10.12/15.08s` unchained). **Note:** For sampled window duration on chained clips, use `window_frames / float(CLIP_FPS)` (`5.88s` / `10.83s` / `15.08s`), NOT `effective_clip_visible_duration_sec`! |
| `compute_visual_slot_layout` | `1106` | `(references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]` returning `{entries, pic_count, subject_count, pic_to_subject, subject_to_pic, keyframe_pic_slots, keyframe_slots_set, style_subject_slots, style_pic_slots}`. Single source of truth for `<Picture 1..K>` vs independent `<Subject 1..S>`. |
| `validate_detailed_description_shot_timecodes` | `1189` | `(detailed_description: str, *, visible_duration_sec: Optional[float] = None, clip_index: Optional[int] = None) -> List[Dict[str, Any]]`. **Extend** with `chain_from_previous`, `overlap_frames` / `window_duration_sec` (or `continuation`). |
| `partition_episode_render_segments` | `1307` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]`. Partitions `single` vs `chain` segments (`[C_start..C_end]`) and enforces `<= 1,440f` chain cap. Ideal reference for chain-segment seed inheritance! |
| `_parse_retention_analysis_line` | `2862` | `(line: str) -> Dict[str, Any]` returning `{has_colon, head_part, tail_part, scope_str, raw_marker, after_marker, has_dash_explanation, explanation}`. |
| `format_ref2va_prompt` | `2916` | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", subject_definitions=None, retention_analysis=None, style_opening="", visual_style=None, chain_from_previous=False, visible_duration_sec=None) -> str`. |
| `validate_ref2va_prompt` | `3622` | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only", visual_style=None, strict_style_sections=False, clip_index=None, chain_from_previous=False, visible_duration_sec=None) -> Dict[str, str]`. |
| `validate_episode_manifest` | `6000` | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]`. |

### 3.2 `platodoom/episode_compiler.py`

| Function | Line | Signature & Contract |
|---|---:|---|
| `_format_ref_slot_for_llm` | `1215` | `(slot: int, r: Mapping[str, Any], *, visual_style=None, subject_slot=None) -> str`. |
| `_format_previous_clip_continuity_block` | `1357` | `(previous_clip: Optional[Mapping[str, Any]], *, prev_clip_index: int) -> str`. |
| `_adapt_scenario_for_attached_refs` | `1472` | `(scenario_text: str, clip_refs: Sequence[Mapping[str, Any]], clip_voices=()) -> str`. |
| `_build_episode_compiler_prompt` | `1561` | Multi-clip episode prompt builder. |
| `_build_reroll_compiler_prompt` | `1756` | Single-clip reroll prompt builder. |
| `_remap_episode_slots_to_clip_slots` | `2179` | `(text: str, *, clip_refs, subjects, items, sets, styles=(), target_tag=None) -> str`. |
| `_build_clip_ref2va_prompt` | `2380` | `(rc, *, refs, voice_refs=(), subjects, items, sets, styles=(), render_profile, dialogue_mode, music_mode, visual_style=None, prune_unused_voices=True, verbatim=False, chain_from_previous=False, visible_duration_sec=None) -> Tuple[str, str, str, int, List[Dict[str, Any]]]`. |
| `_validate_and_hydrate_compiled_clips` | `2615` | Hydrates & validates multi-clip episode compile & verbatim compile results. |
| `compile_verbatim_episode` | `2932` | Zero-LLM verbatim episode builder. |
| `compile_episode_prompts` | `3237` | Multi-clip LLM/Verbatim episode compiler. |
| `reroll_single_clip` | `3508` | Single-clip re-roll preserving sibling clips byte-for-byte. |
| `reindex_custom_clips` | `3959` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]`. Renumbers `clip_index` & enforces chain caps on reorder/delete. |
| `_normalize_single_clip_visual_references` | `4002` | Binds `1..9` refs in exact operator order to `picture_slot = 1..K`. |
| `compile_single_custom_clip` | `4143` | Independent single-clip compiler used by `{Custom Clip Builder}` AND `{Public TikTok-Style Website}` `+ Create`. |

### 3.3 `platodoom/visual_styles.py`

| Function | Line | Signature & Contract |
|---|---:|---|
| `_clean_whitespace` / `_make_style_spec` | `257` / `277` | Canonical whitespace/prompt normalization and signature calculation (`_compute_style_signature`). |
| `normalize_visual_style_input` | `317` | `(raw_style: Any) -> Optional[Dict[str, Any]]`. |
| `resolve_visual_style` | `442` | `(*, episode_style=None, channel_default_style=None, has_style_reference=None, style_ref_slots=()) -> Dict[str, Any]`. |
| `normalize_reference_provenance` | `718` | `(raw_provenance=None, *, already_stylized=None, style_label=None) -> Tuple[str, str]`. |
| `resolve_effective_visual_retention` | `872` | `(ref: Mapping[str, Any], visual_style=None) -> Dict[str, Any]` returning `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, already_in_target_style, high_conflict_advisory, advisory_message}`. |
| `resolve_effective_clip_provenance` | `1037` | `(ref: Mapping[str, Any], visual_style=None) -> Dict[str, Any]` returning `{provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`. |

### 3.4 `platodoom/films.py` (Embedded JS Mirrors & HTTP Handlers)

| Symbol | Line | Purpose |
|---|---:|---|
| `cleanStyleWsJS` / `getActiveEpisodeVisualStyleJS` / `getEpisodeVisualStyleInputJS` | `8952` / `9092` / `8977` | Client-side visual style prompt & signature mirror. |
| `resolveEffectiveClipProvenanceJS` / `resolveEffectiveVisualRetentionJS` / `collectPhysicsAdvisoriesJS` | `9158` / `9226` / `9469` | Client-side provenance, retention & physics advisory mirror. |
| `kcResolveContinuation` / `kcVisibleDurationForClip` / `kcComputeVisualSlotLayout` | `9545` / `9564` / `9584` | Client-side continuation & independent slot layout mirror. |
| `renderCustomClipComposer` / `compileAndAddCustomClip` | `10270` / `10808` | Custom Clip Builder UI + submit handler. |
| `reindexKcDraftClips` / `moveKcDraftClip` / `syncKcDraftAssetsAndMusic` / `removeKcDraftClip` | `10685` / `10721` / `10734` / `10793` | Draft clip reorder/delete/chain-cap/asset-aggregation handlers. |
| `checkRef2vaTechnicalGuards` / `updateClipGuardChips` / `recompactClipReferencesAndPrompt` | `13224` / `13428` / `13534` | Live client-side draft guard chips & slot re-compactor. |
| `renderKcDraft` / `rerollKcClip` | `13771` / `15185` | Draft Card renderer (seed input, chain toggle, reroll button) & reroll API call. |
| HTTP `POST /clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish` | `21322`, `21650`, `21742`, `21809` | Local Studio HTTP endpoints. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 Reference Slot Integrity & Clean Episode Assets (`ERR-02` — §2.3 #1, #2, #3; `EC-01`, `EC-02`, `EC-03`)

1. **`platodoom/episode_compiler.py` — `_remap_episode_slots_to_clip_slots` (L2179–L2265) & `_build_clip_ref2va_prompt` (L2380–L2612):**
   - **Root Cause:** `_build_clip_ref2va_prompt` unconditionally runs `_remap_episode_slots_to_clip_slots` in Case 2 on **already clip-local** prompts. When `layout["keyframe_slots_set"]` is empty (0 pinned keyframes), `_remap_episode_slots_to_clip_slots` builds a synthetic `episode_slots` dict in forced category order (`person -> item -> set -> style`), inverting slots for any non-canonical attachment order (e.g., `[person, person, set, person]` swaps `3 <-> 4`).
   - **Required Edit:**
     - Add an explicit clip-local mode (e.g., `clip_local_slots: bool = True` or `remap_episode_slots: bool = False`) on `_build_clip_ref2va_prompt` and `_remap_episode_slots_to_clip_slots`.
     - In clip-local mode (ALWAYS used by `compile_single_custom_clip` L4371/L4579, `reroll_single_clip` L3682/L3866, `compile_verbatim_episode` when prompts already use clip-local slots, and `compile_episode_prompts` when `clip_refs_plan` was passed to the LLM and `not has_explicit_override`): **NEVER** build a category-sorted `episode_slots` map regardless of keyframe count! Only perform the safe layout-aware token normalization already written in L2198–L2218 (mapping non-keyframe `<Picture k>` -> `<Subject pic_to_subject[k]>` when `target_tag == "Subject"`, keeping pinned `<Picture k>` untouched, keeping `<Subject 1..S>` untouched).
     - In legacy episode-subset compaction mode (ONLY when an episode prompt was authored against an episode-level slot list without `clip_refs_plan` and later narrowed to a clip subset): filter `items` (and `styles`/`sets` if tagged with `"selected"`) to **ONLY** the exact items presented to the prompt author (`selected is True` or explicitly presented), NEVER counting unselected GCS catalog items (`selected=False`).
   - **Every Caller to Update/Verify:**
     - `compile_single_custom_clip` (`episode_compiler.py:4371` verbatim, `4579` LLM) -> clip-local (`remap_episode_slots=False`).
     - `reroll_single_clip` (`episode_compiler.py:3682` verbatim, `3866` LLM) -> clip-local (`remap_episode_slots=False`), NEVER pass cross-clip `episode.assets` or unselected GCS items into slot remapping! Also at L3839–L3855: keep `copy.deepcopy(existing_clip["references"])` for custom/clip-local rerolls so an LLM returning `subject_labels`/`item_ids`/`set_ids` cannot scramble Clip 2 against cross-clip `episode.assets` (only allow legacy subset override if `existing_clip["references"]` was empty, or match strictly within `existing_clip["references"]`). Note `tests/test_fs030_visual_retention_controls.py:362-366` tests reroll when LLM returns `subject_labels`/`item_ids`/`set_ids` matching the clip's refs — verify it keeps the clip's exact refs and preserves `retention_mode`!
     - `_validate_and_hydrate_compiled_clips` (`episode_compiler.py:2784`) -> clip-local whenever `planned_refs` was used (`not has_explicit_override`) OR verbatim generated from `bound_items`; otherwise pass ONLY selected items (`[it for it in items if it.get("selected", True)]`).
     - `compile_episode_prompts` (`episode_compiler.py:3466`) -> do **not** strip `"selected"` before passing `items` to `_validate_and_hydrate_compiled_clips` (or filter to selected items before `_remap_episode_slots_to_clip_slots`, stripping `"selected"` only when serializing `manifest["assets"]["items"]`).
     - `compile_verbatim_episode` (`episode_compiler.py:3124`) -> pass clip-local flag or only selected/bound items into `_validate_and_hydrate_compiled_clips`.
     - `platodoom/films.py:21673-21686` (`POST /compile`) & `21772-21783` (`POST /reroll-clip`) -> stop injecting unselected GCS `items` into `reroll-clip` (or ensure compiler ignores `selected=False` items in slot tables).

2. **`platodoom/episode_compiler.py` — `_adapt_scenario_for_attached_refs` (L1472–L1527):**
   - **Root Cause:** Replaces `<Subject N>` / `Subject N` against `person_slots` only (`1 <= num <= len(person_slots)`), destroying `<Subject 4>` -> `"the other person"` and turning `<Subject 3>` (set) -> `<Subject 4>` (dealer) whenever a non-person ref occupies an earlier slot!
   - **Required Edit:**
     - Compute `layout = compute_visual_slot_layout(clip_refs)`.
     - Distinguish (or preserve cleanly): when called from `_build_reroll_compiler_prompt` (`episode_compiler.py:1896`) on an operator `situation` (and whenever `1 <= num <= layout["subject_count"]` in clip-local mode), preserve every `<Subject N>` / `Subject N` with `1 <= N <= layout["subject_count"]` intact as `<Subject N>`! Only map out-of-range `N > layout["subject_count"]` (or Seed Bank Montage bare `Subject 2` when `episode_mode != "custom_clip_builder"` and `len(person_slots) < 2`) to `"the other person"`.
     - For `@mention` replacement (L1501–L1514): map normal refs to `<Subject entry["subject_slot"]>` and pinned keyframes to `<Picture entry["picture_slot"]>` using `layout["entries"]` (instead of raw `picture_slot`).
     - For unmentioned-people suffix (L1518–L1526): use `entry["subject_slot"]` (not `picture_slot`) for person entries where `entry["subject_slot"] is not None`.
   - **Callers:** `_build_episode_compiler_prompt` (L1671), `_build_reroll_compiler_prompt` (L1896).

3. **Clean Episode-Level `assets` Aggregation (`platodoom/films.py:10734-10791`, `platodoom/gemini_compiler.py:824-828`, `platodoom/channels.py:6562-6569`):**
   - **Root Cause:** `syncKcDraftAssetsAndMusic()` pushes raw clip ref objects directly into `kcState.draft.assets.{subjects,items,sets,styles}`, preserving clip-local `picture_slot`/`frame_role`/`keyframe_time_sec` and duplicating `set_id: "set_1"` / `item_id: "item_1"` / `style_id: "style_1"` across distinct clips. `gemini_compiler.py:824-828` also deep-copies `bound_refs` with clip-local keys into `raw_manifest["assets"]`. `validate_episode_manifest()` (L6562-L6569) passes `raw_assets` straight through without stripping clip-local keys or deduplicating IDs.
   - **Required Edit:**
     - In `syncKcDraftAssetsAndMusic()` (`films.py:10753-10790`): shallow/deep-clone each deduplicated asset, delete `picture_slot`, `frame_role`, `keyframe_time_sec` (and `_middleTimeTouched`), and assign globally unique sequential episode IDs: `set_1..set_M` (`sets`), `item_1..item_P` (`items`), `style_1..style_Q` (`styles`).
     - In `validate_episode_manifest()` (`channels.py:6562-6585`) AND `compile_website_custom_scene_submission()` (`gemini_compiler.py:824-828`): strip clip-local keys (`picture_slot`, `frame_role`, `keyframe_time_sec`) from `assets.{subjects,items,sets,styles}` and ensure unique sequential `set_1..set_M` / `item_1..item_P` / `style_1..style_Q` IDs when duplicates exist across distinct objects.
   - **Downstream Consumers Verified:** `reroll_single_clip`, `ChannelGCSStore.validate_episode_assets_on_gcs`, `ChannelGCSStore.publish_episode_manifest`, and Colab notebooks read per-clip `clip["references"]` for `picture_slot`/`frame_role`/`keyframe_time_sec`, NOT top-level `assets`.

4. **`platodoom/gemini_compiler.py` — `select_website_auto_seed_and_costar` Ordering (L655–L755):**
   - **Subtle Ordering Bug Found:** `compile_website_custom_scene_submission` computes `style_slots` (L656–L677) and `eff_visual_style` (L692–L697) *before* calling `select_website_auto_seed_and_costar()` (L748). If a visitor attaches `[person1, style_ref]` with no custom scenario and a 2-subject seed draws a co-star, `updated_refs.insert(first_person_idx + 1, costar_ref)` (L526) shifts `style_ref` from slot `2` to slot `3`, leaving `eff_visual_style["prompt"]` citing `<Subject 2>` instead of `<Subject 3>`.
   - **Required Edit:** Recompute `style_slots` (using `compute_visual_slot_layout(visual_refs)["style_subject_slots"]`) and refresh `eff_visual_style` when `eff_visual_style.get("triggered_by_style_ref")` after `select_website_auto_seed_and_costar()` mutates `visual_refs` (and run `validate_clip_frame_roles` after co-star insertion as well).

---

### 4.2 Fail-Fast Semantic & Cross-Section Validator Guards (`ERR-02` — §2.3 #4; `EC-04`)

1. **`platodoom/channels.py` — `format_ref2va_prompt` (L2916–L3619):**
   - **Stop Silently Overwriting Contradictory `retention_analysis` Markers (L3366–L3385 keyframes, L3516–L3535 normal refs, L3557–L3575 audio):**
     - Currently, if `parsed_ret["raw_marker"] != locked_marker`, `format_ref2va_prompt` silently discards the LLM's contradictory marker & prose and stamps `locked_marker` + `default_expl`.
     - **Required Edit:** When `retention_analysis` is explicitly supplied by a caller/compiler and a slot's parsed line carries an explicit leading `raw_marker` that contradicts `locked_marker` (for normal refs, pinned keyframes, OR `<Audio j>` where expected is `"reference"`): **DO NOT silently overwrite it**. Raise `FilmsValidationError("SLOT_SEMANTIC_MISMATCH", ..., status_code=400)` (or `"INVALID_REF2VA_SCHEMA"` — verify error code contract: FS-038 §2.3 #4 specifies `INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) OR preserve the contradictory marker verbatim so `validate_ref2va_prompt` fails fast loudly (note: if preserving verbatim, `validate_ref2va_prompt` MUST also reject any mismatch against `ret_info["locked_marker"]`, not just when `is_manual_override == True`!). Failing fast directly on contradictory explicit markers while still allowing default generation when `retention_analysis is None` (Verbatim mode / omitted section) satisfies both §2.3 #4 and Verbatim fast path cleanly.
   - **Stop Silently Auto-Appending Boilerplate into `summary:` on LLM Runs (L3155–L3182):**
     - Currently auto-appends `" Set inside <Subject 3>."` / `" With <Subject 4> in frame."` unconditionally.
     - **Required Edit:** Add an explicit boolean flag (e.g. `auto_anchor_missing_subjects: bool = True` defaulting for backward-compatible Verbatim / direct calls, set to **`False`** by `_build_clip_ref2va_prompt` whenever `verbatim=False`!). When `False`, omit L3155–L3182 auto-appending so any `<Subject s>` dropped by an LLM fails fast inside `validate_ref2va_prompt` with `GHOST_REFERENCE_IMAGE`! Keep Verbatim (`verbatim=True`) auto-anchoring intact.
   - **Stop Silently Replacing Invalid `"location environment"` Subject Definitions (L3392):**
     - Currently: `if cand_def and not (kind in ("weapon", "prop", "vehicle", "style") and "location environment" in cand_def.lower()):` silently falls back to generating default prose when violated, AND omits `"person"`.
     - **Required Edit:** Include `"person"`, and when `cand_def` IS provided by the LLM and violates kind semantics (`"location environment"` for `person`/`weapon`/`prop`/`vehicle`/`style`), preserve `cand_def` (or raise fail-fast) so `validate_ref2va_prompt` catches and rejects it instead of silently laundering it!

2. **`platodoom/channels.py` — `validate_ref2va_prompt` (L3622–L4096):**
   - **Complete Kind-vs-Definition Guard (L3846–L3854):**
     - Change `if kind in ("weapon", "prop", "vehicle", "style"):` -> `if kind in ("person", "weapon", "prop", "vehicle", "style"):` so defining a `person` reference as `"location environment"` fails fast with `INVALID_REF2VA_SCHEMA` (`400`).
   - **Non-Person Dialogue Speaker Guard (`INVALID_SPEAKER_SLOT_KIND`, new check in §2.3 #4 / EC-04):**
     - When `eff_dm == "dialogue_allowed"` (or unconditionally whenever `<d>` appears in `detailed_description`), inspect speaker bindings in `sections["detailed_description"]`: any `<Subject s>` paired with a speaker ID `(Sx)` (e.g. `<Subject 3> (S1)` or compound `<Subject 3> (S1,S2)`) associated with spoken dialogue `<d>...</d>` where `layout` maps `s` to `kind in ("set", "style")` MUST fail fast with `FilmsValidationError("INVALID_SPEAKER_SLOT_KIND", ..., status_code=400)`.
     - Also check `subject_definitions` for `<Audio j>` bound to `<Subject s> (Sx)` where `s` has `kind in ("set", "style")` (and note `normalize_voice_references` already prevents targeting non-person slots).
   - **Locked Retention Marker Consistency:**
     - Check L3876–L3911: when `strict_style_sections` or locked-marker enforcement is active, ensure a contradictory marker on an auto-resolved slot (e.g., `partially_preserved` on a photorealistic `person` slot whose locked auto marker is `fully_preserved`, or `fully_preserved` on a `set` slot whose locked auto marker is `partially_preserved`) is also caught if passed straight into `validate_ref2va_prompt` (verify existing manual-edit/legacy tests in `test_fs028` / `test_fs030` / `test_fs036` don't violate auto markers — see §4.7!).

---

### 4.3 Chained-Clip Continuity: Camera Inheritance, Sampled-Window Timecodes & Shared Chain Seed (`ERR-03` — §2.2; `EC-05`, `EC-06`, `EC-07`)

1. **Deterministic Camera Framing Inheritance (`episode_compiler.py:4322-4332` & `3726-3732`):**
   - **`compile_single_custom_clip` (L4322–L4332):**
     - When `is_chained == True` and operator left `camera_style_id` unset or `"auto"`: look up `previous_clip.get("camera_style_id")` (in `cam_bank`, or reconstruct `{id, label, text}` from `previous_clip.get("camera_style_id")`, `camera_style_label`, `camera_motion`). Inherit it verbatim — **NEVER** call `draw_distinct_camera_styles(cam_bank, 1)` when `previous_clip` has a camera style!
     - Track `camera_explicitly_changed: bool` (True iff operator explicitly chose a `camera_style_id` different from `previous_clip`'s `camera_style_id`) and pass it to the continuity prompt block so `[Shot 1]` still opens from `Clip i-1`'s vantage during `00:00.000–00:00.917` before transitioning smoothly after the overlap.
   - **`reroll_single_clip` (L3726–L3732 & L3893–L3917):**
     - When `target_chained == True` (`target_idx >= 2`): inspect `prev_sibling = updated_draft["clips"][target_idx - 2]` and check optional `request.get("camera_style_id")`. When no explicit different camera override is requested, inherit `prev_sibling`'s `camera_style_id` / `camera_style_label` (do NOT call `draw_distinct_camera_styles(..., avoid_style_ids=[prev_cam_id])`!).
     - Persist `camera_style_id` and `camera_style_label` onto `new_clip` (L3893–L3917 currently drops them on LLM reroll!).

2. **Exact Sampled-Window Time Axis (`+0.917s` / `22f` Overlap Offset) for Prompts & Validation:**
   - **Exact Chained Arithmetic Reference (`CLIP_FPS = 24`, `CONTINUATION_OVERLAP_FRAMES = 22`):**
     - `overlap_sec = 22 / 24.0 = 0.9166667s` (`00:00.917`)
     - Lower cut floor: `overlap_sec + 0.50 = 1.4166667s` -> spec rounded window floor is **`1.42s`** (`00:01.420`). Note: `1.42 >= 1.4166667` passes both exact and `round(..., 2)`! Watch `1.419s` (`< 1.42s` vs `> 1.4167s`): use `round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 2)` (`1.42s`) OR exact formula — check `EC-06` explicitly: *"valid chained `10s` cut range is strictly `[00:01.420, 00:10.330]`"*, and §2.2 #2 table:
       - Chained `5s` (`window = 141f`, `141/24 = 5.875s`, `round(5.875, 2) = 5.88s`): **`[1.42s, 5.38s]`** (NOTE: `5.875 - 0.50 = 5.375s`, so `5.38s` is `0.005s` above unrounded `5.375`! Compute `window_dur = clip_duration_for_frames(window_frames)` -> `5.88s`, `10.83s`, `15.08s`, giving `window_dur - 0.50 = 5.38s`, `10.33s`, `14.58s` — matching §2.2 #2 and EC-06 to the exact millisecond!).
       - Chained `10s` (`window = 260f`, `clip_duration_for_frames(260) = 10.83s`): **`[1.42s, 10.33s]`**
       - Chained `15s` (`window = 362f`, `clip_duration_for_frames(362) = 15.08s`): **`[1.42s, 14.58s]`**
     - Unchained clips (`chain_from_previous == False`): **`[0.50s, visible_duration_sec - 0.50s]`** (`[0.50s, 4.50s]` / `[0.50s, 9.62s]` / `[0.50s, 14.58s]`).
   - **Edits Across All 4 Call Sites:**
     - `platodoom/channels.py` — `validate_detailed_description_shot_timecodes` (L1189–L1304): add `chain_from_previous: bool = False`, `overlap_frames: int = CONTINUATION_OVERLAP_FRAMES`, `window_duration_sec: Optional[float] = None`. Enforce `min_cut_sec <= t_sec <= max_cut_sec` (`min_cut_sec = round(overlap_frames / float(CLIP_FPS) + SHOT_END_MIN_REMAINING_SEC, 2)` when chained, else `SHOT_END_MIN_REMAINING_SEC = 0.50`; `max_cut_sec = round((window_duration_sec or visible_duration_sec) - SHOT_END_MIN_REMAINING_SEC, 2)`). Fail fast with `INVALID_SHOT_TIMECODE` (`400`) on any cut `< min_cut_sec` or `> max_cut_sec`.
     - `platodoom/channels.py` — `validate_ref2va_prompt` (L3622, L3937): accept `window_duration_sec: Optional[float] = None` (or `continuation: Optional[Mapping[str, Any]] = None`) and forward `chain_from_previous`, `overlap_frames`, and `window_duration_sec` to `validate_detailed_description_shot_timecodes`.
     - `platodoom/channels.py` — `validate_episode_manifest` (L6478): compute `c_window_dur = clip_duration_for_frames(c_continuation["window_frames"]) if (chain_from_prev and c_continuation) else expected_c_dur` and pass `window_duration_sec=c_window_dur` into `validate_ref2va_prompt`.
     - `platodoom/episode_compiler.py` — `_build_clip_ref2va_prompt` (L2380, L2476, L2594), `compile_single_custom_clip` (L4371, L4487–L4520, L4579), `reroll_single_clip` (L3682, L3866), `_build_reroll_compiler_prompt` (L1916): compute `window_dur` for chained clips, pass `window_duration_sec=window_dur` to `_build_clip_ref2va_prompt` -> `validate_ref2va_prompt`, and instruct the LLM explicitly about the `00:00.000–00:00.917` hidden overlap window, full `window_duration_sec` timeline, and valid `[Shot N]` cut window `[1.42s, window_dur - 0.50s]`.
     - `platodoom/episode_compiler.py` — `_format_previous_clip_continuity_block` (L1357–L1404): include `Clip i-1`'s `camera_style_label` / `camera_motion`, attached set/keyframe descriptions, the `00:00.000–00:00.917` (`22f`) hidden overlap rule, the **different-set/location anti-teleport rule** (compare Clip `i`'s attached `set` refs against Clip `i-1`'s `set` / `end_frame` / `start_frame` refs), and the **explicitly changed camera transition rule**.
     - `platodoom/films.py` — JS `checkRef2vaTechnicalGuards(clip)` (L13315–L13347): mirror exact unchained `[0.50s, visDur - 0.50s]` and chained `[1.42s, winDur - 0.50s]` bounds so Studio UI guard chips agree 100% with Python validation!

3. **Shared Seed Inheritance Across Chained Runs (`§2.2 #3`, `EC-05`, `EC-07`):**
   - `compile_single_custom_clip` (`episode_compiler.py:4312-4317`): when `is_chained == True` and explicit `seed is None` and `isinstance(previous_clip, Mapping)` with positive `previous_clip.get("seed")`, inherit `int(previous_clip["seed"])`.
   - `reroll_single_clip` (`episode_compiler.py:3655-3657`, `3889-3891`, `3920`):
     - When `target_chained == True`: inherit `updated_draft["clips"][target_idx - 2]["seed"]` (traced back to chain root `C_start`).
     - When an unchained chain root (`target_idx`) is rerolled with a new `seed`, propagate `new_clip["seed"]` to any contiguous immediately following clips that have `chain_from_previous == True` so the chain segment stays unified!
   - `reindex_custom_clips` (`episode_compiler.py:3959-4000`) & JS `reindexKcDraftClips` (`films.py:10685-10719`):
     - Track `cur_chain_root_seed`: whenever a clip starts an unchained segment (`idx == 0` or `chain_from_previous == False`), set `cur_chain_root_seed = clip["seed"]`; whenever a clip remains chained (`chain_from_previous == True`), set `clip["seed"] = cur_chain_root_seed`!
     - This automatically handles `EC-07` (moving Clip 2 to #1 or deleting Clip 1 makes Clip 2 the new root and keeps Clip 3 synced to Clip 2's seed; toggling `Chain ON` on Clip 2 syncs Clip 2 to Clip 1's seed!).
   - Draft Card `seedInput` handler (`films.py:13977-13980`): when operator edits a chain root's seed manually, call `reindexKcDraftClips()` + `renderKcDraft()` (or sync chained followers) so the run stays unified.
   - `validate_episode_manifest` (`channels.py:6535-6560`): enforce/normalize `clip_out["seed"] = cur_chain_root_seed` across each chained segment so every published `episode.json` guarantees unified chain seeds!

---

### 4.4 Honest Underlying-Provenance Physics Advisories (`ERR-04` — §2.4 #1; `EC-10`)

1. **`platodoom/visual_styles.py` — `resolve_effective_clip_provenance` (L1037–L1116) & `resolve_effective_visual_retention` (L872–L922):**
   - **Root Cause:** `resolve_effective_clip_provenance` overwrites `provenance` to `"stylized"` when `provenance_override="stylized"` (`Keep as-is`) is toggled, discarding `stored_prov`. Then `resolve_effective_visual_retention` checks `if is_manual and locked_marker == "fully_preserved"` AND `prov_info.get("provenance") != "stylized"` — silently suppressing `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` whenever `"Keep as-is"` is toggled on a raw studio/ortho photograph!
   - **Required Edit:**
     - Return `"stored_provenance": stored_prov` (and `"underlying_provenance": stored_prov`) in `resolve_effective_clip_provenance()`.
     - In `resolve_effective_visual_retention()`: evaluate underlying raw status (`underlying_is_raw = (prov_info.get("stored_provenance") != "stylized")`, i.e., `stored_prov == "raw_photo"`). Whenever `is_stylized and not is_pinned_keyframe and kind != "style"` and `underlying_is_raw` AND (`locked_marker == "fully_preserved"` OR `prov_info.get("provenance_override") == "stylized"`):
       - Emit `high_conflict_advisory = "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"`
       - Set `advisory_message` clearly stating that forcing full pixel/lighting preservation (or `Keep as-is`) on a raw photograph — especially studio/ortho portraits on white backdrops — can pull live-action lighting and white studio backgrounds into the stylized render.
     - Keep `STYLE_REF_FULLY_PRESERVED` check for `kind == "style"` with `locked_marker == "fully_preserved"` intact.
2. **`platodoom/films.py` — JS Mirror (`resolveEffectiveClipProvenanceJS` L9158–L9183, `resolveEffectiveVisualRetentionJS` L9226–L9261, `collectPhysicsAdvisoriesJS` L9469–L9481, `renderKcSets` L11537–L11689):**
   - Return `raw_provenance: rawProv` and `provenance_override: override` from `resolveEffectiveClipProvenanceJS`.
   - In `resolveEffectiveVisualRetentionJS`: emit the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory (include `advisory_code: "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` / non-empty `physics_advisory`) whenever `isStylized && !isPinnedKf && kind !== "style" && prov.raw_provenance !== "stylized" && (lockedMarker === "fully_preserved" || prov.provenance_override === "stylized" || prov.provenance_override === "keep_as_is")`.
   - Also check `renderKcSets()` (L11680): wire a `kcSetsRetentionAdvisory` strip mirroring `renderKcCast()` (L11351) and `renderKcAssets()` (L11515) so raw-photo Sets overridden to `Keep as-is` or `Full` also show the advisory strip!

---

### 4.5 Start-Frame Scale & Identity Continuity Authoring (`ERR-04` — §2.4 #2)

- **Files & Locations:**
  - `platodoom/episode_compiler.py` — `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L124–L200), `compile_single_custom_clip` (`user_prompt` L4480–L4530), `_build_reroll_compiler_prompt` (L1900–L1930).
- **Required Edit:**
  - Whenever a clip attaches a pinned `start_frame` (`<Picture k>`) alongside character (`person`) `reference` images (`<Subject 1..S>`) — especially when `eff_dialogue == "dialogue_allowed"` — inject an explicit **START-FRAME SCALE & IDENTITY CONTINUITY** instruction block requiring:
    1. `[Shot 1]` opens strictly inside `<Picture k>`'s exact environment, lighting, and palette (zero cutaways to plain white or gridded photo-studio backdrops),
    2. Bind `<Subject 1..S>` directly onto the characters appearing/entering inside `<Picture k>`'s space (bringing distant figures closer via continuous movement or camera push-in before or during spoken exchanges rather than solving scale mismatch with an unrequested cutaway),
    3. Never inject unrequested `"studio-like space"` or photo-studio acoustics phrasing into `overall_soundscape` when ortho character portraits are attached.

---

### 4.6 Stray Citation-Tag Sanitization in Visual Style Prompts (`ERR-07` — §2.4 #4; `EC-12`)

- **`platodoom/visual_styles.py` (L257–L492):**
  - Add a pure helper (e.g. `_sanitize_style_prompt(text: Any) -> str`) that deterministically strips pasted citation markup such as `[cite: 11]`, `[cite: 1, 2]`, `[cite: 3-5]` (case-insensitive, flexible whitespace), cleans space before punctuation (e.g. `framing[cite: 11].` -> `framing.`, `framing [cite: 11] .` -> `framing.`), and collapses whitespace.
  - Apply it inside `normalize_visual_style_input()` and `_make_style_spec()` BEFORE computing `_short_custom_label()` and `_compute_style_signature()`.
  - Because `get_channel_preferences`, `save_channel_preferences`, `resolve_visual_style`, `validate_episode_manifest`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `web_api.py`, and `gemini_compiler.py` ALL route through `normalize_visual_style_input()` / `resolve_visual_style()`, this sanitizes every backend surface from one single source of truth!
- **`platodoom/films.py` — JS Mirror (`cleanStyleWsJS` L8952 / `getActiveEpisodeVisualStyleJS` L9092 / `getEpisodeVisualStyleInputJS` L8977):**
  - Apply the identical `[cite: ...]` stripping regex in JS before computing `computeStyleSignatureJS()` so client-side `style_signature` matches backend `style_signature` with zero false `"STALE STYLE · Re-Roll"` warnings!

---

### 4.7 Existing Test Suite Impact Matrix (Critical for Downstream Planning)

| Test File & Location | Current Assertion | Impact of FS-038 Part 1 |
|---|---|---|
| `tests/test_fs030_visual_retention_controls.py:222-270` (`test_03_format_stamps_locked_marker_and_leading_token_validator`) | Feeds intentionally wrong/drifting markers (`fully_preserved`, `fully_copy`, `partially_preserved`, `weak_reference`) into `format_ref2va_prompt()` and asserts silent overwrite. | **Directly superseded by FS-038 §2.3 #4** ("Stop Silently Masking Retention Mismatches"). Update to assert fail-fast rejection on contradictory explicit markers while verifying default auto-generation when `retention_analysis=None` (Verbatim mode). |
| `tests/test_fs030_visual_retention_controls.py:317-500` (`test_04_compiler_custom_episode_reroll_verbatim_and_backends`) | Mock `_drifting_llm` deliberately emits `WRONG MARKER` / `fully_copy` and asserts compilers silently overwrite them. | **Directly superseded by FS-038 §2.3 #4.** Update `_drifting_llm` in happy-path tests to emit matching locked markers, and assert that a drifting/contradictory LLM response now **fails fast** instead of silently passing! |
| `tests/test_fs030_visual_retention_controls.py:201-215` | Checks `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` with `retention_mode="fully_preserved"`. | Still passes; expand with `provenance_override="stylized"` (`Keep as-is`) both alone and paired with `fully_preserved` (`EC-10`). |
| `tests/test_fs036_long_clips_keyframes_chaining.py:465-483` (`test_shot_timecode_validation_matrix`) | Tests `validate_detailed_description_shot_timecodes` with unchained `visible_duration_sec=15.08` (`00:05.000`, `00:10.500`). | Still passes; expand with unchained `< 0.50s` rejection and chained `[1.42s, 5.38s/10.33s/14.58s]` matrix (`EC-06`). |
| `tests/test_fs036_long_clips_keyframes_chaining.py:570-635` | Tests chained `compile_single_custom_clip` & `reroll_single_clip` with `00:05.000` and `00:10.000` on 15s (`362f`), `ep_doc` clip 1 `seed=11`. | Check `reroll_single_clip`: Clip 2 is chained to Clip 1 (`seed=11`), so `rr["clip"]["seed"]` will now inherit `11` (`§2.2 #3`), and `prev_clip` camera will inherit cleanly (`§2.2 #1`). Verify no assertion expects `rr["clip"]["seed"] != 11` on a chained clip. |
| `tests/test_fs028_visual_styles_and_zero_lora.py:405-550` | Calls `format_ref2va_prompt` with matching markers (`partially_preserved`, `attribute_transfer`) and `retention_analysis=None` for `pre_prompt`. | Fully compatible! |
| `tests/test_fs031_per_clip_dialogue_controls.py:308-400, 637-670` | Calls `format_ref2va_prompt` with `retention_analysis=None` (default fill) and tests `<d>` dialogue syntax. | Fully compatible! |
| `tests/test_fs035_social_full_parity.py` & `tests/test_web_api.py` & `tests/test_batch_storage_and_compiler.py` | Exercises `submit_custom_scene`, `compile_website_custom_scene_submission`, `select_website_auto_seed_and_costar`. | Compatible; add non-canonical ref order (`[set, person]`, `[style, person]`, `[prop, person]`) and co-star + style-ref ordering assertions (`EC-01`). |

