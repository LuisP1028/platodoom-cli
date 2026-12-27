# Codebase & Runtime Dataflow Map — FS-042 Part 4 of 4 (Scalable `1..N` Final Episode FFmpeg Assembly)

**Run ID:** `20261227T033427-413-aikg`  
**Branch:** `agent/codebase-mapper-20261227T033427-413-aikg`  
**Scope Lock (Blackboard Override `seq=#1`):** `functional_specification_042.md` **§3.2 #4, §4.2, EC-10, EC-12, §7 #2 ONLY** — building on merged FS-042 Part 1, Part 2, and Part 3.  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`).

---

## 1. Current Project Shape, Active Entry Points & Scope Boundaries

### 1.1 Production Files In Scope (Part 4 ONLY)
1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb`** (7 cells total: `Cell[0..6]`, `{Direct Studio Notebook}`):
   - **In-Scope Cell:** **`Cell[6]` ONLY** (804 lines; `#@title 6. Automated FFmpeg Episode Assembly (1..24 Clips, 9:16 / 16:9 CRT Watermark) + GCS Web-Delivery Packaging & Feed Publish`).
   - **Target Symbols inside `Cell[6]`:**
     - `Cell[6]` Line 1: title header still advertises `(1..24 Clips, ...)`.
     - `Cell[6]` L471–495: `def _resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]`
     - `Cell[6]` L498–764: `def stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, studio_root: str | None = None) -> dict`
     - `Cell[6]` L767–772: sole notebook caller `ASSEMBLY = stitch_episode_with_music_bed(ACTIVE_EPISODE_DIR, ACTIVE_EPISODE, music_path=RESOLVED_MUSIC_PATH, studio_root=None)`.
   - **Do-Not-Touch inside `Cell[6]`:** Lines 13–425 (standalone CRT watermark helpers & `_apply_platodoom_watermark_standalone` — MUST remain 100% byte-for-byte identical across all 5 Colab notebooks, asserted by `tests/test_fs038_part3_audio_mastering.py` T1) and L773–804 (`package_and_publish_web_delivery` & HTML preview).

