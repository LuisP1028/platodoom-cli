# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261222T224552-291-vwtw`)

## FS-025 Governance, Multimodal Vision Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Build real end-to-end multimodal Vision across all 8 vision-capable catalog models; never fake Vision with text fallbacks, silent image drops, or late Cell 4 crashes.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-025 changes strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/repl.py`, `terminal_ui.py`, `cli.py`, `session.py`, `catalog.py`, `leases.py`, `config.py`, `bundle.py`, new vision helper module(s) under `platodoom/`, `bin/platodoom.mjs`, `scripts/omp_qwen_adapter.py`, `scripts/provision_colab_serving.py`, `curation/api_client.py`, `curation/colab_server.py`, `notebooks/serve_sandcastle_vllm.ipynb`, and tests). Every new or modified runtime file MUST remain synced in lockstep across `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) and `tests/test_fs015_local_control_plane.py`.
- **Mandatory FS-025 Functional & Operational Contracts (Sections 2–7):**
  1. **Vision Lifecycle & Truthful Mode Reporting (§3.1):** Interactive TTY startup on a vision-capable model (without `--vision`/`--no-vision` and not adopting an existing warm GPU as-is) prompts `Vision? [y/N]:` (default `N`); `--vision`/`--no-vision` work deterministically; adopting a warm GPU inherits and displays its truthful verified live Vision state (mismatch surfaced explicitly if `--vision` targets a text-only warm GPU). Add `/vision` (`status`, `on`, `off`, `detail <low|medium|high>`) and stop suppressing `Vision? [y/N]:` when re-selecting the already-active model in `/model`. Propagate session Vision state explicitly into the agent harness (`["text", "image"]` vs `["text"]`) on every turn so banner, `/status`, `/vision`, endpoint, and harness agree `100%`.
  2. **AGY-Style Attachment & Reference UX (§3.2):** Support all three terminal paths — (a) `Ctrl+V`/`Cmd+V` clipboard image capture (`<= 500 ms` on macOS via `osascript` / Pillow without requiring `pngpaste`; plain text paste stays untouched), (b) drag-and-drop unescaping (spaces, quotes, Unicode, `file://` URIs), and (c) `@path/to/image` mentions + `--image`/`-i` CLI flag + `/attach <path> [low|medium|high]` + `/detach [index|all]`. Show compact attachment badges (`[Image #1: name · WxH · tier]`). Ignore non-file `@` tokens (emails, handles, decorators). Support PNG, JPEG, WebP, GIF (Frame 0), BMP, TIFF, and macOS HEIC/HEIF via magic-byte header validation (`< 100 ms` fail-fast on corrupt/empty/spoofed/missing/>50 MiB/unsupported PDF/SVG/video).
  3. **Pre-Send Normalization, Detail Tiers & Structured Transport (§3.3):** Normalize locally (`<= 300 ms` per `2880x1800` Retina image via Pillow or native macOS `sips` fallback — never break when Pillow is absent!) across 3 tiers: `low` (`<= 672 px`, `<= 100 KiB` b64), `medium` default (`<= 1120 px`, `<= 250 KiB` b64), `high` (`<= 1568 px`, `<= 500 KiB` b64). Never upscale; apply EXIF orientation, sRGB, and clean alpha compositing. Transmit strictly as structured `image_url` data URIs (zero raw base64 text fallback). For `>= 2` images in one turn, precede every image block with an explicit ordinal+filename text separator (e.g. `Image 1 (before.png):`) for `llama.cpp` multi-image safety.
  4. **Agent Multimodal Tool Reads & Stale-Turn Pixel Eviction (§3.4):** Agent file-read tool on local images returns structured native normalized image blocks (supporting detail tier upgrades). Enforce active pixel budget (default `<= 4` live pixel images in outbound history, single-turn hard default `<= 6`, total outbound image b64 `<= 2.0 MiB`): evict oldest raw pixel blocks into deterministic text stubs (`[Image previously inspected and evicted from active pixel buffer: ...]`) while keeping `100%` of assistant text observations and on-disk metadata intact. Handle `Esc` interrupt, `/clear` (clear queued attachments + reset pixel window, keep warm GPU), and `/resume` cleanly.
  5. **Seamless Vision-Mode Guardrails (§3.5):** Attaching/pasting/mentioning an image while Vision is OFF on a vision-capable model intercepts in `< 100 ms` (interactive: offer enable Vision ON / cancel / text-only; non-TTY/`-p`/`--json`: fail fast `< 1.0 s` non-zero exit). Text-only models (`qwen-14b`, `qwen-8b`, etc.) fail fast locally in `< 1.0 s` naming vision-capable alternatives.
  6. **All 8 Vision Models Serving, Cache Parity & Pre-Boot Truth (§3.6):** Vision-aware dual-engine selection MUST only pick artifacts with verified multimodal components (`vLLM` vision tower + `preprocessor_config.json`; `llama.cpp` non-null `mmproj*.gguf`). Never select a projector-less GGUF for `qwen4-obliteratus-35b` when Vision is ON (select vision-bearing `vLLM` where supported or fail fast `< 1.0 s` pre-boot). Colab local/Drive cache checks MUST verify `mmproj*.gguf` / `preprocessor_config.json` when Vision is ON and download missing multimodal files over previously text-only caches. Forward per-slot Vision + `mmproj` in multi-model stacks, and verify live multimodal image-probe readiness on Vision-ON boot/reload.
- **Runtime Verification Hygiene:** Verify all V-1..V-11 acceptance criteria with real Retina (`2880x1800`) images normalized via real `sips`/Pillow, real magic-byte/EXIF/GIF/alpha checks, real POSIX PTY tests for REPL guardrails/paste/badges, and a real loopback multimodal OpenAI-compatible `/v1/chat/completions` server (inspecting exact outbound `image_url` parts, `llama.cpp` separators, and 4-image eviction stubs) in isolated temp homes. Never mutate live `~/.platodoom/sessions/`, live `~/.rsi/`, or `/Users/diesel/desktop/mycastle`. Leave zero background processes open.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..024.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_025.md`
- Refined Specification & Codebase Map: `wayfinder/20261222T224552-291-vwtw/refined-specification.md`, `wayfinder/20261222T224552-291-vwtw/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261222T224552-291-vwtw/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — Functional Specification 025 (AGY-Style Multimodal Vision)

**Run ID:** `20261222T224552-291-vwtw`  
**Author:** `architecture-planner` (Unified Stage 2 Planner — sole active planner in the 3-agent FS-025 Sandcastle roster)  
**Target Implementer:** `architecture-implementer` (Sole Stage 3 Implementer — single worktree, zero merge collision risk)  
**Governing Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/wayfinder/20261222T224552-291-vwtw/refined-specification.md) (`functional_specification_025.md` §§1–7 + Governance)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/wayfinder/20261222T224552-291-vwtw/codebase-map.md) (Verified against live repo source + live `omp` v18.22.1 source)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Governance, Architectural Invariants & Strict Boundaries

