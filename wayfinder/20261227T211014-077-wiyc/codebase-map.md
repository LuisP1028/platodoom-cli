# Codebase & Dataflow Map — FS-043 Part 2 of 4

**Run ID:** `20261227T211014-077-wiyc`  
**Branch:** `agent/codebase-mapper-20261227T211014-077-wiyc`  
**Specification Scope:** `functional_specification_043.md` — **PART 2 OF 4 ONLY** (§4.1–§4.3, §5, §8.1 [local assembly budget], EC-05..EC-09, EC-12, §9 #2)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`) and `RULE[user_global]`.

---

## 1. Scope & Strict Partition Boundaries (FS-043 Part 2 of 4)

### In Scope (Part 2 of 4)
1. **Per-Clip Multi-Character `dialogue_track` Schema & Manifest Integration (`platodoom/channels.py`):**
   - Exact §4.1 `T_aud` timeline table (standalone `124/243/362` and FS-042 `51m` chained `102/153/204/255/306`), `0.15s` tail margin, `N_guide_32k = T_aud * 800`, `N_master_48k = T_aud * 1200`.
   - Per-clip `dialogue_track` normalization, speaker resolution against visual references (`DIALOGUE_SPEAKER_NOT_IN_CLIP`, EC-08), chronological global speaker IDs `(S1, S2, ...)`, hard fit gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, EC-05), mutual exclusion with legacy `<Audio 1..3>` (`voice_references: []`, EC-09), ComfyUI `#18311` positive clean-frame wording validation, verbatim `<d>[Language] ...</d>` integrity validation, and 100% backward compatibility when `dialogue_track` is omitted or `mode == "none"`.
   - `ChannelGCSStore.validate_episode_assets_on_gcs` and `ChannelGCSStore.publish_episode_manifest` integration (verifying/auto-assembling `master_48k.wav` and `guide_32k.wav` before writing `episode.json`).
2. **Deterministic Exact-Sample Local FFmpeg Dialogue Assembler (`platodoom/dialogue_assembler.py` — NEW):**
   - Local FFmpeg mixer/resampler homogenizing mixed-rate takes (e.g. `24 kHz` Qwen3 + `48 kHz` VoxCPM2, EC-06), per-line gain trim (`[-6.0, +6.0] dB`), `10 ms` click-free fades, exact millisecond placement with non-attenuated overlapping speech (`amix=...:normalize=0`, EC-07), `-17.0 LUFS ± 1.0 LU` normalization + `<= -1.5 dBFS` true-peak limiting, emitting bit-exact `clip_<tok>_master_48k.wav` (`48 kHz`, 2 ch, `T_aud * 1200` samples) and `clip_<tok>_guide_32k.wav` (`32 kHz`, 2 ch, `T_aud * 800` samples, `% 800 == 0`).
   - Deterministic SHA-256 `dialogue_track_hash` and GCS custom-metadata cache check (`head_object`) skipping redundant re-assembly/re-upload when hash + exact sample counts match, and invalidating deterministically on any line/timing/generation edit (EC-12).
