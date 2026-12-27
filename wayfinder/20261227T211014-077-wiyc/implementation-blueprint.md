# Implementation Blueprint (Auto-Bridged Stage 2 for FS-043 Part 2 Run `20261227T211014-077-wiyc`)

## FS-043 PART 2 OF 4 Governance, Multi-Character Dialogue Timeline & Compiler Sync Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Ground every sample-count and loudness claim in real `ffmpeg`/`ffprobe` execution — zero mocked FFmpeg binaries.
- **STRICT PART 2 SCOPE ONLY (`platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py` & Part 2 pytest suites):**
  - **IN SCOPE:**
    1. **Per-Clip `dialogue_track` Schema, Validation & Exact `T_aud` Grid (`platodoom/channels.py` — §4.1, §4.2, EC-05, EC-08, EC-09):**
       - Define exact `T_aud` resolver for standalone `{124: 207, 243: 405, 362: 603}` and FS-042 chained `{102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` segments (`clip_duration_sec = T_aud / 40.0`, `N_guide_32k = T_aud * 800`, `N_master_48k = T_aud * 1200`).
       - Validate optional `dialogue_track` (`mode='voice_studio_locked'`, `audio_policy='studio_dialogue_only'`, `1..16` chronologically sorted turns, `speaker_type` in `{'character', 'off_screen_narrator'}`, `character_ref` verified against clip's attached visual references -> fail fast `DIALOGUE_SPEAKER_NOT_IN_CLIP`, deterministic `subject_slot` & `speaker_tag` `S1..SK`, `start_offset_sec >= 0`, `gain_db in [-6.0, +6.0]`, max spoken end `<= clip_duration_sec - 0.15` -> fail fast `DIALOGUE_EXCEEDS_CLIP_WINDOW` with smallest fitting standalone or `51m` chained frame tier recommendation, and deterministic SHA-256 `dialogue_track_hash`).
       - Enforce mutual exclusion (EC-09): whenever `dialogue_track.mode == 'voice_studio_locked'`, suppress/reject legacy `<Audio 1..3>` `voice_references` on that clip so MiniMax-H3 never receives contradictory standalone `ref_audios`, while keeping clips without `dialogue_track` 100% backward-compatible.
       - Update `validate_episode_manifest`, `resolve_effective_clip_dialogue_mode` (dialogue-locked clip -> `'dialogue_allowed'`), and `validate_episode_assets_on_gcs` to preserve & verify `dialogue_track` and its assembled GCS WAVs.
    2. **Deterministic Local FFmpeg Multi-Line Clip Audio Assembler (`platodoom/dialogue_assembler.py` — §4.3, §8.1, EC-05, EC-06, EC-07, EC-12):**
       - Download source turn WAVs from `{GCS Single Source of Truth}` (verifying duration within `<= 50 ms` tolerance -> fail fast `DIALOGUE_AUDIO_MISSING` / duration mismatch).
       - Resample heterogeneous inputs (e.g., `24 kHz` Qwen3 + `48 kHz` VoxCPM2 in the same clip) cleanly to `48,000 Hz` stereo float, apply per-line `gain_db` and `10 ms` edge fades, place at exact millisecond `start_offset_sec` onto silence canvas (supporting deliberate simultaneous overlap cleanly without unwanted attenuation), normalize spoken loudness to `-17.0 LUFS` ± 1.0 LU with true-peak limiting `<= -1.5 dBFS`, and emit bit-exact `clip_<tok>_master_48k.wav` (`48000 Hz`, 2 ch, exact `T_aud * 1200` samples) and `clip_<tok>_guide_32k.wav` (`32000 Hz`, 2 ch, exact `T_aud * 800` samples, `% 800 == 0`).
       - Upload both artifacts to `channels/<channel_id>/episodes/<episode_id>/dialogue/` in GCS, skipping redundant re-assembly/re-upload when existing GCS artifacts match `dialogue_track_hash` and verified exact sample counts.
    3. **Episode Compiler Prompt Synchronization & Verbatim Gate (`platodoom/episode_compiler.py` — §5, EC-07, EC-09):**
       - When compiling/rerolling a clip with `dialogue_track.mode == 'voice_studio_locked'`: force `dialogue_mode='dialogue_allowed'`, enforce `[reference generation]` header (ZERO `+ audio reference` and ZERO `<Audio N>` tokens across all 6 sections).
       - Inject every line's exact chronological timestamp `[t=start..end]`, speaker attribution (`<Subject N> (Sx)` / `off-screen narrator (Sx)` / compound `(S1,S2)` overlaps), verbatim `<d>[Language] {spoken_text}</d>`, opening-silence/gap/tail lip-closure cues, and positive clean-frame wording (prohibiting negative `'no subtitles'` / `'without subtitles'` phrases per ComfyUI `#18311`).
       - Enforce a deterministic post-compile verbatim integrity gate confirming every `dialogue_track` line's exact `spoken_text` survives inside `<d>[Language] ...</d>` in order and zero `<Audio N>` tokens leaked.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/voice_studio.py`, `platodoom/films.py`, ANY `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..042*.mts`, `.sandcastle/scan-plan-implement-fs043-part{1,3,4}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and pytest/ffmpeg suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` using REAL local `ffmpeg` & `ffprobe` to verify: (1) all 8 standalone & FS-042 chained `T_aud` tiers produce exact `T_aud * 800` (`% 800 == 0`) 32 kHz guides and exact `T_aud * 1200` 48 kHz masters in `<= 500 ms` local compute; (2) heterogeneous `24 kHz` + `48 kHz` 2-character turns AND overlapping simultaneous turns mix cleanly with true peak `<= -1.5 dBFS` and `-17 LUFS` ± 1.0 LU; (3) `DIALOGUE_EXCEEDS_CLIP_WINDOW` (with exact recommended tier), `DIALOGUE_SPEAKER_NOT_IN_CLIP`, mutual exclusion against `<Audio 1..3>`, and `dialogue_track_hash` determinism/cache-hit skipping; (4) compiler output emits `[reference generation]`, zero `<Audio N>`, zero `'no subtitles'`, verbatim chronological `<d>` lines with `(S1,S2)` overlaps & lip-closure cues; AND keep `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs031_per_clip_dialogue_controls.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_043.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T211014-077-wiyc/refined-specification.md`, `wayfinder/20261227T211014-077-wiyc/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T211014-077-wiyc/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Specification & Execution DAG — FS-043 Part 2 of 4

**Run ID:** `20261227T211014-077-wiyc`  
**Planner Role:** `architecture-planner` (Sole Stage 2 Unified Planner)  
**Target Stage 3 Owner:** `architecture-implementer` (Single-Owner Worktree — Zero Parallel Merge Collisions)  
**Specification Scope:** `functional_specification_043.md` — **PART 2 OF 4 ONLY** (§4.1–§4.3, §5, §8.1 [Local Clip Dialogue Assembly Budget], EC-05, EC-06, EC-07, EC-08, EC-09, EC-12, §9 #2)  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`

---

## 1. Scope Governance, Strict Partition Boundaries & Empirical Grounding

### 1.1 Exact Files Owned by Stage 3 (`architecture-implementer`)

| File | Action | Architectural Role |
|---|---|---|
| `platodoom/channels.py` | **EDIT** | Authoritative §4.1 `T_aud` timeline constants/resolver, §4.2 `dialogue_track` schema validator & speaker/hash helpers, Tier 0 `resolve_effective_clip_dialogue_mode`, dialogue-locked `format_ref2va_prompt` & `validate_ref2va_prompt` (ComfyUI `#18311` + verbatim `<d>` + `r34l1sm` suppression), `validate_episode_manifest` EC-05/EC-08/EC-09 integration, `ChannelGCSStore.validate_episode_assets_on_gcs` & `publish_episode_manifest` auto-assembly hook. |
| `platodoom/dialogue_assembler.py` | **CREATE** | Deterministic local 2-pass FFmpeg multi-line dialogue mixer, resampler, EBU R128 loudness normalizer, zero-drift true-peak limiter, pure-Python RIFF exact-sample verifier, GCS hash-verified cache (`head_object` custom metadata), and episode-level auto-assembly coordinator. Re-exports §4.1/§4.2 schema symbols from `platodoom.channels`. |
| `platodoom/episode_compiler.py` | **EDIT** | `_build_dialogue_instructions` Branch 0 (`voice_studio_locked`), deterministic Verbatim prose composer, `_build_clip_ref2va_prompt` EC-09 + `#18311` + verbatim integrity gate, end-to-end `dialogue_track` threading across `compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`, `_validate_and_hydrate_compiled_clips`, and `reindex_custom_clips`. |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | **EDIT** | Lockstep registration of `"platodoom/dialogue_assembler.py"` (`182 -> 183` entries, alphabetical between `platodoom/config.py` and `platodoom/discovery.py`) so hermetic runtime bundles include the new module without `ModuleNotFoundError`. |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | **CREATE** | Comprehensive real-FFmpeg / real-ffprobe / real-`FilmsGCSStore` (loopback HTTP GCS) verification suite covering all 8 `T_aud` tiers, mixed `24 kHz`+`48 kHz`, overlapping speakers, true-peak & LUFS compliance, GCS cache hits/invalidations, all error codes, and full compiler sync. |
| 8 existing bundle-parity tests | **EDIT** | Update exact manifest-length assertion `182 -> 183` in: `tests/test_fs015_local_control_plane.py:130`, `tests/test_fs026_part1_afk_foundation.py:1432`, `tests/test_fs026_part2_afk_factory_e2e.py:704`, `tests/test_fs032_part1_manual_colab_launch.py:440`, `tests/test_fs032_part2_engine_native_sizing.py:310`, `tests/test_fs037_part1_image_studio_engine.py:1562`, `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1595`, `tests/test_fs041_part2_colab_voice_notebook.py:2117`. |

### 1.2 Strictly Out of Scope — DO NOT EDIT
- `platodoom/voice_studio.py` (Part 1 merged baseline — read-only)
- `platodoom/gcs_storage.py` (read-only)
- `platodoom/films.py` (Part 3 HTTP/UI — deferred)
- ALL `notebooks/*.ipynb` (Part 4 Colab execution — deferred)
- `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/films_colab.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*`.

### 1.3 Empirical First-Principles Findings (Measured Against Local Homebrew `ffmpeg 9.0.1`)
Before freezing this architecture, throwaway empirical probes were executed against local `/opt/homebrew/bin/ffmpeg` (`9.0.1`) on macOS Apple Silicon to eliminate guesswork and uncover real runtime traps:

| Finding | Empirical Measurement | Binding Architectural Decision |
|---|---|---|
| **TRAP-01: `libsoxr` absent despite `-h filter=aresample` listing `soxr`** | `ffmpeg -version` does **not** include `--enable-libsoxr`; running `aresample=48000:resampler=soxr:precision=28` exits with code **234 (`Invalid argument`)**. | NEVER pass `resampler=soxr`. Use built-in high-quality `swr` resampler (`aresample=48000` / `aresample=32000`), verified `rc=0` across `24 kHz` mono + `48 kHz` stereo mixes. |
| **TRAP-02: Inter-sample true-peak overshoot at `-1.5 dBFS` sample ceiling** | When `alimiter` actively clamps a high-crest transient at `limit=0.841395` (`-1.5 dBFS`), 4× oversampled EBU R128 true peak hits **`-1.3 dBFS`** on `48 kHz` and **`-1.2 dBFS`** on `32 kHz` (breaching `<= -1.5 dBFS`!). | Set `alimiter` linear ceiling to **`0.812831` (`-1.8 dBFS`)** with `level=false:latency=true:attack=5:release=50` on the `48 kHz` master stream AND after `aresample=32000` on the `32 kHz` guide branch. Empirically verified: **`TP = -1.6 dBFS` (`48 kHz`)** and **`TP = -1.5 dBFS` (`32 kHz`)** under heavy clamping; 100% unity-gain transparent whenever peaks lie below `-1.8 dBFS`. |
| **TRAP-03: Sample-exact placement vs. millisecond rounding** | `adelay={delay_samples}S\|{delay_samples}S` (`delay_samples = int(round(start_offset_sec * 48000))`) placed an impulse at **sample `12024` exact** (`0.2505s`), and `adelay=0S\|0S` succeeded with `rc=0`. | Use sample-exact `adelay={delay_samples}S\|{delay_samples}S` (`20.8 µs` precision, zero drift at `start_offset_sec == 0.0`). |
| **TRAP-04: Silent input / EBU R128 absolute gate** | Digital silence emits `I: -70.0 LUFS`, `Peak: -inf dBFS` from `ebur128=peak=true`. Unclamped `-17.0 - (-70.0) = +53 dB` would explode noise floors. | Guard linear gain: if `measured_i is None`, non-finite, or `<= -60.0 LUFS`, apply `0.0 dB`; otherwise clamp `gain_db = max(-36.0, min(24.0, -17.0 - measured_i))`. |
| **BENCH-01: Local 2-pass compute budget (`<= 500 ms`)** | 2-line mixed `24 kHz`+`48 kHz` overlapping 15s (`T_aud=603`) clip: **185.6 ms** (`135.6 ms` Pass 1 + `49.7 ms` Pass 2). Worst-case **16-line** mixed 15s clip: **276.2 ms** (`-17.0 LUFS` exact, bit-exact `723,600` & `482,400` samples). | Simultaneous `asplit` in Pass 1 (mix + `ebur128`) and Pass 2 (gain + limit + 48k master + 32k guide + post-`ebur128` verification) meets the `<= 500 ms` budget with ~2× headroom in strictly **2 FFmpeg subprocesses total** (no 3rd verification subprocess required). |

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 End-to-End Dataflow Diagram (FS-043 Part 2)

```mermaid
flowchart TD
    subgraph Inputs["Upstream Inputs (Part 1 Voice Studio & Part 3 Studio UI / Callers)"]
        Takes["GCS Voice Studio Takes\nvoice_studio/jobs/.../take_NN.wav\n(24 kHz Qwen3 or 48 kHz VoxCPM2)"]
        ClipDraft["Clip Draft + visual_references\n+ optional dialogue_track"]
    end

    subgraph SchemaLayer["platodoom/channels.py (Pure Stdlib Schema & Prompt Engine)"]
        Grid["resolve_dialogue_timeline_spec()\n8 exact T_aud tiers (standalone & 51m chained)"]
        TrackVal["validate_dialogue_track()\nEC-05 fit gate | EC-08 speaker slot\nchronological sort | S1..SK | SHA-256 hash"]
        EffDM["resolve_effective_clip_dialogue_mode()\nTier 0: voice_studio_locked -> dialogue_allowed"]
        Ref2VA["format_ref2va_prompt() & validate_ref2va_prompt()\nEC-09 voice_refs=[] | #18311 clean-frame\nr34l1sm bypass | verbatim <d> gate"]
        ManVal["validate_episode_manifest()\nPreserves dialogue_track | 100% backward compat"]
    end

    subgraph CompilerLayer["platodoom/episode_compiler.py (Prompt Synchronization)"]
        Instr["_build_dialogue_instructions() Branch 0\n[t=start..end], <Subject N> (Sx), (S1,S2)\nopening silence & >=0.40s/tail lip closure"]
        CompEntry["compile_single_custom_clip()\ncompile_episode_prompts()\ncompile_verbatim_episode()\nreroll_single_clip() / reindex_custom_clips()"]
        ClipBuild["_build_clip_ref2va_prompt()\nEC-09 strip | #18311 guard | Verbatim gate"]
    end

    subgraph AssemblerLayer["platodoom/dialogue_assembler.py (Local FFmpeg DSP & GCS Cache)"]
        HeadProbe["GCS head_object() per line\nVerify existence + capture audio_generation"]
        CacheCheck{"GCS Cache Hit?\n(master+guide exist, hash &\nsample counts match)"}
        DownloadProbe["Download to 0o700 tmpdir\nExact RIFF/ffprobe duration check (<=50ms)\nAuthoritative EC-05 hard fit gate"]
        FFmpegP1["FFmpeg Pass 1 (asplit)\n48k stereo float + gain + 10ms fades\nadelay(sample-exact) + amix(normalize=0)\n-> pre_mix_48k.wav + ebur128 pre_I"]
        FFmpegP2["FFmpeg Pass 2 (asplit=3)\nLinear gain (-17 LUFS) + alimiter(-1.8dB)\n-> master_48k.wav (T_aud*1200)\n-> guide_32k.wav (T_aud*800, %800==0)\n-> post ebur128 (LUFS & TP)"]
        RiffCheck["Pure-Python RIFF Verifier\nExact SR, 2ch, 16-bit, exact sample counts"]
        Upload["GCS put_file_streaming() x2\ncustom_metadata: hash, T_aud, samples, SR, ch"]
    end

    subgraph StoreLayer["ChannelGCSStore (platodoom/channels.py)"]
        Publish["publish_episode_manifest()\n1. validate_episode_manifest\n2. ensure_episode_dialogue_tracks_assembled\n3. require_assembled re-check\n4. validate_episode_assets_on_gcs\n5. put_json episode.json"]
    end

    ClipDraft --> CompEntry
    CompEntry --> TrackVal
    TrackVal --> Grid
    CompEntry --> Instr
    Instr --> ClipBuild
    ClipBuild --> Ref2VA
    CompEntry --> ManVal

    ManVal --> Publish
    Publish --> HeadProbe
    Takes --> HeadProbe
    HeadProbe --> CacheCheck
    CacheCheck -- "YES (0 FFmpeg / 0 upload)" --> Publish
    CacheCheck -- "NO (miss / stale hash)" --> DownloadProbe
    DownloadProbe --> FFmpegP1 --> FFmpegP2 --> RiffCheck --> Upload --> Publish
    EffDM --> ManVal
```

### 2.2 Core Architectural Invariants & Conflict Resolutions

1. **Exact §4.1 Timeline Grid & `max_spoken_end_sec` Formula:**
   - Constants: `CLIP_FPS = 24`, `AUDIO_LATENT_HZ = 40`, `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`, `DIALOGUE_MASTER_SAMPLE_RATE = 48000`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`, `DIALOGUE_TAIL_SAFETY_MARGIN_SEC = 0.15`.
   - Exact lookup maps:
     - Standalone (`chain_from_previous == False`): `{124: 207, 243: 405, 362: 603}` -> `guide_frame_idx = 0`.
     - FS-042 Chained (`chain_from_previous == True`, `51m` extension): `{102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` -> `guide_frame_idx = 39`.
   - Legacy montage frames `(56, 73, 90, 107)` are **not** in either table and MUST fail fast (`INVALID_DIALOGUE_TIMELINE_FRAME_COUNT`, HTTP 400) whenever `dialogue_track.mode == "voice_studio_locked"`.
   - Exact upper bound:
     `max_spoken_end_sec = round(min(target_frame_count / 24.0, T_aud / 40.0) - 0.15, 4)`
     This matches all 8 rows of FS-043 §4.1 verbatim (`5.0167`, `9.9750`, `14.9250`, `4.1000`, `6.2250`, `8.3500`, `10.4750`, `12.6000`). Fit check: `max_end_sec <= max_spoken_end_sec + 1e-6`.
2. **Strict Mutual Exclusion with Legacy `<Audio 1..3>` (EC-09):**
   - Whenever `dialogue_track.mode == "voice_studio_locked"`:
     - All compilers (`compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`), `format_ref2va_prompt`, AND `validate_episode_manifest` force `voice_references = []` (`has_voices = False`) on that clip so MiniMax-H3 never receives contradictory standalone `ref_audios`.
     - `validate_clip_reference_caps` validates `raw_refs` against `()` (not suppressed legacy voices).
     - Because `voice_count == 0`, `validate_ref2va_prompt` immediately **fails fast** (`INVALID_AUDIO_SLOT` / `INVALID_REF2VA_SCHEMA`) if ANY `<Audio N>` token or `+ audio reference` tag exists anywhere across the 6 prompt sections.
     - Clips without `dialogue_track` (or with `mode == "none"` and `lines == []`) retain 100% unchanged legacy `<Audio 1..3>` and `dialogue_mode` behavior.
3. **Realism LoRA (`r34l1sm`) Suppression on Dialogue-Locked Clips (P-06):**
   - Because Colab unconditionally bypasses `r34l1sm` on dialogue-locked clips (§6.2 #2) to eliminate hallucinated speech, `format_ref2va_prompt(..., dialogue_track=...)` sets `use_realism = False` whenever `is_dialogue_track_locked(dialogue_track)`, stripping `r34l1sm` from `summary:` and all sections even when the episode-level `render_profile` has `use_realism_lora=True` (allowing mixed episodes where non-dialogue clips keep `r34l1sm` while dialogue-locked clips omit it cleanly).
   - `validate_ref2va_prompt(..., dialogue_track=...)` rejects `r34l1sm` on dialogue-locked prompts with `FORBIDDEN_PROFILE_COMBO` (`400`).
4. **Punctuation Canonicalization vs. Verbatim Integrity Gate (§5 #4):**
   - `format_ref2va_prompt._normalize_valid_dialogue_block` (`platodoom/channels.py:3453`) collapses whitespace, removes `_DIALOGUE_DECORATIVE_RE`, and appends `.` when a `<d>` body omits terminal `.!?…。？！`.
   - `canonicalize_dialogue_spoken_text(text)` applies the exact same deterministic normalization so lines like `"Watch out"` match `<d>[English] Watch out.</d>` cleanly without false failure, while preserving `!` vs `?` vs `.` and strictly failing fast (`DIALOGUE_VERBATIM_MISMATCH`, `400`) on any dropped line, reordered line, altered language, extra `<d>` block, or paraphrased word.
   - **Verbatim vs. LLM Failure Semantics:**
     - **Verbatim mode (`verbatim=True` / `level2_enabled=False`):** If caller's raw description has zero `<d>` tags, deterministically append the §5 #2 chronological dialogue prose (`build_locked_dialogue_prose_lines`) before `format_ref2va_prompt`. If caller explicitly included `<d>` tags that mismatch `dialogue_track`, fail fast (`DIALOGUE_VERBATIM_MISMATCH`).
     - **LLM mode (`verbatim=False`):** Never mask paraphrasing or dropped lines — always run `validate_dialogue_locked_prompt_integrity` and fail fast (`DIALOGUE_VERBATIM_MISMATCH`).
5. **ComfyUI `#18311` Positive Clean-Frame Guard:**
   - Regex `_NEGATIVE_SUBTITLE_PHRASE_RE` matches `(no|without|zero|avoid(ing)?|free of) [any] [on-screen|burned-in|embedded|hard-coded] (subtitle(s)?|caption(s)?)` case-insensitively.
   - **Critical Exclusion:** Always strip `<d>...</d>` spans BEFORE scanning so authentic spoken character lines mentioning subtitles (e.g. `<d>[English] Watch it with no subtitles.</d>`) are NEVER rejected or mutated!
   - `_build_clip_ref2va_prompt` sanitizes LLM-leaked negative subtitle phrasing outside `<d>...</d>` to `"clean unobstructed frame"` before formatting, while `validate_ref2va_prompt` strictly fails fast (`FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING`, `400`) on any prompt containing such phrasing outside `<d>...</d>`.
6. **Pure-Stdlib Cold-Boot & Acyclic Import Invariant:**
   - All pure timeline, schema, speaker-resolution, hash, and prompt-integrity functions live in `platodoom/channels.py` (stdlib only, adding `import hashlib`).
   - `platodoom/dialogue_assembler.py` imports from `platodoom.channels`, `platodoom.films`, and `platodoom.gcs_storage`, and re-exports the schema helpers so callers can import cleanly from either module.
   - `platodoom/channels.py` ONLY lazy-imports `platodoom.dialogue_assembler` inside `ChannelGCSStore.publish_episode_manifest` when at least one clip is dialogue-locked — zero circular imports and zero cold-boot overhead.

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Module A: `platodoom/channels.py` (Extensions to Existing Module)

#### New Public Constants
```python
DIALOGUE_TRACK_SCHEMA_VERSION: str = "1.0"
VALID_DIALOGUE_TRACK_MODES: Tuple[str, ...] = ("none", "voice_studio_locked")
VALID_DIALOGUE_AUDIO_POLICIES: Tuple[str, ...] = ("studio_dialogue_only",)
VALID_DIALOGUE_SPEAKER_TYPES: Tuple[str, ...] = ("character", "off_screen_narrator")
AUDIO_LATENT_HZ: int = 40
DIALOGUE_GUIDE_SAMPLE_RATE: int = 32000
DIALOGUE_MASTER_SAMPLE_RATE: int = 48000
DIALOGUE_GUIDE_SAMPLES_PER_TOKEN: int = 800
DIALOGUE_MASTER_SAMPLES_PER_TOKEN: int = 1200
DIALOGUE_TAIL_SAFETY_MARGIN_SEC: float = 0.15
DIALOGUE_MAX_LINES_PER_CLIP: int = 16
DIALOGUE_MIN_GAIN_DB: float = -6.0
DIALOGUE_MAX_GAIN_DB: float = 6.0
DIALOGUE_DURATION_PROBE_TOLERANCE_SEC: float = 0.050
DIALOGUE_DEFAULT_LINE1_OFFSET_SEC: float = 0.25
DIALOGUE_DEFAULT_TURN_GAP_SEC: float = 0.30
DIALOGUE_OPENING_SILENCE_CUE_THRESHOLD_SEC: float = 0.50
DIALOGUE_GAP_LIP_CLOSURE_THRESHOLD_SEC: float = 0.40

STANDALONE_AUDIO_TOKENS_BY_FRAMES: Dict[int, int] = {
    124: 207,
    243: 405,
    362: 603,
}
CHAINED_AUDIO_TOKENS_BY_FRAMES: Dict[int, int] = {
    102: 170,
    153: 255,
    204: 340,
    255: 425,
    306: 510,
}
```

#### New & Extended Functions in `platodoom/channels.py`

| Function & Exact Signature | Exact Responsibility & Behavior | Input / Output Data Structures & Errors |
|---|---|---|
| `is_dialogue_track_locked(dialogue_track: Optional[Mapping[str, Any]]) -> bool` | Returns `True` iff `isinstance(dialogue_track, Mapping)` and `str(dialogue_track.get("mode") or "").strip().lower() == "voice_studio_locked"`. | Pure bool helper used consistently across `channels.py`, `episode_compiler.py`, `dialogue_assembler.py`. |
| `resolve_dialogue_timeline_spec(target_frame_count: int, *, chain_from_previous: bool = False) -> Dict[str, Any]` | Maps exact standalone (`124/243/362`) or FS-042 chained (`102/153/204/255/306`) frame count to exact §4.1 audio token grid. | **Out:** `{target_frame_count, chain_from_previous, target_audio_tokens, video_duration_sec, clip_duration_sec, guide_sample_rate: 32000, master_sample_rate: 48000, guide_sample_count, master_sample_count, max_spoken_end_sec, tail_safety_margin_sec: 0.15, guide_frame_idx: (39 if chained else 0), window_frames: (39+F if chained else F), chain_multiplier: (F//51 if chained else None)}`. **Err:** `FilmsValidationError("INVALID_DIALOGUE_TIMELINE_FRAME_COUNT", 400)` on `bool`, non-int, or unsupported frame count (including legacy `56/73/90/107`). |
| `recommend_fitting_frame_tier(required_end_sec: float, *, chain_from_previous: bool = False) -> Optional[Dict[str, Any]]` | Finds smallest valid standalone (`124 -> 243 -> 362`) or `51m` chained (`102 -> 153 -> 204 -> 255 -> 306`) tier satisfying `max_spoken_end_sec + 1e-6 >= required_end_sec`. | **Out:** Matching timeline spec dict plus `preset_label` (e.g. `"10s (243f)"` or `"Chained m=4 (+204f, window 243f)"`) and `recommended_frame_count`, or `None` if `required_end_sec` exceeds the max tier (`14.9250s` standalone / `12.6000s` chained). |
| `canonicalize_dialogue_spoken_text(text: str) -> str` | Applies exact `_normalize_valid_dialogue_block` normalization (strip `_DIALOGUE_DECORATIVE_RE`, collapse `\s+`, append `.` when missing terminal `.!?…。？！` before optional quotes). | **In:** raw spoken text. **Out:** canonical text string. |
| `compute_dialogue_track_hash(*, target_frame_count: int, target_audio_tokens: int, audio_policy: str, lines: Sequence[Mapping[str, Any]]) -> str` | Computes deterministic 64-char lowercase SHA-256 hex digest over §4.2 exact tuple: `[int(F), int(T_aud), str(policy), [[line_id, speaker_type, character_ref, audio_gcs_path, audio_generation, spoken_text, language, round(start_offset_sec, 6), round(gain_db, 4)], ...]]` encoded as UTF-8 canonical JSON (`separators=(",", ":")`). | **Out:** 64-char hex string. Any change to frame count, audio tokens, policy, line order, speaker, path, GCS `audio_generation`, spoken text, language, offset, or gain deterministically alters the digest (EC-12). |
| `resolve_dialogue_track_speakers(lines: Sequence[Mapping[str, Any]], visual_references: Sequence[Mapping[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]` | Resolves each `"character"` line's `character_ref` against normal (`frame_role == "reference"`, `subject_slot is not None`, `kind == "person"`) visual references via `compute_visual_slot_layout` and `_extract_canonical_ref_coords` (`refs/people/<file>`). Rejects pinned keyframes, non-person refs, and absent characters (`DIALOGUE_SPEAKER_NOT_IN_CLIP`). Sorts lines stably by `(round(start_offset_sec, 6), orig_idx)`, assigns deterministic `speaker_tag` (`"S1"`, `"S2"`, ...) by chronological first appearance keyed on `("character", canonical_character_ref)` or `("off_screen_narrator", voice_id or "")`, and computes overlap groups (`overlapping_line_indices`, `compound_speaker_tag` like `"(S1,S2)"` sorted by speaker number). | **Out:** `(ordered_lines, overlap_metadata)`. **Err:** `FilmsValidationError("DIALOGUE_SPEAKER_NOT_IN_CLIP", 400, details={"line_id", "character_ref", "available_character_refs"})`. |
| `validate_dialogue_track(raw_track: Optional[Mapping[str, Any]], *, visual_references: Sequence[Mapping[str, Any]], num_frames: int, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None, channel_id: Optional[str] = None, episode_id: Optional[str] = None, clip_index: Optional[int] = None, gcs_output_prefix: Optional[str] = None, require_assembled: bool = False, allow_unprobed_duration: bool = False) -> Optional[Dict[str, Any]]` | Single authoritative §4.2 schema normalizer & validator. Returns `None` if `raw_track is None`; returns `{"schema_version": "1.0", "mode": "none", "lines": []}` if `mode == "none"` (failing `INVALID_DIALOGUE_TRACK` if `lines` non-empty). For `mode == "voice_studio_locked"`: resolves `target_frame_count` via `effective_clip_visible_frames`, validates `schema_version == "1.0"`, `audio_policy == "studio_dialogue_only"`, `1..16` lines, unique `line_id`, strict `SUPPORTED_VOICE_LANGUAGES`, canonical `audio_gcs_path` (`voice_studio/jobs/...` or `channels/<cid>/episodes/<ep>/dialogue/...`), `gain_db in [-6.0, +6.0]`, `start_offset_sec >= 0.0` (auto-sequencing `0.25` / `prev_end + 0.30` if omitted), `duration_sec > 0.0`, EC-08 speaker resolution, chronological sort & `S1..SK`, EC-05 hard fit gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW` with exact `overflow_sec` and `recommended_tier`), SHA-256 `dialogue_track_hash`, and exact sample-count validation (`T_aud * 800` & `T_aud * 1200`) whenever assembled fields are present or `require_assembled=True`. | **Out:** Canonical normalized `dialogue_track` dict matching §4.2 schema (plus internal-safe `audio_generation` per line when known). **Errs (HTTP 400):** `INVALID_DIALOGUE_TRACK`, `INVALID_DIALOGUE_TIMELINE_FRAME_COUNT`, `DIALOGUE_TRACK_EMPTY`, `DIALOGUE_LINE_LIMIT_EXCEEDED`, `INVALID_DIALOGUE_LINE`, `INVALID_DIALOGUE_LANGUAGE`, `INVALID_DIALOGUE_TIMING`, `INVALID_DIALOGUE_GAIN`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_GUIDE_SAMPLE_MISMATCH`, `DIALOGUE_NOT_ASSEMBLED`. |
| `validate_dialogue_locked_prompt_integrity(detailed_description: str, dialogue_track: Mapping[str, Any], *, clip_index: Optional[int] = None) -> List[Dict[str, str]]` | Extracts `<d>[Language] ...</d>` blocks via `validate_dialogue_tags_syntax` and verifies 1-to-1 chronological alignment with `dialogue_track["lines"]`: exact block count, exact `normalize_voice_language(block_lang) == line["language"]`, and exact `canonicalize_dialogue_spoken_text(block_body) == canonicalize_dialogue_spoken_text(line["spoken_text"])`. | **Out:** List of verified `{line_id, language, spoken_text}` dicts. **Err:** `FilmsValidationError("DIALOGUE_VERBATIM_MISMATCH", 400, details={"clip_index", "expected_count", "found_count", "mismatch_index", "line_id", "expected_language", "found_language", "expected_text", "found_text"})`. |
| `find_negative_subtitle_phrasing(prompt_or_sections: Union[str, Mapping[str, str]]) -> Optional[Tuple[str, str]]` | Strips all `<d>...</d>` spoken dialogue spans first, then scans all sections for `_NEGATIVE_SUBTITLE_PHRASE_RE` (ComfyUI `#18311` guard). | **Out:** `(section_name, matched_phrase)` or `None`. |
| `resolve_effective_clip_dialogue_mode(clip, *, episode_dialogue_mode="non_verbal_only") -> str` *(EXTEND `L2707`)* | Add **Tier 0** check above existing Tier 1: if `isinstance(clip, Mapping)` and `is_dialogue_track_locked(clip.get("dialogue_track"))`, unconditionally return `"dialogue_allowed"`. | 100% backward-compatible for all non-locked clips. |
| `format_ref2va_prompt(..., dialogue_track: Optional[Mapping[str, Any]] = None)` *(EXTEND `L3316`)* | When `is_dialogue_track_locked(dialogue_track)`: force `voices_list = []`, `has_voices = False` (EC-09 -> `[reference generation]` never `+ audio reference`), and force `use_realism = False` (P-06 -> zero `r34l1sm`). Leave any leaked `<Audio N>` untouched when `max_audio_slot == 0` so `validate_ref2va_prompt` catches it cleanly. | New optional kwarg with default `None` (zero breaking change). |
| `validate_ref2va_prompt(..., dialogue_track: Optional[Mapping[str, Any]] = None)` *(EXTEND `L4131`)* | When `is_dialogue_track_locked(dialogue_track)`: (1) force `eff_dm = "dialogue_allowed"` and require `voice_count == 0` (rejecting any `<Audio N>` via `INVALID_AUDIO_SLOT` and requiring `[reference generation]` / expected bracket without `audio reference`, rejecting omitted bracket!); (2) reject `r34l1sm` (`FORBIDDEN_PROFILE_COMBO`); (3) call `find_negative_subtitle_phrasing(sections)` -> fail fast `FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING` (`400`); (4) call `validate_dialogue_locked_prompt_integrity(sections["detailed_description"], dialogue_track, clip_index=clip_index)` -> fail fast `DIALOGUE_VERBATIM_MISMATCH`. | New optional kwarg with default `None` (zero breaking change). |
| `validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None, require_assembled_dialogue=False)` *(EXTEND `L6638`)* | Per clip: (1) check `raw_dialogue_track = raw_clip.get("dialogue_track")` and `clip_dialogue_locked = is_dialogue_track_locked(raw_dialogue_track)`; (2) call `validate_clip_reference_caps(raw_refs, () if clip_dialogue_locked else (raw_voice_refs or ()))`; (3) normalize `norm_refs`, then force `norm_voice_refs = []` when `clip_dialogue_locked` (EC-09); (4) call `norm_dialogue_track = validate_dialogue_track(raw_dialogue_track, visual_references=norm_refs, num_frames=c_frames, chain_from_previous=chain_from_prev, continuation=c_continuation, channel_id=cid, episode_id=episode_id, clip_index=expected_idx, require_assembled=require_assembled_dialogue)`; (5) pass `dialogue_track=norm_dialogue_track` to `resolve_effective_clip_dialogue_mode` and `validate_ref2va_prompt`; (6) persist `clip_out["dialogue_track"] = norm_dialogue_track` iff `norm_dialogue_track is not None` (omitting key when absent in input for 100% backward compatibility). | Preserves all existing manifest invariants; supports optional `require_assembled_dialogue=False` default so drafts compile before GCS assembly while `publish_episode_manifest` enforces `True` after assembly. |
| `ChannelGCSStore.validate_episode_assets_on_gcs(self, manifest)` *(EXTEND `L10941`)* | For each clip with `is_dialogue_track_locked(clip.get("dialogue_track"))`: enqueue `(dt["assembled_master_48k_gcs_path"], ..., "dialogue_master_48k")`, `(dt["assembled_guide_32k_gcs_path"], ..., "dialogue_guide_32k")`, and every `(ln["audio_gcs_path"], ..., "dialogue_line")` into `refs_to_verify` (raising `DIALOGUE_AUDIO_MISSING` / `MISSING_ASSET` if any is absent or `0` bytes). | Verifies both source Voice Studio takes and assembled clip WAVs in `{GCS Single Source of Truth}`. |
| `ChannelGCSStore.publish_episode_manifest(self, channel_id, manifest, *, gcs_output_prefix=None)` *(EXTEND `L11044`)* | After initial `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)`: if any clip has `is_dialogue_track_locked(c.get("dialogue_track"))`, lazy-import and run `ensure_episode_dialogue_tracks_assembled(gcs, normalized, gcs_output_prefix=clean_output_prefix)`, then re-validate assembled invariants (`require_assembled_dialogue=True`) BEFORE `validate_episode_assets_on_gcs` and `put_json`. | Fails fast locally on overflow, missing speaker, missing audio, or duration mismatch before mutating `episode.json`. Zero overhead on episodes without `dialogue_track`. |

---

### 3.2 Module B: `platodoom/dialogue_assembler.py` (NEW Module)

**Imports (Strictly Acyclic, Pure Stdlib + Project Core):**
`hashlib`, `json`, `math`, `os`, `re`, `shutil`, `struct`, `subprocess`, `tempfile`, `time`, `pathlib.Path`, `typing.*`, plus `platodoom.channels` (timeline/schema constants & validators, `validate_channel_id`, `format_clip_index_token`, `effective_clip_visible_frames`, `validate_episode_manifest`), `platodoom.films` (`FilmsError`, `FilmsValidationError`), `platodoom.gcs_storage` (`FilmsGCSStore`, `GCSStorageError`, `validate_gcs_object_path`).

**Re-exported Schema Symbols:** Re-exports `STANDALONE_AUDIO_TOKENS_BY_FRAMES`, `CHAINED_AUDIO_TOKENS_BY_FRAMES`, `AUDIO_LATENT_HZ`, `DIALOGUE_GUIDE_SAMPLE_RATE`, `DIALOGUE_MASTER_SAMPLE_RATE`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN`, `DIALOGUE_TAIL_SAFETY_MARGIN_SEC`, `DIALOGUE_MAX_LINES_PER_CLIP`, `DIALOGUE_DURATION_PROBE_TOLERANCE_SEC`, `resolve_dialogue_timeline_spec`, `recommend_fitting_frame_tier`, `compute_dialogue_track_hash`, `resolve_dialogue_track_speakers`, `validate_dialogue_track`, `is_dialogue_track_locked`.

#### Module Constants
```python
DIALOGUE_TARGET_LUFS: float = -17.0
DIALOGUE_TRUE_PEAK_CEILING_DBFS: float = -1.5
DIALOGUE_LIMITER_CEILING_LINEAR: float = 0.812831  # -1.8 dBFS sample ceiling -> verified <= -1.5 dBFS true peak on 48k & 32k
DIALOGUE_FADE_SEC: float = 0.010                   # 10 ms click-free edge fades
DIALOGUE_SILENCE_GATE_LUFS: float = -60.0          # Guard against amplifying silent/near-silent inputs
DIALOGUE_MIN_GAIN_APPLY_DB: float = -36.0
DIALOGUE_MAX_GAIN_APPLY_DB: float = 24.0
DIALOGUE_FFMPEG_TIMEOUT_SEC: float = 30.0
```

#### Discrete Functions in `platodoom/dialogue_assembler.py`

| Function & Exact Signature | Exact Responsibility & Algorithm | Inputs / Outputs / Error Contracts |
|---|---|---|
| `probe_audio_file_exact(path: Path, *, ffprobe_bin: Optional[str] = None) -> Dict[str, Any]` | Pure-stdlib RIFF PCM WAV parser reading chunks directly from disk (handles `fmt ` + `data` + padding bytes + non-44-byte extended headers without loading huge files into RAM), computing exact unrounded `duration_sec = data_chunk_size / byte_rate`, `sample_count = data_chunk_size // block_align`, `sample_rate`, `channels`, `bits_per_sample`. Falls back to `ffprobe -v error -select_streams a:0 -show_entries stream=sample_rate,channels,duration,nb_samples:format=duration -of json` for non-WAV formats (FLAC/MP3/M4A). | **Out:** `{duration_sec: float, sample_count: int, sample_rate: int, channels: int, bits_per_sample: Optional[int], source: "wav_riff" \| "ffprobe"}`. **Err:** `FilmsValidationError("DIALOGUE_AUDIO_CORRUPT", 400)` if file is empty, truncated, zero-duration, or unreadable. |
| `_parse_ebur128_summary(stderr_text: str) -> Tuple[Optional[float], Optional[float]]` | Parses final `Integrated loudness:\n  I: <val> LUFS` and `True peak:\n  Peak: <val> dBFS` from FFmpeg `ebur128=peak=true` stderr (handling `-inf` / `nan` gracefully as `None`). | **Out:** `(integrated_lufs, true_peak_dbfs)`. |
| `_build_pass1_filtergraph(line_specs: Sequence[Mapping[str, Any]], *, master_sample_count: int) -> str` | Builds deterministic Pass 1 FFmpeg `filter_complex`: (1) `anullsrc=r=48000:cl=stereo,atrim=end_sample={N48},asetpts=PTS-STARTPTS[base]`; (2) for each line `i`, `[{i}:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={gain_db:.4f}dB,afade=t=in:st=0:d={fade_d:.6f},afade=t=out:st={fade_out_st:.6f}:d={fade_d:.6f},adelay={delay_s}S\|{delay_s}S[l{i}]` where `fade_d = min(0.010, max(0.001, dur_i / 4.0))`, `delay_s = int(round(start_offset_sec * 48000))`; (3) `[base][l0]...amix=inputs={K+1}:duration=first:dropout_transition=0:normalize=0,apad=whole_len={N48},atrim=end_sample={N48},asetpts=PTS-STARTPTS,asplit=2[outmix][meas];[meas]ebur128=peak=true[mnull]`. | Pure string builder (easily unit-testable). Zero `soxr`, zero default `amix` attenuation, sample-exact placement. |
| `_build_pass2_filtergraph(*, applied_gain_db: float, master_sample_count: int, guide_sample_count: int) -> str` | Builds deterministic Pass 2 FFmpeg `filter_complex`: `[0:a]volume={gain:.6f}dB,alimiter=limit=0.812831:level=false:latency=true:attack=5:release=50,apad=whole_len={N48},atrim=end_sample={N48},asetpts=PTS-STARTPTS,asplit=3[m48][to32][meas48];[to32]aresample=32000,aformat=sample_rates=32000:channel_layouts=stereo,alimiter=limit=0.812831:level=false:latency=true:attack=5:release=50,apad=whole_len={N32},atrim=end_sample={N32},asetpts=PTS-STARTPTS[g32];[meas48]ebur128=peak=true[mnull]`. | Single FFmpeg pass produces bit-exact `48 kHz` master, sample-identical `32 kHz` guide, and post-master loudness/true-peak telemetry. |
| `mix_dialogue_wavs_local(line_entries: Sequence[Mapping[str, Any]], *, timeline_spec: Mapping[str, Any], out_master_48k_path: Path, out_guide_32k_path: Path, tmp_dir: Path, ffmpeg_bin: Optional[str] = None) -> Dict[str, Any]` | Executes Pass 1 (`pcm_f32le` intermediate + pre-mix EBU R128) -> computes clamped linear gain to `-17.0 LUFS` -> executes Pass 2 (`pcm_s16le` `master_48k.wav` + `pcm_s16le` `guide_32k.wav` + post-master EBU R128) -> verifies BOTH output WAVs via `probe_audio_file_exact` asserting `48000 Hz / 2 ch / 16-bit / exact N_master_48k` and `32000 Hz / 2 ch / 16-bit / exact N_guide_32k / % 800 == 0`. | **Out:** `{master_sample_count, guide_sample_count, pre_lufs, applied_gain_db, measured_lufs, measured_true_peak_dbfs, assembly_ms}`. **Err:** `FilmsError("FFMPEG_UNAVAILABLE", 503)`, `FilmsError("DIALOGUE_ASSEMBLY_FFMPEG_FAILED", 500)`, `FilmsError("DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH", 500)`. |
| `_check_gcs_dialogue_cache(gcs_store: FilmsGCSStore, *, master_gcs_path: str, guide_gcs_path: str, expected_hash: str, expected_master_samples: int, expected_guide_samples: int) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]` | Calls `gcs_store.head_object` on both paths and verifies ALL 6 cache invariants: (1) both exist, (2) `metadata["dialogue_track_hash"] == expected_hash` on both, (3) `metadata["expected_sample_count"]` matches exact `N_master_48k` / `N_guide_32k`, (4) `metadata["sample_rate"]` == `"48000"` / `"32000"`, (5) `metadata["channels"]` == `"2"` on both, (6) `size_bytes >= expected_samples * 4 + 44` on both. | **Out:** `(master_meta, guide_meta)` on strict hit, else `None`. Never accepts stale or sample-mismatched artifacts. |
| `assemble_clip_dialogue_track(gcs_store: FilmsGCSStore, *, channel_id: str, episode_id: str, clip_index: int, visual_references: Sequence[Mapping[str, Any]], lines: Sequence[Mapping[str, Any]], target_frame_count: Optional[int] = None, num_frames: Optional[int] = None, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None, audio_policy: str = "studio_dialogue_only", force_reassemble: bool = False, gcs_output_prefix: Optional[str] = None, ffmpeg_bin: Optional[str] = None, ffprobe_bin: Optional[str] = None) -> Dict[str, Any]` | End-to-end deterministic clip assembler: (1) resolves `timeline_spec`; (2) pre-validates speakers & line schema (`allow_unprobed_duration=True`); (3) calls `gcs_store.head_object` on every unique `audio_gcs_path` (`DIALOGUE_AUDIO_MISSING` on 404 or 0-byte) capturing `audio_generation`; (4) checks GCS hash cache (when all durations known and `not force_reassemble`) -> fast return `cache_hit=True`; (5) on miss, creates `0o700` temp dir in `try/finally`, streams each unique source WAV via `gcs_store.download_to_path`, probes exact duration via `probe_audio_file_exact`, verifies `abs(probed - declared) <= 0.050` (`DIALOGUE_DURATION_MISMATCH`), updates exact `duration_sec`/`end_offset_sec`, re-runs authoritative `validate_dialogue_track` (hard EC-05 `DIALOGUE_EXCEEDS_CLIP_WINDOW` gate before FFmpeg!), checks secondary cache hit if durations were previously omitted; (6) runs `mix_dialogue_wavs_local`; (7) uploads both WAVs via `gcs_store.put_file_streaming(..., conflict_policy="replace", content_type="audio/wav", custom_metadata=...)`; (8) returns complete response dict ready for `episode.json` AND Part 3 `/api/channels/<cid>/dialogue/assemble`. | **Out:** `{ok: True, dialogue_track: <canonical §4.2 dict>, cache_hit: bool, total_spoken_end_sec: float, clip_duration_sec: float, remaining_margin_sec: float, dialogue_track_hash: str, master_meta: dict, guide_meta: dict, measured_lufs: Optional[float], measured_true_peak_dbfs: Optional[float], assembly_ms: float}`. **Errs:** `DIALOGUE_AUDIO_MISSING`, `DIALOGUE_AUDIO_CORRUPT`, `DIALOGUE_DURATION_MISMATCH`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_EXCEEDS_CLIP_WINDOW`, `FFMPEG_UNAVAILABLE`, `DIALOGUE_ASSEMBLY_FFMPEG_FAILED`, `DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH`. |
| `ensure_episode_dialogue_tracks_assembled(gcs_store: FilmsGCSStore, manifest: Mapping[str, Any], *, gcs_output_prefix: Optional[str] = None, ffmpeg_bin: Optional[str] = None, ffprobe_bin: Optional[str] = None) -> Dict[str, Any]` | Iterates `manifest["clips"]`; for every clip with `is_dialogue_track_locked(clip.get("dialogue_track"))`, calls `assemble_clip_dialogue_track(...)` (leveraging GCS hash cache automatically on clean clips), replaces `clip["dialogue_track"]` with the finalized assembled dict, and enforces `clip["voice_references"] = []`. Returns updated deep-copied manifest without mutating caller input on failure. | Invoked by `ChannelGCSStore.publish_episode_manifest`. Leaves non-locked clips completely untouched. |

---

### 3.3 Module C: `platodoom/episode_compiler.py` (Extensions to Existing Module)

#### New & Extended Functions in `platodoom/episode_compiler.py`

| Function & Exact Signature | Exact Responsibility & Synchronization Rules (§5, EC-07, EC-09) |
|---|---|
| `build_locked_dialogue_prose_lines(dialogue_track: Mapping[str, Any], *, overlap_metadata: Optional[Mapping[str, Any]] = None) -> str` *(NEW)* | Deterministic prose generator used by Verbatim mode (and mirrored in Branch 0 LLM instructions): (1) if `lines[0]["start_offset_sec"] >= 0.50`, emits opening closed-mouth cue `[t=0.00..{start0:.2f}s]`; (2) for each line in chronological order, emits exact `<Subject N> (Sx)` or `The off-screen narrator (Sx)` attribution, annotating overlapping spans (`line[k].start < line[j].end - 1e-4`) with compound `(S1,S2)` speaker IDs (`speaking in overlapping dialogue (S1,S2)`), and wrapping exact `canonicalize_dialogue_spoken_text(spoken_text)` inside `<d>[Language] ...</d>`; (3) after any on-screen turn followed by silent gap `>= 0.40s`, emits explicit lip-closure cue `[t={end:.2f}..{next_start:.2f}s]`; (4) at clip tail `[t={max_end:.2f}..{clip_dur:.2f}s]`, emits explicit clip-tail lip-closure cue. Zero `<Audio N>`, zero negative subtitle phrasing. |
| `_sanitize_negative_subtitle_phrasing(text: str) -> str` *(NEW)* | Splits text around `<d>...</d>` spans (preserving spoken dialogue byte-for-byte), replaces `_NEGATIVE_SUBTITLE_PHRASE_RE` outside `<d>...</d>` with `"clean unobstructed frame"`, collapses duplicate whitespace/punctuation cleanly. |
| `_build_dialogue_instructions(dialogue_mode, voice_items=(), *, num_frames=CLIP_NUM_FRAMES, chain_from_previous=False, continuation=None, dialogue_track=None)` *(EXTEND `L1564`)* | Add **Branch 0** (highest precedence) when `is_dialogue_track_locked(dialogue_track)`: (1) states `AUDIO-GUIDED DIALOGUE LOCK ACTIVE (Voice Studio Locked — 0 <Audio N> References)`; (2) forbids `<Audio N>` in all 6 sections and locks `summary:` to `[reference generation]` (never `+ audio reference`); (3) lists every line chronologically with exact `[t={start:.2f}..{end:.2f}s]`, speaker attribution (`<Subject N> (Sx)` or `off-screen narrator (Sx)`), overlap warning with exact compound `(Sx,Sy)` IDs whenever intervals overlap (EC-07), and exact verbatim `<d>[Language] {spoken_text}</d>` that MUST appear verbatim in order; (4) specifies opening-silence closed-mouth beat when `start0 >= 0.50s`, lip-closure cues on every silent gap `>= 0.40s` and clip tail; (5) mandates positive clean-frame wording (ComfyUI `#18311` — forbids `'no subtitles'` / `'without subtitles'` / `'no captions'`). |
| `_build_clip_ref2va_prompt(rc, *, ..., dialogue_track=None)` *(EXTEND `L2667`)* | When `is_dialogue_track_locked(dialogue_track)`: (1) enforce EC-09 `norm_voices = []`, `eff_dialogue_mode = "dialogue_allowed"`, `prune_unused_voices = False`; (2) in Verbatim mode (`verbatim=True`), if `desc_text` has zero `<d>` tags, deterministically append `build_locked_dialogue_prose_lines(dialogue_track)`; (3) sanitize LLM-emitted negative subtitle phrasing outside `<d>...</d>` via `_sanitize_negative_subtitle_phrasing` on `summary`, `detailed_description`, `style_opening`, `overall_soundscape`, `subject_definitions`, `retention_analysis`; (4) pass `dialogue_track=dialogue_track` into `format_ref2va_prompt` and `validate_ref2va_prompt` (which enforces zero `<Audio N>`, zero `+ audio reference`, zero `r34l1sm`, zero negative subtitle phrasing, and exact §5 #4 post-compile verbatim `<d>[Language] ...</d>` integrity!). |
| `compile_single_custom_clip(..., dialogue_track: Optional[Mapping[str, Any]] = None)` *(EXTEND `L4747`)* | (1) Pre-LLM fail-fast gate: normalize `bound_refs`, then validate `norm_dialogue_track = validate_dialogue_track(dialogue_track, visual_references=bound_refs, num_frames=c_frames, chain_from_previous=is_chained, continuation=c_continuation, channel_id=cid, clip_index=c_idx)` BEFORE any LLM call (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP` fail fast in `< 5 ms`); (2) EC-09: if locked, force `bound_voices = []` and `eff_dialogue = "dialogue_allowed"`; (3) pass `dialogue_track=norm_dialogue_track` to `_build_dialogue_instructions` and `_build_clip_ref2va_prompt` (both Verbatim and LLM paths); (4) persist `clip_dict["dialogue_track"] = norm_dialogue_track` when not `None`. |
| `compile_episode_prompts` (`L3647`), `_build_episode_compiler_prompt` (`L1737`), `compile_verbatim_episode` (`L3311`), `_validate_and_hydrate_compiled_clips` (`L2922`) *(EXTEND)* | Extract optional per-clip `dialogue_track` from `request.get("clip_dialogue_tracks")` (indexed `0..clip_count-1`) OR `request["clips"][i].get("dialogue_track")`. Validate per clip before LLM call, suppress `clip_voices_plan[i] = []` on locked clips (EC-09), force `clip_dialogue_modes[i] = "dialogue_allowed"`, inject Branch 0 instructions into per-clip prompt blocks, forward `dialogue_track` into `_build_clip_ref2va_prompt`, and persist `clip_entry["dialogue_track"] = norm_dt` when not `None`. |
| `reroll_single_clip` (`L3927`) & `_build_reroll_compiler_prompt` (`L1932`) *(EXTEND)* | (1) Resolve target `dialogue_track` from `request["dialogue_track"]` (if key present, allowing explicit override or `None`/clear) else inherit `existing_clip.get("dialogue_track")`; (2) **Pre-reroll stale-prompt tolerance:** if `draft["clips"][target_idx - 1]` already had its `dialogue_track` edited relative to its stale outgoing prompt, relax ONLY the outgoing target clip's `dialogue_track` verbatim check during pre-reroll `validate_episode_manifest(draft_for_validation)` (while keeping strict validation on all sibling clips); (3) validate target `dialogue_track` against target clip's `references`, `num_frames`, `chain_from_previous`, and `continuation` BEFORE calling LLM; (4) if locked: force EC-09 `existing_clip_voices = []`, `eff_clip_dialogue = "dialogue_allowed"`, pass `dialogue_track` into `_build_reroll_compiler_prompt` and `_build_clip_ref2va_prompt`; (5) EC-12 cache invalidation: if `dialogue_track_hash` changed (or `target_frame_count` changed) relative to `existing_clip["dialogue_track"]`, clear stale `assembled_master_48k_gcs_path` / `assembled_guide_32k_gcs_path` / sample counts to `None` so next publish re-assembles cleanly; (6) persist `new_clip["dialogue_track"]` and run strict final `validate_episode_manifest(updated_draft, strict_profile=True)`. |
| `reindex_custom_clips(clips)` *(EXTEND `L4552`)* | For each clip carrying locked `dialogue_track`: (1) if `new_idx == 1` and clip was previously chained (`chain_from_previous: True -> False`), recompute `target_frame_count = c_frames`, `target_audio_tokens`, `clip_duration_sec`, `dialogue_track_hash` via `resolve_dialogue_timeline_spec(c_frames, chain_from_previous=False)` and clear stale assembled GCS paths/sample counts to `None`; (2) if `old_clip_index != new_idx`, clear stale clip-index-bound `assembled_master_48k_gcs_path` and `assembled_guide_32k_gcs_path` (plus sample counts) to `None` so subsequent publish cleanly assembles `clip_<new_tok>_master_48k.wav` & `clip_<new_tok>_guide_32k.wav`. |

---

### 3.4 Module D: Hermetic Bundle Lockstep (`platodoom/bundle.py` & `bin/platodoom.mjs`)
- Insert `"platodoom/dialogue_assembler.py"` in exact alphabetical position immediately after `"platodoom/config.py"` and before `"platodoom/discovery.py"` in **both**:
  - `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`)
  - `bin/platodoom.mjs` (`const RUNTIME_BUNDLE_MANIFEST = [...]`)
- Total entries: **`182 -> 183`**.
- Update the exact 8 legacy test files asserting `len(...) == 182` to `183` (listed in §1.1).

---

## 4. Dependency Graph & Execution DAG

### 4.1 Acyclic Module Dependency Graph

```mermaid
graph LR
    Config["platodoom/config.py"]
    Films["platodoom/films.py\n(Errors & Constants Only — DO NOT EDIT)"]
    VisualStyles["platodoom/visual_styles.py\n(READ-ONLY)"]
    GCS["platodoom/gcs_storage.py\n(READ-ONLY)"]
    Channels["platodoom/channels.py\n(Timeline Grid + Schema + Ref2VA + Store)"]
    Assembler["platodoom/dialogue_assembler.py\n(NEW — Local FFmpeg DSP + GCS Cache)"]
    Compiler["platodoom/episode_compiler.py\n(Prompt Sync + Verbatim Gate)"]
    Bundle["platodoom/bundle.py +\nbin/platodoom.mjs (183 entries)"]
    Tests["tests/test_fs043_part2_dialogue_timeline_and_compiler.py\n+ FS-031/038/042 + 8 Bundle Tests"]

    GCS --> Config
    Channels --> Config
    Channels --> Films
    Channels --> VisualStyles
    Channels -. "lazy import inside\npublish_episode_manifest()" .-> Assembler
    Channels -. "lazy import inside\nChannelGCSStore" .-> GCS
    Assembler --> Channels
    Assembler --> Films
    Assembler --> GCS
    Compiler --> Channels
    Compiler --> Films
    Compiler --> VisualStyles
    Bundle --> Assembler
    Tests --> Channels
    Tests --> Assembler
    Tests --> Compiler
    Tests --> Bundle
```

*Invariant:* Top-level import graph is **strictly a DAG** (`channels -> {config, films, visual_styles}`, `assembler -> {channels, films, gcs_storage}`, `compiler -> {channels, films, visual_styles}`). Cold import of `platodoom.channels`, `platodoom.dialogue_assembler`, and `platodoom.episode_compiler` loads zero third-party packages (`numpy`/`scipy`/`soundfile`/`torch`).

### 4.2 Stage 3 Implementation & Verification Execution DAG

Sequential gates (`==>`) enforce strict contract dependencies before downstream modules build on them; parallel branches (`||`) indicate independent work units with zero shared file contention inside `architecture-implementer`'s worktree.

```mermaid
flowchart TD
    P1["Phase 1 (SEQUENTIAL FOUNDATION)\nplatodoom/channels.py — Schema & Timeline Core\n- Add hashlib import & §4.1/§4.2 constants\n- Implement resolve_dialogue_timeline_spec, recommend_fitting_frame_tier\n- Implement canonicalize_dialogue_spoken_text, compute_dialogue_track_hash\n- Implement resolve_dialogue_track_speakers, validate_dialogue_track\n- Implement validate_dialogue_locked_prompt_integrity, find_negative_subtitle_phrasing\n- Update resolve_effective_clip_dialogue_mode, format_ref2va_prompt, validate_ref2va_prompt\n- Update validate_episode_manifest & ChannelGCSStore hooks"]

    P2A["Phase 2A (PARALLELIZABLE AFTER P1)\nplatodoom/dialogue_assembler.py (NEW)\n- probe_audio_file_exact (RIFF + ffprobe)\n- Pass 1 & Pass 2 FFmpeg filtergraph builders\n- mix_dialogue_wavs_local (-17 LUFS, -1.8dB limiter -> <=-1.5 TP)\n- _check_gcs_dialogue_cache & assemble_clip_dialogue_track\n- ensure_episode_dialogue_tracks_assembled"]

    P2B["Phase 2B (PARALLELIZABLE AFTER P1)\nplatodoom/episode_compiler.py\n- build_locked_dialogue_prose_lines & _sanitize_negative_subtitle_phrasing\n- _build_dialogue_instructions Branch 0\n- _build_clip_ref2va_prompt (EC-09, #18311, verbatim gate)\n- compile_single_custom_clip, compile_episode_prompts, compile_verbatim_episode\n- reroll_single_clip (stale-prompt tolerance + EC-12) & reindex_custom_clips"]

    P2C["Phase 2C (PARALLELIZABLE AFTER P2A FILE CREATED)\nHermetic Bundle Lockstep (182 -> 183)\n- platodoom/bundle.py\n- bin/platodoom.mjs\n- Update 8 legacy bundle-count tests"]

    P3["Phase 3 (SEQUENTIAL INTEGRATION VERIFICATION)\nWrite tests/test_fs043_part2_dialogue_timeline_and_compiler.py\nReal ffmpeg/ffprobe + loopback FilmsGCSStore + real compiler flows"]

    P4["Phase 4 (SEQUENTIAL FINAL GATE — ZERO MOCKS)\nExecute full test matrix:\n1. test_fs043_part2_dialogue_timeline_and_compiler.py\n2. test_fs042_part1_relay_grid_and_caps.py\n3. test_fs038_part1_compiler_and_studio.py\n4. test_fs031_per_clip_dialogue_controls.py\n5. All 8 bundle parity tests + test_fs043_part1_voice_studio_hardening_and_asr.py\n6. Cold-import latency & git diff scope audit"]

    P1 --> P2A
    P1 --> P2B
    P2A --> P2C
    P2A --> P3
    P2B --> P3
    P2C --> P3
    P3 --> P4
```

### 4.3 Mandatory Test Matrix & `{correct required outputs}` (`tests/test_fs043_part2_dialogue_timeline_and_compiler.py`)

`architecture-implementer` MUST verify **every** requirement below using **REAL** local `ffmpeg` & `ffprobe` binaries and a real HTTP loopback `FilmsGCSStore` (reusing the `_LoopbackGCSState` + `_make_wav_bytes` pattern from `tests/test_fs041_part1_voice_studio_contracts_and_store.py`):

1. **All 8 Standalone & FS-042 Chained `T_aud` Tiers (Real FFmpeg + `ffprobe`):**
   - Standalone `{124: 207, 243: 405, 362: 603}` (`frame_idx=0`) and chained `{102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` (`frame_idx=39`).
   - Verify exact `master_48k.wav`: `48,000 Hz`, `2 ch`, `16-bit PCM`, exact `T_aud * 1200` samples.
   - Verify exact `guide_32k.wav`: `32,000 Hz`, `2 ch`, `16-bit PCM`, exact `T_aud * 800` samples AND `sample_count % 800 == 0`.
   - Verify local FFmpeg compute latency `<= 500 ms` per clip (including worst-case 16-line 15s mix!).
   - Verify legacy montage frames `(56, 73, 90, 107)` fail fast with `INVALID_DIALOGUE_TIMELINE_FRAME_COUNT`.
2. **Heterogeneous Sample Rates & Overlapping Multi-Character Mix (EC-06, EC-07):**
   - Mix a `24 kHz` mono Qwen3 take + a `48 kHz` stereo VoxCPM2 take with distinct `gain_db` trims (`+3.0`, `-2.0`) AND deliberate simultaneous overlap (`line2.start_offset_sec < line1.end_offset_sec`).
   - Verify via real `ffmpeg -af ebur128=peak=true` on outputs: integrated loudness within **`-17.0 LUFS ± 1.0 LU`** (`[-18.0, -16.0]`) and true peak **`<= -1.5 dBFS`** on BOTH `master_48k.wav` and `guide_32k.wav`, including a high-crest-factor transient stress test that engages the limiter!
   - Verify non-attenuated overlapping summation (amplitude in overlap window reflects unity sum, not `0.5x` default `amix` attenuation) and sample-exact onset timing via waveform energy inspection.
3. **Hard Validation & Failure Modes (EC-05, EC-08, EC-09, EC-12):**
   - Overflowing dialogue track (`> max_spoken_end_sec`) fails fast with `DIALOGUE_EXCEEDS_CLIP_WINDOW`, exact `overflow_sec`, and exact smallest fitting standalone (`243` / `362`) or `51m` chained (`153` / `204` / `255` / `306`) recommendation (and `None` when exceeding max tier).
   - Missing or pinned-keyframe `character_ref` fails fast with `DIALOGUE_SPEAKER_NOT_IN_CLIP`.
   - Missing GCS audio file fails fast with `DIALOGUE_AUDIO_MISSING`; declared-vs-probed duration delta `> 50 ms` fails fast with `DIALOGUE_DURATION_MISMATCH`.
   - Mutual exclusion (EC-09): passing legacy `voice_references` alongside `dialogue_track.mode == "voice_studio_locked"` emits `voice_references: []`, `[reference generation]` (zero `+ audio reference`), and zero `<Audio N>`, while clips without `dialogue_track` remain 100% backward-compatible.
   - GCS Cache & EC-12 Invalidation: second `assemble_clip_dialogue_track` call returns `cache_hit=True` with zero re-download/re-upload (`put_count` unchanged); editing `spoken_text`, `start_offset_sec`, `gain_db`, OR overwriting source WAV in GCS (new `generation`) changes `dialogue_track_hash` and triggers fresh re-assembly (`cache_hit=False`).
4. **Compiler Synchronization, Verbatim Gate & `ChannelGCSStore.publish_episode_manifest`:**
   - `compile_single_custom_clip` (both Verbatim and mock-LLM `agy_runner_fn`), `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`, and `reindex_custom_clips`:
     - Output emits `[reference generation]` (or `[video continuation + reference generation]` when chained), ZERO `+ audio reference`, ZERO `<Audio N>`, ZERO `r34l1sm`, ZERO `'no subtitles'`/`'without subtitles'` (while allowing `"no subtitles"` inside spoken `<d>` text!).
     - Verbatim chronological `<d>[Language] ...</d>` lines attributed to `<Subject N> (Sx)`, `off-screen narrator (Sx)`, compound `(S1,S2)` overlap tags, opening-silence cue (`>= 0.50s`), and lip-closure cues (`>= 0.40s` gaps + clip tail).
     - LLM dropping, reordering, altering language, or paraphrasing ANY line fails fast with `DIALOGUE_VERBATIM_MISMATCH`; LLM leaking `<Audio 1>` fails fast with `INVALID_AUDIO_SLOT`.
     - `reroll_single_clip` with updated `dialogue_track` succeeds without tripping on the outgoing stale prompt, updates `dialogue_track_hash`, clears stale assembled GCS paths, and leaves all sibling clips byte-for-byte untouched.
     - `ChannelGCSStore.publish_episode_manifest` auto-assembles & uploads `master_48k.wav` and `guide_32k.wav`, verifies all source & assembled GCS objects via `validate_episode_assets_on_gcs`, and writes finalized `episode.json` with exact sample counts and `dialogue_track_hash`.
5. **Regression & Scope Gates:**
   - `pytest -q tests/test_fs043_part2_dialogue_timeline_and_compiler.py tests/test_fs042_part1_relay_grid_and_caps.py tests/test_fs038_part1_compiler_and_studio.py tests/test_fs031_per_clip_dialogue_controls.py tests/test_fs043_part1_voice_studio_hardening_and_asr.py` -> **100% PASS**.
   - All 8 updated `183`-entry bundle parity tests -> **100% PASS**.
   - `git diff --name-only` audit confirms **zero edits** to any out-of-scope file (`voice_studio.py`, `films.py`, `notebooks/`, `gcs_storage.py`, `web_api.py`, `gemini_compiler.py`, `watermark.py`, `films_colab.py`, `web/`, `afk/`, `rsi/`).

