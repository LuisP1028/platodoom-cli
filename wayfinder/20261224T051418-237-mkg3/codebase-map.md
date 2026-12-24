# FS-031 Codebase & Runtime Dataflow Map

**Target Specification:** `functional_specification_031.md` — Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract in `platodoom films` (building directly on FS-028 & FS-030)  
**Domain Vocabulary Anchor:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Run ID:** `20261224T051418-237-mkg3`  
**Branch:** `agent/codebase-mapper-20261224T051418-237-mkg3`

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Repository Layout (FS-031 Scope)
```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative domain & evaluation glossary
├── functional_specification_031.md      # Pure requirements specification + verbatim MiniMax-H3 dialogue rules
├── bin/platodoom.mjs                    # Node CLI launcher & RUNTIME_BUNDLE_MANIFEST (177 files)
├── channels/
│   └── knightcore/aesthetics.md         # Repo-local default knightcore aesthetics markdown
├── platodoom/
│   ├── channels.py                      # Domain constants, channel prefs, 6-section Ref2VA formatter/validator,
│   │                                    # episode manifest validator, ChannelGCSStore & ChannelDriveStore (9127 lines)
│   ├── visual_styles.py                 # Pure-stdlib visual styles, aesthetics conditioning, retention resolver (1007 lines)
│   ├── episode_compiler.py              # MINIMAX_H3_REF2VA_SYSTEM_PROMPT, LLM prompt builders, clip hydration,
│   │                                    # compile_single_custom_clip, compile_episode_prompts, compile_verbatim_episode,
│   │                                    # reroll_single_clip (3957 lines)
│   ├── films.py                         # Local Studio HTTP server (FilmsLocalServer) + embedded SPA HTML/CSS/JS (20500 lines)
│   ├── gemini_compiler.py               # Direct Gemini structured JSON runner + website Custom Scene compiler (1252 lines)
│   ├── batch_queue.py                   # GCS FIFO queue (`queue/episodes/`) + enqueue_episode_job (2200 lines)
│   ├── films_colab.py                   # Direct Colab notebook staging & profile alignment (4115 lines)
│   ├── bundle.py                        # Python RUNTIME_BUNDLE_MANIFEST (177 files; 100% parity with bin/platodoom.mjs)
│   └── config.py                        # ~/.platodoom/config.json loader/saver (default dialogue_mode="non_verbal_only")
├── notebooks/                           # 6 Colab notebooks (0 occurrences of dialogue_mode / spoken_dialogue)
└── tests/
    ├── test_fs028_visual_styles_and_zero_lora.py
    ├── test_fs030_visual_retention_controls.py
    ├── test_batch_architecture_and_ui.py
    └── test_batch_storage_and_compiler.py
```

### 1.2 Active Entry Points & Runtime Configuration
- **Studio Server & UI:** `platodoom films` launches `FilmsLocalServer` in `platodoom/films.py`, serving the embedded single-page Ref2VA Episode Studio UI and JSON HTTP APIs:
  - `GET /api/channels/<cid>` — loads channel manifest, local preferences, GCS assets, compiler capabilities.
  - `POST /api/channels/<cid>/settings` (`platodoom/films.py:18559–18634`) — updates channel-wide default settings (`~/.platodoom/config.json` + GCS `channels/<cid>/channel.json`).
  - `POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:18636–18683`) — `{Custom Clip Builder}` single-clip compilation (`compile_single_custom_clip`).
  - `POST /api/channels/<cid>/compile` (`platodoom/films.py:18928–19019`) — multi-clip montage / continuous narrative compilation (`compile_episode_prompts`).
  - `POST /api/channels/<cid>/reroll-clip` (`platodoom/films.py:19021–19085`) — single-clip re-roll (`reroll_single_clip`).
  - `POST /api/channels/<cid>/episodes/publish` (`platodoom/films.py:19087–19097`) — validates and persists `channels/<cid>/episodes/<episode_id>/episode.json` in GCS.
  - `POST /api/channels/<cid>/batch/enqueue` — publishes `episode.json` and enqueues FIFO job to `queue/episodes/<job_id>.json`.
  - `POST /api/channels/<cid>/colab/launch` — publishes/verifies `episode.json` and stages `{Direct Studio Notebook}`.
- **Persistence & Storage:**
  - Local user channel defaults: `~/.platodoom/config.json` under `films.channels.<cid>.dialogue_mode` (defaults to `"non_verbal_only"` in `platodoom/config.py:85` and `platodoom/channels.py:407,3656`).
  - Channel pack in `{GCS Single Source of Truth}`: `gs://<bucket>/channels/<cid>/channel.json` (`dialogue_mode`, `aesthetic_vibe`, `aesthetics_markdown`, `style_bible.dialogue_mode`).
  - Episode manifest in `{GCS Single Source of Truth}`: `gs://<bucket>/channels/<cid>/episodes/<episode_id>/episode.json` (`schema_version: 2`, top-level `dialogue_mode`, `clips[]` array).
- **Bundle Manifest Parity (Verified):** `platodoom/bundle.py` and `bin/platodoom.mjs` both declare exactly **177** tracked paths with **0** drift. Keeping FS-031 edits inside existing bundled modules (`platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`) requires zero bundle manifest edits; adding any new Python module would require symmetric entries in both files.

---

## 2. End-to-End Dataflow, Storage & Root-Cause Analysis

### 2.1 Current Runtime Dataflow (`dialogue_mode`, `<d>`, `(Sx)`, `<Audio N>`, `aesthetics.md`)