3. **Episode Compiler & Prompt Synchronization (`platodoom/episode_compiler.py`):**
   - Synchronize `_build_dialogue_instructions`, `_build_clip_ref2va_prompt`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `_validate_and_hydrate_compiled_clips`, and `reindex_custom_clips` with `dialogue_track.mode == "voice_studio_locked"`.
   - Enforce zero `<Audio N>`, zero `+ audio reference`, exact chronological verbatim `<d>[Language] ...</d>` lines attributed to `<Subject N> (Sx)` / off-screen narrator / compound `(Sx,Sy)` overlap tags, opening-silence & lip-closure beat cues, ComfyUI `#18311` clean-frame wording, and post-compile verbatim integrity verification (§5 #4).
4. **Hermetic Bundle Lockstep Parity (for new module `platodoom/dialogue_assembler.py`):**
   - Register `"platodoom/dialogue_assembler.py"` in both `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs` (`const RUNTIME_BUNDLE_MANIFEST`) in exact lockstep (`182 -> 183` entries) and update the 8 existing tests asserting exact length `182`.

### Strictly Out of Scope — DO NOT EDIT
- **Part 1 (Already Merged at `bb87f96`):** `platodoom/voice_studio.py` (read-only reference only)
- **Part 3 (Deferred):** `platodoom/films.py` (HTTP API `/api/channels/<cid>/dialogue/assemble` and Studio UI)
- **Part 4 (Deferred):** ALL `notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, etc.)
- **Protected Surfaces:** `platodoom/gcs_storage.py` (read-only), `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/films_colab.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape & Entry Points

### Repository Layout (Relevant Subsystems)
```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative domain & evaluation glossary
├── functional_specification_043.md      # Target spec (351 lines)
├── docs/
│   ├── voice_cloning_and_minimax_h3_research.md          # Primary-source H3 AddGuide & #18311 audit
│   └── voxcpm2_and_qwen3_tts_official_contracts_research.md
├── package.json                         # npm packaging ("platodoom/" directory glob)
├── bin/platodoom.mjs                    # Node launcher + mirrored RUNTIME_BUNDLE_MANIFEST (182 entries)
├── platodoom/
│   ├── bundle.py                        # Python RUNTIME_BUNDLE_MANIFEST (182 entries — lockstep with .mjs)
│   ├── gcs_storage.py        (4,072 L)  # Pure-stdlib GCS JSON API v1 client (FilmsGCSStore) [READ-ONLY]
│   ├── channels.py          (11,699 L)  # Episode manifest schema, Ref2VA prompt formatter/validator, ChannelGCSStore
│   ├── episode_compiler.py   (5,293 L)  # Single-clip, full-episode, verbatim & reroll compilers
│   ├── visual_styles.py                 # Visual style & aesthetics.md dialogue conditioning helpers
│   ├── voice_studio.py       (5,740 L)  # Part 1 merged: Voice Studio domain, Whisper ASR, takes library [READ-ONLY]
│   ├── films.py             (28,263 L)  # Local HTTP server & Studio UI [DO NOT EDIT — Part 3]
│   ├── batch_queue.py                   # FIFO batch queue enqueue/claim calling publish_episode_manifest
│   ├── films_colab.py                   # Colab staging calling publish_episode_manifest / validate_episode_assets_on_gcs
│   └── gemini_compiler.py               # Public website compiler calling compile_single_custom_clip [DO NOT EDIT]
└── tests/
    ├── test_fs031_per_clip_dialogue_controls.py
    ├── test_fs041_part1_voice_studio_contracts_and_store.py  # Contains reusable _LoopbackGCSState & _make_wav_bytes
    ├── test_fs042_part1_relay_grid_and_caps.py               # FS-042 unlimited clips & 39f/51m relay test suite
    └── test_fs043_part1_voice_studio_hardening_and_asr.py    # Part 1 verification suite
```

### Runtime Environment & Empirical Tooling Verification
- **OS & Media Binaries:** macOS with Homebrew `ffmpeg 9.0.1` and `ffprobe` installed at `/opt/homebrew/bin/ffmpeg` and `/opt/homebrew/bin/ffprobe`.
- **Verified Local FFmpeg Filters (`ffmpeg -hide_banner -filters` & `-h filter=...`):**
  - `aresample` (supports both `swr` default and `soxr` with `precision`), `aformat`, `volume`, `afade`, `adelay`, `amix` (supports `normalize=0`), `apad`, `atrim`, `asetpts`, `asplit`, `anullsrc`, `ebur128`, `loudnorm`, `alimiter` (supports `limit`, `level=false`, `latency=true`).
- **Import Performance & Pure-Stdlib Invariant:**
  - `platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, and `platodoom/voice_studio.py` strictly use Python stdlib only at import time (zero eager `numpy`, `scipy`, `soundfile`, `torch`, `PIL`, or `google.*`), maintaining `<= 500 ms` localhost cold-boot latency.
  - **Import DAG (Must Stay Acyclic):**
    - `gcs_storage.py` → `config.py`
    - `channels.py` → `config.py`, `films.py` (errors/constants), `visual_styles.py` (lazy-imports `gcs_storage.py` inside functions/methods)
    - `episode_compiler.py` → `channels.py`, `films.py`, `visual_styles.py`
    - `voice_studio.py` → `channels.py`, `films.py`, `gcs_storage.py`
    - **`dialogue_assembler.py` (NEW):** imports `channels.py`, `films.py`, `gcs_storage.py` (pure stdlib + subprocess `ffmpeg`/`ffprobe` + `wave`/`struct` RIFF parsing). `channels.py` and `episode_compiler.py` can either host the pure schema/timeline constants in `channels.py` (imported by `dialogue_assembler.py`) or lazy-import `dialogue_assembler.py` inside functions/methods so zero circular imports occur.

---

## 3. End-to-End Dataflow & Storage

### Current Runtime Dataflow (Pre-FS-043 Part 2)
```text
[Studio UI / Caller (films.py, batch_queue.py, films_colab.py, gemini_compiler.py)]
   │
   ├─► Single Clip:  episode_compiler.compile_single_custom_clip(...)
   │      ├─ validate_clip_num_frames + resolve_clip_continuation (39f/51m)
   │      ├─ validate_clip_reference_caps (1..9 visual, 0..3 voice, <=12 total)
   │      ├─ _normalize_single_clip_visual_references + compute_visual_slot_layout
   │      ├─ normalize_voice_references (legacy <Audio 1..3>)
   │      ├─ _build_dialogue_instructions(eff_dialogue, bound_voices, ...)
   │      ├─ LLM (agy-local / gemini / qwen3.8-27b) OR Verbatim fast path
   │      └─ _build_clip_ref2va_prompt ─► format_ref2va_prompt ─► validate_ref2va_prompt
   │
   ├─► Full Episode: episode_compiler.compile_episode_prompts(...) / compile_verbatim_episode(...)
   │      ├─ _build_episode_compiler_prompt ─► LLM
   │      └─ _validate_and_hydrate_compiled_clips ─► _build_clip_ref2va_prompt ─► validate_episode_manifest
   │
   ├─► Clip Re-Roll: episode_compiler.reroll_single_clip(...)
   │      ├─ validate_episode_manifest(draft_for_validation, strict_profile=True)
   │      ├─ _build_reroll_compiler_prompt ─► LLM (or verbatim)
   │      ├─ _build_clip_ref2va_prompt
   │      └─ validate_episode_manifest(updated_draft, strict_profile=True)
   │
   └─► Publish:      ChannelGCSStore.publish_episode_manifest(channel_id, manifest)
          ├─ validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)
          ├─ validate_episode_assets_on_gcs(normalized)  [head_object on every ref/voice/music]
          ├─ gcs.put_json("channels/<cid>/episodes/<ep_id>/episode.json", normalized, custom_metadata=...)
          └─ sync_watermark_logo_to_gcs()