2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** (6 cells total: `Cell[0..5]`, `{FIFO Batch Notebook}`):
   - **In-Scope Section:** **`Cell[5]` stitcher section ONLY** (total Cell[5] length: 2,971 lines).
   - **Target Symbols inside `Cell[5]`:**
     - `Cell[5]` L2017–2023: `def _resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]`
     - `Cell[5]` L2026–2275: `def stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, watermark_override: bool | None = None) -> dict`
     - `Cell[5]` L2874–2879: sole notebook caller inside FIFO drain loop `assembly = stitch_episode_with_music_bed(str(job_work_dir), episode_doc, music_path=resolved_music_path, watermark_override=job_doc.get("watermark_enabled"))`.
   - **Do-Not-Touch inside `Cell[5]`:** L1–2015 (Choice A relay constants, `format_clip_index_token`, `partition_episode_render_segments`, `_probe_media_info`, relay graph builders, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan`) and L2278–2971 (FIFO drain loop, GCS heartbeat, web delivery publish, `runtime.unassign()`).

### 1.2 Strict Part 1 / Part 2 / Part 3 Do-Not-Touch Boundaries
- **DO NOT MODIFY:**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` Cells `0–5`
  - `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cells `0–4` and Cell `5` outside `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed`
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (draft Turbo8 notebook has no `stitch_episode_with_music_bed`)
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
  - `platodoom/watermark.py` and ALL `platodoom/*.py` files

### 1.3 Verified Local Test & Binary Runtime Environment
- **Python w/ NumPy (required by `tests/test_fs038_part3_audio_mastering.py`):** `/opt/homebrew/bin/python3.13` (`numpy 2.4.6`). Note: default `python3` (`/opt/homebrew/bin/python3`, Python 3.14.7) lacks `numpy`, causing `ImportError` on `test_fs038_part3_audio_mastering.py` while `test_fs036_long_clips_keyframes_chaining.py` runs under either.
- **System FFmpeg:** `/opt/homebrew/bin/ffmpeg` & `/opt/homebrew/bin/ffprobe` — **FFmpeg 9.0.1** (macOS Homebrew).
- **Host FFmpeg 6.1.1 (Colab Ubuntu 24.04 Parity Binary):** Present on host at `/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/scratch/agent5_audio/ff61_env/bin/ffmpeg` and `ffprobe` (used by `test_fs038_part3_audio_mastering.py` T5 `-threads 13` regression proof).
- **Baseline Verification:** `/opt/homebrew/bin/python3.13 -m unittest tests/test_fs038_part3_audio_mastering.py` currently passes (`Ran 6 tests in 41.382s — OK`, including live FFmpeg 6.1.1 `-threads 13` test T5).
- **Host OS Limits:** `SC_ARG_MAX = 1048576`, `RLIMIT_NOFILE = (1048575, ...)` on macOS (Colab Linux / containers have tighter `ulimit -n`, e.g., `1024`, and `ARG_MAX` pressure on very large filtergraphs).

---

## 2. End-to-End Runtime Dataflow & Checkpoint Filename Parity (Part 1, Part 3 -> Part 4)

### 2.1 Upstream Render Output -> Stitch Input Dataflow
```
episode.json (1..N clips, unchained + arbitrary-length Choice A chains)
   │
   ├─[Engine Cell[5] / Batch Cell[5] (Merged Part 3)]
   │    partition_episode_render_segments(clips) -> ordered segments:
   │      • Unchained clip i      -> <episode_dir>/clip_<tok>.mp4
   │      • Chained run s..e      -> <episode_dir>/chain_<s_tok>_to_<e_tok>.mp4
   │        (assembled via dual-stream -f concat -safe 0 from relay/relay_<tok>_{video.mp4,audio.flac})
   │    Each segment is verified locally & uploaded to {GCS Single Source of Truth}.
   │
   ▼
[Engine Cell[6] / Batch Cell[5] Stitcher (Part 4 Target)]
   1. _resolve_episode_segment_paths(episode_dir, episode)
        Resolves exact ordered list of segment MP4 paths strictly from numeric clip_index 1..N
        (NEVER lexicographic glob / os.listdir sorting).
   2. Probe & validate every resolved segment via _probe_media_info(cp).
   3. [NEW IN PART 4] If segment_count > 32:
        Bounded hierarchical pre-stitch reduction in batches of <= 24 segments per FFmpeg pass
        (each pass using file-backed filtergraph script, lossless intermediate audio, NO music/WM/limiter)
        repeating until active_segment_count <= 32.
   4. Final mastering pass (active_segment_count <= 32, file-backed filtergraph script):
        • Video normalize + concat -> optional 3.0s animated CRT watermark + shutdown overlay -> [vout]
        • Audio normalize + 0.15s triangular acrossfade strictly across unchained segment cuts -> [adial]
        • Optional music bed (-stream_loop -1) + optional sidechaincompress + post-duck apad -> [mduck]
        • Lossless unity-gain amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3 (ZERO amix)
        • Optional watermark CRT shutdown SFX amerge+pan
        • Strictly ONE final unity-gain alimiter=limit=0.95:level=false -> [aout]
        • Encode to <master_path>.part.mp4 -> ffprobe fail-fast A/V parity gate (|a_dur - v_dur| <= 0.10s)
        • Atomic os.replace(tmp_master, master_path)
   │
   ▼
[Downstream Web Delivery Packaging (Untouched)]
   package_and_publish_web_delivery(...) -> master_<ep_id>.mp4, web_<ep_id>.mp4, poster_<ep_id>.jpg, feeds/catalog.json
```

### 2.2 Confirmed Segment Checkpoint Filename Parity Across Part 1 & Part 3 (`1..99` vs `>= 100`)
Verified directly against both Part 1 (`platodoom/channels.py` L1563–1715) and merged Part 3 (`MiniMax_H3_Episode_Engine.ipynb` Cell[5] L76–80, L316–317; `MiniMax_H3_Episode_Batch.ipynb` Cell[5] L64–71, L322–323):

| Symbol / Location | Rule (`1..99` vs `>= 100`) | Examples |
|---|---|---|
| `platodoom/channels.py:format_clip_index_token` (L1566–1578) | Rejects `bool`, non-`int`, `< 1`; returns `f"{clip_index:02d}"` | `1 -> "01"`, `99 -> "99"`, `100 -> "100"`, `105 -> "105"` |
| `platodoom/channels.py:clip_checkpoint_filename` (L1581–1584) | `f"{'draft_' if draft else ''}clip_{tok}.mp4"` | `clip_01.mp4`, `clip_99.mp4`, `clip_100.mp4`, `clip_105.mp4` |
| `platodoom/channels.py:chain_checkpoint_filename` (L1587–1598) | `f"{'draft_' if draft else ''}chain_{s_tok}_to_{e_tok}.mp4"` | `chain_02_to_06.mp4`, `chain_98_to_105.mp4`, `chain_101_to_105.mp4` |
| Engine Cell[5] & Batch Cell[5] `format_clip_index_token` (E5:L76–80, B5:L64–71) | Identical `f"{clip_index:02d}"` with `isinstance(clip_index, bool) or not isinstance(clip_index, int) or clip_index < 1` guard | Matches Part 1 100% |
| Engine Cell[5] & Batch Cell[5] `partition_episode_render_segments` (E5:L316–317, B5:L322–323) | `f"chain_{s_idx:02d}_to_{e_idx:02d}.mp4"` / `f"clip_{s_idx:02d}.mp4"` | Matches Part 1 100% |

**Key Ordering Invariant (EC-10):** In Python, `f"{idx:02d}"` naturally produces 2-digit zero-padded tokens for `1..99` and natural width (`"100"`, `"105"`) for `>= 100`. Lexicographic string sorting would place `clip_100.mp4` ahead of `clip_20.mp4`; therefore `_resolve_episode_segment_paths` MUST sort and group clips strictly by integer `clip_index` (rejecting non-integer/boolean/`< 1`/duplicate `clip_index`).

---

## 3. Critical Empirical Findings & Compatibility Constraints (First-Principles Probed)

### 3.1 CRITICAL EMPIRICAL FINDING #1: `-filter_complex_script` (FFmpeg 6.1.1) vs `-/filter_complex` (FFmpeg 9.0.1)
Empirically tested on **both** installed host binaries (`ffmpeg 9.0.1` on macOS and `ffmpeg 6.1.1` matching Colab Ubuntu 24.04):

| Binary | `ffmpeg -h long` contains `-filter_complex_script`? | `-filter_complex_script <file>` | `-/filter_complex <file>` | Probe latency |
|---|---|---|---|---|
| **FFmpeg 6.1.1** (Colab & `FF61_BIN`) | **YES** | **OK** (`rc=0`) | **FAILS** (`rc=8`, `Unrecognized option '/filter_complex'`) | `24.4 ms` |
| **FFmpeg 9.0.1** (Local macOS Homebrew) | **NO** *(removed in FFmpeg 8/9)* | **FAILS** (`rc=8`, `Unrecognized option 'filter_complex_script'`) | **OK** (`rc=0`) | `26.2 ms` |

**Mandatory Architectural Requirement for Part 4:**
- Passing filtergraphs via a temporary script file is mandatory (eliminates `ARG_MAX` limits), **but hardcoding `-filter_complex_script` alone will crash every local macOS FFmpeg 9.0.1 test run (`T4`, `T6`, `test_fs036`, and new Part 4 tests), while hardcoding `-/filter_complex` alone will crash Colab FFmpeg 6.1.1 (`T5` and live Colab runs)!**
- Solution: Probe the active `ffmpeg` binary (`subprocess.run(["ffmpeg", "-h", "long"], ...)` — **do NOT use an unkeyed process-global boolean cache**, because `test_fs038_part3_audio_mastering.py` dynamically mutates `os.environ["PATH"]` via `_prepend_path(...)` between FFmpeg 9.0.1 in `T4` and FFmpeg 6.1.1 in `T5`!). Select `"-filter_complex_script"` when `"-filter_complex_script"` is present in `-h long` output (FFmpeg 6.x/7.x, including Colab FFmpeg 6.1.1), and `"-/filter_complex"` otherwise (FFmpeg 8.x/9.x).
- Note: Verified that `test_fs038_part3_audio_mastering.py` T5 (`ff61_threads13_bin/ffmpeg`) and T6 (`_make_fault_ffmpeg_shim`) both pass `["ffmpeg", "-h", "long"]` cleanly through to the underlying binary without interference.

### 3.2 CRITICAL EMPIRICAL FINDING #2: Intermediate Hierarchical Batch Container & Codec (`.mp4` + `flac` vs `.mkv`)
Empirically tested on **both** FFmpeg 6.1.1 and FFmpeg 9.0.1:
- **`.mkv` + `flac` / `pcm_s16le`:** `ffprobe` returns **`duration: None` (`N/A`)** on BOTH video and audio streams (`streams={'video': ('h264', None), 'audio': ('flac', None)}`) — breaks per-stream duration probing and intermediate A/V parity gating!
- **`.mp4` + `-c:v libx264 -pix_fmt yuv420p -crf <min(video_crf, 12.0)> -r <fps> -c:a flac -ar 48000 -ac 2`:**
  - Succeeds cleanly on **both** FFmpeg 6.1.1 and FFmpeg 9.0.1 with **zero `-strict` flags**.
  - `ffprobe` returns exact per-stream durations (`video: '1.000000'`, `audio: '1.000000'`).
  - Preserves **100% lossless 48 kHz stereo audio** with **zero AAC encoder priming/padding drift** across hierarchical levels, enabling strict `|a_dur - v_dur| <= 0.10s` validation on every intermediate batch!

### 3.3 Exact Inter-Batch Audio Crossfade Mathematical Identity (`> 32` Segments)
In the existing single-pass stitcher (`Engine Cell[6]` L588–634, `Batch Cell[5]` L2113–2159):
- For every non-last segment `i < N - 1`: audio is trimmed to `dur_i`, receives a `0.05s` tail fade-out (`st=max(0, dur_i - 0.05)`), is padded with `xfade_sec` (`0.15s`) of silence (`target_dur = dur_i + xfade_sec`), and joins segment `i+1` via `acrossfade=d=xfade_sec:c1=tri:c2=tri`.
- For the last segment `N - 1`: no tail fade-out, `target_dur = dur_{N-1}`.
- Total audio duration equals exact `sum(dur_i) = total_video_dur`.
- **Under hierarchical batching (batches of `<= 24` segments, while `len(active_paths) > 32`):**
  - Each intermediate batch of `B <= 24` segments applies the exact same video normalize+`concat` and audio normalize+`acrossfade` **only across the `B - 1` intra-batch boundaries** (with **NO** trailing `0.05s` fade-out on the batch's last segment `B - 1`, **NO** music bed, **NO** watermark, **NO** `alimiter`).
  - When the resulting intermediate batch `.mp4` (exact duration `sum(dur_0..dur_{B-1})`) enters the next stage as segment `k` (`k < M - 1`), the next stage naturally applies the `0.05s` tail fade-out + `xfade_sec` pad + `acrossfade` across the inter-batch seam to batch `k + 1`!
  - Thus **all `N - 1` original segment cuts receive identical `0.05s` fade + `0.15s` triangular `acrossfade` treatment**, total duration remains exact `sum(clip_v_durs)`, and music bed + ducking + watermark + single `alimiter=limit=0.95:level=false` run **strictly once** in the final pass (`<= 32` inputs).
  - For CRT watermark generation (`_wm_generate_bundle`), using the original last segment (`clip_paths[-1]`, `clip_v_durs[-1]`) avoids seeking across a multi-minute intermediate batch file while `total_video_dur = sum(active_v_durs)` anchors the final filtergraph to the exact final-pass video sum.

---

## 4. Existing Modules, Functions & Exact Contracts to Reuse / Preserve

### 4.1 Functions to Reuse (Untouched)
| File / Cell | Symbol & Signature | Notes |
|---|---|---|
| Engine Cell[6] L25 / Batch Cell[1] L1059 | `_wm_extract_config(manifest)` *(Engine)* / `_wm_extract_config(manifest, *, fallback_enabled=True)` *(Batch)* | **Different signatures!** Preserve each notebook's existing call site verbatim. |
| Engine Cell[6] L231 / Batch Cell[1] L1264 | `_wm_generate_bundle(width, height, fps, total_dur, tail_video, tail_seek_sec, logo_path, work_dir, window_sec)` | Reuse unchanged. |
| Engine Cell[6] L428 / Batch Cell[5] L655 | `_probe_media_info(path: str) -> dict` | Returns `duration`, `video_duration`, `audio_duration`, `bit_rate`, `video`, `audio`, `has_audio`. Reuse unchanged. |
| Batch Cell[5] L287 | `partition_episode_render_segments(clips, *, default_frames=124, allow_legacy_overlap=True) -> list[dict]` | Already supports unlimited `1..N`, `format_clip_index_token` (`1..99` + `>= 100`), and `allow_legacy_overlap=True` (needed by `test_fs038_part3` T5 legacy `overlap_frames: 22` manifest!). Reuse inside Batch `_resolve_episode_segment_paths` after integer-index sorting. |

### 4.2 Exact Existing Signatures & Return Schemas to Preserve
- **Engine Cell[6]:**
  - `_resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]`
  - `stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, studio_root: str | None = None) -> dict`
  - Existing return keys (preserve all): `"ok"`, `"master_path"`, `"clip_count"` (logical clips `1..N`), `"segment_count"` (logical segments BEFORE hierarchical batching!), `"duration_sec"`, `"video_duration_sec"`, `"audio_duration_sec"`, `"av_duration_delta_sec"`, `"music_mixed"`, `"watermark_applied"`, `"watermark_duration_sec"`, `"elapsed_sec"`.
- **Batch Cell[5]:**
  - `_resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]`
  - `stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, watermark_override: bool | None = None) -> dict`
  - Existing return keys (preserve all): `"master_path"`, `"duration_sec"`, `"video_duration_sec"`, `"audio_duration_sec"`, `"av_duration_delta_sec"`, `"music_mixed"`, `"watermark_applied"`, `"elapsed_sec"` (additive `"clip_count"` / `"segment_count"` safe if desired).

---

## 5. Required Code Edits, Callers & Test Harness Interactions

### 5.1 Required Edits in Target Notebooks (ONLY 2 Production Files)

1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb` (`Cell[6]` ONLY):**
   - **Line 1 title:** Replace `(1..24 Clips, ...)` with `(1..N Clips, ...)` (removes stale `1..24` copy).
   - **`_resolve_episode_segment_paths(episode_dir, episode)` (L471–495):**
     - Format indices cleanly (`1..99` -> `01..99`, `>= 100` -> `100`, `105`, matching Part 1 & Part 3 `format_clip_index_token`).
     - Validate every `clip_index` is a positive integer `>= 1` (reject `bool`, non-int, `< 1`, duplicate `clip_index`).
     - Sort `clips_list` strictly by integer `clip_index` BEFORE grouping contiguous chains (guarantees `clip_20.mp4` < `clip_99.mp4` < `clip_100.mp4` even if `episode["clips"]` is unsorted; never uses directory/glob sorting).
     - Fail fast (`ValueError("INVALID_CHAIN_ON_FIRST_CLIP: ...")`) if the first ordered clip sets `chain_from_previous=True`.
     - Continue allowing already-rendered legacy `overlap_frames: 22` manifests to resolve their `chain_<SS>_to_<EE>.mp4` path cleanly (required by EC-03 & `test_fs038_part3` T5).
   - **`stitch_episode_with_music_bed(...)` (L498–764):**
     - Remove `<= 24` cap at L507–508: replace `if not (1 <= raw_clip_count <= 24):` with `if raw_clip_count < 1:` (and guard `if clip_count < 1:` after segment resolution).
     - Keep helper functions/constants **nested inside `stitch_episode_with_music_bed`** (or with local `import tempfile`, `import shutil`) — **CRITICAL** for AST-extraction compatibility with BOTH `tests/test_fs036_long_clips_keyframes_chaining.py` and `tests/test_fs038_part3_audio_mastering.py` (see §5.2 below!).
     - Probe active `ffmpeg` binary (`-h long`) to select `-filter_complex_script` (FFmpeg 6.1.1 / Colab) or `-/filter_complex` (FFmpeg 9.0.1 / local macOS), writing every filtergraph to a temp script file inside a managed temp directory cleaned up in `finally:`. Zero raw inline `-filter_complex` CLI arguments!
     - Implement bounded hierarchical batching when `len(clip_paths) > 32`: reduce in batches of `<= 24` segments per intermediate `.mp4` (`libx264` + lossless `flac` 48 kHz stereo, file-backed filtergraph script, per-batch `ffprobe` & `<= 0.10s` A/V parity gate) until `len(active_paths) <= 32`, cleaning up all temporary batch files in `finally:`.
     - Preserve **100% of FS-038 Part 3 audio mastering invariants** in the final mastering pass: zero `amix`, `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`, exact `[mduck]` post-`sidechaincompress` `apad` block matching `test_fs038_part3` T1 regex, strictly ONE `alimiter=limit=0.95:level=false`, `tmp_master = master_path + ".part.mp4"`, fail-fast `<= 0.10s` A/V parity gate, and atomic `os.replace`.

2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb` (`Cell[5]` stitcher section ONLY, L2017–2275):**
   - **`_resolve_episode_segment_paths(episode_dir, episode)` (L2017–2023):**
     - Same strict numeric validation + integer `clip_index` sorting (rejecting `bool`, `< 1`, duplicates) BEFORE delegating to `partition_episode_render_segments(ordered_clips)` (and for empty `clips_list`, validating positive `clip_count` and formatting `clip_{i:02d}.mp4`).
   - **`stitch_episode_with_music_bed(...)` (L2026–2275):**
     - Add fail-fast `raw_clip_count < 1` / `clip_count < 1` guard and file-existence check before `_probe_media_info` (matching Engine).
     - Apply the exact same local-scoped `-filter_complex_script` / `-/filter_complex` file-backed filtergraph invocation, bounded hierarchical batching (`> 32` segments in batches of `<= 24` using `.mp4` + lossless `flac`), temp cleanup in `finally:`, and FS-038 Part 3 audio mastering / T1 regex / `.part.mp4` parity gate preservation.
     - **Ensure ZERO forbidden tokens** from `tests/test_fs042_part3_colab_relay_engine.py` T1 appear anywhere in `Batch Cell[5]` (no `"1..24"`, `"amix"`, `"MAX_CHAIN_RUN_FRAMES"`, `"/free"`, `"free_memory"`, `"unload_models"`, `"VAEDecodeAudio"`, `"MiniMaxH3ContextWindows"`, `"INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN"`, `"or 80.0"`).

### 5.2 Upstream Callers & Downstream Test Consumers (CRITICAL CONTRACTS)

| Consumer File | Exact Lines | Contract / Impact on Part 4 |
|---|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` Cell[6] | L767–772 | Direct caller `ASSEMBLY = stitch_episode_with_music_bed(ACTIVE_EPISODE_DIR, ACTIVE_EPISODE, music_path=RESOLVED_MUSIC_PATH, studio_root=None)`. Reads `ASSEMBLY["master_path"]`, `ASSEMBLY["watermark_applied"]`, `ASSEMBLY["duration_sec"]`, `ASSEMBLY["music_mixed"]`. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell[5] | L2874–2879 | FIFO drain caller `assembly = stitch_episode_with_music_bed(str(job_work_dir), episode_doc, music_path=resolved_music_path, watermark_override=job_doc.get("watermark_enabled"))`. Reads `assembly["master_path"]`, `assembly["watermark_applied"]`. |
| **`tests/test_fs038_part3_audio_mastering.py`** | **L420–477 (T1), L595–629 (T4), L851–930 (T5), L941–1043 (T6)** | **MUST BE UPDATED (minimal harness fix in `_build_stitch_ns`):**<br>1. `_capturing_run` (L598–601) currently only checks `"-filter_complex" in cmd`. Must also recognize `"-filter_complex_script"` and `"-/filter_complex"` and read the script file contents into `captured_filters` before FFmpeg returns / temp cleanup runs!<br>2. **T1 Static Regex (L467–476):** Extracts ONLY `stitch_episode_with_music_bed` source and asserts `"apre_wm"`, NOT `"amix_pre_wm"`, `"sidechaincompress=threshold=0.05"`, AND exact 3-line regex `sidechaincompress=[^\n]+\n\s+f"aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"\n\s+f"apad=whole_dur=\{total_video_dur:\.6f\},atrim=0:\{total_video_dur:\.6f\},asetpts=PTS-STARTPTS\[mduck\]"`. **Keep those exact 3 lines with local variable `total_video_dur` directly inside `stitch_episode_with_music_bed`!**<br>3. **T1 File-Wide Audits (L420–465):** Exact cell counts (`engine=7, batch=6`), zero case-insensitive `amix`, every `alimiter=...` has `:level=false`, `_apply_platodoom_watermark_standalone` 100% byte-identical across all 5 notebooks.<br>4. **T4/T5/T6 Fixed AST Extraction (L608–618):** Extracts ONLY `["_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` (+ Batch partition symbols). Any new Part 4 helper logic/constants MUST be nested inside `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` (not required top-level cell defs) so T4/T5/T6 never hit `NameError`.<br>5. **T5 Legacy `22f` Manifest (L872, L915):** Expects `chain_01_to_02.mp4` with `overlap_frames: 22` to resolve and stitch cleanly.<br>6. **T6 Fault Shim (L941–963):** Intercepts `args[-1].endswith(".part.mp4")`. Final output temp MUST remain `master_path + ".part.mp4"`. |
| **`tests/test_fs036_long_clips_keyframes_chaining.py`** | **L91–160, L1418–1470** | **CRITICAL AST-EXTRACTION TRAP:** Extracts ONLY `["_wm_extract_config", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` (Engine) and `["resolve_clip_continuation_nb", "partition_episode_render_segments", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` (Batch) into an isolated namespace that does **NOT** include `tempfile` or `_wm_tempfile` or `_wm_shutil`! Therefore `stitch_episode_with_music_bed` MUST perform local `import tempfile` and `import shutil` inside the function body before creating filter-script / hierarchical batch temp dirs so `test_fs036` passes untouched! |
| `tests/test_fs038_part2_colab_graphs.py` | L939–951 | Asserts `def stitch_episode_with_music_bed(` exists in Engine Cell[6] and Batch Cell[5]. Preserved automatically. |
| `tests/test_fs042_part3_colab_relay_engine.py` | L430–475 | Asserts cell counts (`engine=7, batch=6`), empty cell `outputs == []` on all code cells, valid JSON/AST, zero secrets, and zero forbidden tokens (including `"1..24"` and `"amix"`) in Batch Cell[5]. |
| **New Part 4 Verification Suite (Missing — To Create):** `tests/test_fs042_part4_scalable_episode_stitch.py` | New file | Must verify FS-042 §3.2 #4, §4.2, EC-10, EC-12, §7 #2 across BOTH Engine Cell[6] and Batch Cell[5]: (1) removal of `1..24` cap (`25`, `40`, `105` clips), (2) `105`-clip numeric index resolution (`clip_01..clip_99, clip_100..clip_105` and `chain_98_to_105.mp4`, including unsorted manifest inputs and EC-12 mixed `[clip_01, chain_02_to_06, clip_07, chain_08_to_15]`), (3) file-backed filtergraph script invocation (zero inline `-filter_complex`, verified on both local FFmpeg 9.0.1 `-/filter_complex` and host FFmpeg 6.1.1 `-filter_complex_script` with `-threads 13`), (4) live bounded hierarchical batching on `> 32` unchained segments (e.g. `35` and `50` / `105` synthetic segments) confirming max FFmpeg inputs per pass `<= 32` (batch `<= 24`), exact video/audio duration parity `<= 0.10s`, zero `amix`, single `alimiter=limit=0.95:level=false`, music ducking + watermark preservation, and zero leaked temp files/dirs on success and error paths. |
