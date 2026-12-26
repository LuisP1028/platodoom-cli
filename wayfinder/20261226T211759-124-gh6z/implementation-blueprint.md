# Implementation Blueprint (Auto-Bridged Stage 2 for FS-038 Part 2 Run `20261226T211759-124-gh6z`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_038.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T211759-124-gh6z/refined-specification.md`, `wayfinder/20261226T211759-124-gh6z/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T211759-124-gh6z/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Blueprint & Execution DAG — FS-038 Part 2 of 3 (Colab Episode Video Graphs)

**Run ID:** `20261226T211759-124-gh6z`  
**Owner (Stage 2 Sole Planner):** `architecture-planner`  
**Target Stage 3 Implementer (Single-Owner):** `architecture-implementer`  
**Seed Specification:** [functional_specification_038.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T211759-124-gh6z/functional_specification_038.md) (§2.1, §2.2 [Colab seed sharing], §2.4 #3 [1:1 pinned-keyframe pre-crop], EC-08, EC-09, EC-11, §5.1 notebook assertions ONLY)  
**Discovery Baseline:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T211759-124-gh6z/wayfinder/20261226T211759-124-gh6z/codebase-map.md)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T211759-124-gh6z/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`)  
**Prior Merged Baseline:** Commit `ac77b29` (FS-038 Part 1: compiler slot integrity, chained continuity, fail-fast semantic validators, seed/camera inheritance, and `tests/test_fs038_part1_compiler_and_studio.py`).  
**Empirical Local Baseline Verified:** `/opt/homebrew/bin/python3.13 -m unittest` across all 6 existing suites (`test_fs028`, `test_fs035`, `test_fs036`, `test_fs038_part1`, `test_batch_storage_and_compiler`, `test_batch_architecture_and_ui`) — **49 tests in 13.980s — OK**.

---

## 1. Governance, Strict Part 2 Scope Lock & Non-Negotiable Invariants

### 1.1 Exact In-Scope Targets (5 Files Total)

| # | Target File | Role (`LANGUAGE.md`) | Allowed Editable Regions |
|---|---|---|---|
| 1 | `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (`realism_30step`, `base_30step`, `base_20step`) | **Cells 2, 4, and 5 ONLY** (7 cells total; preserve cell indices `0..6`) |
| 2 | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (`turbo_8step` fast draft) | **Cells 2, 4, and Cell 5 lines 1–796 ONLY** (6 cells total; preserve cell indices `0..5`) |
| 3 | `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (warm 3-way `queue/episodes/` + `platodoomsocial/queue/` drainer) | **Cells 2, 4, and Cell 5 lines 1–727 + 909–1300 ONLY** (6 cells total; preserve cell indices `0..5`) |
| 4 | `tests/test_fs036_long_clips_keyframes_chaining.py` | Existing FS-036 regression suite | **5 outdated pre-FS-038 assertions ONLY** (L939, L974, L980, L1057–1062, L1095–1144) |
| 5 | `tests/test_fs038_part2_colab_graphs.py` | New dedicated FS-038 Part 2 verification suite | New file covering §2.1, §2.2 seed sharing, §2.4 #3 pre-crop, EC-08, EC-09, EC-11, and §5.1 across all 3 notebooks |

### 1.2 Strictly Out-of-Scope / Deferred Regions (Byte-for-Byte Untouched)

Stage 3 MUST verify via cell/line diff before committing that ZERO lines changed inside any deferred surface:
- `notebooks/MiniMax_H3_Episode_Engine.ipynb` **Cells 0, 1, 3, and Cell 6** (`stitch_episode_with_music_bed`, `_apply_platodoom_watermark_standalone` — Part 3).
- `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` **Cells 0, 1, 3, and Cell 5 lines 797–1218** (from `# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark` to EOF — Part 3).
- `notebooks/MiniMax_H3_Episode_Batch.ipynb` **Cells 0, 1 (1,755L OCC + watermark), Cell 3, and Cell 5 lines 728–908** (`stitch_episode_with_music_bed` — Part 3).
- `notebooks/MiniMax_H3_Character_Swap.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (Part 3).
- All Python/JS/CLI files under `platodoom/`, `web/`, `bin/`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_batch_storage_and_compiler.py`, `tests/test_batch_architecture_and_ui.py`, and `.sandcastle/`.

