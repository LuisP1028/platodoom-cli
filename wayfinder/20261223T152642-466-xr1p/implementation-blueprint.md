# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261223T152642-466-xr1p`)

## FS-028 Governance, Official MiniMax-H3 Prompt Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain terms (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`). Fix architectural root causes directly; reject band-aid regex prose rejectors, silent `0.0 -> 0.75` fallbacks, or silent backend switches.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-028 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `platodoom/films_colab.py`, `platodoom/batch_queue.py`, `platodoom/gcs_storage.py`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, any new helper module under `platodoom/` kept synced in `RUNTIME_BUNDLE_MANIFEST` across `platodoom/bundle.py`, `bin/platodoom.mjs`, and `tests/test_fs015_local_control_plane.py`, plus focused tests).
- **Mandatory FS-028 Functional & Operational Contracts (Sections 2–8):**
  1. **Revisited LLM vs. Thin 6-Section Structural Wrapper Split (§2–§3):** Teach the single-call LLM prompt-writing node MiniMax-H3's official Ref2VA 6-section specification (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` + `Pika-H3-Flex` Example 7) so it authors the semantic content of `subject_definitions`, `summary`, `retention_analysis` (all 4 official visual markers `fully_preserved`/`partially_preserved`/`attribute_transfer`/`weak_reference` + audio `reference` + mandatory `- <explanation>` clauses + accurate shot scopes), dedicated pre-`[Shot 1]` `style_opening` (1–2 positive plain-English sentences), `detailed_description`, `overall_soundscape`, and (when native music is enabled) `non_diegetic_music` in strictly **`1` LLM call** (`0` extra writer/critic/hidden-retry hops). Shrink the deterministic wrapper (`format_ref2va_prompt`) to canonical 6-header assembly, placing `style_opening` on its own dedicated line immediately above `[Shot 1]` (including Verbatim mode — fix Verbatim's leading `[Shot 1]` collision), `[reference generation]` / `+ audio reference` prefix, strict `r34l1sm` inclusion ONLY when `use_realism_lora=True`, locking `non_diegetic_music: N/A` when external bed is active, and deterministic slot/marker integrity. STOP overwriting LLM-authored `subject_definitions` and `retention_analysis` with hardcoded stubs. Zero fragile prose-blacklist rejection hacks that cause random compile failures.
  2. **Contradiction-Free Inputs at the Source (§3.1):** When a non-photorealistic style is active, withhold/supersede live-action visual `Look & Lighting` lines from `aesthetics.md` (preserving motion/physics and sound DNA), translate `"Handheld"` camera presets into medium-neutral framing/angle intent, pass explicit per-slot role + provenance (`raw_photo` vs `stylized` vs `style`), and pass the true active aspect ratio (`9:16` or `16:9`) across Episode Compile, Custom Clip Builder, and Single-Clip Re-Roll (fixing the live hardcoded `768x1344 16:9` defect).
  3. **Whole-Episode Visual Style, Channel Default & UI Controls (§4.1):** Keep `{Custom Clip Builder}` inside the active channel (no standalone tab). Persist optional channel default visual style in channel settings (`knightcore` stays Photorealistic default); allow whole-episode visual style override via a **starter dropdown** (`Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + **freeform plain-English style box** (explicitly NO Save Custom Preset CRUD UI). Whenever no style is set, default cleanly to Photorealistic Realism LoRA. Auto-switch stylized episodes to the **Base Model (Zero Realism LoRA)** production profile with a prominent visible UI badge and an in-UI **`20` vs `30` steps** selector (default `30`). Allow `8-Step Turbo LoRA` stylized drafts (zero Realism LoRA, zero `r34l1sm`) with a clear non-blocking advisory. Preserve style across Single-Clip Re-Roll and flag stale clips cleanly if the user changes episode style mid-draft.
  4. **Way A (Uploaded Pre-Stylized Provenance) + Way B (Dedicated `Styles` Tab) (§4.2):**
     - **Way A (Method 1 Only):** Leave `platodoom/person_ortho.py` and the Gemini photorealistic ortho preview flow **100% untouched**. On direct as-is uploads to `People` / `Assets`, allow marking `Already stylized` (+ optional style label), persisted in GCS custom object metadata (returned by bucket listings with `0` extra `head_object` calls), plus a 1-click per-clip toggle (`Raw photo -> restyle` vs `Already in target style -> keep as-is`, automatically falling back to restyle when saved style label differs from active episode style).
     - **Way B (`Styles` Tab):** Add a dedicated `Styles` tab in both Reference Library and visual reference picker backed by `refs/styles/` in GCS (upload, list, thumbnail/media, delete, manifest validation, GCS preflight, and notebook asset resolution). Every attached Style Reference counts toward MiniMax-H3's hard `1..9` visual (`<= 12` mixed total) ceiling, is bound as `<Subject S>` strictly for visual treatment (never cast/layout), and always uses `attribute_transfer` (no Strong vs. Loose toggle). Attaching a Style Reference while text style is blank also triggers Base Zero-LoRA mode cleanly.
  5. **Colab Zero-LoRA Truthfulness & `0`-Byte Unused Realism LoRA Download (§4.3):** Reuse tracked `notebooks/MiniMax_H3_Episode_Engine.ipynb` and `notebooks/MiniMax_H3_Episode_Batch.ipynb` (zero extra notebooks). For stylized Base episodes (`use_realism_lora=False`), omit `LoraLoaderModelOnly` completely, never inject `r34l1sm`, honor exact `20` or `30` steps (`res_multistep`, `beta`, `CFG=1.0`, canonical `shift_video=12.0`, `shift_audio=3.0`), fix ALL `realism_lora_strength or 0.75` / `<= 0.0 -> 0.75` falsy coercions across `platodoom/films_colab.py` and both notebooks, support `ref_image_size` (`match` for raw photos being restyled; `max` when all character/prop refs are already stylized), and resolve `refs/styles/<name>` cleanly. Discover the episode manifest BEFORE downloading Realism LoRA in `MiniMax_H3_Episode_Engine.ipynb`, and download Realism LoRA lazily on-demand in `MiniMax_H3_Episode_Batch.ipynb` so stylized runs download **`0` Realism LoRA bytes**.
- **Runtime Verification Hygiene:** Measure cold boot (`<= 500 ms` across `platodoom.films`, `platodoom.channels`, `platodoom.episode_compiler`), run real isolated unit/integration tests covering all 3 compiler entrypoints, Verbatim mode, Re-Roll, `Styles` CRUD + cap enforcement, GCS provenance metadata, legacy manifest deserialization, and both notebooks' generated ComfyUI graph + download-order logic, AND boot the real local `platodoom films` HTTP server in an isolated temp home and verify the new UI controls via scoped `playwright` MCP (`0` JS console errors, live DOM interaction). Close the browser and stop any temp server cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/rsi/`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_028.md`
- Refined Specification & Codebase Map: `wayfinder/20261223T152642-466-xr1p/refined-specification.md`, `wayfinder/20261223T152642-466-xr1p/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261223T152642-466-xr1p/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Contracts & Execution DAG — Functional Specification 028

**Run ID:** `20261223T152642-466-xr1p`  
**Owner:** `architecture-planner` (Sole Stage 2 Unified Architecture Planner)  
**Downstream Single-Owner Implementer:** `architecture-implementer` (Sole Stage 3 Implementer — zero parallel merge collision risk)  
**Governing Specification:** [functional_specification_028.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T152642-466-xr1p/functional_specification_028.md) & [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T152642-466-xr1p/wayfinder/20261223T152642-466-xr1p/refined-specification.md)  
**Grounded Codebase Discovery:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T152642-466-xr1p/wayfinder/20261223T152642-466-xr1p/codebase-map.md)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T152642-466-xr1p/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. System Architecture, Dataflow & Project Logic

### 1.1 Architectural Thesis & Root-Cause Remediations
FS-028 resolves five live architectural root causes preventing stylized Ref2VA video delivery in `platodoom films` without introducing multi-hop LLM chains, brittle prose-policing regex blacklists, extra Colab notebooks, or regressions to photorealistic `knightcore`, Gemini orthographic portraits (`platodoom/person_ortho.py`), Character Swap, or `{Public TikTok-Style Website}`:

1. **Inversion Fix (Single-Call Semantic LLM Writer + Thin Structural Wrapper):**
   - **LLM Prompt-Drafting Node (`platodoom/episode_compiler.py` + `platodoom/gemini_compiler.py`):** Upgraded to teach MiniMax-H3's official 6-section Ref2VA specification (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` + `Pika-H3-Flex` Example 7) and return a single structured JSON payload containing `subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description`, `overall_soundscape`, and optional `non_diegetic_music` in **strictly `1` LLM call** across `agy-local`, warm `qwen3.8-27b`, and `gemini` (zero extra writer/critic/hidden-retry hops).
   - **Thin Structural Wrapper (`platodoom/channels.py:format_ref2va_prompt`):** Stops overwriting LLM-authored `subject_definitions:` and `retention_analysis:` with bare hardcoded stubs (`<Subject N> (appears in [Shot 1]): fully_preserved.`). Instead performs strictly mechanical 6-header assembly, places `style_opening` on its **own dedicated line immediately above `[Shot 1]`** (including Verbatim mode), prepends `[reference generation]` / `[reference generation + audio reference]`, inserts `r34l1sm` **strictly and exclusively** when `use_realism_lora == True`, locks `non_diegetic_music: N/A` when `external_bed_only`, normalizes `<Subject 1..K>` / `<Picture 1..K>` / `<Audio 1..M>` slot bijection, and enforces official marker hygiene without creative-prose regex blacklists.
