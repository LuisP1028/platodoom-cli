# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261224T051418-237-mkg3`)

## FS-031 Governance, Official MiniMax-H3 Dialogue Contract & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-031 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/batch_queue.py` / `platodoom/films_colab.py` if needed, manifest sync across `platodoom/bundle.py` & `bin/platodoom.mjs` if any new module is introduced, and comprehensive tests).
- **Mandatory FS-031 Functional & Operational Contracts (§2–§6):**
  1. **Per-Clip Dialogue Precedence & Channel Default Isolation (§3.1–§3.2):** Resolve every clip's effective `dialogue_mode` deterministically: (1) `>= 1` attached `<Audio 1..3>` voice ref -> unconditionally `dialogue_allowed` (`Auto via Voice`); (2) explicit per-clip override (`dialogue_allowed` or `non_verbal_only`); (3) fallback to episode / channel default (`non_verbal_only` on `knightcore`). Expose a per-clip Dialogue toggle inside `{Custom Clip Builder}` initialized to the active channel's saved default, auto-locked ON when voice refs are attached (restoring prior toggle state if detached), preserved across uploads/tab switches before compile, reset cleanly to the channel default after adding a clip (zero cross-clip carry-over), and producing `0` mutations to `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json`.
  2. **Mixed-Clip Episode Validation, Persistence, Draft Cards & Re-Roll (§3.3):** Persist `dialogue_mode` on every clip in `episode.json` while staying `100%` backward-compatible with legacy pre-FS-031 manifests lacking per-clip `dialogue_mode`. Validate every clip in `validate_episode_manifest` strictly against that clip's own effective `dialogue_mode` so mixed silent + talking episodes (with `0` voice refs or `<Audio 1..3>`) publish cleanly while still rejecting stray `<d>` tags on any `non_verbal_only` sibling clip (`HTTP 400 SPOKEN_WORDS_EXCEEDED`). Display per-clip dialogue state (`Dialogue ON`, `Dialogue ON (Voice)`, `Dialogue OFF`) and an optional per-clip toggle prior to Re-Roll on every draft clip card, evaluate live client guard chips strictly per clip, preserve/honor per-clip `dialogue_mode` on Single-Clip Re-Roll, and display truthful `Mixed (M/N clips ON)` status on the Approve / Publish bar.
  3. **Verbatim Official MiniMax-H3 Dialogue Prompt Conditioning & Channel Guide Override (§2 & §3.4):** Condition the single-call LLM (`1` call only across Episode Compile, Custom Clip Builder, and Single-Clip Re-Roll, across all 3 backends `agy-local`, warm `qwen3.8-27b`, and `gemini`) directly on MiniMax-H3's verbatim official rules from FS-031 §2: sequential speaker IDs `(S1)`, `(S2)` only on speaking characters (`<Subject N> (Sx)`, compound `(S1,S2)` for simultaneous speech, `off-screen` when off-screen, zero `(Sx)` in `retention_analysis:`); first-appearance voice description right outside `<d>` (age/gender, pitch/timbre, tone, pace, accent) whenever a speaker has no `<Audio N>` clip; `<d>[Language] ...</d>` wrapping only language tag + spoken words ending in `.`, `?`, or `!` before `</d>` (keeping delivery/action outside `<d>`); post-speech lip-closure cue and official `says in an off-screen voiceover:` + closed-lips cue for voiceovers; `<scenetrans>` / `<cutoff>` continuity markers; clip-duration pacing; and zero `<d>` duplication in `overall_soundscape:` / `non_diegetic_music:`. When a clip has `dialogue_allowed`, condition out contradictory non-verbal channel guide clauses (such as `knightcore`'s `'zero spoken dialogue required'`) at the LLM input boundary without mutating saved `aesthetics.md` / GCS.
  4. **Deterministic Post-Assembly Normalization, Fail-Fast Validation & Verbatim Parity (§3.4 & §5):** Deterministically normalize `<d>...</d>` terminal punctuation, strip stray `(Sx)` from `retention_analysis:`, strip accidental `<d>` from `overall_soundscape:`, and accurately populate `spoken_dialogue` and `spoken_word_count`. Fail fast with actionable HTTP `400` errors on invalid `dialogue_mode` (`INVALID_DIALOGUE_MODE`), malformed/unclosed `<d>` or missing `[Language]` bracket (`INVALID_DIALOGUE_SYNTAX`), out-of-range `<Audio N>` (`0` voice refs MUST use `[reference generation]` without `+ audio reference`), and `<d>` on `non_verbal_only` clips (`SPOKEN_WORDS_EXCEEDED`) — including Verbatim silent clips containing `<d>` (never silently deleting user-typed Verbatim dialogue). Preserve `<= 10 ms/clip` Verbatim latency and zero brittle prose/word-count blacklists.
  5. **FS-028 + FS-030 Composition:** Ensure stylized visual style (e.g., `Low-Poly PS2 3D CG` Base Zero-LoRA) + FS-030 manual per-image visual retention modes + FS-031 per-clip `Dialogue ON` compose cleanly together on the same clip with zero conflicts.
- **Runtime Verification Hygiene:** Verify cold import/boot (`<= 500 ms`), `<= 10 ms` Verbatim latency, comprehensive unit/HTTP tests across all 3 compiler entrypoints + all 3 backends + Verbatim + mixed silent/talking episodes + legacy compatibility + HTTP 400 fail-fast cases + FS-028/FS-030 non-regression + `node --check` JS syntax, AND boot a real isolated local `FilmsLocalServer` to verify the full mixed-episode + per-clip Dialogue toggle + voice auto-lock + Re-Roll + PS2 stylization flow via scoped `playwright` MCP (`0` JS console errors). Close the browser and stop any temp server cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection:** Zero edits to `notebooks/*.ipynb`, `platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..030*.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_031.md`
- Refined Specification & Codebase Map: `wayfinder/20261224T051418-237-mkg3/refined-specification.md`, `wayfinder/20261224T051418-237-mkg3/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261224T051418-237-mkg3/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-031 (`Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract`)

**Run ID:** `20261224T051418-237-mkg3`  
**Owner:** `architecture-planner` (Sole Stage 2 Unified Planner)  
**Target Specification:** [functional_specification_031.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/functional_specification_031.md) (building on FS-028 & FS-030)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Codebase Discovery Anchor:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/wayfinder/20261224T051418-237-mkg3/codebase-map.md)

---

## 1. Executive Architectural Overview, Operational Budgets & Scope Lock

### 1.1 Architectural Design Goals
FS-031 resolves four verified root causes across `platodoom films` by shifting dialogue control from an episode-wide/channel-wide monolith to a **per-clip deterministic state model** while enforcing **MiniMax-H3's verbatim official Ref2VA + Base dialogue contract** across all three compiler entrypoints (`{Custom Clip Builder}`, Multi-Clip Episode Compile, Single-Clip Re-Roll) and all three LLM backends (`agy-local`, warm `qwen3.8-27b`, `gemini`), plus Verbatim (`0` LLM calls):

1. **Per-Clip Dialogue Precedence Without Channel Mutation:** Every clip resolves its effective `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`) strictly via a 3-tier hierarchy (`attached <Audio 1..3> voice refs` > `explicit clip.dialogue_mode` > `episode/channel default`), persists `clip.dialogue_mode` inside `episode.json`, and NEVER mutates `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json` when toggled per clip.
2. **Mixed-Clip Episode Validation & Legacy Compatibility:** `validate_episode_manifest` validates each clip strictly against that clip's own effective `dialogue_mode` so mixed silent + talking episodes (with `0` voice refs or `<Audio 1..3>`) publish cleanly while still rejecting `<d>` tags injected into any `non_verbal_only` sibling clip (`HTTP 400 SPOKEN_WORDS_EXCEEDED`), and keeping `100%` backward compatibility with pre-FS-031 `episode.json` manifests lacking per-clip `dialogue_mode`.
3. **Source-Level Contradiction Elimination & Verbatim Official MiniMax-H3 Conditioning:** A pure-stdlib dialogue conditioner in `platodoom/visual_styles.py` strips contradictory non-verbal clauses (such as `knightcore`'s *"with zero spoken dialogue required"*) from channel `aesthetics.md` / `aesthetic_vibe` at LLM input time when a clip has `dialogue_allowed` (without mutating disk/GCS), paired with the complete official MiniMax-H3 dialogue syntax contract in `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` and a unified `_build_dialogue_instructions(...)` builder.
4. **Thin Structural Normalization & Fail-Fast Technical Guards:** Deterministic post-assembly normalization (terminal punctuation & spacing inside valid `<d>[Language] ...</d>`, compound `(S1,S2)` stripping in `retention_analysis:`, leaked `<d>` stripping in `overall_soundscape:` and auto-derived `summary:`, Unicode/CJK-safe `spoken_word_count`) combined with strict fail-fast HTTP `400` validation (`INVALID_DIALOGUE_MODE`, `INVALID_DIALOGUE_SYNTAX`, `SPOKEN_WORDS_EXCEEDED`, `INVALID_AUDIO_SLOT`, `INVALID_REF2VA_SCHEMA`) — including fail-fast on Verbatim silent clips containing `<d>` rather than silently deleting user-authored speech.

### 1.2 Empirically Grounded Operational Budgets
| Budget Dimension | Measured Baseline / Constraint | Architectural Guarantee |
|---|---|---|
| **Cold Import / Boot Latency** | Measured baseline across `visual_styles`, `channels`, `episode_compiler`, `films`: **`404.54 ms`** (budget: **`<= 500 ms`**) | Strictly pure Python stdlib (`re`, `typing`, `copy`) additions inside the 4 existing modules. **Zero** new third-party dependencies, **zero** eager imports, **zero** new Python files. |
| **Bundle Manifest Parity** | Verified **`177`** tracked files in both `platodoom/bundle.py` and `bin/platodoom.mjs` (`0` drift) | All production edits stay strictly inside existing bundled modules (`visual_styles.py`, `channels.py`, `episode_compiler.py`, `films.py`), preserving `177`-entry parity with **0** bundle manifest edits required. |
| **LLM Call Count** | Strictly **`1`** call per single-clip compile, episode compile, or single-clip re-roll | All official MiniMax-H3 dialogue instructions and conditioned aesthetics are injected into the single existing prompt call across `agy-local`, warm `qwen3.8-27b`, and `gemini`. **Zero** extra critic/rewrite hops. |
| **Verbatim Assembly Latency** | **`<= 10 ms/clip`** (`0` LLM calls, `0` network calls) | Pure regex/string assembly & validation on both `dialogue_allowed` and `non_verbal_only` Verbatim paths (`O(len(prompt))`). |
| **GCS Network Overhead** | **`0`** added GCS RPCs | Per-clip `dialogue_mode` persists inline inside each entry of `episode.json["clips"]`. |
| **Channel Default Isolation** | **`0`** writes to `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json` on per-clip toggle | Per-clip Studio toggles mutate only `kcState.customClip` / `kcState.draft.clips[i]` and NEVER call `POST /api/channels/<cid>/settings`. |
| **Studio SPA JS Integrity** | **`0`** syntax errors (`node --check`), **`0`** uncaught browser errors | Every JS edit is validated by V8 `node --check` on rendered Studio HTML + live Playwright E2E against isolated `FilmsLocalServer`. |

### 1.3 Strict Scope Boundaries & Protected Files (Zero Edits)
Stage 3 (`architecture-implementer`) owns edits strictly inside:
- [platodoom/visual_styles.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/platodoom/visual_styles.py)
- [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/platodoom/channels.py)
- [platodoom/episode_compiler.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/platodoom/episode_compiler.py)
- [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T051418-237-mkg3/platodoom/films.py)
- New test file: `tests/test_fs031_per_clip_dialogue_controls.py`

**Verified Reuse-Untouched & Protected Out-of-Scope Files (DO NOT MODIFY):**
- `notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, etc. — empirically verified `0` occurrences of `dialogue_mode` / `spoken_dialogue`; notebooks pass each clip's 6-section `prompt` directly into MiniMax-H3)
- `platodoom/batch_queue.py` (`enqueue_episode_job` delegates to `publish_episode_manifest` and stores `manifest_object_path` only)
- `platodoom/films_colab.py` (`stage_episode_colab_notebook` deep-copies manifest, aligns only `r34l1sm`, and calls `publish_episode_manifest`)
- `platodoom/gemini_compiler.py` (`compile_website_custom_scene_submission` delegates directly to `compile_single_custom_clip` and `validate_episode_manifest`, automatically inheriting per-clip `dialogue_mode` persistence and strict validation)
- `platodoom/bundle.py` & `bin/platodoom.mjs` (unchanged since zero new runtime modules are added)
- `platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/`

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 End-to-End Runtime Dataflow
```mermaid
flowchart TD
    subgraph UI["Studio SPA UI (platodoom/films.py)"]
        CH_DEF["Channel Saved Default\nkcState.dialogueMode\n(knightcore = non_verbal_only)"]
        CC_UI["Custom Clip Builder\n#ccDialogueCheck + cc.dialogueMode\n+ cc.dialogueTouched\nAuto-lock ON if cc.voiceRefs.length > 0"]
        DRAFT_UI["Draft Clip Cards\nPer-clip toggle + Live Guard Chips\n+ Re-Roll Clip button"]
        APPROVE_UI["Approve / Publish Bar\nMixed M/N clips ON | ON | OFF"]
        CH_DEF -->|"init on channel switch\nor !dialogueTouched;\nreset after Add Clip"| CC_UI
        CC_UI -->|"POST /clips/compile\n(per-clip dialogue_mode;\n0 /settings writes)"| API_CLIP
        DRAFT_UI -->|"POST /reroll-clip\n(clip dialogue_mode)"| API_REROLL
        DRAFT_UI -->|"syncKcDraftDialogueMode()"| APPROVE_UI
        APPROVE_UI -->|"POST /episodes/publish\nPOST /batch/enqueue\nPOST /colab/launch"| API_PUB
    end

    subgraph HTTP["FilmsLocalServer Routes (platodoom/films.py)"]
        API_CLIP["POST /api/channels/cid/clips/compile\nRaw dialogue_mode pass-through"]
        API_EP["POST /api/channels/cid/compile\nEpisode / Montage compile"]
        API_REROLL["POST /api/channels/cid/reroll-clip\nTarget clip re-roll"]
        API_PUB["POST /episodes/publish | /batch/enqueue | /colab/launch"]
    end

    subgraph COND["Source-Level Input Conditioning (platodoom/visual_styles.py)"]
        STYLE_COND["condition_aesthetics_markdown_for_style\n(FS-028 live-action look strip if stylized)"]
        DIAL_COND["condition_aesthetics_markdown_for_dialogue\n(FS-031 non-verbal clause strip + active\nDialogue override if dialogue_allowed;\nbyte-for-byte identity if non_verbal_only)"]
        STYLE_COND --> DIAL_COND
    end

    subgraph COMP["Single-Stage Compiler & Thin Wrapper (platodoom/episode_compiler.py)"]
        VALID_IN["Strict Input Gate\nvalidate_dialogue_mode -> HTTP 400\nINVALID_DIALOGUE_MODE on bad input"]
        PROMPT_BLD["MINIMAX_H3_REF2VA_SYSTEM_PROMPT\n+ _build_dialogue_instructions\n(Official §2 rules + duration pacing)"]
        LLM_CALL["Single LLM Call (1 call max)\nagy-local | qwen3.8-27b | gemini"]
        VERB_FAST["Verbatim Fast Path (<= 10 ms)\n0 LLM calls; fail-fast SPOKEN_WORDS_EXCEEDED\nif silent clip contains <d>"]
        CLIP_WRAP["_build_clip_ref2va_prompt\nPersist clip.dialogue_mode,\nspoken_dialogue, spoken_word_count"]
        API_CLIP --> VALID_IN
        API_EP --> VALID_IN
        API_REROLL --> VALID_IN
        VALID_IN -->|"LLM path"| STYLE_COND
        DIAL_COND --> PROMPT_BLD --> LLM_CALL --> CLIP_WRAP
        VALID_IN -->|"Verbatim path"| VERB_FAST --> CLIP_WRAP
    end

    subgraph VAL["Canonical 6-Section Assembler & Manifest Validator (platodoom/channels.py)"]
        FMT["format_ref2va_prompt\nNormalize valid <d>[Lang] ...</d> punct/space\nStrip (S1)/(S1,S2) in retention_analysis\nStrip leaked <d> in soundscape & auto-summary"]
        V_PROMPT["validate_ref2va_prompt\nCheck <d> balance, [Language], section isolation,\nzero-voice [audio reference] ban,\n(S1,S2) ban in retention_analysis,\nSPOKEN_WORDS_EXCEEDED if non_verbal_only"]
        V_MAN["validate_episode_manifest\nPer-clip 3-tier dialogue_mode resolution\nLegacy pre-FS-031 compatibility\nPersist clip.dialogue_mode\nSummarize episode.dialogue_mode"]
        CLIP_WRAP --> FMT --> V_PROMPT
        API_PUB --> V_MAN --> V_PROMPT
    end

    subgraph STORE["Persistence & Downstream Execution (Untouched)"]
        GCS["GCS Single Source of Truth\nchannels/cid/episodes/ep_id/episode.json"]
        BATCH["FIFO Batch Notebook\nqueue/episodes/job.json"]
        COLAB["Direct Studio Notebook\nMiniMax_H3_Episode_Engine.ipynb\nMiniMax_H3_Prompt_Lab_Turbo8.ipynb"]
        V_MAN --> GCS
        GCS --> BATCH
        GCS --> COLAB
    end
```