```

### Target Part 2 Dataflow Additions
1. **Voice Studio Dialogue Take Inputs (from Part 1 `{GCS Single Source of Truth}`):**
   - Synthesized takes live at `voice_studio/jobs/<job_id>/outputs/take_<NN>.wav` (returned by `VoiceStudioGCSStore.list_dialogue_takes()` at `platodoom/voice_studio.py:4809`), or episode-scoped custom dialogue uploads at `channels/<channel_id>/episodes/<episode_id>/dialogue/<file>.wav`.
   - Note: `VoiceStudioGCSStore` takes may be `48,000 Hz` (`VoxCPM2`) or `24,000 Hz` (`Qwen3-TTS`) mono or stereo WAVs.
2. **Local Assembly & GCS Cache (`platodoom/dialogue_assembler.py`):**
   - Inputs: `channel_id`, `episode_id`, `clip_index`, `target_frame_count` (or `num_frames` + `chain_from_previous` + `continuation`), `visual_references`, `lines[]`, `audio_policy="studio_dialogue_only"`, `gcs_store`.
   - Validates speaker binding (`character_ref` in `visual_references` with valid `subject_slot`), GCS existence (`head_object` capturing `audio_generation`), exact probed duration (within `<= 50 ms` of declared `duration_sec`), hard duration gate (`max_end <= max_spoken_end_sec`), and computes SHA-256 `dialogue_track_hash`.
   - Checks GCS cache via `head_object` on:
     - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_master_48k.wav`
     - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_guide_32k.wav`
     (using `format_clip_index_token(clip_index)` → `"01".."99"`, `"100"`, etc.)
   - On cache hit (both exist, custom metadata `dialogue_track_hash` matches, expected sample counts match, byte size valid): returns cached metadata without re-running FFmpeg or re-uploading.
   - On cache miss: downloads line WAVs to a `0o700` temp directory, runs deterministic local FFmpeg mastering, verifies exact RIFF PCM sample counts (`T_aud * 1200` and `T_aud * 800`), uploads both WAVs with custom metadata (`dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`), cleans up temp dir in `try/finally`.
3. **Manifest Publication (`ChannelGCSStore.publish_episode_manifest`):**
   - When any clip has `dialogue_track.mode == "voice_studio_locked"`:
     - If assembled artifacts are missing or `dialogue_track_hash` is absent/stale, runs `assemble_clip_dialogue_track(...)` (using the store's `FilmsGCSStore`) BEFORE `validate_episode_manifest` / `validate_episode_assets_on_gcs` / `put_json`, failing fast on any overflow, missing speaker, or missing audio before mutating `episode.json`.
   - `validate_episode_assets_on_gcs` verifies `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and every `line["audio_gcs_path"]` via `head_object` (`size_bytes > 0`).

---

## 4. Exact Mathematical Timeline Grid & Local FFmpeg DSP Invariants

### 4.1 Exact §4.1 Timeline Grid (Verified First-Principles Math)
Constants: `CLIP_FPS = 24`, `AUDIO_LATENT_HZ = 40` (`FRAME_RESCALE = 5/3`), `GUIDE_SAMPLE_RATE = 32000` (`800` samples/token), `MASTER_SAMPLE_RATE = 48000` (`1200` samples/token), `DIALOGUE_TAIL_SAFETY_MARGIN_SEC = 0.15`.

| Clip Mode | `target_frame_count` (`F`) | Video Dur (`F / 24`) | `T_aud` | `clip_duration_sec` (`T_aud / 40`) | `N_guide_32k` (`T_aud * 800`, `% 800 == 0`) | `N_master_48k` (`T_aud * 1200`) | `max_spoken_end_sec` (`min(F/24, T_aud/40) - 0.15`) | `frame_idx` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standalone 5s | `124` | `5.1667s` | `207` | `5.175s` | `165,600` | `248,400` | `5.0167s` | `0` |
| Standalone 10s | `243` | `10.1250s` | `405` | `10.125s` | `324,000` | `486,000` | `9.9750s` | `0` |
| Standalone 15s | `362` | `15.0833s` | `603` | `15.075s` | `482,400` | `723,600` | `14.9250s` | `0` |
| Chained `m=2` | `102` (win `141`) | `4.2500s` | `170` | `4.250s` | `136,000` | `204,000` | `4.1000s` | `39` |
| Chained `m=3` | `153` (win `192`) | `6.3750s` | `255` | `6.375s` | `204,000` | `306,000` | `6.2250s` | `39` |
| Chained `m=4` | `204` (win `243`) | `8.5000s` | `340` | `8.500s` | `272,000` | `408,000` | `8.3500s` | `39` |
| Chained `m=5` | `255` (win `294`) | `10.6250s` | `425` | `10.625s` | `340,000` | `510,000` | `10.4750s` | `39` |
| Chained `m=6` | `306` (win `345`) | `12.7500s` | `510` | `12.750s` | `408,000` | `612,000` | `12.6000s` | `39` |

**Critical Formula Reconciliation:**
- `max_spoken_end_sec = round(min(F / 24.0, T_aud / 40.0) - 0.15, 4)` matches **all 8 rows** of FS-043 §4.1 to 4 decimal places (specifically `5.0167s` for `124f` where `F/24 < T_aud/40`, and `14.9250s` for `362f` where `T_aud/40 < F/24`, while all `243f` and `51m` chained tiers satisfy `F/24 == T_aud/40` identically).
- `target_frame_count` matches `effective_clip_visible_frames(num_frames, chain_from_previous=..., continuation=...)` in `platodoom/channels.py:1038`: standalone clips map `num_frames -> {124, 243, 362}` and chained clips map `continuation["extension_frames"] -> {102, 153, 204, 255, 306}`. Legacy montage frames `(56, 73, 90, 107)` are NOT in the §4.1 grid and must fail fast when `dialogue_track.mode == "voice_studio_locked"`.