```text
[1. Channel Defaults & Aesthetics Load]
  ~/.platodoom/config.json (get_channel_preferences) + GCS channel.json + channels/<cid>/aesthetics.md
      │
      ▼
[2. Studio UI State (platodoom/films.py JS)]
  kcState.dialogueMode (channel default ONLY; no kcState.customClip.dialogueMode)
  effectiveKcDialogueMode(clip):
    - Checks clip.voice_references.length > 0 -> "dialogue_allowed"
    - BUG: Checks hasAnyBoundVoice() across ENTIRE episode -> upgrades silent sibling clips!
    - Ignores clip.dialogue_mode completely -> falls back to kcState.dialogueMode
      │
      ▼
[3. Compilation Entrypoints]
  A) {Custom Clip Builder}: POST /api/channels/<cid>/clips/compile (films.py:18636)
     -> sends dialogue_mode = cc.voiceRefs.length > 0 ? "dialogue_allowed" : kcState.dialogueMode
     -> server reads str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only")
     -> compile_single_custom_clip (episode_compiler.py:3564)
  B) Episode Montage/Narrative: POST /api/channels/<cid>/compile (films.py:18928)
     -> compile_episode_prompts / compile_verbatim_episode (episode_compiler.py:2575, 2872)
  C) Single-Clip Re-Roll: POST /api/channels/<cid>/reroll-clip (films.py:19021)
     -> rerollKcClip (films.py:13575) does NOT pass clip.dialogue_mode
     -> reroll_single_clip (episode_compiler.py:3120) reads ONLY episode-level draft.dialogue_mode
  D) Website Custom Scene: compile_website_custom_scene_submission (gemini_compiler.py:557)
     -> delegates to compile_single_custom_clip(..., compiler_backend="gemini")
      │
      ▼
[4. LLM Prompt Conditioning & Single-Stage Call]
  condition_aesthetics_markdown_for_style(raw_aesthetics, eff_visual_style)  [visual_styles.py:494]
    - Strips live-action visual phrases ONLY when stylized; NEVER strips/overrides non-verbal clauses!
  Dialogue prompt instructions:
    - With voice refs: _build_voice_reference_instructions (episode_compiler.py:1244)
    - Without voice refs + dialogue_allowed: 1-line stub ONLY (lines 1416, 1600, 3824)
    - MINIMAX_H3_REF2VA_SYSTEM_PROMPT (lines 107-140): lacks full official MiniMax-H3 dialogue contract
  Backends: agy-local | warm qwen3.8-27b | gemini (strictly 1 LLM call)
      │
      ▼
[5. Thin 6-Section Structural Wrapper & Technical Validation]
  _build_clip_ref2va_prompt (episode_compiler.py:2076)
    -> BUG (Verbatim): silently strips `<d>...</d>` via _strip_dialogue_tags() when non_verbal_only!
    -> format_ref2va_prompt (channels.py:2017):
         * Normalizes `<d>...</d>` terminal punctuation in detailed_description
         * Strips single `(S1)` in retention_analysis (misses compound `(S1,S2)`)
         * Does NOT strip leaked `<d>...</d>` from overall_soundscape
    -> validate_ref2va_prompt (channels.py:2546):
         * Rejects `<d>` when non_verbal_only & voice_count == 0 -> SPOKEN_WORDS_EXCEEDED
         * Checks `(S1)` in retention_analysis (misses compound `(S1,S2)`)
         * Missing checks for dialogue_allowed: unclosed/mismatched `<d>`, empty `<d></d>`,
           missing `[Language]` bracket, `<d>` in overall_soundscape / non_diegetic_music,
           stray `[audio reference]` in summary when voice_count == 0
  Clip dict output:
    -> persists `spoken_dialogue`, `spoken_word_count`, `voice_references`
    -> MISSING: `clip["dialogue_mode"]` is NEVER written!
      │
      ▼
[6. Episode Manifest Validation, Publishing, Batch Queue & Colab]
  validate_episode_manifest (channels.py:4743)
    -> Reads ONLY episode-level `manifest["dialogue_mode"]` (line 4769; raises INVALID_CHANNEL_SETTINGS)
    -> Prematurely upgrades episode `dialogue_mode = "dialogue_allowed"` if ANY clip has voice refs (line 4903)
    -> Validates EVERY clip against that single episode `dialogue_mode` (lines 5138, 5159, 5173)
    -> Does NOT persist per-clip `dialogue_mode` on `clip_out` (lines 5187-5209)
  ChannelGCSStore.publish_episode_manifest (channels.py:8636) -> writes `episode.json` to GCS
  batch_queue.py:enqueue_episode_job (line 850) -> publishes `episode.json`, writes `queue/episodes/<id>.json`
  films_colab.py:stage_episode_colab_notebook (line 1254) -> deep-copies manifest, aligns `r34l1sm` only, publishes
  notebooks/*.ipynb -> reads `clip["prompt"]` verbatim into MiniMax-H3 (0 `dialogue_mode` references)
```

### 2.2 Detailed Root-Cause Breakdown (Verified in Source)
1. **Why Mixed Silent + Talking Episodes Fail (`SPOKEN_WORDS_EXCEEDED`) or Drop Silent Guards:**
   - In `platodoom/channels.py:4769–5180`, `validate_episode_manifest` resolves only one episode-level `dialogue_mode`.
   - On a `knightcore` (`non_verbal_only`) episode with Clip #1 silent (`0` voices) and Clip #2 talking (`dialogue_allowed`, `0` voices), line `5138` evaluates `if dialogue_mode == "non_verbal_only" and not norm_voice_refs:` against Clip #2 and raises `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", status_code=400)`.
   - Conversely, if Clip #2 has a voice ref (line `4903`) or the episode sets `dialogue_mode = "dialogue_allowed"`, line `5138` stops checking Clip #1, silently allowing stray `<d>` tags on silent Clip #1.
   - Legacy manifests lacking per-clip `dialogue_mode` currently load because `validate_episode_manifest` never required `raw_clip["dialogue_mode"]`; preserving backward compatibility requires resolving omitted `raw_clip["dialogue_mode"]` as `"dialogue_allowed"` if `norm_voice_refs` else the parent episode's raw (pre-summary) `dialogue_mode`.