### 2.2 Per-Clip `dialogue_mode` Precedence & State Machine
Every clip in every layer (`channels.py`, `episode_compiler.py`, `films.py` JS) resolves its effective `dialogue_mode` via the exact same 3-tier deterministic precedence rule (`resolve_effective_clip_dialogue_mode`):

| Tier | Condition | Effective Clip `dialogue_mode` | UI Label | Mutable by Operator? |
|---|---|---|---|---|
| **1 (Highest)** | `len(clip.voice_references) >= 1` (`<Audio 1..3>`) | `"dialogue_allowed"` (unconditional) | `Dialogue ON (Voice)` / `Dialogue ON (Auto via Voice)` | **Locked ON** until all `<Audio>` voice refs are detached |
| **2 (Explicit)** | `0` voice refs AND explicit `clip.dialogue_mode` in `("dialogue_allowed", "non_verbal_only")` | `clip.dialogue_mode` | `Dialogue ON` or `Dialogue OFF` | Yes (per-clip toggle in `{Custom Clip Builder}` or Draft Clip Card) |
| **3 (Fallback)** | `0` voice refs AND `clip.dialogue_mode` omitted / `None` (legacy pre-FS-031 clips) | Parent `episode.dialogue_mode` (or active channel saved default) | Inherits episode/channel default | Yes (toggling sets explicit Tier 2 `clip.dialogue_mode`) |

#### `{Custom Clip Builder}` Pending-Clip Toggle State Machine
```mermaid
stateDiagram-v2
    [*] --> ChannelDefault: "Channel loaded / switched\ncc.dialogueMode = channelDefault\ncc.dialogueTouched = false"
    ChannelDefault --> UserToggled: "Operator toggles #ccDialogueCheck\ncc.dialogueMode = checked ? allowed : non_verbal\ncc.dialogueTouched = true\n(0 /settings writes)"
    UserToggled --> UserToggled: "Asset/Set/Voice upload or Tab switch\n(isChannelChange=false & dialogueTouched=true\n-> preserved intact)"
    ChannelDefault --> LockedVoice: "Attach >= 1 <Voice> ref\n#ccDialogueCheck checked=true disabled=true\n(cc.dialogueMode preserved underneath)"
    UserToggled --> LockedVoice: "Attach >= 1 <Voice> ref\n#ccDialogueCheck checked=true disabled=true\n(cc.dialogueMode preserved underneath)"
    LockedVoice --> ChannelDefault: "Detach last <Voice> ref\nwhen cc.dialogueTouched=false\n(restores channelDefault)"
    LockedVoice --> UserToggled: "Detach last <Voice> ref\nwhen cc.dialogueTouched=true\n(restores prior operator toggle)"
    UserToggled --> ChannelDefault: "Compile & Add Clip succeeds\n(ZERO cross-clip carry-over:\ncc.dialogueMode = channelDefault,\ncc.dialogueTouched = false)"
    LockedVoice --> ChannelDefault: "Compile & Add Clip succeeds\n(voiceRefs cleared,\ncc.dialogueMode = channelDefault,\ncc.dialogueTouched = false)"
```

### 2.3 Episode-Level Summary vs Per-Clip Enforcement (Mixed Episodes & Legacy Compatibility)
A critical architectural invariant separates **input episode fallback** (`raw_episode_dialogue_mode`) from **output episode summary** (`summary_episode_dialogue_mode`) inside `validate_episode_manifest`:
1. Parse & strictly validate `raw_episode_dialogue_mode = validate_dialogue_mode(manifest.get("dialogue_mode"), field_label="episode dialogue_mode", default="non_verbal_only")` (rejecting non-strings, booleans, ints, empty strings, and unrecognized values with `HTTP 400 INVALID_DIALOGUE_MODE`).
2. **Do NOT upgrade `raw_episode_dialogue_mode` globally** when one clip has voice refs (removing the legacy bug at `platodoom/channels.py:4903–4904`).
3. Inside the per-clip loop (`expected_idx = 1..clip_count`):
   - Strictly validate optional `raw_clip.get("dialogue_mode")` via `validate_dialogue_mode(..., field_label=f"Clip {expected_idx} dialogue_mode", allow_none=True)`.
   - Compute `clip_dialogue_mode = resolve_effective_clip_dialogue_mode({"dialogue_mode": explicit_clip_dm, "voice_references": norm_voice_refs}, episode_dialogue_mode=raw_episode_dialogue_mode)`.
   - Validate `<d>` / spoken words strictly against `clip_dialogue_mode`:
     - If `clip_dialogue_mode == "non_verbal_only"` (which implies `len(norm_voice_refs) == 0`): reject ANY `<d>`/`</d>` tag or `effective_words > 0` with `HTTP 400 SPOKEN_WORDS_EXCEEDED` naming `Clip {expected_idx}`.
     - If `clip_dialogue_mode == "dialogue_allowed"`: run `validate_ref2va_prompt(..., dialogue_mode="dialogue_allowed")` (or flat-prompt `validate_dialogue_tags_syntax` if legacy flat prompt) enforcing balanced `<d>`/`</d>`, leading `[Language]` bracket + non-empty speech, zero `<d>` outside `detailed_description:`, zero `(Sx)`/`(S1,S2)` in `retention_analysis:`, and zero `[...audio reference...]` / `<Audio N>` when `voice_count == 0`.
   - Sync `spoken_dialogue` & `spoken_word_count`: when `clip_dialogue_mode == "dialogue_allowed"` and `<d>...</d>` blocks exist in `detailed_description:` (or flat prompt), extract them verbatim via `extract_dialogue_blocks(...)` and compute `count_spoken_words(spoken_dialogue)` so manual textarea edits stay 100% truthful on publish.
   - Persist `"dialogue_mode": clip_dialogue_mode` on `clip_out`.