### 4.2 Local FFmpeg DSP & Budget Traps (Verified Against Local `ffmpeg 9.0.1`)
1. **Never use default `amix` attenuation:** FFmpeg `amix` defaults to `normalize=1` (dividing amplitude by `inputs`). MUST pass `amix=inputs=<K>:duration=first:dropout_transition=0:normalize=0` onto an `anullsrc` canvas of exact `N_master_48k` samples so overlapping lines (EC-07) sum without unintended attenuation.
2. **Prevent `alimiter` lookahead time shift:** Local `ffmpeg -h filter=alimiter` confirms `latency` (`compensate delay`) defaults to **`false`** and `level` (`auto level`) defaults to **`true`**. MUST pass `alimiter=limit=0.841395:level=false:latency=true:attack=5:release=50` (`-1.5 dBFS = 10^(-1.5/20) ≈ 0.841395`) ONLY when needed (or always with `level=false:latency=true`) so zero 5 ms lookahead drift is introduced and peaks never exceed `-1.5 dBFS`.
3. **Linear 2-Pass Loudness Normalization on Sparse Dialogue (`-17.0 LUFS ± 1.0 LU`):**
   - Pass 1: Mix all lines (`aresample=48000`, `aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo`, `volume={gain_db}dB`, `afade=t=in:st=0:d=0.01`, `afade=t=out:st={max(0,dur-0.01)}:d=0.01`, `adelay={delay_ms}|{delay_ms}`, summed via `amix=...:normalize=0` onto `N_master_48k` silent canvas, trimmed to exact `end_sample={N_master_48k}`) into a 48 kHz float temp WAV while measuring integrated loudness (`loudnorm=I=-17:TP=-1.5:LRA=11:print_format=json` or `ebur128`).
   - Pass 2: Apply linear scalar gain (`delta_db = -17.0 - measured_i`, guarded for near-silent inputs where `measured_i <= -60.0` so silence doesn't amplify noise) + `alimiter=limit=0.841395:level=false:latency=true` + exact sample lock (`apad=whole_len={N_master_48k},atrim=end_sample={N_master_48k},asetpts=PTS-STARTPTS`) → `pcm_s16le` `48,000 Hz` stereo `master_48k.wav`; and derive `guide_32k.wav` directly from that mastered 48k stream via `asplit` (or direct resample from `master_48k.wav`) using `aresample=32000,aformat=sample_rates=32000:channel_layouts=stereo,apad=whole_len={N_guide_32k},atrim=end_sample={N_guide_32k},asetpts=PTS-STARTPTS` → `pcm_s16le` `32,000 Hz` stereo `guide_32k.wav`.
   - Post-verify BOTH WAV files via pure-Python RIFF header inspection (`sample_rate`, `channels == 2`, exact `sample_count`, `guide_samples % 800 == 0`).
   - **Budget Check (§8.1):** Max `15.08s` clip = `723,600 * 4 = 2.89 MB` (`48k` 16-bit stereo) + `482,400 * 4 = 1.93 MB` (`32k` 16-bit stereo) = `~4.82 MB` total (fits single multipart upload `<= 5 MiB` threshold in `FilmsGCSStore`!). Local 2-pass FFmpeg on Apple Silicon executes in `~100–250 ms` (well inside `<= 500 ms` compute budget).

---

## 5. Existing Modules & Functions to Reuse

### 5.1 `platodoom/channels.py`
| Symbol | Location | Exact Signature & Behavior | Reuse / Extension Role |
|---|---|---|---|
| `CANONICAL_CLIP_NUM_FRAMES`, `VALID_CHAIN_EXTENSION_FRAMES`, `CLIP_FPS`, `SUPPORTED_VOICE_LANGUAGES` | `L97–L151` | `(124, 243, 362)`, `(102, 153, 204, 255, 306)`, `24`, 11 official H3 languages | Reuse directly as authoritative frame/language enums |
| `resolve_clip_continuation` | `L842–L1035` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation: Optional[Mapping] = None) -> Optional[Dict[str, int]]` | Reuse for FS-042 `39f`/`51m` grid validation (`overlap_frames=39`, `extension_frames`, `window_frames`) |
| `effective_clip_visible_frames` | `L1038–L1053` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping] = None) -> int` | Reuse to map any clip to its exact `target_frame_count` (`124/243/362` standalone or `102/153/204/255/306` chained) |
| `compute_visual_slot_layout` | `L1297–L1353` | `(references: Sequence[Mapping]) -> Dict[str, Any]` (`entries`, `pic_count`, `subject_count`, `pic_to_subject`, `subject_to_pic`, `keyframe_slots_set`, `style_subject_slots`) | Reuse as single source of truth to resolve `character_ref` (`refs/people/<file>`) to `1`-based `<Subject N>` (`subject_slot`), rejecting pinned keyframes (`subject_slot is None`) |
| `build_expected_summary_task_tags` | `L1356–L1374` | `(*, chain_from_previous: bool, has_normal_references: bool, has_keyframes: bool, has_voices: bool) -> List[str]` | Reuse with `has_voices=False` on dialogue-locked clips so `summary:` produces `[reference generation]` (or `[video continuation + reference generation]`), NEVER `+ audio reference` |
| `format_clip_index_token` | `L1566–L1578` | `(clip_index: int) -> str` (`"01".."99"`, `"100"`, ...) | Reuse for deterministic `dialogue/clip_<tok>_master_48k.wav` and `clip_<tok>_guide_32k.wav` paths (FS-042 `1..N` unlimited clips) |
| `resolve_effective_clip_dialogue_mode` | `L2707–L2732` | `(clip: Mapping, *, episode_dialogue_mode: str = "non_verbal_only") -> str` | **Extend** Tier 0: `dialogue_track.mode == "voice_studio_locked"` → unconditionally `"dialogue_allowed"` |
| `extract_dialogue_blocks` / `validate_dialogue_tags_syntax` | `L2735–L2861` | Extracts/validates `<d>[Language] ...</d>` blocks | Reuse for post-compile verbatim `<d>` verification |
| `normalize_voice_language` | `L2864–L2872` | `(raw_lang: Any) -> str` | Reuse for language normalization (validate strict membership in `SUPPORTED_VOICE_LANGUAGES` for `dialogue_track.lines`) |
| `normalize_voice_references` | `L2913–L3068` | `(raw_voices, *, visual_references=()) -> List[Dict]` | Keep untouched for non-locked legacy `<Audio 1..3>` clips; bypassed/empty (`[]`) when `dialogue_track.mode == "voice_studio_locked"` |
| `format_ref2va_prompt` / `validate_ref2va_prompt` | `L3316–L4650` | 6-section Ref2VA assembler & strict validator | **Extend** for dialogue-locked clips: ComfyUI `#18311` clean-frame check, verbatim line integrity check, optional `r34l1sm` suppression when dialogue-locked |
| `validate_episode_manifest` | `L6638–L7399` | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict` | **Extend** to validate/normalize/persist `clip["dialogue_track"]`, enforce EC-05/EC-08/EC-09, and preserve backward compatibility when absent |
| `ChannelGCSStore.validate_episode_assets_on_gcs` | `L10941–L11042` | `(self, manifest: Mapping) -> Dict` | **Extend** to `head_object`-verify `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and each `line["audio_gcs_path"]` |
| `ChannelGCSStore.publish_episode_manifest` | `L11044–L11102` | `(self, channel_id, manifest, *, gcs_output_prefix=None) -> Dict` | **Extend** to auto-assemble/verify dirty or unassembled `voice_studio_locked` clips before `validate_episode_manifest` + `validate_episode_assets_on_gcs` + `put_json` |