2. **Contradictory Non-Verbal Channel Guide Conditioning:**
   - `platodoom/films.py:18672` passes `ch_manifest.get("aesthetics_markdown") or ch_manifest.get("aesthetic_vibe")` into `compile_single_custom_clip`; `_build_episode_compiler_prompt` (`episode_compiler.py:1381`) and `_build_reroll_compiler_prompt` (`episode_compiler.py:1533`) load aesthetics via `load_channel_aesthetics_markdown` (`channels.py:362`).
   - Persisted channel guides in GCS `channel.json` or `~/.platodoom/config.json` (e.g., legacy/custom `knightcore` guides containing *"Jump straight into active physical motion and visual comedy with zero spoken dialogue required"*, *"non-verbal only"*, *"no spoken dialogue"*, etc.) pass straight into the LLM prompt untouched because `condition_aesthetics_markdown_for_style` (`visual_styles.py:494`) only handles visual stylization, never dialogue mode.
3. **Incomplete Official MiniMax-H3 Dialogue Syntax Contract:**
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`episode_compiler.py:107–140`) and the 3 user-prompt builders (`episode_compiler.py:1416`, `1600`, `3824`) omit MiniMax-H3's official voice-ref-free and multi-speaker syntax: sequential `(S1)`/`(S2)` order only for actual vocalizers, compound `(S1,S2)` simultaneous speech, `<Subject N> (Sx)` + `off-screen` notation, first-appearance vocal identity descriptors outside `<d>`, exact off-screen voiceover phrasing (`says in an off-screen voiceover: <d>[Language] ...</d> while ... lips remain closed`), post-speech lip-closure cues, `<scenetrans>` / `<cutoff>` continuity markers, clip-duration pacing, and combined voice-ref + voice-ref-free multi-speaker scenes (Official §7 `[Shot 1]`–`[Shot 3]`).
4. **Silent Fallback & Missing Technical Validation Edge Cases Discovered:**
   - **Silent coercion of invalid `dialogue_mode`:** `_extract_channel_toggles` (`episode_compiler.py:1024–1026`), `compile_single_custom_clip` (`episode_compiler.py:3669–3671`), and `films.py:18670` (`str(body.get("dialogue_mode") or ...)`) silently coerce invalid types/strings (e.g., `"talk"`, `True`, `False`, `123`) instead of raising HTTP 400 `INVALID_DIALOGUE_MODE`. Also `validate_episode_manifest` (`channels.py:4771`) raises `INVALID_CHANNEL_SETTINGS` rather than `INVALID_DIALOGUE_MODE`.
   - **Verbatim silent-clip `<d>` silent deletion:** `_build_clip_ref2va_prompt` (`episode_compiler.py:2133–2137, 2247–2252`) unconditionally strips `<d>...</d>` when `eff_dialogue_mode == "non_verbal_only"`. In Verbatim mode (`verbatim=True`), this silently deletes handwritten dialogue instead of failing fast with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
   - **Compound speaker IDs missed in `retention_analysis:`:** `_SPEAKER_ID_RE` (`channels.py:1584`) is `r"\(\s*S(\d+)\s*\)"` and JS `checkRef2vaTechnicalGuards` (`films.py:12035`) uses `/\(S[1-9]\d*\)/i` — neither catches compound `(S1,S2)` / `(S1, S2)`.
   - **Missing `<d>` syntax & section-isolation guards:** `validate_ref2va_prompt` (`channels.py:2854–2861`) and JS `checkRef2vaTechnicalGuards` (`films.py:12072`) do not validate unclosed/mismatched `<d>`/`</d>`, empty `<d></d>`, missing `[Language]` bracket inside `<d>...</d>`, `<d>` leaked into `overall_soundscape:` / `non_diegetic_music:`, or spurious `[...audio reference...]` in `summary:` when `voice_count == 0`.
   - **ASCII-only `count_spoken_words`:** `channels.py:4716` uses `_SPOKEN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")`, which splits accented words (e.g., Spanish) and counts `0` words for non-Latin scripts (e.g., Japanese/Chinese/Arabic inside `<d>[Japanese] ...</d>`).
   - **UI per-clip state & refresh bugs:** `kcState.customClip` lacks per-clip dialogue state; `loadKnightcoreChannel` (`films.py:12997`) has no `dialogueTouched` guard for `{Custom Clip Builder}`; `effectiveKcDialogueMode(clip)` (`films.py:9231`) lets episode-wide `hasAnyBoundVoice()` override silent sibling clips; `updateKcApproveBar` (`films.py:10226`) cannot display `Mixed (X/N clips ON)`; Draft Clip Cards have no per-clip dialogue toggle; `rerollKcClip` (`films.py:13575`) omits `dialogue_mode`.

---

## 3. Existing Modules & Functions to Reuse

