# Implementation Blueprint (Auto-Bridged Stage 2 for FS-043 Part 4 Run `20261227T223311-059-3o0c`)

## FS-043 PART 4 OF 4 Governance, Colab Audio-Guided Video & Pristine 48 kHz Re-Mux Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`). Preserve all FS-038 & FS-042 Choice A relay invariants (`--cache-none`, zero `POST /free`, `39f`/`51m` grid, `seam_video_holdback_frames=5`, `LTXVAudioVAEDecode`, `-filter_complex_script`, `>32` batching). Never raw-blend MiniMax-H3 BigVGAN speech with the pristine 48 kHz Voice Studio master!
- **STRICT PART 4 SCOPE ONLY (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` & Part 4 pytest/ffmpeg suites):**
  - **IN SCOPE:**
    1. **Preflight Staging & Exact Sample Integrity Gate (§6.1, EC-14):**
       - When a clip has `dialogue_track.mode == 'voice_studio_locked'`, download `assembled_guide_32k_gcs_path` and `assembled_master_48k_gcs_path` from GCS and probe sample rate, channels, and exact sample count (`32000 Hz`, 2 ch, `T_aud * 800`, `% 800 == 0` for guide; `48000 Hz`, 2 ch, `T_aud * 1200` for master).
       - Fail fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` on any missing/corrupted/mismatched file before submitting to ComfyUI — never fall back to unguided synthesis.
    2. **ComfyUI Audio-Guided Graph Contract Across All 3 Episode Notebooks (§6.2, EC-09, EC-10, EC-15):**
       - Pass ZERO `ref_audios.ref_audio_*` inputs to `MiniMaxH3ReferenceToVideo` on dialogue-locked clips.
       - Unconditionally bypass `fal/MiniMax-H3-Realism-People-LoRA` (`r34l1sm`) on dialogue-locked clips even when channel defaults enable Realism LoRA, logging explicit diagnostic event `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`.
       - On stock Base 20-step dialogue-locked clips, enforce ComfyUI's official `'simple'` scheduler with `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)` (keeping Turbo 8-step compatibility on Turbo8 draft mode, also with zero Realism LoRA).
       - Wire core `LoadAudio` (staged 32 kHz guide WAV) -> core `MiniMaxH3AddGuide(positive=active_pos, latent=active_latent, audio_vae=['4', 0], audio=[guide_audio_id, 0], frame_idx=0 if standalone else 39)` chained cleanly with `MiniMaxH3LatentTailGuide` (for `chain_from_previous=True`) and any optional visual keyframe guides (`start_frame` on standalone; `end_frame` on standalone or chained).
    3. **Pristine 48 kHz Dialogue Substitution, Uniform Mixed-Episode Assembly & `dialogue_track_hash` Invalidation (§6.3, EC-11, EC-12):**
       - Preserve MiniMax-H3's 65-token latent audio tail (`relay/clip_<tok>_tail_audio.latent`) on non-terminal chained clips so Clip `N+1` receives seamless latent continuity.
       - For dialogue-locked clips, encode the pristine staged `48 kHz` `master_48k.wav` losslessly as that clip's elementary audio stream (`relay/clip_<tok>_audio.flac` at `48000 Hz` stereo, exact `T_aud * 1200` samples) — completely substituting H3's 32 kHz BigVGAN decoded speech (zero comb-filtering!).
       - For non-dialogue-locked clips in the same episode, upsample their lossless `LTXVAudioVAEDecode` FLAC cleanly from `32000 Hz` to uniform `48000 Hz` stereo so mixed episodes (dialogue-locked + non-verbal + chained relay) assemble smoothly through FS-042's `-filter_complex_script` & `>32` hierarchical FFmpeg stitcher with zero sample-rate mismatch or A/V drift.
       - Preserve/tune speech-aware channel background music ducking (`-10..-14 dB` under dialogue with smooth attack/release, `-16.0 LUFS` ± 1.0 LU master loudness, `<= -1.5 dBFS` true peak) and `{Web Delivery Packaging}` parity.
       - Persist `dialogue_track_hash` in per-clip relay checkpoint metadata (`relay_meta.json`); invalidate any clip (and its downstream chained relay clips) whose `dialogue_track_hash` changed during crash-resume or `REROLL_CLIP` while preserving unaffected earlier clips.
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT edit ANY `platodoom/*.py` files, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{1,2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks and Part 4 verification suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part4_colab_audio_guided_rendering.py` testing extracted notebook helpers across Engine, Turbo8 & Batch: (1) standalone (`frame_idx=0`) and FS-042 chained (`frame_idx=39` + `MiniMaxH3LatentTailGuide` + `end_frame`) graph construction with zero `ref_audios`, Realism LoRA bypassed (`DIALOGUE_LOCK_REALISM_LORA_BYPASSED`), and `'simple'` scheduler on Base 20-step; (2) `DIALOGUE_GUIDE_SAMPLE_MISMATCH` preflight fail-fast on bad sample count/rate; (3) `dialogue_track_hash` selective invalidation on `REROLL_CLIP`/resume; (4) real local `ffmpeg`/`ffprobe` mixed-episode stitching combining a pristine `48 kHz` dialogue-locked clip + a `32 kHz` non-verbal clip + a `39f`/`51m` chained dialogue-locked clip + channel music bed verifying uniform `48 kHz` stereo output, zero A/V drift, `-16 LUFS` ± 1.0 LU & `<= -1.5 dBFS` true peak; AND keep `tests/test_fs042_part3_colab_relay_engine.py`, `tests/test_fs042_part4_scalable_episode_assembly.py`, `tests/test_fs038_part3_audio_mastering.py`, and `tests/test_colab_drive_notebook_sync.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_043.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T223311-059-3o0c/refined-specification.md`, `wayfinder/20261227T223311-059-3o0c/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T223311-059-3o0c/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-043 Part 4 of 4 (Colab MiniMax-H3 Audio-Guided Video Engine, Preflight Sample Gate, Realism LoRA Bypass, `dialogue_track_hash` Relay Invalidation & Pristine 48 kHz Re-Mux)

**Run ID:** `20261227T223311-059-3o0c`  
**Owner:** `architecture-planner` (Sole Active Stage 2 Planner — Unified Architecture & DAG Specification)  
**Downstream Consumer:** `architecture-implementer` (Sole Active Stage 3 Implementer — Single Worktree, Zero Merge Collisions)  
**Authoritative Vocabulary (`LANGUAGE.md` & `RULE[user_global]`):** `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`.  
**Specification Scope Lock:** `functional_specification_043.md` §6.1–§6.3, §8.1 (Colab & assembly budgets), EC-09..EC-12, EC-14..EC-15, §9 #3 ONLY — building directly on merged Parts 1, 2 & 3 (`bb1fbd3`).

---

## 1. Governance, Strict Part 4 Edit Boundary & First-Principles Physical Model

### 1.1 Strict File Ownership Boundary
`architecture-implementer` owns ONLY the following four files:
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **7 cells (LOCKED)**. Edit Cells **3** (boot-skip Realism LoRA when all clips are dialogue-locked), **5** (dialogue preflight, audio-guided graph builders, `relay_meta.json`, pristine 48 kHz substitution & uniform mixed-episode normalization), and **6** (`stitch_episode_with_music_bed` only; `_apply_platodoom_watermark_standalone` is **READ-ONLY**). Cell 4 is **READ-ONLY** (already `--cache-none` + exact 29 official nodes).
2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` — **6 cells (LOCKED)**. Edit Cell **5** only (dialogue preflight, audio-guided Turbo8 graph builders, `relay_meta.json`, pristine 48 kHz substitution, uniform 48 kHz draft concat; `_apply_platodoom_watermark_standalone` is **READ-ONLY**). Cell 4 is **READ-ONLY**.
3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **6 cells (LOCKED)**. Edit Cell **5** only (dialogue preflight with `StructuralJobError`, 3-way audio-guided graph builders, `relay_meta.json`, pristine 48 kHz substitution, `stitch_episode_with_music_bed` 100% logic parity with Engine Cell 6). Cells 1 and 4 are **READ-ONLY** (`_apply_platodoom_watermark_standalone` in Cell 1 is **READ-ONLY**).
4. `tests/test_fs043_part4_colab_audio_guided_rendering.py` — New dedicated FS-043 Part 4 pytest/unittest + real local `ffmpeg`/`ffprobe` verification suite.

**STRICTLY OUT OF SCOPE (ZERO EDITS ALLOWED):**
- ALL `platodoom/*.py` files (`channels.py`, `dialogue_assembler.py`, `episode_compiler.py`, `films.py`, `films_colab.py`, `voice_studio.py`, `watermark.py`, `batch_queue.py`, etc.).
- `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`.
- `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/`.

### 1.2 First-Principles Physical Model & Empirically Grounded Design Decisions
Every parameter below was mathematically modeled and empirically verified against both local FFmpeg 9.0.1 and Colab-parity FFmpeg 6.1.1 before locking this design:

| # | Physical / Architectural Mechanism | Mathematical & Empirical Verification | Architectural Mandate |
|---|---|---|---|
| **M-01** | **Exact Audio-Token Alignment (`#15972` Zero-Crop & `39f`/`51m` Chaining)** | Video = `24 fps`, Audio Latent = `40 Hz` (`FRAME_RESCALE = 5/3`). `frame_idx = 39` -> `(5/3) * 39 = 65.0` exact integer audio tokens, sitting strictly outside `MiniMaxH3LatentTailGuide`'s `[0, 39)` guard. Every valid tier satisfies `N_guide_32k = T_aud * 800` (`% 800 == 0` -> `0` cropped samples in `MiniMaxH3AudioVAE`) and `N_master_48k = T_aud * 1200`. Across any chain `N_1 + sum(51 * m_i)`, `round((N_1 + sum(51*m_i)) * 40 / 24) == round(N_1 * 40 / 24) + sum(85 * m_i)` identically (`0.000 ms` cumulative drift for `1..∞` clips). | Enforce exact sample-count preflight gate (`DIALOGUE_GUIDE_SAMPLE_MISMATCH`) via pure-Python RIFF WAV parser + `ffprobe` fallback before every ComfyUI submission. Wire `MiniMaxH3AddGuide(audio=..., frame_idx=0)` on `unchained`/`chain_root` and `frame_idx=39` BEFORE `MiniMaxH3LatentTailGuide` on `chain_interior`/`chain_terminal`. |
| **M-02** | **Warm-Session Same-Size WAV Cache Collision Hazard** | Cell 1 `HeadlessGCSColabClient.download_to_path` short-circuits when `dst.is_file() and dst.stat().st_size == expected_size`. Two edited dialogue WAVs for the same frame tier (`243f`) have **bit-identical** file sizes (`1,296,044 B` guide; `1,944,044 B` master). Calling `download_cached` on a warm Batch VM or re-run would serve stale audio! | **NEVER** use `download_cached` for dialogue WAVs. Download atomically (`.dl.part` -> `os.replace`) into a **`dialogue_track_hash`-scoped local path** (`{ep_dir}/.dialogue_cache/c{tok}_{hash[:16]}/clip_{tok}_{guide_32k|master_48k}.wav`). Zero Cell 1 edits required. |
| **M-03** | **Zero BigVGAN Vocoder Degradation & Zero Comb-Filtering (P-02)** | Summing ComfyUI's decoded 32 kHz BigVGAN speech with the 48 kHz Voice Studio master causes comb-filtering. However, `MiniMaxH3LatentTailGuide` on Clip `N+1` requires the 65-token latent audio tail (`tail_audio.latent`) from Clip `N`'s latent space. | Keep `LTXVSeparateAVLatent` -> `LatentCut(dim="x", index=-65, amount=65)` -> `SaveLatent(..._tail_audio)` **100% unchanged** on `chain_root`/`chain_interior`. Completely **discard** ComfyUI's decoded 32 kHz audio on dialogue-locked clips and substitute pristine `master_48k.wav` (losslessly encoded to `48,000 Hz` stereo `relay_<tok>_audio.flac` with `sample_tolerance=0`, and remuxed with `-c:v copy` for standalone clips). |
| **M-04** | **Built-In `swr` 32 kHz -> 48 kHz Resampling Parity (Colab FFmpeg 6.1.1)** | Empirically verified on both FFmpeg 9.0.1 and FFmpeg 6.1.1: `aresample=48000,aformat=sample_fmts=s16:sample_rates=48000:channel_layouts=stereo,apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS` -> `-c:a flac -ar 48000 -ac 2` yields exact `duration_ts == n48` (`0`-sample error) with **ZERO `resampler=soxr`** dependency. | Use built-in `swr` exclusively for upsampling non-dialogue clips in mixed episodes. Never emit `resampler=soxr`. |
| **M-05** | **Speech-Aware Music Ducking & `-16.0 LUFS` True-Peak Mastering** | Empirically verified on **BOTH** FFmpeg 9.0.1 and FFmpeg 6.1.1 (`-17.0 LUFS` dialogue sidechain ducking `-13 dB` music bed): `sidechaincompress=threshold=0.02:ratio=5.00:attack=180:release=260:knee=2.82843` yields **bit-identical `12.49 dB` attenuation** (dead center of `10–14 dB` spec) with `180 ms` attack / `260 ms` release (inside `150–300 ms`). Audio-only `-vn` `ebur128=peak=true` Pass 1 via `filter_script_flag` runs in `< 0.8s` for 10 min audio without touching video; applying bounded scalar `volume={delta_db:.3f}dB` (`[-18, +12] dB`, `0 dB` on digital silence `<= -60 LUFS`) + strictly ONE final `alimiter=limit=0.812831:level=false` (`-1.8 dBFS` linear ceiling) guarantees **`-16.0 LUFS` ± 1.0 LU** and **true peak `<= -1.5 dBFS`**. | Gate this 2-pass dialogue mastering path strictly on `has_dialogue_locked_clips == True` inside `stitch_episode_with_music_bed`, keeping `not has_dialogue_locked_clips` 100% identical to FS-038/FS-042 (1 FFmpeg pass, `threshold=0.05`, `limit=0.95:level=false`, `<= 0.10 dB` shift without music). |
| **M-06** | **Existing Test Suite AST-Extraction Isolation** | `test_fs028`, `test_fs035`, `test_fs038_part2`, `test_fs038_part3`, `test_fs042_part3`, and `test_fs042_part4` AST-extract **fixed subsets** of existing function names into isolated namespaces that do **NOT** contain new top-level FS-043 helper functions, and `_InMemoryGCSClient` in `test_fs042_part3` ONLY implements `head_object`, `download_to_path`, and `upload_file` (NO `get_json`/`put_json`). | Every modified existing function (`build_*_clip_graph`, `build_*_relay_clip_graph`, `expected_relay_clip_counts`, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan`, `stitch_episode_with_music_bed`) MUST remain **100% AST-extraction self-contained** (inline logic / `globals().get(...)` safe fallbacks / local stdlib imports / `head_object` + `download_to_path` only). |

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 End-to-End Runtime Dataflow Diagram

```mermaid
flowchart TD
    GCS_IN["GCS Single Source of Truth<br/>episode.json + dialogue/clip_XX_guide_32k.wav<br/>+ dialogue/clip_XX_master_48k.wav + relay_meta.json"]
    DISCOVER["Episode Discovery & Partitioning<br/>partition_episode_render_segments()<br/>episode_has_dialogue_lock flag"]
    BOOT_OPT["Engine Cell 3 Only:<br/>Skip Realism LoRA download if<br/>ALL clips dialogue-locked"]

    GCS_IN --> BOOT_OPT
    GCS_IN --> DISCOVER

    DISCOVER --> ROUTE{"Segment Kind?"}

    subgraph SINGLE_FLOW ["Standalone Segment (seg.kind == 'single')"]
        S_CHK["should_reuse_standalone_clip_checkpoint()<br/>Check REROLL_CLIP + relay_meta.json hash<br/>+ 48 kHz uniform check"]
        S_SKIP["Reuse verified checkpoint<br/>(or upsample cached 32k non-dialogue -> 48k<br/>with -c:v copy in mixed episode)"]
        S_STAGE["_stage_*_clip_assets()<br/>Hash-scoped WAV download + RIFF/ffprobe gate<br/>DIALOGUE_GUIDE_SAMPLE_MISMATCH fail-fast<br/>EC-09 omit legacy voice_references"]
        S_GRAPH["build_*_relay_clip_graph(relay_role='unchained')<br/>MiniMaxH3AddGuide(audio, frame_idx=0)<br/>EC-15 Realism LoRA bypass + scheduler='simple'"]
        S_COMFY["ComfyUI submit_comfyui_clip[_fenced]()"]
        S_SUB{"Dialogue-Locked?"}
        S_MASTER["1) encode_master_wav_to_relay_flac() -> relay_XX_audio.flac (48k)<br/>2) remux_standalone_clip_with_master_audio()<br/>   (-c:v copy + 48k AAC 256k, A/V delta <= 0.10s)"]
        S_NONDLG["Mixed ep: resample_standalone_clip_audio_to_48k (-c:v copy)<br/>Non-dialogue ep: copy ComfyUI MP4 untouched"]
        S_UP["Upload clip_XX.mp4 (+ relay_XX_audio.flac)<br/>Write-ahead save_relay_meta() -> relay_meta.json"]

        S_CHK -->|Valid + Hash Match| S_SKIP
        S_CHK -->|Invalid / Reroll / Hash Changed| S_STAGE --> S_GRAPH --> S_COMFY --> S_SUB
        S_SUB -->|Yes| S_MASTER --> S_UP
        S_SUB -->|No| S_NONDLG --> S_UP
    end

    subgraph CHAIN_FLOW ["FS-042 Chained Relay Segment (seg.kind == 'chain')"]
        C_PLAN["resolve_relay_chain_execution_plan()<br/>Load relay_meta.json via head_object+download_to_path<br/>Detect first_hash_mismatch_pos (EC-12)<br/>seg_audio_sr = 48000 if dialogue-locked/mixed else 32000"]
        C_SKIP["skip_assembled<br/>(ONLY when first_hash_mismatch_pos is None)"]
        C_LOOP["For pos in resume_pos .. m-1:<br/>Stage clip assets + prior tail_{video,audio}.latent"]
        C_GRAPH["build_*_relay_clip_graph(chain_root/interior/terminal)<br/>frame_idx=0 (root) or frame_idx=39 (interior/terminal)<br/>BEFORE MiniMaxH3LatentTailGuide (EC-10)<br/>Preserve 65-tok tail_audio.latent untouched"]
        C_COMFY["ComfyUI submit_comfyui_relay_pass[_fenced]()"]
        C_AUD{"Clip Audio Substitution"}
        C_DLG_FLAC["Dialogue-Locked:<br/>Discard BigVGAN FLAC -> encode_master_wav_to_relay_flac()<br/>(48 kHz stereo, exact T_aud*1200, tol=0)"]
        C_MIX_FLAC["Non-Dialogue in 48k ep:<br/>Verify raw 32k FLAC -> resample_relay_flac_to_48k()<br/>(built-in swr, exact T_aud*1200, tol=0)"]
        C_LEG_FLAC["Legacy 32k ep:<br/>Verify raw 32k FLAC untouched (T_aud*800)"]
        C_UP["Atomic commit + Write-ahead GCS upload:<br/>video.mp4, audio.flac, tail_{video,audio}.latent<br/>+ save_relay_meta() -> relay_meta.json"]
        C_ASM["assemble_relay_chain_segment(audio_sample_rate=seg_audio_sr)<br/>Dual-stream -f concat -safe 0 -> chain_SS_to_EE.mp4<br/>Verify exact frames, exact samples, A/V delta <= 0.10s"]

        C_PLAN -->|skip_assembled| C_SKIP
        C_PLAN -->|render_from| C_LOOP --> C_GRAPH --> C_COMFY --> C_AUD
        C_AUD -->|dialogue_locked| C_DLG_FLAC --> C_UP
        C_AUD -->|non-dialogue + 48k| C_MIX_FLAC --> C_UP
        C_AUD -->|legacy 32k| C_LEG_FLAC --> C_UP
        C_UP --> C_ASM
    end

    ROUTE -->|single| S_CHK
    ROUTE -->|chain| C_PLAN

    subgraph FINAL_ASM ["Final Episode Assembly & Web Delivery Packaging"]
        STITCH_BRANCH{"Notebook Type?"}
        ENG_BAT["Engine Cell 6 / Batch Cell 5:<br/>stitch_episode_with_music_bed()"]
        ST_MODE{"has_dialogue_locked_clips?"}
        ST_DLG["Dialogue-Locked Path (>32 hierarchical FLAC preserved):<br/>Pass 1: Audio-only ebur128 via filter_script_flag<br/>Pass 2: Speech-aware ducking (10-14 dB, 180/260 ms)<br/>+ volume(delta_db) + 1x alimiter(0.812831:level=false)<br/>-> -16.0 LUFS +-1.0 LU, TP <= -1.5 dBFS, 48 kHz stereo"]
        ST_LEG["Untouched FS-038 / FS-042 Path:<br/>1 FFmpeg pass, threshold=0.05, 1x alimiter(0.95:level=false)"]
        T8_CAT["Turbo8 Cell 5:<br/>concat_draft_clips_uniform(target_sr=48000 if dialogue)<br/>+ untouched _apply_platodoom_watermark_standalone()"]
        WEB["package_and_publish_web_delivery()<br/>master + web (48 kHz stereo AAC) + poster + catalog.json"]

        STITCH_BRANCH -->|Engine / Batch| ENG_BAT --> ST_MODE
        ST_MODE -->|True| ST_DLG --> WEB
        ST_MODE -->|False| ST_LEG --> WEB
        STITCH_BRANCH -->|Turbo8| T8_CAT --> WEB
    end

    S_SKIP --> STITCH_BRANCH
    S_UP --> STITCH_BRANCH
    C_SKIP --> STITCH_BRANCH
    C_ASM --> STITCH_BRANCH
```

### 2.2 Storage Layout, Naming Contracts & `relay_meta.json` Schema

#### GCS Paths (`gs://<bucket>/channels/<channel_id>/episodes/<episode_id>/`)
- **Upstream Read-Only Dialogue Assets (Produced by Parts 2–3):**
  - `dialogue/clip_<tok>_guide_32k.wav` — `32,000 Hz`, 2 ch, `pcm_s16le`, exact `T_aud * 800` samples (`% 800 == 0`).
  - `dialogue/clip_<tok>_master_48k.wav` — `48,000 Hz`, 2 ch, `pcm_s16le`, exact `T_aud * 1200` samples, `-17.0 LUFS` ± 1.0 LU, `TP <= -1.5 dBFS`.
- **Part 4 Elementary Audio & Relay Checkpoints:**
  - `relay/relay_<tok>_audio.flac` (or `draft_relay/relay_<tok>_audio.flac`) — preserved exact path contract from `relay_checkpoint_paths()` (`platodoom/channels.py` parity). Stores lossless `48,000 Hz` stereo (`T_aud * 1200` samples) for ALL dialogue-locked clips (both standalone AND chained) and for ALL non-dialogue clips in mixed dialogue-locked episodes; stores `32,000 Hz` stereo (`T_aud * 800` samples) for pure legacy non-dialogue episodes.
  - `relay/relay_<tok>_video.mp4`, `relay/relay_<tok>_tail_video.latent`, `relay/relay_<tok>_tail_audio.latent` — **100% unchanged** FS-042 Choice A contracts.
- **Part 4 New Checkpoint Provenance Ledger:**
  - Production (`Engine`, `Batch`): `relay/relay_meta.json`
  - Draft (`Turbo8`): `draft_relay/relay_meta.json`
  - Exact JSON Schema:
    ```json
    {
      "schema_version": "1.0",
      "updated_at": "2026-12-27T22:45:00Z",
      "clips": {
        "01": {
          "clip_index": 1,
          "segment_kind": "single",
          "relay_role": "unchained",
          "dialogue_locked": true,
          "dialogue_track_hash": "a1b2c3...64hex",
          "audio_sample_rate": 48000,
          "target_audio_tokens": 405,
          "updated_at": "2026-12-27T22:45:00Z"
        }
      }
    }
    ```

#### Local NVMe Staging Paths (Zero Cache Collisions, Deterministic Cleanup)
- **Hash-Scoped Dialogue Cache:** `{ep_dir}/.dialogue_cache/c{c_tok}_{d_hash[:16]}/clip_{c_tok}_{guide_32k|master_48k}.wav`. Avoids Cell 1's same-size cache bug (`M-02`); cleaned/reused safely across retries.
- **ComfyUI Input Staging (`COMFY_DIR/input`):**
  - Engine: `prod_{ep_id}_c{c_tok}_dlg_guide_{d_hash[:12]}.wav`
  - Turbo8: `turbo8_{ep_id}_c{c_tok}_dlg_guide_{d_hash[:12]}.wav`
  - Batch: `batch_{batch_job_id}_c{c_tok}_dlg_guide_{d_hash[:12]}.wav`
  - Always appended to `staged_tmp` (and `staged_comfy_files` in Batch) and deterministically unlinked inside `finally:`.

### 2.3 `dialogue_track_hash` Selective Invalidation Decision Matrix (EC-12)
For any clip `i` with token `tok = format_clip_index_token(i)`, let `desired_hash = clip_dialogue_hash(clip)` (`str` 64-hex if `dialogue_track.mode == "voice_studio_locked"`, else `None`), and let `entry = (relay_meta.get("clips") or {}).get(tok)`:

| `desired_hash` | `entry` in `relay_meta.json` | Match? | Deterministic Action |
|---|---|---:|---|
| `None` | Absent (`None`) — legacy pre-FS-043 run | **MATCH** | Preserve legacy FS-042 crash-resume & EC-03 reuse (`test_fs042_part3:T5` 100% intact). |
| `None` | `entry["dialogue_track_hash"] is None` | **MATCH** | Preserve cached non-dialogue clip (transparently upgrade 32k -> 48k if episode now has dialogue-locked clips). |
| `None` | `entry["dialogue_track_hash"]` is a non-empty string | **MISMATCH** | Dialogue lock was removed -> invalidate clip (+ downstream chained clips). |
| `"<64hex>"` | Absent (`None`) | **MISMATCH** | Checkpoint lacks dialogue provenance -> invalidate clip (+ downstream chained clips). |
| `"<64hex>"` | `entry["dialogue_track_hash"] != desired_hash` | **MISMATCH** | Dialogue lines/timing/audio edited -> invalidate clip (+ downstream chained clips). |
| `"<64hex>"` | `entry["dialogue_track_hash"] == desired_hash` | **MATCH** | Reuse verified 48 kHz checkpoint (zero wasted GPU passes!). |

**Chain Cascade Invalidation Rule (`resolve_relay_chain_execution_plan`):**
1. Compute `first_hash_mismatch_pos` across `pos = 0 .. m - 1` BEFORE Step 1 (`reroll_keep`) and Step 2 (`skip_assembled`).
2. `skip_assembled` (Step 2) and `reroll_keep` (Step 1) ONLY fire when `first_hash_mismatch_pos is None`.
3. On `reroll_clip = k` inside the chain (Step 4): `effective_start_pos = min(reroll_pos, first_hash_mismatch_pos)` when `first_hash_mismatch_pos is not None`, else `reroll_pos`. Clips `0 .. effective_start_pos - 1` are preserved via their intact `.latent` batons; Clips `effective_start_pos .. m - 1` are unlinked locally and re-rendered cleanly.
4. On crash-resume (`reroll_clip == 0`, Step 5): iterate `pos = 0 .. m - 1`; if `pos == first_hash_mismatch_pos`, break immediately with `resume_pos = pos`, `reason = f"clip_{c_idx}:dialogue_track_hash_changed"`, unlinking local files for `pos .. m - 1` while keeping verified `0 .. pos - 1` intact.

---

## 3. Discrete Modules & Exact Function Responsibilities

To maintain clean separation of concerns across the three self-contained Colab notebooks while strictly obeying `M-06` (AST-extraction self-containment), Part 4 decomposes into **6 discrete logical modules (A–F)**.

### Module A: Dialogue Timeline Constants & Preflight Sample-Gate Helpers (Engine Cell 5, Turbo8 Cell 5, Batch Cell 5)

| Symbol | Exact Signature | Responsibility & Fail-Fast Contract |
|---|---|---|
| Constants | `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`<br>`DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`<br>`DIALOGUE_MASTER_SAMPLE_RATE = 48000`<br>`DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`<br>`STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}`<br>`CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` | Exact mirror of `platodoom/channels.py` §4.1 timeline grid. |
| `_raise_dialogue_preflight_error` | `def _raise_dialogue_preflight_error(code: str, message: str) -> None` | Raises `StructuralJobError(code, message)` in Batch Cell 5 (failing fast with zero futile queue retries) and `RuntimeError(f"{code}: {message}")` in Engine & Turbo8 Cell 5. |
| `is_dialogue_track_locked` | `def is_dialogue_track_locked(dialogue_track: dict | None) -> bool` | Returns `True` iff `isinstance(dialogue_track, dict)` and `str(dialogue_track.get("mode") or "").strip().lower() == "voice_studio_locked"`. |
| `clip_dialogue_hash` | `def clip_dialogue_hash(clip: dict | None) -> str | None` | Returns canonical 64-char lowercase `dialogue_track_hash` if `is_dialogue_track_locked(clip.get("dialogue_track"))`, else `None`. Raises `DIALOGUE_GUIDE_SAMPLE_MISMATCH` if locked but hash is missing/malformed. |
| `resolve_clip_dialogue_spec` | `def resolve_clip_dialogue_spec(clip: dict, *, num_frames: int, chain_from_previous: bool, continuation: dict | None = None) -> dict | None` | Returns `None` if clip is not dialogue-locked. When locked: computes exact `target_frame_count` (`num_frames` if standalone else `continuation["extension_frames"]`), `target_audio_tokens` (`T_aud`), `expected_guide_samples = T_aud * 800`, `expected_master_samples = T_aud * 1200`, `guide_frame_idx = 0 if not chain_from_previous else 39`. Validates manifest fields (`assembled_guide_32k_gcs_path`, `assembled_master_48k_gcs_path`, `dialogue_track_hash`, optional declared sample counts & `target_audio_tokens`/`target_frame_count`) against computed values; fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` on any discrepancy or missing field. Returns normalized spec dict `{target_frame_count, target_audio_tokens, expected_guide_samples, expected_master_samples, guide_frame_idx, guide_gcs_path, master_gcs_path, dialogue_track_hash, audio_policy}`. |
| `probe_wav_exact_samples` | `def probe_wav_exact_samples(path: str | Path) -> dict` | Pure-Python streaming RIFF WAV parser (mirroring `platodoom/dialogue_assembler.py:probe_audio_file_exact`: validates `RIFF`/`WAVE`, parses `fmt ` and `data` chunks handling extended headers & odd-byte padding, detects truncation) with `ffprobe` fallback for non-PCM containers. Returns `{"sample_rate": int, "channels": int, "sample_count": int, "duration_sec": float, "bits_per_sample": int | None, "size_bytes": int}`. Raises `DIALOGUE_GUIDE_SAMPLE_MISMATCH` on missing/empty/truncated/unreadable file. |
| `verify_dialogue_wav_pair` | `def verify_dialogue_wav_pair(guide_path: str | Path, master_path: str | Path, *, expected_audio_tokens: int, clip_index: int | None = None) -> dict` | Probes both files via `probe_wav_exact_samples`. Enforces:<br>- Guide: `sample_rate == 32000`, `channels == 2`, `sample_count == expected_audio_tokens * 800`, `sample_count % 800 == 0`.<br>- Master: `sample_rate == 48000`, `channels == 2`, `sample_count == expected_audio_tokens * 1200`.<br>Fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (reporting exact expected vs actual rate/channels/samples) on ANY deviation (EC-14). Returns `{"guide": guide_probe, "master": master_probe}`. |
| `download_dialogue_wav_pair_hash_scoped` | `def download_dialogue_wav_pair_hash_scoped(gcs_client, dialogue_spec: dict, *, cache_root: str | Path, clip_index: int) -> tuple[Path, Path]` | Checks `gcs_client.head_object(...)` for BOTH `guide_gcs_path` and `master_gcs_path` (fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` if either is missing in GCS!). Downloads atomically via `.dl.part` -> `os.replace` into `{cache_root}/.dialogue_cache/c{tok}_{hash[:16]}/clip_{tok}_{guide_32k|master_48k}.wav` (bypassing Cell 1's same-size `download_to_path` hazard!). Immediately runs `verify_dialogue_wav_pair(...)` before returning `(local_guide_path, local_master_path)`. |

---

### Module B: `relay_meta.json` Checkpoint Provenance Store (Engine Cell 5, Turbo8 Cell 5, Batch Cell 5)

| Symbol | Exact Signature | Responsibility & Test Compatibility Contract |
|---|---|---|
| `relay_meta_checkpoint_path` | `def relay_meta_checkpoint_path(*, draft: bool = False) -> str` | Returns `"draft_relay/relay_meta.json"` if `draft` else `"relay/relay_meta.json"`. (**DO NOT** modify `relay_checkpoint_paths()` return keys!) |
| `load_relay_meta` | `def load_relay_meta(*, episode_dir: str | Path, ep_gcs_prefix: str, gcs_client, draft: bool = False) -> dict` | Reads `{ep_gcs_prefix}/{relay_meta_checkpoint_path(draft=draft)}` using **ONLY** `gcs_client.head_object` + atomic `download_to_path` to `.dl.part` (100% compatible with `test_fs042_part3`'s `_InMemoryGCSClient` which has NO `get_json`!). Falls back to local `{episode_dir}/{rel}` if `gcs_client is None`; returns `{"schema_version": "1.0", "clips": {}}` if absent or malformed. |
| `save_relay_meta` | `def save_relay_meta(meta: dict, *, episode_dir: str | Path, ep_gcs_prefix: str, gcs_client, draft: bool = False) -> str` | Updates `meta["schema_version"] = "1.0"` and `meta["updated_at"]` (UTC ISO-8601), atomically writes local `{episode_dir}/{rel}` via `.tmp` -> `os.replace`, and uploads to GCS via `gcs_client.upload_file(gcs_path, str(local_p), content_type="application/json")`. |
| `check_clip_dialogue_hash_match` | `def check_clip_dialogue_hash_match(relay_meta: dict | None, clip_token: str, desired_hash: str | None) -> tuple[bool, str]` | Implements the exact 6-row Decision Matrix in §2.3. Returns `(True, "legacy_untracked" | "matched")` or `(False, "missing_meta_for_dialogue_lock" | "dialogue_lock_removed" | "hash_changed:<old>!=<new>")`. |
| `record_clip_relay_meta` | `def record_clip_relay_meta(relay_meta: dict, *, clip_index: int, segment_kind: str, relay_role: str, dialogue_track_hash: str | None, audio_sample_rate: int, target_audio_tokens: int | None = None, episode_dir: str | Path, ep_gcs_prefix: str, gcs_client, draft: bool = False) -> dict` | Mutates `relay_meta["clips"][format_clip_index_token(clip_index)]` with exact provenance record and calls `save_relay_meta(...)` write-ahead immediately after clip artifacts upload. |
| `should_reuse_standalone_clip_checkpoint` | `def should_reuse_standalone_clip_checkpoint(seg_clip: dict, *, clip_index: int, target_path: str | Path, seg_gcs_path: str, relay_meta: dict, gcs_client, episode_has_dialogue_lock: bool, draft: bool = False, reroll_clip: int = 0, expected_width: int | None = None, expected_height: int | None = None, alt_gcs_paths: tuple[str, ...] = ()) -> tuple[bool, str]` | Unified standalone clip reuse/invalidation state machine across Engine, Turbo8, and Batch:<br>1. `reroll_clip == clip_index` -> unlink local, return `(False, f"reroll_clip_{reroll_clip}")`.<br>2. Check `check_clip_dialogue_hash_match(relay_meta, c_tok, desired_hash)`: if `False` -> unlink local, return `(False, f"dialogue_hash_mismatch:{reason}")`.<br>3. If `reroll_clip > 0` (targeting another clip) and hash matched -> fetch/verify `target_path` (raise `FileNotFoundError` if missing), return `(True, "reroll_keep")`.<br>4. If `reroll_clip == 0`: fetch/verify `target_path` via atomic `.dl.part` download from `seg_gcs_path` / `alt_gcs_paths`. If invalid -> `(False, "missing_or_invalid")`.<br>5. If `episode_has_dialogue_lock`: probe audio stream (`ffprobe`):<br>&nbsp;&nbsp;- If `desired_hash is not None`: require `sample_rate == 48000` and `channels == 2`; else unlink and return `(False, "dialogue_audio_rate_mismatch")`.<br>&nbsp;&nbsp;- If `desired_hash is None` and cached audio is valid `32000 Hz`: call `resample_standalone_clip_audio_to_48k(target_path, target_path)`, upload upgraded 48 kHz MP4 to GCS, record meta, return `(True, "crash_resume_upsampled_48k")` (zero GPU re-render!).<br>6. Return `(True, "crash_resume")`. |

---

### Module C: Pristine 48 kHz Substitution & Uniform Resampling Audio DSP (Engine Cell 5, Turbo8 Cell 5, Batch Cell 5)

All DSP helpers strictly use built-in FFmpeg `swr` (`aresample=48000`, NEVER `resampler=soxr`), zero `amix`, and atomic `.part` -> `os.replace` writes:

| Symbol | Exact Signature | Responsibility & Exact FFmpeg Pipeline |
|---|---|---|
| `encode_master_wav_to_relay_flac` | `def encode_master_wav_to_relay_flac(master_wav_path: str | Path, out_flac_path: str | Path, *, expected_samples: int) -> dict` | Losslessly encodes staged pristine `48 kHz` stereo `master_48k.wav` to `out_flac_path`:<br>`ffmpeg -y -v error -i <master_wav> -vn -c:a flac -ar 48000 -ac 2 <tmp.flac>`<br>Runs `verify_relay_audio_part(tmp, expected_samples=expected_samples, sample_rate=48000, channels=2, sample_tolerance=0)` -> atomic `os.replace(tmp, out_flac_path)`. Returns probe meta dict. |
| `resample_relay_flac_to_48k` | `def resample_relay_flac_to_48k(src_32k_flac: str | Path, out_48k_flac: str | Path, *, expected_samples_48k: int) -> dict` | Cleanly upsamples a non-dialogue clip's lossless `32 kHz` `LTXVAudioVAEDecode` FLAC to uniform `48,000 Hz` stereo FLAC:<br>`ffmpeg -y -v error -i <src_32k> -vn -af "aresample=48000,aformat=sample_fmts=s16:sample_rates=48000:channel_layouts=stereo,apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS" -c:a flac -ar 48000 -ac 2 <tmp.flac>`<br>Verifies `verify_relay_audio_part(tmp, expected_samples=expected_samples_48k, sample_rate=48000, channels=2, sample_tolerance=0)` -> atomic `os.replace`. |
| `remux_standalone_clip_with_master_audio` | `def remux_standalone_clip_with_master_audio(video_mp4_path: str | Path, master_wav_path: str | Path, out_mp4_path: str | Path, *, expected_audio_samples: int, audio_bitrate: str = "256k") -> dict` | Completely substitutes ComfyUI's 32 kHz BigVGAN audio on a standalone dialogue-locked clip with the pristine 48 kHz master WAV (ZERO video re-encoding, ZERO audio blending!):<br>1. Validates `master_wav_path` via `probe_wav_exact_samples` (`48000 Hz`, `2 ch`, `expected_audio_samples`).<br>2. Runs `ffmpeg -y -v error -i <video_mp4> -i <master_wav> -map 0:v:0 -c:v copy -map 1:a:0 -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart <tmp.mp4>`.<br>3. Probes `<tmp.mp4>` via `ffprobe`: verifies video stream present, audio stream `sample_rate == 48000` & `channels == 2`, and `|a_dur - v_dur| <= 0.10s`.<br>4. Atomic `os.replace(tmp, out_mp4_path)`. Returns `{output_path, sample_rate, channels, video_duration_sec, audio_duration_sec, av_duration_delta_sec}`. |
| `resample_standalone_clip_audio_to_48k` | `def resample_standalone_clip_audio_to_48k(src_mp4_path: str | Path, out_mp4_path: str | Path, *, audio_bitrate: str = "192k") -> dict` | Upsamples a non-dialogue standalone clip's audio stream cleanly from 32 kHz -> 48 kHz stereo AAC with `-map 0:v:0 -c:v copy` (handles silent `-an` clips gracefully by generating matching `anullsrc` 48 kHz stereo trimmed to `v_dur`). Verifies `48000 Hz / 2 ch` & `|a_dur - v_dur| <= 0.10s` -> atomic `os.replace`. |
| `concat_draft_clips_uniform` *(Turbo8 Cell 5 ONLY)* | `def concat_draft_clips_uniform(draft_clip_paths: list[str], out_mp4_path: str, *, target_audio_sample_rate: int | None = None) -> dict` | Safely concatenates `1..N` Turbo8 draft clips (`draft_clip_*.mp4` & `draft_chain_*.mp4`):<br>1. Probes every input's `(sample_rate, channels, has_audio)`.<br>2. If `len == 1` and matches target SR (or `target_audio_sample_rate is None`): `shutil.copy2` (or single-clip `resample_standalone_clip_audio_to_48k` if mismatch).<br>3. If all clips share identical `(sr, ch)` with audio (and match `target_audio_sample_rate` when set): fast `-f concat -safe 0 -i list.txt -c copy`.<br>4. Otherwise (mixed cached 32 kHz + 48 kHz clips or silent clip): normalizes any mismatched clips into temp `48 kHz` stereo copies (`-c:v copy` via `resample_standalone_clip_audio_to_48k`) in a temp dir, then runs `-f concat -safe 0 -i list.txt -c copy`, verifying final `48000 Hz / 2 ch` & `|a_dur - v_dur| <= 0.10s`, cleaning temp files in `finally:`. |

---

### Module D: ComfyUI Audio-Guided Graph Builders (Engine, Turbo8 & Batch Cell 5)

> **CRITICAL AST-ISOLATION RULE (`M-06`):** All 6 graph builders MUST implement dialogue-guide wiring, EC-09 mutual exclusion, and EC-15 Realism LoRA bypass **100% inline** (no calls to new top-level helpers not in `test_fs028`/`test_fs035`/`test_fs038_part2`/`test_fs042_part3`'s extraction lists!).

#### D.1 Standalone Graph Builders
1. **Engine:** `build_realism_production_graph(..., dialogue_guide_audio_name: str | None = None, dialogue_guide_frame_idx: int = 0, clip_index: int | None = None) -> dict`
2. **Turbo8:** `build_turbo8_clip_graph(..., dialogue_guide_audio_name: str | None = None, dialogue_guide_frame_idx: int = 0, clip_index: int | None = None) -> dict`
3. **Batch:** `build_episode_clip_graph(..., dialogue_guide_audio_name: str | None = None, dialogue_guide_frame_idx: int = 0, clip_index: int | None = None) -> dict`

**Exact Behavioral Contract When `dialogue_guide_audio_name` Is Non-Empty:**
1. Normalize `eff_dlg_audio = str(dialogue_guide_audio_name or "").strip() or None`. If `eff_dlg_audio` is `None`: execute the **100% identical pre-Part-4 graph** (zero regression on `test_fs028` `"scheduler": "beta"`, `test_fs035`, `test_fs038_part2`, `test_fs042_part3`).
2. Validate `int(dialogue_guide_frame_idx) == 0` on standalone builders (raise `ValueError` otherwise).
3. **EC-09 Mutual Exclusion:** Force `audio_list = []` (zero `LoadAudio` nodes `"200+idx"`, zero `ref_audios.ref_audio_*` keys on `MiniMaxH3ReferenceToVideo` node `"6"`).
4. **EC-15 Realism LoRA Bypass & Scheduler Hygiene:**
   - **Engine (`build_realism_production_graph`) & Batch (`build_episode_clip_graph` when `not use_turbo`):**
     - If `bool(use_realism_lora)`: print exact diagnostic line:
       ```python
       c_lbl = str(clip_index) if clip_index is not None else str(clip_label)
       print(f"[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED: Realism LoRA bypassed on Clip {c_lbl} to prevent hallucinated speech")
       ```
     - Force `eff_use_realism_lora = False`: DO NOT call `download_hf_weight(REALISM_LORA_REPO, ...)`, DO NOT create node `"17"` (`LoraLoaderModelOnly`), mount node `"18"` (`MiniMaxH3SigmaShift(model=["1", 0], shift_video=float(shift_video), shift_audio=float(shift_audio))`), set `active_model_ref = ["18", 0]`, strip `r34l1sm` trigger via `strip_realism_trigger_from_prompt(prompt)`.
     - Set node `"9"` (`BasicScheduler`) `"scheduler": "simple"` (keeping `"beta"` ONLY when `eff_dlg_audio is None`!).
   - **Turbo8 (`build_turbo8_clip_graph`) & Batch (`build_episode_clip_graph` when `use_turbo=True`):**
     - Keep Turbo8 node `"5"` (`LoraLoaderModelOnly`, `minimax-h3-turbo-v1.1.safetensors`) -> node `"18"` (`MiniMaxH3SigmaShift`) -> `euler` + `"simple"` + `8` steps + `r34l1sm` stripped (zero Realism LoRA).
5. **Native `MiniMaxH3AddGuide(audio=...)` Wiring (After Visual `ref_guides` Loop `"300+g_i"`, Before `BasicGuider` `"7"`):**
   ```python
   graph["250"] = {"class_type": "LoadAudio", "inputs": {"audio": eff_dlg_audio}}
   graph["350"] = {
       "class_type": "MiniMaxH3AddGuide",
       "inputs": {
           "positive": active_pos,
           "latent": ["6", 1],
           "frame_idx": 0,
           "audio_vae": ["4", 0],
           "audio": ["250", 0],
       },
   }
   active_pos = ["350", 0]
   ```
   Node `"7"` (`BasicGuider`) then receives `"conditioning": active_pos` (`["350", 0]`).

#### D.2 Relay Graph Builders (4 Roles: `unchained`, `chain_root`, `chain_interior`, `chain_terminal`)
1. **Engine:** `build_realism_relay_clip_graph(...)` (reads optional `clip["dialogue_guide_audio_name"]`, `clip["dialogue_guide_frame_idx"]`)
2. **Turbo8:** `build_turbo8_relay_clip_graph(...)`
3. **Batch:** `build_episode_relay_clip_graph(...)`

**Exact Behavioral Contract:**
1. Extract `eff_dlg_audio = str(clip.get("dialogue_guide_audio_name") or "").strip() or None`.
2. If `relay_role == "unchained"`: forward `dialogue_guide_audio_name=eff_dlg_audio`, `dialogue_guide_frame_idx=0`, `clip_index=clip.get("clip_index")` into the standalone builder.
3. For `chain_root`, `chain_interior`, `chain_terminal` when `eff_dlg_audio` is non-empty:
   - Resolve `eff_dlg_frame_idx = int(clip["dialogue_guide_frame_idx"]) if clip.get("dialogue_guide_frame_idx") is not None else (0 if relay_role == "chain_root" else ov_frames)`.
   - Fail fast if `relay_role == "chain_root" and eff_dlg_frame_idx != 0`, or if `win_id is not None and eff_dlg_frame_idx < ov_frames` (`DIALOGUE_GUIDE_FRAME_IDX_CONFLICT`: prevents colliding with `MiniMaxH3LatentTailGuide`'s `[0, 39)` region!).
   - **EC-09:** Force `audio_list = []` (zero `ref_audios.ref_audio_*` wired to `MiniMaxH3ReferenceToVideo`).
   - **EC-15 (Engine & Batch non-Turbo):** Bypass Realism LoRA (`eff_use_realism_lora = False`, log `[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED: Realism LoRA bypassed on Clip <N> to prevent hallucinated speech`, zero Realism download, mount `"18"` `MiniMaxH3SigmaShift`, strip `r34l1sm`), and set `BasicScheduler["inputs"]["scheduler"] = "simple"`.
   - **EC-10 Exact Chaining Order (AFTER visual `ref_guides` loop, strictly BEFORE `if win_id is not None: MiniMaxH3LatentTailGuide`):**
     ```python
     dlg_aud_id = _alloc()
     graph[dlg_aud_id] = {"class_type": "LoadAudio", "inputs": {"audio": eff_dlg_audio}}
     dlg_guide_id = _alloc()
     graph[dlg_guide_id] = {
         "class_type": "MiniMaxH3AddGuide",
         "inputs": {
             "positive": active_pos,
             "latent": active_latent,   # [ref2va_id, 1] for chain_root; [win_id, 0] for interior/terminal
             "frame_idx": eff_dlg_frame_idx,  # 0 for chain_root; 39 for interior/terminal
             "audio_vae": ["4", 0],
             "audio": [dlg_aud_id, 0],
         },
     }
     active_pos = [dlg_guide_id, 0]
     ```
   - Then `MiniMaxH3LatentTailGuide` wraps `active_pos` and feeds `BasicGuider["conditioning"] = [tail_guide_id, 0]`.
   - **§6.2 #4 Audio-Tail Preservation:** `LTXVSeparateAVLatent` -> `LatentCut(dim="t", -12, 12)` / `LatentCut(dim="x", -65, 65)` -> `SaveLatent` remain **100% unchanged** on `chain_root` and `chain_interior`; zero batons on `chain_terminal`.
   - `LTXVAudioVAEDecode` + `SaveAudioAdvanced` remain wired in the graph (keeping `out_nodes` 4-key contract & ComfyUI poll invariant), while the post-render checkpointing loop discards ComfyUI's decoded 32 kHz FLAC on dialogue-locked clips and substitutes the pristine 48 kHz FLAC master.

---

### Module E: Relay Planner, Chain Assembler, Asset Staging & Execution Loops (Engine Cell 3 & 5, Turbo8 Cell 5, Batch Cell 5)

| Function / Block | Changes & AST-Isolation Contracts |
|---|---|
| **Engine Cell 3 (`BOOT_RENDER_FLAGS`)** | Compute `all_clips_dialogue_locked` over `ACTIVE_EPISODE.get("clips")`. Only append `(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` when `BOOT_RENDER_FLAGS["use_realism_lora"] and not all_clips_dialogue_locked`. Preserves `discover_episode_on_gcs` strictly before `files_to_fetch.append((REALISM_LORA_REPO` (`test_fs028`). |
| **`expected_relay_clip_counts(..., audio_sample_rate: int \| None = None)`** | Optional `audio_sample_rate` defaults to `None` -> existing `RELAY_AUDIO_SAMPLES_PER_TOKEN` (`800` @ 32 kHz). When `48000` -> `samples_per_tok = 1200`. Exact 2-key return dict `{"video_frames": ..., "audio_samples": ...}` unchanged. |
| **`assemble_relay_chain_segment(..., audio_sample_rate: int \| None = None)`** | Auto-resolves `sr`: explicit `audio_sample_rate` if provided, else `48000` if any part declares `part.get("audio_sample_rate") == 48000` or `part.get("dialogue_locked") is True`, else `RELAY_AUDIO_SAMPLE_RATE` (`32000` -> 100% `test_fs042_part3:T6` backward compatibility!). `samples_per_tok = 1200 if sr == 48000 else 800`. When `sr == 48000`: if a non-dialogue part's FLAC is still 32 kHz (`sample_rate == 32000` matching `T_aud * 800`), cleanly upsamples it into a temp 48 kHz FLAC via inline built-in `swr` (`aresample=48000,...`) cleaned up in `finally:`. Muxes `chain_<SS>_to_<EE>.mp4` with `-c:a aac -b:a 256k` (when `sr == 48000`, else `192k`) `-ar {sr} -ac 2`, verifies exact `expected_total_frames`, exact `expected_total_samples`, `sample_rate == sr`, and `|a_dur - v_dur| <= 0.10s`. Adds `"audio_sample_rate": sr` to return receipt. |
| **`resolve_relay_chain_execution_plan(..., audio_sample_rate: int \| None = None)`** | 100% AST-isolated (uses ONLY `gcs_client.head_object` + `_download_atomic` for `relay/relay_meta.json`, inline hash-match check with zero external helper calls!):<br>1. Determines `seg_audio_sr = 48000 if (audio_sample_rate == 48000 or any clip in seg is dialogue-locked) else 32000`.<br>2. Loads `relay_meta.json` and computes `first_hash_mismatch_pos` across `seg_clips` using the §2.3 Decision Matrix.<br>3. Gates Step 1 (`reroll_keep`) and Step 2 (`skip_assembled`) on `first_hash_mismatch_pos is None` (and when `seg_audio_sr == 48000` with dialogue-locked clips, `_is_valid_assembled` also checks probed audio `sample_rate == 48000`).<br>4. Populates each `plan_clips[pos]` with `expected_samples` at `seg_audio_sr`, `expected_samples_32k`, `expected_samples_48k`, `dialogue_locked`, `dialogue_track_hash`, `audio_sample_rate: seg_audio_sr`.<br>5. In `_verify_one_artifact("audio", ...)`: if `seg_audio_sr == 48000` and clip is NOT dialogue-locked (`dialogue_track_hash is None`) and 48 kHz verify fails, checks 32 kHz verify -> if valid 32 kHz FLAC, upgrades in-place via built-in `swr` to exact 48 kHz FLAC and uploads upgraded FLAC to GCS (preserving prior non-dialogue chain clips with zero GPU re-renders!). Dialogue-locked clips strictly require exact 48 kHz FLAC + matching hash.<br>6. Enforces EC-12 hash invalidation in Step 4 (`effective_start_pos = min(reroll_pos, first_hash_mismatch_pos)`) and Step 5 (break on `pos == first_hash_mismatch_pos`). Returns `"audio_sample_rate": seg_audio_sr` and `"relay_meta": relay_meta` on the plan dict. |
| **`_stage_{engine\|turbo8\|batch}_clip_assets(...)`** | 1. Calls `dialogue_spec = resolve_clip_dialogue_spec(seg_clip, num_frames=c_frames, chain_from_previous=c_chained, continuation=c_cont)`.<br>2. **EC-09:** When `dialogue_spec is not None`: skips downloading/staging `voice_references` (`staged_audio_names = []`); logs `[dialogue-lock] Clip {c_idx}: omitted {n} legacy voice_references (mutual exclusion with locked dialogue track)` if any were present.<br>3. **§6.1 / EC-14:** Calls `download_dialogue_wav_pair_hash_scoped(...)` -> verifies exact `32 kHz / 2 ch / T_aud*800` guide and `48 kHz / 2 ch / T_aud*1200` master -> copies guide into `COMFY_DIR/input/{prefix}_c{c_tok}_dlg_guide_{hash[:12]}.wav` (tracked in `staged_paths` / `staged_comfy_files`).<br>4. Attaches `dialogue_locked`, `dialogue_guide_audio_name`, `dialogue_guide_frame_idx`, `dialogue_master_wav_path`, `dialogue_track_hash`, `dialogue_expected_master_samples`, `dialogue_target_audio_tokens` onto `prepared` dict. |
| **Single-Clip Loop (`Engine`, `Turbo8`, `Batch`)** | 1. Pre-compute `episode_has_dialogue_lock = any(is_dialogue_track_locked(c.get("dialogue_track")) for c in clips)` and load `EPISODE_RELAY_META = load_relay_meta(...)` once at episode start.<br>2. Call `should_reuse_standalone_clip_checkpoint(...)` before rendering.<br>3. After `submit_comfyui_clip[_fenced]`:<br>&nbsp;&nbsp;- If `prepared["dialogue_locked"]`: call `encode_master_wav_to_relay_flac(...)` -> upload `relay_<tok>_audio.flac` (48 kHz) to GCS; call `remux_standalone_clip_with_master_audio(produced_path, master_wav, tmp_target, expected_audio_samples=...)` -> verify -> `os.replace` -> upload `clip_<tok>.mp4`.<br>&nbsp;&nbsp;- Else if `episode_has_dialogue_lock`: call `resample_standalone_clip_audio_to_48k(produced_path, tmp_target)` -> verify -> `os.replace` -> upload.<br>&nbsp;&nbsp;- Else: untouched `shutil.copy2` -> verify -> `os.replace` -> upload.<br>4. Call `record_clip_relay_meta(...)` write-ahead to persist `dialogue_track_hash` and `audio_sample_rate` in `relay_meta.json`. |
| **Chain Relay Loop (`Engine`, `Turbo8`, `Batch`)** | 1. Pass `audio_sample_rate=(48000 if episode_has_dialogue_lock else None)` to `resolve_relay_chain_execution_plan(...)` and `assemble_relay_chain_segment(...)`.<br>2. Inside per-clip post-ComfyUI commit block:<br>&nbsp;&nbsp;- Always copy/verify `video` (and `tail_video`, `tail_audio` when not terminal) from `raw_outputs`.<br>&nbsp;&nbsp;- For `audio`:<br>&nbsp;&nbsp;&nbsp;&nbsp;* If `prepared["dialogue_locked"]`: **discard** `raw_outputs["audio"]` and call `encode_master_wav_to_relay_flac(prepared["dialogue_master_wav_path"], tmp_paths["audio"], expected_samples=pc["expected_samples"])`.<br>&nbsp;&nbsp;&nbsp;&nbsp;* Else if `plan["audio_sample_rate"] == 48000`: verify `raw_outputs["audio"]` at 32 kHz (`pc["expected_samples_32k"]`), then call `resample_relay_flac_to_48k(raw_outputs["audio"], tmp_paths["audio"], expected_samples_48k=pc["expected_samples"])`.<br>&nbsp;&nbsp;&nbsp;&nbsp;* Else (legacy 32 kHz episode): existing untouched `shutil.copy2(raw_outputs["audio"], tmp_paths["audio"])` + `verify_relay_audio_part(..., sample_rate=32000)`.<br>3. After write-ahead GCS uploads of `video`, `audio`, `tail_video`, `tail_audio`, call `record_clip_relay_meta(...)` immediately BEFORE advancing to `pos + 1`. |

---

### Module F: Speech-Aware Ducking & `-16.0 LUFS` Mastering in `stitch_episode_with_music_bed` (Engine Cell 6 & Batch Cell 5)

> **CRITICAL AST-ISOLATION & STATIC-AUDIT RULES (`test_fs038_part3`, `test_fs042_part4`):**
> 1. 100% self-contained inside `stitch_episode_with_music_bed` (local `import math as _st_math`, `import re as _st_re`, `import shutil as _st_shutil`, `import tempfile as _st_tempfile`; ZERO calls to top-level helpers outside `stitch_defs`).
> 2. **ZERO** raw inline `"-filter_complex"` string literal ANYWHERE in the function's AST (every FFmpeg filtergraph — including Pass 1 `ebur128` — writes a `.ffscript` inside `stitch_tmp_dir` and invokes `[filter_script_flag, script_path]`).
> 3. **ZERO** case-insensitive `amix` anywhere in source or comments.
> 4. Every `alimiter=` filter string written as ONE unbroken token with `:level=false` (`alimiter=limit=0.95:level=false` on non-dialogue branch; `alimiter=limit=0.812831:level=false` on dialogue-locked branch).
> 5. Exact untouched legacy non-dialogue branch preserving `"sidechaincompress=threshold=0.05"` and the exact 3-line post-`sidechaincompress` `aresample=48000` / `apad` source regex required by `test_fs038_part3:T1`.
> 6. `_apply_platodoom_watermark_standalone` is **100% UNTOUCHED** across all 5 notebooks.
> 7. **100% logic parity** between Engine Cell 6 `stitch_episode_with_music_bed` and Batch Cell 5 `stitch_episode_with_music_bed` (differing only in Batch's optional `watermark_override` parameter vs Engine's `studio_root` parameter).

**Exact Two-Branch Mastering Pipeline:**
- Detect `has_dialogue_locked_clips` inline over `episode.get("clips") or []`.
- Hierarchical `> 32` segment batching (`HIERARCHICAL_BATCH_SIZE = 24`, lossless `-c:a flac -ar 48000 -ac 2` intermediates) runs **identically** before final mastering for both branches (zero loudness/ducking inside intermediate batches!).
- **Branch 1 (`not has_dialogue_locked_clips`):** Exact unchanged FS-038 / FS-042 1-pass filtergraph (`threshold=0.05`, `attack=20:release=250`, strictly 1 `alimiter=limit=0.95:level=false`).
- **Branch 2 (`has_dialogue_locked_clips == True`):**
  1. Compute `eff_dialogue_duck_ratio = max(5.0, min(8.0, float(music_cfg.get("dialogue_ducking_ratio") or max(ducking_ratio, 5.0))))`.
  2. Helper `_append_dialogue_music_mix_parts(parts_list, *, out_label)`:
     - If `has_music and music_idx is not None`:
       - `[mbed]` trimmed/padded to `total_video_dur`, `volume={music_gain_db:.2f}dB`, tail `afade`.
       - If `ducking_enabled`:
         ```python
         parts_list.append("[adial]asplit=2[adial_mix][adial_sc]")
         parts_list.append(
             f"[mbed][adial_sc]sidechaincompress=threshold=0.02:ratio={eff_dialogue_duck_ratio:.2f}:attack=180:release=260:knee=2.82843,"
             f"aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
             f"apad=whole_dur={total_video_dur:.6f},atrim=0:{total_video_dur:.6f},asetpts=PTS-STARTPTS[mduck]"
         )
         parts_list.append(
             f"[adial_mix][mduck]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3[{out_label}]"
         )
         ```
       - Else: `[adial][mbed]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3[{out_label}]`.
     - Else: `[adial]acopy[{out_label}]`.
  3. **Pass 1 (Audio-Only Integrated Loudness Probe via `filter_loudness.ffscript` + `filter_script_flag`):**
     - Inputs: `active_paths` (+ `-stream_loop -1 -i music_path` if `has_music`), NO video filtergraph, NO watermark inputs.
     - Builds `[adial]` via `_build_segment_audio_only_filter_parts(...)` + `_append_dialogue_music_mix_parts(..., out_label="apre_loud")` + `[apre_loud]ebur128=peak=true[ameter]`.
     - Runs `["ffmpeg", "-y", "-nostats", "-v", "info", ..., filter_script_flag, loudness_script_path, "-map", "[ameter]", "-vn", "-f", "null", "-"]`.
     - Fails fast on non-zero return code. Parses last `Integrated loudness:\n  I: <val> LUFS` from `stderr`.
     - Computes `loudness_gain_db = max(-18.0, min(12.0, -16.0 - measured_lufs))` when finite and `measured_lufs > -60.0`, else `0.0`.
  4. **Pass 2 (Final Video + Audio Encode via `filter_final.ffscript` + `filter_script_flag`):**
     - Builds video + `[adial]` via `_build_segment_av_filter_parts(...)` + `_append_dialogue_music_mix_parts(..., out_label="apre_loud")`.
     - If `wm_bundle is not None`:
       - `[apre_loud]volume={loudness_gain_db:.3f}dB[apre_wm]`
       - `[apre_wm]` -> `[abase_wm]` + `[asfx_wm]` -> `[abase_wm][asfx_wm]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.812831:level=false[aout]`.
     - Else:
       - `[apre_loud]volume={loudness_gain_db:.3f}dB,alimiter=limit=0.812831:level=false[aout]`.
     - Encodes `-c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart`, enforces `_validate_av_parity` (`<= 0.10s`), atomic `os.replace`, cleans `stitch_tmp_dir` in `finally:`.
     - Returns all existing keys PLUS `"dialogue_locked_mastering": has_dialogue_locked_clips`, `"loudness_measured_pre_lufs": measured_pre_lufs`, `"loudness_gain_applied_db": round(loudness_gain_db, 3)`.

---

## 4. Dependency Graph, Zero-Regression Matrix & Execution DAG

### 4.1 Module Dependency Graph

```mermaid
graph LR
    A["Module A: Dialogue Constants<br/>& RIFF/ffprobe Preflight Gate"]
    B["Module B: relay_meta.json<br/>Provenance & Hash Matcher"]
    C["Module C: 48 kHz Pristine FLAC<br/>& Uniform swr Remux DSP"]
    D["Module D: 6 Audio-Guided<br/>ComfyUI Graph Builders (Inline)"]
    E["Module E: Relay Planner, Chain<br/>Assembler & Render Loops"]
    F["Module F: stitch_episode_with_music_bed<br/>Ducking & -16 LUFS (Inline)"]
    T["Part 4 Test Suite +<br/>Regression Suites"]

    A --> E
    B --> E
    C --> E
    D --> E
    E --> T
    F --> T
    A --> T
    B --> T
    C --> T
    D --> T
```

*Note on AST Isolation:* Modules **D** and **F** intentionally have **ZERO runtime dependencies** on Modules A, B, or C when AST-extracted in isolation by legacy tests (`test_fs028`, `test_fs035`, `test_fs038_part2`, `test_fs038_part3`, `test_fs042_part3`, `test_fs042_part4`).

### 4.2 Hard Regression Invariants Matrix (MUST Stay 100% Green)

| Existing Test Suite | Hard Invariants Checked | Architectural Protection Built Into This Plan |
|---|---|---|
| `tests/test_fs042_part3_colab_relay_engine.py` | Cell counts (`7/6/6`), empty outputs, valid AST, zero secrets; Cell 4 exact 29 nodes + `--cache-none`; zero forbidden tokens (`/free`, `free_memory`, `unload_models`, `VAEDecodeAudio`, `MiniMaxH3ContextWindows`, `MAX_CHAIN_RUN_FRAMES`, `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`, `or 80.0`, `1..24`, `amix`); exact `relay_checkpoint_paths` equality with `platodoom/channels.py`; `_InMemoryGCSClient` compatibility (no `get_json`/`put_json`); legacy 32 kHz `assemble_relay_chain_segment` output; `films_colab.py` `REROLL_CLIP` stamping. | Cell 4 untouched; `relay_checkpoint_paths` untouched (separate `relay_meta_checkpoint_path`); `resolve_relay_chain_execution_plan` uses `head_object` + `_download_atomic` only; default `audio_sample_rate=None` preserves 32 kHz on legacy calls; zero forbidden strings even in comments! |
| `tests/test_fs042_part4_scalable_episode_assembly.py` | Zero raw inline `"-filter_complex"` literal inside `stitch_episode_with_music_bed` AST; local `tempfile` & `shutil` imports; zero `amix`; every `alimiter=` has `:level=false`; 5-notebook byte-identical `_apply_platodoom_watermark_standalone`; direct `<= 32` + hierarchical `> 32` (`24`-batch FLAC) + 49-seg singleton + 105-clip ordering + FFmpeg 6.1.1 parity. | Pass 1 `ebur128` AND Pass 2 final encode BOTH use `filter_script_flag` + `.ffscript`; `_apply_platodoom_watermark_standalone` untouched across all notebooks; hierarchical batching preserved untouched before final mastering. |
| `tests/test_fs038_part3_audio_mastering.py` | Literal `"sidechaincompress=threshold=0.05"` and exact 3-line post-`sidechaincompress` `aresample=48000` / `apad` regex inside `stitch_episode_with_music_bed`; strictly ONE `alimiter=limit=0.95:level=false` and `<= 0.10 dB` RMS shift without music on non-dialogue episodes; every `alimiter=` anywhere in notebook has `:level=false`. | Non-dialogue branch (`not has_dialogue_locked_clips`) stays 100% untouched; dialogue-locked branch uses strictly ONE `alimiter=limit=0.812831:level=false` and identical 3-line post-`sidechaincompress` `apad` formatting. |
| `tests/test_fs028_visual_styles_and_zero_lora.py` & `tests/test_fs035_social_full_parity.py` & `tests/test_fs038_part2_colab_graphs.py` | Engine Cell 3 `discover_episode_on_gcs` precedes `files_to_fetch.append((REALISM_LORA_REPO`; AST-extracted `build_realism_production_graph` & `build_episode_clip_graph` keep `"scheduler": "beta"` on non-dialogue clips; Batch retains `STYLIZED_REALISM_CONFLICT`; `ACTIVE_VRAM_GB = require_probed_vram_gb()` remains before discovery / FIFO claim loop. | Standalone builders implement dialogue logic inline with `"scheduler": "simple"` gated strictly on `dialogue_guide_audio_name` being set; Engine Cell 3 preserves order; Batch retains `STYLIZED_REALISM_CONFLICT`. |
| `tests/test_colab_drive_notebook_sync.py` | Valid `.ipynb` JSON structure, `#@param` headers (`GCS_BUCKET`, `EPISODE_ID`, `REROLL_CLIP`, etc.), Drive sync roundtrip cleanly across stamped notebooks. | Zero changes to cell counts, metadata, or `#@param` lines; clear all code cell `outputs: []` and `execution_count: null`. |

### 4.3 Stage 3 Single-Implementer Execution DAG

Because `architecture-implementer` is the sole Stage 3 owner on one worktree, the execution DAG orders notebook implementation sequentially by canonical anchor (`Engine` first -> port/adapt to `Turbo8` and `Batch`), followed by parallelizable verification test construction and final full-suite execution:

```mermaid
flowchart TD
    S0["Step 0: Baseline Verification<br/>Run existing FS-042/038/028/Drive suites<br/>confirm clean starting baseline"]
    S1["Step 1: Implement Canonical Engine Notebook<br/>MiniMax_H3_Episode_Engine.ipynb<br/>(Cell 3 boot-skip, Cell 5 Modules A-E, Cell 6 Module F)"]
    S2["Step 2: Port & Adapt Turbo8 Draft Notebook<br/>MiniMax_H3_Prompt_Lab_Turbo8.ipynb<br/>(Cell 5 Modules A-E + concat_draft_clips_uniform)"]
    S3["Step 3: Port & Adapt Warm FIFO Batch Notebook<br/>MiniMax_H3_Episode_Batch.ipynb<br/>(Cell 5 Modules A-E w/ StructuralJobError + Module F parity)"]
    S4["Step 4: Static Parity & Hygiene Gate<br/>Verify JSON/AST, cell counts 7/6/6, empty outputs,<br/>5-notebook watermark SHA-256 identity, zero forbidden tokens"]
    S5["Step 5: Build Dedicated FS-043 Part 4 Test Suite<br/>tests/test_fs043_part4_colab_audio_guided_rendering.py<br/>(T1..T6 covering all 3 notebooks + real ffmpeg/ffprobe)"]
    S6["Step 6: Full Runtime Verification Gate<br/>Run Part 4 suite + ALL 6 regression suites<br/>(including FFmpeg 6.1.1 parity if present)"]

    S0 --> S1
    S1 --> S2
    S1 --> S3
    S2 --> S4
    S3 --> S4
    S4 --> S5 --> S6
```

*Parallelization note:* Within Step 2 and Step 3, `Turbo8` and `Batch` have zero inter-file dependency once `Engine`'s canonical helper signatures (Modules A–F) are finalized in Step 1; both are cleanly updated in one batched implementer pass before Step 4's cross-notebook parity audit.

### 4.4 Mandatory Part 4 Verification Test Matrix (`tests/test_fs043_part4_colab_audio_guided_rendering.py`)

`architecture-implementer` MUST write and pass all six test groups (`T1`–`T6`) using real AST-extracted notebook helpers and real local `ffmpeg`/`ffprobe` binaries (zero synthetic DSP mocks!):

- **T1 — Static Notebook Parity, Cell-Count & Forbidden-Token Gate (Engine, Turbo8, Batch):**
  - Verifies exact cell counts (`7/6/6`), empty `outputs`, valid Python AST across all code cells, zero secrets, Cell 4 exact 29 nodes + `--cache-none`, zero `amix` / `resampler=soxr` / raw `"-filter_complex"` in stitchers, every `alimiter=` includes `:level=false`, 5-notebook byte-identical `_apply_platodoom_watermark_standalone`, and Engine Cell 3 boot-skip logic (`all_clips_dialogue_locked`).
- **T2 — Preflight Staging & Exact Sample Integrity Gate (§6.1, EC-14, Hash-Scoped Cache Hazard `M-02`):**
  - Tests `resolve_clip_dialogue_spec`, `probe_wav_exact_samples`, `verify_dialogue_wav_pair`, and `download_dialogue_wav_pair_hash_scoped` across Engine, Turbo8, and Batch on real synthesized WAVs:
    - Exact pass on standalone `124f`/`243f`/`362f` and chained `102f`/`153f`/`204f`/`255f`/`306f` pairs.
    - Hard fail-fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (`StructuralJobError` in Batch, `RuntimeError` in Engine/Turbo8) on: wrong guide sample rate (`48000` instead of `32000`), mono guide (`1 ch`), off-by-1 sample count (`% 800 != 0`), wrong master sample count, truncated RIFF `data` chunk, and missing GCS object.
    - Same-size edited WAV cache-busting proof: two distinct WAVs with identical byte size (`1,296,044 B`) and different `dialogue_track_hash` downloaded via `download_dialogue_wav_pair_hash_scoped` return distinct audio bytes (zero stale cache hit!).
- **T3 — ComfyUI Audio-Guided Graph Contract Across All 3 Notebooks & All 4 Relay Roles (§6.2, EC-09, EC-10, EC-15):**
  - **Standalone (`unchained`):** `MiniMaxH3AddGuide(audio=..., frame_idx=0, audio_vae=["4", 0], latent=["6", 1])`, zero `ref_audios.ref_audio_*` even if legacy `ref_audio_names` passed (EC-09), Realism LoRA bypassed (`"17"` absent, `"18"` `MiniMaxH3SigmaShift(12.0, 3.0)` mounted, `r34l1sm` stripped, `download_hf_weight` called `0` times, stdout captures `[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED`), Base non-Turbo `scheduler == "simple"`, Turbo8 keeps `"5"` Turbo8 LoRA + `"simple"` + 8 steps; visual `start_frame` (`0`) & `end_frame` (`-1`) coexist cleanly.
  - **Chained (`chain_root`, `chain_interior`, `chain_terminal`, EC-10):** `frame_idx = 0` on `chain_root`, `frame_idx = 39` on `chain_interior`/`chain_terminal` wired on `[win_id, 0]` strictly **BEFORE** `MiniMaxH3LatentTailGuide` (so `BasicGuider` still receives `[tail_guide_id, 0]`!), coexisting with `middle_frame` (`39+rel`) and `end_frame` (`-1`), zero `ref_audios`, Realism LoRA bypassed, `LatentCut(dim="x", -65, 65)` + `SaveLatent` audio tail preserved on `chain_root`/`chain_interior`, and fail-fast on conflicting `frame_idx < 39`.
- **T4 — `relay_meta.json` & `dialogue_track_hash` Selective Invalidation State Machine (§6.3 #3, EC-12):**
  - Across Engine, Turbo8, and Batch (using `_InMemoryGCSClient` without `get_json`/`put_json`):
    - Standalone clip: matching hash reuses checkpoint; changed hash invalidates only that clip; removed dialogue lock invalidates clip; cached 32 kHz non-dialogue clip in a mixed episode transparently upgrades to 48 kHz without GPU re-render.
    - 5-clip continuous chain (`C1..C5`): all 5 cached + `relay_meta.json` matching -> `skip_assembled`; editing `C3`'s `dialogue_track_hash` invalidates `C3..C5` (`resume_pos == 2`, `verified_parts == [C1, C2]`) while preserving `C1..C2` intact (both under `reroll_clip=0` and `reroll_clip=3`!).
    - Mixed chain upgrade: cached valid 32 kHz non-dialogue `C1..C2` upgraded transparently to 48 kHz FLAC when `C3` becomes dialogue-locked, while corrupt audio still triggers EC-07 backward recovery.
- **T5 — Real Local `ffmpeg`/`ffprobe` Pristine 48 kHz Substitution, Chained Relay & Turbo8 Uniform Draft Concat (§6.3 #1, EC-11):**
  - Verifies `remux_standalone_clip_with_master_audio` replaces a 440 Hz "fake BigVGAN" 32 kHz audio track with a pristine 1000 Hz 48 kHz Voice Studio master WAV (`-c:v copy`, FFT proves 1000 Hz present & 440 Hz completely absent — zero blending!, `48000 Hz / 2 ch`, `|a_dur - v_dur| <= 0.10s`).
  - Verifies `encode_master_wav_to_relay_flac` (`48000 Hz`, exact `T_aud * 1200`, `tol=0`) + `resample_relay_flac_to_48k` (`32 kHz -> 48 kHz` built-in `swr`, exact `T_aud * 1200`, `tol=0`) + `assemble_relay_chain_segment(..., audio_sample_rate=48000)` on a 3-clip mixed dialogue + non-verbal `39f`/`51m` chain -> exact frame sum, exact 48 kHz sample sum (`0.000 ms` drift), `48000 Hz / 2 ch` MP4.
  - Verifies Turbo8 `concat_draft_clips_uniform` cleanly concatenates a `48 kHz` dialogue-locked draft clip + a cached `32 kHz` non-dialogue draft clip + a `48 kHz` chained draft clip into one uniform `48,000 Hz` stereo MP4 with zero drift.
- **T6 — Real Local `ffmpeg`/`ffprobe` Mixed-Episode Stitching, Speech-Aware Ducking & `-16.0 LUFS` Mastering (§6.3 #2, Engine Cell 6 & Batch Cell 5):**
  - Combines: (1) standalone pristine `48 kHz` dialogue-locked clip (`124f`, `-17.0 LUFS` active speech), (2) non-verbal `32 kHz` clip (`124f`, ambient), (3) `39f`/`51m` chained dialogue-locked `48 kHz` clip (`124f + 102f`), plus (4) continuous channel music bed + CRT watermark ON and OFF.
  - Verifies on BOTH Engine Cell 6 and Batch Cell 5 (in AST-isolated namespace):
    - Output is uniform `48,000 Hz` stereo, `|a_dur - v_dur| <= 0.10s`, zero inline `"-filter_complex"`, strictly ONE `alimiter=limit=0.812831:level=false`, zero temp file leaks.
    - Integrated loudness measured via real `ffmpeg ebur128=peak=true` is within **`-16.0 LUFS` ± 1.0 LU**, and true peak is **`<= -1.5 dBFS`**.
    - Music-bed attenuation during active speech spans vs. silent spans measures **`10–14 dB`** (proving real speech-aware ducking!).
- **Mandatory Regression Verification Command (ALL MUST PASS 100%):**
  ```bash
  python3 -m unittest \
    tests/test_fs043_part4_colab_audio_guided_rendering.py \
    tests/test_fs042_part3_colab_relay_engine.py \
    tests/test_fs042_part4_scalable_episode_assembly.py \
    tests/test_fs038_part3_audio_mastering.py \
    tests/test_fs038_part2_colab_graphs.py \
    tests/test_fs028_visual_styles_and_zero_lora.py \
    tests/test_colab_drive_notebook_sync.py
  ```
  *(Note: run with the project's Python interpreter that has `numpy`/`Pillow` installed, e.g., the active venv or `python3` verified in Stage 3.)*