### 5.2 `platodoom/gcs_storage.py` (READ-ONLY)
| Symbol | Location | Exact Signature & Return Shape | Reuse Role in `dialogue_assembler.py` |
|---|---|---|---|
| `FilmsGCSStore.head_object` | `L1494–L1503` | `(object_path: str) -> Optional[Dict]` returning `{object_path, gcs_uri, size, size_bytes, generation, etag, content_type, metadata: Dict[str, str], ...}` or `None` on 404 | Verify line audio exists & read `generation`; check cached `master_48k.wav` / `guide_32k.wav` custom `metadata["dialogue_track_hash"]` and `size_bytes` |
| `FilmsGCSStore.download_to_path` | `L1668–L1735` | `(object_path: str, dest_path: Path, *, chunk_bytes=262144) -> Dict` (returns meta) | Stream source Voice Studio line WAVs to `0o700` temp dir safely (`<= 16 MiB` RAM) |
| `FilmsGCSStore.put_file_streaming` | `L2153–L2189` | `(object_path: str, source_path: Path, *, content_type="", conflict_policy="unique_suffix", if_generation_match=None, custom_metadata=None) -> Dict` | Upload `master_48k.wav` & `guide_32k.wav` with `conflict_policy="replace"`, `content_type="audio/wav"`, and `custom_metadata={"dialogue_track_hash": ..., ...}` |
| `FilmsGCSStore.put_bytes` | `L2122–L2151` | `(object_path, data, *, content_type="", custom_metadata=None, conflict_policy="replace") -> Dict` | Alternative upload for small WAVs (`<= 5 MiB`) with `custom_metadata` |
| `validate_gcs_object_path` | `L217–L253` | `(object_path: str, *, allowed_prefixes=CANONICAL_GCS_PREFIXES) -> str` | Reuse for strict path validation (`voice_studio/` and `channels/` are both in `CANONICAL_GCS_PREFIXES` at `L53–L63`) |
| `GCSStorageError` | `L175–L200` | `(code, message, *, status_code=400, details=None)` | Catch & wrap or propagate cleanly with actionable fail-fast errors |

### 5.3 `platodoom/voice_studio.py` (READ-ONLY — Part 1 Baseline)
| Symbol | Location | Behavior | Reuse Role |
|---|---|---|---|
| `measure_wav_duration_exact` | `L3319–L3429` | Exact unrounded RIFF WAV / `ffprobe` parser returning `{duration_sec, sample_count, sample_rate, channels, bits_per_sample, source}` | Reuse directly (or mirror pure-stdlib RIFF logic) in `dialogue_assembler.py` for exact sample-count verification and duration probing |
| `MINIMAX_H3_ALL_CLIP_TIERS` / `MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC` | `L219–L288` | Reference tier labels and `0.15s` margin constant | Align tier recommendation labels across Voice Studio and Episode Studio (noting §4.1 exact `min(F/24, T_aud/40) - 0.15` ceiling) |
| `VOICE_JOBS_PREFIX` (`"voice_studio/jobs/"`) | `L74` | Canonical prefix for Voice Studio take WAVs (`voice_studio/jobs/<job_id>/outputs/take_NN.wav`) | Validate `line["audio_gcs_path"]` provenance |
| `VoiceStudioGCSStore.list_dialogue_takes` | `L4809–L4971` | Returns take dicts with `take_id` (`<job_id>:take_<NN>`), `gcs_object_path`, `voice_id`, `spoken_text`, `language`, `duration_sec`, `sample_rate` | Exact producer schema feeding `dialogue_track.lines[]` |