1. **Zero Band-Aids & Root-Cause Ownership (`RULE[user_global]`):**
   - Real end-to-end multimodal Vision across **all 8 vision-capable catalog models** (`qwen3.8-27b`, `qwen-9b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`).
   - Zero silent image drops, zero base64 text fallbacks, zero false `Vision: ON` displays over text-only endpoints, and zero late Colab Cell 4 crashes on missing `mmproj*.gguf` or `preprocessor_config.json`.
   - Zero shadow catalogs or custom VRAM/KV math: reuse `platodoom.catalog.is_vision_capable_model()`, `VISION_CAPABLE_MODEL_ALIASES`, `select_engine_and_artifact()`, and `verify_vram_compatibility()`. NEVER introduce any symbol in `TestZeroCustomMathAndZeroShadowCatalogAudit.FORBIDDEN_SYMBOLS` ([test_fs015_local_control_plane.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/tests/test_fs015_local_control_plane.py#L90-L117)) such as `_VISION_CAPABLE_ALIASES` or `_TEXT_ONLY_ALIASES`.
2. **Lockstep Runtime Bundle Parity:**
   - Adding `platodoom/vision.py` MUST be reflected in identical sorted order across:
     1. [platodoom/bundle.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/platodoom/bundle.py#L27-L122) (`RUNTIME_BUNDLE_MANIFEST`: `94 -> 95` entries, inserting `"platodoom/vision.py"` between `"platodoom/tools.py"` and `"platodoom/watermark.py"`),
     2. [bin/platodoom.mjs](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/bin/platodoom.mjs#L16-L111) (`RUNTIME_BUNDLE_MANIFEST`: identical 95-entry array + mirrored `"vision"` defaults in `defaultCfg`),
     3. [tests/test_fs015_local_control_plane.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T224552-291-vwtw/tests/test_fs015_local_control_plane.py#L68-L135) (update `len(py_manifest)` assertion `94 -> 95` and include `"platodoom/vision.py"` in `SLICE_A_FILES`).
3. **Strict Out-of-Scope Protection (ZERO edits allowed):**
   - `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..024.mts`, and stock `.sandcastle/*.md`.

---

## 2. First-Principles Physical Modeling & Key Architectural Decisions

Direct inspection of live `omp` v18.22.1 source (`/opt/homebrew/lib/node_modules/@oh-my-pi/pi-coding-agent/src/`) and `platodoom-cli` source surfaced **four critical physical realities** that shape this architecture:

### Decision 1 — Per-Session Local Loopback Multimodal Transport Proxy (`LocalVisionTransportProxy`)
- **Empirical Finding in `omp` v18.22.1:**
  1. `provider-image-budget.ts` (`clampProviderContextImages`) silently deletes evicted `ImageContent` parts from multi-part user messages without inserting FS-025's filename/dimensions/tier/path eviction stub (it only inserts generic `[image omitted: provider image limit]` if the entire message becomes empty).
  2. `provider-image-budget.ts` (`clampProviderContextImageBytes`) is gated on `reachesBudgetedHost(model)`, which evaluates `false` for Colab ngrok URLs and custom/loopback endpoints — so `omp` **never enforces the `2.0 MiB` outbound image base64 cap** on Colab or loopback endpoints.
  3. `openai-completions.ts` serializes multi-image user turns and consecutive tool-result images (`Attached image(s) from tool result:`) back-to-back with **zero ordinal+filename text separators** between `image_url` blocks (`llama.cpp` frame-merging hazard).
  4. `read.ts` hardcodes `1568 px` / `500 KiB` resize (`high` tier), ignoring `/vision detail low` (`672 px` / `100 KiB`) and `/vision detail medium` (`1120 px` / `250 KiB`).
- **Physical Transport Reality:**
  ```
  [Local Mac: PlatoSession] -> [Local Mac: omp RPC] -> [127.0.0.1:<ephemeral> LocalVisionTransportProxy] ===(ngrok / WAN)===> [Colab: colab_server.py:8000] -> [vLLM / llama-server]
  ```
  Enforcing eviction, `2.0 MiB` capping, detail-tier downscaling of agent `read`-tool images, and `llama.cpp` separators **only** in Colab Cell 4 would fail physically: oversized or stale pixels would already have crossed slow ngrok uploads, and direct `--endpoint` / loopback test servers would never observe FS-025 wire behavior.
- **Architectural Resolution:**
  - When `live_vision=True` for an `omp` turn/session, `scripts/omp_qwen_adapter.py` binds a lightweight stdlib `ThreadingHTTPServer(("127.0.0.1", 0))` (`LocalVisionTransportProxy` from `platodoom/vision.py`) inside the local Python process, points `omp`'s `models.yml` `baseUrl` at `http://127.0.0.1:<port>/v1`, and forwards authenticated requests (non-streaming JSON and zero-buffering `TCP_NODELAY` SSE streams with client-disconnect propagation) to the real upstream `endpoint_url`.
  - Before any request leaves localhost, the proxy executes `enforce_outbound_multimodal_policy()`:
    1. Rejects images locally (`HTTP 400`, `vision_disabled`) if live Vision is `False`.
    2. Aligns agent `read`-tool image blocks to the session's active `vision_detail_tier` (`low`/`medium`/`high`), while **auto-upgrading repeat reads of the same image path to `high` (`1568 px`, `<= 500 KiB`)** for iterative "Think → Act → Observe" fine-text inspection (cached by `(sha256, tier)` in memory -> `0 ms` on re-sends).
    3. Enforces active pixel window `<= active_image_budget` (default `4`) AND total outbound image base64 `<= 2.0 MiB` (`2,097,152` bytes), replacing every evicted image **in place** with the exact deterministic FS-025 eviction stub containing filename, original->normalized dimensions, tier, and canonical path while keeping `100%` of assistant text observations intact.
    4. Inserts `Image 1 (<filename>):`, `Image 2 (<filename>):` text separators immediately before every live `image_url` part whenever `>= 2` live images appear in a single message (idempotent: skips if already labeled).
  - **Coordinate `omp` `imageCountBudget`:** When `LocalVisionTransportProxy` is active, register `models.yml` `"imageCountBudget": max(32, active_image_budget * 4)` so `omp` never silently deletes an image before the proxy replaces it with the rich FS-025 metadata stub; when `resolve_omp_model_registration()` is called standalone without proxy interception, default `"imageCountBudget": active_image_budget` (default `4`).
  - **Zero Overhead When Vision OFF:** When `live_vision=False`, `omp` talks directly to `endpoint_url` (`0` proxy sockets). Proxy shutdown is deterministic in `OmpRpcSession.close()` and `run_omp_turn()` `finally:` (`shutdown()` + `server_close()`, `0` leaked threads/sockets).
  - **Defense-in-Depth on Colab:** `curation/colab_server.py` implements matching server-side `llama.cpp` separators (idempotent), preserves multimodal `role: "tool"` arrays (fixing the `json.dumps()` bug at `L4408`), enforces `HTTP 400` when images hit a `slot.vision == False` slot, and applies a server-side safety image cap for direct API callers.

### Decision 2 — Dual-Backend Local Image Normalization (`Pillow` Primary + Native macOS `sips` / `osascript` Fallback)
- **Empirical Finding:** `requirements.txt` declares `Pillow>=10.0.0`, but existing `~/.platodoom/venv` installs may lack `Pillow` (`postinstall.mjs` only checks `selenium, yaml, pydantic, httpx`), `pngpaste` is absent, and `Pillow` alone cannot decode macOS `HEIC`/`HEIF` without `pillow-heif`. Native macOS `/usr/bin/sips` (`~86–122 ms` per `2880×1800` Retina image) and `/usr/bin/osascript` (`~152 ms` clipboard capture) are built into macOS and satisfy all FS-025 §4 latency budgets (`<= 300 ms` normalize, `<= 500 ms` clipboard).
- **Architectural Resolution:**
  - Always perform pure-stdlib magic-byte validation (`< 10 ms`) FIRST before invoking any decoder.
  - Decode/normalize using **Pillow** when importable for non-HEIC formats (PNG/JPEG/WebP/GIF/BMP/TIFF) or when `pillow_heif` is present; automatically use native macOS **`/usr/bin/sips`** for HEIC/HEIF or whenever Pillow is unavailable; fail fast with exact `pip install` remediation if neither backend is available.
  - Update `scripts/postinstall.mjs` to check `PIL` alongside core deps so fresh installs get Pillow too, without ever making Pillow a fatal blocker on macOS.

### Decision 3 — Uniform RPC Transport Whenever `images` Are Present
- `omp -p --mode json` cannot accept structured RPC `images` arrays, whereas `omp --mode rpc --no-ui` (and `rpc-ui`) natively accepts `{"id": ..., "type": "prompt", "message": ..., "images": [...]}` (`rpc-mode.ts`).
- Therefore, in `scripts/omp_qwen_adapter.py:run_omp_turn()`, whenever `images` is non-empty, force `attempt_use_rpc = True` (using `--mode rpc --no-ui` when no interactive approval handler is active, or `--mode rpc-ui` when approval is active), ensuring 100% uniform structured multimodal delivery across Build mode, Plan mode, and `-p` one-shot mode.

### Decision 4 — Serving-Layer Bug Fixes Uncovered Directly in Source
Direct source verification uncovered **three concrete serving bugs** in addition to the catalog/cache gaps:
1. `curation/colab_server.py:6308` (`load_model_stack()`): `LoadedModelSlot(...)` **omits `vision=bool(e_slot.vision)`**, causing every stack-loaded slot to falsely report `vision=False`!
2. `curation/colab_server.py:3098` (`build_llama_server_args()`): when `mmproj_path` is a bare filename (`"mmproj-F16.gguf"`) rather than an absolute path, `Path(eff_mmproj).is_file()` checks CWD instead of `ckpt_p` / `ckpt_p.parent` and falsely raises missing-mmproj!
3. `curation/colab_server.py:4408` (`_normalize_chat_messages_roles_and_content()`): `role == "tool"` unconditionally calls `json.dumps(m_copy["content"])` on non-string content, destroying structured multimodal tool blocks!

All three root causes are fixed cleanly at source in this plan.

---

## 3. System Architecture & End-to-End Runtime Dataflow

```mermaid
flowchart TD
    subgraph UserSurface["Local CLI & Interactive TTY Surface"]
        CLI["platodoom/cli.py<br/>--vision/--no-vision, -i/--image, @img, startup Vision? [y/N]"]
        TUI["platodoom/terminal_ui.py<br/>Ctrl+V, Cmd+V empty paste, DnD paste, @ Tab complete, badge header"]
        REPL["platodoom/repl.py<br/>/vision, /attach, /detach, /model reselect, Vision-OFF 3-way guardrail"]
    end

    subgraph VisionCore["Pure-Local Vision & Media Engine (platodoom/vision.py)"]
        PARSE["unescape_terminal_path / extract_drag_and_drop_paths / parse_at_mentions"]
        CLIP["capture_clipboard_image (macOS osascript <= 500ms)"]
        VALID["sniff_image_format & validate_image_file (< 100ms, <= 50MiB)"]
        NORM["normalize_image_file (Pillow + macOS sips <= 300ms)<br/>low<=672px/100KiB · med<=1120px/250KiB · high<=1568px/500KiB"]
        LEDGER["VisionImageLedger & Session Cache (~/.platodoom/cache/vision/<slug>/)"]
        PROXY["LocalVisionTransportProxy (127.0.0.1:0)<br/>enforce_outbound_multimodal_policy():<br/>eviction <=4 & <=2MiB, stubs, llama.cpp separators, tool read tiering"]
    end

    subgraph ControlPlane["Session, Catalog & Harness Control Plane"]
        CAT["platodoom/catalog.py<br/>select_engine_and_artifact(enable_vision=...)<br/>reject text-only, require mmproj for GGUF Vision"]
        SESS["platodoom/session.py<br/>PlatoSession: set_vision_mode, pending_attachments, run_turn,<br/>clear_conversation, resume_conversation, invoke_subagent"]
        OMP_ADAPT["scripts/omp_qwen_adapter.py<br/>models.yml input+imageCountBudget, RPC prompt images[],<br/>fingerprint(vision, budget), LocalVisionTransportProxy lifecycle"]
        OMP_BIN["Native omp v18.22.1 (RPC worker + built-in read tool)"]
    end

    subgraph ColabServing["Colab Dual-Engine Serving Plane"]
        PROV["scripts/provision_colab_serving.py<br/>Cell 2 vision router · Cell 3 mmproj+preprocessor_config cache parity<br/>Stack per-slot vision+mmproj · Cell 6 PNG probe"]
        APIC["curation/api_client.py<br/>probe_colab_qwen_endpoint(verify_vision_inference=...)"]
        CSRV["curation/colab_server.py (Port 8000 Supervisor)<br/>select_colab_engine_and_artifact · stage_checkpoint_to_disk<br/>load_model_stack(vision) · HTTP 400 Vision-OFF guard<br/>llama.cpp separators + tool content preservation · PNG warmup probe"]
        ENG["vLLM (--limit-mm-per-prompt) / llama-server (--mmproj)"]
    end

    CLI --> VALID
    CLI --> CAT
    CLI --> SESS
    TUI --> CLIP
    TUI --> PARSE
    REPL --> TUI
    REPL --> PARSE
    REPL --> SESS
    CLIP --> VALID
    PARSE --> VALID
    VALID --> NORM
    NORM --> LEDGER
    SESS --> CAT
    SESS --> LEDGER
    SESS --> OMP_ADAPT
    SESS --> APIC
    SESS --> PROV
    OMP_ADAPT --> PROXY
    OMP_ADAPT --> OMP_BIN
    OMP_BIN -->|"POST /v1/chat/completions (loopback <1ms)"| PROXY
    PROXY -->|"Normalized, Evicted, Separator-Labeled HTTPS"| CSRV
    APIC --> CSRV
    PROV --> CSRV
    CSRV --> ENG
```

### 3.1 Traced End-to-End Flows

1. **Flow 1 — Startup Activation, Pre-Boot `< 1.0 s` Validation & Warm-GPU Truthfulness (`V-1`, `V-8`, `V-10`):**
   - `cli.py:main()` parses `--vision` / `--no-vision`, `-i`/`--image` (repeatable), and `@<path>` positional refs.
   - **Pre-boot `< 1.0 s` local gate:** If `--vision` OR any image argument is supplied:
     - Validate `is_vision_capable_model(selected_model, config=cfg)` -> reject text-only models locally in `< 1.0 s` (exit `1`), listing all 8 vision-capable aliases from `VISION_CAPABLE_MODEL_ALIASES`.
     - If `--vision` is set and backend is `colab` without `--endpoint`/`--no-colab`, evaluate `verify_vram_compatibility(selected_model, ..., active_gpu_tier=explicit_gpu_or_preferred, engine_preference=eff_engine, enable_vision=True, config=cfg)` whenever GPU tier or engine is explicit (or always for explicit `--engine llama.cpp --vision`, e.g., `qwen4-obliteratus-35b`) -> reject incompatible `(model, tier, engine)` locally in `< 1.0 s` with `0` Colab VM allocations.
   - `PlatoSession` attempts warm endpoint attachment (`try_attach_warm_endpoint`).
     - If warm endpoint attached: inherit truthful `warm_vision_enabled` from verified live `/v1/models` metadata. If `--vision` was requested against a text-only warm GPU (`warm_vision_enabled is False`), fail fast with exit code `1` and explicit diagnostic naming `--new-gpu --vision` and `/vision on` (preserving existing test contract `test_cli_main_skips_prompt_for_non_tty_oneshot_flags_and_warm_attach`).
     - If NO warm endpoint attached AND `args.prompt is None` (interactive) AND `args.enable_vision is None` AND `should_prompt_preboot_vision(...)` is `True`:
       - Call `prompt_preboot_vision_choice(model_alias=session.active_model)` -> sets `session.enable_vision = chosen` (default `False` on Enter). If `chosen is True`, run the same `< 1.0 s` local compatibility check before entering the REPL!
   - Non-interactive (`-p`, `--json`, `--non-interactive`, non-TTY) with images while `effective_vision` is `False` -> fail fast locally in `< 1.0 s` (exit `1`) instructing `--vision` (zero silent image drops).

2. **Flow 2 — Interactive Attachment UX, Badges & Vision-OFF Guardrail (`V-3`, `V-8`, `V-11`):**
   - Inside `InteractiveLineEditor.readline()`:
     - **Attachment Badges:** `get_header_lines()` renders compact badges above the prompt line whenever `session.pending_attachments` is non-empty:
       `[Image #1: screenshot.png · 1120×700 · medium]  [Image #2: diagram.webp · 960×640 · medium]`
     - **Clipboard Paste (`Ctrl+V` `0x16` or macOS `Cmd+V` empty bracketed paste `\x1b[200~\x1b[201~`):** Calls `capture_clipboard_image(vision_cache_dir)`. If clipboard contains text, pastes text normally untouched. If clipboard contains image data, saves to `<vision_cache_dir>/clipboard_NNN.png`, validates + normalizes under `session.vision_detail_tier`, appends to `session.pending_attachments`, and redraws badges. If empty or headless/SSH, prints a non-fatal inline hint (`Clipboard has no image — use @path/to/image.png or /attach <path>`) leaving the prompt buffer intact.
     - **Drag-and-Drop Paste (bracketed paste `\x1b[200~...\x1b[201~`):** `extract_drag_and_drop_paths(pasted_text, session.cwd)` checks if ALL whitespace-separated shell-escaped/`file://` tokens resolve to existing local image files. If yes, validates/normalizes/queues them as attachments with badges (clearing shell-escaped clutter); if no (normal text paste, URLs, or prose), inserts verbatim into the editor buffer untouched.
     - **`@` Path Tab Completion (`0x09`):** When cursor is on a `@<prefix>` token preceded by start-of-line or whitespace (ignoring emails like `alice@example.com`), lists/completes matching workspace files and image assets cleanly.
   - On Enter submission (non-slash prompt):
     - `parse_at_mentions(stripped, session.cwd)` extracts:
       - `image_paths` (verified supported raster images -> validate + normalize under `session.vision_detail_tier`),
       - `text_file_refs` (non-image existing files -> kept as lightweight path references in the prompt, never dumping raw file contents),
       - `rejected_media_errors` (missing explicit paths/image refs, corrupt/0-byte/spoofed files, >50 MiB, PDF/SVG/video -> fail fast in `< 100 ms`, print clear diagnostic, stay at prompt with `0` network calls).
       - Non-file `@` tokens (`alice@example.com`, `@poteto`, `@dataclass`) are untouched with `0` errors.
     - Merge `session.pending_attachments` + newly parsed `@image` attachments; enforce `len(turn_images) <= session.max_images_per_turn` (default `6`) locally in `< 100 ms`.
     - **Vision-Mode Guardrail (`< 100 ms`):** If `len(turn_images) > 0`:
       - Text-only active model (`not is_vision_capable_model`) -> reject locally in `< 100 ms` naming all 8 vision-capable catalog models.
       - Vision-capable active model currently in `Vision: OFF` -> interactive 3-option prompt:
         `Vision is currently OFF for '<model>'. [1] Enable Vision ON now & send  [2] Cancel (keep prompt & attachments)  [3] Send text-only without images [1/2/3, default=2]:`
         - `1`: `session.set_vision_mode(True)` -> reload + verify multimodal probe -> send turn with `turn_images`!
         - `2` (or Enter/Esc/Ctrl+C): abort send, keep `session.pending_attachments` intact, return to prompt.
         - `3`: strip `turn_images` for this turn (clear pending or leave prompt text) and send text-only.

3. **Flow 3 — Mid-Session `/vision`, `/attach`, `/detach` & `/model` Active Re-Selection (`V-2`, `V-4`):**
   - `/vision` / `/vision status`: prints live status (`Vision: ON` / `Vision: OFF (text-only)`), model capability, active detail tier (`low` / `medium` / `high`), pixel budgets (`active=4`, `per_turn=6`, `max_b64=2.0 MiB`), and pending attachment count.
   - `/vision on`: validates model + VRAM compatibility (`< 1.0 s`), calls `switch_model(self.active_model, enable_vision=True)` if live endpoint exists (verifying live multimodal PNG probe via `probe_colab_qwen_endpoint(..., verify_vision_inference=True)`), updates `enable_vision=True`, `warm_vision_enabled=True`, closes stale `OmpRpcSession`, persists `session.json`.
   - `/vision off`: clears `pending_attachments`, reloads live slot via `switch_model(self.active_model, enable_vision=False)` if currently `Vision: ON`, updates `enable_vision=False`, `warm_vision_enabled=False`, closes stale `OmpRpcSession`, persists `session.json`.
   - `/vision detail <low|medium|high>`: updates `session.vision_detail_tier` + live `LocalVisionTransportProxy` tier immediately (`0 ms`, zero slot reload), persists `session.json`.
   - `/attach <path> [low|medium|high]`: unescapes path, validates/normalizes with optional per-image tier override, enforces `<= max_images_per_turn`, appends to `session.pending_attachments`, displays compact badge.
   - `/detach [index|all]`: removes 1-based attachment index (or all if omitted/`all`) from `session.pending_attachments`.
   - `/model` re-selecting the active vision-capable model (e.g., `/model qwen3.8-27b` or picking `[1]` in `/model` menu): in `repl.py`, DO NOT set `warm_attached=True` merely because `target_tok == session.active_model` on a solo session (`model_count <= 1`); ask `Vision? [y/N]:` and pass `enable_vision=eff_switch_vision` to `switch_model()`. Co-resident multi-model stack sibling switches (`model_count > 1`) still skip the prompt without eviction.

4. **Flow 4 — Structured Transport, Eviction, Tool Reads, `Esc`, `/clear`, `/resume` (`V-4`, `V-5`, `V-6`, `V-7`):**
   - `PlatoSession.run_turn()` records lightweight metadata (`attachments: [ImageHistoryRecord.to_dict(), ...]`, **NEVER raw base64 megabytes in `messages.json`!**) on the user message entry in `self.messages` and `transcript.jsonl`, updates `self._vision_image_ledger`, and passes `vision=effective_vision`, `images=rpc_images`, `image_metadata=meta_list`, `vision_detail_tier=self.vision_detail_tier`, `active_image_budget=self.active_image_budget`, `image_ledger=self._vision_image_ledger` to `eff_run_omp_turn(...)` (filtered via `inspect.signature` so legacy unit-test mocks with narrower signatures never crash!).
   - `omp_qwen_adapter.py`:
     - Builds `models.yml` with `"input": ["text", "image"]` when `live_vision=True`, `"imageCountBudget": max(32, active_image_budget * 4)` when proxied (or `active_image_budget` if proxy disabled).
     - Includes `"vision"` and `"active_image_budget"` in `OmpRpcSession.compute_fingerprint()`.
     - Starts/reuses `LocalVisionTransportProxy` when `live_vision=True`.
     - Sends RPC frame `{"id": rpc_prompt_req_id, "type": "prompt", "message": eff_prompt, "images": rpc_images}` (with `images` key included iff non-empty; each image `{"type": "image", "data": att.b64_data, "mimeType": att.mime_type}`).
     - `LocalVisionTransportProxy` applies `enforce_outbound_multimodal_policy()` on every `/v1/chat/completions` request before forwarding upstream (handling user images, `omp` `read`-tool images, repeat-read `high` detail upgrades, `<= 4` live pixel + `<= 2.0 MiB` eviction stubs, and `llama.cpp` `Image N (filename):` separators).
   - **`Esc` cancel:** `_sanitize_omp_session_jsonl_after_cancel()` preserves valid multimodal JSONL turns (never dropping valid preceding turns or leaving dangling tool_calls); `session.pending_attachments` was already consumed or cleared cleanly on submit.
   - **`/clear`:** Discards `session.pending_attachments`, clears `session._vision_image_ledger`, prunes `<home>/cache/vision/<session_slug>/` temporary files (`prune_vision_cache(..., clear_all=True)`), closes `OmpRpcSession` (and its proxy), while preserving the warm `Vision: ON` GPU endpoint with zero reprovisioning.
   - **`/resume`:** Restores `session.vision_detail_tier`, `session.active_image_budget`, and `image_history_index` from `session.json` + `messages.json`; formats user messages with attached image stubs safely (`_extract_message_display_text()` handles both string and structured/attachment-annotated messages without crashing even if temporary clipboard files were deleted!).

5. **Flow 5 — All 8 Vision Models Serving, Cache Parity & Readiness (`V-9`, `V-10`):**
   - **Unified Vision Routing Rule (identical across `platodoom/catalog.py`, `curation/colab_server.py`, and `provision_colab_serving.py` Cell 2):**
     - If `enable_vision=True` and `not is_vision_capable_model(model)`: fail fast (`code="vision_unsupported_model"`, HTTP `400`).
     - If `enable_vision=True` and evaluating GGUF candidates: ONLY accept GGUFs where `(explicit_mmproj or art.get("mmproj_filename"))` is non-empty! Skip projector-less GGUFs (`code="missing_mmproj"`).
     - Result across all 8 Vision models:
       | Model | T4 (15 GiB) | L4 (22.5 GiB) | A100 (39.5 GiB) | A100-80GB / H100 / G4 |
       |---|---|---|---|---|
       | `qwen-9b` | `vllm` Q4 | `vllm` Q4/BF16 | `vllm` BF16 | `vllm` BF16 |
       | `qwen-27b` | `llama.cpp` hybrid + `mmproj-F16.gguf` | `vllm` Q4 | `vllm` FP8 | `vllm` BF16/FP8 |
       | `qwen3.8-27b` | `llama.cpp` hybrid + `mmproj-F16.gguf` | `vllm` Q4 | `vllm` FP8 | `vllm` BF16/FP8 |
       | `qwen-35b-moe` | `llama.cpp` hybrid + `mmproj-F16.gguf` | `vllm` Q4 | `vllm` FP8 | `vllm` BF16/FP8 |
       | `qwen-122b-moe` | Reject `<1.0s` | Reject `<1.0s` | `llama.cpp` hybrid + `mmproj-F16.gguf` | `vllm` Q4/FP8/BF16 |
       | `qwen4-35b-official` | Reject `<1.0s` | Reject `<1.0s` | Reject `<1.0s` | `vllm` FP8/BF16 |
       | `qwen4-cyberfrost-35b` | `llama.cpp` + `mmproj` *(if RAM fits)* / Reject | `llama.cpp` + `mmproj` | `vllm` NVFP4 (`llama.cpp` + `mmproj` if forced) | `vllm` NVFP4/FP8/BF16 |
       | `qwen4-obliteratus-35b` | Reject `<1.0s` (`no vLLM fit & no mmproj`) | Reject `<1.0s` | **`vllm MXFP4_ONLINE`** (`--engine llama.cpp --vision` rejects `<1.0s` `missing_mmproj`!) | `vllm BF16` / `MXFP4_ONLINE` |
   - **Cache Validation Parity (`V-9`):**
     - Cell 3 `_verify_colab_checkpoint_fast(..., require_vision=want_vis)` and `colab_server.py:_verify_checkpoint_files_fast(..., require_mmproj=..., require_preprocessor_config=...)` validate:
       - `llama.cpp` + Vision: BOTH GGUF shards AND `mmproj*.gguf` (`> 0 B`) exist.
       - `vLLM` + Vision: `config.json`, tokenizer, safetensors shards, AND `preprocessor_config.json` (`> 0 B`) exist.
     - If a previously text-only GGUF cache exists on Google Drive (read-only or writable) without `mmproj*.gguf`, Cell 3 / `stage_checkpoint_to_disk()` does NOT declare cache valid and does NOT unnecessarily redownload the 20 GiB GGUF if avoidable: it fetches the missing `mmproj*.gguf` into `local_dir` (and passes `ACTIVE_MMPROJ_PATH` alongside `ACTIVE_CHECKPOINT_PATH`) or completes `local_dir` via `snapshot_download` (fetching missing `mmproj*.gguf` / `preprocessor_config.json` cleanly).
   - **Multi-Model Stack Forwarding & Live Readiness Probe:**
     - Cell 3 stack loop forwards `gguf_file`, `gguf_pattern`, `mmproj_file`, and per-slot `enable_vision` into `STAGED_STACK_MODELS`.
     - `colab_server.py:load_model_stack()` resolves per-slot `slot_vision`, forwards `mmproj_path` via `_spawn_for_selection()`, and passes `vision=bool(e_slot.vision)` into `LoadedModelSlot(...)`.
     - Live tiny-PNG (`32×32`) multimodal readiness probe runs on Cell 4 warmup, `colab_server.py:switch_model()` (real subprocess slots with `slot.vision=True`), Cell 6 verification, and `api_client.py:probe_colab_qwen_endpoint(..., verify_vision_inference=True)`.

---

## 4. Storage, Persistence & Configuration Schemas

1. **`<home>/config.json` (`0600`) — New `"vision"` Block (`platodoom/config.py` & `bin/platodoom.mjs`):**
   ```json
   "vision": {
     "default_detail_tier": "medium",
     "active_image_budget": 4,
     "max_images_per_turn": 6,
     "max_request_image_b64_bytes": 2097152,
     "max_input_file_bytes": 52428800,
     "attachment_cache_ttl_sec": 86400
   }
   ```
2. **Session Temporary Attachment Cache (`0700`):**
   - Path resolver in `platodoom/config.py`: `resolve_vision_cache_dir(session_slug: Optional[str] = None, env: Optional[Mapping[str, str]] = None) -> Path` -> `<platodoom_home>/cache/vision/<session_slug>/` (mode `0700`).
   - Also create `cache/vision` in `bin/platodoom.mjs` bootstrap directory loop.
   - Pruned deterministically on `/clear` (`clear_all=True`) and TTL-expired (`attachment_cache_ttl_sec`, default `86400 s`) on session startup/shutdown.
3. **`<home>/sessions/<session_slug>/session.json` (`0600`) — Extended Fields:**
   - Existing: `"enable_vision": Optional[bool]`, `"warm_vision_enabled": Optional[bool]`.
   - Added:
     - `"vision_detail_tier": "low" | "medium" | "high"`
     - `"active_image_budget": int` (default `4`)
     - `"image_history_index": List[Dict[str, Any]]` (each entry: `attachment_id`, `filename`, `abs_path`, `orig_width`, `orig_height`, `norm_width`, `norm_height`, `detail_tier`, `sha256`, `turn_index`, `source_kind`, `evicted` — **zero raw base64 stored on disk**).
4. **`<home>/sessions/<session_slug>/messages.json` (`0600`) — Multimodal User Message Record:**
   - User messages retain `"content": "<user prompt text>"` as string for 100% backward compatibility with all existing title/preview/token helpers, PLUS optional `"attachments": [{"attachment_id": ..., "filename": ..., "abs_path": ..., "orig_width": ..., "orig_height": ..., "norm_width": ..., "norm_height": ..., "detail_tier": ..., "sha256": ..., "stub": "[Image previously inspected ...]"}]`.
   - Helper `extract_message_text_for_history(msg)` safely extracts display text + compact stub summary for `/resume` previews and non-OMP fallback prompt reconstruction even if temporary clipboard files no longer exist on disk.

---

## 5. Discrete Modules, Functions & Exact Data Structures

### Module 1: `platodoom/vision.py` *(NEW — add to `RUNTIME_BUNDLE_MANIFEST`)*

#### Constants & Exceptions
- `VISION_DETAIL_TIERS: Dict[str, VisionDetailSpec]`:
  - `"low"`: `VisionDetailSpec("low", max_edge_px=672, max_b64_bytes=100 * 1024, default_jpeg_quality=80)`
  - `"medium"`: `VisionDetailSpec("medium", max_edge_px=1120, max_b64_bytes=250 * 1024, default_jpeg_quality=82)`
  - `"high"`: `VisionDetailSpec("high", max_edge_px=1568, max_b64_bytes=500 * 1024, default_jpeg_quality=85)`
- `DEFAULT_VISION_DETAIL = "medium"`, `DEFAULT_ACTIVE_IMAGE_BUDGET = 4`, `DEFAULT_MAX_IMAGES_PER_TURN = 6`, `MAX_INPUT_FILE_BYTES = 50 * 1024 * 1024`, `MAX_REQUEST_IMAGE_B64_BYTES = 2 * 1024 * 1024`.
- `SUPPORTED_RASTER_FORMATS = ("png", "jpeg", "webp", "gif", "bmp", "tiff", "heic", "heif")`.
- Exceptions: `VisionError(RuntimeError)`, `VisionImageValidationError(VisionError)`, `VisionBackendUnavailableError(VisionError)`, `VisionDisabledRequestError(VisionError)`.

#### Data Structures
- `@dataclass(frozen=True) class VisionDetailSpec`: `name: str`, `max_edge_px: int`, `max_b64_bytes: int`, `default_jpeg_quality: int`.
- `@dataclass class NormalizedImageAttachment`: `attachment_id: str`, `filename: str`, `source_path: str`, `abs_path: str`, `source_kind: str` (`"file"|"clipboard"|"drag_drop"|"mention"|"cli"|"tool_read"`), `original_format: str`, `mime_type: str`, `orig_width: int`, `orig_height: int`, `norm_width: int`, `norm_height: int`, `detail_tier: str`, `b64_data: str`, `b64_bytes: int`, `sha256: str`, `animated_gif: bool = False`, `was_resized: bool = False`, `normalized_ms: float = 0.0`, `temp_cache_path: Optional[str] = None`. Methods: `to_rpc_image() -> Dict[str, Any]` (`{"type": "image", "data": self.b64_data, "mimeType": self.mime_type}`), `to_data_url() -> str`, `to_history_record(turn_index: int) -> ImageHistoryRecord`, `badge(index: int) -> str`.
- `@dataclass class ImageHistoryRecord`: `attachment_id: str`, `filename: str`, `abs_path: str`, `orig_width: int`, `orig_height: int`, `norm_width: int`, `norm_height: int`, `detail_tier: str`, `sha256: str`, `turn_index: int`, `source_kind: str`, `evicted: bool = False`. Methods: `to_dict() -> Dict[str, Any]`, `from_dict(d) -> ImageHistoryRecord`, `eviction_stub() -> str`.
- `@dataclass class ClipboardCaptureResult`: `kind: str` (`"image"|"text"|"empty"|"unavailable"`), `image_path: Optional[Path] = None`, `text: Optional[str] = None`, `hint: Optional[str] = None`, `elapsed_ms: float = 0.0`.
- `@dataclass class ParsedPromptMedia`: `clean_text: str`, `image_paths: List[Path]`, `text_file_refs: List[Path]`, `rejected_errors: List[str]`, `warnings: List[str]`.
- `class VisionImageLedger`: thread-safe (`threading.Lock`) registry storing `by_sha256: Dict[str, ImageHistoryRecord]`, `records: List[ImageHistoryRecord]`, `reencoded_cache: Dict[Tuple[str, str], Tuple[str, str, int, int, int]]`, `tool_read_counts: Dict[str, int]`. Methods: `register(rec)`, `lookup_by_sha256(sha)`, `record_tool_read_path(abs_path) -> int`, `clear()`, `export_records() -> List[Dict[str, Any]]`, `load_records(items)`.
- `class LocalVisionTransportProxy`: stdlib `ThreadingHTTPServer(("127.0.0.1", 0))` forwarding `/v1/chat/completions`, `/v1/models`, `/health` to `upstream_base_url` with `Authorization` token check, SSE streaming passthrough (`TCP_NODELAY`, immediate flush, disconnect abort), and live `enforce_outbound_multimodal_policy()` rewriting. Methods: `start() -> str` (returns `"http://127.0.0.1:<port>/v1"`), `update_policy(*, vision_enabled=None, detail_tier=None, active_image_budget=None, engine=None)`, `close()`.

#### Core Functions
| Function | Inputs | Outputs / Behavior |
|---|---|---|
| `normalize_detail_tier(tier)` | `Optional[str]` | Validates & returns `"low"|"medium"|"high"`; raises `ValueError` otherwise. |
| `sniff_image_format(header_bytes, path_hint=None)` | `bytes`, `Optional[str]` | Pure-stdlib magic-byte detector returning `(fmt, unsupported_reason)`. Detects PNG, JPEG, WebP, GIF, BMP, TIFF, HEIC/HEIF; explicitly diagnoses PDF, SVG, MP4/MOV/WebM/MKV/AVI, and spoofed text/HTML. |
| `is_gif_animated(raw_bytes)` | `bytes` | Pure-stdlib GIF image-descriptor block scan returning `True` iff `>= 2` frames present. |
| `read_raster_header_dimensions(raw_bytes)` | `bytes` | Pure-stdlib PNG/JPEG/GIF/WebP/BMP header width/height reader for fast metadata fallback. |
| `validate_image_file(path, *, max_bytes=MAX_INPUT_FILE_BYTES)` | `Path \| str`, `int` | Fails fast (`< 100 ms`) with `VisionImageValidationError` on nonexistent, directory, `0`-byte, `> 50 MiB`, unsupported container, or spoofed magic bytes; returns `(resolved_path, fmt, file_size)`. |
| `normalize_image_file(path, *, detail_tier="medium", source_kind="file", attachment_id=None, cache_dir=None)` | `Path \| str`, kwargs | Validates + decodes + applies EXIF orientation, sRGB, Frame-0 GIF extraction, clean neutral-background alpha compositing for JPEG (retaining PNG when within tier budget), never-upscale resize, and adaptive quality/scale loop so `b64_bytes <= tier.max_b64_bytes` (`<= 300 ms`). Uses Pillow primary + macOS `/usr/bin/sips` fallback; raises `VisionBackendUnavailableError` if neither exists. |
| `normalize_image_bytes(raw_bytes, *, filename, abs_path, detail_tier="medium", source_kind="tool_read")` | `bytes`, kwargs | Same normalization pipeline operating on raw bytes (used by `LocalVisionTransportProxy` for `omp` `read`-tool images). |
| `capture_clipboard_image(cache_dir, *, timeout_sec=0.45)` | `Path`, `float` | Single-shot macOS `osascript` (`<= 500 ms`) checking clipboard classes: leaves text clipboard untouched (`kind="text"`), writes image payload to `<cache_dir>/clipboard_<n>.png` (`kind="image"`), or returns non-fatal hint (`kind="empty"|"unavailable"`). |
| `unescape_terminal_path(raw_text)` | `str` | Unescapes single/double quotes, backslash-escaped spaces/chars, Unicode, and `file://` percent-encoded URIs. |
| `extract_drag_and_drop_paths(pasted_text, cwd)` | `str`, `Path` | Returns `List[Path]` ONLY if ALL tokens in pasted text unescape to existing local files with supported raster magic bytes; else returns `[]` so plain text paste is untouched. |
| `parse_at_mentions(text, cwd)` | `str`, `Path` | Parses `@path` mentions (quoted, escaped, or bare) preceded by start/whitespace/delimiter; strictly ignores emails (`user@example.com`), handles (`@poteto`), and decorators (`@dataclass`); separates raster images, lightweight non-image text file pointers, and fail-fast missing/unsupported media errors. |
| `complete_at_path_token(buf, cursor, cwd, *, max_results=20)` | `str`, `int`, `Path` | Computes Tab autocompletion for `@<prefix>` at cursor, returning `(new_buf, new_cursor, candidate_list)`. |
| `format_attachment_badge(index, att)` | `int`, `NormalizedImageAttachment` | Returns `"[Image #<index>: <filename> · <w>×<h> · <tier>]"` (+ `" · frame 0"` if `animated_gif`). |
| `build_eviction_stub(rec)` | `ImageHistoryRecord` | Returns `"[Image previously inspected and evicted from active pixel buffer: <filename> (<orig_w>×<orig_h> -> <norm_w>×<norm_h>, <detail>) — path: <abs_path>]"`. |
| `build_llama_cpp_image_separator(ordinal, filename)` | `int`, `str` | Returns `f"Image {ordinal} ({filename}):"`. |
| `enforce_outbound_multimodal_policy(payload, *, vision_enabled, detail_tier, active_image_budget=4, max_request_image_b64_bytes=MAX_REQUEST_IMAGE_B64_BYTES, image_ledger=None, insert_multi_image_separators=True, normalize_tool_images=True, engine="auto")` | `Dict[str, Any]`, kwargs | Deterministic wire-level multimodal enforcer: Vision-OFF HTTP 400 check -> `omp` `read`-tool tier alignment & repeat-read `high` upgrade -> oldest-first eviction (`<= active_image_budget` AND `<= 2.0 MiB`) to exact FS-025 stubs -> idempotent `Image N (filename):` separators for `>= 2` live images per message. |
| `make_probe_png_data_url()` | none | Pure-stdlib `32×32` RGB PNG `data:image/png;base64,...` generator for readiness probes. |
| `prune_vision_cache(cache_dir, *, clear_all=False, ttl_sec=86400)` | `Path`, kwargs | Deletes session temp files on `/clear` or exceeding TTL; returns removed file count. |

---

### Module 2: `platodoom/config.py`
- Add `"vision"` section to `DEFAULT_USER_CONFIG_SCHEMA` (exact keys in §4.1).
- Add `resolve_vision_cache_dir(session_slug: Optional[str] = None, env: Optional[Mapping[str, str]] = None) -> Path` creating `<home>/cache/vision[/<session_slug>]` with mode `0700`.

### Module 3: `platodoom/catalog.py`
- Extend `_match_gguf_artifact(..., require_mmproj: bool = False)` (`L4700`): when `require_mmproj=True`, filter out artifacts where `not str(art.get("mmproj_filename") or "").strip()`, appending rejection reason `"GGUF <variant> (<repo>): missing mmproj*.gguf multimodal projector (mmproj_filename=None)"`.
- Extend `select_engine_and_artifact(..., enable_vision: bool = False)` (`L4749`):
  1. Immediately after resolving `profile` (before TPU/vLLM/GGUF evaluation), if `enable_vision` and `modality != "image"` and `not is_vision_capable_model(profile, config=config)`: return `compatible=False, code="vision_unsupported_model"` with diagnostic listing `sorted(VISION_CAPABLE_MODEL_ALIASES)`.
  2. Fix `L4963` no-op ternary: `"mmproj_filename": (matched_decl or {}).get("mmproj_filename") if enable_vision else None`.
  3. Pass `require_mmproj=bool(enable_vision)` into `_match_gguf_artifact()` inside `_evaluate_llama_cpp()`.
  4. When explicit `eff_engine_pref == "llama.cpp"` and `enable_vision=True` and all candidates failed due to missing `mmproj`, return `code="missing_mmproj"` with actionable message recommending `vllm`/`auto` (if a vLLM vision path exists, e.g., `qwen4-obliteratus-35b` on `A100+`) or another vision-capable GGUF model.
  5. Preserve `T4`/`A100` hybrid `llama.cpp` Vision for models with verified `mmproj` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-cyberfrost-35b`).

### Module 4: `platodoom/terminal_ui.py`
- `read_key_event()` (`L255`): map `b"\x16"` -> `KeyEvent("ctrl_v", raw=b0)` and `b"\x09"` -> `KeyEvent("tab", raw=b0)`.
- `InteractiveLineEditor` (`L446`):
  - Extend `_render()` and `_clear_rendered_block()` to optionally render `header_lines: Sequence[str]` (attachment badges) cleanly above the prompt while tracking total rendered header rows in `_prev_cursor_row` so cursor movement/wrapping remains 100% exact.
  - Extend `readline(prompt="", *, on_ctrl_o=None, on_ctrl_v=None, on_paste=None, on_tab=None, get_header_lines=None, save_history=True)`:
    - `ctrl_v`: invoke `on_ctrl_v()` -> if returns `(insert_text, notice)`: print notice cleanly above editor if present, insert text if non-empty, redraw with updated `get_header_lines()`.
    - `paste`: if `on_paste` is supplied, call `res = on_paste(ev.text)`:
      - If `res` is handled (`handled=True`): emit any `notice`, insert optional `insert_text`, redraw badges.
      - Else (`handled=False`): fall back to exact existing verbatim `ev.text` buffer insertion!
    - `tab`: invoke `on_tab(buf, cursor)` -> updates `(buf, cursor)` and prints optional completion candidate list cleanly above prompt.

### Module 5: `platodoom/cli.py`
- `build_arg_parser()` (`L634`): add repeatable `-i`, `--image` (`dest="images"`, `action="append"`, `default=[]`, help: `"Attach local image file(s) to the prompt (repeatable)"`).
- `main()` (`L737`):
  - Extract `@<path>` tokens from non-subcommand `args.positional` (`pos`) and merge with `args.images` (without hijacking known subcommands!).
  - **Pre-boot `< 1.0 s` local validation:**
    - If `args.enable_vision is True` or any CLI image / `@image` in `args.prompt` is present:
      - Reject text-only `selected_model` locally in `< 1.0 s` (exit `1`, listing all 8 vision-capable aliases).
      - When `args.enable_vision is True` and not `--endpoint` and not `--no-colab` and (`args.gpu` or `args.engine` or `args.gguf_repo_id` or `args.gguf_file` is explicitly provided): run `verify_vram_compatibility(..., enable_vision=True)` locally and fail fast `< 1.0 s` if `not compatible`.
  - **Interactive startup `Vision? [y/N]:` prompt (`V-1`):**
    - After `try_attach_warm_endpoint()` and before `run_interactive_repl(session)`:
      - If `args.prompt is None` and `session.endpoint_url is None` and `should_prompt_preboot_vision(model_alias=session.active_model, explicit_vision=args.enable_vision, is_tty=sys.stdin.isatty(), non_interactive=bool(args.non_interactive), as_json=bool(args.json), dry_run=bool(args.dry_run), no_colab=bool(args.no_colab), has_explicit_endpoint=bool(args.endpoint), warm_attached=False, config=cfg)`:
        - Call `chosen_v = prompt_preboot_vision_choice(model_alias=session.active_model)` -> `session.enable_vision = chosen_v`.
        - If `chosen_v is True`: run `verify_vram_compatibility(..., enable_vision=True)` locally when GPU/engine constrained, failing fast `< 1.0 s` on incompatibility.
  - **Non-interactive (`-p` / `--json` / non-TTY) Vision-OFF image guardrail (`V-8`):**
    - Parse CLI `--image` + positional `@image` + `@image` inside `args.prompt`.
    - Validate/normalize images locally (`< 100 ms` fail-fast on corrupt/missing/oversized/unsupported; `<= 6` cap).
    - If any image is present and effective Vision is OFF (`session.get_effective_vision_state()[0] is False`), fail fast in `< 1.0 s` (exit `1`) instructing `--vision` (or `/vision on`).
    - Pass normalized `images` to `session.run_turn(..., images=cli_attachments)` in one-shot mode, or pre-queue onto `session.pending_attachments` in interactive mode.

### Module 6: `platodoom/session.py`
- Update `BUILTIN_SLASH_COMMANDS` (`L98`): add `"/vision"`, `"/attach"`, `"/detach"`. Update `/help` (`L6413`).
- `PlatoSession.__init__`:
  - Initialize `self.vision_detail_tier` (from `config["vision"]["default_detail_tier"]`, default `"medium"`), `self.active_image_budget` (`int`, default `4`), `self.max_images_per_turn` (`int`, default `6`), `self.pending_attachments: List[NormalizedImageAttachment] = []`, `self._vision_image_ledger = VisionImageLedger()`, `self.vision_cache_dir = resolve_vision_cache_dir(self.session_slug, env=self.env)`.
  - Run best-effort TTL prune `prune_vision_cache(self.vision_cache_dir, clear_all=False, ttl_sec=...)`.
- New methods on `PlatoSession`:
  - `get_effective_vision_state() -> Tuple[bool, str]`: returns `(True/False, "live_endpoint"|"session_flag"|"default_off")` — single SSOT across banner, welcome, `/status`, `/vision`, and `run_turn()`.
  - `set_vision_detail_tier(tier: str) -> Dict[str, Any]`: validates tier, updates `self.vision_detail_tier`, updates live `self._omp_rpc_session` proxy tier if active, calls `save_state()`.
  - `attach_image(path: Path | str, *, detail_tier: Optional[str] = None, source_kind: str = "file") -> NormalizedImageAttachment`: validates + normalizes image via `platodoom.vision.normalize_image_file`, enforces `len(pending) < max_images_per_turn`, appends to `self.pending_attachments`, returns attachment.
  - `detach_image(target: Optional[str] = None) -> Dict[str, Any]`: removes 1-based index or clears all (`None` / `"all"`).
  - `set_vision_mode(enabled: bool) -> Dict[str, Any]`:
    - If `enabled`: checks `is_vision_capable_model(self.active_model)` and `verify_vram_compatibility(..., enable_vision=True)` locally (`< 1.0 s`). If `self.endpoint_url` is live and `self.warm_vision_enabled is not True`, invokes `self.switch_model(self.active_model, enable_vision=True)` (which reloads slot + verifies multimodal PNG probe + closes stale `OmpRpcSession`). If not booted, sets `self.enable_vision = True` and saves state.
    - If `not enabled`: clears `self.pending_attachments`; if `self.endpoint_url` is live and `self.warm_vision_enabled is True`, invokes `self.switch_model(self.active_model, enable_vision=False)`. Sets `self.enable_vision = False`, closes stale `OmpRpcSession`, saves state.
- Update existing `PlatoSession` methods:
  - `will_model_switch_require_boot_or_reload(target_alias, *, allow_vision_reload: bool = False)` (`L4207`): preserve `False` for co-resident `model_count > 1` stacks; when `allow_vision_reload=True` and solo `resolved_target == self.active_model` and `is_vision_capable_model(resolved_target)`, return `True` so `/model` active re-selection prompts `Vision? [y/N]:`.
  - `switch_model()` (`L4237`):
    - Pass `enable_vision=bool(eff_vision)` and `engine_preference=eff_engine` to `_verify_vram_compatibility` at `L4402` and `L4453`!
    - On post-switch `probe_colab_qwen_endpoint` (`L4770`), pass `verify_vision_inference=bool(eff_vision is True and not co_resident_fast_switched)` (filtered by `inspect.signature`).
  - `handle_slash_command()` (`L5273`): add handlers for `/vision [status|on|off|detail <tier>]`, `/attach <path> [tier]`, `/detach [index|all]`; enrich `/status` output with `Vision`, `Detail Tier`, `Active Pixel Budget`, and `Pending Attachments`.
  - `run_turn(..., images: Optional[Sequence[NormalizedImageAttachment]] = None)` (`L7025`):
    - Consume `images` (or pending attachments if passed explicitly), enforce `<= max_images_per_turn`, fail fast if images supplied on text-only model or `Vision: OFF`.
    - Register attachments in `self._vision_image_ledger`, attach compact metadata list `"attachments"` (zero base64!) to `self.messages[-1]` and `transcript.jsonl`.
    - Pass `vision=eff_vision`, `images=[a.to_rpc_image() for a in turn_atts]`, `image_metadata=[a.to_history_record(self.turn_count).to_dict() for a in turn_atts]`, `vision_detail_tier=self.vision_detail_tier`, `active_image_budget=self.active_image_budget`, `image_ledger=self._vision_image_ledger`, `active_engine=self.active_engine` into `eff_run_omp_turn(...)` (inspecting `eff_run_omp_turn` signature so mock functions accepting only legacy args still receive `"vision"` or kwargs cleanly without `TypeError`).
  - `invoke_subagent()` (`L7589`): propagate `enable_vision` / `warm_vision_enabled` / `vision_detail_tier` from parent session to child session.
  - `clear_conversation()` (`L2737`): clear `self.pending_attachments`, reset `self._vision_image_ledger`, call `prune_vision_cache(self.vision_cache_dir, clear_all=True)`, keep warm GPU intact.
  - `resume_conversation()` (`L2409`) & `save_state()` (`L2036`): persist & restore `vision_detail_tier`, `active_image_budget`, `image_history_index`; safely handle attachment metadata/stubs when building fallback history (`L7279`) and titles (`L2048, L2515`).
  - `_build_omp_capability_addendum()` (`L6558`): append concise live Vision capabilities line (`Vision: ON/OFF`, active detail tier, `read` tool returns native normalized images, re-reading an image path upgrades detail to `high` `1568 px`, evicted images can be re-read by path).

### Module 7: `platodoom/repl.py`
- `render_session_banner()` (`L989`): add `_field("Vision:    ", ...)` using `session.get_effective_vision_state()` + `session.vision_detail_tier` matching `render_compact_top_left_welcome()` and `/status` `100%`.
- `render_compact_top_left_welcome()` (`L1447`): show truthful `Vision: ON (<tier>)` / `Vision: OFF (text-only)` via `session.get_effective_vision_state()`.
- `run_interactive_repl()` (`L1991`):
  - Wire `on_ctrl_v`, `on_paste`, `on_tab`, and `get_header_lines` into `_read_repl_line()`.
  - Intercept `/vision`, `/attach`, `/detach` (printing refreshed status/badges cleanly).
  - Fix `/model` (`L2324, L2388`): pass `allow_vision_reload=True` to `will_model_switch_require_boot_or_reload(target_tok, allow_vision_reload=True)` so re-selecting the active solo vision-capable model prompts `Vision? [y/N]:` instead of suppressing it!
  - Pre-turn attachment + `@mention` pipeline: parse mentions, normalize new image mentions, merge `session.pending_attachments`, fail fast `< 100 ms` on errors or `> max_images_per_turn`, run `< 100 ms` Vision-Mode Guardrail (text-only immediate reject OR interactive 3-option Vision-OFF recovery prompt), clear `session.pending_attachments` on send, pass `images=turn_images` into `session.run_turn(...)`.
  - Cold-boot fallback inside REPL: if `session.endpoint_url is None` and `session.enable_vision is None` and `should_prompt_preboot_vision(...)` is `True` right before first turn boot, prompt `Vision? [y/N]:`.

### Module 8: `scripts/omp_qwen_adapter.py`
- `resolve_omp_model_registration(..., image_count_budget: Optional[int] = None)` (`L1181`):
  - When `live_vision=True`: include `"imageCountBudget": int(image_count_budget) if (image_count_budget and int(image_count_budget) > 0) else 4` in returned registration dict (already whitelisted in `OMP_MODEL_YML_ALLOWED_KEYS`).
- `OmpRpcSession` (`L3769`):
  - Add instance attribute `self._vision_proxy: Optional[LocalVisionTransportProxy] = None`.
  - Include `"vision": bool("image" in active_reg.get("input", []))` and `"active_image_budget": int(active_image_budget)` in `compute_fingerprint()` (`L4280`), keeping `"endpoint_url": norm_url` (real upstream URL, not proxy ephemeral port!).
  - When `live_vision=True`: ensure `self._vision_proxy` is started targeting `norm_url` with `api_key`, `vision_enabled=True`, `detail_tier=vision_detail_tier`, `active_image_budget=active_image_budget`, `image_ledger=image_ledger`, `engine=live_engine_name`; pass `proxy_url` to `sync_omp_models_yml()` and register `imageCountBudget = max(32, active_image_budget * 4)` in `models.yml` so our proxy performs rich stub eviction!
  - On reused worker (`not need_spawn`): update `self._vision_proxy.update_policy(detail_tier=vision_detail_tier, active_image_budget=active_image_budget)` live in `0 ms`!
  - In `_run_turn_locked()` (`L4656`): accept `images`, `vision_detail_tier`, `active_image_budget`, `image_ledger`, `active_engine`; send `{"id": rpc_prompt_req_id, "type": "prompt", "message": eff_prompt, **({"images": list(images)} if images else {})}`.
  - In `_close_locked()`: deterministically call `self._vision_proxy.close()` and set `self._vision_proxy = None`.
- `run_omp_turn()` (`L5094`):
  - Accept optional kwargs `images`, `image_metadata`, `vision_detail_tier`, `active_image_budget`, `image_ledger`, `active_engine` (in addition to existing `vision`).
  - Force `attempt_use_rpc = True` whenever `images` is non-empty (so Plan mode and `-p` one-shot send structured RPC `images` frames!).
  - In non-persistent `_execute_omp_attempt()`: start a scoped `LocalVisionTransportProxy` when `live_vision=True` (closed deterministically in `finally:`), and include `"images": list(images)` on the RPC `prompt` frame (`L5746`).
  - Verify `_sanitize_omp_session_jsonl_after_cancel()` preserves valid multimodal JSONL entries when cancelling mid-turn via `Esc`.

### Module 9: `curation/colab_server.py`
- `select_colab_engine_and_artifact()` (`L734`) & `_eval_gguf_artifact()` (`L970`):
  - If `enable_vision` and `modality != "image"` and not vision-capable (`entry.get("supports_vision") or entry.get("vision_capable") or is_qwen4 or qwen3_5`): return `ok=False, code="vision_unsupported_model", http_status=400`.
  - In `_eval_gguf_artifact()`: if `enable_vision` and `not (mmproj_file or ga.get("mmproj_filename"))`: return `False, "missing_mmproj", "...missing mmproj*.gguf..."`. When explicit `llama.cpp` fails due to `missing_mmproj`, return `http_status=400, code="missing_mmproj"`.
- `_verify_checkpoint_files_fast()` (`L1448`): add `require_preprocessor_config: bool = False`; when `True` on vLLM checkpoint dir, require non-empty `preprocessor_config.json`.
- `stage_checkpoint_to_disk()` (`L1733`):
  - Set `require_preprocessor_config = bool(engine == "vllm" and enable_vision)` and pass it alongside `require_mmproj` to ALL `_verify_checkpoint_files_fast()` calls (`local`, `target_dir`, `gdrive`, `gcs`, `final`).
  - Fix `L1850`: when `engine == "llama.cpp"` and `enable_vision=True` and exact `gguf_file` is used without explicit `mmproj_file`, fetch `*mmproj*.gguf` via `snapshot_download` so wildcard `mmproj` is never skipped.
  - When `gdrive` has valid text-only GGUF (`entry` exists, `mmproj` missing) under `enable_vision=True`, do NOT return the incomplete Drive dir as valid — fetch missing `mmproj` cleanly.
- `build_llama_server_args()` (`L3054`): resolve relative `mmproj_path` against `(ckpt_p.parent if ckpt_p.is_file() else ckpt_p)` before checking `.is_file()`.
- `_spawn_for_selection()` (`L5683`): forward `"mmproj_path": selection.get("mmproj_path") or selection.get("mmproj_filename")` to `_llama_spawner`.
- `load_model_stack()` (`L6131`):
  - Support per-slot `slot_vision = item_d.get("enable_vision", item_d.get("vision"))` falling back to global `eff_vision`.
  - Pass `vision=bool(e_slot.vision)` into `LoadedModelSlot(...)` (`L6308`)!
- `_normalize_chat_messages_roles_and_content()` (`L4346`):
  - Fix `L4408`: preserve structured list content on `role == "tool"` when it contains multimodal parts (`image_url`/`image`/`input_image`/`text`) instead of `json.dumps()`.
  - Add idempotent `llama.cpp` multi-image separator insertion (`Image N (image_N):`) whenever `eff_engine == "llama.cpp"` and a message contains `>= 2` live `image_url` parts not already preceded by an `Image N (` text label.
- `handle_chat_completion()` (`L6402`) & `_handle_sse_streaming_chat_completion()` (`L6490`):
  - Add `_payload_contains_images(payload)` check: if `True` and `not slot.vision`, fail fast with HTTP `400` (`_UpstreamHTTPStatusError(400, {"error": {"code": "vision_disabled", "message": ...}})`).
- Live Multimodal Warmup Probe:
  - Add `_make_probe_png_data_url()` and `_verify_slot_multimodal_readiness(slot_host, slot_port, slot_alias, engine)` inside `colab_server.py`.
  - Run during `switch_model()` when `active_slot.vision is True` and `is_subprocess_engine` and `not is_custom_spawner`, and during Cell 4 startup warmup (`_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` `L7215`) whenever `_primary_slot_c4.vision is True`.

### Module 10: `scripts/provision_colab_serving.py`
- Cell 2 (`_build_cell2_hardware_code` `L3079`):
  - Read `_c2_enable_vision = str(os.environ.get('SANDCASTLE_VLLM_ENABLE_VISION') or os.environ.get('SANDCASTLE_VLLM_ENABLE_VLM') or '').strip().lower() in ('1', 'true', 'yes', 'on')`.
  - Reject non-vision models when `_c2_enable_vision=True`.
  - Require non-empty `mmproj_filename` in `_c2_gguf_fits()` when `_c2_enable_vision=True` (so `qwen4-obliteratus-35b` on `A100` skips projector-less GGUF and selects `vLLM MXFP4_ONLINE`).
- Cell 3 (`_build_cell3_dual_source_code` `L2057`):
  - Extend `_verify_colab_checkpoint_fast(..., require_vision: bool = False)` to require `mm_entry is not None` for `llama.cpp` AND non-empty `preprocessor_config.json` for `vllm` when `require_vision=True`.
  - In `download_model_for_colab_cell3(..., enable_vision: Optional[bool] = None)`:
    - Compute `want_vis` from explicit `enable_vision` parameter or `SANDCASTLE_VLLM_ENABLE_VISION`.
    - Pass `require_vision=want_vis` to ALL `_verify_colab_checkpoint_fast()` checks (local path, Google Drive cache, `/content/models` cache, GCS, and post-download).
    - **Text-only Drive cache -> Vision-ON fast upgrade:** If Google Drive holds the valid GGUF (`entry is not None`) without `mmproj` under `want_vis=True`, download ONLY the missing `mmproj` (`mmproj_file` or `*mmproj*.gguf`) into `local_dir` (saving 20+ GiB GGUF redownload!) and set `ACTIVE_MMPROJ_PATH` to that verified file!
    - When downloading `llama.cpp` under `want_vis=True`: include `mmproj_file` if specified, else `*mmproj*.gguf` + `**/*mmproj*.gguf` fallback; fail fast if `mm_entry is None` after download.
  - Fix multi-model stack staging loop (`L2346-2375`): forward `gguf_file`, `gguf_pattern`, `mmproj_file`, and per-slot `enable_vision`, recording resolved `mmproj_file` and `enable_vision` into `STAGED_STACK_MODELS`.
- Forward `enable_vision` and `engine_preference` in `_build_headless_drive_notebook_bytes()` (`L3654-3708`), `_attempt_inplace_endpoint_model_switch()` (`L6833`), and `main()` (`L7975`).

### Module 11: `curation/api_client.py`
- Forward `engine_preference` and `enable_vision` at `L604` (`route_gpu_for_model_count`).
- Extend `probe_colab_qwen_endpoint(..., verify_vision_inference: bool = False)` (`L1508, L1960`): when `verify_vision_inference=True` (or `verify_inference=True` and target model reports `vision=True`), send a tiny `32×32` PNG `image_url` probe to `/v1/chat/completions`, verify HTTP `200` + non-empty assistant output, and include `"vision_inference_verified": True` (or fail fast with `online=False, vision_inference_verified=False`).

### Module 12: `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `scripts/postinstall.mjs`
- Regenerate static Cells 1–6 of `notebooks/serve_sandcastle_vllm.ipynb` cleanly from updated `provision_colab_serving.py` + `colab_server.py` (line-split `source` lists, exact live `export_colab_catalog_payload()`, zero embedded secrets, all 6 cells `ast.parse()`-clean).
- Sync `RUNTIME_BUNDLE_MANIFEST` (`95` entries including `"platodoom/vision.py"`) identically across `platodoom/bundle.py`, `bin/platodoom.mjs`, and `tests/test_fs015_local_control_plane.py:129`; mirror `"vision"` config schema in `bin/platodoom.mjs` `defaultCfg` and add `cache/vision` dir creation; add `PIL` check to `scripts/postinstall.mjs`.

---

## 6. Dependency Graph & Execution DAG

```mermaid
flowchart LR
    P1["Stage A: Core Foundations<br/>1. platodoom/config.py (vision schema + cache dir)<br/>2. platodoom/vision.py (media, sips/Pillow, clipboard,<br/>   @mentions, DnD, ledger, LocalVisionTransportProxy)<br/>3. platodoom/catalog.py (vision-aware router + mmproj gate)"]

    P2A["Stage B1 (Parallel): Harness & Proxy<br/>scripts/omp_qwen_adapter.py<br/>(imageCountBudget, RPC images,<br/>fingerprint, proxy lifecycle)"]
    P2B["Stage B2 (Parallel): Serving & Probes<br/>1. curation/colab_server.py<br/>2. scripts/provision_colab_serving.py<br/>3. curation/api_client.py"]
    P2C["Stage B3 (Parallel): TTY Primitives<br/>platodoom/terminal_ui.py<br/>(Ctrl+V, Tab, on_paste, badge header)"]

    P3["Stage C: Session Control Plane<br/>platodoom/session.py<br/>(/vision, /attach, /detach, set_vision_mode,<br/>run_turn vision+images, clear/resume, subagent)"]

    P4["Stage D: CLI & Interactive REPL UX<br/>1. platodoom/repl.py (badges, paste, guardrail, /model reselect, banner)<br/>2. platodoom/cli.py (-i/--image, @img, startup Vision?, pre-boot gate)"]

    P5["Stage E: Parity & Bundle Sync<br/>1. notebooks/serve_sandcastle_vllm.ipynb (sync Cells 1-6)<br/>2. platodoom/bundle.py + bin/platodoom.mjs + scripts/postinstall.mjs<br/>3. Reconcile affected test assertions"]

    P6["Stage F: Runtime-Reality Verification (V-1..V-11)<br/>Retina sips/Pillow · EXIF/GIF/alpha/HEIC/magic-bytes ·<br/>POSIX PTY REPL · Loopback /v1/chat/completions server ·<br/>Full existing unittest suite"]

    P1 --> P2A
    P1 --> P2B
    P1 --> P2C
    P2A --> P3
    P2B --> P3
    P3 --> P4
    P2C --> P4
    P2B --> P5
    P4 --> P5
    P5 --> P6
```

### Sequential vs. Parallel Execution Rules for `architecture-implementer`
- **Sequential Gate 1 (Stage A):** Implement `platodoom/config.py`, `platodoom/vision.py`, and `platodoom/catalog.py` first — every downstream module imports their exact types, constants, and routing contracts.
- **Independent Workstreams (Stage B1 / B2 / B3):** `scripts/omp_qwen_adapter.py`, the serving stack (`colab_server.py` + `provision_colab_serving.py` + `api_client.py`), and `platodoom/terminal_ui.py` have zero mutual import cycles and can be written & unit-tested independently once Stage A is complete.
- **Sequential Gate 2 (Stage C -> Stage D):** `platodoom/session.py` integrates Stage A + B1 + B2; `platodoom/repl.py` and `platodoom/cli.py` then wire Stage B3 + C together cleanly.
- **Sequential Gate 3 (Stage E):** Sync `notebooks/serve_sandcastle_vllm.ipynb` strictly AFTER `catalog.py`, `colab_server.py`, and `provision_colab_serving.py` stabilize; sync `RUNTIME_BUNDLE_MANIFEST` (`95` entries) across `bundle.py`, `bin/platodoom.mjs`, and `tests/test_fs015_local_control_plane.py`.
- **Sequential Gate 4 (Stage F):** Execute full live runtime verification (Section 7) and existing regression tests before finishing.

---

## 7. Runtime-Reality Verification Plan (`{correct required outputs}` V-1..V-11)

All tests MUST execute in isolated `tempfile.TemporaryDirectory()` homes (`PLATODOOM_HOME`, `PLATODOOM_CONFIG_DIR`, `PLATODOOM_RESPONSE_CACHE=0`), leaving zero mutations to `~/.platodoom/`, `~/.rsi/`, or `/Users/diesel/desktop/mycastle` and zero lingering background processes or open sockets.

| Acceptance ID | Concrete Runtime Verification Suite (`tests/test_fs025_multimodal_vision.py`) |
|---|---|
| **V-1** | Interactive TTY startup on `qwen3.8-27b` (no warm GPU, no `--vision`/`--no-vision`) prompts `Vision? [y/N]:`; answering `y` sets `enable_vision=True`, verifies live multimodal PNG probe against loopback server, reports `Vision: ON` identically in `render_session_banner()`, `render_compact_top_left_welcome()`, `/status`, `/vision`, and registers `input: ["text", "image"]` in `models.yml`. Warm GPU adoption inherits live state without prompting; `--vision` against text-only warm GPU exits `1` with `"text-only"` diagnostic. |
| **V-2** | Start `Vision: OFF` on `qwen3.8-27b` against loopback server -> `/vision on` reloads slot, runs PNG readiness probe, transitions to `Vision: ON` -> `/vision off` transitions back to `Vision: OFF (text-only)` -> `/model qwen3.8-27b` (active model re-selection) prompts `Vision? [y/N]:` and reloads cleanly when toggled (`y`). |
| **V-3** | Real POSIX PTY (`pty.openpty()`) + Retina `2880×1800` fixture tests for all 3 AGY paths: (a) `@path/to/img.png` (+ `@` Tab completion), (b) bracketed drag-and-drop with spaces/quotes/Unicode/`file://` URI, (c) `Ctrl+V` (`0x16`) and empty bracketed `Cmd+V` clipboard capture (`<= 500 ms`, mocked/real `osascript` + real temp PNG). Verify compact badges `[Image #1: ...]`, normalization `<= 300 ms`, structured `image_url` data URI `<= 250 KiB` b64 at `medium`, and real visual content roundtrip via loopback `/v1/chat/completions`. |
| **V-4** | Real `2880×1800` Retina image normalized via BOTH Pillow (when available) AND native macOS `/usr/bin/sips` fallback across `low` (`<= 672 px`, `<= 100 KiB` b64), `medium` (`<= 1120 px`, `<= 250 KiB` b64), `high` (`<= 1568 px`, `<= 500 KiB` b64), plus small `300×200` never-upscale assertion, EXIF orientation-6 rotation test, RGBA alpha-channel PNG/JPEG compositing test, 2-frame animated GIF Frame-0 extraction test, and HEIC normalization test (if `sips` supports creating/reading HEIC fixture). |
| **V-5** | Real loopback OpenAI-compatible server returning a `read` tool call for `./ui_check.png`, executed through live `omp` + `LocalVisionTransportProxy`: verify tool result delivers a structured `image_url` block (zero base64-in-text), respects active `/vision detail low|medium|high`, and auto-upgrades repeat `read` of `./ui_check.png` to `high` (`1568 px`). |
| **V-6** | 6-turn live loopback multimodal session attaching 6 distinct Retina images under default `active_image_budget=4`: inspect exact JSON received by loopback server on Turns 5 & 6 — assert strictly `<= 4` `image_url` blocks, total image b64 `<= 2.0 MiB`, exact FS-025 eviction stubs (`[Image previously inspected and evicted from active pixel buffer: ... path: ...]`) for Turns 1–2, `100%` of assistant prior observations preserved, and `messages.json`/`session.json` retain full metadata with zero raw base64 bloat. Also test `Esc` cancel, `/clear` (clears pending attachments & temp cache, keeps warm GPU), and `/resume` (loads cleanly after temp clipboard files are deleted). |
| **V-7** | Submit 3 distinct images in a single turn against `engine="llama.cpp"` (both via `LocalVisionTransportProxy` and directly against `curation/colab_server.py:_normalize_chat_messages_roles_and_content` including multi-image tool results): assert `Image 1 (<f1>):`, `Image 2 (<f2>):`, `Image 3 (<f3>):` text parts precede each `image_url` block, with zero double-labeling when both proxy and supervisor run. Also verify `role: "tool"` multimodal array is NOT mangled by `json.dumps()`. |
| **V-8** | Interactive PTY test attaching image while `Vision: OFF` on `qwen3.8-27b` intercepts in `< 100 ms` and exercises all 3 options (enable & send / cancel keeping attachments / text-only); `-p` / `--json` / non-TTY with `--image` while `Vision: OFF` fails fast `< 1.0 s` exit `1`; text-only `qwen-14b` with `--image` or `--vision` fails fast `< 1.0 s` listing all 8 vision-capable catalog models. |
| **V-9** | Stage/cache a text-only GGUF directory (missing `mmproj*.gguf`) and a text-only vLLM directory (missing `preprocessor_config.json`) in temp local & Drive cache dirs -> run Cell 3 (`download_model_for_colab_cell3`) and `colab_server.py:stage_checkpoint_to_disk` with `enable_vision=True` -> assert incomplete text-only cache is detected, missing `mmproj*.gguf` / `preprocessor_config.json` is fetched cleanly, and `build_llama_server_args` / `build_vllm_serve_args` succeed with relative/absolute `mmproj`. Also test multi-model stack per-slot `enable_vision` + `mmproj_file` + `LoadedModelSlot.vision=True`! |
| **V-10** | Matrix test across **all 8 vision-capable catalog models** (`select_engine_and_artifact`, `select_colab_engine_and_artifact`, and Cell 2 router): specifically assert `qwen4-obliteratus-35b` on `A100` + `enable_vision=True` routes `auto` -> `vllm MXFP4_ONLINE` (never projector-less GGUF), rejects `--engine llama.cpp --vision` locally in `< 1.0 s` (`code="missing_mmproj"`), preserves `enable_vision=False` -> `llama.cpp Q4_K_M`, and preserves `T4`/`A100` `llama.cpp` hybrid Vision for `qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-cyberfrost-35b`. |
| **V-11** | Magic-byte fail-fast (`< 100 ms`) on text file renamed `.png`, `0`-byte `.png`, truncated PNG, nonexistent `@missing.png`, `> 50 MiB` sparse file, `.pdf`, `.svg`, `.mp4`; verify `user@example.com`, `@poteto`, `@dataclass`, and plain-text bracketed `Cmd+V` paste trigger `0` image attachments and `0` errors. |
| **Regression Parity** | Run existing affected suites cleanly: `tests/test_fs015_local_control_plane.py` (with `95`-entry bundle parity + zero `FORBIDDEN_SYMBOLS`), `tests/test_qwen4_cli_session_vision.py` (with `L282` reconciled to V-1), `tests/test_fs015_colab_dual_engine.py`, `tests/test_qwen4_catalog_and_colab_serving.py`, and `tests/test_fs024_terminal_ux_and_routing.py`. |

