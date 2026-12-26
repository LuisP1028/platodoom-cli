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
