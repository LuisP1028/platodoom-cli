# Implementation Blueprint (Auto-Bridged Stage 2 for FS-042 Part 4 Run `20261227T033427-413-aikg`)

## FS-042 PART 4 OF 4 Governance, Scalable FFmpeg Assembly Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Empirically execute real `ffmpeg`/`ffprobe` verification on multi-segment and `> 32` segment episodes — never trust synthetic filtergraph string checks alone.
- **STRICT PART 4 SCOPE ONLY (Builds on Merged Parts 1, 2 & 3):**
  - **IN SCOPE (ONLY Cell 6 `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` in `notebooks/MiniMax_H3_Episode_Engine.ipynb` AND `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` in `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 5):**
    1. **Remove `1..24` Cap & Enforce Strict Integer `clip_index` Segment Resolution (§3.2 #4, §4.2, EC-10, EC-12):**
       - Remove `if not (1 <= raw_clip_count <= 24)` in `MiniMax_H3_Episode_Engine.ipynb` Cell 6 (and update Cell 6 title/comments from `1..24 Clips` to `1..N Clips`) so `stitch_episode_with_music_bed` accepts any `clip_count >= 1` and any `segment_count >= 1`.
       - Ensure `_resolve_episode_segment_paths` in BOTH notebooks resolves segment paths strictly in ordered integer `clip_index` sequence from `episode.json` (never lexicographic directory sorting — preventing `clip_100.mp4` from sorting ahead of `clip_20.mp4`), matching exact checkpoint naming (`clip_01.mp4..clip_99.mp4`, `clip_100.mp4..`, `chain_02_to_06.mp4`, `chain_98_to_105.mp4`).
    2. **`-filter_complex_script` Execution (Eliminate OS `ARG_MAX` Failures — §3.2 #4, EC-10):**
       - Write every generated FFmpeg filtergraph inside `stitch_episode_with_music_bed` (in BOTH Engine and Batch notebooks) to a temporary script file and invoke FFmpeg with **`-filter_complex_script <temp_file>`** instead of raw CLI `-filter_complex <string>`, cleaning up the temporary script file in a `finally:` block.
    3. **Bounded Hierarchical Batch Stitching for `> 32` Unchained Segments (Eliminate `ulimit -n` Failures — §3.2 #4, EC-10, EC-12):**
       - When `len(clip_paths) > 32`, stitch segments hierarchically in bounded groups of `<= 24` segments (using visually lossless intermediate video + lossless PCM/FLAC or high-quality intermediate audio with exact `0.15s` audio crossfades across unchained boundaries, cleaning up intermediate batch files in `finally:`) until `<= 24` grouped intermediates remain, then execute the final music-bed ducking, CRT watermarking, single unity-gain limiter, and A/V parity gate cleanly on the reduced final stage.
       - For `len(clip_paths) <= 32`, keep the direct single-stage `-filter_complex_script` mastering pass fast and clean (zero unnecessary intermediate re-encodes).
    4. **100% Preservation of FS-038 Part 3 Lossless FFmpeg 6.1.1 Mastering Invariants (§3.2 #4, §7 #2):**
       - ZERO `amix` filters anywhere in either notebook.
       - Deterministic stereo `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3` for music-bed and watermark-SFX summing.
       - Exact duration alignment (`apad=whole_dur=...`, `atrim=0:...`, `asetpts=PTS-STARTPTS`) on `[abase]` and on `[mduck]` immediately after `sidechaincompress`.
       - Single `alimiter=limit=0.95:level=false` applied ONCE at final `[aout]`.
       - Fail-fast post-encode `ffprobe` A/V duration parity gate (`|audio_dur - video_dur| <= 0.10s`) before atomic replace or GCS upload.
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT touch Cells 1–5 of `MiniMax_H3_Episode_Engine.ipynb`, Cells 1–4 or the Choice A relay graph / FIFO drain loop of `MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `platodoom/watermark.py`, any `platodoom/*.py` files, `web/`, `bin/`, existing `.sandcastle/scan-plan-implement-fs003..041*.mts`, `.sandcastle/scan-plan-implement-fs042-part{1,2,3}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 4 notebook assembly edits and verification suites.
- **Runtime Verification Hygiene:** Validate both edited `.ipynb` files parse as valid JSON and every code cell compiles via Python `ast.parse`; assert ZERO `amix` occurrences remain; write and execute `tests/test_fs042_part4_scalable_episode_assembly.py` extracting and running the REAL `_resolve_episode_segment_paths` and `stitch_episode_with_music_bed` from BOTH `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` to prove: (1) `105`-clip episode (mixed chains + unchained clips including `clip_01..clip_99`, `clip_100..clip_105`) resolves strictly in integer order `1..105` (no `clip_100` before `clip_20`); (2) `-filter_complex_script` is used (NOT raw `-filter_complex` CLI arg) and temp script files are cleaned up; (3) real local `ffmpeg`/`ffprobe` execution on a **`36`-segment (`> 32`)** episode triggers hierarchical batching (`<= 24` per group), preserves exact segment ordering, runs with music bed + CRT watermark, contains ZERO `amix`, passes `|audio_dur - video_dur| <= 0.10s`, cleans intermediate batch files, and ALSO passes against FFmpeg 6.1.1 `-threads 13` if available on the host; AND re-run `tests/test_fs038_part3_audio_mastering.py` plus `tests/test_fs042_part{1,2,3}_*.py` with zero regressions.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_042.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T033427-413-aikg/refined-specification.md`, `wayfinder/20261227T033427-413-aikg/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T033427-413-aikg/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Contracts & Execution DAG — FS-042 Part 4 of 4 (Scalable `1..N` Final Episode FFmpeg Assembly)

**Run ID:** `20261227T033427-413-aikg`  
**Stage 2 Author:** `architecture-planner` (sole active Stage 2 planner)  
**Stage 3 Target Owner:** `architecture-implementer` (sole active Stage 3 implementer — zero parallel merge-collision risk)  
**Authoritative Glossary (`LANGUAGE.md`):** Strictly aligned with `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`.  
**Scope Lock:** `functional_specification_042.md` **§3.2 #4, §4.2, EC-10, EC-12, §7 #2 ONLY** — building cleanly on merged FS-042 Parts 1, 2, and 3.

---

## 1. Strict Scope & File Ownership Matrix

### 1.1 Permitted File Edits (4 Files Total)

| File | Scope Inside File | Purpose |
|---|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | **`Cell[6]` ONLY:** Line 1 title, `_resolve_episode_segment_paths` (L471–495), `stitch_episode_with_music_bed` (L498–764) | Remove `<= 24` cap, enforce integer `clip_index` resolution, file-backed FFmpeg filtergraph execution, bounded hierarchical batching (`> 32` segments in groups of `<= 24`), preserve FS-038 Part 3 mastering |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | **`Cell[5]` stitcher section ONLY:** `_resolve_episode_segment_paths` (L2017–2023), `stitch_episode_with_music_bed` (L2026–2275) | Same scalable `1..N` resolution, file-backed filtergraph execution, bounded hierarchical batching (`> 32` segments in groups of `<= 24`), fail-fast input checks, and FS-038 Part 3 mastering preservation |
| `tests/test_fs038_part3_audio_mastering.py` | **`_build_stitch_ns._capturing_run` ONLY (L598–601)** | Extend 4-line FFmpeg argv capture proxy to read filtergraph script files passed via `-filter_complex_script` and `-/filter_complex` (zero weakened assertions) |
| `tests/test_fs042_part4_scalable_episode_assembly.py` | **New file** | Comprehensive real-`ffmpeg`/real-`ffprobe` Part 4 verification suite (`T1..T6`) across Engine Cell[6] & Batch Cell[5] on both local FFmpeg 9.0.1 and Colab-parity FFmpeg 6.1.1 (`-threads 13`) |

### 1.2 Hard Do-Not-Touch Boundaries (Enforced by Existing Regression Suites)
- `notebooks/MiniMax_H3_Episode_Engine.ipynb`: **DO NOT TOUCH** Cells `0–5`, `Cell[6]` L13–425 (`_apply_platodoom_watermark_standalone` MUST stay 100% byte-identical across all 5 notebooks — `test_fs038_part3` T1), `Cell[6]` L428–468 (`_probe_media_info`), or `Cell[6]` L767–804 (caller, `package_and_publish_web_delivery`, preview). Preserve exact `7` cells and `"outputs": []` on all code cells.
- `notebooks/MiniMax_H3_Episode_Batch.ipynb`: **DO NOT TOUCH** Cells `0–4`, `Cell[5]` L1–2015 (Part 3 Choice A relay engine, `format_clip_index_token`, `partition_episode_render_segments`, `_probe_media_info`, `resolve_relay_chain_execution_plan`), or `Cell[5]` L2278–2971 (FIFO drain loop, caller at L2874–2879, heartbeat, web delivery, `runtime.unassign()`). Preserve exact `6` cells and `"outputs": []` on all code cells.
- **DO NOT TOUCH:** `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `platodoom/*.py`, `web/`, `bin/`, `.sandcastle/*`.

---

## 2. First-Principles Physical Modeling & Empirical Grounding

Every architectural decision below was empirically probed on this host against **both** local macOS **FFmpeg 9.0.1** (`/opt/homebrew/bin/ffmpeg`) and Colab Ubuntu 24.04 parity **FFmpeg 6.1.1** (`/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/scratch/agent5_audio/ff61_env/bin/ffmpeg`):

### 2.1 Empirical Constraint #1 — Adaptive File-Backed Filtergraph Flag (`-filter_complex_script` vs `-/filter_complex`)
Passing filtergraphs via a temporary `.ffscript` file eliminates OS `ARG_MAX` / `MAX_ARG_STRLEN` (`128 KiB` per argument on Linux) limits completely, **but FFmpeg 8/9 removed `-filter_complex_script` upstream**:

| Runtime Binary | `ffmpeg -h long` contains `-filter_complex_script`? | `-filter_complex_script <file>` | `-/filter_complex <file>` | Probe Cost |
|---|---|---|---|---|
| **FFmpeg 6.1.1** (Colab Ubuntu 24.04 & host `FF61_BIN`) | **YES** | **PASS (`rc=0`)** | **FAIL (`rc=8`, `Unrecognized option '/filter_complex'`)** | `~25–100 ms` |
| **FFmpeg 9.0.1** (Local macOS Homebrew) | **NO** | **FAIL (`rc=8`, `Unrecognized option 'filter_complex_script'`)** | **PASS (`rc=0`)** | `~26–45 ms` |

**Architectural Decision:**
- Never pass raw inline `-filter_complex <graph_string>` CLI arguments in `stitch_episode_with_music_bed`.
- Probe the active `ffmpeg` binary **once per `stitch_episode_with_music_bed(...)` invocation** via `subprocess.run(["ffmpeg", "-h", "long"], capture_output=True, text=True, check=False)`.
  - Fail fast with `RuntimeError` if `returncode != 0` (never silently degrade to raw inline `-filter_complex`).
  - Select `"-filter_complex_script"` when `"-filter_complex_script"` appears in `stdout + stderr` (FFmpeg 6.x/7.x, including production Colab FFmpeg 6.1.1 and local `FF61_BIN` parity runs); otherwise select `"-/filter_complex"` (FFmpeg 8.x/9.x, local macOS Homebrew).
- **NO process-global boolean cache:** `tests/test_fs038_part3_audio_mastering.py` dynamically mutates `os.environ["PATH"]` between FFmpeg 9.0.1 (`T4`, `T6`) and FFmpeg 6.1.1 (`T5`) within a single Python process. Probing once per `stitch_episode_with_music_bed` call costs `< 100 ms` and is 100% immune to `PATH` swaps.

### 2.2 Empirical Constraint #2 — Intermediate Hierarchical Batch Container & Codec (`.mp4` + `libx264` + Lossless `flac`)
Empirically verified on both FFmpeg 6.1.1 and FFmpeg 9.0.1:
- **`.mkv` + `flac`/`pcm_s16le` (REJECTED):** `ffprobe` returns `duration: None` (`N/A`) on BOTH video and audio streams — breaks per-stream duration probing and intermediate A/V parity gating.
- **`.mp4` + `-c:v libx264 -pix_fmt yuv420p -preset veryfast -crf <min(video_crf, 12.0)> -r <fps> -c:a flac -ar 48000 -ac 2` (SELECTED):**
  - Succeeds cleanly on both FFmpeg 6.1.1 and FFmpeg 9.0.1 with zero `-strict` flags.
  - Encodes 24-bit (`s32`) **100% lossless 48 kHz stereo FLAC** with **zero AAC encoder priming/padding samples**, yielding exact `0.000000s` inter-stage A/V drift.
  - Live benchmark (36× `1.0s` mixed audio+silent segments -> `[24, 12]` Pass 1 -> Final AAC Pass 2):
    - **FFmpeg 9.0.1 (`-/filter_complex`):** Pass 1 = `0.34s`, Pass 2 = `0.66s`, `b0=24.000000s/24.000000s`, `b1=12.000000s/12.000000s`, Final = `36.000000s / 36.000000s` (**delta = `0.000000s`**).
    - **FFmpeg 6.1.1 (`-filter_complex_script`):** Pass 1 = `0.51s`, Pass 2 = `0.71s`, `b0=24.000000s/24.000000s`, `b1=12.000000s/12.000000s`, Final = `36.000000s / 36.000000s` (**delta = `0.000000s`**).

### 2.3 Exact Mathematical Identity of Inter-Batch Audio Crossfading (`> 32` Segments)
In the single-stage stitcher across `K` ordered segments with durations `d_0 .. d_{K-1}` and `xfade_sec ∈ [0.10, 0.20]` (default `0.15s`):
- Each non-last segment `i < K - 1` trims audio to `d_i`, applies a `0.05s` tail fade-out (`st = max(0, d_i - 0.05)`), pads silence to `d_i + xfade_sec`, and joins `i + 1` via `acrossfade=d=xfade_sec:c1=tri:c2=tri` (fading `i+1` in linearly from `0 -> 1` over `[0, xfade_sec]` against `i`'s silence pad).
- The last segment `i = K - 1` receives **no** tail fade-out and **no** `+ xfade_sec` silence pad. Total duration equals `sum(d_0..d_{K-1})`.
- **Proof of Hierarchical Equivalence:**
  - In an intermediate batch `B` (`2 <= B <= 24`), segments `0 .. B-2` receive the exact intra-batch fade-out + `acrossfade`, while segment `B-1` is emitted untouched through its full duration (`is_last = True`, zero tail fade-out, zero trailing silence) into lossless 48 kHz stereo FLAC.
  - The next batch starts with segment `B` untouched at `t = 0.0` (zero opening fade-in).
  - When `[batch_0, batch_1, ...]` enter the next stage (or Final Mastering Pass), `batch_0` is now `not is_last`, so the stitcher applies the exact `0.05s` fade-out to `batch_0`'s tail (i.e., the exact final `0.05s` of original segment `B-1`) + `xfade_sec` silence pad + `acrossfade=d=xfade_sec:c1=tri:c2=tri` into `batch_1`'s start (i.e., original segment `B`).
  - Therefore **all `N - 1` original segment boundaries receive mathematically identical crossfading**, total video/audio duration stays exact `sum(d_i)`, and music bed + sidechain ducking + CRT watermark + single `alimiter=limit=0.95:level=false` run **strictly once** in the final pass.

### 2.4 Complexity & Resource Budget Model (`N = 1..1,000+` Segments)

| Logical Segments `N` | Execution Mode | Stage 1 Batches | Stage 2 Batches | Final Pass Inputs (`segs + music + 3 WM`) | Max Open Media Inputs / Pass | Max CLI `argv` Length | Temp Disk Footprint |
|---:|---|---|---|---|---:|---:|---|
| `1..32` | Direct single-stage | — | — | `N + 4 <= 36` | `36` (`<< ulimit -n 1024`) | `< 4 KiB` (`O(1)`) | `0` intermediate MP4s |
| `36` | 1-stage hierarchical | `[24, 12]` | — | `2 + 4 = 6` | `24` | `< 3 KiB` (`O(1)`) | `~1×` episode (purged in `finally:`) |
| `49` | 1-stage hierarchical | `[24, 24, 1*]` (*singleton pass-through) | — | `3 + 4 = 7` | `24` | `< 3 KiB` (`O(1)`) | `~1×` episode |
| `105` | 1-stage hierarchical | `[24, 24, 24, 24, 9]` | — | `5 + 4 = 9` | `24` | `< 3 KiB` (`O(1)`) | `~1×` episode |
| `576` | 1-stage hierarchical | `24 × [24]` | — | `24 + 4 = 28` | `28` | `< 3 KiB` (`O(1)`) | `~1×` episode |
| `600` | 2-stage hierarchical | `25 × [24]` | `[24, 1*]` | `2 + 4 = 6` | `24` | `< 3 KiB` (`O(1)`) | `<= 1.05×` (prior stage purged immediately) |
| `1,000` | 2-stage hierarchical | `41×[24] + [16]` | `[24, 18]` | `2 + 4 = 6` | `24` | `< 3 KiB` (`O(1)`) | `<= 1.05×` (prior stage purged immediately) |

- **Trigger & Convergence Rule:**
  - `MAX_DIRECT_STITCH_SEGMENTS = 32`
  - `HIERARCHICAL_BATCH_SIZE = 24`
  - Enter reduction **ONLY** when initial `len(clip_paths) > 32`.
  - Loop `while len(active_paths) > HIERARCHICAL_BATCH_SIZE:` chunking `active_paths` in slices of `<= 24`:
    - If a trailing slice has `len(group) == 1` (e.g., `N = 49` -> `[24, 24, 1]` or `N = 600` Stage 2 -> `[24, 1]`): **pass through untouched** (`next_paths.append(group_paths[0])`, preserving `has_audio` and avoiding wasted re-encode).
    - Otherwise stitch the `2..24` inputs via file-backed script into `stage{stage:02d}_batch{bi:03d}.mp4`, validate with `_probe_media_info` + `|a_dur - v_dur| <= 0.10s`, and append to `next_paths`.
    - Upon finishing stage `s`, unlink any previous-stage temp batch files strictly located inside `stitch_tmp_dir` (never touching original files in `episode_dir` or passed-through files still referenced by `next_paths`).
  - Guaranteed termination in `ceil(log_24(N))` stages with final `len(active_paths) <= 24` (or `<= 32` in direct mode).

---

## 3. System Architecture, Dataflow & Critical Integration Invariants

### 3.1 End-to-End Runtime Dataflow

```
Upstream Part 1 / Part 3 Outputs in <episode_dir>
  • Unchained clip i         -> clip_<i:02d>.mp4        (clip_01..clip_99, clip_100..clip_N)
  • Contiguous chain s..e    -> chain_<s:02d>_to_<e:02d>.mp4 (e.g. chain_02_to_06, chain_98_to_105)
                                        │
                                        ▼
[1] _resolve_episode_segment_paths(episode_dir, episode)
    • Strict validation: clip_index is positive int >= 1 (no bool/0/negative/duplicate/non-dict)
    • Sort strictly by integer clip_index ascending (NEVER lexicographic glob / listdir order)
    • Reject chain_from_previous=True on first ordered clip (INVALID_CHAIN_ON_FIRST_CLIP)
    • Reject non-contiguous chained clip_index != prev_idx + 1 (INVALID_CLIP_INDEX)
    • Group contiguous chains -> ordered list[str] of exact checkpoint paths (1..N)
                                        │
                                        ▼
[2] Preflight Validation & Media Probing (Fail-Fast Before Creating Temp Dir / Running FFmpeg)
    • Validate raw_clip_count >= 1 (no <= 24 cap, reject bool/non-int/< 1) and len(clip_paths) >= 1
    • For each segment path: check isfile & size > 1024 B -> _probe_media_info(cp) -> video & dur > 0.1s
    • Extract video_spec, music mix_config, watermark config & logo path (if wm_enabled, fail fast if logo missing/empty)
    • Probe active ffmpeg binary once -> filter_script_flag ∈ {"-filter_complex_script", "-/filter_complex"}
                                        │
                                        ▼
[3] Managed Temporary Workspace: stitch_tmp_dir = _st_tempfile.mkdtemp(prefix="platodoom_ep_stitch_")
    (ALL scripts, intermediate batch MP4s, and wm/ subdir live inside stitch_tmp_dir; purged in `finally:`)
                                        │
                  ┌─────────────────────┴─────────────────────┐
                  │ len(clip_paths) <= 32                     │ len(clip_paths) > 32
                  │ (Direct Single-Stage Mode)                │ (Bounded Hierarchical Mode)
                  ▼                                           ▼
     active_* = original clip_*                 while len(active_paths) > 24:
     hierarchical_used = False                    For each group of <= 24 segments:
     hierarchical_stages = 0                        • len == 1 -> pass through untouched
                                                    • len >= 2 -> write filter_sXX_bYYY.ffscript
                                                      -> ffmpeg [filter_script_flag, script]
                                                      -> stageXX_batchYYY.mp4 (libx264 crf<=12 + flac 48k stereo)
                                                      -> _probe_media_info + fail-fast |a-v| <= 0.10s gate
                                                  Purge obsolete prior-stage temp MP4s inside stitch_tmp_dir
                                                  hierarchical_used = True; hierarchical_stages += 1
                  └─────────────────────┬─────────────────────┘
                                        │ active_paths (len <= 32 direct, <= 24 hierarchical)
                                        ▼
[4] Final Mastering Pass (Exact FS-038 Part 3 Invariants Preserved 100%)
    • total_video_dur = sum(active_v_durs)
    • If wm_enabled: generate CRT bundle in <stitch_tmp_dir>/wm using original clip_paths[-1] & clip_v_durs[-1]
      with total_dur=total_video_dur
    • Build video normalize + concat (+ optional CRT logo/shutdown overlays) -> [vout]
    • Build audio normalize + acrossfade (across active inputs) + exact duration pad/trim -> [adial]
    • Optional music bed (-stream_loop -1) + optional sidechaincompress + post-duck apad -> [mduck]
    • Lossless unity-gain amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3 (ZERO amix!)
    • Optional CRT shutdown SFX amerge+pan -> strictly ONE alimiter=limit=0.95:level=false -> [aout]
    • Write filtergraph to <stitch_tmp_dir>/filter_final.ffscript
    • Invoke ffmpeg with [filter_script_flag, script_path] -> master_<ep_id>.mp4.part.mp4
    • _probe_media_info(tmp_master) -> fail-fast video+audio & |out_a_dur - out_v_dur| <= 0.10s gate
    • Atomic os.replace(tmp_master, master_path) (on any exception: unlink tmp_master)
    • finally: _st_shutil.rmtree(stitch_tmp_dir, ignore_errors=True)
                                        │
                                        ▼
[5] Downstream Untouched Caller -> package_and_publish_web_delivery(...) -> {Web Delivery Packaging}
```

### 3.2 Mandatory Compatibility & Test-Harness Guardrails (CRITICAL — DO NOT VIOLATE)

1. **AST-Extraction Isolation Rule (`test_fs036` & `test_fs038_part3`):**
   - `tests/test_fs036_long_clips_keyframes_chaining.py` (L1420–1458) extracts ONLY `["_wm_extract_config", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` (Engine) and `["resolve_clip_continuation_nb", "partition_episode_render_segments", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` (Batch) into a minimal namespace that **DOES NOT contain `tempfile`, `_wm_tempfile`, or `_wm_shutil`**.
   - `tests/test_fs038_part3_audio_mastering.py` (L608–618) likewise extracts ONLY that fixed symbol list.
   - **MANDATORY RULE:**
     - **ZERO new top-level helper functions or constants required by `_resolve_episode_segment_paths` or `stitch_episode_with_music_bed`.** Nest ALL Part 4 constants and helper closures (`_resolve_filter_script_flag`, `_validate_av_parity`, `_build_concat_filter_parts`, `_run_intermediate_batch`, etc.) **inside** `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed`!
     - Perform **local `import tempfile as _st_tempfile` and `import shutil as _st_shutil`** directly inside `stitch_episode_with_music_bed` and use them for `stitch_tmp_dir`, `wm_tmp_dir`, and `finally:` cleanup (never relying on module-level `_wm_tempfile` or `_wm_shutil`).
2. **Exact `test_fs038_part3` T1 Static Source Regex (L467–476):**
   - `test_fs038_part3` T1 extracts the source of `stitch_episode_with_music_bed` in BOTH Engine and Batch and asserts:
     - `"apre_wm"` present, `"amix_pre_wm"` absent, `"sidechaincompress=threshold=0.05"` present,
     - The EXACT 3-line f-string match using local variable name `total_video_dur`:
       ```python
       f"[mbed][adial_sc]sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250,"
       f"aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
       f"apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[mduck]"
       ```
   - **Preserve those exact 3 lines verbatim** in both notebooks!
3. **Zero Forbidden Tokens Across Edited Cells (`test_fs038_part3` T1 & `test_fs042_part3` T1):**
   - **ZERO** case-insensitive occurrences of `amix` anywhere in either notebook (not even in comments or docstrings!).
   - **ZERO** occurrences of `"1..24"`, `"/free"`, `"free_memory"`, `"unload_models"`, `"VAEDecodeAudio"`, `"MiniMaxH3ContextWindows"`, `"MAX_CHAIN_RUN_FRAMES"`, `"INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN"`, `"or 80.0"` in Batch Cell[5] (and zero `"1..24"` in Engine Cell[6]).
   - Every occurrence of `alimiter=...` anywhere in either notebook MUST contain `:level=false` (never mention bare `alimiter=` in comments).
   - No escaped `pan=stereo\|` anywhere.
4. **Atomic `.part.mp4` Final Temp Output Contract (`test_fs038_part3` T6):**
   - Intermediate batch outputs inside `stitch_tmp_dir` MUST be named `stage{stage:02d}_batch{batch:03d}.mp4` (NEVER ending in `.part.mp4`).
   - The final mastering pass output MUST remain `tmp_master = master_path + ".part.mp4"` so T6's fault-injection shim intercepts ONLY the final encode and verifies fail-fast parity rejection + `.part.mp4` cleanup.

---

## 4. Discrete Modules & Function Responsibilities

### Module 1: `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`Cell[6]` ONLY)

#### 1A. Cell[6] Header (Line 1)
- Update `#@title 6. Automated FFmpeg Episode Assembly (1..24 Clips, 9:16 / 16:9 CRT Watermark) + GCS Web-Delivery Packaging & Feed Publish` -> `(1..N Clips, 9:16 / 16:9 CRT Watermark)`.

#### 1B. `_resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]` (L471–495)
- **Responsibility:** Deterministically resolve the exact ordered sequence of segment MP4 paths (`clip_<tok>.mp4` and `chain_<s_tok>_to_<e_tok>.mp4`) strictly from numeric `clip_index` in `episode` (`1..99` zero-padded to 2 digits, `>= 100` natural width, matching Part 1 `platodoom/channels.py` and Part 3 `format_clip_index_token`).
- **Inputs:**
  - `episode_dir: str` — local directory containing rendered segment MP4s.
  - `episode: dict` — manifest dictionary containing `clips: list[dict]` and/or `clip_count: int`.
- **Outputs:** `list[str]` — ordered absolute/joined paths to expected segment `.mp4` files (`len >= 1`).
- **Exact Logic & Fail-Fast Rules:**
  1. Extract `raw_clips = episode.get("clips")`. If `raw_clips` is empty/None:
     - Validate `raw_cnt = episode.get("clip_count")`: reject `bool`, non-`int`, or `< 1` with `ValueError("INVALID_CLIP_COUNT: ...")`.
     - Return `[os.path.join(episode_dir, f"clip_{i:02d}.mp4") for i in range(1, raw_cnt + 1)]`.
  2. Otherwise validate every element of `raw_clips`:
     - Must be a `dict` (else `ValueError("INVALID_CLIP_ENTRY: ...")`).
     - Resolve `raw_idx = cl.get("clip_index") if ("clip_index" in cl and cl.get("clip_index") is not None) else pos`.
     - Reject `isinstance(raw_idx, bool) or not isinstance(raw_idx, int) or raw_idx < 1` with `ValueError("INVALID_CLIP_INDEX: ...")`.
     - Reject duplicates (`raw_idx in seen_indices`) with `ValueError("INVALID_CLIP_INDEX: duplicate clip_index ...")`.
  3. Sort validated `(c_idx, cl)` pairs strictly by integer `c_idx` ascending (`ordered.sort(key=lambda item: item[0])`).
  4. Walk `ordered` to partition maximal contiguous chains:
     - If `pos == 1` and `bool(cl.get("chain_from_previous", False))`: raise `ValueError("INVALID_CHAIN_ON_FIRST_CLIP: ...")`.
     - If `bool(cl.get("chain_from_previous", False))`:
       - Verify `c_idx == prev_c_idx + 1`; otherwise raise `ValueError("INVALID_CLIP_INDEX: chained clip_index ... is not contiguous with ...")`.
       - Append `c_idx` to `cur_indices`.
     - Else flush `cur_indices` into `segs` and start `cur_indices = [c_idx]`.
     - Note: Already-rendered legacy `overlap_frames: 22` chains resolve cleanly without failing (EC-03 & `test_fs038_part3` T5).
  5. Format each segment using `f"chain_{indices[0]:02d}_to_{indices[-1]:02d}.mp4"` (if `len(indices) > 1`) else `f"clip_{indices[0]:02d}.mp4"`, joined with `episode_dir`.

#### 1C. `stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, studio_root: str | None = None) -> dict` (L498–764)
- **Responsibility:** Assemble `1..N` rendered episode segments into `master_<episode_id>.mp4` via file-backed FFmpeg filtergraphs, bounded hierarchical batching when `segment_count > 32`, FS-038 Part 3 lossless audio mastering, optional CRT watermark, fail-fast A/V parity gating, atomic commit, and zero temp leaks.
- **Exact Logic & Nested Helper Closures (all defined inside function body for AST isolation):**
  1. **Local Imports & Constants:**
     - `import shutil as _st_shutil`, `import tempfile as _st_tempfile`
     - `MAX_DIRECT_STITCH_SEGMENTS = 32`, `HIERARCHICAL_BATCH_SIZE = 24`, `MAX_AV_PARITY_DELTA_SEC = 0.10`
  2. **Clip Count & Input Validation (Fail Fast):**
     - Validate `raw_cc = episode.get("clip_count")` (if not None, reject `bool`/non-`int`/`< 1`) else `len(episode.get("clips") or [])`; fail fast with `ValueError(f"Expected >= 1 clips to assemble; got {raw_clip_count}.")` if `raw_clip_count < 1`. (**NO `<= 24` cap!**)
     - Call `clip_paths = _resolve_episode_segment_paths(episode_dir, episode)`; verify `clip_count = len(clip_paths) >= 1`.
     - Probe all `clip_paths`: verify `os.path.isfile(cp) and os.path.getsize(cp) > 1024` (else `FileNotFoundError`), then `_probe_media_info(cp)` (verify `info["video"]` and `info["duration"] > 0.1`, else `RuntimeError`).
     - Parse `video_spec` (`width`, `height`, `fps`, `video_crf`), `music_cfg` (`xfade_sec`, `music_gain_db`, `fade_out_sec`, `ducking_enabled`, `ducking_ratio`), and `wm_enabled, wm_dur_sec = _wm_extract_config(episode)` + `wm_logo_path = GCS_CLIENT.download_cached(STUDIO_LOGO_OBJECT_PATH) if wm_enabled else ""`.
     - If `wm_enabled` and `(not os.path.isfile(wm_logo_path) or os.path.getsize(wm_logo_path) <= 1024)`: fail fast with `FileNotFoundError(...)` before heavy hierarchical encoding.
  3. **Nested Helper `_resolve_filter_script_flag() -> str`:**
     - Executes `subprocess.run(["ffmpeg", "-h", "long"], capture_output=True, text=True, check=False)`.
     - If `returncode != 0`: raises `RuntimeError(...)`.
     - Returns `"-filter_complex_script"` if `"-filter_complex_script"` in `(stdout or "") + "\n" + (stderr or "")` else `"-/filter_complex"`.
  4. **Nested Helper `_validate_av_parity(media_path: str, label: str) -> tuple[dict, float, float, float]`:**
     - Probes via `_probe_media_info(media_path)`.
     - Fails fast with `RuntimeError` if missing video or audio stream, if `video_duration` or `audio_duration` is `None`/NaN/Inf/`<= 0.0`, or if `abs(a_dur - v_dur) > MAX_AV_PARITY_DELTA_SEC` (preserving exact `"missing video or audio stream"`, `"invalid stream durations"`, and `"failed A/V duration parity gate"` wording checked by `test_fs038_part3` T6!).
     - Returns `(info, v_dur, a_dur, av_delta)`.
  5. **Nested Helper `_build_segment_av_filter_parts(seg_infos: list[dict], seg_v_durs: list[float], *, audio_out_label: str, video_out_label: str, with_wm_rgba: bool = False) -> list[str]`:**
     - Builds per-segment `[i:v]` normalization (`fps/scale/pad/setsar=1/format=yuv420p/setpts`) and `[i:a]` normalization (48 kHz stereo `fltp`, `atrim`, `0.05s` tail `afade` for `i < n - 1`, `apad=whole_dur=target_dur`, `anullsrc` for silent inputs).
     - Builds `concat=n={n}:v=1:a=0` (with `,format=rgba` when `with_wm_rgba=True`) -> `[{video_out_label}]`.
     - Builds `acrossfade=d={xfade_sec:.6f}:c1=tri:c2=tri` chain (or single-input normalize when `n == 1`) + final exact `apad=whole_dur={seg_total_dur:.6f},atrim=0:{seg_total_dur:.6f},asetpts=PTS-STARTPTS[{audio_out_label}]`.
     - Shared cleanly between intermediate hierarchical batches (`audio_out_label="aout"`, `video_out_label="vout"`) and the Final Mastering Pass (`audio_out_label="adial"`, `video_out_label="vcat" if wm_bundle else "vout"`).
  6. **Nested Helper `_run_intermediate_batch(group_paths, group_infos, group_v_durs, stage_idx, batch_idx, tmp_dir, script_flag) -> tuple[str, dict, float]`:**
     - Builds filter parts via `_build_segment_av_filter_parts(..., audio_out_label="aout", video_out_label="vout", with_wm_rgba=False)`.
     - Writes `";\n".join(parts)` to `os.path.join(tmp_dir, f"filter_s{stage_idx:02d}_b{batch_idx:03d}.ffscript")`.
     - Encodes to `os.path.join(tmp_dir, f"stage{stage_idx:02d}_batch{batch_idx:03d}.mp4")` using `[script_flag, script_path]`, `-c:v libx264 -pix_fmt yuv420p -preset veryfast -crf {min(video_crf, 12.0):.1f} -r {fps} -c:a flac -ar 48000 -ac 2`.
     - Validates via `_validate_av_parity(batch_out_path, f"intermediate stage {stage_idx} batch {batch_idx}")`.
     - Returns `(batch_out_path, b_info, b_v_dur)`.
  7. **Managed `try ... finally:` Execution Block:**
     - `stitch_tmp_dir = _st_tempfile.mkdtemp(prefix="platodoom_ep_stitch_")`
     - `filter_script_flag = _resolve_filter_script_flag()`
     - **Hierarchical Reduction (when `clip_count > 32`):**
       - `active_paths, active_infos, active_v_durs = list(clip_paths), list(clip_infos), list(clip_v_durs)`
       - `hierarchical_used = False; hierarchical_stages = 0`
       - If `len(active_paths) > MAX_DIRECT_STITCH_SEGMENTS`:
         - `hierarchical_used = True`
         - `while len(active_paths) > HIERARCHICAL_BATCH_SIZE:`
           - `hierarchical_stages += 1`
           - Slice `active_*` into batches of `HIERARCHICAL_BATCH_SIZE` (`24`):
             - Singleton (`len == 1`) passes straight through untouched.
             - Group (`2..24`) runs `_run_intermediate_batch(...)`.
           - Purge any prior-stage temp batch files strictly inside `stitch_tmp_dir` not present in `set(next_paths)`.
           - Advance `active_paths, active_infos, active_v_durs = next_paths, next_infos, next_v_durs`.
     - **Final Mastering Pass (`len(active_paths) <= 32` direct, `<= 24` hierarchical):**
       - `total_video_dur = sum(active_v_durs)`
       - Build FFmpeg input list from `active_paths`, optional music (`-stream_loop -1 -i music_path`), and optional CRT watermark bundle generated inside `wm_tmp_dir = os.path.join(stitch_tmp_dir, "wm")` using original `clip_paths[-1]` / `clip_v_durs[-1]` and `total_video_dur`.
       - Build `[vout]` + `[adial]` via `_build_segment_av_filter_parts`, then CRT video overlays (if `wm_bundle`), then music bed + sidechain ducking (preserving the **exact 3-line T1 regex block** with `total_video_dur`) + `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`, then optional CRT SFX `amerge+pan`, with strictly ONE `alimiter=limit=0.95:level=false` at `[aout]`.
       - Write `";\n".join(filter_parts)` to `os.path.join(stitch_tmp_dir, "filter_final.ffscript")`.
       - Invoke FFmpeg with `[filter_script_flag, final_script_path]` writing to `tmp_master = master_path + ".part.mp4"`.
       - Validate via `_validate_av_parity(tmp_master, f"episode '{episode_id}'")`.
       - Commit atomically: `os.replace(tmp_master, master_path)` (inside inner `except Exception:` unlink `tmp_master` before re-raising).
     - **`finally:`:** `_st_shutil.rmtree(stitch_tmp_dir, ignore_errors=True)`.
  8. **Return Dictionary (100% Backwards-Compatible + Telemetry):**
     ```python
     {
         "ok": True,
         "master_path": master_path,
         "clip_count": raw_clip_count,
         "segment_count": clip_count,  # logical segments BEFORE hierarchical batching
         "duration_sec": round(out_info["duration"], 3),
         "video_duration_sec": round(out_v_dur, 6),
         "audio_duration_sec": round(out_a_dur, 6),
         "av_duration_delta_sec": round(av_delta, 6),
         "music_mixed": has_music,
         "watermark_applied": bool(wm_bundle is not None),
         "watermark_duration_sec": round(wm_bundle["win"], 3) if wm_bundle is not None else 0.0,
         "hierarchical_batching_used": hierarchical_used,
         "hierarchical_stages": hierarchical_stages,
         "filter_script_flag": filter_script_flag,
         "elapsed_sec": round(time.time() - wm_t0, 2),
     }
     ```

---

### Module 2: `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`Cell[5]` L2017–2275 ONLY)

#### 2A. `_resolve_episode_segment_paths(episode_dir: str, episode: dict) -> list[str]` (L2017–2023)
- **Responsibility:** Identical strict numeric validation and integer `clip_index` sorting as Module 1B, delegating ordered chain partitioning to the existing untouched `partition_episode_render_segments(ordered_clips, allow_legacy_overlap=True)`.
- **Exact Logic:**
  1. Empty/missing `episode.get("clips")`: validate `raw_cnt = episode.get("clip_count")` (reject `bool`, non-`int`, `< 1` with `ValueError("INVALID_CLIP_COUNT: ...")`) and return `[os.path.join(episode_dir, f"clip_{i:02d}.mp4") for i in range(1, raw_cnt + 1)]`.
  2. Non-empty `clips_list`: validate every entry is a `dict`, validate `clip_index` is positive integer `>= 1` (not `bool`), reject duplicate `clip_index`, sort strictly by integer `clip_index` ascending, check contiguous `c_idx == prev_c_idx + 1` on any clip with `chain_from_previous == True`, and normalize `clip_index` onto copied dicts so `partition_episode_render_segments(ordered_clips, allow_legacy_overlap=True)` partitions strictly in integer order and raises `INVALID_CHAIN_ON_FIRST_CLIP` if the first ordered clip chains.
  3. Return `[os.path.join(episode_dir, s["checkpoint_filename"]) for s in segs]`.

#### 2B. `stitch_episode_with_music_bed(episode_dir: str, episode: dict, *, music_path: str | None = None, watermark_override: bool | None = None) -> dict` (L2026–2275)
- **Responsibility:** Identical scalable `1..N` assembly, adaptive file-backed filtergraph execution, bounded hierarchical batching (`> 32` in groups of `<= 24`), FS-038 Part 3 mastering, `.part.mp4` A/V parity gating, and zero-leak cleanup as Module 1C, preserving Batch-specific contracts:
  - Preserves exact signature with `watermark_override: bool | None = None`.
  - Adds missing fail-fast `raw_clip_count < 1`, `clip_count < 1`, and `os.path.isfile(cp) and os.path.getsize(cp) > 1024` guards matching Engine.
  - Preserves Batch-specific `_wm_extract_config(episode, fallback_enabled=True if watermark_override is None else bool(watermark_override))` and `if watermark_override is not None: wm_enabled = bool(watermark_override)`.
  - Preserves Batch return keys (`"master_path"`, `"duration_sec"`, `"video_duration_sec"`, `"audio_duration_sec"`, `"av_duration_delta_sec"`, `"music_mixed"`, `"watermark_applied"`, `"elapsed_sec"`) plus additive `"clip_count"`, `"segment_count"`, `"hierarchical_batching_used"`, `"hierarchical_stages"`, `"filter_script_flag"`.
  - Contains **ZERO** forbidden tokens from `test_fs042_part3` T1 and `test_fs038_part3` T1 (verify literally with regex scan).

---

### Module 3: `tests/test_fs038_part3_audio_mastering.py` (Minimal Harness Update, L598–601 ONLY)
- **Responsibility:** Allow existing `T4` (FFmpeg 9.0.1) and `T5` (FFmpeg 6.1.1 `-threads 13`) filtergraph assertions to inspect file-backed filtergraphs passed via `-filter_complex_script <file>` or `-/filter_complex <file>` before `real_run` completes and `finally:` deletes the script file.
- **Exact Edit:** In `_build_stitch_ns._capturing_run`, check `"-filter_complex"`, `"-filter_complex_script"`, and `"-/filter_complex"` (for the two script flags, read `Path(str(cmd[idx + 1])).read_text(encoding="utf-8")`). No other lines touched.

---

### Module 4: `tests/test_fs042_part4_scalable_episode_assembly.py` (New Real-FFmpeg Test Suite)
- **Responsibility:** Independently prove every Part 4 `{correct required outputs}` requirement (`§3.2 #4`, `§4.2`, `EC-10`, `EC-12`, `§7 #2`) against AST-extracted live functions from BOTH notebooks using real `ffmpeg` / `ffprobe` (zero mocked filtergraph execution).
- **Test Cases (`unittest.TestCase`, executed via `/opt/homebrew/bin/python3.13 -m unittest`):**
  - **`T1` — Static Integrity, Cap Removal & Scope Hygiene:** Valid JSON, exact cell counts (`engine=7, batch=6`), empty `outputs == []`, valid AST, Engine Cell[6] title has `1..N Clips` (zero `1..24` in Engine Cell[6] & Batch Cell[5]), zero case-insensitive `amix`, zero raw inline `"-filter_complex",` invocation inside either `stitch_episode_with_music_bed`, local `tempfile`/`shutil` imports present, `_apply_platodoom_watermark_standalone` 100% byte-identical across all 5 notebooks.
  - **`T2` — `105`-Clip Strict Integer Ordering (EC-10 & EC-12) & Fail-Fast Guards (Engine & Batch):** Shuffled `105`-clip manifests mixing EC-12 `[clip_01, chain_02_to_06, clip_07, chain_08_to_15]`, unchained `clip_20..clip_97`, `clip_99`, `clip_100`, `chain_98_to_105` / `chain_101_to_105`; empty `clips` with `clip_count=105`; legacy `overlap_frames=22` chain; fail-fast rejection of `clip_index` in `{0, -1, True}`, duplicate indices, `INVALID_CHAIN_ON_FIRST_CLIP`, non-contiguous chain (`1 -> 3`), and `clip_count` in `{0, False}`.
  - **`T3` — Direct Mode (`25` Unchained Segments `> 24` Cap, `<= 32` Threshold) Real FFmpeg Execution (Engine & Batch):** Proves removal of the old `24`-clip cap, single-stage execution (`hierarchical_batching_used=False`, `hierarchical_stages=0`, `1` FFmpeg pass), file-backed filtergraph flag (zero raw `-filter_complex`), exact `clip_count=25` / `segment_count=25`, `|a_dur - v_dur| <= 0.10s`, zero `amix`, single `alimiter=limit=0.95:level=false`, and verified deletion of the `.ffscript` file and `stitch_tmp_dir`.
  - **`T4` — Live `36`-Segment (`> 32`) Hierarchical Batching with Ducked Music + CRT Watermark + Segment Ordering Proof (Engine & Batch):** Real `36` segments (mixing 32 kHz stereo AAC speech-band tones with distinct identifiable frequencies/colors at boundary indices `1, 24, 25, 36` + silent `-an` clips) stitched with ducked music bed AND CRT watermark. Verifies:
    - Exactly `3` stitch FFmpeg passes: Batch 0 (`24` inputs), Batch 1 (`12` inputs), Final (`2` batches + `1` music + `3` WM = `6` inputs); every pass file-backed with zero raw `-filter_complex`;
    - Intermediate batches have zero `amix`, zero `alimiter`, zero `sidechaincompress`, and lossless `flac` audio;
    - Final pass has zero `amix`, `amerge+pan`, post-`sidechaincompress` `[mduck]` `apad`, and strictly ONE `alimiter=limit=0.95:level=false`;
    - `ffprobe` verifies `|a_dur - v_dur| <= 0.10s` and exact total duration (`~36.0s`); decoded PCM / video verifies segment order across the `24 -> 25` inter-batch boundary and active CRT shutdown SFX tail;
    - Every recorded `.ffscript`, `stage01_batch*.mp4`, `wm/` subdir, and `stitch_tmp_dir` is deleted (`not os.path.exists`).
  - **`T5` — `49`-Segment Singleton Pass-Through (`[24, 24, 1]`) & `105`-Clip Mixed Shuffled Episode (`> 32` Resolved Segments, EC-10 + EC-12) Live FFmpeg Execution:** Proves singleton segment #49 passes through without redundant intermediate re-encode (`2` intermediate batches + final pass with `3` segment inputs), and proves a real `105`-clip shuffled mixed episode (`40` resolved segments including `clip_01..clip_20..clip_99, clip_100, chain_101_to_105`) stitches in exact integer order (`[24, 16]` -> final pass `2` batches) with `clip_count=105`, `segment_count=40`, `|a_dur - v_dur| <= 0.10s`, and zero temp leaks.
  - **`T6` — Colab-Parity FFmpeg 6.1.1 (`-threads 13`, `-filter_complex_script`) `36`-Segment Live Hierarchical Run & Fail-Fast Error-Path Cleanup:** Executes a live `36`-segment hierarchical stitch with ducked music + CRT watermark under host `FF61_BIN` wrapped with `-threads 13` (asserting `filter_script_flag == "-filter_complex_script"`, `|a_dur - v_dur| <= 0.10s`, zero `amix`, single `alimiter=limit=0.95:level=false`, active CRT SFX tail, zero temp leaks), PLUS injects an FFmpeg failure mid-hierarchical-stitch to verify fail-fast `RuntimeError`, untouched `master_*.mp4`, zero `.part.mp4`, and 100% cleanup of `stitch_tmp_dir`.

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module & Verification Dependency Graph

```mermaid
flowchart TD
    SPEC["FS-042 Part 4 Spec & codebase-map.md"] --> ENG["Module 1: MiniMax_H3_Episode_Engine.ipynb Cell 6"]
    SPEC --> BAT["Module 2: MiniMax_H3_Episode_Batch.ipynb Cell 5"]
    PART3["Untouched Part 3: Batch partition_episode_render_segments & _probe_media_info"] --> BAT
    WM_SHARED["Untouched Shared: _wm_extract_config, _wm_generate_bundle, _probe_media_info"] --> ENG
    WM_SHARED --> BAT

    ENG --> T38_FIX["Module 3: test_fs038_part3_audio_mastering.py _capturing_run"]
    BAT --> T38_FIX
    ENG --> T42_P4["Module 4: test_fs042_part4_scalable_episode_assembly.py"]
    BAT --> T42_P4

    T38_FIX --> REG_38["Run test_fs038_part3_audio_mastering.py (FF9 + FF6.1.1)"]
    T42_P4 --> RUN_P4["Run test_fs042_part4_scalable_episode_assembly.py (FF9 + FF6.1.1)"]
    ENG --> REG_OTHER["Run test_fs036 + test_fs038_part2 + test_fs042_part1..3"]
    BAT --> REG_OTHER

    REG_38 --> SIGN["Stage 3 Sign-Off & Git Commit"]
    RUN_P4 --> SIGN
    REG_OTHER --> SIGN
```

### 5.2 Stage 3 Execution DAG (Sequential vs. Parallelizable Steps)

| Step | Dependency | Parallelism | Exact Actions & Gate |
|---|---|---|---|
| **S1 — Edit Target Notebooks** | None | **Parallelizable** (`S1a` Engine Cell[6] ∥ `S1b` Batch Cell[5]) | Update `MiniMax_H3_Episode_Engine.ipynb` Cell[6] (L1, `_resolve_episode_segment_paths`, `stitch_episode_with_music_bed`) and `MiniMax_H3_Episode_Batch.ipynb` Cell[5] (L2017–2275) via clean JSON-preserving Python script; immediately validate JSON schema, cell counts (`7`/`6`), `outputs == []`, AST compile of every code cell, zero `amix`, zero `1..24`, and zero forbidden Batch Cell[5] tokens. |
| **S2 — Update Existing Harness & Write Part 4 Suite** | `S1` | **Parallelizable** (`S2a` 4-line `test_fs038_part3` fix ∥ `S2b` new `test_fs042_part4_scalable_episode_assembly.py`) | Apply minimal 4-line `_capturing_run` update to `tests/test_fs038_part3_audio_mastering.py` L598–601; write `tests/test_fs042_part4_scalable_episode_assembly.py` (`T1..T6`). |
| **S3 — Execute Live FFmpeg Verification Suites** | `S2` | **Sequential / Batched Verification** (MUST use `/opt/homebrew/bin/python3.13` for `numpy`) | Run:<br>1. `/opt/homebrew/bin/python3.13 -m unittest -v tests/test_fs042_part4_scalable_episode_assembly.py`<br>2. `/opt/homebrew/bin/python3.13 -m unittest -v tests/test_fs038_part3_audio_mastering.py`<br>3. `/opt/homebrew/bin/python3.13 -m unittest tests/test_fs036_long_clips_keyframes_chaining.py tests/test_fs038_part2_colab_graphs.py tests/test_fs042_part1_relay_grid_and_caps.py tests/test_fs042_part2_custom_clip_builder_ui.py tests/test_fs042_part3_colab_relay_engine.py` |
| **S4 — Final Scope Diff & Hygiene Audit** | `S3` | **Sequential** | Run `git status` and `git diff --stat` confirming ONLY the 4 authorized files changed, zero untracked scratch/temp files remain, and zero Part 1/2/3 boundaries were crossed. |
| **S5 — Handoff & Commit** | `S4` | **Sequential** | Commit all 4 files cleanly on the Stage 3 branch and write handoff artifact. |

---

## 6. Objectively Measurable `{correct required outputs}` for Stage 3 Sign-Off

Stage 3 is `{sufficient}` ONLY when **all** of the following hold simultaneously with zero `{errors}`:
1. `git diff --name-only` lists **strictly** the 4 files in §1.1 (zero edits to Cells 0–5 of Engine, Cells 0–4 or non-stitcher Cell 5 of Batch, `platodoom/*.py`, or any other notebook).
2. Both notebooks pass JSON parse, exact cell counts (`engine=7, batch=6`), empty `outputs == []` on every code cell, Python `ast.parse`, zero `amix`, zero `1..24`, exact T1 `sidechaincompress` + `apad` 3-line regex, and identical `_apply_platodoom_watermark_standalone` SHA-256 across all 5 notebooks.
3. `tests/test_fs042_part4_scalable_episode_assembly.py` (`T1..T6`) passes 100% under `/opt/homebrew/bin/python3.13` with live `ffmpeg`/`ffprobe` proving:
   - `105`-clip shuffled mixed resolution (`clip_01..clip_20..clip_99, clip_100..clip_105`, `chain_98_to_105`),
   - Direct `25`-clip execution (`> 24` cap removed, `<= 32` single-stage, zero raw `-filter_complex`),
   - Live `36`-segment hierarchical execution (`[24, 12]` -> final pass) with ducked music + CRT watermark on **both** local FFmpeg 9.0.1 (`-/filter_complex`) and Colab-parity FFmpeg 6.1.1 `-threads 13` (`-filter_complex_script`), `|audio_dur - video_dur| <= 0.10s`, verified segment ordering across batch boundary `24 -> 25`, zero `amix`, single `alimiter=limit=0.95:level=false`,
   - Live `49`-segment singleton pass-through (`[24, 24, 1]`) and `105`-clip shuffled mixed live stitch,
   - Zero leaked `.ffscript`, `stage*.mp4`, `wm/`, `stitch_tmp_dir`, or `.part.mp4` artifacts on both success and error paths.
4. Full regression suite (`test_fs038_part3_audio_mastering.py`, `test_fs036_long_clips_keyframes_chaining.py`, `test_fs038_part2_colab_graphs.py`, `test_fs042_part1_relay_grid_and_caps.py`, `test_fs042_part2_custom_clip_builder_ui.py`, `test_fs042_part3_colab_relay_engine.py`) passes with **0 failures and 0 errors**.