### 5.4 `platodoom/episode_compiler.py`
| Symbol | Location | Current Gap vs FS-043 §5 |
|---|---|---|
| `_build_dialogue_instructions` | `L1564–L1621` | Only handles `<Audio 1..M>`, unguided `dialogue_allowed`, and `non_verbal_only`; lacks Branch 0 for `dialogue_track.mode == "voice_studio_locked"` (chronological `[t=start..end]` line manifest, `<Subject N> (Sx)` / narrator / `(Sx,Sy)` overlap tags, opening silence & `>= 0.40s` lip-closure cues, zero `<Audio N>`, ComfyUI `#18311` clean-frame rule). |
| `_build_episode_compiler_prompt` | `L1737–L1929` | Lacks `clip_dialogue_tracks` parameter; needs per-clip locked-dialogue injection + mutual exclusion of `c_voices`. |
| `_build_reroll_compiler_prompt` | `L1932–L2175` | Reads `target_prev["voice_references"]` only; ignores `dialogue_track` and does not pass it to `_build_dialogue_instructions`. |
| `_build_clip_ref2va_prompt` | `L2667–L2919` | Lacks `dialogue_track` param; needs mutual exclusion (`norm_voices = []`), ComfyUI `#18311` negative-subtitle check, and §5 #4 post-compile verbatim `<d>[Language] ...</d>` integrity gate. |
| `_validate_and_hydrate_compiled_clips` | `L2922–L3306` | Drops `dialogue_track` when constructing `clip_entry` (`L3214–L3238`); needs `clip_dialogue_tracks` passthrough and persistence. |
| `compile_verbatim_episode` | `L3311–L3553` | Needs per-clip `dialogue_track` passthrough (and verbatim `<d>` injection with zero `<Audio N>` when locked). |
| `compile_episode_prompts` | `L3647–L3924` | Needs per-clip `dialogue_track` extraction from `request["clip_dialogue_tracks"]` / `request["clips"]`, mutual exclusion with `clip_voices_plan`, and forwarding into `_build_episode_compiler_prompt` + `_validate_and_hydrate_compiled_clips`. |
| `reroll_single_clip` | `L3927–L4546` | Accepts neither `request["dialogue_track"]` nor preserves `existing_clip["dialogue_track"]` when rebuilding `new_clip` (`L4476–L4506`). Needs override/inheritance, EC-12 hash preservation, and pre-reroll validation tolerance if lines changed relative to old prompt. |
| `reindex_custom_clips` | `L4552–L4601` | Deep-copies `dialogue_track` but does not handle clip-index path drift (`clip_03_*` -> `clip_02_*`) or Clip #1 unchaining (`target_frame_count` shift). |
| `compile_single_custom_clip` | `L4747–L5293` | Lacks `dialogue_track: Optional[Mapping[str, Any]] = None` parameter; needs pre-LLM fail-fast validation, EC-09 mutual exclusion (`bound_voices = []`), verbatim `<d>` auto-composition, LLM prompt synchronization, and persistence onto `clip_dict["dialogue_track"]`. |

---

## 6. Required Code Edits, Additions, Edge Cases & Callers

### 6.1 New Module: `platodoom/dialogue_assembler.py`
1. **Timeline & Schema Constants / Pure Helpers:**
   - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}`
   - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}`
   - `AUDIO_LATENT_HZ = 40`, `GUIDE_SAMPLE_RATE = 32000`, `MASTER_SAMPLE_RATE = 48000`, `GUIDE_SAMPLES_PER_TOKEN = 800`, `MASTER_SAMPLES_PER_TOKEN = 1200`, `DIALOGUE_TAIL_SAFETY_MARGIN_SEC = 0.15`, `MAX_DIALOGUE_LINES_PER_CLIP = 16`, `DURATION_PROBE_TOLERANCE_SEC = 0.050`.
   - `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)`
   - `recommend_fitting_frame_tier(required_end_sec, *, chain_from_previous=False)`
   - `resolve_dialogue_track_speakers(lines, visual_references)` (resolves `character_ref` against `compute_visual_slot_layout` normal `kind == "person"` slots, fails fast `DIALOGUE_SPEAKER_NOT_IN_CLIP`, sorts by `(start_offset_sec, orig_idx)`, assigns deterministic `"S1"`, `"S2"`, ... in chronological order of first vocal appearance, flags overlapping pairs `(Sx,Sy)`).
   - `compute_dialogue_track_hash(target_frame_count, target_audio_tokens, audio_policy, ordered_lines_with_generations)` — canonical SHA-256 hex digest matching §4.2 exact tuple.
   - `validate_dialogue_track_schema(raw_track, *, visual_references, num_frames, chain_from_previous, continuation, channel_id, episode_id, clip_index, require_assembled=False)` — shared by `channels.py` (`validate_episode_manifest`) and `episode_compiler.py`.
