# Implementation Blueprint (Auto-Bridged Stage 2 for FS-047 Part 1 Run `20261229T000523-902-h5bd`)

## FS-047 PART 1 OF 3 Governance, Dialogue Guard, Set Fidelity & Acoustics Hygiene Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Fail fast with actionable diagnostic context; never silently invent dialogue, never overwrite an outdoor set with hallucinated hallway architecture/reverb, and add ZERO new runtime `.py` modules under `platodoom/` (preserving exact `RUNTIME_BUNDLE_MANIFEST` parity with `bin/platodoom.mjs`).
- **STRICT PART 1 SCOPE ONLY (`platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py` & Part 1 pytest suites):**
  - **IN SCOPE (ERR-03, ERR-04 [compiler/set/acoustics/voice-ref], ERR-05 [backend validation], R-05, FM-02..FM-04):**
    1. **Fail-Fast Empty-Dialogue Guard Under `voice_swap` (ERR-03, FM-02 — `platodoom/episode_compiler.py`, `platodoom/channels.py`):**
       - Add a deterministic spoken-dialogue detector for operator-authored `situation` text (detecting quoted dialogue, explicit speech verbs with spoken content like `says, ...` / `yells: ...` / `whispers ...`, or explicit `<d>...</d>` tags; pure physical-action text like `'<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs'` MUST be classified as having NO authored spoken dialogue!).
       - When `voice_mode == 'voice_swap'` during clip compilation (single-clip compile, full episode compile, or clip re-roll) AND `situation` contains NO authored spoken dialogue, fail fast with `FilmsValidationError('VOICE_SWAP_MISSING_SPOKEN_DIALOGUE', ..., status_code=400)` clearly explaining: (a) Voice Swap converts words typed in the clip situation box and ignores the reference audio's original words; (b) either type what the character should say in `situation`, OR switch the clip to **Precision Override** to lock an exact pre-recorded Voice Studio audio clip.
       - Tighten `_build_dialogue_instructions` for `voice_swap` so the compiler preserves ONLY the operator's authored spoken lines verbatim inside `<d>[Language] ...</d>` and is strictly forbidden from inventing extra/filler spoken sentences.
       - Keep existing `voice_swap` clips that ALREADY include authored spoken dialogue in `situation` (and all `precision_override` / `native` / `legacy_timbre` clips) working cleanly with zero regressions.
    2. **Default `fully_preserved` for Set References & Neutral Set Prompting (ERR-04, R-05, FM-04 — `platodoom/visual_styles.py`, `platodoom/episode_compiler.py`, `platodoom/channels.py`):**
       - Default uploaded `set` references (`kind == 'set'`, `role == 'reference'`) to **`fully_preserved`** on BOTH photorealistic AND stylized channels (matching `person`), while preserving explicit manual per-set override to `partially_preserved`, `attribute_transfer`, or `weak_reference` and keeping `style` references on `attribute_transfer` and pinned keyframes on `fully_preserved`.
       - Extend prompt-compiler system instructions and deterministic neutrality validation so whenever a `set` reference (`<Subject K>`) is attached as `fully_preserved`, the compiler refers strictly neutrally to the environment/location depicted in `<Picture K>` and NEVER fabricates unrequested indoor/corridor/hallway/fluorescent-ceiling/sterile-wall architecture from channel style adjectives (such as `'backrooms'` or `'sterile'`) unless those environment words were explicitly written by the operator.
    3. **Non-Hallucinated Room-Acoustics Auto-Classification (ERR-04, R-05, FM-04 — `platodoom/channels.py`, `platodoom/episode_compiler.py`):**
       - Audit EVERY caller of `resolve_room_acoustics_preset` across `platodoom/channels.py` and `platodoom/episode_compiler.py` (including episode manifest normalization where `clip_scene_hint` currently concatenates `prompt_text`!).
       - When `room_acoustics_preset == 'auto'`, pass ONLY operator-authored scene text (`situation` and `premise`) — NEVER LLM-generated `prompt_text` or `sfx_notes` — so compiler-hallucinated words like `'corridor'` can NEVER flip an outdoor or neutral scene into `hallway` (`0.85s` decay, `15%` wet) reverb. Explicit manual presets (`hallway`, `outdoor`, `subtle_room`, `dry`) and explicit operator keywords in `situation` (`'Walking down a school hallway'`) continue resolving deterministically.
    4. **Non-Blocking Voice-Reference Hygiene Advisories (ERR-04, FM-03 — `platodoom/voice_studio.py`, `platodoom/channels.py`):**
       - Add a deterministic helper evaluating voice-reference quality metadata (`duration_sec < 6.0` or `cleanup_applied is False` or synthetic-take origin) and surfacing structured non-blocking `voice_ref_advisories` in voice metadata / `voice_swap` resolution responses (so Part 2 UI and Part 3 telemetry can display them without rejecting valid existing voices).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/dialogue_assembler.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{2,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` verifying: (1) `ep_20261228134214`-style action-only `situation` (`'<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs'`) with `voice_mode='voice_swap'` fails fast with `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (HTTP 400) while explicit spoken dialogue in `situation` compiles cleanly with zero invented lines; (2) `set` references default to `fully_preserved` on both photorealistic and stylized channels while manual `partially_preserved` override works, and fabricated indoor/corridor/fluorescent prose over a `fully_preserved` set is rejected when absent from operator text; (3) episode manifest normalization & `resolve_room_acoustics_preset('auto', ...)` ignores hallucinated `'corridor'` words in `prompt_text` (resolving to `subtle_room` when `situation` has no hallway/outdoor words, while honoring explicit hallway/outdoor words in `situation`); (4) short (`5.44s`) or uncleaned (`cleanup_applied=False`) voice refs emit structured non-blocking `voice_ref_advisories`; (5) `RUNTIME_BUNDLE_MANIFEST` parity with `bin/platodoom.mjs` remains 100% green — plus update any legacy assertions in `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` that expected `set -> partially_preserved` or `voice_swap` without spoken lines so the entire test suite runs 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_047.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261229T000523-902-h5bd/refined-specification.md`, `wayfinder/20261229T000523-902-h5bd/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261229T000523-902-h5bd/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-047 Part 1 of 3

**Run ID:** `20261229T000523-902-h5bd`  
**Owner:** `architecture-planner` (sole Stage 2 planner; handed off directly to single-owner Stage 3 `architecture-implementer`)  
**Target Specification:** `functional_specification_047.md` — **Part 1 of 3 Scope Override** (`ERR-03`, `ERR-04` [compiler / set retention & prompting / room acoustics / voice-ref hygiene], `ERR-05` [backend validation], `R-05`, `FM-02`, `FM-03`, `FM-04`)  
**Authoritative Glossary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`

---

## 0. Architectural Governance, Spec Reconciliation & Scope Boundaries

### 0.1 Resolved Spec Discrepancies (Mandatory Authority Rulings)
Direct cross-audit of `wayfinder/20261229T000523-902-h5bd/refined-specification.md` against `wayfinder/20261229T000523-902-h5bd/codebase-map.md` surfaced two discrepancies resolved strictly in favor of the authoritative Part 1 contract:

1. **Authoritative Error Code Name (`ERR-03`, `FM-02`):**
   - `refined-specification.md` (lines 15 & 28) explicitly mandates **`VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`** (HTTP `400`).
   - `codebase-map.md` informally abbreviated this as `VOICE_SWAP_MISSING_DIALOGUE`.
   - **Binding Ruling:** Every Part 1 validator, error handler, and pytest assertion MUST emit and assert **`VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`** (never the abbreviated form).
2. **`platodoom/dialogue_assembler.py` Scope Boundary:**
   - `refined-specification.md` line 26 explicitly places `platodoom/dialogue_assembler.py` under **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH)** (deferred to Part 3).
   - **Binding Ruling:** `architecture-implementer` MUST NOT modify `platodoom/dialogue_assembler.py`. Its line `1504` fallback (`clip.get("situation") or clip.get("prompt")`) is documented in §7 as a Part 3 handoff item (and is benign whenever `clip["situation"]` is populated).

### 0.2 Strict Part 1 Mutable Surface vs. Forbidden Files

| Classification | Exact Files | Rationale |
|---|---|---|
| **Allowed Runtime Modules (4 existing files ONLY)** | `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py` | **ZERO new runtime `.py` files under `platodoom/`**. Preserves exact 183-entry lockstep parity between `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST`. |
| **Allowed Part 1 Test Suites** | **New:** `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`<br>**Aligned legacy suites:** `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`, `tests/test_scenes_sets_unification.py` | Verifies every Part 1 contract + `ep_20261228134214` end-to-end repro + keeps legacy tests 100% green without touching Part 2/3 code. |
| **STRICTLY FORBIDDEN IN PART 1 (DO NOT TOUCH)** | `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/dialogue_assembler.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `tests/test_fs046_part2_studio_voice_swap_ui.py`, `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py`, `.sandcastle/*` | Scoped to Part 2 (Studio UI & JS mirrors) and Part 3 (Colab notebooks & assembly/relay) to prevent cross-part drift and merge collisions. |

### 0.3 Physical & Operational Budgets (First-Principles Constraints)
- **Zero-Wasted-LLM-Call Invariant:** Pre-LLM validation (`validate_clip_voice_swap` -> `validate_voice_swap_dialogue_present`) MUST execute in `O(N)` regex time (`< 0.5 ms`) strictly BEFORE invoking `agy` / `gemini` / `qwen3.8-27b`, eliminating `100%` of wasted LLM latency (`15–45s` per call) on unauthored `voice_swap` requests.
- **Cold-Import & Memory Hygiene:** Pure Python stdlib ONLY in all new helpers (`re`, `math`, `typing`). **Zero** eager imports of `numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, or `google.*`. Cold import of `platodoom.visual_styles`, `platodoom.dialogue_assembler`, and `platodoom.voice_studio` MUST stay `<= 500 ms`.
- **Import-Cycle Prevention (Verified Module DAG):** `platodoom/voice_studio.py` imports `platodoom/channels.py` at module top level (`voice_studio.py:55`). Therefore, every call from `platodoom/channels.py` or `platodoom/episode_compiler.py` into `platodoom/voice_studio.py` MUST use a **lazy function-local import** (matching existing pattern at `channels.py:3507` and `channels.py:13633`).
- **GCS Network Roundtrip Budget (`{GCS Single Source of Truth}`):** `ChannelGCSStore.validate_episode_assets_on_gcs` MUST deduplicate `verify_voice_studio_reference_on_gcs` calls in a `Dict[Tuple[str, Optional[str]], Dict[str, Any]]` cache so multi-clip episodes sharing a voice pay strictly **`O(distinct_voices)`** GCS roundtrips while still attaching per-clip `clip_index`-tagged `voice_ref_advisories` to every clip referencing that voice. `list_reference_files(include_voices=True)` MUST preserve its **zero `head_object()`** single-listing invariant.
- **Immutable Legacy Invariants:**
  - `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17` (`test_fs046_part1:251`) MUST remain exact.
  - `compute_clip_compile_fingerprint` (`compiled_input_hash`, `EC-11`) MUST remain unaffected by additive non-blocking `voice_ref_advisories`.
  - `resolve_ref_image_size` MUST keep `set`-only stylized episodes on `"match"` (preserving Colab L4 VRAM budget).

---

## 1. System Architecture, Dataflow & Project Logic

### 1.1 End-to-End Part 1 Pipeline Dataflow

```mermaid
flowchart TD
    OP["Operator Request<br/>(situation, premise, visual_references,<br/>voice_mode, voice_swap, room_acoustics_preset)"]

    subgraph G1["Stage A — Pre-LLM Deterministic Guards (0 LLM Calls, < 1 ms)"]
        VM["channels.resolve_clip_voice_mode"]
        VVS["channels.validate_clip_voice_swap<br/>(EC-05 MULTI_SPEAKER_VOICE_SWAP_CONFLICT first;<br/>hydrates optional voice_ref_advisories)"]
        VDLG["channels.validate_voice_swap_dialogue_present<br/>(ERR-03 / ERR-05 / FM-02:<br/>fails fast HTTP 400 VOICE_SWAP_MISSING_SPOKEN_DIALOGUE<br/>if voice_mode=='voice_swap' & no authored speech)"]
        AC1["channels.resolve_room_acoustics_preset<br/>(ERR-04 / R-05 / FM-04:<br/>scans OPERATOR-ONLY situation/premise;<br/>expanded outdoor keywords; default subtle_room)"]
        VR["visual_styles.resolve_effective_visual_retention<br/>(ERR-04 / FM-04: kind=='set' auto-locks fully_preserved<br/>on photo & stylized; 0 false RAW_PHOTO advisory)"]
    end

    subgraph G2["Stage B — Compiler Prompt Assembly & Execution (episode_compiler.py)"]
        SYS["MINIMAX_H3_REF2VA_SYSTEM_PROMPT<br/>(+ STRICT ENVIRONMENT/SET-NEUTRALITY RULE)"]
        SLOT["_format_ref_slot_for_llm<br/>(set slot emits ENVIRONMENT-NEUTRAL lock)"]
        DLGI["_build_dialogue_instructions (Branch 0.5)<br/>(STRICT VERBATIM ONLY — zero invented lines/padding)"]
        LLM["LLM Backend (agy-local / gemini / qwen3.8-27b)<br/>OR Verbatim Fast Path (0 LLM calls)"]
    end

    subgraph G3["Stage C — Post-Compile Formatting & Structural Validation (channels.py)"]
        FMT["channels.format_ref2va_prompt<br/>(environment-neutral set prose; zero 'architectural' bias)"]
        VAL["channels.validate_ref2va_prompt<br/>(allows auto raw set fully_preserved;<br/>checks FABRICATED_ANATOMY_TERM;<br/>checks FABRICATED_SET_ARCHITECTURE_TERM when<br/>fully_preserved set ref attached)"]
        MAN["channels.validate_episode_manifest<br/>(operator-only clip_scene_hint — NEVER prompt_text;<br/>clean room_acoustics_resolved preserved)"]
    end

    subgraph G4["Stage D — Voice Library & GCS Publish Hygiene (voice_studio.py + channels.py)"]
        HYG["voice_studio.evaluate_voice_reference_hygiene<br/>(non-blocking: <6.0s, cleanup_applied=False, synthetic origin)"]
        LIST["ChannelGCSStore._item_from_gcs_ref_meta<br/>-> list_reference_files / VoiceStudioGCSStore.list_voices"]
        VER["voice_studio.verify_voice_studio_reference_on_gcs<br/>-> ChannelGCSStore.validate_episode_assets_on_gcs<br/>(O(distinct_voices) cached; per-clip advisories)"]
        PUB["ChannelGCSStore.publish_episode_manifest<br/>(returns additive voice_ref_advisories + normalized episode)"]
    end

    OP --> VM --> VVS --> VDLG
    VDLG -->|"Valid or non-voice_swap"| AC1
    AC1 --> VR --> SYS
    VR --> SLOT
    VDLG --> DLGI
    SYS --> LLM
    SLOT --> LLM
    DLGI --> LLM
    LLM --> FMT --> VAL --> MAN --> VER --> PUB
    HYG -.->|"lazy import"| VVS
    HYG -.->|"lazy import"| LIST
    HYG --> VER
```

### 1.2 Exact Root-Cause Elimination Mapping (`ep_20261228134214` End-to-End Trace)

| Live Defect on `ep_20261228134214` | Prior Broken Flow | New Part 1 Architectural Fix |
|---|---|---|
| **ERR-03 / ERR-05 / FM-02:** Action-only `situation` (`"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`) with `voice_id="trump"` fabricated 32 words of Backrooms dialogue | `validate_clip_voice_swap` passed -> `dialogue_mode` forced `"dialogue_allowed"` -> `_build_dialogue_instructions` asked for `22-34 words` -> LLM invented 32 words | `validate_voice_swap_dialogue_present` fails fast BEFORE LLM call (`0` LLM calls) with HTTP `400` `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` explaining `voice_swap` vs `precision_override`. When spoken lines ARE authored, `_build_dialogue_instructions` Branch 0.5 strictly forbids inventing/padding extra sentences. |
| **ERR-04 (i) / FM-04:** Outdoor flower-field set `IMG_2609.jpg` defaulted to `partially_preserved` and was overwritten with `"sterile backrooms corridor"` + `"overhead fluorescent panels"` | `resolve_effective_clip_provenance` returned `partially_preserved` for `set`; `validate_ref2va_prompt` rejected raw-set `fully_preserved`; prompt & defaults injected `"architectural"` wording; zero set-neutrality check | `set` auto-defaults to `fully_preserved` on photorealistic & stylized channels with `high_conflict_advisory=None`; `validate_ref2va_prompt` permits raw-set `fully_preserved`; system prompt, slot formatter, and default explanations become environment-neutral; `find_fabricated_set_architecture_terms` rejects unrequested indoor/corridor/backrooms/fluorescent/ceiling prose (`FABRICATED_SET_ARCHITECTURE_TERM`). |
| **ERR-04 (ii) / R-05 / FM-04:** `room_acoustics_preset="auto"` flipped from `subtle_room` to `hallway` (`0.85s` decay, `15%` wet) | `validate_episode_manifest` (`channels.py:9549`), `_validate_and_hydrate_compiled_clips` (`episode_compiler.py:3704`), and `apply_clip_post_compile_edit` (`channels.py:3996`) passed LLM-generated `prompt_text` into `resolve_room_acoustics_preset` | ALL callers in `channels.py` and `episode_compiler.py` pass **STRICTLY operator-authored** `situation`/`premise` into `resolve_room_acoustics_preset` & `validate_dialogue_track`. `_OUTDOOR_SCENE_ACOUSTICS_RE` expanded to open-air nature keywords (`field`, `meadow`, `flower`, `garden`, `sky`, etc.). Hallucinated words in `prompt_text` can NEVER alter `room_acoustics_resolved`. |
| **ERR-04 (iii) / FM-03:** `refs/voices/trump/voice_meta.json` (`duration_sec=5.44`, `cleanup_applied=False`, synthetic origin) passed silently with zero quality advisories | `verify_voice_studio_reference_on_gcs` and `_item_from_gcs_ref_meta` fetched `voice_meta.json` but discarded hygiene signals | `evaluate_voice_reference_hygiene` computes structured non-blocking `voice_ref_advisories` (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`) and surfaces them across voice listing, `validate_clip_voice_swap`, `compile_single_custom_clip`, `verify_voice_studio_reference_on_gcs`, `validate_episode_assets_on_gcs`, and `publish_episode_manifest`. |

---

## 2. Discrete Modules, Exact Contracts & Function Responsibilities

All edits live strictly inside the 4 existing pure-stdlib modules below. No new runtime modules are created.

---

### Module 1: `platodoom/visual_styles.py` (Set Retention Defaults & Environment-Neutral Explanations)

#### 1.1 `resolve_effective_clip_provenance(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]]) -> Dict[str, Any]` (`L1057-1160`)
- **Responsibility:** Deterministic provenance + auto-recommended retention marker resolver.
- **Exact Edits:**
  1. **Photorealistic branch (`L1096-1104`):** Change `"recommended_marker": "partially_preserved" if kind == "set" else "fully_preserved"` to `"recommended_marker": "fully_preserved"`. (`style` already returned `"attribute_transfer"` at `L1069`.)
  2. **Stylized raw-photo default branch (`L1151-1159`):** Change `"recommended_marker": "fully_preserved" if kind == "person" else "partially_preserved"` to `"recommended_marker": "fully_preserved" if kind in ("person", "set") else "partially_preserved"`.
  3. **Preserved Overrides (Unchanged):**
     - `kind == "style"` -> `"attribute_transfer"`.
     - Explicit `provenance_override == "raw_photo"` or `keep_as_is is False` -> `"partially_preserved"`.
     - Explicit `provenance_override == "stylized"` or `keep_as_is is True` -> `"fully_preserved"`.
     - `kind in ("prop", "weapon", "vehicle")` raw photo under stylization -> `"partially_preserved"`.
- **I/O Contract:** Unchanged keys `{provenance, stored_provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`.

#### 1.2 `resolve_effective_visual_retention(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` (`L887-946`)
- **Responsibility:** Resolves `Auto` vs explicit manual `retention_mode` and computes non-blocking conflict advisories.
- **Exact Edit (`L920`):**
  - Change:
    ```python
    elif kind != "person" and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized"):
    ```
    to:
    ```python
    elif kind not in ("person", "set") and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized"):
    ```
- **Invariants Verified:**
  - Raw `set` photo in `auto` mode on stylized channel -> `locked_marker == "fully_preserved"`, `is_manual_override == False`, `high_conflict_advisory is None`, `advisory_message == ""`.
  - Manual `set` downgrade (`retention_mode="partially_preserved" | "attribute_transfer" | "weak_reference"`) -> `is_manual_override == True`, `locked_marker == retention_mode`, `high_conflict_advisory is None`.
  - Raw `prop` / `weapon` / `vehicle` forced to `fully_preserved` or `provenance_override="stylized"` on stylized channel -> still emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` (preserving physics advisory for raw asset props/weapons/vehicles).
  - `style` forced to `fully_preserved` -> still emits `STYLE_REF_FULLY_PRESERVED`.
  - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) -> still `fully_preserved` with `high_conflict_advisory is None`.

#### 1.3 `build_default_retention_explanation(kind: str, marker: str, prov_info: Optional[Mapping[str, Any]] = None, is_stylized: bool = False, *, frame_role: str = "reference") -> str` (`L949-1054`)
- **Responsibility:** Generate positive-only, appearance-neutral AND environment-neutral default `retention_analysis` explanation clauses.
- **Exact Edits (`L1001, L1012, L1022, L1028` — remove all `"architectural"` bias from `set` defaults):**
  - `L1001` (`fully_preserved`, photorealistic `set`):
    `"preserves the location's spatial layout, environmental elements, ground/sky/surface details, and lighting consistently across the scene."`
  - `L1012` (`fully_preserved`, stylized raw `set`):
    `"preserves the environment's full spatial layout, visual elements, surface details, and lighting directly from the reference image."`
  - `L1022` (`partially_preserved`, photorealistic `set`):
    `"retains the location's spatial layout and recognizable environmental landmarks while adapting perspective and lighting to camera motion."`
  - `L1028` (`partially_preserved`, stylized `set`):
    `"retains the stylized environment's spatial layout while adapting framing and lighting to the camera movement."`
- **Verification:** Zero occurrences of `"architectural"`, any of the 17 `PROHIBITED_FABRICATED_ANATOMY_PATTERNS`, or any of the 20 `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS`.

---

### Module 2: `platodoom/voice_studio.py` (Deterministic Voice-Reference Hygiene Evaluator)

#### 2.1 New Public Constants (`L275` region, alongside `TRANSCRIPT_SANITY_MIN_DURATION_SEC`)
```python
RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC: float = 6.0
SYNTHETIC_VOICE_ORIGINS: Tuple[str, ...] = ("designed_voxcpm2", "designed_qwen3")
```

#### 2.2 New Pure Helper: `evaluate_voice_reference_hygiene`
- **Signature:**
  ```python
  def evaluate_voice_reference_hygiene(
      voice_meta: Optional[Mapping[str, Any]],
      *,
      voice_id: Optional[str] = None,
      rvc_model_gcs_path: Optional[str] = None,
      clip_index: Optional[int] = None,
  ) -> List[Dict[str, Any]]:
  ```
- **Responsibility:** Strictly **non-blocking** (NEVER raises) deterministic voice-reference quality evaluator for zero-shot `voice_swap` (and informational check when an RVC model is bound).
- **Exact Logic:**
  1. If `not isinstance(voice_meta, Mapping)`: return `[]`.
  2. Resolve:
     - `vid = str(voice_id or voice_meta.get("voice_id") or "").strip() or None`
     - `eff_rvc = str(rvc_model_gcs_path or voice_meta.get("rvc_model_gcs_path") or "").strip() or None`
     - `eff_severity = "info" if eff_rvc else "warning"`
     - `raw_dur = voice_meta.get("duration_sec")` -> parse finite float `dur_val` if `not isinstance(raw_dur, bool) and isinstance(raw_dur, (int, float)) and math.isfinite(float(raw_dur)) and float(raw_dur) > 0.0` else `None`.
     - `has_cleanup_key = "cleanup_applied" in voice_meta` and `cleanup_val = voice_meta.get("cleanup_applied")` (bool check `cleanup_val is False`).
     - `origin_val = str(voice_meta.get("origin") or "").strip()`
     - Shared details payload per advisory:
       ```python
       base_details = {
           "duration_sec": round(dur_val, 3) if dur_val is not None else None,
           "recommended_min_duration_sec": RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC,
           "cleanup_applied": cleanup_val if has_cleanup_key else None,
           "origin": origin_val or None,
           "has_rvc_model": bool(eff_rvc),
       }
       ```
  3. Evaluate 3 independent advisory rules (deterministic order):
     - **`VOICE_REF_SHORT_DURATION`:** Triggered when `dur_val is not None and dur_val < RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC` (`6.0`).
       - `message`: `f"Voice reference '{vid or 'voice'}' is {dur_val:.2f}s (< {RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC:.1f}s recommended for zero-shot Voice Swap; aim for 6–10s of clean speech for stable speaker likeness)."`
     - **`VOICE_REF_NOT_CLEANED`:** Triggered when `has_cleanup_key and cleanup_val is False`.
       - `message`: `f"Voice reference '{vid or 'voice'}' has cleanup_applied=false. Run Voice Studio Audio Hygiene (dereverb + denoise + normalize) on master_ref.wav before zero-shot Voice Swap to prevent background room tone from smearing likeness."`
     - **`VOICE_REF_SYNTHETIC_ORIGIN`:** Triggered when `origin_val in SYNTHETIC_VOICE_ORIGINS` (`"designed_voxcpm2"`, `"designed_qwen3"`).
       - `message`: `f"Voice reference '{vid or 'voice'}' originated from synthetic TTS ('{origin_val}'). Synthetic takes can reduce zero-shot Voice Swap likeness; consider cleaning a 6–10s sample or using Precision Override to lock the exact pre-recorded Voice Studio take."`
  4. Return list of dicts:
     ```python
     {
         "code": str,
         "severity": "warning" | "info",
         "voice_id": Optional[str],
         "clip_index": Optional[int],
         "message": str,
         "details": dict,
     }
     ```
- **Edge Cases Verified:**
  - `ep_20261228134214` (`trump`: `duration_sec=5.44`, `cleanup_applied=False`, `origin="cloned_recording"`): emits `VOICE_REF_SHORT_DURATION` + `VOICE_REF_NOT_CLEANED` (`severity="warning"`), returns 2 advisories without raising.
  - Synthetic take (`duration_sec=5.44`, `cleanup_applied=False`, `origin="designed_voxcpm2"`): emits all 3 codes (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`).
  - Clean reference (`duration_sec=8.0`, `cleanup_applied=True`, `origin="cloned_recording"`): emits `[]`.
  - Empty `{}` or `None`: emits `[]`.

#### 2.3 `verify_voice_studio_reference_on_gcs` (`L637-790`)
- **Exact Edit (`L778-790`):**
  Compute `advisories = evaluate_voice_reference_hygiene(voice_meta, voice_id=vid, rvc_model_gcs_path=eff_rvc_path, clip_index=clip_index)` and add `"voice_ref_advisories": advisories` to the returned dict.
- **Additive Compat:** All existing keys (`ok`, `voice_id`, `structured`, `master_ref_gcs_path`, `gcs_uri`, `generation`, `size_bytes`, `voice_meta`, `rvc_model_gcs_path`) stay untouched. Automatically surfaces in `VoiceStudioGCSStore.verify_voice_reference`.

#### 2.4 `VoiceStudioGCSStore.save_structured_voice` (`L5815-5828`)
- **Exact Edit:** Attach additive `"voice_ref_advisories": evaluate_voice_reference_hygiene(validated_meta, voice_id=vid, rvc_model_gcs_path=validated_meta.get("rvc_model_gcs_path"))` to the returned dict. (Zero extra GCS calls; pure in-memory evaluation of `validated_meta`.)

---

### Module 3: `platodoom/channels.py` (Spoken-Dialogue Detector, Set-Neutrality Validator, Operator-Only Room Acoustics & GCS Advisory Plumbing)

#### 3.1 Constants & Compiled Regexes (`L239-270`)
1. **Expand `_OUTDOOR_SCENE_ACOUSTICS_RE` (`L244-247`):**
   ```python
   _OUTDOOR_SCENE_ACOUSTICS_RE = re.compile(
       r"\b(?:street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza|"
       r"field|meadow|flowers?|garden|yard|lawn|hill|mountain|valley|desert|trail|open\s+air|sky)\b",
       flags=re.IGNORECASE,
   )
   ```
   - Preserves 100% compatibility with all existing outdoor matches and `test_fs046_part2`'s JS parity inputs.
2. **Keep `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L248-266`) UNTOUCHED at exact length 17.**
3. **Add `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` (separate constant, 20 longest-phrase-first word-bounded tuples):**
   ```python
   PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
       ("fluorescent panels", re.compile(r"\bfluorescent\s+panels?\b", flags=re.IGNORECASE)),
       ("fluorescent lighting", re.compile(r"\bfluorescent\s+light(?:ing|s)?\b", flags=re.IGNORECASE)),
       ("fluorescent ceiling", re.compile(r"\bfluorescent\s+ceilings?\b", flags=re.IGNORECASE)),
       ("fluorescent hum", re.compile(r"\bfluorescent\s+(?:hum|buzz|humming|buzzing)\b", flags=re.IGNORECASE)),
       ("dropped ceiling", re.compile(r"\bdrop(?:ped)?\s+ceilings?\b", flags=re.IGNORECASE)),
       ("ceiling tiles", re.compile(r"\bceiling\s+tiles?\b", flags=re.IGNORECASE)),
       ("office ceiling", re.compile(r"\boffice\s+ceilings?\b", flags=re.IGNORECASE)),
       ("sterile corridor", re.compile(r"\bsterile\s+corridors?\b", flags=re.IGNORECASE)),
       ("sterile hallway", re.compile(r"\bsterile\s+hallways?\b", flags=re.IGNORECASE)),
       ("sterile walls", re.compile(r"\bsterile\s+walls?\b", flags=re.IGNORECASE)),
       ("sterile room", re.compile(r"\bsterile\s+(?:room|interior)\b", flags=re.IGNORECASE)),
       ("windowless walls", re.compile(r"\bwindowless\s+walls?\b", flags=re.IGNORECASE)),
       ("backrooms", re.compile(r"\bbackrooms?\b", flags=re.IGNORECASE)),
       ("fluorescent", re.compile(r"\bfluorescent\b", flags=re.IGNORECASE)),
       ("corridor", re.compile(r"\bcorridors?\b", flags=re.IGNORECASE)),
       ("hallway", re.compile(r"\bhallways?\b", flags=re.IGNORECASE)),
       ("stairwell", re.compile(r"\bstairwells?\b", flags=re.IGNORECASE)),
       ("linoleum", re.compile(r"\blinoleum\b", flags=re.IGNORECASE)),
       ("drywall", re.compile(r"\bdrywall\b", flags=re.IGNORECASE)),
       ("ceiling", re.compile(r"\bceilings?\b", flags=re.IGNORECASE)),
   )
   ```
   - Deliberately excludes generic `"room"`, `"indoor"`, bare `"wall"` (`"stone wall"`, `"shield wall"`), and bare `"sterile"` (`"sterile color palette"` in style openings), preventing false positives across all legacy suites (`test_fs046_part1`, `test_fs038`, `test_fs043`, `test_scenes_sets_unification`).
4. **Spoken-Dialogue Detector Regexes (for `has_explicit_spoken_dialogue_input`):**
   - `_DOUBLE_QUOTED_SPEECH_RE = re.compile(r'(?:"([^"\n]*?\w[^"\n]*?)"|“([^”\n]*?\w[^”\n]*?)”|«([^»\n]*?\w[^»\n]*?)»|「([^」\n]*?\w[^」\n]*?)」|『([^』\n]*?\w[^』\n]*?)』)')`
   - `_SINGLE_QUOTED_SPEECH_RE = re.compile(r"(?<!\w)['‘](?!\s)([^'’\n]*?\w[^'’\n]*?)(?<!\s)['’](?!\w)")` (plus check `len(re.findall(r"\w", inner)) >= 2 or bool(re.search(r"[.!?]", inner))` to avoid `'n'` in `rock 'n' roll` and zero matches on contractions/possessives like `he's`, `don't`, `dog's`, `cats'`, `'90s`)
   - `_DIALOGUE_COLON_DIRECTIVE_RE = re.compile(r"\b(?:say|says|saying|said|yell|yells|yelling|yelled|shout|shouts|shouting|shouted|whisper|whispers|whispering|whispered|ask|asks|asking|asked|reply|replies|replying|replied|exclaim|exclaims|exclaimed|mutter|mutters|muttered|scream|screams|screamed|announce|announces|announced|declare|declares|declared|sing|sings|rap|raps|chant|chants|tell|tells|told|speak|speaks|spoken|dialogue|line|voiceover|vo)\b[^.\n]{0,48}:\s*(?=\S*\w)", flags=re.IGNORECASE)`
   - `_DIALOGUE_COMMA_VERB_RE = re.compile(r"\b(?:says|say|said|yells|yell|yelled|shouts|shout|shouted|whispers|whisper|whispered|asks|ask|asked|replies|reply|replied|exclaims|exclaim|exclaimed|mutters|mutter|muttered|screams|scream|screamed|announces|announce|announced|declares|declare|declared|sings|sing)\b\s*,\s*(?!(?:and|but|then|while|as|before|after)\b)\S*\w", flags=re.IGNORECASE)`
   - `_DIALOGUE_DIRECT_VERB_RE = re.compile(r"\b(?:says|say|said|yells|yell|yelled|shouts|shout|shouted|whispers|whisper|whispered|mutters|mutter|muttered|exclaims|exclaim|exclaimed|replies|reply|replied|asks|ask|asked|screams|scream|screamed|chants|chant)\b\s+(?P<tail>[^.;\n]+)", flags=re.IGNORECASE)`
   - `_NON_SPEECH_VERB_TAIL_STARTERS: frozenset[str]` = `{"to", "at", "in", "into", "with", "toward", "towards", "from", "for", "about", "by", "on", "off", "out", "up", "down", "over", "back", "away", "across", "through", "under", "softly", "quietly", "loudly", "angrily", "calmly", "nervously", "excitedly", "enthusiastically", "silently", "wildly", "frantically", "furiously", "gently", "barely", "nothing", "something", "anything", "everything", "and", "but", "or", "while", "as", "before", "after", "then"}`

#### 3.2 New Pure Helper: `has_explicit_spoken_dialogue_input(text: str) -> bool`
- **Responsibility:** Deterministic O(N) classifier returning `True` iff operator-authored text contains actual spoken words/dialogue content.
- **Decision Order:**
  1. Empty/blank `text` -> `False`.
  2. Any `_DIALOGUE_BLOCK_RE` match whose inner text (after stripping leading `[Language]`) contains `\w` -> `True`.
  3. Any `_DOUBLE_QUOTED_SPEECH_RE` match -> `True`.
  4. Any `_SINGLE_QUOTED_SPEECH_RE` match where `len(re.findall(r"\w", inner)) >= 2 or re.search(r"[.!?]", inner)` -> `True`.
  5. `_DIALOGUE_COLON_DIRECTIVE_RE.search(text)` -> `True`.
  6. `_DIALOGUE_COMMA_VERB_RE.search(text)` -> `True`.
  7. For each match `m` of `_DIALOGUE_DIRECT_VERB_RE.finditer(text)`:
     - Strip `tail = m.group("tail").strip()`.
     - Strip leading `<Subject N>` / `<Picture N>` tags; if empty or lacks `\w`, continue.
     - Extract first word token `m_w = re.match(r"([A-Za-z']+)", tail)`; if `m_w` and `m_w.group(1).lower() in _NON_SPEECH_VERB_TAIL_STARTERS`, continue.
     - Otherwise return `True`.
  8. Default -> `False`.

#### 3.3 New Pure Validator: `validate_voice_swap_dialogue_present`
- **Signature:**
  ```python
  def validate_voice_swap_dialogue_present(
      operator_text: str,
      *,
      voice_swap: Optional[Mapping[str, Any]] = None,
      clip_index: Optional[int] = None,
  ) -> None:
  ```
- **Responsibility:** Fail-fast boundary gate (`ERR-03`, `ERR-05`, `FM-02`).
- **Behavior:** Calls `has_explicit_spoken_dialogue_input(operator_text)`. On `False`, raises:
  - `FilmsValidationError("VOICE_SWAP_MISSING_SPOKEN_DIALOGUE", ..., status_code=400)`
  - Message explicitly states:
    1. Voice Swap converts spoken words typed in the clip `situation` box and ignores the attached Voice Studio reference audio's original words (`ref_text`);
    2. Either type what the character should say in `situation` (quotes, `says: ...`, or `<d>[English] ...</d>`), OR switch this clip to **Precision Override** (`dialogue_track.mode='voice_studio_locked'`) to lock an exact pre-recorded Voice Studio audio clip, OR mute/unlink the voice for a silent clip.
  - `details`:
    ```python
    {
        "clip_index": clip_index,
        "voice_id": str((voice_swap or {}).get("voice_id") or "").strip() or None,
        "voice_mode": "voice_swap",
        "has_stored_ref_text": bool(str((voice_swap or {}).get("ref_text") or "").strip()),
        "recommended_actions": [
            "add_spoken_dialogue_in_situation",
            "switch_to_precision_override",
            "mute_or_unlink_voice_for_silent_clip",
        ],
    }
    ```

#### 3.4 `validate_clip_voice_swap` (`L3480-3771`)
- **Exact Edit:**
  - Extend the existing lazy `from platodoom.voice_studio import (...)` (`L3507`) to also import `evaluate_voice_reference_hygiene`.
  - Extract optional non-blocking hygiene metadata hint from `vs_map.get("voice_meta")` (if `Mapping`) overlaid with top-level optional keys on `vs_map` (`duration_sec`, `cleanup_applied`, `origin`) — and if absent, from the matched speaking `visual_references` entry's optional `voice_meta` / `voice_duration_sec` / `voice_cleanup_applied` / `voice_origin`.
  - Compute `advisories = evaluate_voice_reference_hygiene(vmeta_hint, voice_id=resolved_voice["voice_id"], rvc_model_gcs_path=eff_rvc, clip_index=clip_index)` when `vmeta_hint` has any of `("duration_sec", "cleanup_applied", "origin")`, else `[]`.
  - Include `"voice_ref_advisories": advisories` on the returned `voice_swap` dict. (Zero effect on `compute_clip_compile_fingerprint`.)

#### 3.5 New Pure Scanner: `find_fabricated_set_architecture_terms`
- **Signature:**
  ```python
  def find_fabricated_set_architecture_terms(
      prompt_or_sections: Union[str, Mapping[str, str]],
      *,
      allowed_source_text: str = "",
      sections_to_check: Sequence[str] = (
          "subject_definitions",
          "retention_analysis",
          "summary",
          "detailed_description",
          "overall_soundscape",
      ),
  ) -> List[Dict[str, str]]:
  ```
- **Responsibility:** Exact structural mirror of `find_fabricated_anatomy_terms` (`L3774-3835`), scanning `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS`:
  - Strips `<d>...</d>` spoken spans (`_DIALOGUE_BLOCK_RE.sub(" ", sec_text)`) before matching.
  - Exempts any pattern matched in `allowed_source_text` (operator-authored `situation` / `premise`).
  - Tracks `occupied_spans` per section so longer phrases (`"fluorescent panels"`, `"sterile corridor"`) subsume shorter tokens (`"fluorescent"`, `"corridor"`) without duplicate entries.
  - Returns `[{"section": ..., "term": ..., "matched": ...}, ...]`.

#### 3.6 `format_ref2va_prompt` (`L6142-6161`)
- **Exact Edits (`L6148, L6152`):** Replace `"architectural surfaces"` and `"architectural context"` with environment-neutral wording:
  - `L6148`: `f"<Subject {s_slot}> is the environment in <Picture {pic_slot}>, preserving its full spatial layout, environmental elements, surface details, and lighting."`
  - `L6152`: `f"<Subject {s_slot}> is the environment in <Picture {pic_slot}>, supplying spatial layout and environmental context."`

#### 3.7 `validate_ref2va_prompt` (`L6644-6653` & `L6931-6954`)
- **Exact Edit 1 (`L6644`):**
  Change `if is_stylized and kind not in ("style", "person"):` to `if is_stylized and kind not in ("style", "person", "set"):`.
- **Exact Edit 2 (`L6931-6954`, Section 7 neutrality gate):**
  Immediately after the existing `find_fabricated_anatomy_terms` check (when `enforce_appearance_neutrality` is `True`):
  - Check whether any attached `set` reference (`entry["kind"] == "set"` and `entry["frame_role"] == "reference"`) resolves to `locked_marker == "fully_preserved"` (using `resolve_effective_visual_retention(entry["ref"], visual_style)["locked_marker"] == "fully_preserved"`).
  - If YES, call `set_arch_violations = find_fabricated_set_architecture_terms(sections, allowed_source_text=operator_text)`.
  - On non-empty `set_arch_violations`, raise:
    ```python
    FilmsValidationError(
        "FABRICATED_SET_ARCHITECTURE_TERM",
        (
            f"{clip_prefix}{first_v['section']}: contains unrequested fabricated indoor/set architecture term "
            f"'{first_v['matched']}' ('{first_v['term']}') over a fully_preserved set reference. "
            "Describe the attached set strictly neutrally from <Picture K> pixels without inventing corridors, hallways, ceilings, or fluorescent lighting."
        ),
        status_code=400,
        details={
            "clip_index": clip_index,
            "section": first_v["section"],
            "term": first_v["term"],
            "matched": first_v["matched"],
            "violations": set_arch_violations,
        },
    )
    ```

#### 3.8 `apply_clip_post_compile_edit` (`L3993-4000`)
- **Exact Edit:**
  - Replace:
    ```python
    if "room_acoustics_preset" in patch:
        ac_res = resolve_room_acoustics_preset(
            updated.get("room_acoustics_preset"),
            scene_text=str(updated.get("situation") or updated.get("prompt") or ""),
        )
        updated["room_acoustics_preset"] = ac_res["requested_preset"]
        updated["room_acoustics_resolved"] = ac_res
    ```
    with:
    ```python
    eff_ac_req = str(updated.get("room_acoustics_preset") or "auto").strip().lower()
    if "room_acoustics_preset" in patch or ("situation" in patch and eff_ac_req == "auto"):
        ac_res = resolve_room_acoustics_preset(
            updated.get("room_acoustics_preset"),
            scene_text=str(updated.get("situation") or ""),
        )
        updated["room_acoustics_preset"] = ac_res["requested_preset"]
        updated["room_acoustics_resolved"] = ac_res
    ```
  - **Guarantee:** NEVER falls back to compiled `updated.get("prompt")`, and keeps `auto` acoustics synchronized when the operator edits `situation`.

#### 3.9 `validate_episode_manifest` (`L9544-9575` & `L9716-9727`)
- **Exact Edit 1 (PRIMARY SMOKING GUN #1 — `L9544-9559`):**
  Remove `prompt_text` from `clip_scene_hint`:
  ```python
  clip_scene_hint = " ".join(
      part
      for part in (
          str(raw_clip.get("situation") or "").strip(),
          str(manifest.get("premise") or "").strip(),
      )
      if part
  )
  ```
  Pass this clean operator-only `clip_scene_hint` into BOTH `resolve_room_acoustics_preset(raw_acoustics, scene_text=clip_scene_hint)` (`L9558`) AND `validate_dialogue_track(..., scene_text=clip_scene_hint)` (`L9573`).
- **Exact Edit 2 (`L9716-9727`, flat-prompt fallback neutrality gate):**
  When `enforce_appearance_neutrality` is `True` and `norm_refs` contains at least one `kind == "set"` (`frame_role == "reference"`) with `locked_marker == "fully_preserved"`, also run `find_fabricated_set_architecture_terms({"prompt": prompt_text}, allowed_source_text=clip_operator_text)` and raise `FABRICATED_SET_ARCHITECTURE_TERM` on violations.

#### 3.10 `ChannelGCSStore` Voice Hygiene Plumbing (`L12770-12833`, `L13626-13723`, `L13805-13825`)
1. **`_item_from_gcs_ref_meta` (`L12770-12833`):**
   - For structured voices (`structured_voice_id`): lazily import `evaluate_voice_reference_hygiene` from `platodoom.voice_studio` and set:
     ```python
     item["voice_ref_advisories"] = evaluate_voice_reference_hygiene(
         vmeta,
         voice_id=structured_voice_id,
         rvc_model_gcs_path=item.get("rvc_model_gcs_path"),
     )
     ```
   - For flat legacy voices (`else:`): set `item["voice_ref_advisories"] = []`.
   - **Automatic downstream fan-out:** Populates `list_reference_files(include_voices=True)`, `VoiceStudioGCSStore.list_voices()`, `VoiceStudioGCSStore.get_voice()`, and Studio `/api/channels/<cid>/references` with **0 extra GCS calls**.
2. **`validate_episode_assets_on_gcs` (`L13626-13723`):**
   - Replace `verified_voice_keys: set[Tuple[str, Optional[str]]] = set()` with `verified_voice_results: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}` and `collected_voice_advisories: List[Dict[str, Any]] = []`.
   - For each `voice_swap` clip:
     - If `dedup_k not in verified_voice_results`, call `verify_voice_studio_reference_on_gcs(gcs, v_key, rvc_model_gcs_path=rvc_p, clip_index=c_idx_int)` once and cache in `verified_voice_results[dedup_k]`.
     - Retrieve `cached_v_res = verified_voice_results[dedup_k]`, clone each advisory from `cached_v_res.get("voice_ref_advisories") or []` with `"clip_index": c_idx_int`, and append to `collected_voice_advisories`.
   - Return `{"ok": True, "verified_count": len(checked), "assets": checked, "voice_ref_advisories": collected_voice_advisories}`.
3. **`publish_episode_manifest` (`L13805-13825`):**
   - Add `"voice_ref_advisories": list(verified_assets.get("voice_ref_advisories") or [])` to the returned dict. (Additive key; zero extra GCS I/O; passes directly through `FilmsLocalServer` HTTP JSON response.)

---

### Module 4: `platodoom/episode_compiler.py` (All 4 Compiler Entrypoints, System Prompt, Slot Formatter & Dialogue Instructions)

#### 4.1 Imports (`L25-120`)
Add to the existing `from platodoom.channels import (...)` block:
- `find_fabricated_set_architecture_terms`
- `has_explicit_spoken_dialogue_input`
- `validate_voice_swap_dialogue_present`

#### 4.2 `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L147-156`)
- Append `STRICT ENVIRONMENT / SET-NEUTRALITY RULE (MANDATORY — ZERO FABRICATED INDOOR ARCHITECTURE OVER ATTACHED SETS)` immediately after `STRICT APPEARANCE-NEUTRALITY RULE`:
  - States that attached `set` references (`<Picture k>`, `<Subject s>`) may depict outdoor fields, meadows, beaches, streets, nature, or indoor locations and that the compiler does not inspect pixels.
  - Explicitly prohibits inventing indoor architecture terms (`backrooms`, `corridor`, `hallway`, `stairwell`, `fluorescent`, `fluorescent panels`, `fluorescent lighting`, `fluorescent ceiling`, `fluorescent hum`, `ceiling`, `dropped ceiling`, `ceiling tiles`, `office ceiling`, `sterile walls`, `windowless walls`, `sterile corridor`, `sterile hallway`, `sterile room`, `linoleum`, `drywall`) derived from channel style adjectives when a `set` reference is attached unless explicitly authored by the operator.
  - Instructs neutral phrasing (`the environment depicted in <Picture k>`) preserving visible layout, ground/sky/surface details, lighting, and scene-grounded soundscape.

#### 4.3 `_format_ref_slot_for_llm` (`L1393-1405`)
- Update `raw_k == "set"` branch to emit:
  ```python
  set_neutral_tag = (
      f"set (location environment) [ENVIRONMENT-NEUTRAL — rely 100% on <Picture {slot}> pixels; "
      "the photo may be an outdoor open-air scene or an indoor space; NEVER fabricate unrequested "
      "corridors, hallways, backrooms, fluorescent panels/hum, ceilings, drywall, linoleum, or "
      "sterile walls unless explicitly written by the operator]"
  )
  ```
  - **Test Compatibility Note:** Preserves leading prefix `"set (location environment)"` so `test_fs038_part1_compiler_and_studio.py:172` (`raw_desc.startswith("set")`) continues matching cleanly.

#### 4.4 `_build_dialogue_instructions` — Branch 0.5 (`L1990-2004`)
- Replace the permissive pacing instruction under `eff_vmode == "voice_swap"` with an explicit anti-fabrication rule:
  - `"- ZERO INVENTED DIALOGUE (STRICT VERBATIM AUTHORING): Transcribe ONLY the operator's authored spoken line(s) from SITUATION verbatim inside <d>[{lang}] ...</d>. NEVER invent, fabricate, extrapolate, or pad extra spoken sentences, banter, or filler lines to meet a word-count target; if the operator authored a short line in a 10s or 15s clip, keep ONLY those exact spoken words and fill remaining duration with silent physical action and post-speech lip closure."`
  - `f"- Clip duration capacity ({c_frames}f / {dur:.2f}s): keep delivery naturally paced within this clip's duration (reference ceiling {pacing_hint}; NEVER pad shorter operator-authored speech up to this range)."`

#### 4.5 Wiring Across ALL 4 Public Compilation Entrypoints

| # | Entrypoint | Exact Line Anchor | Required Part 1 Wiring |
|---|---|---|---|
| **1** | `compile_single_custom_clip` | `L5946-5962`, `L6128`, `L6424` | **(a) Pre-LLM Guard (after `validate_clip_voice_swap`):** Define `dialogue_guard_text = " ".join(p for p in (situation_text, raw_prompt_text) if p)`. If `eff_voice_mode == "voice_swap"`, call `validate_voice_swap_dialogue_present(dialogue_guard_text, voice_swap=norm_voice_swap, clip_index=c_idx)` — fires BEFORE both verbatim and LLM paths (`0` LLM calls on error).<br>**(b) Operator-Only Acoustics Hint:** Define `acoustics_scene_hint = situation_text if situation_text else (raw_prompt_text if (raw_prompt_text and not is_ref2va_prompt(raw_prompt_text)) else "")` and pass `scene_text=acoustics_scene_hint` into `resolve_room_acoustics_preset` & `validate_dialogue_track` (preventing pasted Ref2VA prompts from biasing `auto` acoustics).<br>**(c) Additive Advisories:** Include `"voice_ref_advisories": list((norm_voice_swap or {}).get("voice_ref_advisories") or [])` in both verbatim (`L6128`) and LLM (`L6424`) return dicts. |
| **2** | `compile_episode_prompts` | `L4538-4560` | Inside the pre-LLM `for idx in range(1, clip_count + 1)` validation loop right after `validate_clip_voice_swap`:<br>Compute operator-only text `clip_op_text_i = " ".join(p for p in (c_req_sit, c_seed_text, premise) if p)` (extracting `request["clips"][idx-1]["situation"]` if present and `clip_seeds[idx-1]["text"]` if present).<br>If `c_vm_i == "voice_swap"`, call `validate_voice_swap_dialogue_present(clip_op_text_i, voice_swap=c_vs_i, clip_index=idx)` BEFORE LLM call (`0` LLM calls on error).<br>Also pass `scene_text=clip_op_text_i` (instead of bare `premise`) into `validate_dialogue_track` at `L4556`. |
| **3** | `_validate_and_hydrate_compiled_clips` (also covers `compile_verbatim_episode`) | `L3703-3736` | **(a) SMOKING GUN #2 FIX (`L3703-3706`):** Remove `str(rc.get("detailed_description") or rc.get("prompt") or "").strip()` from `clip_scene_text`! Compute strictly operator-only `clip_scene_text = " ".join(p for p in (str(rc.get("situation") or "").strip(), c_premise) if p)` and pass into BOTH `resolve_room_acoustics_preset` (`L3706`) AND `validate_dialogue_track` (`L3733`).<br>**(b) Verbatim Episode Guard (`L3721`, right after `validate_clip_voice_swap`):** When `clip_voice_mode == "voice_swap"` and `not level2_enabled`, compute `verb_dialogue_text = " ".join(p for p in (str(rc.get("situation") or "").strip(), c_premise, str(rc.get("detailed_description") or rc.get("prompt") or "").strip()) if p)` and call `validate_voice_swap_dialogue_present(verb_dialogue_text, voice_swap=norm_clip_vswap, clip_index=idx)`. (For `level2_enabled=True`, `compile_episode_prompts` already enforced the operator-only pre-LLM guard.) |
| **4** | `reroll_single_clip` | `L4897-4915`, `L5133`, `L5490` | **(a) Honor Direct `request["situation"]`:** Compute `req_situation = str(request.get("situation") or "").strip() if ("situation" in request and request.get("situation") is not None) else None`, and `effective_situation = req_situation if req_situation is not None else str(existing_clip.get("situation") or "").strip()`.<br>**(b) Pre-LLM Guard (after `validate_clip_voice_swap`):** Compute `reroll_op_dialogue_text = " ".join(p for p in (effective_situation, instruction, (str(validated_draft.get("premise") or "").strip() if req_situation is None else ""), (str(request.get("prompt") or "").strip() if (not level2_enabled and str(request.get("prompt") or "").strip()) else "")) if p)`. If `target_voice_mode == "voice_swap"`, call `validate_voice_swap_dialogue_present(reroll_op_dialogue_text, voice_swap=norm_target_vswap, clip_index=target_idx)` BEFORE both verbatim and LLM branches (`0` LLM calls on error).<br>**(c) Operator-Only Acoustics Hint (`L4903-4906`):** `reroll_scene_hint = " ".join(p for p in (effective_situation, instruction, (str(validated_draft.get("premise") or "").strip() if req_situation is None else "")) if p)` (never scans old or new compiled `prompt`).<br>**(d) Persist `effective_situation`:** When `effective_situation` is non-empty, set `new_clip["situation"] = effective_situation` in both verbatim (`L5133`) and LLM (`L5490`) branches. |

---

## 3. Dependency Graph & Execution DAG

### 3.1 Static Module Dependency Graph (Zero Circular Imports)

```mermaid
graph LR
    VS["platodoom/visual_styles.py<br/>(Pure stdlib; Level 0)"]
    CH["platodoom/channels.py<br/>(Pure stdlib; Level 1)"]
    VSt["platodoom/voice_studio.py<br/>(Pure stdlib; Level 2)"]
    EC["platodoom/episode_compiler.py<br/>(Pure stdlib; Level 2)"]

    CH -->|"top-level import"| VS
    VSt -->|"top-level import"| CH
    EC -->|"top-level import"| VS
    EC -->|"top-level import"| CH
    CH -.->|"LAZY function-local import<br/>(validate_clip_voice_swap,<br/>_item_from_gcs_ref_meta,<br/>validate_episode_assets_on_gcs)"| VSt
```

**Cycle Safety Proof:** Top-level imports form a strict DAG (`visual_styles` <- `channels` <- `{voice_studio, episode_compiler}`). All reverse calls (`channels` -> `voice_studio`) remain strictly function-local lazy imports, preserving zero circular-import risk and `<= 500 ms` cold import.

### 3.2 Implementation & Verification Execution DAG (Single-Owner Stage 3 `architecture-implementer`)

Explicit separation of **parallel-eligible implementation nodes** (independent modules with zero shared write surfaces) vs. **strictly sequential integration & verification gates**:

```mermaid
flowchart TD
    START(("Stage 3 Start<br/>(architecture-implementer)"))

    subgraph W1["Wave 1 — Leaf Foundation Modules (Parallelizable / Independent Edits)"]
        T1["Node 1A: platodoom/visual_styles.py<br/>- set -> fully_preserved (photo & stylized)<br/>- exclude set from RAW_PHOTO advisory<br/>- environment-neutral set explanations"]
        T2["Node 1B: platodoom/voice_studio.py<br/>- RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC=6.0<br/>- SYNTHETIC_VOICE_ORIGINS<br/>- evaluate_voice_reference_hygiene()<br/>- wire verify_voice_studio_reference_on_gcs<br/>  & save_structured_voice"]
    end

    subgraph W2["Wave 2 — Core Domain Contracts & Validators (Sequential: depends on 1A + 1B)"]
        T3["Node 2: platodoom/channels.py<br/>- expand _OUTDOOR_SCENE_ACOUSTICS_RE<br/>- PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS<br/>  (keep ANATOMY_PATTERNS == 17)<br/>- has_explicit_spoken_dialogue_input()<br/>- validate_voice_swap_dialogue_present()<br/>- find_fabricated_set_architecture_terms()<br/>- validate_clip_voice_swap() hygiene advisories<br/>- format_ref2va_prompt() neutral set defaults<br/>- validate_ref2va_prompt() raw set + set arch gate<br/>- apply_clip_post_compile_edit() operator-only acoustics<br/>- validate_episode_manifest() remove prompt_text from acoustics<br/>- ChannelGCSStore (_item_from_gcs_ref_meta,<br/>  validate_episode_assets_on_gcs, publish_episode_manifest)"]
    end

    subgraph W3["Wave 3 — Compiler Wiring (Sequential: depends on Node 2)"]
        T4["Node 3: platodoom/episode_compiler.py<br/>- MINIMAX_H3_REF2VA_SYSTEM_PROMPT set neutrality<br/>- _format_ref_slot_for_llm() set neutrality<br/>- _build_dialogue_instructions() Branch 0.5 anti-fabrication<br/>- _validate_and_hydrate_compiled_clips() operator-only acoustics + verbatim guard<br/>- compile_episode_prompts() pre-LLM dialogue guard<br/>- reroll_single_clip() pre-LLM dialogue guard + request.situation<br/>- compile_single_custom_clip() pre-LLM dialogue guard + advisories"]
    end

    subgraph W4["Wave 4 — Test Authoring & Legacy Alignment (Parallelizable across test files; depends on Node 3)"]
        T5["Node 4A: NEW tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py<br/>(All 4 workstreams + ep_20261228134214 repro + bundle/import checks)"]
        T6["Node 4B: Update legacy assertions in 5 existing Part 1 / core test files<br/>(test_fs046_part1, test_fs030, test_fs038_part1, test_fs043_part2, test_scenes_sets_unification)"]
    end

    subgraph W5["Wave 5 — Live Runtime Verification Gates (Sequential: depends on 4A + 4B)"]
        T7["Node 5A: Execute full Part 1 + core pytest / unittest suite<br/>(7 suites + new FS-047 Part 1 suite — 100% green)"]
        T8["Node 5B: Scope, Hygiene & Parity Gate<br/>- git diff --name-only strictly within Part 1 allowlist<br/>- 0 new runtime .py files; 183-entry RUNTIME_BUNDLE_MANIFEST parity<br/>- subprocess cold import <= 500 ms, 0 heavy imports"]
    end

    START --> T1
    START --> T2
    T1 --> T3
    T2 --> T3
    T3 --> T4
    T4 --> T5
    T4 --> T6
    T5 --> T7
    T6 --> T7
    T7 --> T8
```

### 3.3 Sequential vs. Parallel Path Summary
- **Parallel Wave 1 (`visual_styles.py` ∥ `voice_studio.py`):** Zero mutual dependencies; both are pure-stdlib leaf edits relative to Part 1's new contracts.
- **Sequential Spine (`Wave 1 -> channels.py -> episode_compiler.py`):** `channels.py` consumes `visual_styles.py`'s `set -> fully_preserved` rule and lazily imports `voice_studio.evaluate_voice_reference_hygiene`; `episode_compiler.py` imports `validate_voice_swap_dialogue_present` and `find_fabricated_set_architecture_terms` from `channels.py`.
- **Parallel Wave 4 (New FS-047 test suite ∥ 5 legacy test alignments):** Independent test files, all gated on Wave 3 completion.
- **Sequential Wave 5 (Test Execution -> Diff/Parity/Import Gate):** Final live runtime verification ensuring zero `{errors}`, verified `{correctness}`, and exact `{correct required outputs}`.

---

## 4. Legacy Test Alignment Matrix (Exact Files & Line Numbers)

All line numbers empirically verified against HEAD of this worktree:

| Test File | Exact Lines | Prior Legacy Assertion | Exact Part 1 Update |
|---|---|---|---|
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | `L214` | `_neutral_llm` emits `<Subject 3> (appears in [Shot 1]): partially_preserved` for `living_room.png` (`kind="set"`, auto). | Change `<Subject 3>` mock retention line to `fully_preserved - retains room layout consistently from the reference image.` |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | `L384-392` | Asserts `set_ref` auto-locks to `partially_preserved` on `ps2` and `set_locked` emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. | Assert `set_ref` auto-locks to `fully_preserved` with `high_conflict_advisory is None`; assert manual `set_ref` downgrade to `partially_preserved` works cleanly; test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on raw `prop` (`_make_cat_refs()[1]`, `cat_tower.png`) locked to `fully_preserved`. |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | `L511` | `compile_single_custom_clip` uses `voice_mode="voice_swap"` with action-only `situation="Character greets viewers enthusiastically."`. | Update `situation` to include authored speech: `'Character greets viewers enthusiastically and says, "Welcome back to the studio."'` |
| `tests/test_fs030_visual_retention_controls.py` | `L189, L191, L200, L204-209` | Asserts `set` auto-locks to `partially_preserved` (photo & `ps2_vs`) and `raw_set_forced` triggers `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. | Update `set` auto-lock assertions (`L189`, `L200`) to `fully_preserved` (with `high_conflict_advisory is None`); switch `raw_set_forced` (`L204-209`) to raw `weapon`/`prop` (`_make_ref("sword.png", kind="weapon", provenance="raw_photo", retention_mode="fully_preserved")`). |
| `tests/test_fs030_visual_retention_controls.py` | `L376-389` | Tests auto-mode raw-photo `fully_preserved` rejection under stylization using `kind="set"`. | Switch fixture to `kind="prop"` (`_make_ref("crate.png", kind="prop", slot=1, provenance="raw_photo", retention_mode="auto")`), which remains auto-locked to `partially_preserved` under stylization. |
| `tests/test_fs038_part1_compiler_and_studio.py` | `L759, L787` | `L759` marks `set` with `fully_preserved` as WRONG; `L787` `_dropping_llm` emits `partially_preserved` for `set`. | Update `L759` to `<Subject 3> (appears in [Shot 1]): partially_preserved - WRONG (set auto-locks to fully_preserved).` and `L787` to `fully_preserved`. |
| `tests/test_fs038_part1_compiler_and_studio.py` | `L1045-1059` | Tests `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` with `kind="set"` (`IMG_2608.jpg`). | Switch fixture to `kind="prop"` (`_make_ref("chair.jpg", kind="prop", provenance="raw_photo", ...)`), and add explicit assertion that raw `set` (`IMG_2608.jpg`, `retention_mode="auto"`) auto-locks to `fully_preserved` with `high_conflict_advisory is None`. **(Leave `L1173, L1266` JS harness untouched — it tests `films.py`, which is Part 2!)** |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | `L1322, L1586` | Mock LLM emits `<Subject 3>: partially_preserved` for auto-mode courtyard `set`. | Update `<Subject 3>` lines to `fully_preserved`. |
| `tests/test_scenes_sets_unification.py` | `L128` | Hardcoded prompt emits `<Subject 1>: partially_preserved` for `refs/scenes/dyckman.png` (`kind="set"`, auto). | Update `L128` to `fully_preserved`. |
| `tests/test_fs028_visual_styles_and_zero_lora.py` & `tests/test_fs031_per_clip_dialogue_controls.py` | N/A | Empirically audited: `test_fs028` uses `kind="person"` (`keep_as_is=False`) and zero `set` refs; `test_fs031` uses zero `set` refs. | **Zero edits expected** — run in Wave 5 to confirm 100% green! |

---

## 5. New Part 1 Test Suite Specification (`tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`)

`architecture-implementer` MUST author and run `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` covering 5 crisp test groups:

1. **Group 1 — Spoken-Dialogue Detector & Fail-Fast `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` Across All 4 Compiler Entrypoints (`ERR-03`, `ERR-05`, `FM-02`):**
   - Exhaustive detector matrix (`has_explicit_spoken_dialogue_input`):
     - **Must return `False`:** `""`, `"   "`, `"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`, `"Character greets viewers enthusiastically."`, `"<Subject 1> shouts loudly at the sky, and runs away."`, `"<Subject 1> whispers softly to <Subject 2> in the dark."`, `"<Subject 1> inspects the dog's bowl and doesn't blink."`, `"<d>[English]</d>"`.
     - **Must return `True`:** `'<Subject 1> says, "Tremendous flower field!"'`, `"<Subject 1> yells: Get back here!"`, `"<Subject 1> says, Watch out behind you!"`, `"<Subject 1> whispers we need to leave now"`, `"Dialogue: Move out."`, `"<Subject 1> (S1) says, <d>[English] Hello world.</d>"`, `'<Subject 1> shouts “Hold the line!”'`, `"<Subject 1> shouts 'Run now!'"`.
   - All 4 compilation entrypoints (`compile_single_custom_clip` LLM & verbatim, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip` LLM & verbatim) raise `FilmsValidationError` with `code == "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"`, `status_code == 400`, `llm_calls == 0`, actionable message mentioning both typing spoken lines in `situation` and switching to **Precision Override**, and `details` including `voice_id`, `has_stored_ref_text`, and `recommended_actions`.
   - Ordering invariant: 2 speaking swapped voices + action-only `situation` STILL fails with `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (`EC-05`) first!
   - Non-`voice_swap` modes (`precision_override`, `native`, `legacy_timbre`) with action-only `situation` continue compiling cleanly!
   - Prompt inspection: `voice_swap` LLM prompt includes `ZERO INVENTED DIALOGUE` directive forbidding filler lines beyond operator-authored speech.

2. **Group 2 — Default `fully_preserved` for `set` References & Set-Neutrality Guard (`ERR-04`, `FM-04`):**
   - `resolve_effective_clip_provenance` & `resolve_effective_visual_retention` resolve `kind="set"` (`frame_role="reference"`) to `fully_preserved` with `high_conflict_advisory is None` across `photorealistic`, `low_poly_ps2`, `claymation`, and custom stylized (`red-blue-surrealism`) channels.
   - Explicit manual per-set overrides (`partially_preserved`, `attribute_transfer`, `weak_reference`) and `keep_as_is=False` / `provenance_override="raw_photo"` remain honored.
   - `style` stays `attribute_transfer`; pinned keyframes stay `fully_preserved`; raw `prop`/`weapon`/`vehicle` under stylization stays `partially_preserved` (and still emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` if forced to `fully_preserved`).
   - `build_default_retention_explanation` and `format_ref2va_prompt` emit zero `"architectural"` wording on `set` defaults.
   - Compiler system prompt & `_format_ref_slot_for_llm` inject `ENVIRONMENT-NEUTRAL` directives for `set` slots.
   - `find_fabricated_set_architecture_terms` & `validate_ref2va_prompt` reject all 20 fabricated indoor/corridor/backrooms/fluorescent/ceiling/drywall/linoleum terms with `FABRICATED_SET_ARCHITECTURE_TERM` when a `fully_preserved` `set` ref is attached and the term is absent from `operator_text`, while exempting: (a) terms explicitly authored in `operator_text`, (b) terms spoken inside `<d>...</d>`, and (c) clips with NO `fully_preserved` set ref (or manually downgraded `partially_preserved` set ref).
   - `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17` verified intact.

3. **Group 3 — Non-Hallucinated `room_acoustics_preset="auto"` Across All Part 1 Callers (`ERR-04`, `R-05`, `FM-04`):**
   - `resolve_room_acoustics_preset("auto", ...)` resolves open-air outdoor words (`field`, `meadow`, `flower field`, `garden`, `sky`, `street`, `rooftop`) -> `"outdoor"` (`0.05` wet, `0.18s` decay), explicit hallway words (`hallway`, `corridor`, `tunnel`, `stairwell`) -> `"hallway"` (`0.15` wet, `0.85s` decay), and neutral/action-only text -> `"subtle_room"` (`0.10` wet, `0.35s` decay). Explicit manual presets (`hallway`, `outdoor`, `subtle_room`, `dry`) always override text.
   - **`validate_episode_manifest` regression proof:** Manifest with action-only `situation` (`"<Subject 1> emerges from behind the green tube..."`) and compiled `prompt` containing `"sterile backrooms corridor with hallway echo"` + `room_acoustics_preset="auto"` resolves `room_acoustics_resolved["resolved_preset"] == "subtle_room"` (NEVER `"hallway"`!).
   - **`_validate_and_hydrate_compiled_clips` / `compile_episode_prompts` regression proof:** LLM returning `"corridor"` in `detailed_description` while operator `premise`/`situation` has no hallway words resolves `room_acoustics_resolved["resolved_preset"] == "subtle_room"`.
   - **`apply_clip_post_compile_edit` regression proof:** Editing `room_acoustics_preset="auto"` on a clip with empty `situation` and `"corridor"` inside `prompt` resolves `"subtle_room"` (NEVER scans `prompt`!); editing `situation` to `"Standing in a sunny flower field"` re-resolves `auto` to `"outdoor"`.

4. **Group 4 — Non-Blocking Voice-Reference Hygiene Advisories (`ERR-04`, `FM-03`):**
   - `evaluate_voice_reference_hygiene` direct unit matrix:
     - `duration_sec=5.44`, `cleanup_applied=False`, `origin="cloned_recording"` -> `[VOICE_REF_SHORT_DURATION, VOICE_REF_NOT_CLEANED]`, `severity="warning"`.
     - `duration_sec=5.44`, `cleanup_applied=False`, `origin="designed_voxcpm2"` -> all 3 codes (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`).
     - `duration_sec=8.0`, `cleanup_applied=True`, `origin="cloned_recording"` -> `[]`.
     - `rvc_model_gcs_path="refs/voices/v1/rvc/m.pth"` with short/uncleaned WAV -> `severity="info"`.
   - Loopback GCS end-to-end verification (reusing `test_fs046_part1`'s loopback HTTP GCS pattern):
     - `ChannelGCSStore.list_reference_files(category="voices", include_voices=True)` and `VoiceStudioGCSStore.list_voices()` surface `voice_ref_advisories` with 0 `head_object()` calls.
     - `verify_voice_studio_reference_on_gcs`, `ChannelGCSStore.validate_episode_assets_on_gcs` (including 2 clips sharing 1 voice verifying deduplicated GCS calls + both `clip_index=1` and `clip_index=2` tagged), and `ChannelGCSStore.publish_episode_manifest` return non-blocking `voice_ref_advisories` while publishing `ok=True`!
     - `validate_clip_voice_swap` and `compile_single_custom_clip` surface `voice_ref_advisories` when voice metadata is supplied without requiring GCS I/O.

5. **Group 5 — Exact `ep_20261228134214` End-to-End Repro + Bundle Parity & Cold-Import Budget:**
   - Reconstructs exact `ep_20261228134214` inputs (`red-blue-surrealism` stylized channel, `<Subject 1>` = `tiniman_ortho.jpeg` with `voice_id="trump"`, `<Subject 2>` = `IMG_2609.jpg` raw outdoor set, `refs/voices/trump/voice_meta.json` with `duration_sec=5.44`, `cleanup_applied=False`, `origin="designed_voxcpm2"`):
     1. Action-only `situation` fails fast BEFORE LLM call (`0` calls) with `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`.
     2. Adding explicit spoken dialogue (`'<Subject 1> emerges from behind the green tube in the flower field, runs toward camera, and yells: "Tremendous day out here!"'`) compiles cleanly: `<Subject 2>` locks to `fully_preserved` with `high_conflict_advisory is None`; rogue LLM injecting `"sterile backrooms corridor"` or `"overhead fluorescent panels"` fails fast with `FABRICATED_SET_ARCHITECTURE_TERM`; clean neutral LLM output compiles with `room_acoustics_resolved == "outdoor"` (or `"subtle_room"` when `"flower field"` omitted — NEVER `"hallway"`), passes `validate_episode_manifest`, and `publish_episode_manifest` succeeds (`ok=True`) while returning structured non-blocking `voice_ref_advisories` (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`)!
   - Verifies exact 183-entry `RUNTIME_BUNDLE_MANIFEST` parity with `bin/platodoom.mjs` and subprocess cold-import `<= 500 ms` with 0 eager ML/DSP imports.

---

## 6. `{correct required outputs}` Acceptance Criteria for Stage 3 Sign-Off

1. `pytest` / `unittest` passes **100% GREEN** across ALL 8 suites:
   - `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`
   - `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`
   - `tests/test_fs030_visual_retention_controls.py`
   - `tests/test_fs038_part1_compiler_and_studio.py`
   - `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`
   - `tests/test_scenes_sets_unification.py`
   - `tests/test_fs028_visual_styles_and_zero_lora.py`
   - `tests/test_fs031_per_clip_dialogue_controls.py`
2. `git diff --name-only` contains ONLY the 4 allowed runtime files (`platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/voice_studio.py`) + Part 1 test files (zero edits to `films.py`, `dialogue_assembler.py`, `bundle.py`, `bin/platodoom.mjs`, notebooks, or Part 2/3 tests).
3. Subprocess cold-import of `platodoom.visual_styles`, `platodoom.dialogue_assembler`, `platodoom.voice_studio` completes in `<= 500 ms` with `0` heavy ML/DSP imports loaded.
4. `RUNTIME_BUNDLE_MANIFEST` parity check between `platodoom/bundle.py` and `bin/platodoom.mjs` passes with exact 183 entries.

---

## 7. Cross-Part Handoff Notes (Deferred to Parts 2 & 3 — DO NOT IMPLEMENT IN PART 1)

1. **Part 2 (`platodoom/films.py` & `tests/test_fs046_part2_studio_voice_swap_ui.py`):**
   - Sync `resolveEffectiveVisualRetentionJS` (`films.py:10843-10875`) so `kind === "set"` auto-locks to `"fully_preserved"` with `advisory_code = null` (matching Python `visual_styles.py`), and update `tests/test_fs038_part1_compiler_and_studio.py:1173, 1266` and `tests/test_fs046_part2_studio_voice_swap_ui.py:690-691` to test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on a raw `prop`/`weapon`.
   - Sync `resolveRoomAcousticsPresetJS` (`films.py:11187-11200`) with the expanded `_OUTDOOR_SCENE_ACOUSTICS_RE` keywords (`field`, `meadow`, `flower`, `garden`, `yard`, `lawn`, `hill`, `mountain`, `valley`, `desert`, `trail`, `open air`, `sky`).
   - Add client-side UI banner/guard in `{Custom Clip Builder}` distinguishing `voice_swap` (type spoken dialogue in `situation`; ignores reference clip's words) vs `precision_override` (exact pre-recorded Voice Studio audio), surface `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` cleanly, and render non-blocking `voice_ref_advisories` chips on Voice Library items & publish responses.
   - Update `tests/test_fs046_part2_studio_voice_swap_ui.py:914` (`"situation": "Updated rooftop speech for clean re-compile!"`) to include explicit spoken dialogue (e.g. `'says, "Updated rooftop speech for clean re-compile!"'`) now that verbatim `reroll_single_clip` enforces `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`.
2. **Part 3 (`platodoom/dialogue_assembler.py`, `notebooks/*.ipynb`, `platodoom/films_colab.py`):**
   - Update `platodoom/dialogue_assembler.py:1504` (`ensure_episode_dialogue_tracks_assembled`) from `str(clip.get("situation") or clip.get("prompt") or "")` to `str(clip.get("situation") or "")` so even Precision-Override clips with omitted `situation` never fall back to scanning `prompt`.
   - Remediate `ERR-01` (true Seed-VC v2.0 / verified conversion engine), `ERR-02` (`f0_condition=False` for speech), and `ERR-06` (mandatory perceptual verification sign-off).