2. **Contradiction-Free Inputs at the Source (`platodoom/visual_styles.py`):**
   - Pure-stdlib domain module (`< 1.5 ms` import overhead) owning built-in visual style presets, whole-episode visual style resolution (channel default vs. explicit per-episode override vs. Style-Ref-triggered stylization), selective `aesthetics.md` conditioning (withholding live-action `- **Look & Lighting:**` while preserving `- **Motion & Physics:**` and `- **Sound:**` when stylized), medium-neutral camera intent translation (stripping `"Handheld"` rig phrasing while retaining angle/movement intent), reference provenance matching, `ref_image_size` eligibility (`match` vs. `max`), and truthful `9:16` / `16:9` aspect framing across all three Ref2VA compiler entrypoints (eliminating the live hardcoded `768x1344 16:9` bug at `episode_compiler.py:1094`).
3. **Whole-Episode Style & Automatic Zero-Realism-LoRA Base Production Routing:**
   - Adds `base_30step` and `base_20step` Base Zero-LoRA production profiles (`workflow_mode="final_base_zero_lora"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`, `lora_repo=""`, `lora_filename=""`, `sampler="res_multistep"`, `scheduler="beta"`, canonical `shift_video=12.0`, `shift_audio=3.0`, backing notebook `notebooks/MiniMax_H3_Episode_Engine.ipynb`).
   - Selecting any non-photorealistic visual style (or attaching a `Styles` reference image) auto-switches production rendering from `realism_30step` to `base_30step` (with a direct in-UI **`20` vs `30` steps** selector defaulting to `30` and prominent `Base Model · Zero Realism LoRA · Stylized` badge), while preserving opt-in `turbo_8step` fast stylized drafts (zero Realism LoRA, zero `r34l1sm`, non-blocking advisory).
4. **Reference Provenance (Way A) + Dedicated `Styles` Category (Way B) Within `1..9` Visual Cap:**
   - **Way A (Method 1 Only):** Leaves `platodoom/person_ortho.py` and `/api/ortho/*` **100% untouched**. Direct as-is uploads to `people` / `assets` persist `provenance` (`"raw_photo"` | `"stylized"`) and optional `style_label` in GCS custom object metadata via existing `FilmsGCSStore.put_file_streaming(..., custom_metadata=...)`. Bucket listings (`list_objects`) return `meta["metadata"]` directly (`0` extra `head_object` roundtrips). Attached chips default to `Raw photo → restyle` unless `provenance == "stylized"` AND `style_label` matches active episode style, with a 1-click per-clip toggle.
   - **Way B (`Styles` Tab):** First-class `styles` category backed by `gs://<bucket>/refs/styles/` (already allowed by `gcs_storage.py:CANONICAL_GCS_PREFIXES`). Bound as `<Subject S>` strictly for visual rendering treatment via fixed `attribute_transfer` (no Strong vs. Loose UI toggle), consuming `1` slot of MiniMax-H3's hard `1..9` visual (`<= 12` combined) ceiling.
5. **Colab Zero-LoRA Truthfulness & `0`-Byte Unused Realism LoRA Download:**
   - Reuses existing tracked `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`), `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`), and `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` Turbo draft) — zero new notebooks.
   - Eliminates ALL `realism_lora_strength or 0.75` and `<= 0.0 -> 0.75` falsy coercions across `platodoom/films_colab.py` and both notebooks.
   - In `MiniMax_H3_Episode_Engine.ipynb`: discovers `episode.json` in Cell 3 **before** downloading Realism LoRA so Base Zero-LoRA episodes download **`0` Realism LoRA bytes** and construct a ComfyUI graph with **zero `LoraLoaderModelOnly` node**, explicit `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)`, exact `20` or `30` steps, zero `r34l1sm`, and truthful `ref_image_size`.
   - In `MiniMax_H3_Episode_Batch.ipynb`: gates boot Realism LoRA download on `QUEUED_PROFILES_AT_BOOT` (`bj_profile` covering metadata, `0` `get_json` reads) and downloads Realism LoRA lazily on-demand inside `build_episode_clip_graph` only if a photorealistic `realism_30step` job is later claimed during the same warm session.

---

### 1.2 End-to-End Runtime Dataflow Diagram

```mermaid
flowchart TD
    subgraph UI["platodoom films Local Studio UI (platodoom/films.py)"]
        U1["Reference Library Upload\nPeople (as-is) / Assets: provenance + style_label\nStyles Tab: refs/styles/"]
        U2["Channel Settings / New Channel\nOptional Default Visual Style\n(knightcore = Photorealistic default)"]
        U3["Episode Studio (Montage + Custom Clip Builder)\nWhole-Episode Visual Style (Starter Dropdown + Freeform Box)\nAuto-Base Routing Badge + 20/30 Steps + Turbo Advisory\nWay A 1-Click Provenance Toggle + Way B Styles Picker\nMid-Draft Style-Change Stale Clip Flagging"]
    end

    subgraph API["Local HTTP Control Plane (FilmsLocalServer)"]
        A1["POST /api/files/upload -> put_file_streaming(custom_metadata)\nGET /api/files -> single list_objects('refs/') (0 head_object)"]
        A2["POST /api/channels/<cid>/settings & POST /api/channels\n-> ~/.platodoom/config.json + channels/<cid>/channel.json"]
        A3["POST /compile | /clips/compile | /reroll-clip"]
        A4["POST /colab/launch | /batch/enqueue | /api/batch/enqueue"]
    end

    subgraph STYLE["Visual Style & Conditioning Engine (platodoom/visual_styles.py)"]
        S1["resolve_visual_style(episode_style, channel_default, has_style_ref)\nresolve_effective_render_profile_for_style(profile, style, steps)"]
        S2["condition_aesthetics_markdown_for_style() [withholds Look & Lighting]\ntranslate_camera_style_for_style() [medium-neutral framing]\nresolve_effective_clip_provenance() & resolve_ref_image_size()"]
    end

    subgraph COMP["Single-Call Ref2VA Prompt Compiler (platodoom/episode_compiler.py)"]
        C1["Hard Cap Gate: validate_clip_reference_caps (1..9 vis incl. styles, 0..3 voice <=15s, <=12 total)"]
        C2["1 LLM Call (agy-local | warm qwen3.8-27b | gemini)\nOfficial 6-Section Ref2VA System Prompt + _CLIP_ITEM_SCHEMA\n(or 0-LLM Verbatim Path <= 10ms)"]
        C3["Thin Structural Wrapper: format_ref2va_prompt()\nPreserves LLM subject_definitions & retention_analysis\nstyle_opening dedicated line above [Shot 1] | conditional r34l1sm"]
        C4["validate_ref2va_prompt() + validate_episode_manifest()\nOfficial markers + '- explanation' + style=attribute_transfer + raw!=fully_preserved"]
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        G1["refs/people/* & refs/assets/* (metadata: provenance, style_label)\nrefs/styles/* (Style Reference exemplars)"]
        G2["channels/<cid>/channel.json\nchannels/<cid>/episodes/<ep_id>/episode.json"]
        G3["queue/episodes/<job_id>.json\n(bj_profile = realism_30step | base_30step | base_20step | turbo_8step)"]
    end

    subgraph COLAB["Tracked Colab Rendering Notebooks (Zero New Notebooks)"]
        N1["MiniMax_H3_Episode_Engine.ipynb ({Direct Studio Notebook})\nCell 1: resolve_manifest_asset_gcs_path (+ refs/styles/)\nCell 3: Discover episode.json BEFORE Realism LoRA download (0 bytes if Base)\nCell 5: Base Zero-LoRA (0 LoraLoader, shift 12/3, 20/30 steps, 0 r34l1sm) OR Realism"]
        N2["MiniMax_H3_Episode_Batch.ipynb ({FIFO Batch Notebook})\nCell 1: scan_queued_profiles() from bj_profile (0 get_json) + refs/styles/\nCell 3: Boot Realism LoRA ONLY if realism_30step queued\nCell 5: 3-Way Dispatch (Turbo | Lazy Realism | Base Zero-LoRA)"]
        N3["MiniMax_H3_Prompt_Lab_Turbo8.ipynb ({Direct Studio Notebook})\nCell 1: + refs/styles/ | Cell 5: 8-step Turbo + ref_image_size"]
    end

    U1 --> A1 --> G1
    U2 --> A2 --> G2
    U3 --> A3 --> S1 --> S2 --> C1 --> C2 --> C3 --> C4 --> U3
    U3 --> A4 --> G2
    A4 --> G3
    G2 --> N1
    G2 --> N3
    G3 --> N2
    G1 --> N1
    G1 --> N2
    G1 --> N3
```

---

### 1.3 Physical & Operational Budgets (First-Principles Verification)

| Budget Dimension | Requirement (FS-028 §5) | Measured Baseline / Architectural Guarantee |
|---|---|---|
| **Local Cold Boot (`cli + films + channels + episode_compiler`)** | `<= 500 ms` total; FS-028 overhead `<= 10 ms` | Measured baseline: `381.3 ms` (`cli 69.1 ms`, `films 219.5 ms`, `channels 68.8 ms`, `episode_compiler 23.9 ms`). New `platodoom/visual_styles.py` imports pure stdlib (`copy`, `re`, `typing`) -> `< 1.5 ms` overhead; total `< 390 ms` (`110 ms` headroom). Zero eager `PIL`, `numpy`, `selenium`, or `google.genai` imports. |
| **LLM Compilation Calls** | Strictly `1` LLM call per episode compile / custom clip compile / re-roll (`0` extra writer/critic/hidden-retry hops) | Single structured JSON response produces all 6 semantic sections (`subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description`, `overall_soundscape`, optional `non_diegetic_music`). Wall-clock budgets unchanged (`<= 95 s` episode, `<= 55 s` single clip / re-roll, `<= 45 s` Gemini direct). |
| **Verbatim Envelope & Style Resolution** | `<= 10 ms`, `0` LLM calls, `0` network roundtrips | Pure in-memory string assembly in `format_ref2va_prompt` + `resolve_visual_style`. |
| **GCS Reference Provenance Listing** | `0` extra `head_object` roundtrips per reference item | `FilmsGCSStore.put_file_streaming(..., custom_metadata=...)` writes `provenance` & `style_label` atomically on upload; `list_objects("refs/")` already returns `item["metadata"]` in 1 single GCS list call. |
| **MiniMax-H3 Hard Reference Caps** | `1..9` visual refs (incl. `Styles`), `0..3` voice refs (`<= 15.0 s`), `<= 12` mixed total | Enforced fail-fast (`HTTP 400`) in `validate_clip_reference_caps` prior to LLM invocation or Colab staging AND in JS UI picker counters. |
| **Unused Realism LoRA Download** | `0` Realism LoRA bytes downloaded for stylized Base runs | `MiniMax_H3_Episode_Engine.ipynb` inspects discovered `episode.json` in Cell 3 before downloading Realism LoRA; `MiniMax_H3_Episode_Batch.ipynb` inspects `QUEUED_PROFILES_AT_BOOT` (`bj_profile`) in Cell 3 and downloads Realism LoRA lazily inside Cell 5 only when a `realism_30step` job is claimed. |
| **Backwards Compatibility** | Legacy `episode.json`, `channel.json`, and website Custom Scenes deserialize & render with zero regression | Missing `visual_style`, `provenance`, `styles`, `steps`, `ref_image_size` default cleanly to photorealistic `realism_30step` / `raw_photo` / `"match"`; `validate_ref2va_prompt(..., strict_style_sections=False)` accepts legacy pre-FS-028 photorealistic manifests in `validate_episode_manifest`, while `strict_style_sections=True` enforces full 6-section + `- <explanation>` + pre-`[Shot 1]` `style_opening` on all newly compiled prompts and all stylized manifests. |