### 1.3 Preserved Platform & Packaging Contracts
- Every code cell in all 3 notebooks MUST compile cleanly under `ast.parse(src)` and maintain `"outputs": []` with zero hardcoded secrets (`AIzaSy...`, `hf_...`, `ya29.`, `-----BEGIN PRIVATE KEY-----`).
- Every `@param` stamping hook matched by `platodoom/films_colab.py` (`build_configured_episode_notebook_dict` L999–1130 and `build_configured_batch_notebook_dict` L2850–2960) MUST remain byte-compatible (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`).
- Local test execution MUST use **`/opt/homebrew/bin/python3.13`** (Python `3.13.7` with working `Pillow`, `numpy`, `ffmpeg`/`ffprobe`; default Homebrew `python3` resolves to 3.14 without `PIL` and with broken `pyexpat`).

---

## 2. System Architecture, End-to-End Dataflow & First-Principles Physics Model

### 2.1 End-to-End Runtime Dataflow (Remediated Part 2 Architecture)

```text
{GCS Single Source of Truth} (gs://<bucket>/)
  ├── channels/<cid>/episodes/<eid>/episode.json  (or platodoomsocial/<sid>/episode.json)
  │     ├── video_spec: {width, height, aspect_ratio, fps=24, num_frames, video_crf}
  │     ├── render_profile: {profile_id, use_realism_lora, realism_lora_strength, steps, shift_video, shift_audio}
  │     ├── ref_image_size: "match" | "max"
  │     └── clips[1..24]: {clip_index, num_frames (124|243|362), seed, chain_from_previous, continuation, prompt,
  │                        references[1..9]: {object_path, kind, frame_role, keyframe_time_sec}, voice_references[0..3]}
  └── refs/{people,items,sets,styles,voices,music}/...
        │
        ▼  [Cell 1 — UNTOUCHED] Headless GCS Auth + GPU/Host-RAM Probe
           Sets globals: VRAM_GB (hard-fail < 21.0 GiB), RAM_GB, GCS_CLIENT, PRECISION
        │
        ▼  [Cell 2 — UPDATED] ComfyUI + Continuation Plugin + Pillow + Kernel Probe + Precision Matrix
           1. pip install adds "Pillow" to Engine & Turbo8 (matching Batch) so Cell 5 crop never lacks PIL.
           2. Reads VRAM_GB / vram_gb strictly (NO silent `or 0.0` masking; fail fast if missing/None/bool/non-numeric/<21.0).
           3. resolve_minimax_precision_and_vae(PRECISION, vram_gb, KERNEL_PROBE):
                - Preserves 3-tier quantized weights + VAE selection (L4: w6a8, A100-40: int8_convrot, 80GB: bf16; fp8_scaled fallback).
                - Sets context_windows_for_long = False UNCONDITIONALLY across all valid GPUs (>= 21.0 GiB).
           4. Prints exact banner:
                `[precision-ready] ACTIVE_PRECISION=... | VIDEO_VAE=... | ContextWindows=OFF (native single-pass <= 362f)`
        │
        ▼  [Cell 3 — UNTOUCHED] Download Diffusion + Video/Audio VAE + Qwen3-VL (+ Conditional LoRA) to Local NVMe
        │
        ▼  [Cell 4 — UPDATED] Launch ComfyUI (127.0.0.1:8188) & Verify 21 Required Nodes via /object_info/<node>
           Removes "MiniMaxH3ContextWindows" from REQUIRED_EPISODE_NODES (22 -> 21 nodes).
           Retains MiniMaxH3ReferenceToVideo, MiniMaxH3SigmaShift, MiniMaxH3AddGuide,
           MiniMaxH3GuidedContinuationWindow, MiniMaxH3LatentTailGuide, MiniMaxH3AppendContinuation.
        │
        ▼  [Cell 5 — UPDATED] Fail-Fast Entry -> Partition/Preflight -> 1:1 Keyframe Staging -> Native Single-Pass Graph -> ComfyUI
           1. ENTRY GATE (EC-09):
                ACTIVE_VRAM_GB = require_probed_vram_gb()
                Runs BEFORE discover_episode_on_gcs (Engine/Turbo8) and BEFORE `while True:` / claim_next_fifo_job (Batch),
                so out-of-order execution aborts immediately with an actionable Cell 1 RuntimeError without touching GCS
                or poisoning queued FIFO batch jobs.
           2. SEGMENT PARTITIONING & HOST-RAM PREFLIGHT (PRESERVED):
                partition_episode_render_segments(clips) -> single (clip_XX.mp4) | chain (chain_XX_to_YY.mp4, <= 1,440f)
                check_host_ram_preflight(segments, width, height, ram_gb) -> blocks > 720f 768p chains on < 64 GiB RAM.
           3. PARALLEL GCS ASSET FETCH & 1:1 PINNED-KEYFRAME STAGING (EC-11):
                local_map = GCS_CLIENT.download_many_parallel(vis_gcs_paths + aud_gcs_paths, max_workers=8)
                For each (ref_obj, g_path):
                  stage_reference_image_for_comfy(local_ref, comfy_input / dst_name,
                                                  frame_role=ref_obj.get("frame_role", "reference"),
                                                  target_width=W, target_height=H)
                  - If frame_role in {"start_frame", "middle_frame", "end_frame"}:
                      ImageOps.exif_transpose(im) -> measure src_ar = w/h vs target_ar = W/H.
                      If abs(src_ar - target_ar) / target_ar > 0.01:
                        center-crop to exact W:H aspect ratio (zero stretch/squish/letterbox, no resize),
                        save high-quality staged copy to comfy_input/dst_name (NEVER mutate shared GCS cache src_path!).
                      Else (<= 1% diff): shutil.copy2 verbatim (zero re-encode loss).
                  - If frame_role == "reference" (unpinned): shutil.copy2 verbatim (zero PIL overhead, untouched dims).
                  - Batch preserves `staged_comfy_files.append(dst_fp)` for post-job cleanup.
           4. PREPARED-CLIP SEED NORMALIZATION + GRAPH CONSTRUCTION (§2.1, §2.2 #3, EC-08, EC-09):
                - Prepared clip loop inherits `prepared_clips[0]["seed"]` on chained follow-up clips (`len(prepared_clips) > 0`).
                - Single-clip & segment graph builders emit ZERO `MiniMaxH3ContextWindows` nodes across ALL pass lengths
                  (124f, 141f, 243f, 260f, 362f) and ALL VRAM tiers (24, 40, 80 GiB).
                - `pass_model_ref = base_model_ref` directly for every pass (no `ctx_model_ref`, no node "19").
                - Chained segment graph builders (`len(segment_clips) >= 2`) extract `chain_root_seed = int(segment_clips[0]["seed"])`
                  once before the pass loop and wire `"noise_seed": chain_root_seed` into EVERY pass's `RandomNoise` node.
                - Single LoadImage node feeds BOTH `MiniMaxH3ReferenceToVideo` (`ref_images.ref_image_{idx}`) AND
                  `MiniMaxH3AddGuide` (`image`) -> 1:1 identical framing guaranteed with zero graph node additions!
           5. SUBMIT & CHECKPOINT (PRESERVED):
                submit_comfyui_clip / submit_comfyui_clip_fenced -> ffprobe check -> atomic os.replace -> GCS upload.
```

### 2.2 First-Principles Physical, VRAM & Latency Grounding

1. **Why Removing `MiniMaxH3ContextWindows` Fixes ERR-01 With Zero OOM Risk (`<= 362f`):**
   - `MiniMaxH3ContextWindows` sliced `243f`/`260f`/`362f` passes into overlapping `124f` (`5.17s`) windows, resetting MM-RoPE temporal clocks to `t=0`, repeating prompts/dialogue 3×, and evicting `MiniMaxH3LatentTailGuide` (`0..21f`) from Windows 2–3 while providing **zero** VRAM reservation relief on packed MiniMax-H3 latents.
   - Native single-pass FlashAttention-2 `O(S)` memory profile (`hidden=5376`, 50 blocks, 2-way MLP chunking `> 8192`):
     - **A100-40GB (`35–69.9 GiB`, `pruned_int8_convrot` ~21 GB):** `260f @ 768×1344` (`S ≈ 90.6K`) peaks at `~30.2 GiB`; `362f @ 768×1344` (`S ≈ 121K`) peaks at `~32.5 GiB` — fits resident with `>= 7 GiB` headroom.
     - **L4-24GB (`21–34.9 GiB`, `pruned_w6a8` ~16 GB):** Turbo8 `544×960` `260f` (`3.45 GiB` activations) / `362f` (`4.34 GiB`) fits at `~21.5 GiB`; `768×1344` `243f–362f` uses ComfyUI's native async block prefetch (`0.32 GiB/block` from `53 GiB` host RAM), gated safely by the preserved `< 64 GiB` host-RAM check for `> 720f` `768p` chains.
     - **A100/H100-80GB (`>= 70 GiB`, `pruned_bf16` ~40 GB):** peaks at `~51.5 GiB` full resident.
2. **Why Pre-Staged Aspect-Ratio Center-Crop (Without Resize) Fixes ERR-05 Optimally:**
   - Empirically benchmarked on this host (`/opt/homebrew/bin/python3.13` + Pillow) using realistic `1170×1511` JPEGs (matching `ep_20261226042703`'s `IMG_2606.jpg`), EXIF Orientation `6` JPEGs (`1511×1170` stored landscape), and `RGBA` PNGs:
     - `9:16` Production (`768×1344`): `8.3 ms` -> `863×1511` (relative AR error `0.050%`, `< 1%` target; **18× faster** than `< 150 ms` budget).
     - `16:9` Production (`1344×768`): `6.2 ms` -> `1170×669` (relative AR error `0.064%`).
     - `9:16` Turbo8 (`544×960`): `6.5 ms` -> `856×1511` (relative AR error `0.027%`).
     - EXIF Orientation `6` (`1511×1170` -> transposed `1170×1511` -> `9:16`): `7.5 ms` -> `863×1511` with stale EXIF orientation tag stripped (`exif_orient=None`).
     - `RGBA` PNG staged as `.jpg` (`9:16`): `9.7 ms` -> `863×1511` `RGB` JPEG (`quality=95, subsampling=0`), zero `OSError`.
     - Unpinned `reference`: `0.8 ms` -> verbatim `shutil.copy2` (`1170×1511` untouched), zero Pillow decode cost.
   - Pure center-crop without downscaling avoids double-resampling blur while matching `MiniMaxH3AddGuide`'s internal center-crop geometry to `< 1 px`, and both `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide` already read from the **exact same `LoadImage` node ID** (`str(100 + idx)` / `img_node_ids[int(ref_idx)]`).
3. **Why Batch VRAM Failure MUST Raise `RuntimeError` Before `while True:` (Not `StructuralJobError` Inside the Loop):**
   - Missing or `< 21.0 GiB` VRAM is a **worker-level hardware/execution-order breach**, NOT a bad job manifest. Placing `ACTIVE_VRAM_GB = require_probed_vram_gb()` at Batch Cell 5 entry BEFORE `while True:` (and BEFORE `claim_next_fifo_job`) guarantees a misconfigured worker halts immediately without leasing or falsely marking valid GCS jobs as `FAILED`.

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Cross-Notebook Shared Contract (Cells 2, 4, and 5 Across Engine, Turbo8, and Batch)

Every function below lives inline in its respective notebook cell (notebooks are self-contained Colab artifacts stamped in memory by `platodoom/films_colab.py` — do NOT import from `platodoom/` inside notebook cells).

#### Module A — Cell 2: Dependency Install, Quantization Kernel Probe & Precision Matrix
Applies identically to:
- `notebooks/MiniMax_H3_Episode_Engine.ipynb` Cell 2 (225L)
- `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` Cell 2 (225L)
- `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 2 (225L)

| Symbol / Block | Exact Signature / Location | Responsibility, Data Structures & Failure Contract |
|---|---|---|
| `pip install` command | Cell 2, L32 (Engine & Turbo8; Batch already matches) | Ensure `"Pillow"` is included in `pip install -q "huggingface_hub[hf_transfer]" "imageio-ffmpeg" "Pillow"` across all 3 notebooks so Cell 5 `stage_reference_image_for_comfy` never fails with `ModuleNotFoundError: No module named 'PIL'`. |
| `resolve_minimax_precision_and_vae` | `def resolve_minimax_precision_and_vae(requested_precision: str, vram_gb: float, kernel_probe: dict) -> dict` (Cell 2, L128–210) | **Inputs:** `requested_precision` (`"auto"\|"bf16"\|"int8_convrot"\|"fp8_scaled"\|"w6a8"`), `vram_gb` (numeric finite float `>= 21.0`), `kernel_probe` (`{"int8_convrot_ok": bool, "w6a8_ok": bool, "diag": str}`).<br>**Validation (zero external imports required — AST-extraction safe):** Reject `vram_gb is None`, `isinstance(vram_gb, bool)`, non-numeric `float(vram_gb)` failure, NaN/Inf (`vgb != vgb or vgb in (float("inf"), float("-inf"))`), and `vgb < 21.0` with actionable `RuntimeError` referencing Cell 1 GPU verification (for missing/invalid) or L4/A100/H100 minimum (for `< 21.0`).<br>**Core Behavior:** Preserve the exact 3-tier checkpoint + VAE matrix (`>= 70.0` `bf16`+`fp16`; `35.0..69.9` `int8_convrot`+`int8_convrot` with `fp8_scaled`+`fp16` fallback; `21.0..34.9` `w6a8`+`int8_convrot|fp16` with `fp8_scaled`+`fp16` fallback; explicit overrides & `< 70.0` `bf16` rejection). Set **`ctx_for_long = False` unconditionally**.<br>**Output:** `{"precision": str, "diffusion_file": str, "video_vae_file": str, "context_windows_for_long": False, "fallback_reason": str}`.<br>**Docstring:** Update from FS-036 §3.4 to FS-038 §2.1 (all tiers `Context Windows OFF — native single-pass <= 362f`). |
| Cell 2 Top-Level VRAM Binding & Startup Banner | Cell 2, L213–225 | Replace `_DET_VRAM_GB = float(globals().get("VRAM_GB") or globals().get("vram_gb") or 0.0)` with explicit fail-fast presence lookup:<br>`_RAW_VRAM_GB = globals().get("VRAM_GB") if "VRAM_GB" in globals() else globals().get("vram_gb")`<br>Pass `_RAW_VRAM_GB` directly to `resolve_minimax_precision_and_vae(PRECISION, _RAW_VRAM_GB, KERNEL_PROBE)` (so missing/`None`/invalid raises actionable Cell 1 `RuntimeError` instead of silently casting to `0.0`).<br>Update final print banner to exact FS-038 §2.1 #3 format:<br>`[precision-ready] ACTIVE_PRECISION={ACTIVE_PRECISION} | VIDEO_VAE={ACTIVE_VIDEO_VAE_FILE} | ContextWindows=OFF (native single-pass <= 362f)` |

#### Module B — Cell 4: ComfyUI Server Launch & `/object_info/` Node Probe
Applies to all 3 notebooks (Cell 4, 76L each; preserve each notebook's distinct `COMFY_LOG` filename and ready print banner):

| Symbol / Block | Exact Location | Responsibility & Contract |
|---|---|---|
| `REQUIRED_EPISODE_NODES` | Cell 4, L11–34 (remove L15 `"MiniMaxH3ContextWindows"`) | Tuple of **21** required ComfyUI node class names: `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`, `VAEDecodeAudio`, `CreateVideo`, `SaveVideo`.<br>**Invariant:** Zero occurrences of `"MiniMaxH3ContextWindows"` anywhere in Cell 4 source. |

#### Module C — Cell 5 New & Updated Shared Helpers (Identical Core Logic Across Engine, Turbo8, and Batch)

| Function | Exact Signature | Exact Insertion Point | Responsibility, Input/Output Data Structures & Invariants |
|---|---|---|---|
| `should_enable_context_windows` | `def should_enable_context_windows(pass_window_frames: int, vram_gb: float) -> bool:` | Engine C5:L121, Turbo8 C5:L120, Batch C5:L109 (replace body in place) | Preserves exported symbol for AST-extraction tests (`test_fs036`), unconditionally returns `False` for all inputs (`_ = (pass_window_frames, vram_gb); return False`). Docstring references `"sliding context windows"` (do NOT embed the literal string `"MiniMaxH3ContextWindows"` anywhere in Cell 5). |
| `require_probed_vram_gb` *(NEW)* | `def require_probed_vram_gb(vram_gb: float \| None = None) -> float:` | Right after `should_enable_context_windows` (Engine C5:L125, Turbo8 C5:L124, Batch C5:L113) | **Fail-Fast GPU Telemetry Gate (EC-09):**<br>1. Resolve source: if `vram_gb is not None` use `vram_gb`; else check `"VRAM_GB" in globals()` then `"vram_gb" in globals()`; else `None`.<br>2. Reject `None`, `isinstance(val, bool)`, non-numeric (`TypeError`/`ValueError` on `float(val)`), non-finite (`val != val or val in (float("inf"), float("-inf"))`), or `val < 21.0`.<br>3. Always raise `RuntimeError` with clear actionable text instructing operator to run **Cell 1 GPU verification** first (for missing/invalid) or switch to **L4 (24GB), A100 (40/80GB), or H100 (80GB)** (for `< 21.0 GiB`).<br>4. Returns validated `float` (`>= 21.0`). Zero `math` import dependency (AST-extraction safe). Zero `or 80.0` default. |
| `stage_reference_image_for_comfy` *(NEW)* | `def stage_reference_image_for_comfy(src_path: str \| Path, dst_path: str \| Path, *, frame_role: str = "reference", target_width: int, target_height: int, ar_tolerance: float = 0.01) -> dict:` | Right after `find_save_video_node_id` (Engine C5:L185, Turbo8 C5:L184, Batch C5:L173) | **1:1 Pre-Staged Aspect-Ratio Center-Crop Helper (§2.4 #3, EC-11):**<br>**Inputs:** `src_path` (downloaded local file in GCS cache — **READ-ONLY, NEVER MUTATED**), `dst_path` (target file under `comfy_input/`), `frame_role` (`"reference"\|"start_frame"\|"middle_frame"\|"end_frame"`), `target_width`/`target_height` (positive ints), `ar_tolerance` (default `0.01` = 1%).<br>**Algorithm:**<br>1. `src_p = Path(src_path)`, `dst_p = Path(dst_path)`. Guard: if `src_p.resolve() == dst_p.resolve()` raise `ValueError` (refuse in-place cache mutation). Create `dst_p.parent.mkdir(parents=True, exist_ok=True)`.<br>2. Normalize `role = str(frame_role or "reference").strip().lower()`.<br>3. If `role not in ("start_frame", "middle_frame", "end_frame")`: copy verbatim via `shutil.copy2(src_p, dst_p)` (zero Pillow decode cost) and return `{"cropped": False, "reason": "unpinned_reference", "frame_role": role, "src_size": None, "staged_size": None, "dst_path": str(dst_p)}`.<br>4. Validate `tw, th = int(target_width), int(target_height)` (`tw > 0 and th > 0`, else raise `ValueError`). Compute `target_ar = float(tw) / float(th)`.<br>5. Lazy import `from PIL import Image, ImageOps` inside function body (keeps isolated AST-extraction tests without PIL globals clean).<br>6. Open `with Image.open(src_p) as raw_im:`: compute `has_alpha = ("A" in raw_im.mode) or ("transparency" in raw_im.info)`; apply `im = ImageOps.exif_transpose(raw_im)`; read `src_w, src_h = im.size` (validate `> 0`); compute `src_ar = float(src_w) / float(src_h)` and `rel_diff = abs(src_ar - target_ar) / target_ar`.<br>7. If `rel_diff <= float(ar_tolerance)`: copy verbatim via `shutil.copy2(src_p, dst_p)` and return `{"cropped": False, "reason": "within_tolerance", "frame_role": role, "src_size": (src_w, src_h), "staged_size": (src_w, src_h), "dst_path": str(dst_p)}`.<br>8. Else compute exact center-crop box (NO resize, NO stretch, NO letterbox):<br>   - If `src_ar > target_ar`: `crop_h = src_h; crop_w = max(1, min(src_w, int(round(src_h * target_ar))))`<br>   - Else: `crop_w = src_w; crop_h = max(1, min(src_h, int(round(src_w / target_ar))))`<br>   - `left = (src_w - crop_w) // 2; top = (src_h - crop_h) // 2`<br>   - `cropped = im.crop((left, top, left + crop_w, top + crop_h))`<br>9. Save `cropped` to `dst_p` WITHOUT forwarding stale EXIF orientation:<br>   - `.jpg`/`.jpeg`/`.jfif`: if `cropped.mode == "P"` -> `.convert("RGBA").convert("RGB")`, elif `cropped.mode != "RGB"` -> `.convert("RGB")`; `cropped.save(dst_p, format="JPEG", quality=95, subsampling=0)`.<br>   - `.png`: if `cropped.mode not in ("RGB", "RGBA", "L", "LA")` -> `.convert("RGBA" if has_alpha else "RGB")`; `cropped.save(dst_p, format="PNG")`.<br>   - `.webp`: if `cropped.mode not in ("RGB", "RGBA")` -> `.convert("RGBA" if has_alpha else "RGB")`; `cropped.save(dst_p, format="WEBP", quality=95)`.<br>   - Fallback extension: `cropped.save(dst_p)`.<br>10. Return `{"cropped": True, "reason": "aspect_ratio_center_crop", "frame_role": role, "src_size": (src_w, src_h), "staged_size": (crop_w, crop_h), "dst_path": str(dst_p)}`.<br>**Fail-Fast:** Missing/corrupt source image propagates `FileNotFoundError`/`UnidentifiedImageError` immediately (never swallowed). |

---

### 3.2 Notebook-Specific Cell 5 Graph Builders & Runtime Loops

#### CRITICAL COMPATIBILITY CONTRACT: Isolated AST-Extraction Legacy Tests (`test_fs028` & `test_fs035`)

Before modifying any graph builder, `architecture-implementer` MUST respect this empirically verified constraint (see `codebase-map.md` §5.1):
- `tests/test_fs028_visual_styles_and_zero_lora.py` (L1160–1225, L1282–1345) and `tests/test_fs035_social_full_parity.py` (L1022–1065) AST-extract **ONLY** `["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_realism_production_graph"]` (Engine) and `["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_episode_clip_graph"]` (Batch) into namespaces that contain **neither** `require_probed_vram_gb`, **nor** `MAX_CLIP_NUM_FRAMES`, **nor** `VRAM_GB` / `vram_gb`, and invoke those single-clip builders with `vram_gb` omitted.
- `tests/test_fs036_long_clips_keyframes_chaining.py` (L1039–1053) AST-extracts the segment builders (`build_*_segment_graph`) alongside `resolve_clip_continuation_nb`, `partition_episode_render_segments`, `should_enable_context_windows`, `check_host_ram_preflight`, `extract_clip_ref_guides`, `find_save_video_node_id`, and `builder_single` — **without** extracting `require_probed_vram_gb`.

**Mandatory Design Rule Resulting From This Constraint:**
1. **Inline VRAM validation directly inside all 6 graph builders** (never call `require_probed_vram_gb(...)` from inside a graph builder — eliminates `NameError` in isolated AST extraction).
2. **In all 3 Single-Clip Builders (`build_realism_production_graph`, `build_turbo8_clip_graph`, `build_episode_clip_graph`):**
   - Remove `or 80.0` completely.
   - Remove the `if eff_vram_gb < 70.0 and int(num_frames) > 141:` / node `"19"` (`MiniMaxH3ContextWindows`) block completely.
   - Keep `vram_gb: float | None = None` parameter. Validate inline whenever `vram_gb is not None` OR `"VRAM_GB" in globals()` OR `"vram_gb" in globals()`: fail fast with `RuntimeError` if `None`, `bool`, non-numeric, non-finite, or `< 21.0`. When neither `vram_gb` arg nor `VRAM_GB`/`vram_gb` global exists (isolated `test_fs028`/`test_fs035` unit-test mode), proceed cleanly with zero `80.0` default.
3. **In all 3 Segment Builders (`build_realism_segment_graph`, `build_turbo8_segment_graph`, `build_episode_segment_graph`):**
   - Validate `segment_clips` non-empty (`if not segment_clips: raise ValueError(...)`).
   - **Unconditionally validate VRAM inline BEFORE `if len(segment_clips) == 1:`** (resolve `vram_gb` if not `None` else `globals()["VRAM_GB"]` if present else `globals()["vram_gb"]` if present else `None` -> fail fast with `RuntimeError` mentioning Cell 1 if `None`, `bool`, non-numeric, non-finite, or `< 21.0`). Pass `vram_gb=eff_vram_gb` when delegating `len(segment_clips) == 1` to the single-clip builder.
   - Remove `ctx_model_ref`, `if should_enable_context_windows(...)`, and node `"19"` (`MiniMaxH3ContextWindows`) completely. Bind `pass_model_ref = base_model_ref` directly for every pass.
   - **Shared Chain Seed (§2.2 #3):** Before `for pass_i, pc in enumerate(segment_clips):`, compute:
     ```python
     chain_root_seed = int(segment_clips[0]["seed"])
     if chain_root_seed <= 0:
         raise ValueError(f"Chain root clip seed must be a positive integer; got {chain_root_seed!r}.")
     ```
     Wire `"noise_seed": chain_root_seed` into EVERY pass's `RandomNoise` node (`pass_i = 0, 1, ..., k-1`). Remove per-pass `c_seed = int(pc["seed"])`.
   - On `pass_i == 0`, also call `resolve_clip_continuation_nb(c_frames, chain_from_previous=False)` so Pass 0 enforces the `<= 362f` trained ceiling even when `build_*_segment_graph` is invoked directly.

#### Module D — `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cell 5: 912L)

| Block / Function | Current Lines | Required Edits |
|---|---|---|
| `should_enable_context_windows` + NEW `require_probed_vram_gb` | L121–125 | Replace predicate body with unconditional `return False`; insert `require_probed_vram_gb` right below. |
| NEW `stage_reference_image_for_comfy` | L184–185 | Insert `stage_reference_image_for_comfy` right after `find_save_video_node_id`. |
| `build_realism_production_graph` | L290–423 | Remove L322 `or 80.0` + L349–361 node `"19"` (`MiniMaxH3ContextWindows`); add inline optional-global VRAM validation guard per §3.2. |
| `build_realism_segment_graph` | L426–675 | Add empty-segment check + unconditional inline VRAM fail-fast guard before L447 `if len(segment_clips) == 1:`; remove L475 `or 80.0`, L499 `ctx_model_ref`, L545–561 node `"19"` block; bind `pass_model_ref = base_model_ref`; compute `chain_root_seed = int(segment_clips[0]["seed"])` before loop and wire `"noise_seed": chain_root_seed` at L624; enforce Pass 0 `<= 362f` via `resolve_clip_continuation_nb(c_frames, chain_from_previous=False)`. |
| Cell 5 Runtime Entry | L733 | Insert `ACTIVE_VRAM_GB = require_probed_vram_gb()` immediately BEFORE `discover_episode_on_gcs(...)`. |
| Reference Staging Loop | L829–834 | Iterate `for slot_i, (ref_obj, g_path) in enumerate(zip(refs, vis_gcs_paths), start=1):`; call `stage_reference_image_for_comfy(local_ref, dst_fp, frame_role=ref_role, target_width=width, target_height=height)` and log `[keyframe-crop]` when `stage_info["cropped"]` is `True`. |
| `prepared_clips` Seed & Segment Call | L863–890 | Inherit `prepared_clips[0]["seed"]` when `len(prepared_clips) > 0` (else positive integer seed for `C_start`). At L889 pass `vram_gb=ACTIVE_VRAM_GB` (removing `or 80.0`). |

#### Module E — `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cell 5 Lines 1–796 ONLY; L797–1218 DEFERRED)

| Block / Function | Current Lines | Required Edits |
|---|---|---|
| `should_enable_context_windows` + NEW `require_probed_vram_gb` | L120–124 | Replace predicate body with unconditional `return False`; insert `require_probed_vram_gb` right below. |
| NEW `stage_reference_image_for_comfy` | L183–184 | Insert `stage_reference_image_for_comfy` right after `find_save_video_node_id`. |
| `build_turbo8_clip_graph` | L253–366 | Remove L279 `or 80.0` + L298–310 node `"19"` (`MiniMaxH3ContextWindows`); add inline optional-global VRAM validation guard per §3.2. |
| `build_turbo8_segment_graph` | L369–590 | Add empty-segment check + unconditional inline VRAM fail-fast guard before L378 `if len(segment_clips) == 1:`; remove L401 `or 80.0`, L418 `ctx_model_ref`, L460–476 node `"19"` block; bind `pass_model_ref = base_model_ref`; compute `chain_root_seed = int(segment_clips[0]["seed"])` before loop and wire `"noise_seed": chain_root_seed` at L539; enforce Pass 0 `<= 362f`. |
| Cell 5 Runtime Entry | L647 | Insert `ACTIVE_VRAM_GB = require_probed_vram_gb()` immediately BEFORE `discover_episode_on_gcs(...)`. |
| Reference Staging Loop | L725–730 | Iterate `for slot_i, (ref_obj, g_path) in enumerate(zip(refs, vis_gcs_paths), start=1):`; call `stage_reference_image_for_comfy(local_ref, dst_fp, frame_role=ref_role, target_width=draft_w, target_height=draft_h)` (**Note: uses `draft_w, draft_h`, e.g., `544×960` or `960×544`!**) and log `[keyframe-crop]` when `cropped` is `True`. |
| `prepared_clips` Seed & Segment Call | L713, L758–778 | Inherit `prepared_clips[0]["seed"]` when `len(prepared_clips) > 0` (else positive integer seed for `C_start`). At L777 pass `vram_gb=ACTIVE_VRAM_GB` (removing `or 80.0`). |
| **DEFERRED BOUNDARY CHECK** | L797–1218 | **DO NOT MODIFY** `# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark ...` through EOF! |

#### Module F — `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cell 5 Lines 1–727 & 909–1300 ONLY; L728–908 DEFERRED)

| Block / Function | Current Lines | Required Edits |
|---|---|---|
| `should_enable_context_windows` + NEW `require_probed_vram_gb` | L109–113 | Replace predicate body with unconditional `return False`; insert `require_probed_vram_gb` right below (raises `RuntimeError`, NOT `StructuralJobError`, because missing/bad VRAM is a worker-session fault). |
| NEW `stage_reference_image_for_comfy` | L172–173 | Insert `stage_reference_image_for_comfy` right after `find_save_video_node_id`. |
| `build_episode_clip_graph` | L249–389 | Remove L275 `or 80.0` + L321–333 node `"19"` (`MiniMaxH3ContextWindows`); add inline optional-global VRAM validation guard per §3.2 (preserving 3-way Turbo / Realism / Base Zero-LoRA dispatch and 100% compatibility with `test_fs028` & `test_fs035`). |
| `build_episode_segment_graph` | L392–656 | Add empty-segment check + unconditional inline VRAM fail-fast guard before L408 `if len(segment_clips) == 1:`; remove L437 `or 80.0`, L480 `ctx_model_ref`, L526–542 node `"19"` block; bind `pass_model_ref = base_model_ref`; compute `chain_root_seed = int(segment_clips[0]["seed"])` before loop and wire `"noise_seed": chain_root_seed` at L605; enforce Pass 0 `<= 362f`. |
| **DEFERRED BOUNDARY CHECK** | L728–908 | **DO NOT MODIFY** `stitch_episode_with_music_bed(...)`! |
| Cell 5 Drain Loop Entry | L909 | Insert `ACTIVE_VRAM_GB = require_probed_vram_gb()` immediately BEFORE `comfy_input = Path(COMFY_DIR) / "input"` and BEFORE `while True:` (halts misconfigured worker BEFORE claiming any FIFO job). |
| Reference Staging Loop | L1106–1113 | Iterate `for slot_i, (ref_obj, g_path) in enumerate(zip(refs, vis_gcs_paths), start=1):`; call `stage_reference_image_for_comfy(local_ref, dst_fp, frame_role=ref_role, target_width=width, target_height=height)`; log `[keyframe-crop]` when `cropped` is `True`; **MUST preserve `staged_comfy_files.append(dst_fp)`** for post-job `finally:` cleanup! |
| `prepared_clips` Seed & Segment Call | L1144–1171 | Inherit `prepared_clips[0]["seed"]` when `len(prepared_clips) > 0` (else positive integer seed for `C_start`). At L1170 pass `vram_gb=ACTIVE_VRAM_GB` (removing `or 80.0`). |

---

### 3.3 Test Modules & Exact Assertion Matrix

#### Module G — `tests/test_fs036_long_clips_keyframes_chaining.py` (5 Targeted Updates)

| Line(s) | Pre-FS-038 Assertion | Updated FS-038 Part 2 Assertion |
|---|---|---|
| L935–957 | `required_nodes` contains `"MiniMaxH3ContextWindows"` | Remove `"MiniMaxH3ContextWindows"` from `required_nodes` AND add `self.assertNotIn("MiniMaxH3ContextWindows", cell4_src)`. |
| L974 | `("w6a8", int8_vae, True)` on `24.0 GiB` | `("w6a8", int8_vae, False)` |
| L980 | `("int8_convrot", int8_vae, True)` on `40.0 GiB` | `("int8_convrot", int8_vae, False)` |
| L1057–1062 | `assertTrue(should_cw(243, 40.0))`, `assertTrue(should_cw(362, 24.0))` | `assertFalse(should_cw(243, 40.0))`, `assertFalse(should_cw(362, 24.0))` (and `assertFalse(should_cw(260, 40.0))`). |
| L1095–1144 | `for vram_gb in (40.0, 80.0):` expects `len(cw_nodes) == 1` for `< 70.0` | Expand loop to `for vram_gb in (24.0, 40.0, 80.0):`; assert `len(cw_nodes) == 0` for **all** VRAM tiers; assert all 3 `RandomNoise` nodes in the chained segment graph share `noise_seed == 101` (`clip1["seed"]`). |

#### Module H — `tests/test_fs038_part2_colab_graphs.py` *(NEW — Dedicated Part 2 Verification Suite)*

Must extract and execute the **real notebook code** across all 3 tracked notebooks (`engine`, `turbo8`, `batch`) using real Pillow image buffers on disk (zero mocks of Pillow or graph builders):

1. **`test_01_notebook_json_ast_zero_secrets_empty_outputs_and_stamping_parity`:**
   - All 3 notebooks parse as JSON, preserve exact cell counts (`7`, `6`, `6`), pass `ast.parse` on every code cell, have `outputs == []`, contain zero secrets, and stamp cleanly via `build_configured_episode_notebook_dict` (`realism_30step`, `base_20step`, `turbo_8step`) and `build_configured_batch_notebook_dict` (`episodes`).
   - Cell 2 of all 3 notebooks includes `"Pillow"` in `pip install` and prints `"ContextWindows=OFF (native single-pass <= 362f)"`.
   - Zero occurrences of `"MiniMaxH3ContextWindows"` anywhere in Cells 2, 4, or 5 of all 3 notebooks.
   - Zero occurrences of `"or 80.0"` anywhere in Cells 2, 4, or 5 of all 3 notebooks.
2. **`test_02_precision_matrix_and_zero_context_windows_all_vram_tiers_ec08`:**
   - Cell 2 `resolve_minimax_precision_and_vae` returns `context_windows_for_long == False` across `24.0` (L4), `39.6`/`40.0` (A100-40GB), and `80.0 GiB` (A100/H100-80GB), while preserving `w6a8` / `int8_convrot` / `bf16` / `fp8_scaled` fallback and rejecting `None`, `bool`, `"bad"`, `nan`, `16.0`.
   - Cell 4 `REQUIRED_EPISODE_NODES` has 21 nodes (excludes `MiniMaxH3ContextWindows`, includes all 6 required MiniMax-H3 + continuation nodes).
   - Cell 5 `should_enable_context_windows` returns `False` for `(124, 141, 243, 260, 362)` × `(24.0, 40.0, 80.0)`.
   - Single-clip graphs (`124f`, `243f`, `362f`) AND chained 2-clip/3-clip segment graphs (`124+119=141f`, `243+238=260f`, `362+340=362f`) built across `24.0`, `40.0`, and `80.0 GiB` on all 3 notebooks (including Batch's Turbo, Realism, and Base Zero-LoRA modes) contain **ZERO** `MiniMaxH3ContextWindows` nodes (`len([n for n in g.values() if n["class_type"] == "MiniMaxH3ContextWindows"]) == 0`).
3. **`test_03_fail_fast_vram_telemetry_hygiene_ec09`:**
   - `require_probed_vram_gb()` fails fast with actionable `RuntimeError` mentioning `"Cell 1"` when `VRAM_GB` / `vram_gb` is absent, `None`, `True`, `False`, `"not-a-number"`, `float("nan")`, `float("inf")`, and raises `< 21.0 GiB` `RuntimeError` for `0.0` and `16.0`; returns exact float for `24.0`, `39.6`, `80.0`.
   - `build_*_segment_graph(..., vram_gb=None)` (for both `len(segment_clips) == 1` and `len(segment_clips) >= 2`) fails fast with `RuntimeError` when `VRAM_GB` / `vram_gb` is absent, `None`, `16.0`, `"bad"`, or `True`.
   - `build_*_clip_graph` fails fast when explicit `vram_gb=16.0` / `"bad"` / `True` is passed OR when `"VRAM_GB": None` / `16.0` is present in `globals()`.
   - AST check confirms `ACTIVE_VRAM_GB = require_probed_vram_gb()` appears in Cell 5 top-level runtime code BEFORE `discover_episode_on_gcs` (Engine, Turbo8) and BEFORE the `while True:` / `claim_next_fifo_job` drain loop (Batch).
4. **`test_04_shared_chain_root_seed_across_continuation_passes`:**
   - 2-clip (`[2097670040, 506627515]`, matching `ep_20261226042703`) and 3-clip (`[2097670040, 506627515, 999999]`) chained segments across Engine, Turbo8, and Batch (Turbo, Realism, Base) produce graphs where EVERY `RandomNoise` node has `inputs["noise_seed"] == 2097670040`.
   - Unchained 2-clip episodes (`chain_from_previous=False` on both) produce 2 single segments whose `RandomNoise` nodes preserve distinct seeds (`2097670040` and `506627515`).
   - Re-rooted chain (EC-07: Clip 2 becomes `segment_clips[0]` with seed `506627515`, Clip 3 chained with seed `999999`) uses `506627515` on both passes.
   - Non-positive chain root seed (`0` or `-1`) fails fast with `ValueError`.
5. **`test_05_pinned_keyframe_center_crop_1to1_framing_ec11`:**
   - Real Pillow-generated `1170×1511` JPEG staged via `stage_reference_image_for_comfy` across all 3 notebooks:
     - `frame_role` in `("start_frame", "middle_frame", "end_frame")` for `768×1344` (`9:16`) -> `cropped=True`, `863×1511`, `abs(w/h - 768/1344) / (768/1344) < 0.01`, source `1170×1511` file byte-identical/unmutated.
     - Same for `1344×768` (`16:9`) -> `1170×669`, relative AR error `< 0.01`.
     - Same for Turbo8 `544×960` -> `856×1511`, relative AR error `< 0.01`.
     - EXIF Orientation `6` JPEG (`1511×1170` stored landscape) for `768×1344` -> transposed & cropped to `863×1511` with EXIF Orientation stripped (`None`).
     - `RGBA` PNG staged as `.jpg` and palette `P` PNG with transparency staged as `.jpg` / `.png` / `.webp` -> clean save without `OSError`.
     - Unpinned `frame_role="reference"` -> `cropped=False`, `reason="unpinned_reference"`, exact `1170×1511` untouched.
     - Already matching pinned keyframe (`768×1344` for `768×1344`) -> `cropped=False`, `reason="within_tolerance"`, verbatim copy.
     - In-place `dst_path == src_path` -> fails fast (`ValueError`).
     - Missing/corrupt file for pinned keyframe -> fails fast (no silent fallback).
   - Graph node-sharing verification: inspect single-clip and chained-segment graphs with `ref_guides=[(0, 0)]` / `[(1, 190), (2, -1)]` and prove `MiniMaxH3ReferenceToVideo` (`ref_images.ref_image_{ref_idx}`) and `MiniMaxH3AddGuide` (`image`) reference the **exact same `LoadImage` node ID** pointing to the staged cropped filename.
   - Cell 5 staging-loop wiring verification: AST/source check confirms all 3 notebooks invoke `stage_reference_image_for_comfy(...)` inside the visual ref staging loop with `(width, height)` in Engine/Batch and `(draft_w, draft_h)` in Turbo8, and Batch still appends `dst_fp` to `staged_comfy_files`.
6. **`test_06_deferred_part3_audio_watermarker_boundaries_untouched`:**
   - Sanity assertions verifying deferred Part 3 symbols remain intact and unmodified in Engine Cell 6, Turbo8 Cell 5 tail, and Batch Cell 1 + Cell 5 `stitch_episode_with_music_bed`.

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module & Function Dependency Graph

```mermaid
flowchart TD
    C1["Cell 1 (UNTOUCHED): GPU & RAM Probe -> VRAM_GB, RAM_GB"]
    C2["Cell 2: pip install Pillow + resolve_minimax_precision_and_vae(ctx=False) + startup banner"]
    C4["Cell 4: REQUIRED_EPISODE_NODES (21 nodes, no ContextWindows)"]
    H1["Cell 5: should_enable_context_windows() -> False"]
    H2["Cell 5: require_probed_vram_gb() (EC-09 Fail-Fast)"]
    H3["Cell 5: stage_reference_image_for_comfy() (EC-11 Pillow Crop)"]
    G1["Cell 5: build_*_clip_graph() (0 ContextWindows, inline optional VRAM check)"]
    G2["Cell 5: build_*_segment_graph() (0 ContextWindows, strict VRAM check, chain_root_seed)"]
    RT["Cell 5 Runtime: ACTIVE_VRAM_GB entry gate -> staging loop -> prepared_clips seed -> build_*_segment_graph"]
    T36["tests/test_fs036_long_clips_keyframes_chaining.py (5 updated assertions)"]
    T38["tests/test_fs038_part2_colab_graphs.py (New Part 2 verification suite)"]
    TLEG["Untouched Legacy Suites: test_fs028, test_fs035, test_fs038_part1, test_batch_*"]

    C1 --> C2
    C1 --> H2
    C2 --> H3
    H2 --> RT
    H3 --> RT
    G1 --> G2
    G2 --> RT
    C2 --> T36
    C4 --> T36
    H1 --> T36
    G2 --> T36
    C2 --> T38
    C4 --> T38
    H1 --> T38
    H2 --> T38
    H3 --> T38
    G1 --> T38
    G2 --> T38
    RT --> T38
    G1 --> TLEG
```

### 4.2 Stage 3 Execution DAG (Explicit Sequential Gates vs Parallelizable Work)

Because `architecture-implementer` runs in a single isolated worktree with zero merge-collision risk, it executes a deterministic 5-phase DAG where independent notebook edits can be scripted atomically or applied in parallel, separated by strict verification gates:

```mermaid
flowchart LR
    P0["Phase 0: Baseline Snapshot<br/>Capture SHA-256 of deferred Part 3 cell blocks"]
    P1A["Phase 1A (Parallel): Edit Engine .ipynb<br/>Cells 2, 4, 5"]
    P1B["Phase 1B (Parallel): Edit Turbo8 .ipynb<br/>Cells 2, 4, 5 (L1-796)"]
    P1C["Phase 1C (Parallel): Edit Batch .ipynb<br/>Cells 2, 4, 5 (L1-727, L909-1300)"]
    P2["Phase 2 (Gate): Notebook Structural & Boundary Audit<br/>JSON + ast.parse + outputs==[] + 0 secrets<br/>+ 0 MiniMaxH3ContextWindows + 0 'or 80.0'<br/>+ Deferred Part 3 SHA-256 unchanged"]
    P3A["Phase 3A (Parallel): Update 5 assertions in<br/>tests/test_fs036_long_clips_keyframes_chaining.py"]
    P3B["Phase 3B (Parallel): Author new<br/>tests/test_fs038_part2_colab_graphs.py"]
    P4["Phase 4 (Final Gate): Full Regression & Runtime Proof<br/>/opt/homebrew/bin/python3.13 -m unittest across<br/>all 7 suites + git diff boundary verification"]

    P0 --> P1A
    P0 --> P1B
    P0 --> P1C
    P1A --> P2
    P1B --> P2
    P1C --> P2
    P2 --> P3A
    P2 --> P3B
    P3A --> P4
    P3B --> P4
```

#### Phase-by-Phase Execution Checklist for `architecture-implementer`

1. **Phase 0 — Snapshot Deferred Part 3 Boundaries (Sequential Gate):**
   - Compute SHA-256 hashes of:
     - `Engine` Cells `0, 1, 3, 6`
     - `Turbo8` Cells `0, 1, 3` and `Cell 5[from "# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark":]`
     - `Batch` Cells `0, 1, 3` and `Cell 5[def stitch_episode_with_music_bed ... return {...}]`
   - Store hashes in memory/scratch for Phase 2 & Phase 4 automated diff proofs.
2. **Phase 1A / 1B / 1C — Edit the 3 Episode Notebooks (Logically Independent / Parallelizable):**
   - Use a deterministic Python JSON editor script (preserving `indent=1` or existing notebook JSON formatting, trailing `\n` on cell source lines, `"outputs": []`, `"execution_count": null`, and exact cell count) so no malformed JSON escapes or notebook metadata drift can occur.
   - Apply exact Modules A, B, C, D (`Engine`), E (`Turbo8`), and F (`Batch`).
3. **Phase 2 — Automated Notebook Structural & Scope Audit (Sequential Gate — Must Pass Before Testing):**
   - Verify every code cell in all 3 notebooks passes `ast.parse`.
   - Verify `"outputs": []` on every code cell and zero secret matches.
   - Verify `"MiniMaxH3ContextWindows"` count == `0` across Cells 2, 4, and 5 of all 3 notebooks.
   - Verify `"or 80.0"` count == `0` across Cells 2, 4, and 5 of all 3 notebooks.
   - Verify Phase 0 SHA-256 hashes of all deferred Part 3 blocks match **100% byte-for-byte**.
4. **Phase 3A / 3B — Update FS-036 Suite & Author New FS-038 Part 2 Suite (Parallelizable):**
   - Apply the exact 5 updates in `tests/test_fs036_long_clips_keyframes_chaining.py` (Module G).
   - Write `tests/test_fs038_part2_colab_graphs.py` covering all 6 test groups in Module H.
5. **Phase 4 — Full Empirical Verification Gate (Sequential Final Gate):**
   - Run all 7 test suites under `/opt/homebrew/bin/python3.13`:
     ```bash
     /opt/homebrew/bin/python3.13 -m unittest -v \
       tests/test_fs038_part2_colab_graphs.py \
       tests/test_fs036_long_clips_keyframes_chaining.py \
       tests/test_fs038_part1_compiler_and_studio.py \
       tests/test_fs028_visual_styles_and_zero_lora.py \
       tests/test_fs035_social_full_parity.py \
       tests/test_batch_storage_and_compiler.py \
       tests/test_batch_architecture_and_ui.py
     ```
   - Run `git status -sb` and `git diff --stat` to prove **only** the 5 in-scope files were modified/added (zero edits to `platodoom/`, `web/`, `bin/`, Character Swap notebooks, `.sandcastle/`, or untracked `node_modules`).

---

## 5. Objectively Measurable `{correct required outputs}` (Definition of Done for Part 2)

Stage 3 MUST NOT declare completion until every item below is empirically verified with zero `{errors}`:

1. **Zero `MiniMaxH3ContextWindows` Everywhere (EC-08):**
   - `resolve_minimax_precision_and_vae` returns `context_windows_for_long == False` on `24.0`, `39.6`, `40.0`, and `80.0 GiB` across all 3 notebooks while preserving `w6a8` / `int8_convrot` / `bf16` / `fp8_scaled` selection.
   - Cell 2 startup log string contains literal `"ContextWindows=OFF (native single-pass <= 362f)"` in all 3 notebooks.
   - Cell 4 `REQUIRED_EPISODE_NODES` has length `21` and excludes `"MiniMaxH3ContextWindows"` in all 3 notebooks.
   - Constructed single-clip (`124f`, `243f`, `362f`) and chained-segment (`141f`, `260f`, `362f`) ComfyUI prompt graphs across `24.0`, `40.0`, and `80.0 GiB` contain **0** `MiniMaxH3ContextWindows` nodes in all 3 notebooks.
2. **Fail-Fast GPU VRAM Telemetry Gate (EC-09):**
   - Zero `"or 80.0"` fallbacks remain in Cells 2, 4, or 5 of any episode notebook.
   - `require_probed_vram_gb()` and `build_*_segment_graph(..., vram_gb=None)` raise actionable `RuntimeError` mentioning Cell 1 when VRAM telemetry is missing, `None`, `bool`, non-numeric, non-finite, or `< 21.0 GiB`.
   - `ACTIVE_VRAM_GB = require_probed_vram_gb()` executes at Cell 5 runtime entry before GCS discovery (Engine/Turbo8) and before `while True:` / `claim_next_fifo_job` (Batch).
3. **Shared Chain-Root Seed Across Continuation Passes (§2.2 #3):**
   - 2-clip and 3-clip chained segment graphs with distinct input clip seeds (`[2097670040, 506627515, 999999]`) wire `noise_seed == 2097670040` into every `RandomNoise` node across all 3 notebooks; unchained clips retain distinct seeds.
4. **1:1 Pre-Staged Pinned Keyframe Center-Crop (§2.4 #3, EC-11):**
   - Engine & Turbo8 Cell 2 install `"Pillow"` alongside Batch.
   - Staging real `1170×1511` pinned `start_frame` / `middle_frame` / `end_frame` images produces center-cropped outputs within `< 1%` relative AR error (`863×1511` for `768×1344`, `1170×669` for `1344×768`, `856×1511` for `544×960`), handles EXIF Orientation `6` and `RGBA`/`P` -> `.jpg` cleanly, never mutates the cached source file, and leaves unpinned `frame_role="reference"` images untouched at `1170×1511`.
   - Both `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide` reference the exact same `LoadImage` node ID pointing to the staged cropped filename.
5. **100% Green Automated Test Verification & Strict Scope Hygiene:**
   - All 7 unittest suites (49+ existing tests + new `tests/test_fs038_part2_colab_graphs.py`) exit `0` under `/opt/homebrew/bin/python3.13`.
   - Deferred Part 3 blocks (Engine Cell 6, Turbo8 Cell 5 L797–1218, Batch Cell 1 & Cell 5 `stitch_episode_with_music_bed`) are byte-for-byte unchanged, and `git diff --name-only` lists ONLY the 5 in-scope Part 2 files.