### 3.1 `platodoom/channels.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `VALID_DIALOGUE_MODES` (`L125`) | `Tuple[str, ...] = ("non_verbal_only", "dialogue_allowed")` | Single source of truth for allowed dialogue mode strings. Reuse directly for strict validation. |
| `SUPPORTED_VOICE_LANGUAGES` (`L103–118`) | `Tuple[str, ...]` | Reference list of supported spoken languages (note: validator must accept any valid bracketed `[Language]` tag per Official §1, not only hardcoded English). |
| `load_channel_aesthetics_markdown` (`L362–398`) | `(channel_id="knightcore", *, channel_manifest=None, repo_dir=None) -> str` | Resolves `aesthetics_markdown` -> repo `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> default. Reuse as input to dialogue conditioning. |
| `_SPEAKER_ID_RE`, `_DIALOGUE_TAG_RE` (`L1584–1585`) | Compiled `re.Pattern` | Extend `_SPEAKER_ID_RE` to cover compound `(S1,S2)` and pair with strict `<d>` block/tag validators. |
| `normalize_voice_references` (`L1630–1785`) | `(raw_voices, *, visual_references=()) -> List[Dict[str, Any]]` | Validates `0..3` voices, `<= 15.0s` cap, assigns `audio_slot` & `speaker_id`. Reuse untouched. |
| `parse_ref2va_sections` (`L1826–1896`) | `(prompt: str) -> Dict[str, str]` | Parses exact 6 lowercase headers in order. Reuse for section-scoped `<d>` and `(Sx)` checks. |
| `format_ref2va_prompt` (`L2017–2544`) | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", subject_definitions=None, retention_analysis=None, style_opening="", visual_style=None) -> str` | Thin 6-section assembler; already normalizes `<d>...</d>` terminal punctuation (`L2107–2120`) and strips `(Sx)` in `retention_analysis`. Extend to normalize stray decorative whitespace inside `<d>`, strip compound `(S1,S2)` in `retention_analysis`, and strip accidental `<d>...</d>` leaked into `overall_soundscape`. |
| `validate_ref2va_prompt` (`L2546–2864`) | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only", visual_style=None, strict_style_sections=False) -> Dict[str, str]` | Technical-only Ref2VA validator. Extend with strict `dialogue_mode` validation, `<d>` syntax integrity (`INVALID_DIALOGUE_SYNTAX`), section isolation (`overall_soundscape`, `non_diegetic_music`), compound `(S1,S2)` ban in `retention_analysis`, and zero-voice `[audio reference]` ban in `summary`. |
| `count_spoken_words` (`L4719–4725`) | `(text: Optional[str]) -> int` | Strips `[...]` / `(...)` cues and counts words. Extend regex to Unicode word characters / CJK tokens so non-English `<d>` dialogue counts accurately. |
| `validate_episode_manifest` (`L4743–5355`) | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` | Canonical episode schema validator used by compiler, reroll, publish, batch queue, Colab, and website compiler. Extend to resolve & persist per-clip `dialogue_mode`, validate each clip against its own effective `dialogue_mode`, and compute episode-level summary `dialogue_mode`. |
| `ChannelGCSStore.publish_episode_manifest` (`L8636–8672`) | `(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]` | Calls `validate_episode_manifest(..., strict_profile=True)` and writes `episode.json` to GCS. Reuse untouched once `validate_episode_manifest` supports per-clip `dialogue_mode`. |

### 3.2 `platodoom/visual_styles.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `condition_aesthetics_markdown_for_style` (`L494–547`) | `(aesthetics_md: str, visual_style: Optional[Mapping[str, Any]]) -> str` | Pure-stdlib source-level input conditioner (zero startup overhead). Follow this exact architectural pattern to add dialogue conditioning (`condition_aesthetics_markdown_for_dialogue` or combined helper) that neutralizes/replaces non-verbal/zero-dialogue clauses when `dialogue_mode == "dialogue_allowed"`, while returning `aesthetics_md` byte-for-byte unchanged when `dialogue_mode == "non_verbal_only"`. |
| `resolve_effective_visual_retention` (`L683–737`) | `(ref, visual_style=None) -> Dict[str, Any]` | FS-030 single-source-of-truth retention resolver. Reuse untouched (composes cleanly with FS-031 per Edge Case #8). |

### 3.3 `platodoom/episode_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L107–140`) | `str` | Shared across all 3 LLM backends (`agy-local`, `qwen3.8-27b`, `gemini`) and all 3 entrypoints. Extend with concise, authoritative MiniMax-H3 dialogue contract from FS-031 §2. |
| `_extract_channel_toggles` (`L1017–1044`) | `(channel_manifest, request=None) -> Tuple[str, str, str]` | Extracts `(dialogue_mode, music_mode, episode_mode)`. Reuse, updating to call strict `validate_dialogue_mode` on explicit caller input instead of silently coercing invalid strings. |
| `_build_voice_reference_instructions` (`L1244–1261`) | `(voice_items: Sequence[Mapping[str, Any]]) -> str` | Builds `<Audio j>` prompt instructions. Extend or pair with a unified dialogue-instruction builder covering voice-ref-bound, voice-ref-free, mixed-speaker, off-screen voiceover, lip-closure, `<scenetrans>`/`<cutoff>`, and frame-duration pacing rules. |
| `_build_episode_compiler_prompt` (`L1358–1512`) | `(*, channel_manifest, clip_count, ..., clip_voices_plan=None, clip_frame_targets=None, ...)` | Episode LLM prompt builder. Reuse and wire dialogue aesthetics conditioning + official MiniMax-H3 dialogue instructions (including per-clip dialogue mode when clips specify one). |
| `_build_reroll_compiler_prompt` (`L1515–1647`) | `(*, channel_manifest, draft, target_clip_index, ..., include_system_prompt=True)` | Single-clip re-roll LLM prompt builder. Reuse and pass resolved per-clip `dialogue_mode` (rather than episode-wide `draft["dialogue_mode"]`) + conditioned aesthetics + official MiniMax-H3 dialogue instructions. |
| `_build_clip_ref2va_prompt` (`L2076–2285`) | `(rc, *, refs, voice_refs=(), ..., dialogue_mode, music_mode, visual_style=None, prune_unused_voices=True) -> Tuple[str, str, str, int, List[Dict]]` | Shared thin wrapper for all 3 entrypoints + Verbatim mode. Extend with `verbatim: bool = False` (or `strip_forbidden_dialogue: bool = True`) so Verbatim `non_verbal_only` fails fast with `SPOKEN_WORDS_EXCEEDED` instead of silently deleting `<d>`, and extract `spoken_dialogue`/`spoken_word_count` deterministically from the validated `detailed_description`. |
| `_validate_and_hydrate_compiled_clips` (`L2288–2551`) | `(raw_payload, *, ..., dialogue_mode="non_verbal_only", ...) -> Dict[str, Any]` | Hydrates compiled episode clips and runs `validate_episode_manifest`. Extend to resolve & persist per-clip `dialogue_mode` and summarize episode `dialogue_mode`. |
| `compile_verbatim_episode` (`L2575–2774`) | `(request, *, channel_manifest=None, env=None) -> Dict[str, Any]` | Verbatim multi-clip path. Reuse and honor per-clip `dialogue_mode` + fail-fast `<d>` guard. |
| `compile_episode_prompts` (`L2872–3117`) | `(request, *, channel_manifest=None, env=None, ...) -> Dict[str, Any]` | Main episode compiler across `agy-local`, `gemini`, `qwen3.8-27b`. Reuse and keep strictly 1 LLM call. |
| `reroll_single_clip` (`L3120–3434`) | `(request, *, channel_manifest=None, env=None, ...) -> Dict[str, Any]` | Re-rolls ONLY `clips[target_idx - 1]`. Extend to resolve target clip `dialogue_mode` (`voice_refs` > `request["dialogue_mode"]` > `existing_clip["dialogue_mode"]` > `draft["dialogue_mode"]`), persist it on `new_clip`, and recompute `updated_draft["dialogue_mode"]` without touching sibling clips. |
| `compile_single_custom_clip` (`L3564–3956`) | `(*, channel_id, visual_references, voice_references=(), ..., dialogue_mode="non_verbal_only", ...) -> Dict[str, Any]` | `{Custom Clip Builder}` single-clip compiler (Verbatim + 3 LLM backends). Extend with strict `dialogue_mode` validation, aesthetics dialogue conditioning, official MiniMax-H3 dialogue prompt block, Verbatim `<d>` fail-fast, and persisting `"dialogue_mode": eff_dialogue` on returned `clip_dict`. |

### 3.4 `platodoom/films.py`
| Symbol & Location | Role & Reuse Plan |
|---|---|
| `#kcCustomClipComposer > .cc-controls-row` (`L6415–6436`) | Reuse `.ctrl-group` & `.toggle-pill` styling to add compact per-clip Dialogue toggle right next to `ccVerbatimCheck`. |
| `kcState.customClip` (`L9120–9128`) | Add `dialogueMode`, `dialogueTouched`, and `dialogueUserBeforeVoice` fields (mirroring `visualStyleTouched` at `L9157`). |
| `effectiveKcDialogueMode(clip = null)` (`L9231–9237`) | Refactor as canonical per-clip & episode-summary dialogue resolver (`clip.voice_references` > `clip.dialogue_mode` > channel/draft default; never leak sibling voice refs onto a silent clip!). |
| `renderCustomClipComposer()` (`L9510–9712`) | Sync per-clip Dialogue toggle & `Auto via Voice` lock state; preserve toggle across ref additions/removals and restore prior state when last voice is removed. |
| `compileAndAddCustomClip()` (`L9872–10025`) | Send effective per-clip `dialogue_mode`, recompute episode-level `kcState.draft.dialogue_mode`, and reset `cc.dialogueMode` to `kcState.dialogueMode` (`cc.dialogueTouched = false`) after clip add. |
| `updateKcApproveBar()` (`L10200–10255`) | Compute `Mixed (X/N clips ON)` vs `Dialogue ON` vs `Dialogue ON (Auto via Voice)` vs `Dialogue OFF` across `kcState.draft.clips`. |
| `checkRef2vaTechnicalGuards(clip)` (`L11983–12098`) & `updateClipGuardChips(guardsEl, clip)` (`L12100–12170`) | Extend with per-clip dialogue evaluation, `<d>` syntax integrity (`unclosed/mismatched`, empty `<d></d>`, missing `[Language]`), `<d>` leak checks in `overall_soundscape`/`non_diegetic_music`, compound `(S1,S2)` check in `retention_analysis`, and `0`-voice `[audio reference]` check in `summary`. |
| `renderKcDraft()` (`L12362–12865`) | Render visible per-clip Dialogue toggle/badge on every Draft Clip Card (locked ON when clip has `voice_references`), mutating `clip.dialogue_mode`, re-syncing `kcState.draft.dialogue_mode`, and refreshing guard chips + Approve bar without touching sibling clips or channel defaults. |
| `loadKnightcoreChannel()` (`L12879–13085`) | Sync `kcState.customClip.dialogueMode` on channel switch (`isChannelChange`) or when `!kcState.customClip.dialogueTouched` so asset/set/voice uploads & tab switches never wipe an operator-toggled pre-compile setting. |
| `rerollKcClip(clipIndex, btnEl)` (`L13575–13602`) | Transmit `dialogue_mode: effectiveKcDialogueMode(targetClip)` in `POST /reroll-clip` payload. |
| `POST /api/channels/<cid>/clips/compile` (`L18636–18683`) | Pass raw `body["dialogue_mode"]` (when key present and not `None`) through strict validation without `str(... or ...)` coercion. |

### 3.5 Verified Reuse-Untouched Downstream Subsystems
- **`platodoom/gemini_compiler.py` (`L640–705`, `compile_website_custom_scene_submission`):** Calls `compile_single_custom_clip(..., dialogue_mode=dialogue_mode)` and `validate_episode_manifest`. Automatically inherits per-clip `dialogue_mode` persistence and strict validation.
- **`platodoom/batch_queue.py` (`L850–930`, `enqueue_episode_job`):** Calls `store.publish_episode_manifest(channel_id, manifest)` and stores only `manifest_object_path` (`channels/<cid>/episodes/<ep_id>/episode.json`) in `queue/episodes/<job_id>.json`. Preserves per-clip `dialogue_mode` with zero changes.
- **`platodoom/films_colab.py` (`L1210–1370`, `_align_manifest_for_target_profile` & `stage_episode_colab_notebook`):** Deep-copies manifest, modifies only `r34l1sm` trigger tokens for `render_profile`, and calls `store.publish_episode_manifest`. Preserves per-clip `dialogue_mode` with zero changes.
- **`notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, etc.):** Grep confirmed **0** occurrences of `dialogue_mode`, `spoken_dialogue`, `spoken_word_count`, `non_verbal_only`, or `dialogue_allowed`. Zero notebook edits needed.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/channels.py`
- **Add canonical helpers (reused by `channels.py`, `episode_compiler.py`, `films.py`):**
  - `validate_dialogue_mode(raw: Any, *, field_label: str = "dialogue_mode", allow_none: bool = False, default: str = "non_verbal_only") -> str`: strictly rejects booleans, ints, non-strings, and unrecognized strings with `FilmsValidationError("INVALID_DIALOGUE_MODE", ..., status_code=400)` listing `VALID_DIALOGUE_MODES`.
  - `resolve_effective_clip_dialogue_mode(clip: Mapping[str, Any], *, episode_dialogue_mode: str = "non_verbal_only") -> str`: deterministic 3-tier precedence (`voice_references` -> `"dialogue_allowed"` > explicit `clip["dialogue_mode"]` > `episode_dialogue_mode`).
  - `extract_dialogue_blocks(text: str) -> List[str]` and `validate_dialogue_tags_syntax(prompt_or_sections, *, clip_index: Optional[int] = None)`: enforces balanced `<d>`/`</d>` tags (zero unclosed, mismatched, or nested tags), non-empty content, required leading `[Language]` bracket (e.g. `[English]`, `[Spanish]`, `[Japanese]`) plus non-empty spoken text after the bracket, failing fast with `FilmsValidationError("INVALID_DIALOGUE_SYNTAX", ..., status_code=400)`.
- **Update `_SPEAKER_ID_RE` (`L1584`):** match both single `(S1)` and compound `(S1,S2)` / `(S1, S2)` speaker IDs.
- **Update `count_spoken_words` (`L4719`):** support Unicode Latin accented words and CJK/non-Latin scripts cleanly after stripping `[Language]` brackets and stage cues.
- **Update `format_ref2va_prompt` (`L2017–2544`):**
  - Strip stray decorative whitespace inside `<d>...</d>` alongside terminal punctuation normalization (preserving exact words & language).
  - Strip compound `(S1,S2)` as well as `(S1)` from `retention_analysis:`.
  - Strip accidental `<d>...</d>` tags leaked into `overall_soundscape:`.
- **Update `validate_ref2va_prompt` (`L2546–2864`):**
  - Validate `dialogue_mode` strictly via `validate_dialogue_mode`.
  - Enforce zero `[...audio reference...]` in `summary:` when `voice_count == 0`.
  - Enforce zero `(Sx)` / `(S1,S2)` in `retention_analysis:`.
  - When effective mode is `"non_verbal_only"` (`voice_count == 0`): reject any `<d>` / `</d>` tag with `SPOKEN_WORDS_EXCEEDED`.
  - When effective mode is `"dialogue_allowed"` (or `voice_count > 0`): run `validate_dialogue_tags_syntax` on `detailed_description:`, reject `<d>` / `</d>` in `overall_soundscape:` or `non_diegetic_music:` with `INVALID_DIALOGUE_SYNTAX` (and reject any stray `<d>` in `subject_definitions:` / `retention_analysis:`).
- **Update `validate_episode_manifest` (`L4743–5355`):**
  - Validate top-level `manifest.get("dialogue_mode")` via `validate_dialogue_mode` (`INVALID_DIALOGUE_MODE`).
  - Remove the premature episode-wide `has_any_voice_refs` override at `L4903` BEFORE the per-clip loop!
  - Inside the per-clip loop (`L4920–5210`): validate optional `raw_clip.get("dialogue_mode")` via `validate_dialogue_mode(allow_none=True)`; compute `clip_dialogue_mode = resolve_effective_clip_dialogue_mode(raw_clip_with_norm_voices, episode_dialogue_mode=raw_episode_dialogue_mode)`.
  - Enforce `SPOKEN_WORDS_EXCEEDED` strictly per clip (`clip_dialogue_mode == "non_verbal_only" and not norm_voice_refs`) and pass `dialogue_mode=clip_dialogue_mode` into `validate_ref2va_prompt` (and validate `<d>` syntax on flat prompts too).
  - Persist `"dialogue_mode": clip_dialogue_mode` on `clip_out`.
  - Compute final `out_ep["dialogue_mode"] = "dialogue_allowed" if any(c["dialogue_mode"] == "dialogue_allowed" for c in normalized_clips) else "non_verbal_only"`.
- **Upstream Callers / Downstream Consumers of `channels.py`:** `episode_compiler.py` (`_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`, `reroll_single_clip`, `compile_single_custom_clip`), `gemini_compiler.py` (`compile_website_custom_scene_submission`), `channels.py` (`ChannelGCSStore.publish_episode_manifest`, `ChannelDriveStore.publish_episode_manifest`, `save_channel_preferences`, `build_default_channel_manifest`), `batch_queue.py` (`enqueue_episode_job`), `films_colab.py` (`stage_episode_colab_notebook`), `films.py` (`POST /clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish`, `/settings`).

### 4.2 `platodoom/visual_styles.py` (or `platodoom/channels.py`)
- **Add `condition_aesthetics_markdown_for_dialogue(aesthetics_md: str, dialogue_mode: str) -> str`:**
  - When `dialogue_mode == "non_verbal_only"`: return `aesthetics_md` byte-for-byte unchanged.
  - When `dialogue_mode == "dialogue_allowed"`: neutralize/strip contradictory non-verbal / zero-dialogue clauses (e.g., *"with zero spoken dialogue required"*, *"zero spoken dialogue"*, *"no spoken dialogue"*, *"non-verbal only"*, *"no dialogue"*) while preserving look, motion/physics, and ambient/foley sound DNA intact, and append an explicit active dialogue override line so the LLM never falls back to silent mime.
- **Callers:** `episode_compiler.py` (`_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`, `compile_single_custom_clip`).

### 4.3 `platodoom/episode_compiler.py`
- **Update `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L107–140`):** embed concise verbatim-aligned MiniMax-H3 dialogue rules from FS-031 §2 (all 6 headers English, original language only inside `<d>`, `<Subject N> (Sx)` + compound `(S1,S2)`, sequential `(S1)`/`(S2)` order only for actual speakers, first-appearance voice description outside `<d>`, `<Audio j>` binding when attached, `says in an off-screen voiceover:` + closed-lips clause, post-speech mouth closure, `<scenetrans>`/`<cutoff>`, `<d>[Language] ...</d>` clean terminal punctuation, zero `(Sx)` in `retention_analysis`, zero `<d>` in `overall_soundscape` / `non_diegetic_music`).
- **Add unified `_build_dialogue_instructions(dialogue_mode, voice_items, *, num_frames=124)` helper:** replaces the 1-line stubs at `L1416`, `L1600`, and `L3824`, giving full official instructions for voice-ref-free dialogue, voice-ref-bound dialogue, and mixed-speaker scenes (1 speaker with `<Audio 1>` + 1 speaker without voice ref), plus clip-duration pacing guidance (`56f`–`124f`).
- **Update `_extract_channel_toggles` (`L1017`):** call `validate_dialogue_mode` on explicit `request["dialogue_mode"]` (fail fast `INVALID_DIALOGUE_MODE`).
- **Update `_build_clip_ref2va_prompt` (`L2076–2285`):**
  - Accept `verbatim: bool = False`. When `verbatim=True` and `eff_dialogue_mode == "non_verbal_only"` and not `active_voices`, if `<d>` / `</d>` is present in the user's verbatim text, raise `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", ...)` instructing the operator to enable per-clip Dialogue ON (never silently delete user-authored `<d>`).
  - Extract `spoken_dialogue` and `spoken_word_count` deterministically from the assembled/validated `detailed_description` `<d>...</d>` blocks (after punctuation normalization).