---

### 1.4 Strict Out-of-Scope Boundaries (Zero-Touch Verification)
`architecture-implementer` MUST NOT modify any of the following paths:
- `platodoom/person_ortho.py` (photorealistic Gemini frontal portrait synthesis remains 100% untouched)
- `platodoom/character_swap.py`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
- `platodoom/web_api.py`, `web/`, `server/` (`{Public TikTok-Style Website}` stays photorealistic-locked)
- `platodoom/repl.py`, `platodoom/session.py`, `platodoom/rsi/`, `notebooks/serve_sandcastle_vllm.ipynb`
- `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, stock `.sandcastle/*.md`

---

## 2. Discrete Modules & Function Responsibilities

### Module 1: `platodoom/visual_styles.py` (NEW — Pure-Stdlib Domain Module)
**Purpose:** Single source of truth for visual style starter presets, whole-episode visual style normalization/precedence, auto-Base render profile routing, selective `aesthetics.md` conditioning, medium-neutral camera intent translation, reference provenance matching, and `ref_image_size` eligibility.  
**Imports:** Pure stdlib only (`copy`, `re`, `typing`). **MUST be added identically to `RUNTIME_BUNDLE_MANIFEST` in `platodoom/bundle.py`, `bin/platodoom.mjs`, and manifest length assertion `176 -> 177` in `tests/test_fs015_local_control_plane.py`.**

#### Data Structures
- **`VisualStyleSpec` (`Dict[str, Any]`):**
  ```python
  {
      "preset": str,                 # "photorealistic" | "low_poly_ps2" | "claymation" | "custom" | "style_ref"
      "label": str,                  # Human-readable label (e.g. "Low-Poly PS2 3D CG", "Photorealistic (Default)")
      "prompt": str,                 # Plain-English positive visual style text ("" when photorealistic)
      "is_stylized": bool,           # False for photorealistic w/o style refs; True otherwise
      "triggered_by_style_ref": bool,# True iff text style was blank/photorealistic and style ref forced stylized mode
      "signature": str,              # Deterministic canonical string for stale-clip detection
  }
  ```
- **`VISUAL_STYLE_PRESETS` (`Dict[str, Dict[str, Any]]`):**
  - `"photorealistic"`: `label="Photorealistic (Default)"`, `is_stylized=False`, `prompt=""`, `short_tags=("photorealistic", "live-action", "live action", "realism", "default")`, `default_style_opening="A candid live-action video captured with natural location lighting, authentic everyday surface texture, and organic real-world motion."`
  - `"low_poly_ps2"`: `label="Low-Poly PS2 3D CG"`, `is_stylized=True`, `short_tags=("low poly", "low-poly", "ps2", "ps1", "retro 3d", "early 2000s 3d", "playstation 2")`, `prompt="Early-2000s PlayStation 2 low-poly 3D CG video game cutscene with visibly faceted low-polygon character and prop meshes, crisp flat and Gouraud vertex shading, low-resolution pixelated bitmap textures, bold arcade color contrast, and snappy game-engine animation cadence."`, `default_style_opening="The video is rendered in an early-2000s PlayStation 2 low-poly 3D CG cutscene style with visibly faceted polygon geometry, flat vertex shading, and crisp low-resolution game textures."`
  - `"claymation"`: `label="Claymation Stop-Motion"`, `is_stylized=True`, `short_tags=("claymation", "stop-motion", "stop motion", "plasticine", "clay")`, `prompt="Handcrafted stop-motion claymation animation built from matte plasticine modeling clay with tactile thumbprint textures, miniature physical diorama sets, soft tabletop studio lighting, and stepped 12fps stop-motion frame cadence."`, `default_style_opening="The video is crafted in tactile stop-motion claymation with hand-sculpted plasticine figures, visible clay textures, miniature tabletop set lighting, and stepped stop-motion animation cadence."`
- **`VALID_PROVENANCE_VALUES = ("raw_photo", "stylized")`**, **`VALID_REF_IMAGE_SIZES = ("match", "max")`**, **`VALID_BASE_UI_STEPS = (20, 30)`**, **`MIN_BASE_STEPS = 10`**, **`MAX_BASE_STEPS = 50`**.

#### Functions & Exact Contracts
1. **`list_visual_style_presets() -> List[Dict[str, Any]]`**
   - Returns ordered starter presets (`photorealistic`, `low_poly_ps2`, `claymation`) plus metadata for UI dropdown hydration (no custom preset CRUD).
2. **`normalize_visual_style_input(raw_style: Any) -> Optional[Dict[str, Any]]`**
   - Accepts `None`, `str`, or `Mapping[str, Any]` (`{"preset": ..., "prompt": ...}` / `{"visual_style_preset": ..., "visual_style_prompt": ...}`).
   - Returns `None` if input is omitted (`None` or empty dict with no explicit override), allowing channel-default inheritance.
   - Returns canonical `VisualStyleSpec` with `is_stylized=False` when explicitly `preset="photorealistic"` or `explicit_photorealistic=True` (enabling FS-028 §6.1: explicitly overriding a stylized channel back to photorealistic for one episode).
   - If `raw_style` is a non-empty `str`: matches preset ID/label if exact (e.g. `"low_poly_ps2"`), otherwise resolves as `preset="custom"`, `prompt=cleaned`, `is_stylized=True`.
   - If `preset` is `"low_poly_ps2"` or `"claymation"` and `prompt` is empty, populates preset's default `prompt`. If user edited `prompt` while `preset="custom"`, keeps exact user text.
3. **`resolve_visual_style(*, episode_style: Any = None, channel_default_style: Any = None, has_style_reference: bool = False, style_ref_slots: Sequence[int] = ()) -> Dict[str, Any]`**
   - Precedence: explicit `episode_style` (including explicit `photorealistic` override) -> `channel_default_style` -> built-in `photorealistic`.
   - **Style-Reference Auto-Trigger (FS-028 §6.4):** If resolved style has `is_stylized == False` AND `has_style_reference == True`, upgrades to `preset="style_ref"`, `label="Style Reference Transfer"`, `is_stylized=True`, `triggered_by_style_ref=True`, `prompt` referencing visual rendering treatment of attached `<Subject S>` slot(s).
   - Computes deterministic `signature` (`f"{preset}|{int(is_stylized)}|{prompt.strip().lower()}"`).
4. **`build_default_style_opening(visual_style: Optional[Mapping[str, Any]], *, style_ref_slots: Sequence[int] = ()) -> str`**
   - Produces a guaranteed non-empty 1–2 sentence positive-only plain-English style opening line (never blank, never negative wording) for Verbatim mode, legacy mocks, or fallback assembly.
   - When `style_ref_slots` is non-empty (e.g. `[2]`): explicitly binds video visual treatment to `<Subject 2>` alongside the medium description (`"The video is rendered in the visual style of <Subject 2>, featuring ..."`).
5. **`condition_aesthetics_markdown_for_style(aesthetics_md: str, visual_style: Optional[Mapping[str, Any]]) -> str`**
   - When `not is_stylized`: returns `aesthetics_md` byte-for-byte unchanged (`knightcore` zero-regression invariant!).
   - When `is_stylized`:
     - Strips markdown bullet lines whose bold/label heading targets visual look/lighting (`Look & Lighting`, `Visual Look`, `Cinematography`, `Lighting & Texture`, `Visual Style`) and strips live-action visual realism sentences (`live-action everyday realism`, `natural location lighting`, `raw exposure`, `subtle digital grain`, `authentic surface texture`).
     - Preserves non-visual `- **Motion & Physics:** ...` and `- **Sound:** ...` lines verbatim.
     - Prepends `- **Visual Style (Active Override):** <visual_style["prompt"]>` (and style-reference note if `triggered_by_style_ref`).
6. **`translate_camera_style_for_style(camera_text: str, visual_style: Optional[Mapping[str, Any]]) -> str`**
   - When `not is_stylized`: returns `camera_text` unchanged.
   - When `is_stylized`: deterministically maps live-action camera strings (including all 5 `KNIGHTCORE_DEFAULT_CAMERA_STYLES` and the single-clip fallback `"Candid handheld view with clear action readability"`) into medium-neutral framing/movement intent with zero `"Handheld"` / `"shaky cam"` / `"found-footage"` / `"DSLR"` / `"camcorder"` leakage.
7. **`normalize_reference_provenance(raw_provenance: Any = None, *, already_stylized: Any = None, style_label: Any = None) -> Tuple[str, str]`**
   - Normalizes stored provenance into `("stylized" | "raw_photo", cleaned_style_label_max_80_chars)`.
   - Clears `style_label` to `""` when provenance is `"raw_photo"`.
8. **`style_label_matches_visual_style(style_label: str, visual_style: Optional[Mapping[str, Any]]) -> bool`**
   - Case-insensitive normalized token/phrase matcher checking whether a non-empty saved `style_label` (e.g. `"low poly"`, `"ps2"`, `"claymation"`) matches `visual_style["preset"]`, `visual_style["label"]`, preset `short_tags`, or `visual_style["prompt"]`.
   - Returns `False` whenever `style_label` is empty/whitespace (honoring FS-028 §4.2 & §6.5: unset or mismatched label defaults to `Raw photo → restyle`!).
9. **`resolve_effective_clip_provenance(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]]) -> Dict[str, Any]`**
   - Returns `{"provenance": "raw_photo" | "stylized" | "style" | "photorealistic", "already_in_target_style": bool, "style_label": str, "provenance_override": Optional[str], "recommended_marker": str}`:
     - `kind == "style"` -> `provenance="style"`, `recommended_marker="attribute_transfer"`.
     - `not is_stylized` -> `provenance="photorealistic"`, `recommended_marker="partially_preserved" if kind == "set" else "fully_preserved"`.
     - `is_stylized`:
       - Explicit per-clip `provenance_override` (`"stylized"` | `"raw_photo"`) or explicit per-clip boolean `keep_as_is` wins immediately.
       - Otherwise checks `stored_provenance == "stylized"` AND `style_label_matches_visual_style(style_label, visual_style)`: if True -> `already_in_target_style=True`, `provenance="stylized"`, `recommended_marker="fully_preserved"`; else -> `already_in_target_style=False`, `provenance="raw_photo"`, `recommended_marker="partially_preserved"`.
10. **`resolve_ref_image_size(clips_or_refs: Sequence[Mapping[str, Any]], *, requested_ref_image_size: Any = None, is_stylized: bool = False) -> str`**
    - Inspects all `person`/`prop`/`weapon`/`vehicle` refs across the episode/clip.
    - Returns `"max"` ONLY when explicitly requested as `"max"` AND (either `not is_stylized` OR (at least one char/prop ref exists AND **every** char/prop ref has effective provenance `"stylized"`)).
    - Otherwise returns `"match"` (guaranteeing raw photographs being restyled ALWAYS use `"match"` per FS-028 §2.1 & §4.3).

---

### Module 2: `platodoom/channels.py` (Extend In-Place)
**Role:** Authoritative render profile registry, Ref2VA thin structural assembler & validator, channel preferences/manifest store, episode manifest validator, and GCS reference/preflight store.

#### Specific Additions & Function Signature Updates
1. **Constants & Render Profile Registry (`L135-210`, `L2391-2580`):**
   - Update `VALID_COMPILER_BACKENDS = ("agy-local", "qwen3.8-27b", "gemini")` (aligning with `episode_compiler.COMPILER_BACKENDS`).
   - Add `"shift_video": 12.0`, `"shift_audio": 3.0` to `RENDER_PROFILE_REGISTRY["realism_30step"]`.
   - Register `"base_30step"` and `"base_20step"` in `RENDER_PROFILE_REGISTRY` (both backed by `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `workflow_mode="final_base_zero_lora"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `realism_trigger_token=""`, `lora_repo=""`, `lora_filename=""`, `sampler="res_multistep"`, `scheduler="beta"`, `shift_video=12.0`, `shift_audio=3.0`, `supported_steps=[20, 30]`).
   - Add aliases in `_RENDER_PROFILE_ALIASES`: `"base_30step"`, `"base_20step"`, `"base_stylized"`, `"stylized_base"`, `"base_zero_lora"`, `"zero_lora"`, `"base"`, `"final_base_zero_lora"` -> `"base_30step"` (and `"base_20step"` -> `"base_20step"`).
   - Add `"final_base_zero_lora": "base_30step"` to `_WORKFLOW_MODE_TO_PROFILE_ID`.
   - Update **`list_render_profiles(channel_kind: Optional[str] = None) -> List[Dict[str, Any]]`**:
     - Fixes latent `TypeError` call at `platodoom/films.py:16454`.
     - If `channel_kind == CHANNEL_KIND_CHARACTER_SWAP`, delegates to `list_character_swap_render_profiles()`.
     - Otherwise returns `[realism_30step, base_30step, base_20step, turbo_8step]` (deep copies).
   - Update **`resolve_render_profile(profile_id=None, *, workflow_mode=None, use_realism_lora=None, realism_lora_strength=None, steps=None, strict=True, channel_kind=None) -> Dict[str, Any]`**:
     - Validates `steps` strictly when provided: must be an integer (reject `bool`, non-int floats, non-numeric strings); for Base/Realism profiles must be in `[10, 50]` (UI exposes `20` and `30`); for Turbo must be `8`. Fails fast with `FilmsValidationError("INVALID_RENDER_PROFILE", ..., status_code=400)`.
     - Enforces Base Zero-LoRA guard: rejects `use_realism_lora=True` or `realism_lora_strength > 0.0` with `FORBIDDEN_PROFILE_COMBO` (`400`); maps `steps == 20` -> `profile_id="base_20step"`, `steps == 30` -> `profile_id="base_30step"`.
     - Cleanly promotes `("realism_30step", use_realism_lora=False)` to `base_30step` (or `base_20step` if `steps == 20`) with `workflow_mode="final_base_zero_lora"`, `lora_repo=""`, `lora_filename=""`, `realism_lora_strength=0.0`, `realism_trigger_token=""`.
   - Add **`resolve_effective_render_profile_for_style(requested_profile=None, *, visual_style=None, steps=None, channel_id=KNIGHTCORE_CHANNEL_ID, env=None, strict=True) -> Dict[str, Any]`**:
     - Resolves requested profile (or channel sticky profile), then applies FS-028 §4.1 auto-routing:
       - If `visual_style["is_stylized"]` is `True`: keeps `turbo_8step` if explicitly selected; auto-switches `realism_30step` -> `base_20step` (if `steps == 20`) or `base_30step` (`steps = steps or 30`), setting `auto_switched_from_realism=True` metadata flag; if already `base_*`, applies validated `steps` (`20` or `30`).
       - If `visual_style["is_stylized"]` is `False`: keeps `turbo_8step` if selected; uses `realism_30step` unless explicitly requested `base_*` without realism.
2. **Thin Structural 6-Section Assembler (`format_ref2va_prompt`, `L1745-1974`):**
   - Signature extended with backward-compatible keyword args: `subject_definitions=None`, `retention_analysis=None`, `style_opening=""`, `visual_style=None`.
   - `_norm_kind(ref)` checks `raw_k == "style"` / `cat == "styles"` / `"/styles/" in obj_path` -> `"style"` BEFORE falling back to `"set"`.
   - `use_realism = (wf not in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora")) and bool(render_profile.get("use_realism_lora", True))`.
   - Preserves LLM-authored `subject_definitions` and `retention_analysis` lines per slot; NEVER clobbers semantic LLM definitions or explanations with generic stubs.
   - Synthesizes truthful role- and provenance-aware lines WITH mandatory `- <explanation>` clauses ONLY for omitted slots (Verbatim mode / legacy 3-field mocks).
   - Enforces marker hygiene on `retention_analysis`:
     - Strips `(S\d+)` speaker IDs unconditionally.
     - Ensures every visual slot has one of `("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference")` + non-empty `- <explanation>`.
     - Ensures `kind == "style"` uses `attribute_transfer`, and raw photo (`provenance != "stylized"`) under `is_stylized=True` never emits `fully_preserved` (normalized to `partially_preserved`).
   - Places `style_opening` cleanly on its **own dedicated line immediately above `[Shot 1]`** inside `detailed_description:` (`f"{eff_style_opening}\n{shots_body}"`), ensuring `[Shot 1]` is never prepended ahead of `style_opening` (fixes Verbatim collision too!).
   - Guarantees zero ghost references (`kind == "style"` uncited -> appends `" Rendered in the visual style of <Subject {slot}>."`) and strict `r34l1sm` hygiene (`summary:` ONLY when `use_realism=True`; stripped everywhere across all 6 sections when `use_realism=False`).
3. **Technical Contract Validator (`validate_ref2va_prompt`, `L1977-2159`):**
   - Signature extended with `visual_style: Optional[Mapping[str, Any]] = None`, `strict_style_sections: bool = False`.
   - Unconditionally rejects `(S\d+)` speaker IDs in `retention_analysis:` (`INVALID_REF2VA_SCHEMA`).
   - Rejects `"location environment"` in `subject_definitions:` for `kind == "style"` as well as `weapon`/`prop`/`vehicle`.
   - Validates every visual slot `1..K` is listed in `retention_analysis:` with one of the 4 official visual markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`).
   - Rejects any `kind == "style"` slot not using `attribute_transfer` (`INVALID_REF2VA_SCHEMA`).
   - When `is_stylized=True`: rejects `fully_preserved` on any `person`/`prop`/`weapon`/`vehicle`/`set` slot whose effective provenance is not `"stylized"` (`INVALID_REF2VA_SCHEMA`).
   - When `strict_style_sections=True` OR `is_stylized=True`:
     - Rejects bare retention markers lacking `- <explanation>` (`INVALID_REF2VA_SCHEMA`).
     - Rejects `detailed_description:` lacking a non-empty style opening line on its own line above `[Shot 1]` (`INVALID_REF2VA_SCHEMA`).
   - Rejects `r34l1sm` anywhere when `use_realism_lora is False` or `workflow_mode in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora")` (`FORBIDDEN_PROFILE_COMBO`).
   - **Explicitly ZERO creative-prose regex keyword blacklists** (FS-028 §1.3 & §3.2).
4. **Channel Preferences & Manifests (`get_channel_preferences`, `save_channel_preferences`, `build_default_channel_manifest`, `ChannelGCSStore.create_channel`, `list_channels`, `read_or_init_channel_manifest`):**
   - Persist optional `default_visual_style` (`VisualStyleSpec | None`) and `base_steps` (`30` default, `20` or `30`) in `~/.platodoom/config.json` (`films.channels.<cid>`) and `gs://<bucket>/channels/<cid>/channel.json`.
   - `knightcore` defaults to `default_visual_style = None` (resolves to `photorealistic`).
   - Unmigrated existing `channel.json` documents lacking `default_visual_style` / `base_steps` deserialize cleanly to photorealistic / `30`.
5. **Episode Manifest Validation (`validate_episode_manifest`, `L3798-4299`):**
   - Add explicit `elif raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint:` branch in per-clip reference normalization setting `kind = "style"`, `category = "styles"`, `style_id = f"style_{style_ord}"`, `default_gcs_prefix = "refs/styles"`, `default_drive_rel_prefix = "PLATODOOM_FILMS_REFS/styles"`.
   - Preserve `provenance` (`"raw_photo"` | `"stylized"`), `already_stylized` (`bool`), `style_label` (`str`), and `provenance_override` (`Optional[str]`) on `person` and `assets` (`prop`/`weapon`/`vehicle`) reference entries.
   - Resolve whole-episode `visual_style` via `resolve_visual_style(episode_style=manifest.get("visual_style"), has_style_reference=any_style_ref)`.
   - Pass `steps=raw_rp.get("steps")` into `resolve_render_profile(...)` and emit `steps`, `shift_video`, `shift_audio` in `out_ep["render_profile"]`.
   - Emit `assets_out["styles"]` (`list`), `out_ep["visual_style"]`, and `out_ep["ref_image_size"]` (computed via `resolve_ref_image_size(..., requested_ref_image_size=manifest.get("ref_image_size"), is_stylized=eff_style["is_stylized"])`).
   - Allow Style-Ref-only (`K = 1` with `kind == "style"`) clips cleanly in `custom_clip_builder` mode (already covered by `episode_mode == "custom_clip_builder" and has_any_visual_ref` at `L4199` — verify this stays intact!).
   - Call `validate_ref2va_prompt(..., visual_style=eff_style, strict_style_sections=eff_style["is_stylized"])` so legacy photorealistic `episode.json` manifests continue validating seamlessly while stylized manifests strictly enforce FS-028 contracts.
6. **GCS Reference Listing & Preflight (`ChannelGCSStore`, `L6824-7950`):**
   - `_item_from_gcs_ref_meta`:
     - Add `elif category == "styles": item["kind"] = "style"`.
     - For `people` and `assets`, project directly from `custom_md` (`meta["metadata"]`, `0` extra `head_object` calls!):
       - `raw_prov = str(custom_md.get("provenance") or "raw_photo").strip().lower()`
       - `item["provenance"] = "stylized" if raw_prov == "stylized" else "raw_photo"`
       - `item["already_stylized"] = item["provenance"] == "stylized"`
       - `item["style_label"] = str(custom_md.get("style_label") or "").strip()` if `item["already_stylized"]` else `""`.
   - `list_reference_files`:
     - Add `"styles"` to `cat_filter` whitelist (`("people", "scenes", "assets", "styles", "videos", "voices")`) and `categories` dict (`"styles": []`).
   - `validate_episode_assets_on_gcs`:
     - Verify `assets.get("styles")` with `default_prefix="refs/styles"`.
     - In per-clip reference loop (`L7395-7407`), add `elif rk == "style": def_pref = "refs/styles"` BEFORE `else: def_pref = f"channels/{cid}/sets"`!
   - `list_channel_assets`:
     - Include `"styles": list((refs.get("categories") or {}).get("styles") or [])` and `"visual_style_presets": list_visual_style_presets()` in the Ref2VA response payload.

---

### Module 3: `platodoom/episode_compiler.py` (Extend In-Place) & `platodoom/gemini_compiler.py` (Verify Parity)
**Role:** Single-stage Ref2VA prompt compiler across Episode Compile, `{Custom Clip Builder}` Single-Clip Compile, Single-Clip Re-Roll, and Verbatim Bypass, with exact parity across `agy-local`, warm `qwen3.8-27b`, and `gemini`.

#### Specific Additions & Function Updates
1. **Official 6-Section System Prompt (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `L95-103`) & Structured Schema (`_CLIP_ITEM_SCHEMA`, `L107-147`):**
   - Rewrite `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` to teach MiniMax-H3's full official 6-section specification (`VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` + `Pika-H3-Flex` Example 7):
     - Positive-only English (`CFG = 1.0`, zero negative branch — describe concrete medium-native geometry, materials, shading, textures, lighting, and animation cadence; never write `"no photorealism"`, `"not live-action"`, `"no realistic skin"`).
     - Exact `<Subject 1..K>` role/provenance scoping (`raw_photo` under stylization = identity anchors only; `already stylized` = preserve appearance & stylized treatment; `style` `<Picture S>` = visual rendering treatment only, cast/objects/layout excluded; `<Audio j>` = voice-timbre reference with `(Sx)`).
     - Exact 4 official visual retention markers (`fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference`) + audio `reference`, always formatted `<Subject N> (appears in [Shot 1]...): <marker> - <concise explanation>` with accurate shot scopes and zero `(Sx)` speaker IDs.
     - Dedicated 1–2 sentence positive `style_opening` to sit on its own line immediately above `[Shot 1]`, followed by medium-native chronological `[Shot 1]` prose in `detailed_description`.
     - Soundscape separation (`overall_soundscape`) and `non_diegetic_music` (`"N/A"` when external bed only).
   - Extend `_CLIP_ITEM_SCHEMA` with pure OpenAPI-subset fields (`subject_definitions: array[string]`, `summary: string`, `retention_analysis: array[string]`, `style_opening: string`, `detailed_description: string`, `overall_soundscape: string`, optional `non_diegetic_music: string`), keeping `EPISODE_COMPILE_JSON_SCHEMA`, `CLIP_REROLL_JSON_SCHEMA`, and `SINGLE_CLIP_COMPILE_JSON_SCHEMA` automatically aligned across all 3 backends (`agy-local`, `qwen3.8-27b`, `gemini`).
2. **Style Reference Normalization & Provenance Preservation:**
   - Add `_normalize_style_inputs(raw_styles) -> List[Dict[str, Any]]` (prefix `"refs/styles"`, `kind="style"`, `category="styles"`, `style_id="style_{idx}"`).
   - Update `_normalize_subject_inputs` and `_normalize_item_inputs` to preserve `provenance`, `already_stylized`, `style_label`, and `provenance_override`.
   - Update `_preassign_clip_references`, `_assign_clip_references`, and `_remap_episode_slots_to_clip_slots` to accept `styles: Sequence[Mapping[str, Any]] = ()` in deterministic slot order **`person` -> `weapon`/`prop`/`vehicle` -> `set` -> `style`**, preserving provenance fields and enforcing `len(clip_refs) <= MAX_REFS_PER_CLIP` (`9`) with an explicit error stating Style Reference images count toward the 9-visual cap.
   - Update `_normalize_single_clip_visual_references` (`L2860-2924`) to add an explicit `style` branch (`raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint`) and preserve `provenance`, `already_stylized`, `style_label`, `provenance_override` on every slot!
3. **Explicit Slot Provenance Formatting (`_format_ref_slot_for_llm`, `L956-963`):**
   - Signature: `_format_ref_slot_for_llm(slot: int, r: Mapping[str, Any], *, visual_style: Optional[Mapping[str, Any]] = None) -> str`.
   - Outputs explicit semantic role & provenance guidance (never exposing local paths):
     - `kind == "style"`: `- <Subject S> (bound to <Picture S>): STYLE REFERENCE ONLY (use attribute_transfer to apply its visual rendering style, shading, texture, and color palette onto the video; do NOT copy its depicted cast, objects, or scene layout).`
     - `is_stylized` + `kind in ("person", "prop", "weapon", "vehicle")`:
       - If `effective_provenance == "stylized"`: `- <Subject N> (bound to <Picture N>): <kind> [ALREADY STYLIZED matching target style -> eligible for fully_preserved, keep appearance and existing stylized look].`
       - Else (`raw_photo`): `- <Subject N> (bound to <Picture N>): <kind> [RAW REAL-LIFE PHOTOGRAPH -> scope subject_definitions to identity anchors only (silhouette/hair/outfit colors) and use partially_preserved to transform materials, surfaces, and lighting into the active target style].`
     - `is_stylized` + `kind == "set"`: `- <Subject N> (bound to <Picture N>): set [RAW PHOTOGRAPH ENVIRONMENT -> retain spatial layout via partially_preserved while rendering all geometry, surfaces, and lighting in the active target style].`
     - Photorealistic default (`not is_stylized`): preserves clean existing phrasing (`person`, `weapon`/`prop`/`vehicle`, `set (location environment)`).
4. **Contradiction-Free Prompt Builders (All 3 Entrypoints):**
   - **`_build_episode_compiler_prompt` (`L1044-1149`):**
     - Accepts `visual_style: Optional[Mapping[str, Any]] = None` and `aspect_ratio: str = DEFAULT_ASPECT_RATIO`.
     - **Fixes live hardcoded `768x1344 16:9` defect at `L1094`:** resolves exact `(width, height, aspect_ratio)` via `resolve_aspect_ratio_dimensions(aspect_ratio, render_profile=render_profile)`.
     - Conditions `aesthetics_md` via `condition_aesthetics_markdown_for_style(aesthetics_md, visual_style)`.
     - Translates each clip's `cam_text` via `translate_camera_style_for_style(cam_text, visual_style)`.
     - Injects explicit `ACTIVE VISUAL STYLE` block (including preset/plain-English description & `<Subject S>` notice if style refs attached).
   - **`_build_reroll_compiler_prompt` (`L1152-1244`):**
     - Inherits `visual_style` and truthful `aspect_ratio` + `(width, height)` from `draft` (or channel default fallback).
     - Applies `condition_aesthetics_markdown_for_style`, `translate_camera_style_for_style`, and `_format_ref_slot_for_llm(..., visual_style=visual_style)` so re-rolling a stylized clip NEVER reverts to live-action prose!
   - **`compile_single_custom_clip` (`L2968-3301`):**
     - Accepts new optional kwargs: `visual_style: Any = None`, `aspect_ratio: Optional[str] = None`, `steps: Optional[int] = None`, `ref_image_size: Optional[str] = None`.
     - Resolves `eff_visual_style = resolve_visual_style(episode_style=visual_style, channel_default_style=..., has_style_reference=any_style_ref, style_ref_slots=style_slots)`.
     - Routes `resolved_rp = resolve_effective_render_profile_for_style(render_profile, visual_style=eff_visual_style, steps=steps, channel_id=cid, env=eff_env)`.
     - **Fixes Verbatim leading `[Shot 1]` collision (`L3125-3136`):** passes `style_opening=build_default_style_opening(eff_visual_style, style_ref_slots=style_slots)` separately into `_build_clip_ref2va_prompt` -> `format_ref2va_prompt`, so `style_opening` ALWAYS lands cleanly on its own dedicated line immediately ABOVE `[Shot 1]`!
     - Passes truthful `aspect_ratio` + `(width, height)`, `ACTIVE VISUAL STYLE`, `condition_aesthetics_markdown_for_style`, and `translate_camera_style_for_style` (replacing hardcoded `"Candid handheld view..."` at `L3190` when stylized) to the LLM.
     - Returns `visual_style`, `render_profile`, `ref_image_size` on the compile response alongside `clip` so UI stays 100% synchronized.
   - **`compile_verbatim_episode` (`L2055-2214`):**
     - Accepts `visual_style`, `styles`, `steps`, `ref_image_size`.
     - Replaces hardcoded `"candid handheld physical scene in a modern everyday setting"` fallback with medium-neutral phrasing when stylized; passes `style_opening` above `[Shot 1]`, role/provenance-aware `subject_definitions` & `retention_analysis` with `- <explanation>`, and zero `r34l1sm`.
   - **`_build_clip_ref2va_prompt` (`L1697-1823`):**
     - Accepts `styles`, `visual_style`, forwards LLM-authored `subject_definitions`, `retention_analysis`, `style_opening`, and `non_diegetic_music` directly into `format_ref2va_prompt(...)`, and runs `validate_ref2va_prompt(..., visual_style=visual_style, strict_style_sections=True)`!
     - Tags compiled clip with `style_signature = eff_visual_style["signature"]`.
5. **`platodoom/gemini_compiler.py` Parity Verification:**
   - `compile_website_custom_scene_submission` (`L557-745`) calls `compile_single_custom_clip(..., render_profile="realism_30step", compiler_backend="gemini")` with `visual_style=None` -> resolves cleanly to photorealistic `realism_30step` with zero regression.
   - `invoke_gemini_structured_json` passes `_CLIP_ITEM_SCHEMA` transparently (all new fields are pure OpenAPI strings / arrays of strings compatible with both `response_json_schema` and `_sanitize_schema_for_legacy_genai`).

---

### Module 4: `platodoom/films.py` (Backend Routes + Embedded Studio UI)
**Role:** Local HTTP API routes (`FilmsLocalServer`) and single-file Studio SPA (`_render_studio_html`).

#### Backend API Contract Updates
1. **Category Constants (`L46-49`):**
   - `VALID_REF_CATEGORIES = ("people", "scenes", "assets", "styles")`
   - `VALID_STUDIO_CATEGORIES = ("people", "scenes", "assets", "styles", "videos", "voices")`
2. **`FilmsLocalServer._upload_reference_to_gcs()` (`L15255-15472`) & `POST /api/files/upload` (`L16230-16306`):**
   - Allow `cat == "styles"` -> `refs/styles/{clean_name}` (`kind = "style"`, image magic-byte validation, `<= 25 MiB`, ortho bypassed).
   - Parse optional `provenance` / `already_stylized` and `style_label` from multipart fields or headers (`X-Platodoom-Provenance`, `X-Platodoom-Already-Stylized`, `X-Platodoom-Style-Label`).
   - On direct as-is uploads to `people` (`as_is` enabled) or `assets`: write `custom_md["provenance"] = "stylized" | "raw_photo"` and `custom_md["style_label"] = cleaned_label` to GCS object metadata and echo `provenance`, `already_stylized`, `style_label` on returned `item`.
   - Leave `/api/ortho/preview`, `/api/ortho/approve`, `/api/ortho/cancel` **100% untouched**.
3. **`_move_gcs_reference()` (`L15577-15605`):** Allow `"styles"` as target category (`refs/styles/{fname}`).
4. **Channel & Compilation Routes:**
   - `GET /api/channels/<cid>` (`L16454` offline fallback): include `"styles": []` and `"visual_style_presets": list_visual_style_presets()`.
   - `POST /api/channels` (`L16358`) & `POST /api/channels/<cid>/settings` (`L16640-16714`): persist `default_visual_style` / `visual_style` and `base_steps` into local config + GCS `channel.json`.
   - `POST /api/channels/<cid>/clips/compile` (`L16716-16756`): forward `visual_style`, `aspect_ratio`, `steps`, `ref_image_size`, and full `render_profile` dict/str into `compile_single_custom_clip`.
   - `POST /api/channels/<cid>/compile` (`L16991-17076`): forward `visual_style`, `styles`, `steps`, `ref_image_size`, `aspect_ratio` into `compile_episode_prompts`.
   - `POST /api/channels/<cid>/reroll-clip` (`L17078-17145`): preserve `draft["visual_style"]`, `draft["render_profile"]`, and `styles` cleanly through `reroll_single_clip`.
   - `POST /api/channels/<cid>/colab/launch` (`L17379-17420`), `POST /api/channels/<cid>/batch/enqueue` (`L17447-17508`), `POST /api/batch/enqueue` (`L17769-17794`): accept dict or string `render_profile` + optional `steps` (`20` | `30`) so Base Zero-LoRA step selection never collapses to `30` or `realism_30step`.

#### Embedded Studio SPA (`_render_studio_html`, `L4256-14688`)
1. **Reference Library (`#referenceLibraryView`):**
   - Add **`Styles`** upload segment button (`data-cat="styles"`) and **`Styles`** library tab (`data-tab="styles"`, `#count-styles`).
   - Add `#uploadProvenanceBox` (shown when `(cat === "people" && uploadAsIsToggle.checked) || cat === "assets"`): checkbox `#uploadAlreadyStylizedCheck` ("Already stylized") + optional `#uploadStyleLabelInput` ("Style label, e.g. low poly"). Send headers on `POST /api/files/upload`; display subtle provenance pill (`STYLIZED` / `STYLIZED · <label>`) on library cards.
2. **Channel Settings & New Channel Modal:**
   - Add optional Default Visual Style selector (`#chDefaultStylePresetSelect` + `#chDefaultStylePromptInput` in `#chAestheticEditorDrawer`; `#newChannelStylePresetSelect` + `#newChannelStylePromptInput` in `#newChannelModal`). Explicitly NO Save Custom Preset CRUD UI.
3. **Whole-Episode Visual Style, Auto-Base Routing & `20`/`30` Steps:**
   - Add `#kcVisualStyleBar` inside `#ref2vaWorkspaceBody` (shared by both `{Custom Clip Builder}` and Seed Bank Montage):
     - Starter dropdown `#kcVisualStylePresetSelect`: `Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`
     - Plain-English style box `#kcVisualStylePromptInput` (freeform editing, no Save Preset CRUD).
     - Prominent badge `#kcStylizedBaseBadge`: `Base Model · Zero Realism LoRA · Stylized` (shown whenever stylized or Style Reference attached).
     - Direct step selector `#kcBaseStepsGroup`: **`20` steps** vs **`30` steps** (default `30`, shown whenever Base Zero-LoRA is active).
     - Non-blocking advisory `#kcTurboStylizedAdvisory` when `turbo_8step` + stylized style are active simultaneously.
     - Stale-clip banner `#kcStyleStaleBanner` whenever `kcState.draft.clips.length > 0` and active visual style differs from clip `style_signature`.
   - Extend `KC_PROFILES` with `base_30step` and `base_20step` (`loraOn: false`, `notebookName: "MiniMax_H3_Episode_Engine.ipynb"`). Update `applyKcProfileUI`, `syncDraftPromptsForProfile`, `checkRef2vaTechnicalGuards` (`!activeProf.loraOn` forbids `r34l1sm`, unconditional `(S\d+)` guard in `retention_analysis:`), and `renderKcDraft` (`isRealismOn = Boolean(activeProf.loraOn)`).
4. **Way A 1-Click Per-Clip Provenance Toggle & Way B `Styles` Picker:**
   - Add **`Styles`** tab (`data-cctab="styles"`) in `#ccRefPickerTabs` and a **`Styles`** rail panel (`#kcStylesGrid`) for Montage. Style refs show fixed `attribute_transfer` badge (NO Strong vs. Loose toggle) and count toward `1..9` visual / `<= 12` combined cap.
   - On attached `person` / `assets` chips in `#ccSelectedSlotsStrip` (and Montage cast/assets when stylized): display default resolved provenance (`Raw photo → restyle` vs `Already in target style → keep as-is`, defaulting to restyle when `style_label` is unset or mismatched) with 1-click toggle flipping `provenance_override`.
   - **Fix `syncKcDraftAssetsAndMusic()` (`L8876-8930`):** collect `k === "style"` into `kcState.draft.assets.styles` (never into `items`!).
   - **Fix `recompactClipReferencesAndPrompt(clip)` (`L10775-10900`):** rank `person: 0`, `prop/weapon/vehicle: 1`, `set: 2`, `style: 3`; preserve existing LLM-authored `subject_definitions` & `retention_analysis` lines for unchanged refs (remapping `<Subject old>`/`<Picture old>` -> `<Subject new>`/`<Picture new>`) instead of overwriting with hardcoded bare `fully_preserved.` stubs!

---

### Module 5: `platodoom/films_colab.py`, `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py`
**Role:** Notebook `@param` stamping, manifest alignment, FIFO queue covering-index demand metadata, and conditional Colab batch staging.

#### Specific Function Updates
1. **`platodoom/films_colab.py`:**
   - **`build_configured_episode_notebook_dict()` (`L997-1138`):**
     - Forward `steps=render_profile.get("steps")` when `render_profile` is a `Mapping`.
     - **Eliminate `0.0 -> 0.75` falsy trap (`L1083`):**
       ```python
       use_realism_lora = bool(resolved_profile.get("use_realism_lora", True))
       raw_strength = resolved_profile.get("realism_lora_strength")
       realism_strength = 0.0 if not use_realism_lora else (float(raw_strength) if raw_strength is not None else 0.75)
       ```
     - Stamp `"USE_REALISM_LORA": "True" if use_realism_lora else "False"` alongside `PRODUCTION_STEPS`, `STEPS`, and `REALISM_LORA_STRENGTH` (`"0"` when `not use_realism_lora`).
   - **`_align_manifest_for_target_profile()` (`L1185-1226`):**
     - Preserve `steps`, `shift_video`, `shift_audio`, `use_realism_lora`, and strip `r34l1sm` whenever `not use_realism_lora` (covering both `turbo_8step` and `base_30step`/`base_20step`).
   - **`stage_episode_colab_notebook()` (`L1228-1471`):**
     - Forward `steps` in all `resolve_render_profile(...)` calls (`L1268`, `L1294`, `L1340`).
   - **`_queue_requires_realism_preload(queue_kind, queue_demand_info) -> bool`** (helper alongside `_queue_requires_turbo_preload` at `L3746`): returns `True` iff `queue_kind == "episodes"` and any profile in `required_profiles` is in `("realism_30step", "final_30step_realism", "final_30step", "realism")`. (Keep `build_configured_batch_notebook_dict` existing 9 required `@param` keys 100% unchanged so `test_batch_storage_and_compiler.py:test_06` stays completely backwards-compatible — `MiniMax_H3_Episode_Batch.ipynb` derives `NEED_REALISM_AT_BOOT` live from `QUEUED_PROFILES_AT_BOOT`!)
2. **`platodoom/batch_queue.py`:**
   - `_summarize_single_queue_demand()` (`L503-568`) and `list_batch_queue_jobs()` empty-kind fallback (`L800-805`): add `"needs_realism_lora": any(p in ("realism_30step", "final_30step_realism", "final_30step", "realism") for p in required_profiles)` computed directly from `bj_profile` covering metadata (`0` `get_json` reads).
   - `enqueue_studio_episode_job()` (`L841-927`): automatically writes `base_30step` / `base_20step` / `realism_30step` / `turbo_8step` into `render_profile_id` and `bj_profile`.
3. **`platodoom/batch_orchestrator.py`:**
   - No breaking signature changes needed; existing `inspect_queues_demand` automatically returns `needs_realism_lora` in `demand["episodes"]`.

---

### Module 6: Tracked Colab Notebooks (`notebooks/MiniMax_H3_*.ipynb`)
**Invariants for ALL 3 notebooks:** Valid JSON + Python AST across every code cell, `"outputs": []` empty on every cell, zero hardcoded secrets (`_assert_notebook_has_no_hardcoded_secrets`).

1. **`notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}` — 7 cells preserved):**
   - **Cell 1:**
     - Add `EPISODE_ID = ""  #@param {type:"string"}` and `USE_REALISM_LORA = True  #@param {type:"boolean"}` (so Cell 3 has them BEFORE weights download; remove duplicate `EPISODE_ID` from Cell 5 so `@param` stamping hits exactly once cleanly!).
     - Update `resolve_manifest_asset_gcs_path()` (`L461-488`): add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` before the `sets` fallback.
     - Define `discover_episode_on_gcs(gcs_client, channel_id, episode_id="")` and `resolve_episode_render_flags(ep_manifest, *, default_use_realism_lora=True, default_steps=30, default_realism_strength=0.75)` cleanly in Cell 1 so BOTH Cell 3 and Cell 5 share the exact single source of truth!
   - **Cell 3 (Zero-Byte Unused Realism LoRA Download):**
     - Discover `ACTIVE_EPISODE_DIR, ACTIVE_MANIFEST_GCS_PATH, ACTIVE_EPISODE = discover_episode_on_gcs(GCS_CLIENT, CHANNEL_ID, EPISODE_ID)` BEFORE building download list!
     - Extract `BOOT_RENDER_FLAGS = resolve_episode_render_flags(ACTIVE_EPISODE, default_use_realism_lora=bool(USE_REALISM_LORA))`.
     - Define reusable `download_hf_weight(repo_id, remote_name, rel_path)` helper.
     - Download core MiniMax-H3 base weights (`TEXT_ENCODER_FILE`, `VIDEO_VAE_FILE`, `AUDIO_VAE_FILE`, `DIFFUSION_FILES[ACTIVE_PRECISION]`).
     - Download `(REALISM_LORA_REPO, REALISM_LORA_FILENAME, REALISM_LORA_REL)` **ONLY IF** `BOOT_RENDER_FLAGS["use_realism_lora"] is True` (else print skip banner and fetch **`0` Realism LoRA bytes**).
   - **Cell 4:** Add `"MiniMaxH3SigmaShift"` to `REQUIRED_EPISODE_NODES`.
   - **Cell 5:**
     - Keep `REROLL_CLIP = 0 #@param`, `PRODUCTION_STEPS = 30 #@param`, `REALISM_LORA_STRENGTH = 0.75 #@param`.
     - Add `strip_realism_trigger_from_prompt(prompt: str) -> str`.
     - Upgrade `build_realism_production_graph(...)` (keep name for backwards compatibility, add `use_realism_lora: bool = True`, `ref_image_size: str = "match"`, `shift_video: float = 12.0`, `shift_audio: float = 3.0`):
       - When `use_realism_lora is False`: **ZERO `LoraLoaderModelOnly` node**, wire node `"18"` (`MiniMaxH3SigmaShift(model=["1", 0], shift_video=float(shift_video), shift_audio=float(shift_audio))`) -> `active_model_ref = ["18", 0]`, prompt passed through `strip_realism_trigger_from_prompt(prompt)`, `ref_image_size` honored (`"match"` or `"max"`), `res_multistep`/`beta`/`int(steps)` (`20` or `30`), `BasicGuider` (`CFG=1.0`).
       - When `use_realism_lora is True`: lazy safety check `download_hf_weight(REALISM_LORA_REPO, ...)`, node `"17"` `LoraLoaderModelOnly` (`strength_model=float(realism_strength)`), `active_model_ref = ["17", 0]`, `ensure_realism_trigger_in_prompt(...)`, `res_multistep`/`beta`/`int(steps)`.
     - Re-discover `ACTIVE_EPISODE` and compute flags via `resolve_episode_render_flags(ACTIVE_EPISODE, default_use_realism_lora=bool(USE_REALISM_LORA), default_steps=int(PRODUCTION_STEPS), default_realism_strength=float(REALISM_LORA_STRENGTH))` — **zero `0.0 -> 0.75` coercion** and exact `20` or `30` step fidelity!
2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}` — 6 cells preserved):**
   - **Cell 1:** Keep all 9 existing `@param` fields intact; add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` to `resolve_manifest_asset_gcs_path()`.
   - **Cell 3:** Remove Realism LoRA from unconditional base weights tuple; gate boot download strictly on `NEED_REALISM_AT_BOOT = any(p in ("realism_30step", "final_30step_realism", "final_30step", "realism") for p in QUEUED_PROFILES_AT_BOOT)` (`0` Realism LoRA bytes downloaded at boot when only Base Zero-LoRA or Turbo jobs are queued).
   - **Cell 4:** Add `"MiniMaxH3SigmaShift"` to `REQUIRED_EPISODE_NODES`.
   - **Cell 5:**
     - Convert `build_episode_clip_graph(...)` into clean **3-way dispatch**:
       1. `use_turbo=True` -> lazy Turbo LoRA download, node `"5"`, `MiniMaxH3SigmaShift(6.0, 3.0)`, `euler`/`simple`/`8`, strip `r34l1sm`.
       2. `use_realism_lora=True` -> lazy on-demand `download_hf_weight(REALISM_LORA_REPO, ...)`, node `"17"` Realism LoRA (`strength_model=float(realism_strength)`), `res_multistep`/`beta`/`int(steps)`, `ensure_realism_trigger_in_prompt`.
       3. `not use_turbo and not use_realism_lora` (**Base Zero-LoRA**) -> **ZERO `LoraLoaderModelOnly` node**, node `"18"` `MiniMaxH3SigmaShift(model=["1", 0], shift_video=float(shift_video), shift_audio=float(shift_audio))`, `res_multistep`/`beta`/`int(steps)` (`20` or `30`), strip `r34l1sm`.
     - Honor `ref_image_size` (`"max"` iff `"max"`, else `"match"`).
     - Remove `0.0 -> 0.75` trap in FIFO job loop (`L470-480`); preserve website job lock (`job_source == "website"` -> `realism_30step`, `use_realism_lora=True`, `realism_strength=0.75`).
3. **`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` — 6 cells preserved):**
   - **Cell 1:** Add `if cat == "styles" or kind == "style": return f"refs/styles/{fname}"` to `resolve_manifest_asset_gcs_path()`.
   - **Cell 5:** Honor manifest `ref_image_size` (`"match"` default; `"max"` when explicitly set).

---

### Module 7: Packaging, Config & Verification Suite
1. **`platodoom/config.py` (`L71-106`) & `bin/platodoom.mjs` (`L283-330`):** Add `"default_visual_style": None, "base_steps": 30` to `knightcore` default channel config schema (exact parity).
2. **`platodoom/bundle.py`, `bin/platodoom.mjs`, `tests/test_fs015_local_control_plane.py`:** Add `"platodoom/visual_styles.py"` in exact alphabetical order in BOTH `RUNTIME_BUNDLE_MANIFEST` arrays (176 -> 177) and update `self.assertEqual(len(py_manifest), 177)` in `tests/test_fs015_local_control_plane.py:130`.
3. **Dedicated FS-028 Test Suite (`tests/test_fs028_visual_styles_and_zero_lora.py`):**
   - Cold-boot import probe (`cli + films + channels + episode_compiler + visual_styles <= 500 ms`).
   - Official 6-section stylized & photorealistic compilation tests across all 3 entrypoints (`compile_episode_prompts`, `compile_single_custom_clip`, `reroll_single_clip`), all 3 backends (`agy-local`, warm `qwen3.8-27b`, `gemini`), and Verbatim mode (`<= 10 ms`, `style_opening` cleanly above `[Shot 1]`, zero `r34l1sm`, zero `aesthetics.md` Look & Lighting or `"Handheld"` leakage, truthful `9:16` / `16:9` aspect framing, zero LLM overwrite of `subject_definitions` & `retention_analysis`).
   - Reference provenance (Way A: GCS custom metadata roundtrip with `0` extra `head_object` calls, mismatched/unset `style_label` defaulting to restyle, `raw_photo` forbidding `fully_preserved` under stylization, `already stylized` matching target style enabling `fully_preserved` & `ref_image_size="max"`) + `Styles` category (Way B: upload/list/move/delete/preflight, `attribute_transfer`, `K=1` style-ref-only valid in `{Custom Clip Builder}`, `9 + 1 = 10` HTTP `400` fail-fast, style-ref-only auto-triggering Base Zero-LoRA).
   - Colab Zero-LoRA truthfulness tests executing real AST/namespace extraction of BOTH `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Episode_Batch.ipynb` (plus `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`): asserting **0 `LoraLoaderModelOnly` nodes**, **0 `r34l1sm` tokens**, exact **`20` and `30` steps** (`res_multistep`, `beta`, `shift_video=12.0`, `shift_audio=3.0`), **`0` Realism LoRA download calls** on Base Zero-LoRA runs, lazy Realism LoRA download when a later photorealistic batch job arrives, `refs/styles/` path resolution, `0.0 -> 0.75` regression guard, and legacy `episode.json` deserialization.
   - Live browser verification via scoped Playwright MCP against real `FilmsLocalServer` in isolated temp `PLATODOOM_HOME` (`0` JS console errors; interactive checks of `Styles` tab, `Already stylized` upload toggle, starter dropdown + freeform box, auto-Base badge, `20`/`30` step toggle, Turbo advisory, per-clip provenance flip, stale-clip banner; browser closed & temp server stopped cleanly; zero `.playwright-mcp/` committed).

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph

```mermaid
graph LR
    VS["platodoom/visual_styles.py\n(Pure Stdlib Domain Core)"]
    CFG["platodoom/config.py +\nbin/platodoom.mjs +\nplatodoom/bundle.py"]
    CH["platodoom/channels.py\n(Profiles, Thin Wrapper,\nValidator, Manifest, GCS Store)"]
    EC["platodoom/episode_compiler.py\n(Single-Call LLM Writer,\n3 Entrypoints + Verbatim)"]
    GC["platodoom/gemini_compiler.py\n(Parity Check Only)"]
    BQ["platodoom/batch_queue.py\n(bj_profile & needs_realism_lora)"]
    FC["platodoom/films_colab.py\n(@param Stamping, 0.0 Fix)"]
    FL["platodoom/films.py\n(REST API + Embedded SPA UI)"]
    NB1["notebooks/MiniMax_H3_Episode_Engine.ipynb"]
    NB2["notebooks/MiniMax_H3_Episode_Batch.ipynb"]
    NB3["notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"]
    TST["tests/test_fs028_*.py +\nExisting Suites + Playwright Live UI"]

    VS --> CH
    VS --> EC
    VS --> FL
    CFG --> CH
    CH --> EC
    CH --> BQ
    CH --> FC
    CH --> FL
    EC --> GC
    EC --> FL
    BQ --> FC
    FC --> FL
    NB1 --> FC
    NB2 --> FC
    NB3 --> FC
    FL --> TST
    NB1 --> TST
    NB2 --> TST
    NB3 --> TST
    CFG --> TST
```

### 3.2 Staged Execution DAG (Sequential Phases vs. Parallelizable Workstreams)

Because `architecture-implementer` is the single Stage 3 owner in one worktree, the DAG separates strict sequential dependency barriers from batches of independent edits/verifications that can be authored and validated in parallel turns:

```mermaid
flowchart TD
    P1["Phase 1 (Sequential Foundation)\nCreate platodoom/visual_styles.py\nSync RUNTIME_BUNDLE_MANIFEST (bundle.py, bin/platodoom.mjs, test_fs015)\nSync default channel keys (config.py, bin/platodoom.mjs)"]

    P2["Phase 2 (Sequential Core Domain)\nUpdate platodoom/channels.py:\n- base_30step / base_20step profiles + steps validation + list_render_profiles fix\n- Thin format_ref2va_prompt + validate_ref2va_prompt\n- validate_episode_manifest (styles, provenance, visual_style, ref_image_size)\n- ChannelGCSStore (refs/styles/, metadata provenance, preflight)"]

    P3A["Phase 3A (Parallel Track A — Compiler)\nUpdate platodoom/episode_compiler.py:\n- Official 6-section system prompt & _CLIP_ITEM_SCHEMA\n- Contradiction-free inputs (aesthetics, camera, true aspect ratio, provenance)\n- Episode, Custom Clip, Re-Roll & Verbatim + styles slot normalization\n- Verify platodoom/gemini_compiler.py parity"]

    P3B["Phase 3B (Parallel Track B — Staging & Queue)\nUpdate platodoom/batch_queue.py (needs_realism_lora)\nUpdate platodoom/films_colab.py (fix 0.0->0.75 trap, USE_REALISM_LORA & steps stamping)"]

    P3C["Phase 3C (Parallel Track C — 3 Tracked Notebooks)\nUpdate MiniMax_H3_Episode_Engine.ipynb (Cell 1/3/4/5)\nUpdate MiniMax_H3_Episode_Batch.ipynb (Cell 1/3/4/5)\nUpdate MiniMax_H3_Prompt_Lab_Turbo8.ipynb (Cell 1/5)\n(AST parse + empty outputs + secret scan)"]

    P4["Phase 4 (Sequential Control Plane & SPA UI)\nUpdate platodoom/films.py:\n- Backend routes (/api/files/upload provenance + styles, /settings, /compile, /clips/compile, /reroll-clip, /colab/launch, /batch/enqueue)\n- Embedded Studio HTML/CSS/JS (Styles tab, Already stylized upload, Channel default style, Whole-episode style bar, Auto-Base badge, 20/30 steps, Turbo advisory, 1-click provenance toggle, stale clip banner, fix recompactClipReferencesAndPrompt & syncKcDraftAssetsAndMusic)"]

    P5A["Phase 5A (Parallel Verification — Automated Tests & Cold Boot)\nWrite & run tests/test_fs028_visual_styles_and_zero_lora.py\nRun existing suites (test_batch_architecture_and_ui, test_batch_storage_and_compiler, test_colab_drive_notebook_sync, test_fs015_local_control_plane, test_web_api)\nMeasure live cold boot <= 500 ms"]

    P5B["Phase 5B (Parallel Verification — Live Browser E2E)\nBoot real FilmsLocalServer in isolated temp PLATODOOM_HOME\nVerify UI flows & 0 JS console errors via scoped Playwright MCP\nClose browser, stop server, verify git status clean of .playwright-mcp/"]

    P1 --> P2
    P2 --> P3A
    P2 --> P3B
    P2 --> P3C
    P3A --> P4
    P3B --> P4
    P3C --> P4
    P4 --> P5A
    P4 --> P5B
```

#### Phase Gate Criteria (Fail-Fast Before Advancing)
- **Exit Gate P1:** `python3 -c "import platodoom.visual_styles, platodoom.bundle"` succeeds in `< 50 ms`; `RUNTIME_BUNDLE_MANIFEST` matches byte-for-byte between `platodoom/bundle.py` and `bin/platodoom.mjs`.
- **Exit Gate P2:** `resolve_render_profile("base_30step", steps=20)` yields `profile_id="base_20step"`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `shift_video=12.0`, `shift_audio=3.0`; `resolve_render_profile("base_30step", steps=0)` raises `INVALID_RENDER_PROFILE`; `format_ref2va_prompt` preserves LLM-authored `subject_definitions` & `retention_analysis` and places `style_opening` cleanly above `[Shot 1]`; legacy `episode.json` validates cleanly.
- **Exit Gate P3 (A+B+C):**
  - P3A: All 3 entrypoints + Verbatim produce exact 6-section stylized & photorealistic prompts with zero `aesthetics.md` Look & Lighting or `"Handheld"` leakage and truthful `9:16`/`16:9` dimensions.
  - P3B: `build_configured_episode_notebook_dict(..., render_profile="base_20step")` stamps `USE_REALISM_LORA = False`, `PRODUCTION_STEPS = 20`, `REALISM_LORA_STRENGTH = 0` (never `0.75`).
  - P3C: All 3 `.ipynb` files pass `ast.parse` on every code cell, have `outputs == []`, pass `_assert_notebook_has_no_hardcoded_secrets`, resolve `refs/styles/<name>`, construct Base Zero-LoRA ComfyUI graphs with `0` `LoraLoaderModelOnly` nodes & `0` `r34l1sm`, and skip Realism LoRA download (`0` bytes) when unused.
- **Exit Gate P4:** `platodoom/films.py` imports cleanly; cold boot `cli + films + channels + episode_compiler` measured `<= 500 ms`; all new REST routes and SPA DOM IDs/handlers wired without syntax errors.
- **Exit Gate P5 (A+B):** 100% pass across `tests/test_fs028_visual_styles_and_zero_lora.py` and all regression suites (`test_batch_architecture_and_ui.py`, `test_batch_storage_and_compiler.py`, `test_colab_drive_notebook_sync.py`, `test_fs015_local_control_plane.py`, `test_web_api.py`), live Playwright UI check reports `0` console/page errors, `git diff --stat` confirms zero edits to out-of-scope files (`platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`), and no untracked `.playwright-mcp/` artifacts remain.

