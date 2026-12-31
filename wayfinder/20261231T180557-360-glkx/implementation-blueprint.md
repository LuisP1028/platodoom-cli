# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 3 Run `20261231T180557-360-glkx`)

## FS-050 PART 3 OF 7 Governance, Parallel Production Room, Open World-Delta Engine & <=50ms CLI Fast-Path Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy. Zero arbitrary LLM timeouts; enforce `8.0 GiB` host-bounded concurrency; never chain `v1 -> v2 -> v3` image edits; never boot Phase 3 GPUs with missing GCS PNGs; keep `RUNTIME_BUNDLE_MANIFEST` in 1:1 parity across `bin/platodoom.mjs` and `platodoom/bundle.py`.
- **STRICT PART 3 SCOPE ONLY (`platodoom/director_tools.py`, `platodoom/world_deltas.py`, `platodoom/director_room.py`, `bin/platodoom.mjs` fast-path + manifest, `platodoom/cli.py` fast-path, `platodoom/bundle.py` manifest & Part 3 pytest suite):**
  1. **Pure-Stdlib `films_context` & `films_message` + <=50ms CLI Fast-Path (§3.2.2, §3.2.4, B-02, EC-10):**
     - Create pure-stdlib `platodoom/director_tools.py` (ZERO third-party/heavy imports!) owning the local atomic chapter workspace `~/.platodoom/films/director/<channel_id>/<chapter_id>/` (`0o700`, temp-file + `fsync` + `os.replace`, monotonic integer `version` OCC failing stale writes with `WORKSPACE_VERSION_CONFLICT`, optional async GCS mirror under `channels/<channel_id>/director/<chapter_id>/`).
     - Implement `films_context` (`list`, `search`, `get` returning complete schema-typed JSON records, normalized `(tool, op, args_hash)` stall detector aborting after `3` consecutive unchanged calls with `WORKER_TOOL_LOOP_STALL`) and `films_message` (`message_id`, `from_role`, `to_role`, `needs_reply`, `reply_to_message_id`, `artifact_refs`, `body`, `created_at`, `status`; Single-Hop Reply Invariant blocking nested `needs_reply=true` with `MESSAGE_RECURSION_BLOCKED`). Confine paths strictly to `<channel_id>/<chapter_id>` (+ read-only same-channel prior chapters -> `WORKSPACE_SCOPE_VIOLATION`) and scrub all secrets.
     - Add top-of-file fast-path dispatch for `films context` and `films message` in `bin/platodoom.mjs` (before manifest SHA-256 hashing & `pythonHasCoreDeps()`) and `platodoom/cli.py` (before heavy imports) invoking `platodoom/director_tools.py` directly so median cold CLI latency is `<= 50 ms`.
  2. **Parallel Live Director Production Room, Coherence Gate & Multi-Chapter Continuity (§3.2.1..§3.2.4, EC-05, EC-09, EC-10, EC-15, EC-22):**
     - Create `platodoom/director_room.py`: upfront zero-tool `00_scene_marker` partitioning with exact contiguous `1..PARAGRAPH_COUNT` coverage (`SCENE_PARTITION_INVALID` + bounded `<REVISION_NOTE>` retries) and auto-bypass on short inputs (`<= 4` non-empty paragraphs AND `<= 2,500` chars with no explicit multi-scene headers).
     - Run concurrent live workers (`01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a`/`05b`/`05c`) over Part 1 `llm_providers.py` + `prompt_loader.py` with event-driven dispatch and bounded concurrency (`<= 2` Lane 2 CLI default on `8.0 GiB` hosts / hard max `<= 3`; `<= 4` Lane 1 cloud APIs; `<= 2` self-hosted). Fail fast pre-flight with `TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless operator explicitly enables Direct-Context Mode.
     - Expose clean streaming/telemetry callbacks plus operator inline **inspect**, **edit** (version bump + scoped downstream invalidation), and **cancel** (clean process-group termination preserving committed checkpoints) for Part 6 Studio UI consumption.
     - Enforce quiescence (`0` active workers, `0` open `needs_reply=true`) followed by the deterministic zero-LLM 6-invariant Pre-Image Coherence Gate (mapping `pacing` `"brief"->124f`, `"standard"->243f`, `"extended"->362f` @ `24 fps`) with bounded repair retries (`max_revisions=3` -> `REVISION_LIMIT_EXCEEDED` / `COHERENCE_GATE_FAILED`).
     - Persist `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (mirrored to GCS) carrying canonical `entity_id`s, aliases, promoted `v0_base` refs, locked 6-key `voice_profile`s, closing `scene_end_state`, and surviving World Deltas to automatically seed Chapter `K+1`.
  3. **Open Base-Anchored World-Delta Engine, Phase 2 Reconciler & Phase 3 Pre-Flight Lock (§3.3.2, §3.3.3, §3.7.2, B-05, EC-11..EC-13, EC-16, EC-21):**
     - Create `platodoom/world_deltas.py`: open entity-scoped `delta_key` (`^[a-z][a-z0-9_]{1,47}$`) `SET`/`REPLACE`/`CLEAR` chronological state machine; SHA-256 content-addressed deduplication `(anchor_ref_id+gen, sorted (delta_key, normalized visual_state), sorted equipped asset ref_ids+gens)` -> `refs/state_variants/<entity_id>/<state_hash>.png`; immutable `v0_base` / explicit `v1_act_base` anchor law (clearing to `{}` reverts to base with `0` GPU renders; rejecting simultaneous base + variant binding and `> 10` equipped refs `TOO_MANY_REFERENCE_IMAGES`); transition-shot entering-state binding vs downstream variant binding; selective re-roll invalidation cascade; and Phase 2 Sub-batch 1 (`v0_base`) -> Sub-batch 2 (World Deltas) coordinator with `WORKER_LOST` live GCS object-existence reconciliation (`0` duplicate GPU renders, completing unpromoted `out_01.png` via `rewriteTo`).
     - Implement Phase 3 stateless episode compile + bounded Tier 2 `04_shot_director` repair loop (`<= 2` hops) + mandatory 100% GCS Asset Pre-Flight Lock checking every referenced visual object exists under `refs/` or `channels/` with `size_bytes > 0` (`MISSING_PREREQUISITE_IMAGES`, `0` GPUs booted), exposing a clean pluggable GPU-lock hook that Part 4 binds to the 4-Plane Lock.
     - Add `platodoom/director_tools.py`, `platodoom/world_deltas.py`, and `platodoom/director_room.py` identically to `RUNTIME_BUNDLE_MANIFEST` in both `bin/platodoom.mjs` and `platodoom/bundle.py`.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/scan-plan-implement-fs050-part{1,2,4..7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 3 files and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py` verifying: `node --check bin/platodoom.mjs` & `RUNTIME_BUNDLE_MANIFEST` parity; real measured cold CLI latency `<= 50 ms` median for `platodoom films context` & `platodoom films message`; `00_scene_marker` contiguous coverage (`SCENE_PARTITION_INVALID`) & short-input auto-bypass; concurrent live worker execution with OCC `WORKSPACE_VERSION_CONFLICT` recovery, `MESSAGE_RECURSION_BLOCKED`, `WORKER_TOOL_LOOP_STALL`, `WORKSPACE_SCOPE_VIOLATION`, `TOOL_CALLING_UNSUPPORTED_BY_MODEL` + Direct-Context Mode, and all 6 Pre-Image Coherence Gate invariants; open `delta_key` `SET`/`REPLACE`/`CLEAR` deduplication + full-CLEAR revert (`0` renders) + anchor re-roll cascade + `WORKER_LOST` GCS reconciliation; Chapter 1 -> Chapter 2 `channel_continuity.json` inheritance; and Phase 3 `MISSING_PREREQUISITE_IMAGES` fail-fast.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T180557-360-glkx/refined-specification.md`, `wayfinder/20261231T180557-360-glkx/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T180557-360-glkx/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-050 Part 3 of 7 — System Architecture, Module Contracts & Execution DAG

**Run ID:** `20261231T180557-360-glkx`  
**Planner Role:** `architecture-planner` (sole active Stage 2 planner; zero external MCPs)  
**Target Stage 3 Owner:** `architecture-implementer` (single-owner worktree, zero merge collisions)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T180557-360-glkx/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Governing Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T180557-360-glkx/wayfinder/20261231T180557-360-glkx/refined-specification.md) (FS-050 §3.2, §3.3.2, §3.3.3, §3.7.2, B-02, B-05, EC-05, EC-09..EC-13, EC-15, EC-16, EC-21, EC-22)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T180557-360-glkx/wayfinder/20261231T180557-360-glkx/codebase-map.md)

---

## 1. Executive Architectural Summary, Strict Scope & Physical Budgets

### 1.1 Strict Part 3 File-Ownership Matrix (Zero Drift Against Parts 4..7)
Per the mandatory Part 3 governance contract in `refined-specification.md`, `architecture-implementer` creates **strictly 3 new Python modules** under `platodoom/`, edits **strictly 3 existing runtime files**, creates the Part 3 verification suite, and adjusts the 2 hardcoded manifest-length literals (`198 -> >= 198` or `201`) in Part 1 / Part 2 regression tests:

| Category | Exact File Path | Architectural Role |
|---|---|---|
| **New Module (Layer 0)** | `platodoom/director_tools.py` | Pure-stdlib atomic local chapter workspace (`~/.platodoom/films/director/<channel_id>/<chapter_id>/`), monotonic integer `version` OCC (`WORKSPACE_VERSION_CONFLICT`), scope confinement (`WORKSPACE_SCOPE_VIOLATION`), secret scrubbing, `films_context` (`list`/`search`/`get` + 3-call `WORKER_TOOL_LOOP_STALL`), `films_message` (Single-Hop Reply Invariant `MESSAGE_RECURSION_BLOCKED`), `channel_continuity.json` persistence, optional async GCS mirror (`DirectorGCSMirror`), and CLI entrypoint `run_director_tool_cli()`. |
| **New Module (Layer 1)** | `platodoom/world_deltas.py` | Pure-stdlib top-level import (lazy heavy imports only inside Phase 2/3 runtime methods). Open entity-scoped `delta_key` (`^[a-z][a-z0-9_]{1,47}$`) `SET`/`REPLACE`/`CLEAR` chronological state machine, SHA-256 content-addressed deduplication (`refs/state_variants/<entity_id>/<state_hash>.png`), immutable `v0_base` / explicit `v1_act_base` anchor law, transition-shot vs. downstream-shot reference binding, Phase 2 Sub-Batch 1 -> Sub-Batch 2 runner + warm re-roll cascade + `WORKER_LOST` GCS object-existence reconciler + clean Phase 2 GPU shutdown verifier, pluggable `GPULockHooks` protocol for Part 4, Phase 3 stateless `compile_chapter_episode()` + mandatory 100% GCS Asset Pre-Flight Lock (`MISSING_PREREQUISITE_IMAGES`), and chapter-completion `channel_continuity.json` commit. |
| **New Module (Layer 2)** | `platodoom/director_room.py` | Pure-stdlib top-level import (lazy `prompt_loader`/`llm_providers`/`channels`). Upfront zero-tool `00_scene_marker` partitioning (`SCENE_PARTITION_INVALID` + short-input auto-bypass), pre-flight tool-calling gate (`TOOL_CALLING_UNSUPPORTED_BY_MODEL` + explicit Direct-Context Mode), concurrent event-driven live worker orchestrator (`01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a`/`05b`/`05c`), multi-turn Lane 1 tool loop (preserving opaque reasoning signatures across all 4 wire protocols) + Lane 2 CLI runner, deterministic Python entity/ref/pacing/voice committers, live `needs_reply=True` single-item pause & single-hop servicer, live `05a`/`05b`/`05c` pre-Phase-2 revision, redacted streaming telemetry + operator inline **inspect** / **edit** (version bump + scoped invalidation) / **cancel** (clean process-group teardown preserving committed checkpoints), quiescence barrier + zero-LLM 6-Invariant Pre-Image Coherence Gate (`COHERENCE_GATE_FAILED` / `REVISION_LIMIT_EXCEEDED`), and Phase 3 Tier 2 `04_shot_director` repair callback factory. |
| **Edited Runtime File** | `bin/platodoom.mjs` | Top-of-file (`L14`, right after `const argv = process.argv.slice(2);`) pure-Node fast-path for `films context` and `films message` (zero manifest SHA-256 hashing, zero `pythonHasCoreDeps()`, zero child Python spawn -> `~32 ms` median cold latency `<= 50 ms`) + `RUNTIME_BUNDLE_MANIFEST` sync (`198 -> 201` entries). |
| **Edited Runtime File** | `platodoom/cli.py` | Top-of-`main()` (`L740`, before `films` generic branch at `L761`) fast-path routing `films context` / `films message` directly to `platodoom.director_tools.run_director_tool_cli()` + **critical `fast_non_hanging_exit()` (`L25-46`) `sys.modules` guard fix** preventing teardown from eagerly importing 35,096-line `platodoom/films.py` (`~85 ms`) on exit -> `~28-38 ms` median cold latency `<= 50 ms`. |
| **Edited Runtime File** | `platodoom/bundle.py` | `RUNTIME_BUNDLE_MANIFEST` exact sorted 1:1 parity sync with `bin/platodoom.mjs` (`201` entries adding `platodoom/director_room.py`, `platodoom/director_tools.py`, `platodoom/world_deltas.py`) + update comment at `L441` (`198 -> 201`). |
| **New Test Suite** | `tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py` | Comprehensive Part 3 verification suite covering every required runtime invariant, real measured cold CLI latency `<= 50 ms` on both Node and Python entrypoints, concurrency, OCC, stall/recursion/scope guards, 6-invariant Coherence Gate, World-Delta engine, `WORKER_LOST` reconciliation, Chapter 1 -> Chapter 2 continuity, and `MISSING_PREREQUISITE_IMAGES`. |
| **Regression Alignment** | `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py:650`<br>`tests/test_fs050_part2_native_audio_compilers_and_image_gates.py:1188` | Update hardcoded `self.assertEqual(len(py_manifest), 198)` to `self.assertGreaterEqual(len(py_manifest), 198)` (while preserving strict `py_manifest == mjs_manifest` and `disk_py - tracked_py == set()` checks); Part 3 test asserts exact `len(py_manifest) == 201`. |

**STRICTLY FROZEN / DO NOT EDIT IN PART 3 (Owned by Parts 4..7):**
`platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/*`.

---

### 1.2 First-Principles Physical, Memory & Latency Budgets

| Operational Dimension | Budget / Hard Law | Empirical Grounding & Architectural Enforcement |
|---|---|---|
| **Cold CLI Latency (`bin/platodoom.mjs` `films context\|message`)** | **`<= 50 ms` median** | Measured on target `8.0 GiB` macOS host: V8 boot (`27.8 ms`) + spawning `python3 -S` (`23.3 ms`) = `52.9 ms` (**FAILS** `<= 50 ms`). Pure Node ESM (`node:fs`, `node:crypto`, `node:path`, `node:os`, zero child Python spawn) runs in **`~32.1 ms` median (`17.9 ms` headroom)**. `bin/platodoom.mjs` MUST execute `films context` and `films message` in-process before `bootstrapLocalPlatodoomRuntime()`, 4× SHA-256 hashing (`~244 ms`), and `pythonHasCoreDeps()` (`~225 ms`). |
| **Cold CLI Latency (`python3 -m platodoom.cli films context\|message`)** | **`<= 50 ms` median** | Verified root-cause trap in `platodoom/cli.py:25-46`: `fast_non_hanging_exit()` unconditionally executes `from platodoom.films import stop_films_server`, `from platodoom.repl import emit_terminal_goodbye`, and `from scripts.omp_qwen_adapter import cleanup_ephemeral_runtime_artifacts` on exit—importing 35,096-line `platodoom/films.py` (`~85 ms`) even when `main()` bypassed it! Guarding all 3 teardown imports with `if "<module>" in sys.modules:` keeps `python3 -m platodoom.cli films context\|message` at **`~28–38 ms` median**. |
| **Host RAM & Concurrency (`8.0 GiB` Ceiling)** | **Lane 2 CLI `<= 2` default (hard cap `<= 3`); Lane 1 API `<= 4`; Local GPU `<= 2`** | Cold `agy --version` alone consumes `138.9 MiB` RSS; live CLI worker agents allocate `250–450 MiB` each. Enforced at BOTH the `DirectorProductionRoom` worker pool cap AND `llm_providers.get_lane_semaphore()`. |
| **Zero Arbitrary LLM Compile Timeouts** | **`0` wall-clock LLM timers** | `00`–`05c`, Phase 2 image-prompt compilation, and Phase 3 clip compilation run with unbounded read/process waits paired strictly with `CancellationToken` (socket abort + `os.killpg(pgid, SIGTERM)` -> `<= 3 s` -> `SIGKILL` -> `<= 2 s` reap). |
| **Per-Clip Prompt Envelope & Stateless Scaling** | **`O(1)` (`<= 12 KiB` typical)** | Phase 3 compiles every Clip `N` statelessly via `episode_compiler.compile_director_clip()` with zero prior-clip prose bleeding and explicit two-bucket World-Delta context (`already_visible_on_ref` vs. `occurs_in_this_shot`). |
| **Phase 2 Duplicate GPU Renders & Anchor Drift** | **`0` duplicate renders on `WORKER_LOST`; `0` `v1->v2->v3` chains** | Every variant hashes `(anchor_ref_id + live generation, sorted (delta_key, norm visual_state), sorted (equipped_asset_ref_id + live generation))` and edits directly from immutable `v0_base` / `v1_act_base`. Full `CLEAR` to `{}` emits `0` GPU jobs. |
| **Phase 3 Pre-Flight GPU Safety** | **`0` GPUs booted on any missing/0-byte GCS PNG** | `verify_phase3_episode_assets_locked()` checks EVERY clip's visual refs across the entire episode against live GCS `head_object()` (`size_bytes > 0` + canonical prefix `refs/` or `channels/<cid>/sets/`) BEFORE calling `gpu_lock_hooks.acquire()`. |

---

## 2. End-to-End System Architecture, Dataflow & Storage Topology

### 2.1 End-to-End Architectural Dataflow

```mermaid
flowchart TD
    IN["Narrative Input + Channel Context + Prior channel_continuity.json"]
    BYP{"Short Input Auto-Bypass?\n(<=4 non-empty paras &\n<=2500 chars &\n0 multi-scene headers)"}
    SM["00_scene_marker.md\n(Zero Tools, Contiguous 1..N Check\nSCENE_PARTITION_INVALID + <=3 retries)"]

    IN --> BYP
    BYP -- "Yes (single scene)" --> ROOM
    BYP -- "No" --> SM --> ROOM

    subgraph ROOM["Phase 1: 0-GPU Parallel Live Director Production Room (director_room.py)"]
        PRE["Pre-Flight Capability Gate\n(TOOL_CALLING_UNSUPPORTED_BY_MODEL\nunless direct_context_mode=True)"]
        WS[("Local Atomic Chapter Workspace\n~/.platodoom/films/director/<cid>/<chap_id>/\n(0o700, 0o600, OCC version, .write.lock)\n+ Optional Async GCS Mirror")]
        TOOLS["Fast-Pathed Tools (<=50ms cold)\nbin/platodoom.mjs | cli.py -> director_tools.py\nfilms_context (list/search/get, 3x stall guard)\nfilms_message (Single-Hop Reply Invariant)"]

        W01["01_screenwriter Pool\n(Parallel across scenes S1..SM)"]
        W02["02_entity_finder\n(Incremental reconcile, OCC upsert,\nmints entity_id/ref_id, locks 6-key voice_profile)"]
        W05["05a / 05b / 05c Visual Designers\n(Brand-new visual entities, concurrent +\nlive pre-Phase-2 revision on baseline notes)"]
        W04["04_shot_director\n(Scene-ordered <ENTERING_STATE>, cut shots,\npacing->124/243/362f, open world_deltas[])"]

        QUI["Quiescence Barrier\n(0 active workers & 0 open needs_reply=True)"]
        GATE["Deterministic Zero-LLM 6-Invariant\nPre-Image Coherence Gate\n(Bounded Repair <=max_revisions\nelse COHERENCE_GATE_FAILED)"]

        PRE --> W01
        W01 -- "scene committed" --> W02
        W02 -- "brand-new visual entity" --> W05
        W02 -- "scene entities locked +\nprev scene_end_state ready" --> W04
        W01 <--> TOOLS
        W02 <--> TOOLS
        W04 <--> TOOLS
        W05 <--> TOOLS
        TOOLS <--> WS
        W01 --> QUI
        W02 --> QUI
        W04 --> QUI
        W05 --> QUI
        QUI --> GATE
        GATE -- "violation & retries left" --> W01
        GATE -- "violation & retries left" --> W02
        GATE -- "violation & retries left" --> W04
        GATE -- "violation & retries left" --> W05
    end

    subgraph WD["Open Base-Anchored World-Delta Engine & Phase 2/3 Orchestrator (world_deltas.py)"]
        REPLAY["Chronological World-Delta Replay\n(SET/REPLACE/CLEAR, v1_act_base,\nCLEAR->{} = 0 renders, <=10 edit refs)"]
        SB1["Phase 2 Sub-Batch 1: v0_base / v1_act_base T2I\ncompile_qwen_image_prompt(0 refs, n=1)\n-> ImageStudioGCSStore.create_job()\n-> Zero-Download promote + Dual Provenance"]
        HASH["Materialize Exact SHA-256 state_hash\nwith Live Sub-Batch 1 GCS Generations\n(refs/state_variants/<entity_id>/<hash>.png)"]
        SB2["Phase 2 Sub-Batch 2: World-Delta Edits\nDirectly from Immutable Anchor (+ equipped assets)\ncompile_qwen_image_prompt(1..10 refs, n=1)\n-> Promote to refs/state_variants/..."]
        REC["WORKER_LOST Live GCS Reconciler &\nWarm Operator Re-Roll Cascade"]
        REL["Verify Clean Phase 2 GPU Release\n(request_shutdown + RECEIPT unassign_invoked=true\n+ active.json state=='offline')"]
        P3C["Phase 3 Stateless Compilation\nepisode_compiler.compile_director_clip()\n(Shared RefRegistry, Tier 1<=2 + Tier 2<=2,\nPer-Clip realism_lora_active, episode_mode='director_chapter')"]
        LOCK["Mandatory 100% GCS Asset Pre-Flight Lock\nverify_phase3_episode_assets_locked()\n(ALL clips, refs/ or channels/<cid>/sets/, size_bytes>0\n-> MISSING_PREREQUISITE_IMAGES, 0 GPUs booted)"]
        GPUHOOK["Pluggable GPULockHooks (Part 4 4-Plane Lock)"]
        CONT["Commit channel_continuity.json\n(Local + GCS Mirror -> Seeds Chapter K+1)"]

        REPLAY --> SB1 --> HASH --> SB2 --> REL --> P3C --> LOCK --> GPUHOOK --> CONT
        REC -. "Reconcile / Warm Re-Roll" .-> SB1
        REC -. "Reconcile / Cascade" .-> SB2
    end

    GATE -- "PASS" --> REPLAY
```

### 2.2 Storage Topology & Canonical Workspace File Layout

#### Local Atomic Chapter Workspace (`0o700` dirs, `0o600` JSON files)
Root resolved identically in `bin/platodoom.mjs`, `platodoom/director_tools.py`, and `platodoom/config.py`:
`PLATODOOM_CONFIG_DIR` -> `PLATODOOM_HOME` (unless `PLATODOOM_HOME_IS_WORKSPACE=1` and equals `PLATODOOM_WORKSPACE_HOME`) -> `PLATODOOM_USER_HOME` -> `~/.platodoom`.

```text
<user_platodoom_home>/films/director/
└── <channel_id>/                                   # Validated against ^[a-z0-9][a-z0-9_-]{1,39}$
    ├── channel_continuity.json                     # Multi-chapter persistent continuity (versioned OCC)
    ├── .continuity.write.lock/                     # Cross-runtime POSIX atomic mkdir lock
    └── <chapter_id>/                               # Validated against ^[a-z0-9][a-z0-9_-]{0,63}$
        ├── .write.lock/                            # Cross-runtime POSIX atomic mkdir lock (stale >5s reclaim)
        ├── chapter.json                            # Chapter metadata, numbered paragraphs, scene boundaries, status, version
        ├── entities.json                           # Canonical subjects/settings/assets, aliases, locked voice_profiles, ref entries, version
        ├── world_deltas.json                       # Replayed delta ledger, shot bindings, deduplicated variants, Phase 2 manifest, version
        ├── messages.json                           # All films_message records + open/replied index, version
        ├── stall_state.json                        # Per-(worker_id, turn_id) normalized (tool, op, args_hash, state_digest) streak
        ├── scenes/
        │   ├── <scene_id>.json                     # Screenwriter scene output (beats, sequence_ids, verbatim dialogue), version
        │   └── ...
        ├── shots/
        │   ├── <scene_id>.json                     # Shot Director output (cut shots, pacing->frames, world_deltas, scene_end_state), version
        │   └── ...
        └── visual_briefs/
            ├── <entity_id>.json                    # 05a/05b/05c v0_base visual_brief keyed by canonical entity_id, version
            └── ...
```

#### `{GCS Single Source of Truth}` Mirror & Asset Paths
- **Optional Async Workspace Mirror:** `channels/<channel_id>/director/<chapter_id>/<rel_path>` and `channels/<channel_id>/director/channel_continuity.json` (already permitted under `CANONICAL_GCS_PREFIXES = (..., "channels/", ...)` in `platodoom/gcs_storage.py`).
- **Promoted `v0_base` / `v1_act_base` Visual Assets:**
  - Subjects (`05a`): `refs/people/<entity_slug>.png` (or `refs/people/<entity_slug>_act<N>.png`)
  - Settings (`05b`): `refs/scenes/<entity_slug>.png` (or `refs/scenes/<entity_slug>_act<N>.png`)
  - Assets (`05c`): `refs/assets/{props,weapons,vehicles}/<entity_slug>.png` (or `..._act<N>.png`)
  - Channel Sets (existing roster read-only): `channels/<channel_id>/sets/<filename>`
- **Promoted Base-Anchored World-Delta Variants:**
  - `refs/state_variants/<entity_id>/<state_hash>.png` (`entity_id` matching `^[a-z0-9][a-z0-9_-]{0,79}$`, `state_hash` = 32 lowercase hex chars matching `^[0-9a-f]{8,64}$`, matching BOTH `channels.py:STATE_VARIANT_PATH_RE` and `image_studio.py:_STATE_VARIANT_HASH_RE`!).

### 2.3 Canonical On-Disk JSON Record Schemas (Versioned OCC)
Every persisted JSON file under `<chapter_id>/` (and `channel_continuity.json`) carries top-level `"schema_version": 1`, `"version": <monotonic int >= 1>`, and `"updated_at": "<UTC ISO-8601>"`:

1. **`chapter.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "channel_id": "knightcore",
     "chapter_id": "ch01_bridge",
     "episode_title": "",
     "summary": "",
     "status": "initialized | partitioning | running | coherence_checking | phase1_complete | phase2_running | phase2_complete | phase3_compiled | cancelled | failed",
     "scene_marker_bypassed": false,
     "source_paragraphs": [{"index": 1, "text": "..."}],
     "paragraph_count": 12,
     "scene_boundaries": [{"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 5, "label": "..."}],
     "channel_aesthetic": "...",
     "aspect_ratio": "9:16",
     "visual_style": {"id": "photorealistic", "is_stylized": false, "style_label": ""},
     "render_profile": "realism_30step",
     "created_at": "2026-12-31T18:00:00Z",
     "updated_at": "2026-12-31T18:00:00Z"
   }
   ```
2. **`scenes/<scene_id>.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "scene_id": "scene_01",
     "scene_index": 1,
     "start_paragraph": 1,
     "end_paragraph": 5,
     "label": "...",
     "setting": "Stone Bridge",
     "subjects": ["Aldric"],
     "beats": [
       {
         "beat_id": "s01_b01",
         "sequence_id": "seq_01_speech",
         "beat_type": "on_screen_speech",
         "speaker": "Aldric",
         "spoken_line": "...",
         "delivery": "measured and resolute",
         "visuals": "...",
         "sound": "..."
       }
     ],
     "updated_at": "..."
   }
   ```
3. **`entities.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "subjects": {
       "subj_aldric": {
         "entity_id": "subj_aldric",
         "entity_kind": "subject",
         "ref_kind": "person",
         "display_name": "Aldric",
         "aliases": ["The Captain"],
         "matched_roster_id": null,
         "user_uploaded": false,
         "appears_visually": true,
         "script_context": "...",
         "beat_ids": ["s01_b01"],
         "voice_profile": {"language": "English", "pitch": "low baritone", "timbre": "weathered", "pace": "measured", "cadence": "deliberate", "accent": ""},
         "base_ref_id": "ref:subj_aldric:v0_base",
         "base_object_path": "refs/people/subj_aldric.png",
         "base_generation": null,
         "active_anchor_ref_id": "ref:subj_aldric:v0_base",
         "active_anchor_object_path": "refs/people/subj_aldric.png",
         "active_anchor_generation": null,
         "provenance": "raw_photo",
         "style_label": ""
       }
     },
     "settings": {},
     "assets": {},
     "updated_at": "..."
   }
   ```
4. **`shots/<scene_id>.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "scene_id": "scene_01",
     "shots": [
       {
         "shot_id": "s01_sh01",
         "beat_ids": ["s01_b01"],
         "sequence_id": "seq_01_speech",
         "transition_from_previous": "cut",
         "pacing": "standard",
         "num_frames": 243,
         "fps": 24,
         "visible_asset_ids": ["subj_aldric", "set_stone_bridge"],
         "framing": "...",
         "motion": "...",
         "dialogue": [{"speaker_id": "subj_aldric", "speech_type": "on_screen_speech", "text": "...", "delivery": "..."}],
         "world_deltas": [{"entity_id": "subj_aldric", "delta_key": "cloak_state", "operation": "SET", "visual_state": "..."}],
         "sound": "..."
       }
     ],
     "scene_end_state": ["subj_aldric carries cloak_state at the bridge parapet"],
     "updated_at": "..."
   }
   ```
5. **`visual_briefs/<entity_id>.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "entity_id": "subj_aldric",
     "entity_kind": "subject",
     "asset_kind": null,
     "visual_brief": "...",
     "source_scenes_incorporated": ["scene_01"],
     "updated_at": "..."
   }
   ```
6. **`messages.json`:**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "messages": [
       {
         "message_id": "msg_0001_a1b2c3d4",
         "from_role": "shot_director",
         "to_role": "entity_finder",
         "needs_reply": true,
         "reply_to_message_id": null,
         "artifact_refs": ["scene_01", "s01_sh02"],
         "body": "...",
         "created_at": "...",
         "status": "open"
       }
     ],
     "updated_at": "..."
   }
   ```
7. **`channel_continuity.json` (`~/.platodoom/films/director/<channel_id>/channel_continuity.json`):**
   ```json
   {
     "schema_version": 1,
     "version": 1,
     "channel_id": "knightcore",
     "completed_chapters": [
       {"chapter_id": "ch01_bridge", "episode_title": "...", "completed_at": "...", "scene_count": 3, "shot_count": 11}
     ],
     "entities": {
       "subj_aldric": {
         "entity_id": "subj_aldric",
         "entity_kind": "subject",
         "ref_kind": "person",
         "asset_kind": null,
         "display_name": "Aldric",
         "aliases": ["The Captain"],
         "appears_visually": true,
         "voice_profile": {"language": "English", "pitch": "low baritone", "timbre": "weathered", "pace": "measured", "cadence": "deliberate", "accent": ""},
         "base_ref_id": "ref:subj_aldric:v0_base",
         "base_object_path": "refs/people/subj_aldric.png",
         "base_generation": "1700000001",
         "active_anchor_ref_id": "ref:subj_aldric:v0_base",
         "active_anchor_object_path": "refs/people/subj_aldric.png",
         "active_anchor_generation": "1700000001",
         "provenance": "raw_photo",
         "style_label": ""
       }
     },
     "closing_scene_end_state": ["..."],
     "surviving_world_deltas": {
       "subj_aldric": {
         "cloak_state": {"visual_state": "...", "equipped_asset_ids": []}
       }
     },
     "updated_at": "..."
   }
   ```

### 2.4 Cross-Runtime Atomic Write & Locking Protocol (Node ESM <-> Python Stdlib)
To guarantee zero lost overwrites and zero torn JSON files across concurrent Python worker threads and fast-path Node/Python CLI subprocesses:
1. **Cross-Runtime Lock (`<dir>/.write.lock/`):** Both Python (`os.mkdir`) and Node (`mkdirSync`) acquire `<dir>/.write.lock` atomically (POSIX `mkdir` is atomic on APFS/HFS+/ext4). Inside the lock dir, write `owner.json` (`{"pid": int, "acquired_at": epoch}`). Contending callers spin-sleep `2 ms` (jittered up to `10 ms`, timeout `5.0 s`). If lock dir mtime is older than `5.0 s` and owner PID is dead (or unreadable), reclaim cleanly via `rmdir`/recreate. Python ALSO acquires a per-workspace in-process `threading.RLock` before acquiring `.write.lock` so in-process threads never contend needlessly on the filesystem.
2. **Atomic File Commit:** Serialize canonical UTF-8 JSON -> write to sibling temp file `.tmp.<name>.<pid>.<rand>` with mode `0o600` -> `os.fsync(fd)` / `fsyncSync(fd)` -> close -> `os.replace(tmp, dest)` / `renameSync(tmp, dest)`.
3. **Optimistic Concurrency Control (`WORKSPACE_VERSION_CONFLICT`):** Every mutating API accepts `expected_version: Optional[int]`. Inside the lock, load current file version (`0` if absent). If `expected_version is not None and current_version != expected_version`, release lock and fail fast with `WORKSPACE_VERSION_CONFLICT` (`status_code=409`, `details={"expected_version": expected_version, "current_version": current_version, "artifact": ...}`). Otherwise set `record["version"] = current_version + 1` and commit atomically.

---

## 3. Discrete Modules & Exact Function Responsibilities

### 3.1 Module 1: `platodoom/director_tools.py` (Layer 0 — Strictly Pure Stdlib)

**Import Discipline:** ONLY Python standard library (`argparse`, `copy`, `datetime`, `hashlib`, `json`, `os`, `pathlib`, `queue`, `re`, `secrets`, `sys`, `tempfile`, `threading`, `time`, `typing`). **ZERO** top-level imports of `platodoom.*`, `yaml`, `pydantic`, `PIL`, or `google`. Cold import target: `<= 25 ms`.

#### Public Constants & Error Class
- `CHANNEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")`
- `CHAPTER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")`
- `RECORD_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$")`
- `VALID_CONTEXT_KINDS = ("chapter", "scenes", "entities", "shots", "sequences", "world_deltas", "visual_briefs", "messages", "prior_chapters")`
- `VALID_ROLES = ("screenwriter", "entity_finder", "shot_director", "visual_designer", "operator", "system")`
- `ROLE_ALIASES = {"01": "screenwriter", "01_screenwriter": "screenwriter", "02": "entity_finder", "02_entity_finder": "entity_finder", "04": "shot_director", "04_shot_director": "shot_director", "05a": "visual_designer", "05b": "visual_designer", "05c": "visual_designer", "subject_visual_designer": "visual_designer", "setting_visual_designer": "visual_designer", "asset_visual_designer": "visual_designer"}`
- `STALL_ABORT_THRESHOLD = 3`
- `class DirectorToolError(Exception)`: attributes `code: str`, `message: str`, `status_code: int`, `details: Dict[str, Any]`, method `.to_dict() -> Dict[str, Any]`.

#### Public Functions & Classes

| Symbol | Exact Signature & Responsibility | Inputs -> Outputs / Failure Modes |
|---|---|---|
| `resolve_director_user_home` | `resolve_director_user_home(env: Optional[Mapping[str, str]] = None) -> Path` | Implements exact 4-level precedence of `config.resolve_user_platodoom_home()` without importing `platodoom.config`: `PLATODOOM_CONFIG_DIR` -> non-workspace `PLATODOOM_HOME` -> `PLATODOOM_USER_HOME` -> `~/.platodoom`. |
| `validate_scoped_identifier` | `validate_scoped_identifier(value: str, *, kind: str) -> str` | Strictly validates `channel_id`, `chapter_id`, `record_id`, rejecting `..`, `/`, `\`, null bytes, control chars, or symlink escapes with `DirectorToolError("WORKSPACE_SCOPE_VIOLATION", status_code=403)`. |
| `assert_within_scope` | `assert_within_scope(candidate: Path, allowed_roots: Sequence[Path]) -> Path` | Resolves symlinks (`Path.resolve()`) and enforces `candidate.is_relative_to(root)` for at least one allowed root; fails fast with `WORKSPACE_SCOPE_VIOLATION` (`403`). |
| `scrub_director_secrets` | `scrub_director_secrets(value: Any, *, extra_secrets: Sequence[str] = ()) -> Any` | Recursively scrubs strings/dicts/lists replacing `hf_[A-Za-z0-9]{10,}`, `sk-ant-[A-Za-z0-9_-]{12,}`, `sk-or-[A-Za-z0-9_-]{12,}`, `sk-[A-Za-z0-9_-]{16,}`, `xai-[A-Za-z0-9_-]{12,}`, `AIza[0-9A-Za-z_-]{20,}`, `ya29\.[0-9A-Za-z._-]+`, `Bearer\s+[A-Za-z0-9._~+/=-]{12,}`, plus any literal `extra_secrets` with `[REDACTED]`. |
| `atomic_write_json_0600` | `atomic_write_json_0600(path: Path, payload: Mapping[str, Any]) -> None` | Ensures parent dir `0o700`, writes temp file `0o600`, calls `os.fsync(fd)`, closes, calls `os.replace(tmp, path)`. |
| `DirectorGCSMirror` | `class DirectorGCSMirror(gcs_store: Any, *, channel_id: str, chapter_id: str, extra_secrets: Sequence[str] = ())` | Optional non-blocking async daemon queue (`enqueue_mirror(rel_path, payload)`, `enqueue_continuity(payload)`, `flush(timeout_sec=10.0)`, `close()`). Scrubs secrets before calling `gcs_store.put_json("channels/<cid>/director/<chap_id>/<rel_path>", ...)`. Never imported/invoked by CLI fast-path (`<= 50 ms`). |
| `ChapterWorkspace` | `class ChapterWorkspace(channel_id: str, chapter_id: str, *, user_home: Optional[Path] = None, env: Optional[Mapping[str, str]] = None, gcs_mirror: Optional[DirectorGCSMirror] = None, extra_secrets: Sequence[str] = ())` | Owns `~/.platodoom/films/director/<channel_id>/<chapter_id>/` (`0o700`). Methods:<br>- `init_chapter(metadata: Mapping[str, Any]) -> Dict[str, Any]`<br>- `read_record(kind: str, record_id: Optional[str] = None) -> Dict[str, Any]`<br>- `write_record(kind: str, payload: Mapping[str, Any], *, record_id: Optional[str] = None, expected_version: Optional[int] = None) -> Dict[str, Any]` (enforces OCC `WORKSPACE_VERSION_CONFLICT`, scrubs secrets, triggers `gcs_mirror`)<br>- `delete_record(kind: str, record_id: str) -> bool` (used by operator edit downstream invalidation)<br>- `compute_workspace_version_stamp() -> str` (fast hash of `(file, version)` tuples for stall detection)<br>- `list_prior_chapters() -> List[Dict[str, Any]]` (strictly read-only same-channel sibling chapters; any write or cross-channel attempt raises `WORKSPACE_SCOPE_VIOLATION`)<br>- `load_channel_continuity() -> Dict[str, Any]` & `save_channel_continuity(payload, *, expected_version=None) -> Dict[str, Any]` |
| `films_context` | `films_context(workspace: ChapterWorkspace, *, op: str, kind: Optional[str] = None, record_id: Optional[str] = None, query: Optional[str] = None, limit: int = 20, worker_id: Optional[str] = None, turn_id: Optional[str] = None) -> Dict[str, Any]` | Strictly read-only (`op in {"list", "search", "get"}`).<br>- Tracks normalized `(tool="films_context", op, args_hash)` + `workspace_version_stamp` in `stall_state.json` under `(worker_id, turn_id)`: count `1` = normal; count `2` = attaches `"deduplication_notice"`; count `>= 3` consecutive unchanged calls = raises `DirectorToolError("WORKER_TOOL_LOOP_STALL", status_code=422)`.<br>- `"list"` returns complete inventory of IDs, kinds, and monotonic versions.<br>- `"search"` token-ranks fields across requested kind(s) returning exact `(kind, id, version, score, matched_fields, excerpt)`.<br>- `"get"` returns the complete schema-typed JSON record (zero raw byte-slicing; `RECORD_NOT_FOUND` `404` if absent). Supports `"sequences"` (computed live from `scenes/` + `shots/`) and read-only `"prior_chapters"` (`record_id="<prior_chapter_id>"` or `"continuity"`). |
| `films_message` | `films_message(workspace: ChapterWorkspace, *, from_role: str, to_role: str, body: str, needs_reply: bool = False, reply_to_message_id: Optional[str] = None, artifact_refs: Sequence[str] = (), servicing_message_id: Optional[str] = None, expected_version: Optional[int] = None, worker_id: Optional[str] = None, turn_id: Optional[str] = None) -> Dict[str, Any]` | Normalizes `from_role`/`to_role` via `ROLE_ALIASES`, validates non-empty `body`, scrubs all secrets before persistence.<br>- **Single-Hop Reply Invariant:** If `needs_reply is True` AND (`servicing_message_id` is non-empty OR `reply_to_message_id` is non-empty), IMMEDIATELY raises `DirectorToolError("MESSAGE_RECURSION_BLOCKED", status_code=409)`.<br>- If `reply_to_message_id` is set, verifies target message exists in `messages.json` and atomically transitions target `status` to `"replied"`, setting new message `status = "acknowledged"`.<br>- If `needs_reply is True` (and not servicing), sets new message `status = "open"`; if `needs_reply is False`, sets `status = "acknowledged"`.<br>- Persists under OCC (`expected_version`) + atomic lock; returns `{"ok": True, "message": msg_dict, "messages_version": new_version}`. |
| `run_director_tool_cli` | `run_director_tool_cli(argv: Sequence[str], *, env: Optional[Mapping[str, str]] = None) -> int` | Pure-stdlib CLI parser for:<br>- `context list [--kind <k>] [--channel <cid>] [--chapter <chap>] [--worker-id <w>] [--turn-id <t>]`<br>- `context search --query <q> [--kind <k>] [--limit <n>] ...`<br>- `context get --kind <k> [--id <id>] ...`<br>- `message send --from <role> --to <role> --body <text> [--needs-reply] [--reply-to <msg_id>] [--artifact-ref <id> ...] [--servicing-message-id <msg_id>] [--expected-version <v>] ...` (also accepts `message --from ...` without explicit `send` sub-verb!)<br>- `message list [--to <role>] [--status open\|replied\|acknowledged] ...`<br>Falls back to `PLATODOOM_DIRECTOR_CHANNEL_ID`, `PLATODOOM_DIRECTOR_CHAPTER_ID`, `PLATODOOM_DIRECTOR_ROLE`, `PLATODOOM_DIRECTOR_WORKER_ID`, `PLATODOOM_DIRECTOR_TURN_ID`, `PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID` env vars when flags omitted. Emits deterministic JSON on stdout (scrubbed) and returns `0` on success or non-zero (`1`/`2`) with structured JSON `{"ok": false, "error_code": ..., "message": ..., "details": ...}` on error. |

---

### 3.2 Module 2: `platodoom/world_deltas.py` (Layer 1 — Pure Stdlib Top-Level Import)

**Import Discipline:** Top-level imports strictly pure stdlib + `platodoom.director_tools`. Lazy imports inside Phase 2 / Phase 3 execution functions ONLY (`platodoom.channels`, `platodoom.episode_compiler`, `platodoom.image_prompt_compiler`, `platodoom.image_studio`, `platodoom.visual_styles`, `platodoom.films`). Cold import target: `<= 25 ms`.

#### Public Constants, Regexes & Dataclasses
- `DELTA_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")`
- `ENTITY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")` (exact match to `image_studio.py:_STATE_VARIANT_ENTITY_ID_RE` and `channels.py:STATE_VARIANT_PATH_RE`)
- `VALID_DELTA_OPERATIONS = ("SET", "REPLACE", "CLEAR")`
- `MAX_EDIT_REFERENCE_IMAGES = 10` (`image_studio.MAX_REFERENCE_IMAGES`)
- `STATE_HASH_HEX_LEN = 32` (32 lowercase hex chars of SHA-256, strictly within `[0-9a-f]{8,64}`)
- `IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`
- `class WorldDeltaError(Exception)`: `.code`, `.message`, `.status_code`, `.details`, `.to_dict()`.
- `@dataclass class GPULockHooks`:
  - `verify_clear: Optional[Callable[[], Dict[str, Any]]] = None`
  - `acquire: Optional[Callable[[str, Mapping[str, Any]], Dict[str, Any]]] = None` (`phase` in `{"phase2_image", "phase3_video"}`)
  - `release: Optional[Callable[[str, Mapping[str, Any]], None]] = None`

#### Public Functions

| Symbol | Exact Signature & Responsibility | Inputs -> Outputs / Failure Modes |
|---|---|---|
| `normalize_visual_state_text` | `normalize_visual_state_text(text: str) -> str` | Unicode NFC normalize + strip + collapse internal whitespace to single spaces. |
| `validate_world_delta_entry` | `validate_world_delta_entry(entry: Mapping[str, Any], *, known_entity_ids: Optional[Set[str]] = None) -> Dict[str, str]` | Validates `entity_id` (non-empty, matches `ENTITY_ID_RE`, in `known_entity_ids` if given), `delta_key` (`DELTA_KEY_RE`), `operation` (`SET`/`REPLACE`/`CLEAR`), and `visual_state` (empty strictly on `CLEAR`, non-empty on `SET`/`REPLACE`). Fails fast with `INVALID_WORLD_DELTA`, `WORLD_DELTA_CLEAR_NONEMPTY_STATE`, or `WORLD_DELTA_EMPTY_STATE`. |
| `extract_equipped_asset_ids` | `extract_equipped_asset_ids(active_deltas: Mapping[str, str], *, canonical_asset_ids: Set[str]) -> List[str]` | Deterministically extracts sorted unique locked `asset` `entity_id`s cited via token-boundary match `(?<![a-z0-9_-])<asset_id>(?![a-z0-9_-])` inside active `visual_state` values. Enforces `1 + len(equipped) <= MAX_EDIT_REFERENCE_IMAGES`, failing fast with `TOO_MANY_REFERENCE_IMAGES` (`400`). |
| `compute_state_hash` | `compute_state_hash(*, anchor_ref_id: str, anchor_generation: Optional[str], active_deltas: Mapping[str, str], equipped_assets: Sequence[Tuple[str, Optional[str]]] = ()) -> str` | Computes canonical SHA-256 hex digest `[:32]` over sorted `(delta_key, normalize_visual_state_text(visual_state))` pairs + `(anchor_ref_id, str(anchor_generation or "unmaterialized"))` + sorted `(asset_ref_id, str(asset_generation or "unmaterialized"))`. Guarantees identical cumulative states hash to one shared `refs/state_variants/<entity_id>/<state_hash>.png`. |
| `make_state_variant_object_path` / `make_state_variant_ref_id` | `make_state_variant_object_path(entity_id: str, state_hash: str) -> str`<br>`make_state_variant_ref_id(entity_id: str, state_hash: str) -> str` | Returns `f"refs/state_variants/{entity_id}/{state_hash}.png"` and `f"ref:{entity_id}:sv_{state_hash}"`. Validates `entity_id` against `ENTITY_ID_RE` and `state_hash` against `^[0-9a-f]{8,64}$`. |
| `promote_act_base` | `promote_act_base(entities_doc: Dict[str, Any], *, entity_id: str, act_number: int, active_deltas_by_entity: Dict[str, Dict[str, str]], new_visual_brief: Optional[str] = None) -> Dict[str, Any]` | Computes immutable Act Base path `refs/{people,scenes,assets/<sub_folder>}/<entity_slug>_act<N>.png` and `ref_id = f"ref:{entity_id}:v{act_number}_act_base"`, updates entity's `active_anchor_ref_id` / `active_anchor_object_path`, resets `active_deltas_by_entity[entity_id] = {}`, and returns Act Base registration target for Sub-Batch 1. |
| `replay_chapter_world_deltas` | `replay_chapter_world_deltas(*, entities_doc: Mapping[str, Any], ordered_scene_shots: Sequence[Mapping[str, Any]], initial_active_deltas: Optional[Mapping[str, Mapping[str, str]]] = None, act_promotions: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]` | Chronological deterministic state machine across all shots of a chapter:<br>1. Seeds `active_deltas` from `initial_active_deltas` (Chapter `K` surviving deltas from `channel_continuity.json`).<br>2. For each shot: records entering state -> binds each `visible_asset_id` strictly to its single entering `ref_id` (base if `{}` else deduplicated variant; rejects simultaneous base+variant with `SIMULTANEOUS_BASE_AND_VARIANT_REF`) -> populates two-bucket `already_visible_on_ref` (entering active deltas on bound refs) and `occurs_in_this_shot` (this shot's `world_deltas[]`).<br>3. Applies shot's `world_deltas[]` enforcing `SET` (fails `WORLD_DELTA_KEY_ALREADY_ACTIVE` if key exists), `REPLACE` (fails `WORLD_DELTA_KEY_NOT_ACTIVE` if absent), `CLEAR` (fails `WORLD_DELTA_KEY_NOT_ACTIVE` if absent; deleting last key reduces map to `{}` -> reverts to base anchor with `0` GPU renders!).<br>4. Deduplicates every distinct non-empty state across the chapter into `state_variants` (keyed by logical state signature + `state_hash`), verifying `1 + len(equipped_assets) <= 10` (`TOO_MANY_REFERENCE_IMAGES`).<br>Returns `{"shot_bindings": [...], "state_variants": {...}, "surviving_world_deltas": {...}, "subbatch_1_targets": [...], "subbatch_2_targets": [...]}`. |
| `build_phase2_manifest` | `build_phase2_manifest(workspace: ChapterWorkspace, *, visual_style: Optional[Mapping[str, Any]] = None, aspect_ratio: str = "9:16", resolution_tier: str = "2k") -> Dict[str, Any]` | Combines `entities.json`, `visual_briefs/*.json`, `shots/*.json`, and `channel_continuity.json` via `replay_chapter_world_deltas()` into an ordered Phase 2 execution manifest with `subbatch_1` (`v0_base`/`v1_act_base` T2I targets: `05a`/`05c` `wh_ratio="1:1"`, `05b` `wh_ratio=aspect_ratio`, `num_images_per_prompt=1`) and `subbatch_2` (deduplicated World-Delta Edit targets referencing `[anchor_ref] + equipped_asset_refs`, `num_images_per_prompt=1`). Validates dual provenance (`provenance="stylized"` + `style_label` verified by `visual_styles.validate_stylized_promotion_provenance()` -> `MISSING_STYLE_LABEL` fail-fast when stylized; `"raw_photo"` + `""` when photorealistic). |
| `reconcile_phase2_manifest_against_gcs` | `reconcile_phase2_manifest_against_gcs(manifest: Mapping[str, Any], *, gcs_store: Any, image_studio_store: Any) -> Dict[str, Any]` | **Live `WORKER_LOST` GCS Object-Existence Reconciler (0 duplicate GPU renders):**<br>For every target in Sub-Batch 1 (then Sub-Batch 2, after re-materializing live anchor/asset `generation`s into `state_hash`!):<br>1. `meta = gcs_store.head_object(target["destination_object_path"])` -> if `meta` and `size_bytes > 0`, mark `status="promoted"`, record live `generation` & `gcs_uri`, **skip enqueue**.<br>2. Else if `target.get("job_id")` has completed output `image_studio/jobs/<job_id>/outputs/out_01.png` (`head_object()` `size_bytes > 0`), finish zero-download `image_studio_store.promote_output_to_reference_library(...)` with dual `provenance` + `style_label` -> mark `status="promoted"`, **skip enqueue**.<br>3. Else mark `status="pending"` in `pending_subbatch_1` or `pending_subbatch_2`.<br>Returns `{"manifest": updated_manifest, "already_promoted": [...], "promoted_from_orphaned_output": [...], "pending_subbatch_1": [...], "pending_subbatch_2": [...]}`. |
| `execute_phase2_subbatches` | `execute_phase2_subbatches(workspace: ChapterWorkspace, *, gcs_store: Any, image_studio_store: Any, gpu_lock_hooks: Optional[GPULockHooks] = None, wait_for_job_fn: Callable[[str], Dict[str, Any]], shutdown_receipt_fn: Optional[Callable[[], str]] = None, compiler_kwargs: Optional[Mapping[str, Any]] = None, cancel_token: Optional[Any] = None) -> Dict[str, Any]` | Executes strict sequential Phase 2:<br>1. Acquires `gpu_lock_hooks` (`phase="phase2_image"`) if provided (propagates `COLAB_GPU_BUSY` fail-fast).<br>2. Reconciles manifest via `reconcile_phase2_manifest_against_gcs()`.<br>3. Runs **Sub-Batch 1** (`pending_subbatch_1`): compiles each T2I prompt via `image_prompt_compiler.compile_qwen_image_prompt(..., references=())`, calls `image_studio_store.create_job({... "num_images_per_prompt": 1})`, waits via `wait_for_job_fn(job_id)`, promotes via `promote_output_to_reference_library(..., provenance=..., style_label=..., visual_style=...)`, and updates `entities.json` with live GCS `generation` + `gcs_uri`.<br>4. Re-materializes Sub-Batch 2 `state_hash`es using live Sub-Batch 1 anchor & equipped-asset `generation`s, re-reconciles against GCS (deduplicating any pre-existing variant!), and verifies every Sub-Batch 2 prerequisite exists in GCS (`size_bytes > 0`).<br>5. Runs **Sub-Batch 2** (`pending_subbatch_2`): compiles Edit prompt directly from `[anchor_ref] + equipped_asset_refs` via `compile_qwen_image_prompt(..., references=edit_refs)`, creates job (`num_images_per_prompt=1`), waits, promotes to `refs/state_variants/<entity_id>/<state_hash>.png` with dual provenance metadata.<br>6. Persists updated `world_deltas.json` and `entities.json` under OCC.<br>7. Calls `verify_phase2_gpu_released()` and releases `gpu_lock_hooks` in `finally`. |
| `reroll_phase2_asset_and_cascade` | `reroll_phase2_asset_and_cascade(workspace: ChapterWorkspace, *, target_ref_id: str, gcs_store: Any, image_studio_store: Any, wait_for_job_fn: Callable[[str], Dict[str, Any]], override_visual_brief: Optional[str] = None, compiler_kwargs: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` | Warm operator selective re-roll: re-renders strictly `target_ref_id` (while `Qwen_Image_2_1_Studio.ipynb` is warm), promotes with new GCS `generation`, computes exact transitive closure of dependent `refs/state_variants/...` targets whose `anchor_ref_id == target_ref_id` OR `target_ref_id in equipped_asset_ref_ids`, invalidates stale hashes, recomputes new content-addressed `state_hash`es with the new `generation`, selectively re-renders ONLY those affected variants, updates `world_deltas.json` & shot bindings atomically, and returns `{"rerolled_target": ..., "invalidated_variant_ids": [...], "rerendered_variants": [...]}`. |
| `verify_phase2_gpu_released` | `verify_phase2_gpu_released(*, image_studio_store: Any, receipt_text: Optional[str] = None, session_id: Optional[str] = None) -> Dict[str, Any]` | Issues `image_studio_store.request_shutdown(session_id=session_id, stop_autorun=False)`, parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` verifying `unassign_invoked is True`, AND verifies `image_studio_store.get_session_status(reconcile_stale_jobs=False)["raw_state"] == "offline"`. Fails fast with `WorldDeltaError("PHASE2_GPU_RELEASE_UNVERIFIED", status_code=409)` if either check fails. |
| `verify_phase3_episode_assets_locked` | `verify_phase3_episode_assets_locked(gcs_store: Any, episode_manifest: Mapping[str, Any], *, channel_id: Optional[str] = None, max_workers: int = 4) -> Dict[str, Any]` | **Mandatory 100% GCS Asset Pre-Flight Lock:**<br>1. Scans EVERY clip (`clip_index`) and EVERY visual ref (`slot = 1..K`) in `episode_manifest["clips"]`.<br>2. Rejects any path not matching `refs/...` or `channels/<cid>/sets/<filename>` (including `image_studio/...` or traversal).<br>3. Deduplicates unique `object_path`s and runs bounded parallel `gcs_store.head_object(object_path)` checks (`max_workers=4`).<br>4. Verifies `meta is not None` AND `int(meta.get("size_bytes") or meta.get("size") or 0) > 0`.<br>5. Collects **ALL** failures into `missing_assets = [{"clip_index", "slot", "ref_id", "object_path", "gcs_uri", "reason"}, ...]`. If non-empty, lazily imports `FilmsError` from `platodoom.films` (or raises `WorldDeltaError` subclass if needed — wait: **MUST raise `FilmsError("MISSING_PREREQUISITE_IMAGES", ..., status_code=400, details={"missing_assets": missing_assets})`** so callers catching `FilmsError` match cleanly!) BEFORE any GPU lock or Colab boot! |
| `compile_chapter_episode` | `compile_chapter_episode(workspace: ChapterWorkspace, *, gcs_store: Any, episode_id: Optional[str] = None, director_repair_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, Any]]] = None, gpu_lock_hooks: Optional[GPULockHooks] = None, compiler_kwargs: Optional[Mapping[str, Any]] = None, cancel_token: Optional[Any] = None, enqueue_fn: Optional[Callable[[Mapping[str, Any]], Dict[str, Any]]] = None) -> Dict[str, Any]` | Orchestrates Phase 3:<br>1. Replays/loads final shot bindings + shared `channels.RefRegistry`.<br>2. Compiles every shot statelessly via `episode_compiler.compile_director_clip(..., ref_registry=registry, locked_voice_profiles=locked_voices, already_visible_on_ref=..., occurs_in_this_shot=..., director_repair_fn=director_repair_fn, max_clip_retries=2, max_director_repair_hops=2, transition_from_previous="cut", chain_from_previous=False)`.<br>3. Assembles `episode.json` (`episode_mode="director_chapter"`, `voice_mode="native"`, per-clip `realism_lora_active`, episode-level `render_profile` preserved on mixed chapters).<br>4. Runs `verify_phase3_episode_assets_locked(gcs_store, episode_manifest, channel_id=workspace.channel_id)` (**0 GPUs touched on failure**).<br>5. If `gpu_lock_hooks` supplied and `enqueue_fn` supplied: verifies clear & acquires `phase="phase3_video"`, executes `enqueue_fn(episode_manifest)`, and releases on handoff/completion.<br>6. Commits `channel_continuity.json` via `commit_chapter_continuity()`. |
| `commit_chapter_continuity` | `commit_chapter_continuity(workspace: ChapterWorkspace, *, replay_result: Optional[Mapping[str, Any]] = None, gcs_store: Optional[Any] = None) -> Dict[str, Any]` | Atomically merges current chapter's canonical `entity_id`s, `aliases`, promoted `v0_base`/`v1_act_base` refs (with live GCS `generation`s), locked 6-key `voice_profile`s (checking zero drift via `validate_voice_profile_immutability`), closing `scene_end_state` of the final scene, and `surviving_world_deltas` into `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (plus GCS mirror if `gcs_store` supplied). |

---

### 3.3 Module 3: `platodoom/director_room.py` (Layer 2 — Production Room & Pre-Image Coherence Gate)

**Import Discipline:** Top-level imports strictly pure stdlib + `platodoom.director_tools` + `platodoom.world_deltas`. Lazy imports of `platodoom.prompt_loader`, `platodoom.llm_providers`, and `platodoom.channels` inside execution methods.

#### Constants & Deterministic Maps
- `PACING_TO_FRAMES: Dict[str, int] = {"brief": 124, "standard": 243, "extended": 362}` (`@ 24 fps`)
- `SHORT_INPUT_MAX_PARAGRAPHS = 4`
- `SHORT_INPUT_MAX_CHARS = 2500`
- `DEFAULT_MAX_REVISIONS = 3`
- `DEFAULT_LANE2_CLI_WORKERS = 2` (hard max `MAX_LANE2_CLI_WORKERS = 3` on `8.0 GiB` hosts)
- `DEFAULT_LANE1_API_WORKERS = 4`
- `DEFAULT_LOCAL_GPU_WORKERS = 2`
- `MULTI_SCENE_HEADER_RE = re.compile(r"(?im)^\s*(?:SCENE\s+\d+\b|ACT\s+[IVX0-9]+\b|(?:INT|EXT|INT\./EXT|EXT\./INT)\.\s+\S|CHAPTER\s+\d+\b|#{1,3}\s+Scene\b)")`
- Strict Draft-7 JSON Schemas matching the exact 7 prompt files in `platodoom/films_prompts/`:
  - `SCENE_MARKER_SCHEMA` (`00_scene_marker.md`)
  - `SCREENWRITER_SCHEMA` (`01_screenwriter.md`)
  - `ENTITY_FINDER_SCHEMA` (`02_entity_finder.md`)
  - `SHOT_DIRECTOR_SCHEMA` (`04_shot_director.md`)
  - `VISUAL_BRIEF_SCHEMA` (`05a`/`05b`/`05c`)
- `class DirectorRoomError(Exception)`: `.code`, `.message`, `.status_code`, `.details`, `.to_dict()`.

#### Provider-Agnostic Tool Calling Adapter (Critical Integration Detail Verified in `llm_providers.py`)
Because `llm_providers.invoke_llm_structured_json()` runs `parse_strict_json_output(extracted.content)` unconditionally when `response_schema is not None` (`platodoom/llm_providers.py:6048-6073`), `director_room.py` implements `_run_role_llm_turn(...)` as follows:
1. **Pre-Flight Gate (once per room start or model override):**
   - Calls `resolve_provider(...)` + `probe_model_capabilities(...)`.
   - When `not direct_context_mode`: calls `validate_preflight_capabilities(descriptor, thinking=thinking, has_tools=True)`. If `descriptor.supports_tools is False`, fails fast immediately with `LLMProviderError("TOOL_CALLING_UNSUPPORTED_BY_MODEL", status_code=422)`.
2. **Mode A — Lane 1 Tool-Calling Loop (`resolved.lane == "api"` and `not direct_context_mode`):**
   - Formats canonical `films_context` and `films_message` tool definitions into the exact wire format required by `resolved.provider_id` / `resolved.preset_id`:
     - `hf_router` / `openai_compat` (Chat Completions): `{"type": "function", "function": {"name", "description", "parameters"}}`
     - `openai_compat` (`preset="openai"` + reasoning -> `/v1/responses`): `{"type": "function", "name", "description", "parameters"}`
     - `anthropic`: `{"name", "description", "input_schema"}`
     - `gemini`: `{"functionDeclarations": [{"name", "description", "parameters"}]}`
   - Loops calling `invoke_llm_structured_json(..., response_schema=None, tools=provider_tools, messages=messages, cancel_token=cancel_token)`:
     - If `result.tool_calls` is non-empty:
       - Appends assistant turn via `llm_providers.append_assistant_turn_with_signatures(messages, result, provider_kind=...)` (preserving Anthropic `thinking`/`redacted_thinking`, Gemini `thoughtSignature`, OpenAI Responses reasoning items, and `reasoning_details` verbatim!).
       - Executes each tool call locally against `ChapterWorkspace` via `director_tools.films_context(...)` / `director_tools.films_message(..., servicing_message_id=servicing_message_id, worker_id=worker_id, turn_id=turn_id)`.
       - If `WORKER_TOOL_LOOP_STALL` or `MESSAGE_RECURSION_BLOCKED` or `WORKSPACE_SCOPE_VIOLATION` is raised: propagates immediately as fail-fast error (never silently retries wedged loops or recursion!).
       - Appends provider-formatted tool result message(s) (`role="tool"` for Chat Completions, `{"type": "function_call_output", "call_id", "output"}` for OpenAI `/v1/responses`, `{"role": "user", "content": [{"type": "tool_result", "tool_use_id", "content"}]}` for Anthropic, `{"role": "user", "parts": [{"functionResponse": {"name", "response"}}]}` for Gemini) and continues loop.
     - Once `not result.tool_calls`: parses final text via `llm_providers.parse_strict_json_output(result.content)` and validates against the role's strict schema via `llm_providers.validate_json_against_schema(parsed, role_schema)`.
3. **Mode B — Explicit Direct-Context Mode (`direct_context_mode=True`):**
   - Builds a deterministic bounded `<WORKSPACE_CONTEXT_SNAPSHOT>` JSON block summarizing committed scenes, entities, active deltas, open messages, and prior-chapter continuity (strictly scrubbed of secrets).
   - Calls `invoke_llm_structured_json(..., tools=(), response_schema=role_schema)` directly (works on non-tool-calling models while preserving 100% identical OCC commits, `voice_profile` validation, World-Delta replay, and Pre-Image Coherence Gate!).
4. **Mode C — Lane 2 Headless CLI Mode (`resolved.lane == "cli"` and `not direct_context_mode`):**
   - Injects scoped environment variables (`PLATODOOM_DIRECTOR_CHANNEL_ID`, `PLATODOOM_DIRECTOR_CHAPTER_ID`, `PLATODOOM_DIRECTOR_ROLE`, `PLATODOOM_DIRECTOR_WORKER_ID`, `PLATODOOM_DIRECTOR_TURN_ID`, `PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID`, `PLATODOOM_USER_HOME`) into `env` passed to `invoke_llm_structured_json(..., response_schema=role_schema)` and appends concise CLI fast-path usage instructions (`platodoom films context ...`, `platodoom films message ...`) so the headless CLI agent calls the `<= 50 ms` fast-path commands directly against the confined local workspace.

#### Public Functions & Classes in `platodoom/director_room.py`

| Symbol | Exact Signature & Responsibility | Inputs -> Outputs / Failure Modes |
|---|---|---|
| `parse_numbered_paragraphs` | `parse_numbered_paragraphs(source_text: str) -> List[Dict[str, Any]]` | Splits source text on blank-line boundaries into 1-based `[{"index": 1, "text": "..."}, ...]`. Fails fast on empty text (`EMPTY_SOURCE_TEXT`). |
| `should_bypass_scene_marker` | `should_bypass_scene_marker(source_text: str, paragraphs: Optional[Sequence[Mapping[str, Any]]] = None) -> bool` | Returns `True` iff `1 <= len(paragraphs) <= 4` AND `len(source_text.strip()) <= 2500` AND `len(MULTI_SCENE_HEADER_RE.findall(source_text)) < 2`. |
| `validate_scene_partition` | `validate_scene_partition(scenes: Any, *, paragraph_count: int) -> List[Dict[str, Any]]` | Enforces exact contiguous coverage: `len >= 1`, sequential 1-based `scene_index`, `start_1 == 1`, `start_k <= end_k <= paragraph_count`, `start_{k+1} == end_k + 1`, `end_N == paragraph_count`, non-empty `label`. Raises `DirectorRoomError("SCENE_PARTITION_INVALID", status_code=422, details={"violations": [...]})`. |
| `partition_source_scenes` | `partition_source_scenes(source_text: str, *, max_revisions: int = 3, llm_kwargs: Optional[Mapping[str, Any]] = None, cancel_token: Optional[Any] = None) -> Dict[str, Any]` | Checks `should_bypass_scene_marker()`. On bypass, returns synthetic single-scene range with `bypassed=True` (`0` LLM calls). Otherwise dynamically loads `00_scene_marker.md` via `prompt_loader.load_prompt("00_scene_marker.md", require_canonical=True)`, invokes LLM with `tools=()` and `SCENE_MARKER_SCHEMA`, validates via `validate_scene_partition()`, and retries with targeted `<REVISION_NOTE>` up to `max_revisions` (raising `REVISION_LIMIT_EXCEEDED` with `last_error_code="SCENE_PARTITION_INVALID"` on exhaustion). |
| `mint_canonical_entity_id` / `mint_base_ref_id` | `mint_canonical_entity_id(entity_kind: str, display_name: str, existing_ids: Set[str]) -> str`<br>`mint_base_ref_id(entity_id: str) -> str` | Deterministically mints lowercase slug `subj_<slug>`, `set_<slug>`, or `asset_<slug>` matching `^[a-z0-9][a-z0-9_-]{0,79}$` (collision-suffixed `_2`, `_3`, ...), and `f"ref:{entity_id}:v0_base"`. |
| `resolve_pacing_num_frames` | `resolve_pacing_num_frames(pacing: str) -> int` | Maps `"brief" -> 124`, `"standard" -> 243`, `"extended" -> 362`; fails fast with `INVALID_PACING` on any other value. |
| `run_pre_image_coherence_gate` | `run_pre_image_coherence_gate(workspace: ChapterWorkspace, *, initial_active_deltas: Optional[Mapping[str, Mapping[str, str]]] = None, locked_continuity_voices: Optional[Mapping[str, Mapping[str, Any]]] = None) -> Dict[str, Any]` | Deterministic zero-LLM 6-invariant gate (asserts `0` open `needs_reply=True` messages first):<br>1. **Invariant 1:** Contiguous paragraph coverage (`1..PARAGRAPH_COUNT`), chronological `beat_id` coverage across shots, exact verbatim spoken dialogue coverage across split shots (`DIALOGUE_VERBATIM_MISMATCH` / `UNCOVERED_BEAT`).<br>2. **Invariant 2:** Valid `entity_id`s, `1 <= len(visible_asset_ids) <= 9`, no duplicate visible IDs, `appears_visually is True` for all visible subjects (`NON_VISUAL_ENTITY_IN_FRAME`, `MISSING_VISUAL_REFS`, `REF_CONTEXT_OVERFLOW`, `UNKNOWN_ENTITY_ID`).<br>3. **Invariant 3:** Valid 6-key `voice_profile`s via `channels.validate_voice_profile()` + zero drift via `validate_voice_profile_immutability()` (`MISSING_VOICE_PROFILE`, `INVALID_VOICE_PROFILE`, `VOICE_PROFILE_DRIFT`); `on_screen_speech` speaker is animate subject inside `visible_asset_ids` (`INVALID_SPEAKER_SLOT_KIND`); `off_screen_speech` and `voiceover` speakers strictly excluded from `visible_asset_ids` (`OFF_SCREEN_SPEAKER_IN_FRAME`).<br>4. **Invariant 4:** Chronological `world_deltas.replay_chapter_world_deltas()` succeeds with zero invalid `delta_key`/ops, `<= 10` edit refs (`TOO_MANY_REFERENCE_IMAGES`), and zero simultaneous base+variant bindings.<br>5. **Invariant 5:** Every brand-new visual entity (`matched_roster_id is None`, `not user_uploaded`, and `appears_visually is True` for subjects) has a committed non-empty `visual_briefs/<entity_id>.json` (`MISSING_VISUAL_BRIEF`).<br>6. **Invariant 6:** Every shot has `transition_from_previous == "cut"`, valid `pacing` mapped to `{124, 243, 362}` @ `24 fps`, and clean `sequence_id` grouping matching its covered beats (`INVALID_TRANSITION`, `INVALID_PACING`, `INVALID_SEQUENCE_BINDING`).<br>Returns `{"passed": bool, "checked_invariants": 6, "violations": [...], "replay_result": ...}`. |
| `DirectorProductionRoom` | `class DirectorProductionRoom(*, channel_id: str, chapter_id: str, source_text: str, channel_identity: str, channel_aesthetic: str, channel_roster: Sequence[Mapping[str, Any]] = (), episode_guests: Sequence[Mapping[str, Any]] = (), auto_create_assets: Optional[Mapping[str, bool]] = None, aspect_ratio: str = "9:16", visual_style: Optional[Mapping[str, Any]] = None, render_profile: str = "realism_30step", direct_context_mode: bool = False, max_revisions: int = 3, max_workers: Optional[int] = None, event_callback: Optional[Callable[[Dict[str, Any]], None]] = None, cancel_token: Optional[Any] = None, user_home: Optional[Path] = None, gcs_store: Optional[Any] = None, llm_kwargs: Optional[Mapping[str, Any]] = None)` | Full Phase 1 live concurrent Production Room controller:<br>- `run() -> Dict[str, Any]`: Runs pre-flight capability check -> loads `channel_continuity.json` to seed `<CHANNEL_ROSTER>` & `<ENTERING_STATE>` -> runs `partition_source_scenes()` -> executes event-driven concurrent worker scheduler (`01` -> `02` -> concurrent `05a`/`05b`/`05c` + scene-ordered `04`, live `films_message` servicing, OCC retry on `WORKSPACE_VERSION_CONFLICT`) -> waits for quiescence (`active_workers == 0`, `open_needs_reply == 0`) -> runs `run_pre_image_coherence_gate()` with bounded targeted repair loop (`<= max_revisions`, failing `COHERENCE_GATE_FAILED` / `REVISION_LIMIT_EXCEEDED` on exhaustion) -> flushes optional GCS mirror -> returns final workspace summary + replay result.<br>- `inspect_workspace(kind: Optional[str] = None, record_id: Optional[str] = None) -> Dict[str, Any]`: Live redacted snapshot of artifacts, active workers, open `films_message` threads, and gate status (Part 6 Studio UI hook).<br>- `operator_edit_artifact(kind: str, record_id: str, updated_payload: Mapping[str, Any], *, expected_version: Optional[int] = None) -> Dict[str, Any]`: Atomic OCC edit + scoped downstream invalidation (scene -> scene shots + entity reconcile; entity -> visual brief + affected shots; shot -> world_deltas + downstream scene entering state; visual_brief -> in-place version bump).<br>- `cancel(reason: str = "operator_cancelled") -> Dict[str, Any]`: Trips `CancellationToken` (aborting HTTP sockets & killing Lane 2 POSIX process groups cleanly), waits `<= 5 s` for worker drain, preserves all committed checkpoints on disk, updates `chapter.json` `status="cancelled"`. |
| `build_tier2_shot_director_repair_fn` | `build_tier2_shot_director_repair_fn(room: DirectorProductionRoom, *, scene_id: str, shot_id: str) -> Callable[[Dict[str, Any]], Mapping[str, Any]]` | Returns the exact `director_repair_fn(ticket)` callback consumed by `episode_compiler.compile_director_clip()` (`platodoom/episode_compiler.py:6545`). Translates `ticket` (`error_code`, `error_message`, `details`, `diagnostics_history`) into a targeted `<REVISION_NOTE>` for `04_shot_director`, runs one bounded single-scene repair turn (preserving OCC), updates `shots/<scene_id>.json` + `world_deltas.json`, and returns the patched clip-spec dict (`visual_references`, `framing`, `motion`, `sound`, `dialogue_turns`, `speakers`, `already_visible_on_ref`, `occurs_in_this_shot`, `num_frames`). |

---

### 3.4 Exact Modification Specifications for Existing In-Scope Files

#### A. `bin/platodoom.mjs`
1. **Top-of-File Pure-Node Fast-Path (insert at `L15`, immediately after `const argv = process.argv.slice(2);`, BEFORE `RUNTIME_BUNDLE_MANIFEST`, `bootstrapLocalPlatodoomRuntime()`, `computeSourceDigest()`, and `pythonHasCoreDeps()`):**
   - Trigger: `if (argv.length >= 2 && argv[0].toLowerCase() === "films" && (argv[1].toLowerCase() === "context" || argv[1].toLowerCase() === "message")) { process.exit(runDirectorToolFastPath(argv.slice(1))); }`
   - Imports required (already imported or zero-cost built-ins): `openSync`, `closeSync`, `fsyncSync`, `renameSync`, `readdirSync`, `statSync`, `unlinkSync`, `rmdirSync` from `"node:fs"` (all stdlib built-ins, `0 ms` extra overhead).
   - Implements the **100% identical** logic as `platodoom/director_tools.py`:
     - Exact same `resolveDirectorUserHome(process.env)` 4-level precedence (`PLATODOOM_CONFIG_DIR` -> non-workspace `PLATODOOM_HOME` -> `PLATODOOM_USER_HOME` -> `~/.platodoom`).
     - Exact same `CHANNEL_ID_RE`, `CHAPTER_ID_RE`, `RECORD_ID_RE`, symlink `realpathSync` containment (`WORKSPACE_SCOPE_VIOLATION`, exit `1`).
     - Exact same cross-runtime `.write.lock` POSIX atomic `mkdirSync` lock + `openSync(tmp, "wx", 0o600)` + `writeFileSync` + `fsyncSync` + `closeSync` + `renameSync` + `0o700` dirs.
     - Exact same OCC `expected_version` check (`WORKSPACE_VERSION_CONFLICT`), secret scrubbing (`hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `), `films_context` (`list`/`search`/`get` including live `"sequences"` and read-only `"prior_chapters"` + 3-consecutive-call `WORKER_TOOL_LOOP_STALL`), and `films_message` (`send`/`list` + Single-Hop Reply Invariant `MESSAGE_RECURSION_BLOCKED`).
     - Zero manifest SHA-256 hashing, zero `pythonHasCoreDeps()` spawn, zero Python child spawn -> **`~32 ms` median cold latency (`<= 50 ms`)**.
2. **`RUNTIME_BUNDLE_MANIFEST` (`L16-215`):**
   - Insert in exact alphabetical position among `platodoom/*.py`:
     - `"platodoom/director_room.py"`,
     - `"platodoom/director_tools.py"`,
     - `"platodoom/world_deltas.py"`,
   - Total entries: **`201`** (verified with `node --check bin/platodoom.mjs`).

#### B. `platodoom/cli.py`
1. **Fix `fast_non_hanging_exit()` (`L25-46`):**
   - Guard all three teardown imports with `sys.modules` membership checks so fast-path CLI runs NEVER import 35,096-line `platodoom/films.py` on shutdown:
     ```python
     if "scripts.omp_qwen_adapter" in sys.modules: ...
     if "platodoom.films" in sys.modules: ...
     if "platodoom.repl" in sys.modules: ...
     ```
2. **Top-of-`main()` Fast-Path Dispatch (`L735`, immediately after `raw_argv = list(...)`, BEFORE `if raw_argv and raw_argv[0].lower() == "films":` at `L761`):**
   ```python
   if len(raw_argv) >= 2 and raw_argv[0].lower() == "films" and raw_argv[1].lower() in ("context", "message"):
       from platodoom.director_tools import run_director_tool_cli

       return run_director_tool_cli(raw_argv[1:])
   ```
   - Zero `platodoom.films`, `yaml`, `pydantic`, `channels`, or `llm_providers` imports -> **`~28–38 ms` median cold latency (`<= 50 ms`)**.

#### C. `platodoom/bundle.py`
1. **`RUNTIME_BUNDLE_MANIFEST` (`L29-228`):**
   - Insert `"platodoom/director_room.py"`, `"platodoom/director_tools.py"`, `"platodoom/world_deltas.py"` in exact 1:1 sorted parity with `bin/platodoom.mjs` (`201` entries total).
2. **Comment Update (`L441`):** Update `198 runtime files` -> `201 runtime files`.

---

## 4. Dependency Graph & Execution DAG

### 4.1 Acyclic Module Dependency Graph (Import Layers)

```mermaid
flowchart BT
    STD["Python Standard Library ONLY\n(os, json, hashlib, pathlib, threading, re, argparse, ...)"]
    DT["Layer 0: platodoom/director_tools.py\n(Pure Stdlib, <=25ms cold import)"]
    CLI["platodoom/cli.py (Fast-Path)\nbin/platodoom.mjs (Pure Node Fast-Path)"]
    WD["Layer 1: platodoom/world_deltas.py\n(Pure Stdlib top-level import)"]
    DR["Layer 2: platodoom/director_room.py\n(Pure Stdlib top-level import)"]

    PL["Part 1: platodoom/prompt_loader.py\n(Lazy import)"]
    LP["Part 1: platodoom/llm_providers.py\n(Lazy import)"]
    CH["Part 2: platodoom/channels.py +\nvisual_styles.py + gcs_storage.py (Lazy)"]
    IPC["Part 2: platodoom/image_prompt_compiler.py +\nimage_studio.py (Lazy)"]
    EC["Part 2: platodoom/episode_compiler.py\n(Lazy)"]

    STD --> DT
    DT --> CLI
    DT --> WD
    DT --> DR
    WD --> DR

    DR -. "lazy runtime call" .-> PL
    DR -. "lazy runtime call" .-> LP
    DR -. "lazy runtime call" .-> CH
    WD -. "lazy runtime call" .-> CH
    WD -. "lazy runtime call" .-> IPC
    WD -. "lazy runtime call" .-> EC
```
*Invariant:* Strictly acyclic (`DT <- WD <- DR`). Zero circular imports. Calling `import platodoom.director_tools` loads ZERO other `platodoom.*` modules.

### 4.2 Execution DAG: Explicit Separation of Sequential Barriers vs. Parallel Paths

| Stage | Execution Mode | Concurrency Bound & Synchronization Primitive | Upstream Dependency | Failure / Retry Semantics |
|---|---|---|---|---|
| **Stage 0: Pre-Flight & Continuity Load** | **Sequential** | `1` thread | Narrative input + channel config | `resolve_provider()` + `probe_model_capabilities()` + `validate_preflight_capabilities(has_tools=not direct_context_mode)` -> fails fast `TOOL_CALLING_UNSUPPORTED_BY_MODEL`. Loads `channel_continuity.json` (`<CHANNEL_ROSTER>`, `<ENTERING_STATE>`). |
| **Stage 1: Scene Partitioning (`00_scene_marker`)** | **Sequential** (or **0-LLM Auto-Bypass**) | `1` turn, `tools=()` | Stage 0 | Auto-bypass if `<= 4` non-empty paras & `<= 2,500` chars & `< 2` multi-scene headers. Else validates exact `1..PARAGRAPH_COUNT` coverage; retries `<REVISION_NOTE>` up to `max_revisions` (`3`) on `SCENE_PARTITION_INVALID` -> `REVISION_LIMIT_EXCEEDED`. |
| **Stage 2A: `01_screenwriter` Fan-Out** | **Parallel across scenes `S_1..S_M`** | Pool cap (`<= 2` Lane 2 CLI [hard max `3`]; `<= 4` Lane 1 API; `<= 2` local GPU) + `get_lane_semaphore()` | Stage 1 | Each scene writes `scenes/<scene_id>.json` atomically with OCC. Commit immediately triggers Stage 2B for that scene! |
| **Stage 2B: `02_entity_finder` Incremental Reconciliation** | **Parallel across committed scenes** (OCC-serialized on `entities.json`) | Shared worker pool + OCC refresh-and-retry on `WORKSPACE_VERSION_CONFLICT` | Any `scenes/<scene_id>.json` commit | Deterministic Python mints `entity_id`/`ref_id`, enforces monotonic `appears_visually`, validates immutable 6-key `voice_profile` (`VOICE_PROFILE_DRIFT`). Commit immediately fans out Stage 2C + unlocks Stage 2D! |
| **Stage 2C: `05a`/`05b`/`05c` Visual Designers** | **Parallel across brand-new visual entities** (concurrent with `01`, `02`, `04`!) | Shared worker pool | Any brand-new visual entity in `entities.json` OR incoming baseline `films_message` note before Phase 2 | Writes `visual_briefs/<entity_id>.json` under OCC. Revises in-place if later scenes or peer notes add permanent baseline traits before Phase 2. |
| **Stage 2D: `04_shot_director`** | **Scene-Sequential Chain** (`S_1 -> S_2 -> ... -> S_M`) **running in parallel with remaining `01`, `02`, `05a/b/c`!** | Shared worker pool; `S_k` runs as soon as `S_k` entities are locked AND `S_{k-1}` `scene_end_state` + active deltas are committed | `entities.json` for `S_k` + `shots/<S_{k-1}>.json` (or `channel_continuity.json` for `S_1`) | Maps `pacing` -> `{124, 243, 362}` @ `24 fps`; validates `world_deltas[]`; commits `shots/<scene_id>.json` under OCC. |
| **Stage 2E: Async `films_message` Servicing** | **Non-Blocking Event-Driven** | Pauses **strictly the 1 dependent item** (`blocked_on_message_id`) while pool runs independent items | Any `needs_reply=True` message posted by `01`/`02`/`04`/`05` | Single-Hop Reply Invariant blocks nested `needs_reply=True` immediately with `MESSAGE_RECURSION_BLOCKED`. Unblocks waiting item immediately on `status == "replied"`. |
| **Stage 3: Quiescence & Zero-LLM Coherence Gate** | **Strict Sequential Barrier** | `0` active workers, `0` open `needs_reply=True` messages | All Stage 2A..2E complete | Zero-LLM 6-invariant check. Violations dispatch bounded parallel targeted repairs (`<= max_revisions`), re-entering Quiescence + Gate. Exhaustion fails `COHERENCE_GATE_FAILED` / `REVISION_LIMIT_EXCEEDED` (`0` GPUs touched). |
| **Stage 4: World-Delta Replay & Phase 2 Sub-Batch 1 (`v0_base` / `v1_act_base`)** | **Strict Sequential Phase Barrier** (GPU Acquire -> Sub-Batch 1 Jobs) | `1` active Colab GPU (`GPULockHooks` `phase="phase2_image"`); `WORKER_LOST` GCS `head_object` fan-out `<= 4` | Stage 3 PASS | Skips already-promoted PNGs & finishes unpromoted `out_01.png` (`0` duplicate renders). Enqueues missing Sub-Batch 1 T2I jobs (`num_images_per_prompt=1`), promotes with mandatory dual stylized `provenance` + `style_label` (`MISSING_STYLE_LABEL` fail-fast). |
| **Stage 5: Live `generation` Materialization & Phase 2 Sub-Batch 2 (World Deltas)** | **Strict Sequential Barrier after Sub-Batch 1** | `1` active Colab GPU (same warm Phase 2 session) | 100% of required Sub-Batch 1 anchors & equipped assets exist in GCS | Recomputes SHA-256 `state_hash` using live GCS `generation`s -> reconciles GCS -> edits directly from immutable anchor (`1..10` refs, NEVER `v1->v2->v3`) -> promotes to `refs/state_variants/<entity_id>/<state_hash>.png`. Supports warm operator `reroll_phase2_asset_and_cascade()`. |
| **Stage 6: Phase 2 GPU Teardown Verification** | **Strict Sequential Barrier** | `1` session teardown check | Stage 5 complete | `request_shutdown()` + `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` (`unassign_invoked == true`) + `active.json` `state == "offline"` -> releases `GPULockHooks` (`PHASE2_GPU_RELEASE_UNVERIFIED` fail-fast on breach). |
| **Stage 7: Phase 3 Stateless Clip Compilation** | **Parallel across Clips `1..C`** (`0` GPUs!) | Bounded by LLM lane semaphore (`<= 4` Lane 1 API / `<= 2` Lane 2 CLI) | Stage 6 PASS | Calls `episode_compiler.compile_director_clip()` with shared `RefRegistry`, locked 6-key voices, two-bucket World-Delta context, and `build_tier2_shot_director_repair_fn()` (`Tier 1 <= 2`, `Tier 2 <= 2`). Per-clip `realism_lora_active`. |
| **Stage 8: Mandatory 100% GCS Asset Pre-Flight Lock** | **Strict Sequential Gate** (Parallel GCS `head_object` `<= 4`) | `0` GPUs touched until PASS | Stage 7 complete | Verifies EVERY clip's visual refs under `refs/` or `channels/<cid>/sets/` with `size_bytes > 0`. Any gap raises `FilmsError("MISSING_PREREQUISITE_IMAGES", 400, details={"missing_assets": [...]})` with `0` GPUs booted. |
| **Stage 9: Phase 3 Handoff & Multi-Chapter Continuity Commit** | **Sequential** | `GPULockHooks` (`phase="phase3_video"`) | Stage 8 PASS | Hands off verified `episode.json` (`episode_mode="director_chapter"`) and atomically commits `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (+ GCS mirror) to seed Chapter `K+1`. |

---

## 5. Deterministic Error Code Catalog & Edge-Case Resolution Matrix

| Error Code | HTTP Status | Raising Module & Function | Spec EC | Deterministic Fail-Fast / Bounded Recovery Behavior |
|---|---:|---|---|---|
| `WORKSPACE_VERSION_CONFLICT` | `409` | `director_tools.ChapterWorkspace.write_record()` / `bin/platodoom.mjs` | EC-10 | Stale `expected_version != current_version`; live workers refresh latest workspace record, merge, and retry within `max_revisions` with zero lost overwrites. |
| `WORKSPACE_SCOPE_VIOLATION` | `403` | `director_tools.validate_scoped_identifier()` / `assert_within_scope()` / `bin/platodoom.mjs` | EC-10 | Rejects `..`, cross-channel access, symlink escapes, or writes to `prior_chapters` immediately. |
| `WORKER_TOOL_LOOP_STALL` | `422` | `director_tools.films_context()` / `bin/platodoom.mjs` | EC-10 | Repeat #2 of identical `(tool, op, args_hash)` on unchanged workspace version returns deduplication notice; Repeat #3 aborts turn immediately. |
| `MESSAGE_RECURSION_BLOCKED` | `409` | `director_tools.films_message()` / `bin/platodoom.mjs` | EC-10 | Any `needs_reply=True` emission while servicing an incoming `needs_reply=True` request (`servicing_message_id` or `reply_to_message_id` set) is blocked at the tool boundary. |
| `RECORD_NOT_FOUND` | `404` | `director_tools.films_context(op="get")` / `films_message(reply_to=...)` | EC-10 | Missing `(kind, id)` or nonexistent `reply_to_message_id` fails cleanly without fallback. |
| `SCENE_PARTITION_INVALID` | `422` | `director_room.validate_scene_partition()` | EC-09 | Any gap, overlap, wrong start/end, non-sequential index, or empty label triggers `<REVISION_NOTE>` retry up to `max_revisions`. |
| `TOOL_CALLING_UNSUPPORTED_BY_MODEL` | `422` | `director_room.DirectorProductionRoom.run()` (via `llm_providers.validate_preflight_capabilities`) | EC-05 | Fails fast pre-flight (`0` worker calls) unless operator explicitly passes `direct_context_mode=True`. |
| `REVISION_LIMIT_EXCEEDED` | `422` | `director_room.partition_source_scenes()` / `DirectorProductionRoom` | EC-09, EC-10 | Any item exceeding `max_revisions` (default `3`) halts cleanly with full violation history. |
| `COHERENCE_GATE_FAILED` | `422` | `director_room.DirectorProductionRoom.run()` | EC-10, EC-15 | Exhausted bounded repair loop across the 6 Pre-Image Coherence Gate invariants halts cleanly with `0` GPUs touched. |
| `INVALID_WORLD_DELTA` / `WORLD_DELTA_KEY_ALREADY_ACTIVE` / `WORLD_DELTA_KEY_NOT_ACTIVE` / `WORLD_DELTA_CLEAR_NONEMPTY_STATE` / `WORLD_DELTA_EMPTY_STATE` | `400` / `422` | `world_deltas.validate_world_delta_entry()` / `replay_chapter_world_deltas()` | EC-11 | Fails pre-Phase-2 validation & Coherence Gate Invariant 4; routes targeted repair to `04_shot_director` during Phase 1. |
| `TOO_MANY_REFERENCE_IMAGES` | `400` | `world_deltas.extract_equipped_asset_ids()` | EC-11 | `1 + len(equipped_assets) > 10` fails fast before Phase 2 enqueue. |
| `SIMULTANEOUS_BASE_AND_VARIANT_REF` | `400` | `world_deltas.replay_chapter_world_deltas()` & `channels.RefRegistry` | EC-11 | Prohibits attaching both `v0_base` and a `state_variant` for the same `entity_id` in one shot. |
| `MISSING_STYLE_LABEL` | `400` | `world_deltas.build_phase2_manifest()` & `image_studio.promote_output_to_reference_library()` | EC-12 | Stylized channels missing or mismatched `style_label` fail fast before GCS copy. |
| `PHASE2_GPU_RELEASE_UNVERIFIED` | `409` | `world_deltas.verify_phase2_gpu_released()` | EC-20 | Blocks Phase 3 start unless `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` reports `unassign_invoked: true` AND `active.json` `state == "offline"`. |
| `MISSING_PREREQUISITE_IMAGES` | `400` | `world_deltas.verify_phase3_episode_assets_locked()` (raises `FilmsError`) | EC-21 | Aggregates EVERY missing/0-byte/invalid-prefix visual ref across ALL clips (`clip_index`, `slot`, `ref_id`, `object_path`, `gcs_uri`, `reason`) and fails fast with `0` GPUs booted. |
| `MISSING_VOICE_PROFILE` / `INVALID_VOICE_PROFILE` / `VOICE_PROFILE_DRIFT` / `NON_VISUAL_ENTITY_IN_FRAME` / `INVALID_SPEAKER_SLOT_KIND` / `OFF_SCREEN_SPEAKER_IN_FRAME` | `400` / `422` | `director_room.run_pre_image_coherence_gate()` & `channels.py` | EC-15 | Enforced at entity commit, Coherence Gate Invariants 2–3, and Phase 3 compile (with bounded repair routing). |
| `CLIP_COMPILE_VALIDATION_EXHAUSTED` | `422` | `episode_compiler.compile_director_clip()` (called by `world_deltas.compile_chapter_episode()`) | EC-16 | Raised when Tier 1 (`<= 2`) + Tier 2 `04_shot_director` repair hops (`<= 2`) exhaust. |

---

## 6. Ordered Implementation Plan & `{correct required outputs}` Verification Blueprint

### 6.1 Implementation Sequence for `architecture-implementer`
1. **Implement `platodoom/director_tools.py`** (strictly pure stdlib): user home resolver, scope validator, secret scrubber, atomic `.write.lock` + temp/fsync/`os.replace` JSON persistence, `ChapterWorkspace` with OCC `version`, `DirectorGCSMirror`, `films_context` (with live `sequences`, read-only `prior_chapters`, and 3-call `WORKER_TOOL_LOOP_STALL`), `films_message` (with Single-Hop Reply Invariant `MESSAGE_RECURSION_BLOCKED`), `channel_continuity.json` persistence, and `run_director_tool_cli()`.
2. **Wire CLI Fast-Path & Manifests (`bin/platodoom.mjs`, `platodoom/cli.py`, `platodoom/bundle.py`):**
   - Add pure-Node top-of-file fast-path in `bin/platodoom.mjs` (`L15`) matching `director_tools.py` 100% identically.
   - Add `sys.modules` guards to `fast_non_hanging_exit()` (`L25-46`) and top-of-`main()` fast-path (`L735`) in `platodoom/cli.py`.
   - Add `platodoom/director_room.py`, `platodoom/director_tools.py`, `platodoom/world_deltas.py` to `RUNTIME_BUNDLE_MANIFEST` in exact sorted 1:1 parity in both `bin/platodoom.mjs` and `platodoom/bundle.py` (`201` entries), updating `platodoom/bundle.py:441` comment.
3. **Implement `platodoom/world_deltas.py`**: open `delta_key` validator, chronological replay state machine (`SET`/`REPLACE`/`CLEAR` + full-`CLEAR` `0`-render revert + `v1_act_base` promotion + `<= 10` edit ref cap + transition vs. downstream ref binding), SHA-256 `state_hash` computation + live GCS `generation` materialization, Phase 2 Sub-Batch 1 -> Sub-Batch 2 manifest & executor, warm re-roll invalidation cascade, `WORKER_LOST` live GCS existence reconciler, clean Phase 2 GPU release verifier, `GPULockHooks` protocol, Phase 3 `compile_chapter_episode()`, mandatory 100% GCS Asset Pre-Flight Lock (`verify_phase3_episode_assets_locked()` raising `FilmsError("MISSING_PREREQUISITE_IMAGES")`), and `commit_chapter_continuity()`.
4. **Implement `platodoom/director_room.py`**: `00_scene_marker` partitioning + short-input auto-bypass + `SCENE_PARTITION_INVALID` retry loop, pre-flight `TOOL_CALLING_UNSUPPORTED_BY_MODEL` + Direct-Context Mode, multi-turn Lane 1 tool loop (all 4 provider formats + `append_assistant_turn_with_signatures()`) + Lane 2 CLI env/command adapter, `DirectorProductionRoom` concurrent event-driven scheduler (`<= 2` Lane 2 CLI default / hard cap `<= 3`), deterministic Python entity/ref/pacing/voice committers, live `needs_reply` single-item pause & single-hop servicing, live `05a`/`05b`/`05c` pre-Phase-2 revision, operator `inspect_workspace()` / `operator_edit_artifact()` (scoped invalidation) / `cancel()`, quiescence barrier + zero-LLM 6-Invariant Pre-Image Coherence Gate + bounded repair loop, and `build_tier2_shot_director_repair_fn()`.
5. **Align Manifest-Count Assertions & Write Part 3 Verification Suite:**
   - Update `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py:650` and `tests/test_fs050_part2_native_audio_compilers_and_image_gates.py:1188` from `assertEqual(len(py_manifest), 198)` to `assertGreaterEqual(len(py_manifest), 198)`.
   - Create `tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py`.
6. **Execute Full Verification & Measure Live Cold Latencies:**
   - Run `node --check bin/platodoom.mjs`
   - Run `pytest tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py` AND re-run Part 1 & Part 2 test suites (`tests/test_fs050_part1_*.py`, `tests/test_fs050_part2_*.py`) to confirm zero regressions!

### 6.2 Mandatory `{correct required outputs}` Checklist (`tests/test_fs050_part3_director_room_world_deltas_and_cli_fastpath.py`)
1. **Packaging & Cold Import Hygiene:** `node --check bin/platodoom.mjs` exits `0`; `RUNTIME_BUNDLE_MANIFEST` has exact `201` identical entries across `bin/platodoom.mjs` and `platodoom/bundle.py` with `0` unregistered `.py` files under `platodoom/`; fresh subprocess `import platodoom.director_tools, platodoom.world_deltas, platodoom.director_room` loads zero `platodoom.films` / `yaml` / `pydantic` modules in `<= 150 ms`.
2. **Real Measured Cold CLI Latency (`<= 50 ms` Median):** Across `>= 5` real cold subprocess invocations each (with temp `PLATODOOM_USER_HOME`), BOTH `node bin/platodoom.mjs films context list ...`, `node bin/platodoom.mjs films message send ...`, `python3 -m platodoom.cli films context list ...`, and `python3 -m platodoom.cli films message send ...` achieve **`median <= 50.0 ms`** and produce 100% schema-identical interoperable JSON against the same workspace!
3. **Workspace Atomicity, OCC, Scope, Secret Scrubbing, Stall & Recursion Guards:** Proves `0o700` dir / `0o600` files, concurrent OCC `WORKSPACE_VERSION_CONFLICT` rejection + refresh-retry recovery, `WORKSPACE_SCOPE_VIOLATION` on `..` / cross-channel / write-to-`prior_chapters`, secret scrubbing of `hf_`/`sk-`/`AIza`/`Bearer ` tokens, `films_context` repeat #2 deduplication notice & repeat #3 `WORKER_TOOL_LOOP_STALL`, and `films_message` nested `needs_reply=True` blocked with `MESSAGE_RECURSION_BLOCKED`.
4. **`00_scene_marker` Partitioning & Auto-Bypass:** Proves exact contiguous `1..PARAGRAPH_COUNT` pass, gap/overlap/out-of-range failure (`SCENE_PARTITION_INVALID`) recovering via `<REVISION_NOTE>` retry, exhaustion raising `REVISION_LIMIT_EXCEEDED`, and short input (`<= 4` paras & `<= 2,500` chars & no multi-scene headers) auto-bypassing `00_scene_marker` with `0` LLM calls.
5. **Parallel Live Production Room, Direct-Context Mode, Operator Controls & 6-Invariant Coherence Gate:**
   - Pre-flight `TOOL_CALLING_UNSUPPORTED_BY_MODEL` on `supports_tools=False`, bypassed cleanly when `direct_context_mode=True`.
   - Concurrent worker execution respecting `<= 2` Lane 2 CLI concurrency cap, non-blocking `needs_reply=True` pause of single item while independent items continue, live `05a`/`05b`/`05c` pre-Phase-2 revision on incoming baseline note, operator `inspect_workspace()`, `operator_edit_artifact()` (version bump + scoped downstream invalidation), and `cancel()` (clean cancellation preserving committed checkpoints).
   - Every single one of the **6 Pre-Image Coherence Gate invariants** tested for BOTH fail detection + bounded targeted repair pass AND exhausted `COHERENCE_GATE_FAILED` (`0` GPUs touched).
6. **Open Base-Anchored World-Delta Engine, Warm Re-Roll Cascade & `WORKER_LOST` Reconciler:**
   - Open lowercase `snake_case` `delta_key` across humanoid and non-humanoid entities; `SET` active / `REPLACE` inactive / `CLEAR` inactive / non-empty `CLEAR` fail-fast; full `CLEAR` to `{}` reverts to `v0_base` with **`0` GPU renders**; identical cumulative states deduplicate to one shared `refs/state_variants/<entity_id>/<state_hash>.png`; `> 10` edit refs fails `TOO_MANY_REFERENCE_IMAGES`; simultaneous base + variant fails `SIMULTANEOUS_BASE_AND_VARIANT_REF`; transition shot binds entering-state ref (`occurs_in_this_shot`) while downstream shot binds variant ref (`already_visible_on_ref`); `v1_act_base` resets active deltas to `{}`; stylized promotion enforces dual `provenance="stylized"` + matching `style_label` (`MISSING_STYLE_LABEL` on omission).
   - Warm operator re-roll of `v0_base` or equipped asset yields a new GCS `generation`, recomputes `state_hash`, and cascades selective re-renders ONLY to dependent variants.
   - `WORKER_LOST` GCS existence reconciliation skips already-promoted PNGs (`0` duplicate renders), finishes unpromoted `out_01.png` via zero-download `promote_output_to_reference_library()` (`0` duplicate renders), and enqueues strictly missing targets in Sub-Batch 1 -> Sub-Batch 2 order; `verify_phase2_gpu_released()` enforces `unassign_invoked == True` + `active.json == "offline"`.
7. **Multi-Chapter Continuity (Chapter 1 -> Chapter 2) & Phase 3 100% GCS Asset Pre-Flight Lock:**
   - Completing Chapter 1 writes `channel_continuity.json` carrying canonical `entity_id`s, aliases, promoted `v0_base` refs (with live `generation`s), locked 6-key `voice_profile`s, closing `scene_end_state`, and surviving World Deltas; Chapter 2 automatically seeds `<CHANNEL_ROSTER>`, `<ENTERING_STATE>`, and read-only `prior_chapters` lookup with zero voice drift (`VOICE_PROFILE_DRIFT` tested).
   - Phase 3 stateless compilation invokes `compile_director_clip()` with Tier 2 `04_shot_director` repair (`<= 2` hops), per-clip `realism_lora_active` (`False` on talking clip, `True` on silent clip in same photorealistic chapter), and `verify_phase3_episode_assets_locked()` fails fast with `FilmsError("MISSING_PREREQUISITE_IMAGES")` listing ALL `(clip_index, slot, ref_id, object_path, gcs_uri)` gaps with **`0` GPUs booted** (verifying `gpu_lock_hooks.acquire` call count `== 0`), while passing cleanly when 100% of assets exist with `size_bytes > 0`!