- **Update `compile_single_custom_clip` (`L3564–3956`):**
  - Strictly validate `dialogue_mode` via `validate_dialogue_mode` (`INVALID_DIALOGUE_MODE`).
  - Resolve `eff_dialogue = "dialogue_allowed" if bound_voices else validated_dialogue_mode`.
  - Pass `verbatim=True` to `_build_clip_ref2va_prompt` on Verbatim path; persist `"dialogue_mode": eff_dialogue` on returned `clip_dict` in BOTH Verbatim and LLM paths.
  - Condition `eff_aesthetics` via `condition_aesthetics_markdown_for_dialogue(eff_aesthetics, eff_dialogue)` and inject `_build_dialogue_instructions(eff_dialogue, bound_voices, num_frames=c_frames)` across all 3 backends (`agy-local`, `gemini`, `qwen3.8-27b`).
- **Update `_build_episode_compiler_prompt`, `_validate_and_hydrate_compiled_clips`, `compile_verbatim_episode`, `compile_episode_prompts`:**
  - Condition aesthetics per `dialogue_mode`, inject `_build_dialogue_instructions`, persist `"dialogue_mode"` on every hydrated clip, and summarize episode-level `dialogue_mode` across all clips.
- **Update `_build_reroll_compiler_prompt` & `reroll_single_clip` (`L1515, L3120`):**
  - Strictly validate optional `request["dialogue_mode"]` (`INVALID_DIALOGUE_MODE`).
  - Resolve target clip `eff_clip_dialogue_mode`: `"dialogue_allowed"` if `existing_clip_voices` else (`request["dialogue_mode"]` if explicitly provided else `existing_clip.get("dialogue_mode")` else `validated_draft["dialogue_mode"]`).
  - Pass `eff_clip_dialogue_mode` into `_build_reroll_compiler_prompt` (which conditions aesthetics + injects `_build_dialogue_instructions`) and `_build_clip_ref2va_prompt` (passing `verbatim=not level2_enabled`).
  - Persist `"dialogue_mode": eff_clip_dialogue_mode` on `new_clip`, preserve all sibling clips byte-for-byte, and re-summarize `updated_draft["dialogue_mode"]` across all clips before `validate_episode_manifest`.