2. **Local FFmpeg Exact-Sample Assembler & GCS Cache:**
   - `assemble_clip_dialogue_track(gcs_store, *, channel_id, episode_id, clip_index, target_frame_count=None, num_frames=None, chain_from_previous=False, continuation=None, visual_references, lines, audio_policy="studio_dialogue_only", force_reassemble=False, output_prefix=None) -> Dict[str, Any]`
   - Probes GCS `head_object` on each `line["audio_gcs_path"]` (fail fast `DIALOGUE_AUDIO_MISSING`), captures `audio_generation`, checks hash-verified GCS cache on `clip_<tok>_master_48k.wav` & `clip_<tok>_guide_32k.wav` before downloading/assembling; on miss, downloads to `0o700` temp dir, verifies probed duration within `<= 50 ms` of declared `duration_sec`, enforces hard duration gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW` with exact overflow + smallest valid tier), runs deterministic 2-pass FFmpeg mixing/loudness/limiting (`-17.0 LUFS ± 1.0 LU`, `<= -1.5 dBFS`, `amix=...:normalize=0`, `alimiter=...:level=false:latency=true`, `10 ms` fades), verifies exact sample counts (`T_aud * 1200` @ `48 kHz` 2 ch; `T_aud * 800` @ `32 kHz` 2 ch, `% 800 == 0`), uploads both with `custom_metadata` (`dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`), and returns `{ok, dialogue_track, cache_hit, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash, master_meta, guide_meta, measured_lufs, measured_true_peak_dbfs, assembly_ms}`.
   - `ensure_episode_dialogue_tracks_assembled(gcs_store, manifest, *, gcs_output_prefix=None) -> Dict[str, Any]` — invoked by `ChannelGCSStore.publish_episode_manifest` to auto-assemble/verify every `voice_studio_locked` clip before persisting `episode.json`.

### 6.2 Edits in `platodoom/channels.py`
1. `resolve_effective_clip_dialogue_mode` (`L2707`): Add Tier 0 check: active `dialogue_track.mode == "voice_studio_locked"` unconditionally returns `"dialogue_allowed"`.
2. `format_ref2va_prompt` (`L3316`):
   - Add optional `dialogue_track: Optional[Mapping[str, Any]] = None` (or `dialogue_locked: bool = False`).
   - When dialogue-locked: force `voices_list = []` (`has_voices = False`), suppress `r34l1sm` trigger token (since Colab unconditionally bypasses `r34l1sm` Realism LoRA on dialogue-locked clips per P-06 / §6.2 #2, avoiding stray `r34l1sm` speech artifacts), and strip/avoid any negative subtitle wording.
3. `validate_ref2va_prompt` (`L4131`):
   - Add optional `dialogue_track: Optional[Mapping[str, Any]] = None`.
   - When `dialogue_track.mode == "voice_studio_locked"`:
     - Enforce `voice_count == 0` (zero `<Audio N>` tokens; `summary:` never contains `+ audio reference`).
     - Reject negative subtitle phrasing (`no subtitles`, `without subtitles`, `no captions`, `without captions` — ComfyUI `#18311` guard, `INVALID_DIALOGUE_CLEAN_FRAME_PHRASING` / `INVALID_REF2VA_SCHEMA`).
     - Run verbatim chronological `<d>[Language] ...</d>` integrity check across `detailed_description` matching every line in `dialogue_track["lines"]` (accounting for `_normalize_valid_dialogue_block`'s trailing-`.` rule at `L3471`!).
4. `validate_episode_manifest` (`L6638`):
   - Validate & normalize `raw_clip.get("dialogue_track")` via `validate_dialogue_track_schema(...)`.
   - Enforce mutual exclusion (EC-09): when `dialogue_track.mode == "voice_studio_locked"`, emit `norm_voice_refs = []` (or fail fast if caller explicitly attempts to pass incompatible `<Audio N>` prompts; note exact handling in §6.5 below).
   - Pass `dialogue_track` into `resolve_effective_clip_dialogue_mode` and `validate_ref2va_prompt`.
   - Persist `clip_out["dialogue_track"] = norm_dialogue_track` whenever present (`mode == "voice_studio_locked"` or explicit `mode == "none"`), while omitting the key when absent in input for 100% backward compatibility.
5. `ChannelGCSStore.validate_episode_assets_on_gcs` (`L10941`):
   - For each clip with `dialogue_track.mode == "voice_studio_locked"`, enqueue `assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, and every `line["audio_gcs_path"]` into `refs_to_verify` so missing/0-byte dialogue WAVs fail fast before launch.
6. `ChannelGCSStore.publish_episode_manifest` (`L11044`):
   - Before final validation & `put_json`, if any clip has `dialogue_track.mode == "voice_studio_locked"` and needs assembly/verification (missing assembled paths, missing/mismatched `dialogue_track_hash`, or absent GCS artifacts), run `ensure_episode_dialogue_tracks_assembled(gcs, working_manifest, gcs_output_prefix=clean_output_prefix)` so publish always fails fast locally on overflow/missing assets and writes fully assembled GCS coordinates into `episode.json`.

### 6.3 Edits in `platodoom/episode_compiler.py`
1. `_build_dialogue_instructions` (`L1564`): Add `dialogue_track: Optional[Mapping[str, Any]] = None` and Branch 0 emitting §5 #1–#3 instructions (zero `<Audio N>`, chronological `[t=start..end]` speaker/narrator/overlap `(Sx,Sy)` lines, opening silence `>= 0.50s` closed-mouth cue, `>= 0.40s` gap / tail lip-closure cues, ComfyUI `#18311` positive clean-frame wording, verbatim `<d>[Language] ...</d>` lock).
2. `_build_clip_ref2va_prompt` (`L2667`): Add `dialogue_track: Optional[Mapping[str, Any]] = None`, enforce EC-09 (`norm_voices = []`), pass `dialogue_track` to `format_ref2va_prompt` and `validate_ref2va_prompt`, and run §5 #4 post-compile verbatim integrity verification (plus deterministic clean-frame/verbatim guard).
3. `compile_single_custom_clip` (`L4747`): Add `dialogue_track: Optional[Mapping[str, Any]] = None` (pre-LLM fail-fast validation against `bound_refs` + `c_frames`/`c_continuation`, EC-09 `bound_voices = []`, verbatim `<d>` composition, LLM instruction sync, persist `clip_dict["dialogue_track"]`).
4. `reroll_single_clip` (`L3927`) & `_build_reroll_compiler_prompt` (`L1932`): Support `request.get("dialogue_track")` override or inheritance from `existing_clip.get("dialogue_track")`, tolerate edited `dialogue_track` during pre-reroll validation of outgoing prompt, enforce EC-09, persist updated `dialogue_track` & `dialogue_track_hash` (EC-12).
5. `compile_episode_prompts` (`L3647`), `_build_episode_compiler_prompt` (`L1737`), `compile_verbatim_episode` (`L3311`), `_validate_and_hydrate_compiled_clips` (`L2922`): Thread per-clip `dialogue_track` cleanly end-to-end and persist onto `clip_entry["dialogue_track"]`.
6. `reindex_custom_clips` (`L4552`): When `clip_index` changes or Clip #1 unchains (`chain_from_previous: True -> False`), update/invalidate stale clip-index-bound assembled GCS paths (`assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, `dialogue_track_hash`) cleanly so downstream publish re-assembles to the new `clip_<new_tok>_*` paths without stale collisions.

### 6.4 Hermetic Bundle Packaging Lockstep (`182 -> 183` Entries)
Adding `platodoom/dialogue_assembler.py` requires lockstep registration across:
- `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, insert `"platodoom/dialogue_assembler.py"` in alphabetical position between `platodoom/config.py` and `platodoom/discovery.py`)
- `bin/platodoom.mjs` (`const RUNTIME_BUNDLE_MANIFEST = [...]`, identical position & order — verified by 12+ test files!)
- Note: `package.json` already uses `"platodoom/"` glob (zero edit needed).
- **8 Existing Tests Hardcoding `len(RUNTIME_BUNDLE_MANIFEST) == 182`** (must be bumped `182 -> 183` to keep full regression suite green):
  1. `tests/test_fs015_local_control_plane.py:130`
  2. `tests/test_fs026_part1_afk_foundation.py:1432`
  3. `tests/test_fs026_part2_afk_factory_e2e.py:704`
  4. `tests/test_fs032_part1_manual_colab_launch.py:440`
  5. `tests/test_fs032_part2_engine_native_sizing.py:310`
  6. `tests/test_fs037_part1_image_studio_engine.py:1562`
  7. `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1595`
  8. `tests/test_fs041_part2_colab_voice_notebook.py:2117`

### 6.5 Upstream Callers & Subtle Traps to Account For
- **Upstream Callers (Zero Breaking Changes — All Optional Kwargs / Backward-Compatible):**
  - `platodoom/films.py` (`L25319`, `L25687`, `L25796`, `L25815`) — Part 3 will wire `dialogue_track` into these routes and add `POST /api/channels/<cid>/dialogue/assemble` delegating directly to `platodoom.dialogue_assembler.assemble_clip_dialogue_track`.
  - `platodoom/batch_queue.py` (`L1021`, `L1402`) — calls `store.publish_episode_manifest`; automatically inherits `dialogue_track` validation + auto-assembly + GCS asset checks.
  - `platodoom/films_colab.py` (`L1348`, `L1373`) — calls `store.publish_episode_manifest` and `store.validate_episode_assets_on_gcs`; note `_align_manifest_for_target_profile` (`L1220`) currently injects `r34l1sm` into `summary:` if `use_realism=True` — Part 4 handles Colab Realism LoRA bypass independently.
  - `platodoom/gemini_compiler.py` (`L807`, `L917`, `L928`) — never supplies `dialogue_track`; remains 100% unaffected.
- **Subtle Traps Flagged for Architecture Planner:**
  1. **Punctuation Normalization vs. Verbatim Gate (`platodoom/channels.py:3471`):** `format_ref2va_prompt._normalize_valid_dialogue_block` appends `.` to any `<d>[Language] body</d>` lacking terminal `.!?…`. The §5 #4 post-compile verbatim checker MUST compare canonicalized spoken text (e.g. matching exact `spoken_text` or `spoken_text + "."` when input omitted terminal punctuation) so valid lines like `"Watch out"` don't false-fail.
  2. **EC-09 Mutual Exclusion Precedence:** Both compilers (`compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`, `compile_verbatim_episode`) AND `validate_episode_manifest` must guarantee `voice_references == []` on any `voice_studio_locked` clip (zero `<Audio N>`, zero `+ audio reference`). Verify whether passing non-empty `voice_references` alongside a locked `dialogue_track` into `validate_episode_manifest` should strip to `[]` (per §4.3 #1 *"MUST emit `voice_references: []`"* / EC-09 *"omitted/blocked"*) while ALWAYS rejecting any `<Audio N>` in the prompt via `INVALID_AUDIO_SLOT`.
  3. **Character Reference Matching (`refs/people/<file>`):** Match `line["character_ref"]` against attached visual references using canonical `object_path` (plus normalized `id` / `gcs_uri` fallback via `_extract_canonical_ref_coords`), requiring `kind == "person"` AND `frame_role == "reference"` (`subject_slot is not None`), so removing a character OR converting it into a pinned keyframe triggers `DIALOGUE_SPEAKER_NOT_IN_CLIP` (EC-08).
  4. **Overlapping Lines & Speaker Tagging (EC-07):** Sort lines stably by `(start_offset_sec, original_index)`, assign `"S1"`, `"S2"` by first chronological appearance per speaker identity, detect overlap intervals (`line[k].start_offset_sec < max_prev_end`), and annotate overlapping turns with compound `(Sx,Sy)` instructions while verifying all lines' `<d>` blocks appear in chronological order.
  5. **Test Harness Reuse:** `tests/test_fs041_part1_voice_studio_contracts_and_store.py` already provides `_LoopbackGCSState` (full linearizable loopback GCS server supporting `HEAD`, `GET`, `PUT`, `custom_metadata`, `generation`) and `_make_wav_bytes` (pure-stdlib PCM WAV generator) — ideal for testing real local `ffmpeg` execution + real `FilmsGCSStore` roundtrips in `tests/test_fs043_part2_dialogue_assembler_and_compiler.py` with zero mocks of FFmpeg!
