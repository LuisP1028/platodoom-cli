# Implementation Blueprint (Auto-Bridged Stage 2 for FS-038 Part 3 Run `20261226T214344-378-n5vd`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_038.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T214344-378-n5vd/refined-specification.md`, `wayfinder/20261226T214344-378-n5vd/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T214344-378-n5vd/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Audio Mastering Filtergraph Specification & Execution DAG — FS-038 Part 3 of 3

**Run ID:** `20261226T214344-378-n5vd`  
**Branch:** `agent/architecture-planner-20261226T214344-378-n5vd`  
**Owner (Stage 2):** `architecture-planner` (sole active planner in the 3-agent FS-038 Part 3 roster)  
**Target Handoff (Stage 3):** `architecture-implementer` (sole Stage 3 implementer; zero parallel merge-collision risk)  
**Authoritative Spec Scope:** `functional_specification_038.md` **§2.5 (ERR-06), EC-13, and §5.2 ONLY** (Part 3 of 3; builds atop merged Part 1 compiler/studio fixes and merged Part 2 commit `b008c06` Colab video graph/VRAM/seed/keyframe-crop fixes)  
**Authoritative Domain Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`)

---

## 1. Architectural Mandate, Scope Lock & Empirical FFmpeg 6.1.1 Grounding

### 1.1 Root-Cause Architectural Summary (ERR-06)

Live forensic reproduction on `ep_20261226042703` (`chain_01_to_02.mp4`: `15.083333s` H.264 24 fps video / `15.075000s` 32 kHz stereo AAC audio) under **real FFmpeg `6.1.1` (`Lavf60.16.100`)** — matching Google Colab Ubuntu 24.04 — proved four compounding audio mastering `{errors}` across all 6 mastering/watermarking surfaces:

1. **Upstream `af_amix.c` Early-EOF Truncation (`-0.46s` to `-0.65s`):** Under multi-threaded H.264 decoding (9 threads on 8-core Mac, 13–14 threads on Colab 12-vCPU VM), `[0:v]` pulls ahead of `[0:a]`/`[3:a]`; when Input 0 hits EOF while `~0.6s` remains buffered in `amix`'s FIFO, FFmpeg 6.1.1 `af_amix.c:activate()` immediately zeroes `input_state[0]` and discards the remaining audio — cutting off final spoken dialogue (`"cards"`), fade-out, and CRT shutdown SFX.
2. **Secondary `sidechaincompress` Early-EOF Truncation (`-0.63s` to `-0.67s`):** Under FFmpeg 6.1.1 multi-threaded H.264 decoding, `[mbed][adial_sc]sidechaincompress=...[mduck]` ALSO terminates `~0.63–0.67s` early. **Critical trap empirically proven during planning:**
   - When `wm_bundle is None` (ducked music without watermark), `[adial_mix][mduck]amerge=...` terminates `0.667s` early (`a_dur = 14.416s` vs `v_dur = 15.083s`).
   - When `wm_bundle is not None` (ducked music + watermark), omitting `apad` after `sidechaincompress` causes Stage 1 `amerge([adial_mix][mduck])` to stop at `14.416s`, and then `[abase_wm]`'s `apad` pads silence across `14.416..15.083s` — **masking `ffprobe` duration (`a_dur = 15.083s`) while silently muting `"cards"` to `-240.00 dB`!**
   - Appending `aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS` **immediately after `sidechaincompress`** eliminates both the truncation and the silent-muting trap completely.
3. **Unintended Limiter Makeup Gain (`+0.446 dB/pass`, `+0.89 dB` stacked) & Doubled Limiter Latency (`10 ms`):** `alimiter=limit=0.95` defaults to `level=true` (auto-makeup gain), and `stitch_episode_with_music_bed` stacked two `alimiter` stages sequentially (Stage 1 music mix + Stage 2 watermark SFX mix). Setting `alimiter=limit=0.95:level=false` **exactly once** at final `[aout]` restores unity gain (`<= 0.05 dB` error) and single-pass `<= 5.0 ms` latency.
4. **Missing Post-Encode A/V Duration Parity Gate & Unsafe `format.duration` Target Selection:**
   - None of the 5 notebook standalone watermarkers probed output MP4 streams before `os.replace()`; `platodoom/watermark.py` and episode stitchers omitted `stream=duration` from `ffprobe` and checked only stream existence (`has_audio`), allowing truncated audio to replace masters and upload to `{GCS Single Source of Truth}`.
   - Input probing read `format.duration` (`max(v_dur, a_dur)`) instead of preferring `v_stream.duration`. If an input video's audio stream is longer than its video stream (e.g., `v=4.00s`, `a=4.60s`), padding audio to `format.duration` (`4.60s`) would create an artificial `0.60s` A/V mismatch on a valid video. Preferring `v_stream.duration` (falling back to `format.duration` only when `v_stream.duration` is absent/non-positive) keeps `[aout]` locked to `[vout]`.

### 1.2 Live Empirical Baseline Verified During Planning (Real `chain_01_to_02.mp4` & Edge-Case Matrix)

All proposed filtergraphs were empirically executed against **real FFmpeg `6.1.1`** (`/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/scratch/agent5_audio/ff61_env/bin/ffmpeg`) and **local FFmpeg `9.0.1`** (`/opt/homebrew/bin/ffmpeg`):

| Scenario & FFmpeg Binary | `v_dur (s)` | `a_dur (s)` | `|Δ| (s)` | Mid RMS (dB) | `"cards"` `14.50..14.70s` (dB) | CRT SFX `14.80..15.05s` (dB) | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| Raw `chain_01_to_02.mp4` baseline | `15.0833` | `15.0750` | `0.0083` | — | **`-12.68`** | — | Ground truth |
| **OLD** `amix` + `alimiter` (FF 6.1.1, `-threads 14`) | `15.0833` | **`14.4310`** | **`0.6523`** | `-34.82` (`+0.44 dB`) | **`-999.00`** (lost) | **`-999.00`** (lost) | Reproduced ERR-06 |
| **OLD** `amix` (FF 6.1.1, default auto-threads on 8-core) | `15.0833` | **`14.6230`** | **`0.4603`** | — | lost | lost | Reproduced ERR-06 |
| **TRAP** `sidechaincompress` WITHOUT post-`apad` + WM (FF 6.1.1, `-t 14`) | `15.0833` | `15.0830` | `0.0003` | `-34.61` | **`-240.00` (MUTED!)** | `-23.01` | Proves post-SC `apad` is mandatory |
| **TRAP** `sidechaincompress` WITHOUT post-`apad`, no WM (FF 6.1.1, `-t 14`) | `15.0833` | **`14.4160`** | **`0.6673`** | `-34.62` | **`-999.00`** (lost) | — | Proves post-SC `apad` is mandatory |
| **NEW** Standalone WM `amerge+pan+alimiter(level=false)` (FF 6.1.1, `-t 14`) | `15.0833` | `15.0830` | **`0.0003`** | `-35.26` (`0.00 dB`) | **`-12.84`** (`Δ=0.16 dB`) | **`-22.21`** | **PASS** |
| **NEW** Stitch + Duck (`sidechaincompress` + `apad`) + WM (FF 6.1.1, `-t 14`) | `15.0833` | `15.0830` | **`0.0003`** | `-34.62` | **`-12.87`** (`Δ=0.19 dB`) | **`-22.21`** | **PASS** |
| **NEW** Stitch + Duck (`sidechaincompress` + `apad`) + WM (FF 9.0.1, `-t 14`) | `15.0833` | `15.0833` | **`0.0000`** | `-34.63` | **`-12.84`** (`Δ=0.16 dB`) | **`-22.22`** | **PASS** (0.03 dB parity) |
| **NEW** Stitch + Duck (`sidechaincompress` + `apad`), no WM (FF 6.1.1, `-t 14`) | `15.0833` | `15.0830` | **`0.0003`** | `-34.62` | **`-12.86`** (`Δ=0.18 dB`) | `-25.92` | **PASS** |
| **NEW** Silent input (`anullsrc`) + WM (FF 6.1.1 & 9.0.1) | `4.0000` | `4.0000` | **`0.0000`** | — | — | intact | **PASS** |
| **NEW** Audio-longer-than-video (`v=4.00s, a=4.60s`) using `v_dur` (FF 6.1.1 & 9.0.1) | `4.0000` | `4.0000` | **`0.0000`** | — | — | intact | **PASS** |
| **NEW** 2-clip `acrossfade` (3.0s audio + 2.0s silent) + Duck + WM (FF 6.1.1 & 9.0.1) | `5.0000` | `5.0000` | **`0.0000`** | — | — | intact | **PASS** |

### 1.3 Strict 6-Surface Production Scope & Hard Exclusion Boundaries

| # | Production Edit Surface | Exact Symbols / Cells Modified | Hard Exclusions (DO NOT TOUCH) |
|---|---|---|---|
| 1 | `platodoom/watermark.py` | `MAX_AV_DURATION_DELTA_SEC`, `_parse_positive_duration`, `probe_video_for_watermark`, `apply_platodoom_watermark` | Do NOT modify `apply_watermark_on_gcs_object`, `generate_watermark_stream_bundle`, `platodoom/films.py`, `platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, or `web/` |
| 2 | `notebooks/MiniMax_H3_Episode_Engine.ipynb` | **Cell[6]** (`id=ep_cell_6`) ONLY: `_apply_platodoom_watermark_standalone`, `_probe_media_info`, `stitch_episode_with_music_bed` | Do NOT touch Cells 0–5 (video graph, VRAM checks, shared chain seeds, 1:1 keyframe pre-crop) or cell count (`7`) |
| 3 | `notebooks/MiniMax_H3_Episode_Batch.ipynb` | **Cell[1]** ONLY: `_apply_platodoom_watermark_standalone`; **Cell[5]** ONLY: `_probe_media_info`, `stitch_episode_with_music_bed` | Do NOT touch Cell[0], Cell[1] outside `_apply_platodoom_watermark_standalone`, Cells 2–4, Cell[5] ComfyUI graph/FIFO loop, or cell count (`6`) |
| 4 | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | **Cell[5]** (`id=lab_c5`) ONLY: `_apply_platodoom_watermark_standalone` | Do NOT touch Cells 0–4, Cell[5] ComfyUI graph/concat/publish logic, or cell count (`6`) |
| 5 | `notebooks/MiniMax_H3_Character_Swap.ipynb` | **Cell[5]** ONLY: `_apply_platodoom_watermark_standalone` | Do NOT touch Cells 0–4, Cell[5] ComfyUI graph, `_probe_mp4` (must keep supporting silent unwatermarked swaps), or cell count (`6`) |
| 6 | `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | **Cell[1]** ONLY: `_apply_platodoom_watermark_standalone` | Do NOT touch Cell[0], Cell[1] outside `_apply_platodoom_watermark_standalone`, Cells 2–5, `_probe_mp4`, or cell count (`6`) |
| 7 | `tests/test_fs038_part3_audio_mastering.py` *(new verification suite)* | Complete Part 3 static, live FFmpeg 9.0.1 + FFmpeg 6.1.1, RMS/gain/parity, and negative parity-gate tests | Do NOT alter existing `.sandcastle/*.mts` / `.sandcastle/*.md` or Part 1/Part 2/FS-036 tests |

---

## 2. System Architecture, Dataflow & Project Logic

### 2.1 End-to-End Integration Map (Zero Duplication, Direct In-Place Remediation)

All 6 surfaces sit strictly upstream of `{Web Delivery Packaging}` (`package_and_publish_web_delivery` in notebooks and `package_rendered_video_for_web` in `platodoom/gcs_storage.py`) and `{GCS Single Source of Truth}` uploads. By placing the lossless `amerge + pan` filtergraph, single unity-gain `alimiter`, and fail-fast post-encode `ffprobe` A/V duration parity gate **before atomic `os.replace()`** inside all 3 audio mastering entrypoints (`apply_platodoom_watermark`, `_apply_platodoom_watermark_standalone`, `stitch_episode_with_music_bed`), zero corrupted or truncated artifacts can ever reach disk masters, `web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, or `feeds/catalog.json`:

```mermaid
flowchart TD
    subgraph LocalAPI["Local Studio / GCS On-Demand Watermarking"]
        F1["platodoom/films.py (_run_job)"] --> G1["apply_watermark_on_gcs_object()"]
        G1 --> W1["platodoom/watermark.py: apply_platodoom_watermark()"]
        W1 --> P1["probe_video_for_watermark(tmp_mp4) + Parity Gate (<=0.10s)"]
        P1 -- "PASS" --> R1["os.replace(tmp_mp4, out_path) -> GCS upload + Web Delivery Packaging"]
        P1 -- "FAIL" --> E1["unlink(tmp_mp4) -> raise WatermarkError (RuntimeError subclass)"]
    end

    subgraph ColabEp["Colab Episode Mastering (Engine Cell[6] & Batch Cell[5])"]
        C1["Rendered Segments (clip_XX.mp4 / chain_XX_to_YY.mp4)"] --> S1["stitch_episode_with_music_bed()"]
        S1 --> P2["_probe_media_info(tmp_master) + Inline Parity Gate (<=0.10s)"]
        P2 -- "PASS" --> R2["os.replace(tmp_master, master_path) -> package_and_publish_web_delivery()"]
        P2 -- "FAIL" --> E2["unlink(tmp_master) -> raise RuntimeError (blocks GCS publish)"]
    end

    subgraph ColabStandalone["Colab Standalone Watermarking (All 5 Notebooks — Identical Function)"]
        T1["Turbo8 Cell[5] / Swap Cell[5] / Swap Batch Cell[5] / Engine Cell[6] / Ep Batch Cell[1]"] --> W2["_apply_platodoom_watermark_standalone()"]
        W2 --> P3["ffprobe(tmp_out, stream=codec_type,duration) + Inline Parity Gate (<=0.10s)"]
        P3 -- "PASS" --> R3["os.replace(tmp_out, output_mp4) -> Caller Probe / package_and_publish_web_delivery()"]
        P3 -- "FAIL" --> E3["unlink(tmp_out) -> raise RuntimeError (blocks replace & GCS publish)"]
    end
```

### 2.2 Lossless FFmpeg 6.1.1 Audio Filtergraph Topology

> **CRITICAL IMPLEMENTATION DETAIL — NO SHELL ESCAPING IN PYTHON ARGV LISTS:**  
> All 6 surfaces pass `"-filter_complex", ";".join(filter_parts)` directly to `subprocess.run(cmd_list)` without a shell (`shell=False`). Therefore, the `pan` filter string MUST contain literal vertical bars (`pan=stereo|c0=c0+c2|c1=c1+c3`) — **NEVER** backslash-escaped `\|`!

> **CRITICAL IMPLEMENTATION DETAIL — INFINITE INPUT ORDERING (`anullsrc` & `-stream_loop -1`):**  
> On infinite audio sources (`anullsrc` and `-stream_loop -1` music beds), `atrim=0:{dur:.6f}` MUST appear **BEFORE** `apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},asetpts=PTS-STARTPTS` so the infinite stream receives a deterministic EOF before entering `apad`. On finite streams (`[0:a]`, `[adial]`, `[mduck]`, `[apre_wm]`, `[asfx]`), `apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},asetpts=PTS-STARTPTS` (with preceding `atrim=0:{dur:.6f}` on `[0:a]`) guarantees exact target-duration alignment whether the upstream stream is shorter or longer.

#### A. Standalone Watermarker Audio Graph (`platodoom/watermark.py` & All 5 Notebooks `_apply_platodoom_watermark_standalone`)

```mermaid
flowchart LR
    A0["[0:a] (has_audio=True)"] --> A0F["aresample=48000, aformat=fltp:48000:stereo, atrim=0:D, apad=whole_dur=D, atrim=0:D, asetpts=PTS-STARTPTS, afade=out"]
    AN["anullsrc (has_audio=False)"] --> ANF["aformat=fltp:48000:stereo, atrim=0:D, apad=whole_dur=D, atrim=0:D, asetpts=PTS-STARTPTS"]
    A0F --> ABASE["[abase] (exact D, 48k fltp stereo)"]
    ANF --> ABASE
    SFX["[3:a] crt_sfx.wav"] --> SFXF["aresample=48000, aformat=fltp:48000:stereo, adelay=d_ms|d_ms, apad=whole_dur=D, atrim=0:D, asetpts=PTS-STARTPTS"]
    SFXF --> ASFX["[asfx] (exact D, 48k fltp stereo)"]
    ABASE --> MERGE["amerge=inputs=2, pan=stereo|c0=c0+c2|c1=c1+c3, alimiter=limit=0.95:level=false"]
    ASFX --> MERGE
    MERGE --> AOUT["[aout] (sole unity-gain limiter)"]
```

#### B. Episode Stitcher Audio Graph (`stitch_episode_with_music_bed` in Engine Cell[6] & Batch Cell[5])

```mermaid
flowchart LR
    SEG["Per-segment [i:a] or anullsrc -> [a0]..[aN-1] (48k fltp stereo)"] --> XF["1 seg: direct align | N>1 seg: acrossfade(d=xfade_sec:.6f) -> [adial_raw]"]
    XF --> ADIAL["Align to total_video_dur (aresample+aformat+apad+atrim+asetpts) -> [adial]"]

    ADIAL --> S1{"has_music?"}
    S1 -- "No + WM=OFF" --> L1["[adial] alimiter=limit=0.95:level=false -> [aout]"]
    S1 -- "No + WM=ON" --> C1["[adial] acopy -> [apre_wm]"]

    S1 -- "Yes" --> MBED["[music_idx:a] (-stream_loop -1) aresample+aformat+atrim+apad+atrim+asetpts+volume+afade -> [mbed]"]
    S1 -- "Yes, duck=OFF" --> MND["[adial][mbed] amerge+pan (+ alimiter:level=false IFF WM=OFF) -> [apre_wm | aout]"]
    S1 -- "Yes, duck=ON" --> SPL["[adial] asplit=2 -> [adial_mix], [adial_sc]"]
    SPL --> SC["[mbed][adial_sc] sidechaincompress -> aresample+aformat+apad(total_video_dur)+atrim+asetpts -> [mduck]"]
    MBED --> SC
    SC --> MD["[adial_mix][mduck] amerge+pan (+ alimiter:level=false IFF WM=OFF) -> [apre_wm | aout]"]
    SPL --> MD

    C1 --> WM2["WM=ON Stage 2: [apre_wm] align+afade -> [abase_wm]"]
    MND -- "WM=ON" --> WM2
    MD -- "WM=ON" --> WM2
    SFX2["[wm_sfx_idx:a] align+adelay+apad+atrim -> [asfx_wm]"] --> WMOUT["[abase_wm][asfx_wm] amerge+pan, alimiter=limit=0.95:level=false -> [aout]"]
    WM2 --> WMOUT
```

#### Exact 6-Branch Filtergraph Matrix (`stitch_episode_with_music_bed`)

Let `FMT = "aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"`, `D = total_video_dur`, `SUM = "amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3"`, `LIM = "alimiter=limit=0.95:level=false"`:

| Case | `has_music` | `ducking_enabled` | `wm_bundle` | Stage 1 Label & Filter Chain | Stage 2 Filter Chain (`wm_bundle != None`) | `amix` Count | `alimiter` Count |
|---|---|---|---|---|---|---:|---:|
| **1** | `False` | any | `None` | `[adial]{LIM}[aout]` | *(none)* | **0** | **1** |
| **2** | `False` | any | present | `[adial]acopy[apre_wm]` | `[apre_wm]{FMT},apad=whole_dur={D:.6f},atrim=0:{D:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase_wm]`; `[abase_wm][asfx_wm]{SUM},{LIM}[aout]` | **0** | **1** |
| **3** | `True` | `False` | `None` | `[adial][mbed]{SUM},{LIM}[aout]` | *(none)* | **0** | **1** |
| **4** | `True` | `False` | present | `[adial][mbed]{SUM}[apre_wm]` | Same Stage 2 as Case 2 | **0** | **1** |
| **5** | `True` | `True` | `None` | `[adial]asplit=2[adial_mix][adial_sc]`; `[mbed][adial_sc]sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250,{FMT},apad=whole_dur={D:.6f},atrim=0:{D:.6f},asetpts=PTS-STARTPTS[mduck]`; `[adial_mix][mduck]{SUM},{LIM}[aout]` | *(none)* | **0** | **1** |
| **6** | `True` | `True` | present | Same `[adial_mix]`/`[mduck]` as Case 5; `[adial_mix][mduck]{SUM}[apre_wm]` | Same Stage 2 as Case 2 | **0** | **1** |

- **Zero `amix` Substring Guarantee:** Variable `a_mix_target = "amix_pre_wm"` MUST be renamed to `a_stage1_target = "apre_wm" if wm_bundle is not None else "aout"` (and no comment or label in any of the 6 files may contain the substring `amix`, so a case-insensitive repo-wide check across all 6 target files returns **0** matches!).

### 2.3 Fail-Fast Post-Encode A/V Duration Parity Gate & Atomic Replace State Machine

```mermaid
stateDiagram-v2
    [*] --> EncodeTmp : FFmpeg writes tmp_part_mp4
    EncodeTmp --> CleanupAndRaise : non-zero exit / exception
    EncodeTmp --> ProbeTmp : ffprobe stream=codec_type,duration
    ProbeTmp --> CleanupAndRaise : missing video or audio stream
    ProbeTmp --> CleanupAndRaise : missing / NaN / <=0 video_dur or audio_dur
    ProbeTmp --> CheckDelta : both stream durations finite & > 0
    CheckDelta --> CleanupAndRaise : abs(audio_dur - video_dur) > 0.10s
    CheckDelta --> AtomicReplace : abs(audio_dur - video_dur) <= 0.10s
    AtomicReplace --> [*] : os.replace(tmp_part_mp4, final_out) -> return telemetry dict
    CleanupAndRaise --> [*] : best-effort unlink(tmp_part_mp4) -> raise WatermarkError / RuntimeError
```

**Strict Parity Gate Rules (No Silent Masking):**
1. **Never fall back to `format.duration`** inside the post-encode parity gate: both `v_stream["duration"]` and `a_stream["duration"]` MUST be explicitly present, finite, and strictly `> 0.0` in the encoded MP4 (`libx264` + `aac` + `-movflags +faststart` always emits both on FFmpeg 6.1.1 and 9.0.1).
2. **Threshold:** `MAX_AV_DURATION_DELTA_SEC = 0.10` (`abs(out_a_dur - out_v_dur) > 0.10` fails fast).
3. **Guaranteed Cleanup Before Re-Raise:** On ANY failure during encode, post-encode probe, or parity check, delete `tmp_mp4` / `tmp_out` / `tmp_master` (ignoring `OSError` if already absent) and raise BEFORE `os.replace(...)` so the target path is never created or corrupted and upstream callers (`apply_watermark_on_gcs_object`, `package_and_publish_web_delivery`, FIFO batch drainers) abort cleanly before any GCS upload.

### 2.4 Critical Caller & Test-Harness Compatibility Invariants (Must Preserve)

1. **`tests/test_fs036_long_clips_keyframes_chaining.py` AST Extraction Contract (L1300–L1355):**
   - `test_fs036` AST-extracts **ONLY** `["_wm_extract_config", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` from `MiniMax_H3_Episode_Engine.ipynb` Cell[6], and **ONLY** `["resolve_clip_continuation_nb", "partition_episode_render_segments", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]` from `MiniMax_H3_Episode_Batch.ipynb` Cell[5].
   - **Architectural Rule:** Neither `_probe_media_info` nor `stitch_episode_with_music_bed` nor `_apply_platodoom_watermark_standalone` may call ANY newly introduced top-level helper function or top-level constant outside existing extracted names (unless prefixed `_WM_` in cells where `_WM_*` assignments are extracted — even better, keep everything self-contained!).
   - **No-`math`-Import Invariant in `Batch Cell[5]` & `Engine Cell[6]`:** Empirically observed during planning: `MiniMax_H3_Episode_Batch.ipynb` Cell[5] does NOT import `math` or `_wm_math` at top level, and `MiniMax_H3_Episode_Engine.ipynb` Cell[6] imports `import math as _wm_math` (not `math`). Therefore, all notebook duration validation helpers MUST use a tiny nested helper using pure Python builtins (`val = float(raw); return val if (val > 0.0 and val == val and val != float("inf")) else None`), incurring **zero** new module-level symbol dependencies!
2. **`tests/test_fs038_part2_colab_graphs.py` Boundary Assertions (L873–L886):**
   - Preserve exact function names (`stitch_episode_with_music_bed`, `_apply_platodoom_watermark_standalone`, `_wm_extract_config`), the `# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark` comment, and exact cell counts/indices across all 5 notebooks (`Engine=7`, `Turbo8=6`, `Batch=6`, `Swap=6`, `SwapBatch=6`).
3. **Character Swap Unwatermarked Silent-Video Contract:**
   - Do NOT require audio inside `_probe_mp4` in `Character_Swap.ipynb` Cell[5] or `Character_Swap_Batch.ipynb` Cell[5]: unwatermarked (`wm_en=False`) swap videos may legitimately have no audio stream. The A/V parity gate executes inside `_apply_platodoom_watermark_standalone`, which always outputs both video and audio (`[aout]` from `[abase]` + `[asfx]`).
4. **Byte-for-Byte Identity of `_apply_platodoom_watermark_standalone` Across All 5 Notebooks:**
   - Currently all 5 notebook definitions (`Engine Cell[6]`, `Episode_Batch Cell[1]`, `Turbo8 Cell[5]`, `Character_Swap Cell[5]`, `Character_Swap_Batch Cell[1]`) are 100% byte-for-byte identical (`sha256[:12] == 90cea81ed973`). After Part 3 remediation, all 5 definitions MUST remain **100% byte-for-byte identical** to eliminate drift.

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Module 1: `platodoom/watermark.py`

#### Constant & Helper
- **`MAX_AV_DURATION_DELTA_SEC: float = 0.10`** (module constant right below `MIN_VIDEO_DURATION_SEC`).
- **`_parse_positive_duration(raw: Any) -> Optional[float]`** *(private helper)*:
  - **Input:** Raw `ffprobe` duration string/number/None (e.g., `"15.083333"`, `"N/A"`, `None`, `""`).
  - **Behavior:** Converts via `float(raw)`; returns `val` iff `math.isfinite(val) and val > 0.0`, else `None`. Never coerces invalid/missing values to `0.0`.

#### Function: `probe_video_for_watermark(video_path: Path | str, *, source_name: Optional[str] = None) -> Dict[str, Any]`
- **Signature:** Unchanged.
- **FFprobe Query Change:** Extend `stream=` entry list to include `duration`:
  `format=duration,size,format_name:format_tags=comment,description,encoder:stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,avg_frame_rate,nb_frames,sample_rate,channels,duration`
- **Duration Extraction Logic:**
  - `video_duration_sec = _parse_positive_duration(v_stream.get("duration"))`
  - `audio_duration_sec = _parse_positive_duration(a_stream.get("duration")) if a_stream is not None else None`
  - `format_duration_sec = _parse_positive_duration(fmt.get("duration"))`
  - `duration = video_duration_sec if video_duration_sec is not None else (format_duration_sec or 0.0)`
- **Output Schema (backward-compatible + additive):**
  - Preserves all 13 existing keys: `path`, `width`, `height`, `even_width`, `even_height`, `fps`, `duration_sec` (`round(duration, 4)`), `size_bytes`, `has_audio`, `video_codec`, `audio_codec`, `watermark_marker_present`, `already_watermarked`.
  - Adds 2 additive keys:
    - `video_duration_sec: Optional[float]` (`round(video_duration_sec, 6)` or `None`)
    - `audio_duration_sec: Optional[float]` (`round(audio_duration_sec, 6)` or `None`)

#### Function: `apply_platodoom_watermark(...) -> Dict[str, Any]`
- **Signature:** Unchanged (`input_video`, `output_video`, `*, logo_path=None, duration_sec=DEFAULT_WATERMARK_DURATION_SEC, crf=15.0, allow_double_watermark=False, progress_cb=None, env=None`).
- **Duration Source:** Uses `float(info["video_duration_sec"] or info["duration_sec"])` for `eff_win`, `tail_seek`, and `generate_watermark_stream_bundle(..., total_duration_sec=...)` so `[vout]` and `[aout]` share exact video duration `total_dur`.
- **Filtergraph Updates (replaces lines 912–925):**
  - `[asfx]` (unchanged, verified exact `total_dur` 48 kHz fltp stereo):
    `f"[3:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS[asfx]"`
  - `[abase]` (`info["has_audio"] == True`):
    `f"[0:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{total_dur:.6f},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase]"`
  - `[abase]` (`info["has_audio"] == False`):
    `f"anullsrc=channel_layout=stereo:sample_rate=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{total_dur:.6f},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS[abase]"`
  - `[aout]` (zero `amix`, single unity-gain limiter):
    `"[abase][asfx]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]"`
- **Post-Encode Parity Gate & Cleanup (BEFORE `os.replace(tmp_mp4, out_path)`):**
  - Wrap `subprocess.run(cmd, ...)`, `out_probe = probe_video_for_watermark(tmp_mp4)`, and parity checks so any exception best-effort unlinks `tmp_mp4` before re-raising.
  - Validate:
    1. `out_probe["has_audio"]` is `True` — else raise `WatermarkError("WATERMARK_OUTPUT_INVALID", "Post-processed MP4 is missing the expected audio stream.", status_code=500, details={"output_path": str(out_path)})`.
    2. `out_v_dur = out_probe.get("video_duration_sec")` and `out_a_dur = out_probe.get("audio_duration_sec")` are both non-None finite positive floats — else raise `WatermarkError("WATERMARK_OUTPUT_INVALID", f"Post-processed MP4 has invalid stream durations (video={out_v_dur}, audio={out_a_dur}).", status_code=500, details={"video_duration_sec": out_v_dur, "audio_duration_sec": out_a_dur})`.
    3. `av_delta = abs(float(out_a_dur) - float(out_v_dur))` satisfies `av_delta <= MAX_AV_DURATION_DELTA_SEC` — else raise `WatermarkError("WATERMARK_AV_DURATION_MISMATCH", f"Post-processed MP4 failed A/V duration parity gate: video={out_v_dur:.4f}s, audio={out_a_dur:.4f}s, delta={av_delta:.4f}s > {MAX_AV_DURATION_DELTA_SEC:.2f}s.", status_code=500, details={"video_duration_sec": round(out_v_dur, 6), "audio_duration_sec": round(out_a_dur, 6), "av_duration_delta_sec": round(av_delta, 6), "max_delta_sec": MAX_AV_DURATION_DELTA_SEC})`.
  - Note: `WatermarkError` inherits from `RuntimeError`, satisfying both `RuntimeError` callers/tests and `platodoom/films.py` `WatermarkError.to_payload()` job error reporting.
- **Output Schema (backward-compatible + additive):**
  - Preserves all 11 existing keys (`ok`, `output_path`, `width`, `height`, `fps`, `duration_sec`, `size_bytes`, `has_audio`, `watermark_window_sec`, `watermark_marker`, `elapsed_sec`).
  - Adds 3 additive keys: `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec`.

---

### 3.2 Module Group 2: `_apply_platodoom_watermark_standalone` (All 5 Colab Notebooks — Byte-for-Byte Identical)

**Target Locations (all 5 MUST have identical source text):**
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **Cell[6]**
2. `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **Cell[1]**
3. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` — **Cell[5]**
4. `notebooks/MiniMax_H3_Character_Swap.ipynb` — **Cell[5]**
5. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` — **Cell[1]**

#### Function Contract: `_apply_platodoom_watermark_standalone(input_mp4: str, output_mp4: str, *, logo_path: str, duration_sec: float = _WM_DEFAULT_DURATION_SEC, crf: float = 16.0) -> dict`
- **Signature:** Unchanged.
- **Nested Pure-Builtin Duration Parser:**
  - Define nested `def _parse_pos_dur(val):` inside the function (zero dependency on `math` or `_wm_math`): tries `v = float(val)`, returns `v` iff `v > 0.0 and v == v and v != float("inf")`, else `None`.
- **Input Probe Update:**
  - Add `duration` to `stream=`:
    `["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate,r_frame_rate,duration", "-of", "json", input_mp4]`
  - `v_dur = _parse_pos_dur(vs.get("duration"))`
  - `fmt_dur = _parse_pos_dur((info.get("format") or {}).get("duration"))`
  - `dur = v_dur if v_dur is not None else (fmt_dur or 0.0)`
- **Audio Filtergraph Updates:**
  - `[asfx]`: `f"[3:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={d_ms}|{d_ms},apad=whole_dur={b['end']:.6f},atrim=0:{b['end']:.6f},asetpts=PTS-STARTPTS[asfx]"`
  - `[abase]` (`as_ is not None`):
    `f"[0:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{b['end']:.6f},apad=whole_dur={b['end']:.6f},atrim=0:{b['end']:.6f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase]"`
  - `[abase]` (`as_ is None`):
    `f"anullsrc=channel_layout=stereo:sample_rate=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{b['end']:.6f},apad=whole_dur={b['end']:.6f},atrim=0:{b['end']:.6f},asetpts=PTS-STARTPTS[abase]"`
  - `[aout]`:
    `"[abase][asfx]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]"`
- **Post-Encode Parity Gate & Cleanup (BEFORE `os.replace(tmp_out, output_mp4)`):**
  - Wrap encode + post-encode `ffprobe` + parity check inside `try: ... except Exception:` that best-effort removes `tmp_out` (`if os.path.exists(tmp_out): os.remove(tmp_out)`) before re-raising.
  - Probe `tmp_out` with `["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,duration", "-of", "json", tmp_out]`.
  - Assert both `out_vs` (video stream) and `out_as` (audio stream) exist — else raise `RuntimeError(...)`.
  - Parse `out_v_dur = _parse_pos_dur(out_vs.get("duration"))` and `out_a_dur = _parse_pos_dur(out_as.get("duration"))`; assert both are non-None — else raise `RuntimeError(...)`.
  - Compute `av_delta = abs(out_a_dur - out_v_dur)`; assert `av_delta <= 0.10` — else raise `RuntimeError(f"Watermarked MP4 '{output_mp4}' failed A/V duration parity gate: video={out_v_dur:.4f}s, audio={out_a_dur:.4f}s, delta={av_delta:.4f}s > 0.10s.")`.
  - Execute `os.replace(tmp_out, output_mp4)` ONLY after passing parity gate.
- **Output Schema (backward-compatible + additive):**
  - Preserves all 6 existing keys (`enabled`, `applied`, `duration_sec`, `logo_path`, `marker`, `elapsed_sec`) + adds `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec`.

---

### 3.3 Module Group 3: Episode Mastering (`_probe_media_info` & `stitch_episode_with_music_bed`)

**Target Locations:**
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **Cell[6]**
2. `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **Cell[5]**

#### Function: `_probe_media_info(path: str) -> dict` (Identical contract in Engine Cell[6] & Batch Cell[5])
- **Signature:** Unchanged.
- **FFprobe Query Update:** Add `duration` to `stream=`:
  `"format=duration,bit_rate:stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,nb_frames,sample_rate,channels,duration"`
- **Nested Pure-Builtin Duration Parser:** Same `_parse_pos_dur` (zero `math` import dependency!).
- **Output Schema (backward-compatible + additive):**
  - Preserves all 5 existing keys: `duration` (`float`), `bit_rate` (`float`), `video` (`dict`), `audio` (`dict`), `has_audio` (`bool`).
  - Adds 2 additive keys:
    - `video_duration`: `float | None` (from `v_stream.get("duration")`)
    - `audio_duration`: `float | None` (from `a_stream.get("duration")`)

#### Function: `stitch_episode_with_music_bed(...) -> dict`
- **Preserve Exact Distinct Signatures & Existing Return Keys:**
  - **Engine Cell[6]:** `(episode_dir: str, episode: dict, *, music_path: str | None = None, studio_root: str | None = None) -> dict`
    - Returns: `ok`, `master_path`, `clip_count`, `segment_count`, `duration_sec`, `music_mixed`, `watermark_applied`, `watermark_duration_sec`, `elapsed_sec` + additive `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec`.
  - **Batch Cell[5]:** `(episode_dir: str, episode: dict, *, music_path: str | None = None, watermark_override: bool | None = None) -> dict`
    - Returns: `master_path`, `duration_sec`, `music_mixed`, `watermark_applied`, `elapsed_sec` + additive `video_duration_sec`, `audio_duration_sec`, `av_duration_delta_sec`.
- **Shared Audio Mastering & Parity Logic (identical filtergraph topology & parity gate in both Engine Cell[6] and Batch Cell[5]):**
  1. **Video-Anchored Clip & Episode Durations:**
     - `clip_v_durs = [ci["video_duration"] if (ci.get("video_duration") is not None and ci["video_duration"] > 0.1) else ci["duration"] for ci in clip_infos]`
     - `total_video_dur = sum(clip_v_durs)`
     - `last_clip_dur = clip_v_durs[-1]`
     - Inside clip loop: `dur_i = clip_v_durs[i]`.
  2. **Per-Clip Audio `[a{i}]`:**
     - `has_audio == True`: `f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{dur_i:.6f}{fade_tail},apad=whole_dur={target_dur:.6f},atrim=0:{target_dur:.6f},asetpts=PTS-STARTPTS[{a_lbl}]"`
     - `has_audio == False`: `f"anullsrc=channel_layout=stereo:sample_rate=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{target_dur:.6f},apad=whole_dur={target_dur:.6f},atrim=0:{target_dur:.6f},asetpts=PTS-STARTPTS[{a_lbl}]"`
  3. **`[adial]` Exact Full-Duration Alignment:**
     - `clip_count == 1`: `f"{a_labels[0]}aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[adial]"`
     - `clip_count > 1`: Chain `acrossfade=d={xfade_sec:.6f}:c1=tri:c2=tri` ending at `[adial_raw]`, followed by `f"[adial_raw]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[adial]"`.
  4. **Stage 1 & Stage 2 Mixing (Exact 6-Case Matrix from §2.2):**
     - `a_stage1_target = "apre_wm" if wm_bundle is not None else "aout"`
     - `stage1_lim = "" if wm_bundle is not None else ",alimiter=limit=0.95:level=false"`
     - `[mbed]` (infinite `-stream_loop -1` bounded BEFORE `apad`): `f"[{music_idx}:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{total_video_dur:.6f},apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS,volume={music_gain_db:.2f}dB,afade=t=out:st={fade_start:.6f}:d={eff_fade:.6f}[mbed]"`
     - `[mduck]` (post-`sidechaincompress` mandatory full-duration re-alignment): `f"[mbed][adial_sc]sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250,aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[mduck]"`
     - All merges use `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`.
     - Single `alimiter=limit=0.95:level=false` applied exclusively at final `[aout]` (`acopy[apre_wm]` when `has_music=False` & `wm_bundle != None`; zero limiter on `[apre_wm]`).
     - Stage 2 `[abase_wm]` re-aligned (`aresample+aformat+apad+atrim+asetpts+afade`) before final `[abase_wm][asfx_wm]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]`.
  5. **Inline Post-Encode A/V Duration Parity Gate & Temp Cleanup (ZERO new top-level helpers!):**
     - Wrap `subprocess.run(cmd, ...)`, `out_info = _probe_media_info(tmp_master)`, and parity checks in `try: ... except Exception:` that best-effort removes `tmp_master` before re-raising.
     - Verify `out_info["video"]` and `out_info["audio"]` are truthy; verify `out_v_dur = out_info.get("video_duration")` and `out_a_dur = out_info.get("audio_duration")` are non-None finite `> 0.0`; verify `av_delta = abs(out_a_dur - out_v_dur) <= 0.10`.
     - Raise `RuntimeError` with full diagnostic context (`episode_id`, `video_duration`, `audio_duration`, `delta`, `0.10s`) on any breach BEFORE `os.replace(tmp_master, master_path)`.

---

### 3.4 Module 4 (New Test Suite): `tests/test_fs038_part3_audio_mastering.py`

Must be runnable via `/opt/homebrew/bin/pytest` (`/opt/homebrew/opt/python@3.13/bin/python3.13`, which has Pillow `13.0.0` + NumPy `2.4.6` installed) and self-contained on any clone while automatically exercising FFmpeg `6.1.1` when present on the host:

| Test Group | Coverage & Exact Assertions |
|---|---|
| **T1. Static Codebase & Notebook Integrity Audit** | (a) All 5 `.ipynb` files parse as valid JSON with unchanged cell counts (`7, 6, 6, 6, 6`) and every code cell compiles via `ast.parse`; (b) **ZERO** case-insensitive `amix` occurrences across all 6 target surfaces (`platodoom/watermark.py` + all 5 notebooks); (c) **ZERO** `alimiter` invocations lacking `:level=false` across all 6 surfaces; (d) ALL 5 notebook copies of `_apply_platodoom_watermark_standalone` are **100% byte-for-byte identical**; (e) `stitch_episode_with_music_bed` in Engine Cell[6] & Batch Cell[5] uses `apre_wm` (never `amix_pre_wm`), applies `apad=whole_dur=` immediately after `sidechaincompress`, and applies `alimiter=limit=0.95:level=false` strictly once per executed graph. |
| **T2. Live `platodoom/watermark.py` Execution (FFmpeg 9.0.1 + Conditional FFmpeg 6.1.1 `-threads 13`)** | Runs real `apply_platodoom_watermark` against synthesized `24fps` H.264 + `32 kHz` AAC MP4 (audio shorter by `8ms`, mirroring `15.075s / 15.083s`), silent MP4 (`-an`), and audio-longer-than-video MP4 (`v=4.0s, a=4.6s`). Asserts `|audio_dur - video_dur| <= 0.10s`, end-of-clip tone energy preserved within `<= 0.5 dB` of raw input (not muted), CRT shutdown SFX present in final `0.30s`, unintended mid-clip gain boost `<= 0.10 dB`, and `video_duration_sec` / `audio_duration_sec` / `av_duration_delta_sec` telemetry populated. |
| **T3. Live AST-Extracted `_apply_platodoom_watermark_standalone` (All 5 Notebooks)** | AST-extracts and executes `_apply_platodoom_watermark_standalone` (verifying `Turbo8`, `Swap`, `SwapBatch`, `Engine`, `Batch`) on real audio + silent inputs, asserting `<= 0.10s` parity, end-of-clip audio energy preserved, and zero gain boost. |
| **T4. Live AST-Extracted `stitch_episode_with_music_bed` (Engine Cell[6] & Batch Cell[5] — All 6 Matrix Cases + 2-Clip `acrossfade`)** | Executes **all 6 `(has_music, ducking_enabled, wm_bundle)` combinations** on Engine Cell[6] and Batch Cell[5] (including 1-segment AND 2-segment `acrossfade` mixed audio+silent clips!), inspecting BOTH the emitted `-filter_complex` string (zero `amix`, exactly `1` `alimiter=limit=0.95:level=false`) AND the real encoded output MP4 (`|a_dur - v_dur| <= 0.10s`, end-of-clip dialogue RMS preserved, zero double-limiter gain boost, CRT shutdown SFX present when `wm_bundle` enabled). |
| **T5. Empirical FFmpeg 6.1.1 (`-threads 13`) + Real `chain_01_to_02.mp4` Regression Proof** | When `/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/scratch/agent5_audio/ff61_env/bin/ffmpeg` exists on host: prepends a temp `PATH` wrapper invoking real FFmpeg `6.1.1` with `-threads 13` before the first `-i` (and real `ff61_env/bin/ffprobe`) and executes `apply_platodoom_watermark`, extracted `_apply_platodoom_watermark_standalone`, and extracted `stitch_episode_with_music_bed` (both watermark-only AND watermark + ducked music bed!) on real `chain_01_to_02.mp4` (if present, else synthesized 15.083s 24fps + 32kHz MP4). Asserts `|a_dur - v_dur| <= 0.10s`, `"cards"` (`14.50..14.70s`) RMS within `<= 0.5 dB` of raw input (NOT `-240 dB`!), CRT shutdown SFX (`14.80..15.05s`) present, and unintended gain boost `<= 0.10 dB`. |
| **T6. Real-Binary Negative Fail-Fast Parity Gate Tests (All 3 Engines)** | Prepends a temp `PATH` `ffmpeg` shim that uses real `ffmpeg` to emit (a) a real MP4 whose audio is `0.50s` shorter than video (`4.0s` video / `3.5s` audio) and (b) a real video-only MP4 (`-an`), while `ffprobe` remains real `ffprobe`. Calls `apply_platodoom_watermark`, `_apply_platodoom_watermark_standalone`, Engine `stitch_episode_with_music_bed`, and Batch `stitch_episode_with_music_bed`. Asserts: (1) explicit `WatermarkError` (`WATERMARK_AV_DURATION_MISMATCH` / `WATERMARK_OUTPUT_INVALID`, `isinstance(..., RuntimeError)`) or `RuntimeError` raised with duration/delta diagnostics; (2) temp `.part.mp4` cleaned up from disk; (3) final destination MP4 is NOT created/overwritten. |

---

## 4. Dependency Graph & Stage 3 Execution DAG

### 4.1 Module & Function Dependency Graph

```mermaid
graph TD
    subgraph P1["Phase 1: Core Local Watermark Engine"]
        WM_CONST["platodoom/watermark.py: MAX_AV_DURATION_DELTA_SEC & _parse_positive_duration"]
        WM_PROBE["platodoom/watermark.py: probe_video_for_watermark (+stream duration)"]
        WM_APPLY["platodoom/watermark.py: apply_platodoom_watermark (amerge+pan, single limiter, parity gate)"]
        WM_CONST --> WM_PROBE --> WM_APPLY
    end

    subgraph P2["Phase 2: Canonical Standalone Watermarker (5 Notebooks — Byte-for-Byte Identical)"]
        NB_WM_SPEC["Canonical _apply_platodoom_watermark_standalone source block"]
        NB_ENG_WM["MiniMax_H3_Episode_Engine.ipynb Cell[6]"]
        NB_BAT_WM["MiniMax_H3_Episode_Batch.ipynb Cell[1]"]
        NB_T8_WM["MiniMax_H3_Prompt_Lab_Turbo8.ipynb Cell[5]"]
        NB_SW_WM["MiniMax_H3_Character_Swap.ipynb Cell[5]"]
        NB_SWB_WM["MiniMax_H3_Character_Swap_Batch.ipynb Cell[1]"]
        NB_WM_SPEC --> NB_ENG_WM & NB_BAT_WM & NB_T8_WM & NB_SW_WM & NB_SWB_WM
    end

    subgraph P3["Phase 3: Episode Stitchers (2 Notebooks)"]
        ENG_PRB["Engine Cell[6]: _probe_media_info (+stream duration)"]
        ENG_ST["Engine Cell[6]: stitch_episode_with_music_bed (6-case amerge+pan, post-SC apad, single limiter, inline parity gate)"]
        BAT_PRB["Batch Cell[5]: _probe_media_info (+stream duration)"]
        BAT_ST["Batch Cell[5]: stitch_episode_with_music_bed (6-case amerge+pan, post-SC apad, single limiter, inline parity gate)"]
        NB_ENG_WM --> ENG_PRB --> ENG_ST
        NB_BAT_WM --> BAT_PRB --> BAT_ST
    end

    subgraph P4["Phase 4: Comprehensive Verification & Regression Gates"]
        T_NEW["Create tests/test_fs038_part3_audio_mastering.py (T1..T6)"]
        T_RUN_P3["Run pytest tests/test_fs038_part3_audio_mastering.py (FF 9.0.1 + FF 6.1.1 -threads 13)"]
        T_RUN_REG["Run regression suite: test_fs038_part1 + test_fs038_part2 + test_fs036 + test_fs033"]
        T_AUDIT["Repo-wide static audit: 0 amix, valid JSON/AST, exact 6-surface git diff"]
        WM_APPLY & NB_T8_WM & NB_SW_WM & NB_SWB_WM & ENG_ST & BAT_ST --> T_NEW --> T_RUN_P3 --> T_RUN_REG --> T_AUDIT
    end
```

### 4.2 Explicit Sequential vs. Parallel Execution Schedule (Single-Owner `architecture-implementer`)

| Stage | Execution Mode | Tasks | Dependencies | Exit Gate (`{correct required outputs}`) |
|---|---|---|---|---|
| **Step 1** | Sequential | Update `platodoom/watermark.py` (`MAX_AV_DURATION_DELTA_SEC`, `_parse_positive_duration`, `probe_video_for_watermark`, `apply_platodoom_watermark`) | None | `py_compile` clean; zero `amix` in `platodoom/watermark.py`; `test_fs033_wipe_and_metadata.py` passes |
| **Step 2** | Parallelizable across independent files (apply identical block to all 5 notebooks via deterministic JSON cell updater script or batched edits; note `Engine Cell[6]` and `Batch` share files with Step 3 so either edit `Turbo8`/`Swap`/`SwapBatch` in parallel with `Engine`/`Batch` or update each `.ipynb` once cleanly) | Update `_apply_platodoom_watermark_standalone` identically across all 5 notebooks (`Engine Cell[6]`, `Episode_Batch Cell[1]`, `Turbo8 Cell[5]`, `Character_Swap Cell[5]`, `Character_Swap_Batch Cell[1]`) | Step 1 (locks exact filtergraph & error semantics) | All 5 `.ipynb` valid JSON; all code cells `ast.parse` clean; SHA-256 of `_apply_platodoom_watermark_standalone` identical across all 5 notebooks |
| **Step 3** | Parallelizable across `Engine` & `Batch` | Update `_probe_media_info` and `stitch_episode_with_music_bed` in `MiniMax_H3_Episode_Engine.ipynb` Cell[6] and `MiniMax_H3_Episode_Batch.ipynb` Cell[5] | Step 2 (avoids colliding edits to `Engine` / `Batch` JSON) | Zero `amix` substrings across all 6 files; every `alimiter` has `:level=false`; zero new top-level helpers called by `stitch_episode_with_music_bed` |
| **Step 4** | Sequential | Author `tests/test_fs038_part3_audio_mastering.py` implementing **T1–T6** | Steps 1–3 | Test module parses cleanly; self-contained synthetic fixtures + conditional FFmpeg 6.1.1 `-threads 13` harness |
| **Step 5** | Sequential verification batch (single chained shell command) | Run `/opt/homebrew/bin/pytest -v tests/test_fs038_part3_audio_mastering.py tests/test_fs038_part1_compiler_and_studio.py tests/test_fs038_part2_colab_graphs.py tests/test_fs036_long_clips_keyframes_chaining.py tests/test_fs033_wipe_and_metadata.py` + `git diff --stat` scope check | Step 4 | **0 failures, 0 skipped critical assertions on host (FFmpeg 6.1.1 + 9.0.1 both executed & green)**; `git diff --name-only` contains ONLY the 6 production surfaces + `tests/test_fs038_part3_audio_mastering.py` |

### 4.3 Runtime Verification Commands & Objectively Measurable Exit Criteria

Stage 3 (`architecture-implementer`) MUST verify ALL of the following before completing:

1. **Zero-`amix` & Single-Unity-Limiter Audit Across All 6 Production Files:**
   - Case-insensitive scan across `platodoom/watermark.py` and all 5 `notebooks/MiniMax_H3_*.ipynb` returns **`0`** matches for `amix`.
   - Every `alimiter=` across all 6 files includes `:level=false` (`0` bare `alimiter=limit=0.95` occurrences).
   - SHA-256 of AST-extracted `_apply_platodoom_watermark_standalone` is identical across all 5 notebooks.
2. **Notebook Structural Integrity:**
   - All 5 `.ipynb` files parse via `json.loads`, preserve exact cell counts (`7, 6, 6, 6, 6`), compile every code cell via `ast.parse`, and contain zero leaked credentials/tokens.
3. **Live Pytest Verification (Python 3.13 + Pillow + NumPy + FFmpeg 9.0.1 + FFmpeg 6.1.1 `-threads 13`):**
   - `/opt/homebrew/bin/pytest -v tests/test_fs038_part3_audio_mastering.py` -> **100% PASS**, proving:
     - `|audio_dur - video_dur| <= 0.10s` on both FFmpeg 6.1.1 (`-threads 13`) and FFmpeg 9.0.1 across standalone watermarker (audio, silent, long-audio) and all 6 stitcher `(has_music, ducking_enabled, wm_bundle)` combinations (1-clip and 2-clip `acrossfade`).
     - End-of-clip dialogue RMS (`14.50..14.70s`) within `<= 0.5 dB` of raw input (NOT muted to `-240 dB`), CRT shutdown SFX (`14.80..15.05s`) present, unintended gain boost `<= 0.10 dB`.
     - Negative real-binary parity gate tests fail fast, clean up temp `.part.mp4`, and never touch target output.
   - `/opt/homebrew/bin/pytest -v tests/test_fs038_part1_compiler_and_studio.py tests/test_fs038_part2_colab_graphs.py tests/test_fs036_long_clips_keyframes_chaining.py tests/test_fs033_wipe_and_metadata.py` -> **100% PASS** (zero regressions).
4. **Strict Scope Diff Gate:**
   - `git diff --name-only` lists **strictly** the 6 production surfaces plus `tests/test_fs038_part3_audio_mastering.py` (zero unintended edits to Cells 1–5 video graphs, `platodoom/*.py` outside `watermark.py`, `web/`, or `.sandcastle/`).