### 4.4 `platodoom/films.py`
- **Python HTTP Route (`L18636–18683`, `POST /api/channels/<cid>/clips/compile`):**
  - Replace `dialogue_mode=str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only")` with raw key-presence pass-through: `body["dialogue_mode"] if ("dialogue_mode" in body and body["dialogue_mode"] is not None) else prefs_curr.get("dialogue_mode", "non_verbal_only")` so invalid types (`True`, `False`, `123`, `""`, `"talk"`) trigger HTTP 400 `INVALID_DIALOGUE_MODE`.
  - Also verify `POST /api/channels/<cid>/settings` (`save_channel_preferences` in `channels.py:3877`) validates `dialogue_mode` cleanly (consider keeping `INVALID_DIALOGUE_MODE` consistent across all API endpoints).
- **Studio UI HTML (`L6415–6436`):**
  - Add per-clip Dialogue toggle inside `#kcCustomClipComposer > .cc-controls-row > .ctrl-group` (e.g., `#ccDialogueLabel` + `<input id="ccDialogueCheck" type="checkbox">` + `<span id="ccDialogueLabelText">Dialogue OFF</span>`).
- **Studio UI JS (`L9120–14420`):**
  - Extend `kcState.customClip` (`L9120`) with `dialogueMode: "non_verbal_only"`, `dialogueTouched: false`.
  - Refactor `effectiveKcDialogueMode(clip = null)` (`L9231`) and add `getCustomClipEffectiveDialogueMode()` + `syncKcDraftDialogueMode()`:
    - For a clip: `clip.voice_references?.length > 0` -> `"dialogue_allowed"`, else `clip.dialogue_mode` if valid, else `kcState.draft?.dialogue_mode || kcState.dialogueMode || "non_verbal_only"` (NEVER let another clip's voice force a silent clip ON).
    - For episode summary (`clip == null`): summarize `kcState.draft.clips` counts (`onCount`, `totalCount`, `mixed`, `allOn`, `allOff`).
  - Update `renderCustomClipComposer()` (`L9510`): disable/lock `#ccDialogueCheck` checked with `"Dialogue ON (Auto via Voice)"` when `cc.voiceRefs.length > 0`; unlock and restore `cc.dialogueMode === "dialogue_allowed"` when `cc.voiceRefs.length === 0`.
  - Wire `#ccDialogueCheck` change listener (`L13765`): sets `kcState.customClip.dialogueMode` and `kcState.customClip.dialogueTouched = true` — NEVER mutates `kcState.dialogueMode` or calls `/settings`.
  - Update `compileAndAddCustomClip()` (`L9915, L9940, L9990, L9996`): send `getCustomClipEffectiveDialogueMode()`, sync `kcState.draft.dialogue_mode` via `syncKcDraftDialogueMode()`, and reset `cc.dialogueMode = kcState.dialogueMode; cc.dialogueTouched = false;` cleanly after adding the clip.
  - Update `loadKnightcoreChannel()` (`L12997–13085`): initialize `cc.dialogueMode = kcState.dialogueMode` on channel switch (`isChannelChange`) or if `!cc.dialogueTouched`, preserving an operator-toggled pre-compile checkbox across asset/set/voice uploads and tab switches.
  - Update `renderKcDraft()` (`L12490–12680`): add visible per-clip Dialogue toggle/badge on each Draft Clip Card (locked ON if `clip.voice_references.length > 0`, otherwise toggleable between `"dialogue_allowed"` and `"non_verbal_only"`), updating `clip.dialogue_mode`, calling `syncKcDraftDialogueMode()`, `updateClipGuardChips(guards, clip)`, and `updateKcApproveBar()`.
  - Update `checkRef2vaTechnicalGuards(clip)` (`L11983`) & `updateClipGuardChips(guardsEl, clip)` (`L12100`): enforce `<d>` balance/non-empty/`[Language]` syntax, zero `<d>` in `overall_soundscape:`/`non_diegetic_music:`, compound `(S1,S2)` ban in `retention_analysis:`, zero `[audio reference]` in `summary:` when `M === 0`, and per-clip `Dialogue ON (Voice)` / `Dialogue ON` / `Dialogue OFF` badges.
  - Update `updateKcApproveBar()` (`L10226`): display `Dialogue: Mixed (X/N clips ON)` when mixed, `Dialogue ON (Auto via Voice)` / `Dialogue ON` when all ON, `Dialogue OFF` when all OFF.
  - Update `rerollKcClip(clipIndex, btnEl)` (`L13575`): pass `dialogue_mode: effectiveKcDialogueMode(targetClip)` in the JSON payload.
  - Update `removeKcDraftClip`, voice detach (`L12664`), and voice attach (`L12839`) to call `syncKcDraftDialogueMode()`.

### 4.5 Verification & Test Suite Targets
- Existing suites to preserve 100% passing:
  - `tests/test_fs028_visual_styles_and_zero_lora.py`
  - `tests/test_fs030_visual_retention_controls.py`
  - `tests/test_batch_architecture_and_ui.py` (includes rendered Studio JS `node --check` V8 syntax verification & bundle parity)
  - `tests/test_batch_storage_and_compiler.py`
- New FS-031 verification test suite (e.g., `tests/test_fs031_per_clip_dialogue_controls.py`) should follow the live `FilmsLocalServer` + `_FakeGCSClient` + `node --check` + headless browser E2E patterns already established in `tests/test_fs028_visual_styles_and_zero_lora.py` and `tests/test_fs030_visual_retention_controls.py`.
