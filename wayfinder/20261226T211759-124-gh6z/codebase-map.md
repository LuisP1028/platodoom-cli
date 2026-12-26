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