4. After validating all clips, compute episode-level summary:
   ```python
   summary_episode_dialogue_mode = (
       "dialogue_allowed"
       if any(c["dialogue_mode"] == "dialogue_allowed" for c in normalized_clips)
       else "non_verbal_only"
   )
   ```
   and persist `"dialogue_mode": summary_episode_dialogue_mode` on `out_ep`.

**Why this guarantees 100% legacy + mixed-episode correctness:**
- **Legacy silent episode (pre-FS-031, no per-clip `dialogue_mode`, 0 voices):** Every clip inherits `raw_episode_dialogue_mode == "non_verbal_only"`, remains protected, and persists `"dialogue_mode": "non_verbal_only"`.
- **Legacy talking/voice episode (pre-FS-031, `manifest["dialogue_mode"] == "dialogue_allowed"`, no per-clip `dialogue_mode`):** Every clip inherits `"dialogue_allowed"` and validates cleanly.
- **Mixed FS-031 episode (Clip 1 `non_verbal_only`, Clip 2 `dialogue_allowed` with 0 voices, Clip 3 `dialogue_allowed` with `<Audio 1>`):** Even after publishing (`out_ep["dialogue_mode"] == "dialogue_allowed"`), re-validating or re-publishing the manifest reads Clip 1's explicit `"dialogue_mode": "non_verbal_only"` (Tier 2 beats Tier 3!), so injecting `<d>` into Clip 1 STILL fails fast with `HTTP 400 SPOKEN_WORDS_EXCEEDED` naming Clip 1!

### 2.4 Mapping Verbatim Official MiniMax-H3 Dialogue Contract (§2) to Enforcement Layers
| Official MiniMax-H3 Rule (FS-031 §2.1 & §2.2) | System Prompt | User Prompt Builder | Thin Wrapper (`format_ref2va_prompt`) | Validator (`validate_ref2va_prompt`) | Client Guard Chips (`films.py` JS) |
|---|---|---|---|---|---|
| Write all 6 sections in English; original language only inside `<d>` & visible scene text | Instructed explicitly | Reinforced | Preserves non-English inside `<d>` verbatim | Accepts any valid `[Language]` bracket; Unicode/CJK word counter | Accepts any valid `[Language]` bracket |
| Sequential `(S1)`, `(S2)` strictly in order of actual vocal events; zero `(Sx)` on silent chars | Instructed explicitly | Reinforced with examples | Preserves `(S1)`/`(S2)` in `detailed_description` | — (creative sequencing) | — |
| Compound `(S1,S2)` for simultaneous speech/singing | Instructed explicitly | Reinforced | Preserved in `detailed_description`; stripped in `retention_analysis` | Banned in `retention_analysis` | Banned in `retention_analysis` |
| Visual speaker format `<Subject N> (Sx)` (+ `off-screen` when off-screen) | Instructed explicitly | Reinforced | Preserves `<Subject N> (Sx)` | `<Subject N>` range `1..K` | `<Subject N>` range `1..K` |
| First-appearance voice description outside `<d>` for voice-ref-free speakers (including secondary speaker in voice-attached clip per §7 `[Shot 2]`) | Instructed explicitly | Reinforced for both 0-voice & mixed-speaker clips | Preserves prose outside `<d>` | Never requires `<Audio 2>` for second speaker `(S2)` | Never requires `<Audio 2>` for `(S2)` |
| `<Audio j>` binds to `<Subject N> (Sx)` / narrator `(Sx)` reusing global speaker order; `summary:` uses `[reference generation + audio reference]` iff `M >= 1` else `[reference generation]` | Instructed explicitly | Explicit role templates for `subject` & `narrator` | Exact task prefix `[reference generation]` vs `[reference generation + audio reference]`; `<Audio j>: reference - ...` | Exact `<Audio 1..M>` bijection; **bans** `[audio reference]` & `<Audio N>` when `M == 0`; **bans** `fully_copy` / `partially_copy` | Flags out-of-range `<Audio N>`, ghost `<Audio>`, missing OR spurious `[audio reference]`, `fully_copy`/`partially_copy` |
| `<d>[Language] ...</d>`: only `[Language]` + spoken words ending in `.`, `?`, `!` before `</d>`; clean decorative punctuation/tildes/bullets; `[unclear]` for unintelligible spans | Instructed explicitly | Reinforced + clip-frame pacing guidance (`56f`–`124f`) | Normalizes decorative whitespace/tildes/bullets & terminal `.`/`?`/`!` on **valid** `<d>[Language] ...</d>` blocks ONLY (never silently repairs missing `[Language]` or unclosed tags) | Fail-fast `INVALID_DIALOGUE_SYNTAX` on unclosed/mismatched/nested `<d>`, empty `<d></d>`, missing/invalid `[Language]`, empty speech after `[Language]` | Live red guard chip `Dialogue Syntax: ...` for unclosed/mismatched/empty/missing `[Language]` |
| Post-speech lip-closure cue & exact `says in an off-screen voiceover: <d>[Language] ...</d>` + closed-lips cue | Instructed explicitly | Reinforced | Preserved verbatim (`films.py` fallback voice attach also aligned to exact phrase) | — (zero brittle prose blacklists) | — |
| `<scenetrans>` + continuity phrases across cuts; `<cutoff>` when truncated at end | Instructed explicitly | Reinforced | Preserved verbatim | — | — |
| Zero `(Sx)` / `(S1,S2)` in `retention_analysis:` | Instructed explicitly | Reinforced | Deterministically strips single & compound `(S1,S2)` from `retention_analysis:` | Rejects single & compound `(S1,S2)` in `retention_analysis:` (`INVALID_REF2VA_SCHEMA`) | Live red guard chip even when `M == 0` |
| Zero `<d>` duplication in `overall_soundscape:` / `non_diegetic_music:` (and `summary:`) | Instructed explicitly | Reinforced | Deterministically strips leaked `<d>` from `overall_soundscape:` and auto-derived `summary:` | Rejects `<d>`/`</d>` in `overall_soundscape:`, `non_diegetic_music:`, `summary:`, `subject_definitions:`, `retention_analysis:` (`INVALID_DIALOGUE_SYNTAX`) | Live red guard chip when `<d>` appears outside `detailed_description:` |

### 2.5 FS-028 + FS-030 + FS-031 Three-Way Composition Invariant
When a single clip combines **Stylized Visual Style** (FS-028, e.g., `Low-Poly PS2 3D CG` Base Zero-LoRA `r34l1sm` OFF) + **Manual Per-Image Visual Retention Modes** (FS-030, e.g., `<Subject 1>` pinned `partially_preserved`, `<Subject 2>` pinned `attribute_transfer`) + **Per-Clip Dialogue ON** (FS-031, `0` voices or `<Audio 1..3>`):
1. **Aesthetics conditioning runs strictly in order:** `condition_aesthetics_markdown_for_style(raw_md, eff_visual_style)` -> `condition_aesthetics_markdown_for_dialogue(styled_md, eff_dialogue_mode)`. Both active override bullets (`- **Visual Style (Active Override):** ...` and `- **Dialogue (Active Clip Override):** ...`) coexist cleanly without mutating saved `aesthetics.md`.
2. **Retention lock & speaker ban coexist cleanly:** `retention_analysis:` stamps every visual slot's FS-030 `locked_marker` + `- <explanation>` with ZERO `(Sx)` / `(S1,S2)` tokens, while `<Audio j>` lines use `reference - ...` untouched.
3. **Render profile & dialogue prefix compose cleanly:** `summary:` emits `[reference generation]` (or `[reference generation + audio reference]` when voices attached) with ZERO `r34l1sm` token under Base Zero-LoRA / Turbo, `detailed_description:` opens with the dedicated PS2 low-poly `style_opening` line immediately above `[Shot 1]`, and `[Shot 1]` contains official `<Subject N> (Sx)` + voice description + `<d>[Language] ...</d>`.

---

## 3. Discrete Modules, Function Signatures, Responsibilities & Data Contracts

### 3.1 Module A: `platodoom/visual_styles.py`
Pure stdlib module (`0` heavy imports). Extends the FS-028 source-level conditioning architecture.

#### New Compiled Patterns & Function
- **Patterns (module-level, compiled once):**
  - `_NON_VERBAL_PHRASE_RULES: Tuple[Tuple[re.Pattern[str], str], ...]`: surgical phrase-level patterns matching contradictory non-verbal directives while preserving surrounding look/motion/comedy prose:
    1. `\b(?:with\s+)?(?:strictly\s+|purely\s+)?(?:zero|no|without(?:\s+any)?)\s+spoken\s+dialogue(?:\s+required|\s+needed|\s+allowed)?\b` -> `""`
    2. `\b(?:with\s+)?(?:strictly\s+|purely\s+)?(?:zero|no|without(?:\s+any)?)\s+(?:human\s+)?(?:dialogue|speech(?:\s+or\s+voices)?|spoken\s+words?|spoken\s+lines?)(?:\s+required|\s+needed|\s+allowed)?\b` -> `""`
    3. `\(\s*(?:purely\s+|strictly\s+)?non[- ]?verbal(?:\s+only)?\s*\)` -> `""`
    4. `\b(?:strictly|purely)\s+non[- ]?verbal(?:\s+only)?\b` -> `""`
    5. `\bnon[- ]?verbal\s+only\b` -> `""`
    6. `\bsilent\s+(physical\s+comedy|slapstick)\b` -> `r"\1"` (preserves physical comedy / slapstick while neutralizing "silent")
    7. `\bdialogue\s*:\s*(?:off|none|non[- ]?verbal(?:\s+only)?)\b` -> `""`
  - `_DIALOGUE_OVERRIDE_BULLET: str`:
    ```text
    - **Dialogue (Active Clip Override):** Spoken dialogue is ENABLED for this clip. Characters speak naturally on-screen or in off-screen voiceover using official MiniMax-H3 speaker IDs `(S1)`, `(S2)` and `<d>[Language] ...</d>` tags; do not replace spoken moments with silent lip-mouthing or mime.
    ```
- **Function:** `condition_aesthetics_markdown_for_dialogue(aesthetics_md: str, dialogue_mode: str) -> str`
  - **Input:** `aesthetics_md` (raw or already style-conditioned markdown/plain text), `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`).
  - **Behavior:**
    - If `str(dialogue_mode or "non_verbal_only").strip().lower() != "dialogue_allowed"`: return `aesthetics_md` **byte-for-byte unchanged**.
    - If `"dialogue_allowed"`:
      - Process line-by-line without mutating any external file/GCS state.
      - Never alter a `- **Visual Style (Active Override):**` line.
      - Apply `_NON_VERBAL_PHRASE_RULES` to each line, then repair dangling conjunctions/punctuation left by phrase removal (e.g., `, .` -> `.`, `and .` -> `.`, `with .` -> `.`, repeated spaces -> single space, preserve list bullet prefix if meaningful text remains; drop line if only a bullet or punctuation remains, e.g., a standalone `- **Dialogue:** None.` line).
      - Avoid duplicating `_DIALOGUE_OVERRIDE_BULLET` if already present (idempotent!).
      - Append `_DIALOGUE_OVERRIDE_BULLET` cleanly (after existing bullets/paragraphs, collapsing redundant blank lines).
  - **Output:** Conditioned aesthetics string preserving Look/Lighting (or Visual Style override), Motion & Physics, and ambient/foley Sound DNA verbatim, with zero contradictory non-verbal directives.
- **Upstream Callers:** `platodoom/episode_compiler.py` (`compile_single_custom_clip`, `_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`).

---

### 3.2 Module B: `platodoom/channels.py`
Authoritative schema, regex, 6-section Ref2VA assembler, technical prompt validator, and episode manifest validator.

#### B.1 Updated Module-Level Constants & Regexes
1. **`_SPEAKER_ID_RE` (`L1584`):**
   - Update from `re.compile(r"\(\s*S(\d+)\s*\)", flags=re.IGNORECASE)` to:
     `re.compile(r"\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*\s*\)", flags=re.IGNORECASE)`
   - Matches single `(S1)`, `(S12)` AND compound `(S1,S2)`, `(S1, S2, S3)`.
2. **`_DIALOGUE_OPEN_OR_CLOSE_RE` & `_DIALOGUE_BLOCK_RE` & `_DIALOGUE_LANG_INNER_RE`:**
   - `_DIALOGUE_TAG_RE` (`L1585`): keep matching any `<d...>` or `</d...>` token (`r"<\s*/?\s*d(?:\b[^>]*>|(?:\s|$))"` — note: catches both closed `<d>`/`</d>`/`<d attr>` AND truncated `<d` without `>` while NEVER matching `<div>`/`<data>`).
   - `_DIALOGUE_CANON_TAG_TOKEN_RE = re.compile(r"<\s*(/?)\s*d([^>]*)>", flags=re.IGNORECASE)`: scans opening/closing tokens in order to verify strict balance (`depth` 0 <-> 1, zero nested `<d>`, zero stray `</d>`, zero unclosed `<d>`, zero unsupported attributes inside `<d ...>`).
   - `_DIALOGUE_LANG_PREFIX_RE = re.compile(r"^\[\s*([^\[\]]+?)\s*\](.*)$", flags=re.DOTALL)`
   - `_VALID_LANG_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9\s\-/]{0,31}$")` (and explicitly rejects `"unclear"` as a language tag, since `[unclear]` is MiniMax-H3's unintelligible-span marker inside dialogue, not a language!).
   - `_DIALOGUE_DECORATIVE_RE = re.compile(r"(?:~{2,}|[•▪◦])")` (strips decorative repeated tildes/bullets inside `<d>` without harming valid words or non-English scripts).
3. **`_SPOKEN_WORD_RE` (`L4716`):**
   - Replace ASCII-only `[A-Za-z0-9]+...` with Unicode + CJK-safe pattern:
     ```python
     _SPOKEN_WORD_RE = re.compile(
         r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
         r"|[^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+"
         r"(?:['’][^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+)*",
         flags=re.UNICODE,
     )
     ```
   - `count_spoken_words(text: Optional[str]) -> int` continues to strip `[...]` / `(...)` via `_STAGE_CUE_BRACKET_RE` first, then returns `len(_SPOKEN_WORD_RE.findall(cleaned))`. Preserves exact English counts while accurately counting Spanish/French/German accented words, Arabic, Russian, and Japanese/Chinese/Korean characters.

#### B.2 New Canonical Dialogue Helpers
1. **`validate_dialogue_mode(raw: Any, *, field_label: str = "dialogue_mode", allow_none: bool = False, default: str = "non_verbal_only") -> Optional[str]`**
   - If `raw is None`: return `None` if `allow_none` else `default`.
   - If `isinstance(raw, bool)` or `not isinstance(raw, str)`:
     raise `FilmsValidationError("INVALID_DIALOGUE_MODE", f"{field_label} must be a string ({', '.join(VALID_DIALOGUE_MODES)}); got {type(raw).__name__} ({raw!r}).", status_code=400, details={"field": field_label, "value": raw, "valid": list(VALID_DIALOGUE_MODES)})`.
   - `norm = raw.strip().lower()`. If `norm not in VALID_DIALOGUE_MODES` (including empty string `""`):
     raise `FilmsValidationError("INVALID_DIALOGUE_MODE", f"Unsupported {field_label} {raw!r}. Valid values: {', '.join(VALID_DIALOGUE_MODES)}.", status_code=400, details={"field": field_label, "value": raw, "valid": list(VALID_DIALOGUE_MODES)})`.
   - Return `norm`.

2. **`resolve_effective_clip_dialogue_mode(clip: Mapping[str, Any], *, episode_dialogue_mode: str = "non_verbal_only") -> str`**
   - Strictly validates `episode_dialogue_mode` via `validate_dialogue_mode` (when not already normalized).
   - **Tier 1:** If `bool(clip.get("voice_references"))`: return `"dialogue_allowed"`.
   - **Tier 2:** If `"dialogue_mode" in clip and clip.get("dialogue_mode") is not None`:
     return `validate_dialogue_mode(clip.get("dialogue_mode"), field_label="clip dialogue_mode")` (non-None).
   - **Tier 3:** Return `episode_dialogue_mode`.

3. **`extract_dialogue_blocks(text: str) -> List[str]`**
   - Extracts trimmed inner strings from all well-formed `<d>...</d>` pairs in `text` (case-insensitive `<d>`/`</d>`, `re.DOTALL`), returning `[inner.strip() for inner in ... if inner.strip()]`.

4. **`validate_dialogue_tags_syntax(text: str, *, section_name: str = "detailed_description", clip_index: Optional[int] = None) -> List[str]`**
   - Validates `<d>`/`</d>` structural syntax on `text` and returns the list of valid inner dialogue strings (`["[English] Hello.", ...]`).
   - Checks in deterministic order (raising `FilmsValidationError("INVALID_DIALOGUE_SYNTAX", ..., status_code=400, details=...)` with optional `"Clip N: "` prefix):
     1. Rejects any dangling/unclosed angle-bracket `<d` with no closing `>` (e.g., `<d[English] hi</d>` or truncated `<d` at EOF).
     2. Iterates `_DIALOGUE_CANON_TAG_TOKEN_RE.finditer(text)`:
        - Rejects unexpected attributes inside `<d ...>` or `</d ...>` (non-whitespace `group(2)`).
        - Opening tag when `depth > 0` -> nested `<d>` error.
        - Closing tag when `depth == 0` -> unmatched closing `</d>` error.
        - Records `(open_end, close_start)` span for each balanced block.
     3. After loop, if `depth != 0` -> unclosed `<d>` tag error (naming required `<d>[Language] ...</d>` format).
     4. For each extracted inner block:
        - `inner = text[open_end:close_start].strip()`. If empty -> empty `<d></d>` error.
        - Match `_DIALOGUE_LANG_PREFIX_RE`: if missing leading `[Language]` bracket -> missing `[Language]` error (e.g., `"Dialogue block '<d>Hello world.</d>' is missing the required leading [Language] bracket; use '<d>[English] Hello world.</d>'."`).
        - Validate `lang_str`: must match `_VALID_LANG_NAME_RE` and `lang_str.lower() != "unclear"`.
        - Validate `spoken_body = m.group(2).strip()`: must contain non-empty spoken text (cannot be empty or punctuation-only whitespace after `[Language]`).
   - Returns list of validated `inner` strings.

#### B.3 Updates to Existing Functions in `platodoom/channels.py`
1. **`format_ref2va_prompt(...)` (`L2017–2544`):**
   - **Dialogue normalization inside `detailed_description` (`L2136–2149`):**
     - Replace `_ensure_dialogue_terminal_punct` with `_normalize_valid_dialogue_block`:
       - Match `r"<\s*d\s*>(.*?)<\s*/\s*d\s*>"` (`re.IGNORECASE | re.DOTALL`).
       - Inspect `inner = match.group(1).strip()`.
       - Match `_DIALOGUE_LANG_PREFIX_RE.match(inner)`. **If NO `[Language]` prefix or empty spoken body:** return `match.group(0)` **UNMODIFIED** so `validate_ref2va_prompt` fails fast with `INVALID_DIALOGUE_SYNTAX` (zero silent repair of malformed tags!).
       - Otherwise (`lang` + `body` present):
         - Collapse whitespace runs (`\s+` -> `" "`) inside `body`, strip repeated decorative tildes & bullets via `_DIALOGUE_DECORATIVE_RE`, collapse spaces again, strip leading/trailing whitespace.
         - If `body` is non-empty and lacks terminal punctuation (`[.!?…\u3002\uff1f\uff01]` before optional closing quote `["'\u201d\u2019]*$`), append `.` cleanly before any trailing closing quote.
         - Return `f"<d>[{lang}] {body}</d>"`.
   - **Auto-derived `summary` hygiene (`L2155–2160`):**
     - When `summary_clean` is auto-derived from `shots_body` (because caller passed empty `summary`), strip `<d>...</d>` tags cleanly from `plain_desc` (or replace `<d>[Lang] ...</d>` with spoken-dialogue prose / strip `<d>` markers) so `summary:` never inherits raw `<d>` tags or gets truncated mid-tag.
   - **`retention_analysis:` compound speaker strip (`L2289` & `L2476` & `L2516`):**
     - Automatically upgraded by updated `_SPEAKER_ID_RE`, stripping both `(S1)` and compound `(S1,S2)` / `(S1, S2)` from all `retention_analysis:` lines and normalizing spaces before punctuation.
   - **`overall_soundscape:` accidental `<d>` strip (`L2522`):**
     - Before `strip_canned_soundscape_suffix`, deterministically remove any leaked `<d>...</d>` blocks (`re.sub(r"<\s*d\b[^>]*>.*?<\s*/\s*d\s*>", " ", ..., flags=re.I|re.S)`) and stray `<d>`/`</d>` tags (`_DIALOGUE_TAG_RE.sub(" ", ...)`), collapse whitespace, and fall back to `"Natural ambient room tone and physical impact sounds matching the visible action."` if empty.

2. **`validate_ref2va_prompt(...)` (`L2546–2864`):**
   - Strictly validate `dialogue_mode`: `dm = validate_dialogue_mode(dialogue_mode, field_label="dialogue_mode")`.
   - Keep `voice_count = len(voices_list)`. Compute `eff_dm = "dialogue_allowed" if voice_count > 0 else dm`.
   - **Check `retention_analysis:` speaker ID ban (`L2652`):** `_SPEAKER_ID_RE.search(ret_body)` now catches both `(S1)` and compound `(S1,S2)`, raising `INVALID_REF2VA_SCHEMA` mentioning `(S1)` / `(S1,S2)`.
   - **Check `summary:` zero-voice `[audio reference]` ban (`L2781`):**
     - When `voice_count == 0` AND `re.search(r"\[[^\]]*audio\s+reference[^\]]*\]", sections["summary"], flags=re.IGNORECASE)`:
       raise `FilmsValidationError("INVALID_REF2VA_SCHEMA", "summary: must use '[reference generation]' (without '+ audio reference') when 0 voice references are attached.", status_code=400)`.
   - **Check dialogue rules (`L2854–2862`):**
     - When `eff_dm == "non_verbal_only"` (`voice_count == 0`):
       - If `_DIALOGUE_TAG_RE.search(prompt)`: raise `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", "Spoken dialogue tags `<d>...</d>` are forbidden when clip dialogue_mode is 'non_verbal_only'.", status_code=400, details={"dialogue_mode": eff_dm})`.
     - When `eff_dm == "dialogue_allowed"`:
       - **Section isolation:** For each `sec_key` in `("subject_definitions", "summary", "retention_analysis", "overall_soundscape", "non_diegetic_music")`:
         if `_DIALOGUE_TAG_RE.search(sections[sec_key])`:
           raise `FilmsValidationError("INVALID_DIALOGUE_SYNTAX", f"Spoken dialogue tags `<d>...</d>` are only permitted in detailed_description:, not in {sec_key}:.", status_code=400, details={"section": sec_key})`.
       - **Tag & `[Language]` integrity:** Call `validate_dialogue_tags_syntax(sections["detailed_description"], section_name="detailed_description")`.
       - **Zero brittle prose checks:** Do NOT enforce arbitrary spoken word-count limits or prose blacklists on `dialogue_allowed` clips.

3. **`validate_episode_manifest(...)` (`L4743–5355`):**
   - **Top-level `dialogue_mode` (`L4769`):**
     - `raw_ep_dialogue_mode = validate_dialogue_mode(manifest.get("dialogue_mode") if "dialogue_mode" in manifest else None, field_label="episode dialogue_mode", default="non_verbal_only")` -> raises `HTTP 400 INVALID_DIALOGUE_MODE` on invalid values/types.
   - **Remove premature episode-wide voice upgrade (`L4903–4904`):** DELETE the `if has_any_voice_refs and dialogue_mode == "non_verbal_only": dialogue_mode = "dialogue_allowed"` mutation before the per-clip loop!
   - **Per-clip loop (`L4920–5210`):**
     - Validate optional `raw_clip["dialogue_mode"]`:
       `explicit_clip_dm = validate_dialogue_mode(raw_clip["dialogue_mode"], field_label=f"Clip {expected_idx} dialogue_mode", allow_none=True) if "dialogue_mode" in raw_clip else None`
     - Resolve effective per-clip mode:
       `clip_dialogue_mode = resolve_effective_clip_dialogue_mode({"dialogue_mode": explicit_clip_dm, "voice_references": norm_voice_refs}, episode_dialogue_mode=raw_ep_dialogue_mode)`
     - Prompt normalization & validation:
       - `prompt_text = normalize_clip_picture_tokens(prompt_text, norm_refs)`
       - If `clip_dialogue_mode == "non_verbal_only"` (guaranteed `not norm_voice_refs`):
         - Compute `spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()`, `computed_words = count_spoken_words(spoken_dialogue)`, `declared_words = raw_clip.get("spoken_word_count")`, `effective_words = max(computed_words, int(declared_words) if isinstance(declared_words, int) and not spoken_dialogue else computed_words)`.
         - If `effective_words > MAX_SPOKEN_WORDS_PER_CLIP or _DIALOGUE_TAG_RE.search(prompt_text)`:
           raise `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", f"Clip {expected_idx} contains spoken dialogue ({effective_words} words or <d> tag), forbidden when Clip {expected_idx} dialogue_mode='non_verbal_only'.", status_code=400, details={"clip_index": expected_idx, "spoken_word_count": effective_words, "max_words": MAX_SPOKEN_WORDS_PER_CLIP, "dialogue_mode": clip_dialogue_mode})`.
       - Validate prompt structure:
         - If `is_ref2va_prompt(prompt_text)`:
           `validated_secs = validate_ref2va_prompt(prompt_text, norm_refs, voice_references=norm_voice_refs, render_profile=resolved_rp, dialogue_mode=clip_dialogue_mode, visual_style=eff_visual_style, strict_style_sections=bool(eff_visual_style.get("is_stylized")))`
         - Else (flat prompt):
           - `validate_picture_tokens(prompt_text, len(norm_refs))`, Turbo/Zero-LoRA `r34l1sm` check, and if `clip_dialogue_mode == "dialogue_allowed"`: `validate_dialogue_tags_syntax(prompt_text, section_name="prompt", clip_index=expected_idx)`.
       - Reconcile `spoken_dialogue` and `spoken_word_count`:
         - If `clip_dialogue_mode == "dialogue_allowed"`:
           `d_source = validated_secs["detailed_description"] if is_ref2va_prompt(prompt_text) else prompt_text`
           `d_blocks = extract_dialogue_blocks(d_source)`
           - If `d_blocks`: `spoken_dialogue = " ".join(d_blocks)`, `effective_words = count_spoken_words(spoken_dialogue)`.
           - Else: preserve `spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()` and `effective_words = count_spoken_words(spoken_dialogue)`.
         - Else (`non_verbal_only`): `spoken_dialogue = ""`, `effective_words = 0`.
     - Persist `"dialogue_mode": clip_dialogue_mode` on `clip_out` (`L5187–5209`).
   - **Episode-level summary (`L5309`):**
     - `summary_dialogue_mode = "dialogue_allowed" if any(c["dialogue_mode"] == "dialogue_allowed" for c in normalized_clips) else "non_verbal_only"`
     - `out_ep["dialogue_mode"] = summary_dialogue_mode`.

4. **Consistent `validate_dialogue_mode` across channel settings/creation entrypoints:**
   - Update `save_channel_preferences` (`L3877`), `build_default_channel_manifest` (`L4123`), `ChannelDriveStore.create_channel` (`L5892`), and `ChannelGCSStore.create_channel` (`L7749`) to validate explicit `dialogue_mode` via `validate_dialogue_mode(...)` so invalid types/strings raise `INVALID_DIALOGUE_MODE` uniformly across every API endpoint.

---

### 3.3 Module C: `platodoom/episode_compiler.py`
Single-stage LLM prompt authoring, thin clip assembly, Verbatim pass-through, and single-clip re-roll across all 3 backends (`agy-local`, warm `qwen3.8-27b`, `gemini`).

#### C.1 Updated Imports
- From `platodoom.channels`: import `extract_dialogue_blocks`, `resolve_effective_clip_dialogue_mode`, `validate_dialogue_mode`, `validate_dialogue_tags_syntax`.
- From `platodoom.visual_styles`: import `condition_aesthetics_markdown_for_dialogue`.

#### C.2 Updated `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L107–140`)
Extend the shared system prompt (used by `agy-local`, `gemini`, and `qwen3.8-27b`) with a concise, verbatim-aligned **`Official MiniMax-H3 Dialogue Syntax Contract`** block covering every official requirement from FS-031 §2:
- **Language Rule:** Write all 6 sections in English; preserve original language ONLY inside `<d>[Language] ...</d>` and visible in-scene text.
- **Speaker IDs:** Assign sequential global `(S1)`, `(S2)`, `(S3)` strictly in order of actual vocal events, ONLY to characters/voices that actually speak (never assign `(Sx)` to non-speaking characters; NEVER write `(Sx)` or compound `(S1,S2)` inside `retention_analysis`). Use compound `(S1,S2)` when numbered speakers speak/sing together.
- **Referenced Subject Speakers:** Write `<Subject N> (Sx)` whenever a referenced visual subject speaks (mark `off-screen` if speaking off-screen).
- **Voice-Reference-Free Speakers (`0` `<Audio>` clips OR secondary speakers without an `<Audio>` clip):** On first vocal appearance, describe vocal identity right outside `<d>` (character type/age/gender, pitch/timbre, tone, speaking pace, or accent). NEVER invent unattached `<Audio N>` tags.
- **Voice-Reference-Bound Speakers (`<Audio 1..M>`):** In `subject_definitions`, reuse that speaker's global `(Sx)` (e.g., `<Audio 1> is the voice-timbre reference for <Subject 1> (S1), containing a spoken English vocal layer.`); in `retention_analysis`, use `<Audio j>: reference - ...` (never `fully_copy`); in `detailed_description`, reference `<Audio j>` when that bound speaker talks without copying the reference audio's original words.
- **`<d>[Language] ...</d>` Hygiene:** Place speaker ID, delivery, and physical action strictly OUTSIDE `<d>`. Place ONLY `[Language]` and the exact spoken words ending in `.`, `?`, or `!` before `</d>` (preserve explicit user-supplied lines verbatim; use `[unclear]` only for unintelligible spans; zero emoji, repeated tildes, or decorative bullets).
- **Lip-Closure & Voiceover Rules:** Include a brief natural lip/mouth-closure cue after on-screen speech when followed by silent beats. For off-screen voiceovers, use the exact official phrase `says in an off-screen voiceover:` followed immediately after `</d>` by stating that the on-screen character's lips remain closed.
- **Continuity Markers:** Use `<scenetrans>` + explicit continuity phrasing (`continues seamlessly across the cut`, `continues uninterrupted into the next shot`) only when dialogue crosses a cut; use `<cutoff>` if speech is truncated by the end of the clip.
- **Section Isolation:** Write spoken dialogue exclusively inside `<d>...</d>` in `detailed_description`; NEVER repeat dialogue or `<d>` tags inside `summary`, `overall_soundscape`, or `non_diegetic_music`.

#### C.3 Unified `_build_dialogue_instructions(...)` Helper
```python
def _build_dialogue_instructions(
    dialogue_mode: str,
    voice_items: Sequence[Mapping[str, Any]] = (),
    *,
    num_frames: int = CLIP_NUM_FRAMES,
) -> str:
```
- Computes duration & pacing guidance from `num_frames`:
  - `56f` (2.33s) -> `~4–7 words (1 punchy line)`
  - `73f` (3.04s) -> `~6–10 words (1 crisp line)`
  - `90f` (3.75s) -> `~8–13 words (1 line or quick 2-beat exchange)`
  - `107f` (4.46s) -> `~10–16 words (1–2 crisp lines)`
  - `124f` (5.00s) -> `~12–18 words (1–2 crisp lines)`
- **Branch 1 (`voice_items` non-empty — Voice-Bound + Optional Voice-Ref-Free Co-Speakers):**
  - Lists bound `<Audio 1..M>` role templates (on-screen `<Subject N> (Sx), using the voice timbre referenced from <Audio j>, says, <d>[Language] ...</d>` and/or off-screen `The off-screen narrator (Sx), using the voice timbre referenced from <Audio j>, says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed`).
  - Explicitly permits additional co-speakers without `<Audio>` clips to speak using sequential `(S2)` + first-appearance text voice description right outside `<d>` without inventing out-of-range `<Audio N>` tokens (Official §7 `[Shot 2]` parity).
  - Includes `<d>[Language] ...</d>` terminal punctuation, lip-closure cue, `<scenetrans>`/`<cutoff>`, duration pacing, zero `(Sx)` in `retention_analysis`, and zero `<d>` in `overall_soundscape`/`non_diegetic_music`/`summary`.
- **Branch 2 (`dialogue_mode == "dialogue_allowed"` and `not voice_items` — Voice-Reference-Free Speech):**
  - Explicitly states: `0` `<Audio>` voice files attached -> NEVER write `<Audio N>` tokens (`summary:` uses `[reference generation]`, never `+ audio reference`).
  - Instructs sequential `<Subject N> (S1)`, `<Subject M> (S2)`, compound `(S1,S2)` for simultaneous speech, `off-screen` when off-screen.
  - Requires first-appearance vocal identity right outside `<d>` (age/gender, pitch/timbre, tone, pace, accent) — mirroring Official §7 `[Shot 2]` and Base §4.4.
  - Includes exact `<d>[Language] ...</d>` punctuation hygiene, post-speech lip-closure cue, exact `says in an off-screen voiceover: <d>[Language] ...</d> while ... lips remain closed` rule, `<scenetrans>`/`<cutoff>`, duration pacing for `{num_frames}f ({dur:.2f}s)`, zero `(Sx)` in `retention_analysis`, and zero `<d>` in `overall_soundscape`/`non_diegetic_music`/`summary`.
- **Branch 3 (`dialogue_mode == "non_verbal_only"` and `not voice_items`):**
  - Concise non-verbal directive: zero spoken dialogue, zero `<d>` tags, pure physical action and diegetic soundscape.
- Keep `_build_voice_reference_instructions(voice_items)` as a thin wrapper delegating to `_build_dialogue_instructions("dialogue_allowed", voice_items)` for import safety.

#### C.4 Updates to Existing Compiler Functions
1. **`_extract_channel_toggles(channel_manifest, request=None)` (`L1017`):**
   - When `"dialogue_mode" in req and req["dialogue_mode"] is not None`: call `validate_dialogue_mode(req["dialogue_mode"], field_label="request dialogue_mode")` (fail-fast `INVALID_DIALOGUE_MODE` instead of silent coercion!).
   - Otherwise fall back to `channel_manifest.get("dialogue_mode") or sb.get("dialogue_mode") or "non_verbal_only"` (validated cleanly).
2. **`_compact_clip_voices_for_prompt(...)` (`L1974`):**
   - Update `cited_spk` regex (`L2018`) to `rf"\([^)]*\b{re.escape(spk)}\b[^)]*\)"` so compound `(S1,S2)` matches correctly, and update `_sub_spk` to remap individual `S\d+` tokens inside compound parentheses `(S1,S2)` cleanly without altering voice-ref-free speaker IDs not in `spk_remap`.
3. **`_build_clip_ref2va_prompt(..., verbatim: bool = False)` (`L2076`):**
   - Add keyword-only parameter `verbatim: bool = False`.
   - Validate `dialogue_mode = validate_dialogue_mode(dialogue_mode, field_label="clip dialogue_mode")`.
   - Compute `eff_dialogue_mode = "dialogue_allowed" if norm_voices else dialogue_mode`.
   - **Verbatim Silent Fail-Fast Gate (Both Case 1 full-6-section & Case 2 standard):**
     - If `verbatim and eff_dialogue_mode == "non_verbal_only" and not norm_voices`:
       - Check `_DIALOGUE_TAG_ANY_RE.search(raw_prompt)` or `_DIALOGUE_TAG_ANY_RE.search(raw_desc)` or `count_spoken_words(str(rc.get("spoken_dialogue") or "")) > 0`.
       - If true: raise `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", "Verbatim clip contains spoken dialogue (<d>...</d>), but Dialogue is OFF ('non_verbal_only') for this clip. Enable per-clip Dialogue ON (or attach a Voice reference) and try again.", status_code=400, details={"dialogue_mode": "non_verbal_only", "verbatim": True})`.
   - **Post-Validation `spoken_dialogue` & `spoken_word_count` Extraction:**
     - After `format_ref2va_prompt` and `validate_ref2va_prompt` succeed:
       - If `eff_dialogue_mode == "non_verbal_only"` (and no active voices): `spoken = ""`, `words = 0`.
       - Else: extract `d_blocks = extract_dialogue_blocks(validated_sec["detailed_description"])`. Set `spoken = " ".join(d_blocks)` (falling back to `str(rc.get("spoken_dialogue") or "").strip()` only if `d_blocks` is empty) and `words = count_spoken_words(spoken)`.
4. **`compile_single_custom_clip(...)` (`L3564–3956`):**
   - **Strict Dialogue Mode Validation (`L3669`):**
     - `validated_dialogue = validate_dialogue_mode(dialogue_mode, field_label="dialogue_mode")` -> raises `HTTP 400 INVALID_DIALOGUE_MODE` on invalid string/bool/int/empty!
     - `eff_dialogue = "dialogue_allowed" if bound_voices else validated_dialogue`.
   - **Verbatim Fast Path (`L3716–3780`):**
     - When constructing `clean_verbatim_summary`, strip `<d>...</d>` tags (`_strip_dialogue_tags`) before slicing `[:220]` so `summary:` is never truncated mid-tag or polluted with `<d>`!
     - Pass `verbatim=True` to `_build_clip_ref2va_prompt(...)`.
     - Persist `"dialogue_mode": eff_dialogue` on `clip_dict`.
   - **LLM Path (`L3800–3956`, all 3 backends `agy-local`, `gemini`, `qwen3.8-27b`):**
     - Condition aesthetics strictly in order:
       ```python
       eff_aesthetics = condition_aesthetics_markdown_for_style(raw_aesthetics, eff_visual_style)
       eff_aesthetics = condition_aesthetics_markdown_for_dialogue(eff_aesthetics, eff_dialogue)
       ```
     - Replace the 1-line `dialogue_rule` / `voice_block` stub (`L3815, L3823`) with `_build_dialogue_instructions(eff_dialogue, bound_voices, num_frames=c_frames)` (plus formatted `<Audio j>` slot listing when `bound_voices` is non-empty).
     - Pass `verbatim=False` and `prune_unused_voices=False` to `_build_clip_ref2va_prompt(...)`.
     - Persist `"dialogue_mode": eff_dialogue` on `clip_dict`.
5. **`_build_episode_compiler_prompt(...)`, `_validate_and_hydrate_compiled_clips(...)`, `compile_verbatim_episode(...)`, `compile_episode_prompts(...)`:**
   - Accept optional `clip_dialogue_modes: Optional[Sequence[str]] = None` (derived per clip via `clip_voices_plan[i]` > explicit `clip_seeds[i]["dialogue_mode"]` or `request["clip_dialogue_modes"][i]` > episode `dialogue_mode`).
   - Do **NOT** globally overwrite episode `dialogue_mode` at `L3004` when only a subset of clips have voices; keep per-clip `clip_dialogue_modes` accurate so silent sibling clips stay strictly `"non_verbal_only"`.
   - In `_build_episode_compiler_prompt`: if ANY clip has `dialogue_allowed`, apply `condition_aesthetics_markdown_for_dialogue(aesthetics_md, "dialogue_allowed")` and include `_build_dialogue_instructions("dialogue_allowed", planned_voice_items, num_frames=avg_or_default_frames)`; inside each `Clip {idx}` block, emit explicit `- Spoken Dialogue: ALLOWED (...)` or `- Spoken Dialogue: NONE (non-verbal only; zero <d> tags)`.
   - In `_validate_and_hydrate_compiled_clips`: resolve per-clip `clip_dm` (`active_voice_refs` > explicit `rc.get("dialogue_mode")` or `clip_dialogue_modes[idx-1]` > `dialogue_mode`), pass `dialogue_mode=clip_dm` and `verbatim=(not level2_enabled)` to `_build_clip_ref2va_prompt`, persist `"dialogue_mode": "dialogue_allowed" if active_voice_refs else clip_dm` on `clip_entry`, and compute episode-level summary `eff_dialogue_mode = "dialogue_allowed" if any(c["dialogue_mode"] == "dialogue_allowed" for c in hydrated_clips) else "non_verbal_only"`.
6. **`_build_reroll_compiler_prompt(...)` & `reroll_single_clip(...)` (`L1515, L3120`):**
   - Strictly validate optional `request["dialogue_mode"]`:
     `req_clip_dm = validate_dialogue_mode(request["dialogue_mode"], field_label="dialogue_mode", allow_none=True) if "dialogue_mode" in request else None`
   - Resolve target clip's effective dialogue mode strictly in 4-tier order:
     1. `existing_clip_voices` non-empty -> `"dialogue_allowed"`
     2. `req_clip_dm is not None` -> `req_clip_dm`
     3. `existing_clip.get("dialogue_mode")` -> `existing_clip["dialogue_mode"]`
     4. fallback -> `validated_draft["dialogue_mode"]`
   - Add explicit `clip_dialogue_mode: Optional[str] = None` parameter to `_build_reroll_compiler_prompt(...)`:
     - Uses `eff_clip_dialogue = "dialogue_allowed" if prev_voices else (clip_dialogue_mode or (target_prev or {}).get("dialogue_mode") or dialogue_mode)`.
     - Conditions aesthetics via `condition_aesthetics_markdown_for_style` -> `condition_aesthetics_markdown_for_dialogue(aesthetics_md, eff_clip_dialogue)`.
     - Injects `_build_dialogue_instructions(eff_clip_dialogue, prev_voices, num_frames=prev_frames)`.
   - Pass `dialogue_mode=eff_clip_dialogue`, `verbatim=(not level2_enabled)`, and `prune_unused_voices=False` (when `existing_clip_voices` attached) into `_build_clip_ref2va_prompt`.
   - Persist `"dialogue_mode": "dialogue_allowed" if active_voices else eff_clip_dialogue` on `new_clip`.
   - Replace ONLY `updated_draft["clips"][target_idx - 1] = new_clip` (all sibling clips preserved byte-for-byte!).
   - Re-summarize `updated_draft["dialogue_mode"] = "dialogue_allowed" if any(resolve_effective_clip_dialogue_mode(c, episode_dialogue_mode=validated_draft["dialogue_mode"]) == "dialogue_allowed" for c in updated_draft["clips"]) else "non_verbal_only"` before `validate_episode_manifest(updated_draft, strict_profile=True)`.

---

### 3.4 Module D: `platodoom/films.py`
Local Studio HTTP route + embedded SPA HTML/CSS/JS.

#### D.1 Python HTTP Server Route Fix (`L18670`, `POST /api/channels/<cid>/clips/compile`)
Replace:
```python
dialogue_mode=str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only"),
```
with raw key-presence pass-through:
```python
raw_req_dm = (
    body["dialogue_mode"]
    if ("dialogue_mode" in body and body["dialogue_mode"] is not None)
    else (prefs_curr.get("dialogue_mode") or "non_verbal_only")
)
```
and pass `dialogue_mode=raw_req_dm` into `compile_single_custom_clip(...)` so booleans (`True`/`False`), ints (`123`), empty strings (`""`), and invalid strings (`"talk"`) hit `validate_dialogue_mode` and return `HTTP 400 INVALID_DIALOGUE_MODE`.

*(Note: `POST /api/channels/<cid>/compile`, `POST /api/channels/<cid>/reroll-clip`, `POST /api/channels/<cid>/episodes/publish`, and `POST /api/channels/<cid>/settings` already forward raw `body` dicts directly into `compile_episode_prompts`, `reroll_single_clip`, `validate_episode_manifest`, and `save_channel_preferences`, which all call `validate_dialogue_mode`.)*

#### D.2 Studio SPA CSS & HTML Additions
- **CSS (next to `.toggle-pill.on-crimson` at `L5120`):**
  - `.toggle-pill.on-violet { border-color: rgba(167, 139, 250, 0.55); background: rgba(139, 92, 246, 0.16); color: #ede9fe; }`
  - `.toggle-pill.on-violet input { accent-color: #a78bfa; }`
  - `.toggle-pill.locked { cursor: default; opacity: 0.92; }`
  - `.clip-dialogue-toggle { padding: 3px 8px; font-size: 11px; }` (compact toggle pill for Draft Clip Cards)
- **HTML (`#kcCustomClipComposer > .cc-controls-row > .ctrl-group` at `L6429`, right beside `#ccVerbatimCheck`):**
  ```html
  <label id="ccDialogueLabel" class="toggle-pill" for="ccDialogueCheck" title="Enable spoken dialogue for THIS clip only (does not change channel default; auto-locked ON when a Voice reference is attached)">
    <input id="ccDialogueCheck" type="checkbox">
    <span id="ccDialogueLabelText">Dialogue OFF</span>
  </label>
  ```

#### D.3 Studio SPA JS State & Canonical Functions
1. **`kcState.customClip` (`L9120`):**
   - Add `dialogueMode: "non_verbal_only"` and `dialogueTouched: false`.
2. **Canonical JS Dialogue Helpers (replacing buggy `hasAnyBoundVoice()` / `effectiveKcDialogueMode()` at `L9223–9237`):**
   - `getCustomClipEffectiveDialogueMode()`:
     - Returns `"dialogue_allowed"` if `(kcState.customClip.voiceRefs || []).length > 0`, else `(kcState.customClip.dialogueMode || kcState.dialogueMode || "non_verbal_only")`.
   - `effectiveKcDialogueMode(clip = null)`:
     - When `clip` is non-null (strictly per-clip — **NEVER** consults sibling clips or `hasAnyBoundVoice()`!):
       1. If `Array.isArray(clip.voice_references) && clip.voice_references.length > 0` -> `"dialogue_allowed"`
       2. Else if `clip.dialogue_mode === "dialogue_allowed" || clip.dialogue_mode === "non_verbal_only"` -> `clip.dialogue_mode`
       3. Else (legacy clip without `dialogue_mode`) -> `(kcState.draft && kcState.draft.dialogue_mode) || kcState.dialogueMode || "non_verbal_only"`
     - When `clip` is null (episode-level summary):
       - If `kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length > 0`:
         return `kcState.draft.clips.some((c) => effectiveKcDialogueMode(c) === "dialogue_allowed") ? "dialogue_allowed" : "non_verbal_only"`
       - Else if `(kcState.selectedVoices || []).length > 0`: return `"dialogue_allowed"`
       - Else: return `kcState.dialogueMode || "non_verbal_only"`
   - `summarizeKcDraftDialogue()`:
     - When `kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length > 0`:
       - Counts `total`, `onCount`, `voiceOnCount`, `offCount`.
       - If `onCount > 0 && offCount > 0`: returns `{ isMixed: true, label: "Dialogue: Mixed (" + onCount + "/" + total + " clips ON)", ... }`.
       - If `onCount === total`: returns `{ isMixed: false, label: (voiceOnCount === total && kcState.dialogueMode === "non_verbal_only") ? "Dialogue ON (Auto via Voice)" : "Dialogue ON", ... }`.
       - Else: returns `{ isMixed: false, label: "Dialogue OFF", ... }`.
     - When no draft clips yet: returns channel / montage-voice summary (`Dialogue ON (Auto via Voice)` / `Dialogue ON` / `Dialogue OFF`).
   - `syncKcDraftDialogueMode()`:
     - When `kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length > 0`:
       `kcState.draft.dialogue_mode = kcState.draft.clips.some((c) => effectiveKcDialogueMode(c) === "dialogue_allowed") ? "dialogue_allowed" : "non_verbal_only"`.
   - `validateDialogueTagsSyntaxJS(promptText, sections)`:
     - Mirrors Python `validate_dialogue_tags_syntax` + section isolation:
       - If `sections`: flags `<d>`/`</d>` in `subject_definitions`, `summary`, `retention_analysis`, `overall_soundscape`, `non_diegetic_music`.
       - Scans `sections ? sections.detailed_description : promptText` for dangling `<d`, malformed `<d attr>`, nested `<d>`, stray `</d>`, unclosed `<d>`, empty `<d></d>`, missing `[Language]` bracket, invalid `[unclear]` as language, or empty speech after `[Language]`.
       - Returns array of human-readable error strings (`[]` when valid).
   - `refreshKcDraftHealthBadge()`:
     - Recomputes `allClipsHealthy` and total duration across `kcState.draft.clips` and updates `#kcDraftHealthBadge` live (called from `renderKcDraft`, per-clip dialogue toggle, and `promptArea` input).

3. **Studio SPA UI Wiring Points:**
   - **`renderCustomClipComposer()` (`L9510`):**
     - Sync `#ccDialogueCheck`, `#ccDialogueLabel`, `#ccDialogueLabelText`:
       - `hasVoice = (cc.voiceRefs || []).length > 0`
       - If `hasVoice`: `cb.checked = true`, `cb.disabled = true`, `txt.textContent = "Dialogue ON (Auto via Voice)"`, `lbl.classList.add("on-violet", "locked")`.
       - Else: `const isOn = (cc.dialogueMode || kcState.dialogueMode) === "dialogue_allowed"`; `cb.checked = isOn`, `cb.disabled = false`, `txt.textContent = isOn ? "Dialogue ON" : "Dialogue OFF"`, `lbl.classList.toggle("on-violet", isOn)`, `lbl.classList.remove("locked")`.
   - **`#ccDialogueCheck` change listener (`L13765`):**
     - Sets `kcState.customClip.dialogueMode = cb.checked ? "dialogue_allowed" : "non_verbal_only"` and `kcState.customClip.dialogueTouched = true`; calls `renderCustomClipComposer()`. **NEVER** mutates `kcState.dialogueMode` or calls `/settings`.
   - **`compileAndAddCustomClip()` (`L9915–10010`):**
     - Computes `const clipDialogueMode = getCustomClipEffectiveDialogueMode();`.
     - Sends `dialogue_mode: clipDialogueMode` in `POST /clips/compile`.
     - Ensures `compiledClip.dialogue_mode = compiledClip.dialogue_mode || clipDialogueMode`.
     - Pushes `compiledClip`, runs `reindexKcDraftClips()`, `syncKcDraftAssetsAndMusic()`, and `syncKcDraftDialogueMode()`.
     - Resets composer cleanly (zero cross-clip carry-over!):
       ```js
       cc.visualRefs = [];
       cc.voiceRefs = [];
       cc.dialogueMode = kcState.dialogueMode || "non_verbal_only";
       cc.dialogueTouched = false;
       if ($("ccSituationInput")) $("ccSituationInput").value = "";
       ```
   - **`loadKnightcoreChannel()` (`L12997–13040`):**
     - After setting `kcState.dialogueMode`, sync pending composer toggle ONLY on channel switch OR if operator hasn't toggled it yet:
       ```js
       if (isChannelChange || !kcState.customClip.dialogueTouched) {
         kcState.customClip.dialogueMode = kcState.dialogueMode;
         if (isChannelChange) kcState.customClip.dialogueTouched = false;
       }
       ```
     - Guarantees asset/set/voice uploads and tab switches (`Reference Library` <-> `Channels`) NEVER wipe an operator-toggled pre-compile Dialogue setting!
   - **`saveChannelSettings()` & `#chDialogueModeToggle` (`L13146`, `L13683`):**
     - If `!kcState.customClip.dialogueTouched`: sync `kcState.customClip.dialogueMode = kcState.dialogueMode` and call `renderCustomClipComposer()`.
     - When `kcState.draft` exists, call `syncKcDraftDialogueMode()` (instead of blindly overwriting `kcState.draft.dialogue_mode` on mixed-clip drafts).
   - **`checkRef2vaTechnicalGuards(clip)` & `updateClipGuardChips(guardsEl, clip)` (`L11983–12170`):**
     - Update speaker-ID retention check to compound regex `/\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*\s*\)/i.test(retText)` as `retentionSpeakerError` (checked unconditionally even when `M === 0`!).
     - Add `spuriousAudioPrefix = M === 0 && Boolean(sections) && /\[[^\]]*audio\s+reference[^\]]*\]/i.test(sumText)`.
     - Compute `effDialMode = effectiveKcDialogueMode(clip)` strictly per clip.
     - Compute `dialogueViolation = effDialMode === "non_verbal_only" && DIALOGUE_TAG_RE.test(promptText)`.
     - Compute `dialogueSyntaxErrors = effDialMode === "dialogue_allowed" ? validateDialogueTagsSyntaxJS(promptText, sections) : []`.
     - Update `allOk` to require `!spuriousAudioPrefix && !retentionSpeakerError && dialogueSyntaxErrors.length === 0`.
     - In `updateClipGuardChips`:
       - Always display a red `guard-err` chip if `spuriousAudioPrefix` (`Summary: Remove [+ audio reference] (0 voices)`) or `retentionSpeakerError` (`Retention: Remove (Sx) speaker ID`).
       - Display truthful per-clip dialogue mode / error chip:
         - `dialogueViolation` -> red `Dialogue <d> Violation (OFF)`
         - `dialogueSyntaxErrors.length > 0` -> red `Dialogue Syntax: <first error>` (full list in `title`)
         - Healthy -> `Dialogue ON (Voice)` when `g.voiceCount > 0`, `Dialogue ON` when `dialOn && g.voiceCount === 0`, `Dialogue OFF` when `!dialOn`, paired with music mode.
   - **`recompactClipReferencesAndPrompt(clip)` (`L12344`):**
     - Align narrator voice attach fallback line to MiniMax-H3's verbatim official phrase:
       `` `The off-screen narrator (${stag}), using the voice timbre referenced from ${tok}, says in an off-screen voiceover: <d>[${lang}] Narrate the moment clearly here.</d> while on-screen characters' lips remain closed.` ``
   - **`renderKcDraft()` (`L12490–12865`):**
     - Add a visible per-clip Dialogue toggle inside each Draft Clip Card header (`headRight`, immediately before `Re-Roll Clip`):
       - `hasClipVoices = (clip.voice_references || []).length > 0`
       - `clipDialOn = effectiveKcDialogueMode(clip) === "dialogue_allowed"`
       - Checkbox `data-clip-dialogue-toggle="${clip.clip_index}"`: locked checked (`disabled = true`) with `"Dialogue ON (Voice)"` when `hasClipVoices`; interactive (`"Dialogue ON"` / `"Dialogue OFF"`) when `0` voices.
       - On `change`: updates `clip.dialogue_mode = cb.checked ? "dialogue_allowed" : "non_verbal_only"`, updates pill class & text, calls `syncKcDraftDialogueMode()`, `updateClipGuardChips(guards, clip)`, `refreshKcDraftHealthBadge()`, and `updateKcApproveBar()`.
     - On voice attach (`L12840`): set `clip.dialogue_mode = "dialogue_allowed"; syncKcDraftDialogueMode();`.
     - On voice detach (`L12661`): if last voice detached, keep `clip.dialogue_mode = clip.dialogue_mode || "dialogue_allowed"` (so existing `<d>` lines don't blow up unexpectedly while unlocking the per-clip toggle), call `syncKcDraftDialogueMode()`.
     - On `promptArea` input (`L12855`): call `updateClipGuardChips(guards, clip)` AND `refreshKcDraftHealthBadge()`.
   - **`updateKcApproveBar()` (`L10226`):**
     - Replace `effectiveKcDialogueMode()` label logic with `summarizeKcDraftDialogue().label` so mixed episodes truthfully display `Dialogue: Mixed (M/N clips ON)`.
   - **`rerollKcClip(clipIndex, btnEl)` (`L13575`):**
     - Include `dialogue_mode: targetClip ? effectiveKcDialogueMode(targetClip) : kcState.dialogueMode` in `POST /reroll-clip` payload.
   - **`removeKcDraftClip`, `kcPublishBtn`, `enqueueKcEpisodeToBatch`, `launchKcColabRun`:**
     - Call `syncKcDraftDialogueMode()` before sending `kcState.draft` or after removing a clip.

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module & Function Dependency Graph
```mermaid
flowchart LR
    subgraph W1["Wave 1: Pure Foundations (Parallelizable)"]
        VS["platodoom/visual_styles.py\ncondition_aesthetics_markdown_for_dialogue"]
        CH["platodoom/channels.py\nvalidate_dialogue_mode\nresolve_effective_clip_dialogue_mode\nextract_dialogue_blocks\nvalidate_dialogue_tags_syntax\nUnicode count_spoken_words\ncompound _SPEAKER_ID_RE\nformat_ref2va_prompt\nvalidate_ref2va_prompt\nvalidate_episode_manifest"]
    end

    subgraph W2["Wave 2: Compiler Pipeline (Sequential after W1)"]
        EC["platodoom/episode_compiler.py\nMINIMAX_H3_REF2VA_SYSTEM_PROMPT\n_build_dialogue_instructions\n_extract_channel_toggles\n_compact_clip_voices_for_prompt\n_build_clip_ref2va_prompt\ncompile_single_custom_clip\n_build_episode_compiler_prompt\n_validate_and_hydrate_compiled_clips\ncompile_verbatim_episode\ncompile_episode_prompts\n_build_reroll_compiler_prompt\nreroll_single_clip"]
    end

    subgraph W3["Wave 3: Studio Server & SPA UI (Sequential after W2)"]
        FM["platodoom/films.py\nPOST /clips/compile raw dialogue_mode\nCSS/HTML #ccDialogueCheck\nJS effectiveKcDialogueMode + Mixed bar\nDraft Card per-clip toggle + guards\nRe-Roll + upload/tab reload safety"]
    end

    subgraph W4["Wave 4: Automated Verification Suite (Sequential after W3)"]
        T31["tests/test_fs031_per_clip_dialogue_controls.py\nUnit + Live HTTP FilmsLocalServer +\nAll 3 Backends + Verbatim + Fail-Fast +\nFS-028/030 Composition + Legacy Compat"]
        REG["Regression & Hygiene Gate\npytest FS-031 + FS-030 + FS-028 + Batch\nnode --check rendered Studio JS\nCold import <= 500 ms + Verbatim <= 10 ms"]
    end

    subgraph W5["Wave 5: Live Headless Browser E2E (Sequential after W4)"]
        PW["Scoped Playwright MCP E2E\nIsolated FilmsLocalServer on knightcore\nToggle + Tab/Upload + Voice Lock/Unlock +\nMixed Episode + PS2 Style + Guards + Publish +\nRe-Roll + 0 Console/Page Errors + Clean Teardown"]
    end

    VS --> EC
    CH --> EC
    CH --> FM
    EC --> FM
    FM --> T31
    T31 --> REG
    REG --> PW
```

### 4.2 Ordered Stage 3 Execution Steps (Single Implementer: `architecture-implementer`)

| Wave | Step | Parallel / Sequential | Concrete Deliverable & Exit Gate |
|---|---|---|---|
| **1** | **1A & 1B** | **Parallel** (independent leaf modules) | Edit `platodoom/visual_styles.py` (add `condition_aesthetics_markdown_for_dialogue`) AND `platodoom/channels.py` (add dialogue validators/resolvers, Unicode `count_spoken_words`, compound `_SPEAKER_ID_RE`, update `format_ref2va_prompt`, `validate_ref2va_prompt`, `validate_episode_manifest`, and channel-settings dialogue validation). Gate: `python3 -m py_compile platodoom/visual_styles.py platodoom/channels.py`. |
| **2** | **2A** | **Sequential** (depends on 1A + 1B) | Edit `platodoom/episode_compiler.py` (update `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, add `_build_dialogue_instructions`, update `_extract_channel_toggles`, `_compact_clip_voices_for_prompt`, `_build_clip_ref2va_prompt` with `verbatim` fail-fast, `compile_single_custom_clip`, `_build_episode_compiler_prompt`, `_validate_and_hydrate_compiled_clips`, `compile_verbatim_episode`, `compile_episode_prompts`, `_build_reroll_compiler_prompt`, `reroll_single_clip`). Gate: `python3 -m py_compile platodoom/episode_compiler.py`. |
| **3** | **3A** | **Sequential** (depends on 1B + 2A) | Edit `platodoom/films.py` (`POST /clips/compile` raw `dialogue_mode`, CSS/HTML `#ccDialogueCheck`, JS per-clip state/resolvers/composer/draft-card toggle/guards/Approve-bar Mixed summary/Re-Roll/upload-reload safety/official voiceover line). Gate: `python3 -m py_compile platodoom/films.py` + extract `<script>` from `_render_studio_html()` and pass `node --check`. |
| **4** | **4A -> 4B** | **Sequential** (depends on 3A) | Write comprehensive `tests/test_fs031_per_clip_dialogue_controls.py` covering every verification contract item in §5 below; run `pytest` across `test_fs031_per_clip_dialogue_controls.py`, `test_fs030_visual_retention_controls.py`, `test_fs028_visual_styles_and_zero_lora.py`, `test_batch_architecture_and_ui.py`, `test_batch_storage_and_compiler.py`; measure cold import (`<= 500 ms`) and Verbatim assembly (`<= 10 ms/clip`). |
| **5** | **5A** | **Sequential** (depends on 4B) | Launch isolated local `FilmsLocalServer` (temporary config dir + fake GCS seeded with `knightcore`, cast/assets/sets/voices, deterministic `agy_runner_fn`) and execute end-to-end browser test via scoped `playwright` MCP covering the full operator workflow; verify `0` console/page errors, `0` mutations to saved `knightcore` defaults, close browser, kill temp server, and confirm `git status` has zero untracked `.playwright-mcp/` or scratch files. |

---

## 5. Verification Contract (`{correct required outputs}` Mapping)

Every requirement in FS-031 §5 & §6 MUST be objectively proven by automated tests + live runtime checks:

| # | FS-031 Verification Criterion | Automated Test / Live Runtime Proof |
|---|---|---|
| **1** | **Per-Clip UI & Channel Default Isolation (§3.2, §6 #1)** | Live Playwright E2E + HTTP test: `knightcore` loads with `#ccDialogueCheck` unchecked; toggling ON survives asset upload & tab switch; attaching `<Voice 1>` locks ON (`Dialogue ON (Auto via Voice)`); detaching `<Voice 1>` unlocks and restores prior toggle state; **Compile & Add Clip** resets `#ccDialogueCheck` back to OFF (`knightcore` default); `~/.platodoom/config.json` and GCS `channels/knightcore/channel.json` remain strictly `"non_verbal_only"` (`0` mutations). |
| **2** | **Verbatim Official MiniMax-H3 Prompt Conditioning Across All 3 Backends & All 3 Entrypoints (§2, §3.4, §6 #2)** | Unit + HTTP tests inspecting exact prompts sent to `agy-local`, warm `qwen3.8-27b`, and `gemini` across `compile_single_custom_clip`, `compile_episode_prompts`, and `reroll_single_clip` on `knightcore` with legacy `"with zero spoken dialogue required"` aesthetics: confirms non-verbal clause stripped without mutating saved `aesthetics.md`, active Dialogue override present, official `(S1)`/`(S2)`/`(S1,S2)` + voice-description + `<d>[Language] ...</d>` + lip-closure + `says in an off-screen voiceover:` + `<scenetrans>`/`<cutoff>` + duration pacing rules present, and strictly `1` LLM call per compile. |
| **3** | **Compiled Output Hygiene & Official Multi-Speaker Scenarios (§5 #1, #3, #10)** | Tests verifying: (a) 0-voice talking clip produces `[reference generation]` (no `+ audio reference`), `0` `<Audio N>`, normalized `<d>[English] ...</d>` terminal punctuation, `0` `(Sx)`/`(S1,S2)` in `retention_analysis:`, `0` `<d>` in `overall_soundscape:` / `non_diegetic_music:`, accurate `spoken_dialogue` & `spoken_word_count`; (b) mixed-speaker clip with `<Audio 1>` for `(S1)` + voice-ref-free `(S2)` passes cleanly without inventing `<Audio 2>`; (c) non-English `<d>[Spanish] ¡Hola!</d>` and `<d>[Japanese] こんにちは。</d>` preserve original language verbatim with accurate non-zero `spoken_word_count`. |
| **4** | **Mixed-Clip Episode Lifecycle & Re-Roll Parity (§3.3, §5 #2, #4, §6 #3)** | Live `FilmsLocalServer` + Playwright E2E: 3-clip `knightcore` episode (Clip 1 `non_verbal_only`, Clip 2 `dialogue_allowed` 0 voices, Clip 3 `dialogue_allowed` `<Audio 1>`) publishes HTTP 200, enqueues to FIFO Batch Queue, persists per-clip `dialogue_mode` in GCS `episode.json`, displays accurate per-clip guard chips & `Dialogue: Mixed (2/3 clips ON)` on Approve bar, preserves `dialogue_mode` on clip reorder/delete, supports Draft Card toggle + Re-Roll honoring target clip's `dialogue_mode` while leaving sibling clips byte-for-byte intact — AND rejects `<d>` injected into Clip 1 with `HTTP 400 SPOKEN_WORDS_EXCEEDED` naming Clip 1. |
| **5** | **Legacy Pre-FS-031 Compatibility (§3.3, §4)** | Unit tests feeding pre-FS-031 `episode.json` fixtures (silent 0-voice, talking episode, and legacy voice-attached episode, all missing per-clip `dialogue_mode`) into `validate_episode_manifest`: `100%` pass cleanly and hydrate per-clip `dialogue_mode` deterministically. |
| **6** | **Fail-Fast Validation & Verbatim Parity (§3.4, §5 #5, #9, §6 #4)** | Tests asserting HTTP 400: invalid `dialogue_mode` (`"talk"`, `True`, `False`, `123`, `""`) -> `INVALID_DIALOGUE_MODE` across `/clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish`, `/settings`; unclosed `<d>`, stray `</d>`, nested `<d>`, empty `<d></d>`, missing `[Language]` (`<d>Hello.</d>`), `<d>` in `overall_soundscape:` or `non_diegetic_music:` -> `INVALID_DIALOGUE_SYNTAX`; spurious `[reference generation + audio reference]` with `0` voices -> `INVALID_REF2VA_SCHEMA`; compound `(S1,S2)` in `retention_analysis:` -> `INVALID_REF2VA_SCHEMA`; Verbatim talking clip compiles in `<= 10 ms` preserving `<d>[Language] ...</d>` verbatim (and zero truncated `<d>` in `summary:`); Verbatim silent clip containing `<d>` fails fast with `HTTP 400 SPOKEN_WORDS_EXCEEDED` (never silently deleted). |
| **7** | **FS-028 + FS-030 + FS-031 Composition & Non-Regression (§5 #8, §6 #5)** | Automated + Playwright E2E combining `Low-Poly PS2 3D CG` Base Zero-LoRA (`r34l1sm` OFF) + manual per-image FS-030 retention override + FS-031 per-clip `Dialogue ON` on the same clip; `100%` pass on `test_fs028_visual_styles_and_zero_lora.py`, `test_fs030_visual_retention_controls.py`, `test_batch_architecture_and_ui.py`, `test_batch_storage_and_compiler.py`; `node --check` passes on rendered Studio JS; cold import `<= 500 ms`; `0` uncaught browser console/page errors. |

