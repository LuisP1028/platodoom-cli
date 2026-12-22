# Refined Specification (Auto-Bridged Stage 1 for Run `20261222T224552-291-vwtw`)

## Active FS-025 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261222T224552-291-vwtw/codebase-map.md`).
- **Stage 2 Active Planner ONLY:** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261222T224552-291-vwtw/architecture-and-dag.md`) across all sections of `functional_specification_025.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY:** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns implementation, `RUNTIME_BUNDLE_MANIFEST` sync, and isolated Retina/PTY/loopback multimodal verification).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261222T224552-291-vwtw` for human/independent verification before merging.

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

## Seed Specification (`functional_specification_025.md`)
# Functional Specification 025: End-to-End AGY-Style Multimodal Vision Context, Attachment UX & Serving Contract for `platodoom-cli`

**Document ID:** `functional_specification_025`  
**Status:** Implementation-Free Functional Requirements Specification (`DO NOT CODE YET` — Zero Code Syntax, Internal Scaffolding, or Edit Recipes)  
**Target Repository:** `/Users/diesel/desktop/platodoom-cli`  
**Supersedes / Refines:** Issue #6 (§2.6 — System-Wide Vision Mode Non-Functional Across All Models) of [functional_specification_024.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_024.md)  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary & Scope Boundaries

### 1.1 Purpose
This specification defines the complete, end-to-end desired `{functionality}`, user-facing interaction contract, multimodal context lifecycle, operational/performance budgets, edge cases, and objectively measurable `{correct required outputs}` required to make multimodal Vision work reliably across all vision-capable models in `platodoom-cli`.

It refines **Issue #6** of [functional_specification_024.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_024.md) by modeling visual file attachment and context handling directly after **Google Antigravity (`agy` / AGY)** and industry best practices for multimodal coding agents (resolution-aware active vision, strict context-window hygiene, and visual verification loops) while remaining grounded in `platodoom-cli`'s real physical transport constraints (Colab `vLLM` and `llama.cpp` served over ngrok via OpenAI-compatible `/v1/chat/completions`).

### 1.2 Strict Scope & Prohibitions
- **In Scope:** End-to-end multimodal Vision across CLI launch, interactive REPL attachment/paste/mention UX, image normalization and detail tiers, multi-turn image context lifecycle/eviction, agent tool-based visual reads, Vision-mode guardrails, pre-boot artifact/cache verification, and live serving readiness across all advertised vision-capable models.
- **Cross-Specification Alignment:** Issues #1–#5 and #7–#9 remain governed by [functional_specification_024.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_024.md). Note the direct operational dependency on Spec 024 Issue #7: single-model `llama.cpp` hybrid Vision runs on `T4` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`) and `A100-40GB` (`qwen-122b-moe`) MUST NOT be blocked by legacy `vLLM`-only client VRAM gates.
- **No Implementation Prescriptions (`DO NOT CODE YET`):** Beyond the operator-mandated verbatim reference sections in §2 below and external CLI/protocol interfaces, this document strictly omits code syntax, internal helper design, internal variable names, and source-file edit recipes.

---

## 2. Authoritative Design Blueprint & Platform Realities (Operator-Approved Verbatim Directives)

The following two sections are preserved **VERBATIM** by explicit operator directive as governing architectural requirements for Issue #6:

### 3. The 5 Plain-English Principles They All Agree On

Putting AGY + DeepMind + Matt Pocock + Lauren Tan together gives a very clear blueprint for **Issue #6**:

1. **Effortless Attachment UX (Mimicking AGY):**
   Support all three natural terminal ways of giving an agent an image:
   - **`@path/to/image.png`** mentions (autocomplete / file reference),
   - **Drag-and-drop** a file directly into the terminal prompt,
   - **Clipboard paste (`Ctrl+V` / `Cmd+V`)** of screenshots, displayed cleanly as a compact attachment tag (e.g., `[Image #1: screenshot.png]`).
2. **Pre-Send Resize & Detail Tiers (Never Send Raw 4K Bloat):**
   A Retina macOS screenshot can easily be 5–10 MB. Before sending pixels to the model, normalize/resize images to a sensible target resolution (with an optional high-detail mode for tiny text/diagrams). This keeps upload latency fast and prevents blowing through vision tokens.
3. **Strict Structured Multimodal Transport (Never Text Fallback):**
   The image must enter the model's vision encoder as a true image block—both when attached by the user on a turn **and** when the agent opens a local image itself via its file-reading tool. If the active model or backend cannot process images, **fail fast with a clear message** instead of silently dropping the image or sending raw base64 text.
4. **Stop the Multi-Turn "Re-Send Tax" (Image Context Lifecycle):**
   This is the #1 hidden trap in coding agents. If you attach 3 screenshots over a 20-turn debugging session and keep all 3 raw images in history forever, you re-upload and re-process those images 20 times. The clean solution is:
   - Keep `@file` references lightweight until actually inspected (or attach only for the active turn), and
   - Enforce an **active image budget / eviction policy**—keeping the most recent image(s) live in pixels while replacing stale images from much earlier turns with a tiny text stub (e.g., `[Image previously inspected: error.png]`), while preserving everything the model already wrote about them.
5. **Seamless Vision-Mode Guardrails:**
   If you attach/paste an image while the session is currently in `Vision: OFF (text-only)`, the CLI should catch it immediately—telling you Vision is off (and offering to switch Vision ON cleanly, or telling you right away if the current model doesn't support Vision) rather than silently ignoring the picture.

---

### 4. One Practical Reality Specific to `platodoom-cli`

Looking at how `platodoom-cli` is actually built under the hood ([omp_qwen_adapter.py](file:///Users/diesel/desktop/platodoom-cli/scripts/omp_qwen_adapter.py) and [catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py)), two physical realities make these patterns **even more important** here than with a cloud API like Gemini:

- **Good news:** Your underlying `omp` harness *already* understands `@image.png` file attachments, multimodal capability flags (`input: ["text", "image"]`), and image count budgets (`imageCountBudget`), and Qwen's chat template already supports vision tokens in both user messages and tool responses.
- **Physical constraint to respect:** Unlike Gemini's cloud Files API (where you upload an image once and pass a tiny link), Colab `vLLM` and `llama.cpp` over ngrok take inline base64 data URLs on `/v1/chat/completions`. That means **resizing before upload** and **evicting stale images from old turns** aren't just nice-to-haves—they are what prevent slow ngrok uploads, VRAM KV-cache spikes, and Qwen context overflows. Also, `llama.cpp` has a known quirk where placing multiple images back-to-back without text between them can cause frame-merging/undercounting, so labeling each attached image with a short text separator (e.g., `Image 1 (filename.png):`) avoids that cleanly.

---

## 3. Detailed Functional Specification (`{functionality}` & State Transitions)

### 3.1 Vision Lifecycle, Activation & Truthful Mode Reporting

1. **Initial Startup Activation (Interactive & CLI):**
   - When launching `platodoom` interactively in a TTY against a vision-capable model (and neither `--vision` nor `--no-vision` was passed on the command line, and no warm GPU is already being adopted as-is), the CLI MUST ask `Vision? [y/N]:` before booting a fresh Colab serving slot (defaulting to `N` on empty Enter to preserve fast text-only startup when vision is not needed).
   - Passing `--vision` at launch MUST explicitly request multimodal serving (loading vision weights/projector and omitting `--language-model-only`); passing `--no-vision` MUST skip the prompt and boot text-only.
   - If adopting an already-running warm GPU (Spec 024 Issue #2), startup MUST faithfully inherit and display the warm endpoint's verified live Vision state (`Vision: ON` or `Vision: OFF (text-only)`) unless the operator explicitly passed `--vision` against a text-only warm endpoint (which MUST surface an explicit mismatch diagnostic or offer a clean reload/fresh-GPU option—never silently display `Vision: ON` over a text-only server).
2. **Mid-Session Vision Toggling Without Changing Models:**
   - The REPL MUST provide a first-class `/vision` command supporting:
     - `/vision` — displays current live Vision state (`ON` / `OFF`), active detail tier (`low` / `medium` / `high`), active image count budget, and whether the active model supports Vision.
     - `/vision on` — enables Vision on the currently active model (reloading/switching the serving slot cleanly with multimodal support enabled and verifying multimodal readiness before reporting `Vision: ON`).
     - `/vision off` — disables Vision on the currently active model (reloading in text-only mode if desired, clearing pending image attachments, and reporting `Vision: OFF (text-only)`).
     - `/vision detail <low|medium|high>` — sets the session's default image normalization tier for subsequent image attachments and agent visual file reads.
   - Additionally, invoking `/model` and re-selecting the **currently active** vision-capable model MUST NOT suppress the `Vision? [y/N]:` prompt; selecting a different Vision state than the currently running slot MUST cleanly reload that slot with the requested Vision setting.
3. **Single Source of Truth Across UI & Agent Harness:**
   - The welcome banner, `/status`, `/vision`, and the agent harness's registered input modalities (`["text", "image"]` vs `["text"]`) MUST always agree `100%` with the live serving endpoint's verified capability.
   - Session Vision state MUST be propagated explicitly into the agent harness on every turn—never left to opportunistic metadata guesses that silently downgrade a Vision-ON session to text-only.

---

### 3.2 AGY-Style Visual Attachment & Reference UX (Dual-Path Model)

`platodoom-cli` MUST mirror AGY's separation between **user input ergonomics** and **context injection**, supporting two complementary paths:

#### Path A — Direct Visual Attachments (Immediate Turn Context)
1. **Clipboard Image Paste (`Ctrl+V` / `Cmd+V`):**
   - When the user presses the terminal paste shortcut in the interactive REPL while the OS clipboard holds image data (e.g., macOS screenshot copied via `Cmd+Ctrl+Shift+4` or copied from a browser/image viewer), `platodoom` MUST detect the image payload, save it to a clean session-scoped temporary attachment directory, normalize it under the active detail tier, and queue it on the pending turn.
   - The REPL MUST display a compact, legible inline attachment badge (for example, `[Image #1: clipboard_001.png · 1120×700 · medium]`) rather than echoing binary bytes or breaking the prompt buffer.
   - Normal text clipboard paste MUST continue working untouched whenever the clipboard contains text rather than an image.
2. **Terminal Drag-and-Drop:**
   - When the user drags one or more local image files into the interactive terminal prompt, the terminal inserts escaped/quoted path text (or `file://` URIs). `platodoom` MUST recognize valid local paths pointing to supported image formats, unescape them cleanly (handling spaces, quotes, Unicode, and `file://` prefixes), register them as tracked image attachments with compact attachment badges, and avoid leaving broken unparsed shell-escaped clutter as the only input.
3. **Direct CLI / One-Shot & Slash Attachment:**
   - One-shot and startup invocations MUST support attaching images directly via `@<path/to/image>` positional references (mirroring `omp` / AGY) and/or an explicit repeatable CLI flag (`--image <path>` / `-i <path>`).
   - Inside the REPL, the user MUST also be able to attach or manage pending images explicitly via `/attach <path> [low|medium|high]` and clear/remove queued attachments before sending via `/detach [index|all]`.

#### Path B — `@file` Mentions & On-Demand Multimodal Inspection (Lightweight Reference)
1. **`@` Path Autocompletion & Structured Reference Binding:**
   - Typing `@` at the interactive REPL prompt MUST allow referencing workspace files and visual assets with path resolution (distinguishing real local paths from non-path `@` tokens such as email addresses or code decorators).
   - **Non-image files (`@spec.md`, `@module.py`):** Remain lightweight structured file-path pointers (never blindly dumping raw multi-thousand-line text files into Turn 0).
   - **Image files (`@mockup.png`, `@diagram.webp`, `@screenshot.jpg`):** Resolve to verified canonical local paths. When explicitly attached/mentioned by the user in a turn, `platodoom` binds the visual reference cleanly into the turn:
     - Either attaching the normalized image block immediately for that turn (when directly addressed/pasted/dropped/flagged), OR
     - Providing the exact canonical path reference so the agent can inspect it on demand via its multimodal file-reading tool at the needed detail tier (`low`, `medium`, or `high`).
2. **Supported Media Formats & Honest Boundaries:**
   - **Directly Supported Raster Images:** `PNG`, `JPEG`/`JPG`, `WebP`, `GIF` (first static frame extracted deterministically), `BMP`, `TIFF`, and macOS `HEIC`/`HEIF` (automatically normalized/transcoded to standard JPEG/PNG before wire transport).
   - **Magic-Byte Format Validation:** File type verification MUST inspect file headers/magic bytes, not file extensions alone, rejecting corrupted, empty, or mislabeled files locally before transport.
   - **Non-Raster / Multi-Page Visual Documents (`PDF`, `SVG`, Video):** Unless explicitly rasterized into bounded static image frames with explicit page/frame limits, referencing an unsupported binary media container MUST fail fast with a clear, actionable message explaining which visual formats are supported—never silently feeding raw binary bytes or empty stubs into the model.

---

### 3.3 Pre-Send Image Normalization, Detail Tiers & Wire Transport Contracts

1. **Three Explicit Detail Tiers (Aligned with AGY / DeepMind `media_resolution`):**
   Every image entering the model—whether from user attachment or agent tool read—MUST be normalized locally before base64 encoding according to the active (or per-image overridden) detail tier:
   - **`low`:** Maximum long edge **`672 px`** (ideal for quick layout classification, broad visual sanity checks, or multi-image overviews).
   - **`medium` (Default):** Maximum long edge **`1120 px`** (balanced default for UI screenshots, design mockups, photos, and general visual analysis).
   - **`high`:** Maximum long edge **`1568 px`** (for dense terminal stack traces, small UI text, code screenshots, fine-print diagrams, and data charts).
2. **Normalization Invariants:**
   - **Never Upscale:** Images whose native long edge is already `<=` the tier limit MUST retain their original pixel dimensions (aspect ratio strictly preserved).
   - **Orientation & Color Correctness:** EXIF orientation tags MUST be applied before resizing; non-sRGB profiles MUST normalize to sRGB; transparent alpha channels converted to JPEG MUST composite cleanly over a neutral background (never leaving uninitialized black corruption); lossless PNG MAY be retained when its encoded byte size stays within the tier's payload budget.
   - **Deterministic Environment Support:** Image normalization MUST work reliably out of the box in `platodoom`'s runtime environment (via installed imaging dependency or verified native OS image utility fallback on macOS). If no normalization backend is available on a given host, `platodoom` MUST fail fast with a concrete remediation command rather than crashing mid-turn with an unhandled import error or silently uploading raw multi-megabyte images.
3. **Structured Multimodal Wire Transport (Zero Text Fallback):**
   - All visual inputs MUST be transmitted as native OpenAI-compatible multimodal content parts (`image_url` data URIs or equivalent structured image blocks consumed natively by `vLLM` and `llama.cpp`), NEVER interpolated as raw base64 strings inside text messages.
   - **Multi-Image Text Separator Invariant (`llama.cpp` Safety):** Whenever `2` or more images are present in a single message or turn, each image block MUST be preceded by a brief, explicit text label identifying its ordinal and filename (e.g., `Image 1 (before.png):`, `Image 2 (after.png):`) so `llama.cpp`'s Qwen-VL pipeline never merges consecutive images into compressed super-frames or undercounts them.

---

### 3.4 Agentic Multimodal Tool Reads & Multi-Turn Image Context Lifecycle

1. **Native Multimodal Tool Results:**
   - When the agent independently inspects a local image file via its file-reading tool (e.g., checking a Playwright screenshot, a generated frame, or a user-referenced `@file`), the tool output MUST return a normalized native image block (tagged with filename, original vs. normalized dimensions, and detail tier) so the model visually sees the file rather than reading raw binary/base64 text.
   - Agent-triggered reads MUST support requesting higher detail (`high`) when an initial `low`/`medium` pass reveals fine print or dense UI text (supporting iterative "Think → Act → Observe" visual inspection).
2. **Active Image Budget & Stale-Turn Pixel Eviction (Eliminating the "Re-Send Tax"):**
   - Multi-turn agent sessions MUST enforce a bounded active-pixel window (default: **`4` live pixel images** in active outbound conversation history; configurable; single-turn hard default cap of **`6` images**).
   - When newer visual turns or tool-read images push total live images beyond the active budget, the oldest raw pixel/base64 blocks MUST be deterministically evicted from subsequent outbound model payloads and replaced with a compact, informative text stub—e.g.:
     `[Image previously inspected and evicted from active pixel buffer: screenshot_01.png (2880×1800 -> 1120×700, medium) — path: /abs/path/screenshot_01.png]`
   - **Zero Reasoning/Transcript Loss:** Eviction strips only stale raw pixel bytes from outbound requests. `100%` of the assistant's prior observations, reasoning, and text findings about those images MUST remain intact in conversation history, and full attachment metadata (including file path) MUST remain persisted on disk so the agent or user can re-inspect an evicted image on demand if referenced later.

---

### 3.5 Seamless Vision-Mode Guardrails

| Scenario | Required Observable Behavior (`{correct required outputs}`) |
|---|---|
| **User attaches/pastes/mentions an image while active model is vision-capable, but `Vision: OFF (text-only)` (Interactive TTY)** | Intercept immediately before submitting to the model. Inform the user clearly that Vision is currently OFF for `<model>`, and offer an immediate choice: **(1)** Enable Vision ON now (reload slot and send the turn with the image), **(2)** Cancel sending (keep prompt/attachments intact), or **(3)** Send text-only without the image. |
| **User passes `--image` / `@image.png` in non-interactive (`-p` / `--json` / non-TTY) mode while `Vision: OFF`** | Fail fast locally in `< 1.0 s` with non-zero exit code and an explicit diagnostic instructing `--vision` (or `/vision on`), with zero silent image stripping. |
| **User attaches/pastes/passes an image while active model is text-only (`qwen-14b`, `qwen-8b`, `qwen-4b`, `qwen-30b-moe`, etc.)** | Fail fast locally in `< 1.0 s` before any network request. Clearly state `<model>` is text-only and list vision-capable catalog models (e.g., `qwen3.8-27b`, `qwen-9b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`). |
| **User requests `--vision` on a text-only model or incompatible `(model, tier, engine)`** | Reject locally in `< 1.0 s` pre-boot with exact eligible engines/tiers (`0` Colab VM allocations, `0` multi-GiB downloads). |

---

### 3.6 End-to-End Serving, Artifact & Cache Verification Across All 8 Vision Models

To close every serving-layer gap cataloged in Spec 024 §2.6, Vision serving MUST satisfy the following invariants across **all 8 advertised vision-capable catalog models** (`qwen3.8-27b`, `qwen-9b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`):

1. **Vision-Aware Engine & Artifact Selection:**
   - Whenever Vision is enabled, dual-engine selection MUST ONLY consider artifacts whose multimodal components are verified present:
     - For `vLLM`: verified multimodal safetensors checkpoint containing vision tower weights and `preprocessor_config.json`.
     - For `llama.cpp`: verified non-null `mmproj*.gguf` multimodal projector matching the GGUF artifact.
   - **Concrete Catalog Truth (`qwen4-obliteratus-35b`):** Because all three currently declared GGUF artifacts for `qwen4-obliteratus-35b` lack an `mmproj*.gguf` projector (`mmproj_filename=None`), requesting Vision on `qwen4-obliteratus-35b` MUST NEVER select a projector-less GGUF and crash in Colab Cell 4. On tiers capable of running its vision-bearing `vLLM` path, selection MUST choose `vLLM`; on tiers where no vision-bearing artifact can physically fit (or if `--engine llama.cpp --vision` is explicitly forced without an `mmproj` artifact), `platodoom` MUST reject locally pre-boot in `< 1.0 s`.
2. **Cache Validation Parity (Text-Only Cache Followed by Vision-ON Launch):**
   - Colab local-disk and Google Drive fast cache checks MUST validate `mmproj*.gguf` presence (for `llama.cpp` Vision) and `preprocessor_config.json` presence (for `vLLM` Vision) whenever Vision is enabled.
   - If a model's text-only weights were previously cached without `mmproj*.gguf` (or without `preprocessor_config.json`), staging MUST detect the missing multimodal file and download/stage that missing component cleanly instead of declaring the cache valid and crashing in Cell 4.
3. **Multi-Model Stack Forwarding:**
   - Multi-model serving stacks MUST propagate per-slot Vision flags and `mmproj` artifact identifiers cleanly to staging and launch cells.
4. **Live Multimodal Readiness Verification:**
   - When booting or reloading a serving slot with Vision ON, readiness verification MUST confirm that the live endpoint genuinely accepts and processes a tiny multimodal image probe (not only text `/v1/models` health) and publishes truthful `vision: true` / `input_modalities: ["text", "image"]` metadata.
5. **Cross-Spec Eligibility Consistency (Spec 024 Issue #7):**
   - Single-model `llama.cpp` hybrid Vision paths that have verified `mmproj*.gguf` artifacts (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe` on `T4`; `qwen-122b-moe` on `A100-40GB`) MUST NOT be locally rejected by legacy `vLLM`-only VRAM checks.

---

## 4. Operational & Performance Budgets (Empirically Grounded)

All budgets below were verified against physical host measurements on the target macOS workspace (native `sips` resize benchmarks on `2880×1800` Retina inputs, native `osascript` clipboard latency probes, Qwen-VL `28 px`/`32 px` spatial patch math, and ngrok `/v1/chat/completions` base64 transport overhead):

| Operation / Resource | Mandatory Operational Budget | Empirical Grounding / Rationale |
|---|---|---|
| **Local Pre-Boot Incompatibility Rejection** | **`< 1.0 s`** (`0` Colab VM boots, `0` weight downloads, `0` Cell 4 crashes) | Pure local catalog + artifact metadata validation before any network/Colab provisioning. |
| **Clipboard Image Capture (macOS)** | **`<= 500 ms`** per paste | Measured native macOS `osascript` clipboard probe latency is **`~152 ms`** without requiring third-party `pngpaste`. |
| **Per-Image Local Resize & Normalization** | **`<= 300 ms`** per `2880×1800` Retina image | Measured native macOS `sips` downscale + JPEG encode latency is **`~86–122 ms`** across all three tiers (`low`/`medium`/`high`). |
| **Per-Image Outbound Base64 Payload & Visual Token Budget** | - **`low` (`<= 672 px`):** `<= 100 KiB` base64 (`~290–360` vision tokens)<br>- **`medium` (`<= 1120 px`, default):** `<= 250 KiB` base64 (`~770–1,000` vision tokens)<br>- **`high` (`<= 1568 px`):** `<= 500 KiB` base64 (`~1,500–2,000` vision tokens) | Measured on `2880×1800` synthetic test pattern: `low` = `38.7 KiB` b64, `medium` = `97.3 KiB` b64, `high` = `170.6 KiB` b64 (versus `4–11 MiB` b64 and `6,500–8,000+` tokens for an unresized Retina screenshot). |
| **Single Input File Safety Ceiling** | Reject raw input files **`> 50 MiB`** locally in `< 100 ms` | Prevents local memory exhaustion or multi-second stalls on corrupt/oversized media files. |
| **Active Pixel Budget & Eviction Cap** | Default **`<= 4` live pixel images** in active outbound context; hard default single-turn cap **`<= 6` images**; total outbound image base64 payload **`<= 2.0 MiB`** per request | Bounds ngrok upload latency, avoids HTTP payload rejection, keeps Qwen visual token overhead `<= ~4,000` tokens (`medium`) / `<= ~8,000` tokens (`high`), and prevents linear token/upload blowup over 20-turn coding loops. |
| **Vision Toggle / Mismatch Guardrail Feedback** | **`< 100 ms`** local interception and prompt display | Local state check runs before outbound request construction. |
| **Session Disk Hygiene** | Session temporary clipboard/normalized image files stored under a bounded session-scoped cache directory and cleaned/pruned cleanly on `/clear` or TTL expiry | Prevents unbounded accumulation of orphaned temporary screenshots on local disk. |

---

## 5. First-Principles Feasibility Verification & Physical Constraints

Before implementation begins, the following physical constraints are explicitly locked as verified realities:

1. **Why Inline Base64 Normalization + Eviction Is Mandatory Here:**
   - Sending an unresized `5 MiB` Retina macOS screenshot over Colab ngrok requires `~6.7 MiB` of base64 JSON per turn. Across a 15-turn coding session with 3 un-evicted screenshots, cumulative redundant upload traffic exceeds **`300 MiB`** and consumes **`~20,000–24,000` stale visual tokens on every single turn**—violating ngrok latency envelopes and degrading model reasoning well inside the session.
   - With `medium` normalization (`~100 KiB` b64) and a 4-image active eviction cap, worst-case per-turn visual upload stays **`<= 0.4–0.8 MiB`** (over **`25×` smaller**) and visual tokens stay bounded (`<= ~4,000` tokens).
2. **Why `Pillow`-Only Assumptions Are Fragile Without Verification:**
   - Empirical probing confirmed that while `requirements.txt` declares `Pillow>=10.0.0`, the active runtime virtualenv (`~/.platodoom/venv/bin/python`) did not have `Pillow` installed, and `pngpaste` was absent—whereas native macOS `osascript` and `sips` were present and met all latency targets (`~86–152 ms`). Therefore, runtime dependency verification or native OS fallback MUST be explicitly enforced so Vision attachment never breaks on a fresh/minimal macOS install.
3. **Why `qwen4-obliteratus-35b` on `A100-40GB` Cannot Serve GGUF Vision Today:**
   - Empirical inspection of the catalog confirmed all three declared `qwen4-obliteratus-35b` GGUF artifacts currently have `mmproj_filename=None`. Attempting `llama.cpp` Vision without a verified matching projector is physically impossible; failing fast locally in `< 1.0 s` (or routing to a verified vision-bearing `vLLM` path where VRAM permits) is the only honest behavior.

---

## 6. Exhaustive Edge Cases & Failure Modes

1. **Clipboard Contains Plain Text (Not Image):** Pressing `Ctrl+V` / `Cmd+V` MUST paste text normally into the prompt buffer without triggering image capture errors or latency spikes.
2. **Empty Clipboard or Headless / SSH Session Without Clipboard Access:** Attempting an image paste when the clipboard is empty or unreachable (e.g., remote SSH without X11/Wayland clipboard forwarding) MUST display a non-fatal inline hint (recommending `@path/to/image.png` or `/attach <path>`) and leave the prompt intact.
3. **Drag-and-Drop Paths With Special Characters:** Paths containing spaces (`My\ Screenshot\ 2026-12-22.png`), single/double quotes, parentheses, Unicode characters, or `file://` URI encoding (`%20`) MUST resolve cleanly to the real local file.
4. **Non-File `@` Tokens in Normal Prompts:** Typing email addresses (`alice@example.com`), social handles (`@poteto`), or Python/TS decorators (`@dataclass`) MUST NOT trigger missing-file `{errors}` or false image attachments.
5. **Corrupt, Zero-Byte, Missing, or Spoofed-Extension Files:** Passing a nonexistent path, a `0`-byte file, a truncated PNG, or a text/HTML file renamed to `.png` MUST fail fast locally (`< 100 ms`) via magic-byte/decode validation with an exact diagnostic naming the file and defect.
6. **Animated GIFs, Transparent PNGs, & EXIF-Rotated Mobile Photos (HEIC/JPEG):** Animated GIFs MUST deterministically extract Frame 0 (with a clear notice if animated); transparent PNGs MUST not render corrupted black alpha backgrounds; EXIF-rotated photos MUST arrive upright to the vision encoder.
7. **Multiple Images in One Turn on `llama.cpp` (`2..6` Images):** Every image MUST be separated by an explicit ordinal+filename text label so the model accurately distinguishes and counts every submitted image without frame-merging.
8. **Exceeding Single-Turn or Multi-Turn Image Limits:**
   - Submitting more than the single-turn cap (`> 6` images in one message) MUST fail fast locally with a clear limit message rather than overflowing request limits or crashing Colab.
   - Submitting a 5th image on a later turn (with active cap `4`) MUST deterministically evict the oldest live pixel image into a text stub while keeping the newest `4` live and preserving all prior assistant text observations.
9. **Interaction With `Esc` Interrupt (Spec 024 Issue #1):** Interrupting a Vision turn mid-reasoning MUST return cleanly to the prompt without leaving corrupt image/tool-call protocol state or losing conversational continuity on the follow-up turn.
10. **Interaction With `/clear` (Spec 024 Issue #5) & `/resume` (Spec 024 Issue #8):**
    - `/clear` MUST discard any queued unsent attachments, reset the active pixel window, wipe the viewport, and keep the live Vision-ON GPU endpoint attached with zero reprovisioning.
    - `/resume` on a past conversation that included images MUST load cleanly—displaying recorded image metadata/stubs and full text continuity without crashing if temporary clipboard files no longer exist on disk.
11. **Warm-GPU Vision Mismatch:** If a warm GPU is running `Vision: OFF (text-only)` and the user launches with `--vision` (or attaches an image), `platodoom` MUST surface the mismatch explicitly and never falsely show `Vision: ON` while hitting a text-only server.
12. **Previously Text-Only Cached Checkpoints:** Switching a model from text-only to Vision ON when its weights are already cached on Google Drive or Colab disk MUST detect missing `mmproj*.gguf` (for `llama.cpp`) or `preprocessor_config.json` (for `vLLM`), fetch the missing multimodal files, and boot cleanly with zero Cell 4 crash.
13. **Non-TTY / Piped / `--json` / Automated CI Execution:** Must never block waiting on interactive `Vision? [y/N]:` or Vision-OFF recovery prompts; all attachment, detail-tier, and Vision flags MUST behave deterministically with clean stdout/JSON and explicit exit codes.

---

## 7. Objectively Measurable `{correct required outputs}` Acceptance Matrix

| ID | Verification Scenario | Measurable `{correct required outputs}` |
|---|---|---|
| **V-1** | Launch `platodoom` interactively on a vision-capable model (e.g., `qwen3.8-27b`) with no warm GPU and no `--vision`/`--no-vision` flag. | CLI prompts `Vision? [y/N]:`; answering `y` boots with multimodal serving active, verifies a live multimodal image probe, displays `Vision: ON` consistently in banner + `/status` + `/vision`, and registers `["text", "image"]` in the agent harness. |
| **V-2** | Start a session in `Vision: OFF (text-only)` on `qwen3.8-27b`, then run `/vision on` (and separately re-select active model in `/model` choosing `Vision? [y/N]: y`). | Serving slot reloads cleanly with Vision enabled without requiring a switch to a different model; banner/status transitions truthfully to `Vision: ON`; subsequent image prompt succeeds with visually grounded answer. |
| **V-3** | Attach an image via all three AGY paths in the interactive REPL: **(a)** `@path/to/image.png`, **(b)** drag-and-drop path (with spaces), and **(c)** `Ctrl+V`/`Cmd+V` clipboard screenshot paste. | All three produce a clean compact attachment badge (e.g., `[Image #1: ...]`), normalize locally in `<= 300 ms` (`<= 500 ms` clipboard capture), send a structured multimodal `image_url` payload (`<= 250 KiB` b64 at default `medium`), and yield an accurate answer grounded in the exact visual contents (e.g., reading a unique string/color/shape present only in the image). |
| **V-4** | Switch detail tier via `/vision detail high` (and `low`) and inspect a dense small-text screenshot (`2880×1800` Retina capture). | Outbound image resizes deterministically to `<= 672 px` (`low`, `<= 100 KiB` b64) or `<= 1568 px` (`high`, `<= 500 KiB` b64) with zero raw 4K upload; `high` mode accurately reads fine text/stack-trace lines from the screenshot. |
| **V-5** | Have the agent inspect a local workspace image on its own via its file-reading tool (e.g., *"Inspect the screenshot saved at `./ui_check.png` and list any overlapping labels"*). | Tool returns a structured native image block (never raw base64 text); model responds accurately based on actual visual pixels of `./ui_check.png`. |
| **V-6** | Run a `6+` turn visual debugging conversation attaching a new distinct image on turns 1–6 under the default `4`-image active pixel budget. | Outbound requests on Turn 5 and Turn 6 contain strictly `<= 4` live pixel image blocks (`<= 2.0 MiB` total image b64); Turns 1–2 pixel payloads are replaced by deterministic eviction stubs while `100%` of the assistant's prior text findings remain in context and session history on disk retains full metadata. |
| **V-7** | Submit `3` distinct images in a single turn against a `llama.cpp` GGUF Vision model (e.g., `qwen3.8-27b` or `qwen4-cyberfrost-35b`). | Outbound payload inserts explicit ordinal+filename text separators before each image block; model accurately identifies and counts all `3` distinct images with `0` frame-merging/undercounting failures. |
| **V-8** | Attach/paste an image while running `Vision: OFF (text-only)` on a vision-capable model, and separately on a text-only model (`qwen-14b`). | Vision-capable + `Vision: OFF` intercepts in `< 100 ms` and prompts cleanly to enable Vision ON / cancel / text-only (or fails fast in `< 1.0 s` in non-TTY mode); text-only model rejects locally in `< 1.0 s` naming vision-capable alternatives with `0` silent image drops. |
| **V-9** | Cache a vision-capable GGUF model (e.g., `qwen3.8-27b` or `qwen4-cyberfrost-35b`) in text-only mode first, then relaunch/toggle with `Vision: ON`. | Cache validation detects missing `mmproj*.gguf`, downloads/stages it cleanly, and boots `llama.cpp` with Vision active (`0` Cell 4 fatal crashes). |
| **V-10** | Request `Vision: ON` for `qwen4-obliteratus-35b` on `A100-40GB` (and separately `--engine llama.cpp --vision`). | Zero Colab VM allocation or Cell 4 `mmproj*.gguf is missing` crash; system either routes to a verified vision-bearing `vLLM` path where physically supported or rejects locally pre-boot in `< 1.0 s` with an exact actionable diagnostic. |
| **V-11** | Test invalid inputs: corrupt `.png` containing plain text, nonexistent `@missing.png`, email address `user@example.com` in prompt, and plain text `Cmd+V` paste. | Corrupt/missing image files fail fast locally (`< 100 ms`) with precise diagnostics; email address and plain text paste work cleanly with `0` false image triggers. |


## Discovery Artifact: `codebase-map.md`
# Codebase & Runtime Dataflow Map — Functional Specification 025 (AGY-Style Multimodal Vision)

**Run ID:** `20261222T224552-291-vwtw`  
**Branch:** `agent/codebase-mapper-20261222T224552-291-vwtw`  
**Target Spec:** `functional_specification_025.md` (End-to-End AGY-Style Multimodal Vision Context, Attachment UX & Serving Contract Across All 8 Vision Models)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape, Entry Points & Storage Architecture

### 1.1 In-Scope Repository Structure & Active Entry Points
*(Out-of-scope domains `films*`, `channels*`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, and `/Users/diesel/desktop/mycastle` intentionally skipped per FS-025 Discovery Scope Override.)*

| Layer | File | Lines | Role & Active Entry Point |
| :--- | :--- | ---: | :--- |
| **Node Launcher & Runtime Bundler** | `bin/platodoom.mjs` | 442 | Global `platodoom` CLI binary (`package.json` `"bin"`). Bootstraps `<workspace>/.platodoom/runtime/` from `RUNTIME_BUNDLE_MANIFEST` (94 files), selects Python (`~/.platodoom/venv/bin/python3`), sets `PLATODOOM_HOME` / `PLATODOOM_USER_HOME` / `PYTHONPATH`, and spawns `python3 -m platodoom.cli`. |
| **Postinstall Hook** | `scripts/postinstall.mjs` | 84 | Creates `~/.platodoom/venv` and runs `pip install -r requirements.txt` ONLY when `hasCoreDeps` fails (currently checks `import selenium, yaml, pydantic, httpx` — **does NOT check `PIL`**). |
| **Python Dependencies** | `requirements.txt` | 10 | Declares `Pillow>=10.0.0`, `httpx==0.28.1`, `pydantic==2.14.1`, `PyYAML==6.0.1`, `selenium==4.41.0`, etc. |
| **Bundle SSOT** | `platodoom/bundle.py` | 449 | Authoritative `RUNTIME_BUNDLE_MANIFEST` (94 entries), `compute_bundle_digest()`, `bootstrap_directory_platodoom_runtime()`, `sync_global_platodoom_template()`. Must stay byte-for-byte identical with `bin/platodoom.mjs` and `tests/test_fs015_local_control_plane.py:129`. |
| **CLI Dispatcher** | `platodoom/cli.py` | 1,415 | `build_arg_parser()` (`L634-L725`), `main()` (`L737-L1386`), `is_interactive_approval_tty()`, `fast_non_hanging_exit()`. Instantiates `PlatoSession`, handles `-p/--prompt` one-shot and interactive `run_interactive_repl(session)`. |
| **Interactive REPL** | `platodoom/repl.py` | 2,800 | `should_prompt_preboot_vision()` (`L782-L805`), `prompt_preboot_vision_choice()` (`L806-L830`), `render_session_banner()` (`L989-L1079`), `format_repl_prompt()` (`L1126-L1147`), `render_compact_top_left_welcome()` (`L1447-L1513`), `_InteractiveEscWatcher` (`L1575-L1777`), `run_interactive_repl()` (`L1991-L2800`). |
| **POSIX Terminal UI Widgets** | `platodoom/terminal_ui.py` | 1,142 | Zero-dependency POSIX TTY primitives: `RawTerminalGuard` (`L129-L220`), `read_key_event()` (`L255-L407`), `InteractiveLineEditor` (`L446-L702`), `CoTDisplayController` (`L705-L953`), `run_interactive_resume_picker()` (`L992-L1142`). |
| **Config & Storage SSOT** | `platodoom/config.py` | 976 | 5-level config hierarchy (`DEFAULT_USER_CONFIG_SCHEMA`, `resolve_platodoom_config()`), atomic `0600`/`0700` JSON persistence (`atomic_write_json()`), path resolvers (`resolve_platodoom_home()`, `resolve_sessions_root_dir()`, `resolve_session_state_dir()`, `resolve_response_cache_dir()`). |
| **Session & Slash Engine** | `platodoom/session.py` | 7,868 | `PlatoSession`, `WarmVisionMismatchError` (`L389`), `BUILTIN_SLASH_COMMANDS` (`L98-L127`), `save_state()` (`L2036-L2155`), `resume_conversation()` (`L2409-L2665`), `clear_conversation()` (`L2737-L2789`), `_adopt_warm_endpoint_record()` (`L3132-L3293`), `try_attach_warm_endpoint()` (`L3294-L3522`), `ensure_endpoint()` (`L3523-L3856`), `will_model_switch_require_boot_or_reload()` (`L4207-L4235`), `switch_model()` (`L4237-L4935`), `handle_slash_command()` (`L5273-L6522`), `run_turn()` (`L7025-L7568`), `invoke_subagent()` (`L7589-L7818`). |
| **Agent Harness Adapter** | `scripts/omp_qwen_adapter.py` | 6,728 | Bridges `PlatoSession.run_turn()` to native `omp` (`v18.22.1` at `/opt/homebrew/bin/omp`): `OMP_MODEL_YML_ALLOWED_KEYS` (`L842-L866`), `resolve_omp_model_registration()` (`L1181-L1402`), `sync_omp_models_yml()` (`L1405-L1486`), `OmpRpcSession` (`L3769-L5092`), `run_omp_turn()` (`L5094-L6100`). |
| **Model & Hardware Catalog SSOT** | `platodoom/catalog.py` | 8,827 | Single source of truth for all 8 Colab hardware tiers (`GPU_TIER_SPECS`), all models (`BUILTIN_MODEL_CATALOG`, `VISION_CAPABLE_MODEL_ALIASES`), `is_vision_capable_model()` (`L4153`), `_match_gguf_artifact()` (`L4700`), `select_engine_and_artifact()` (`L4749-L5300`), `verify_vram_compatibility()` (`L5381-L5495`), `verify_stack_vram_compatibility()` (`L5891-L6290`), `export_colab_catalog_payload()` (`L7530-L7637`). |
| **HTTP Probe & GPU Router** | `curation/api_client.py` | 3,534 | `route_gpu_for_model_count()` (`L378-L654`), `route_gpu_for_multi_model_agents()` (`L655-L810`), `probe_colab_qwen_endpoint()` (`L1508-L2199`), `probe_colab_health()`. |
| **Colab Dual-Engine Supervisor** | `curation/colab_server.py` | 7,277 | Single-sourced into Colab Cell 4 (`BEGIN/END_COLAB_SUPERVISOR_CORE`). Contains `select_colab_engine_and_artifact()` (`L734-L1121`), `_resolve_gguf_entry_file()` (`L1358-L1447`), `_verify_checkpoint_files_fast()` (`L1448-L1535`), `stage_checkpoint_to_disk()` (`L1733-L1912`), `build_vllm_serve_args()` (`L2723-L3053`), `build_llama_server_args()` (`L3054-L3163`), `_default_spawn_vllm_process_slot()` (`L3847-L4050`), `_default_spawn_llama_server_process_slot()` (`L4051-L4210`), `_normalize_chat_messages_roles_and_content()` (`L4346-L4482`), `_normalize_openai_chat_request_for_vllm()` (`L4483-L4546`), proxy helpers (`L4641-L5095`), `BatchedQwen35ServingEngine` (`L5171-L6450`), HTTP `_Handler` (`L6580-L6990`), and `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` (`L7042-L7260`). |
| **Colab Provisioner & Notebook Synthesizer** | `scripts/provision_colab_serving.py` | 8,249 | Generates Colab Cells 1–6 in memory (`_build_cell1_setup_code`, `_build_cell2_hardware_code` `L3079-L3544`, `_build_cell3_dual_source_code` `L2057-L2428`, `_build_cell4_unified_server_code` `L2906`, `_build_cell5_tunnel_code`, `_build_cell6_verification_code` `L2914-L3078`), `_build_headless_drive_notebook_bytes()` (`L3610-L3903`), `_attempt_inplace_endpoint_model_switch()` (`L6792-L6899`), `_attempt_inplace_endpoint_stack_load()` (`L6900-L6944`), `ensure_colab_serving_endpoint()` (`L6945-L7898`), `main()` (`L7899-L8249`). |
| **Checked-In Colab Notebook** | `notebooks/serve_sandcastle_vllm.ipynb` | 8,631 | Static 7-cell (1 markdown + 6 code) Colab notebook mirroring Cells 1–6 from `provision_colab_serving.py` and `colab_server.py`. Verified by `tests/test_fs015_colab_dual_engine.py` and `tests/test_qwen4_catalog_and_colab_serving.py`. |
| **Cloud Cache Utility** | `platodoom/cache_model.py` | 395 | `verify_local_checkpoint_shards()` (`L106-L195`) already validates GGUF multi-shard continuity and reports `mmproj_files`; `cache_model_to_cloud()` (`L220-L390`). |
| **Legacy Tool Module (Not in Active Turn Path)** | `platodoom/tools.py` | 1,299 | `LocalToolExecutor` / `tool_read_file()` are **NOT called during live turns** (`PlatoSession.run_turn` executes unconditionally via `omp`, which uses `omp`'s native `read` tool). |

### 1.2 Local Persistence & Storage Schemas
All session and runtime state lives under `PLATODOOM_HOME` (workspace-local `<ws>/.platodoom/` when launched via `bin/platodoom.mjs`, or `~/.platodoom/`):
- `<home>/config.json` (`0600`): User config (`DEFAULT_USER_CONFIG_SCHEMA`). **Currently has NO `vision` config section** (`default_detail_tier`, `active_image_budget`, `max_images_per_turn`, etc.).
- `<home>/sessions/<session_slug>/` (`0700`):
  - `session.json` (`0600`): Redacted session metadata including `active_model`, `gpu_tier`, `active_engine`, `enable_vision`, `warm_vision_enabled`, `turn_count`, `switch_history`.
  - `messages.json` (`0600`): Redacted conversation message array (`[{"role": "system"|"user"|"assistant", "content": ..., "reasoning_content"?: ..., "interrupted"?: bool}]`).
  - `endpoint.json` & `colab_endpoint.json` (`0600`): Unredacted live endpoint + `bearer_token` + `enable_vision` + `warm_vision_enabled`.
  - `transcript.jsonl` (`0600`): Append-only redacted event stream (`user_message`, `tool_event`, `assistant_message`, `turn_cancelled`, `turn_error`).
  - `omp/` (`0700`): Native `omp` JSONL session directory (`--session-dir`).
  - `omp_agent/` (`0700`): Isolated `PI_CODING_AGENT_DIR` containing generated `models.yml` and `mcp.json`.
  - *(Missing)* Session-scoped temporary vision/clipboard attachment cache (e.g., `<home>/sessions/<session_slug>/attachments/` or `<home>/cache/vision/<session_slug>/`) with pruning on `/clear` and TTL expiry.
- `<home>/cache/responses/` (`0700`): Local response cache.
- `<home>/leases/` & `<home>/standby/` (`0700`): Endpoint ownership/borrower lease records and warm-standby registry.
- `<home>/last_cli_selection.json` (`0600`): Last interactive CLI endpoint selection.

---

## 2. End-to-End Runtime Dataflow & Concrete Gap Analysis

### 2.1 Area 1 — CLI Launch, REPL Vision Lifecycle, TTY Input & Attachment UX

#### Current Runtime Flow
1. `bin/platodoom.mjs` syncs `<ws>/.platodoom/runtime/`, selects `~/.platodoom/venv/bin/python3` if `import yaml, pydantic` passes (`L365`), and launches `python3 -m platodoom.cli <argv>`.
2. `platodoom/cli.py:build_arg_parser()` parses `--vision` / `--no-vision` (`enable_vision: Optional[bool]`, `L688-L702`), `-m/--model`, `-g/--gpu`, `--engine`, `-p/--prompt`, `--json`, `--new-gpu`, `--no-colab`, `--attach` (warm session slug), and `positional` (`nargs="*"`).
3. `platodoom/cli.py:main()` creates `PlatoSession(**session_kwargs)` (`L1107`), probes warm endpoints (`try_attach_warm_endpoint`, `L1125`), fails fast with exit code `1` if `--vision` was requested against a text-only warm endpoint (`L1143-L1153`), and enters either `-p` one-shot (`L1156-L1384`) or `run_interactive_repl(session)` (`L1386`).
4. Inside `platodoom/repl.py:run_interactive_repl()`:
   - Renders `render_compact_top_left_welcome(session)` (`L1447-L1513`, shows `Vision: ON` or `Vision: OFF (text-only)`).
   - Reads lines via `InteractiveLineEditor.readline()` (`platodoom/terminal_ui.py:513-702`) with `RawTerminalGuard(enable_bracketed_paste=True)`.
   - Handles `/model` (`L2300-L2435`), calling `should_prompt_preboot_vision()` (`L782`) + `prompt_preboot_vision_choice()` (`L806`).
   - Runs turns via `session.run_turn(...)` under `_InteractiveEscWatcher` (cbreak `Esc` cancel + `Ctrl+O` CoT toggle).

#### Discovered `{errors}` & Gaps Against FS-025 §3.1, §3.2, §3.5
1. **No startup `Vision? [y/N]:` prompt on fresh Colab boot (`platodoom/cli.py` & `platodoom/repl.py`):**
   - `cli.py:main()` NEVER invokes `should_prompt_preboot_vision()` / `prompt_preboot_vision_choice()` when launching interactively against a vision-capable model with no warm GPU attached and neither `--vision` nor `--no-vision` supplied.
   - **Existing test conflict to update:** `tests/test_qwen4_cli_session_vision.py:282` (`test_cli_main_does_not_prompt_vision_on_bootup_and_respects_explicit_flags`) explicitly asserts the old no-prompt-on-bootup behavior and must be reconciled with FS-025 §3.1.1 / Acceptance `V-1`.
2. **Active-model `/model` re-selection suppresses `Vision? [y/N]:` (`platodoom/repl.py:2324,2388` & `platodoom/session.py:4207`):**
   - Pressing Enter at `/model` picker exits early (`L2324-L2326`).
   - Running `/model <current_active_model>` calls `session.will_model_switch_require_boot_or_reload(target_tok)` (`session.py:4207-4235`), which returns `False` when `resolved_target == self.active_model and resolved_target in resident`, causing `warm_attached=True` in `should_prompt_preboot_vision()`, suppressing the `Vision? [y/N]:` prompt and preventing a Vision toggle via `/model`.
3. **Missing `/vision`, `/attach`, `/detach` slash commands (`platodoom/session.py` & `platodoom/repl.py`):**
   - `BUILTIN_SLASH_COMMANDS` (`session.py:98-127`), `handle_slash_command()` (`session.py:5273-6522`), `/help` (`session.py:6380`), and `repl.py` have NO `/vision [on|off|detail <low|medium|high>]`, `/attach <path> [low|medium|high]`, or `/detach [index|all]`.
   - `render_session_banner()` (`repl.py:989-1079`) omits Vision status completely (only `render_compact_top_left_welcome` and `/status` print it).
4. **Missing CLI image attachment flags & `@image` positional references (`platodoom/cli.py`):**
   - `build_arg_parser()` has NO `--image` / `-i` repeatable flag (`action="append"`).
   - Non-subcommand positional tokens (e.g., `platodoom @screenshot.png -p "describe"` or `platodoom -p "..." @img.png`) are silently ignored in `cli.py:main()`.
   - CLI has no pre-boot `< 1.0 s` local validation rejecting `--vision` on text-only models or incompatible `(model, tier, engine)` before booting/entering REPL (FS-025 §3.5).
   - Interactive `--vision` against a text-only warm GPU currently only prints an error and returns exit code `1` (`cli.py:1143-1153`); in interactive TTY it can also surface reload / `--new-gpu` remediation cleanly.
5. **Missing TTY clipboard paste, drag-and-drop unescaping, `@` path completion, & attachment badges (`platodoom/terminal_ui.py` & `platodoom/repl.py`):**
   - `read_key_event()` (`terminal_ui.py:255-407`) maps `0x16` (`Ctrl+V`) and `0x09` (`Tab`) to `KeyEvent("noop")` (`L377-L378`).
   - `InteractiveLineEditor.readline()` (`terminal_ui.py:513-702`) inserts bracketed paste text verbatim without checking for:
     - Empty/image clipboard paste (`Ctrl+V` `0x16` or empty bracketed paste `\x1b[200~\x1b[201~` when macOS `Cmd+V` is pressed with an image on the clipboard),
     - Drag-and-drop shell-escaped local image paths (`My\ Screenshot.png`, `'...'`, `"..."`, `file:///...%20...`),
     - `@` path autocompletion (`Tab` / prefix lookup) while ignoring emails (`alice@example.com`), handles (`@poteto`), and decorators (`@dataclass`),
     - Pending attachment badges (`[Image #1: name.png · 1120×700 · medium]`) rendered cleanly above/alongside the prompt.
6. **Missing Vision-Mode Guardrails (`platodoom/repl.py` & `platodoom/session.py`):**
   - No local `< 100 ms` interception when attaching/pasting/mentioning an image while `Vision: OFF` on a vision-capable model (interactive 3-way prompt: enable Vision ON + reload + send / cancel / send text-only; non-TTY/one-shot `< 1.0 s` fail-fast with non-zero exit code) or on a text-only model (fail-fast naming the 8 vision-capable catalog models).
7. **Python imaging runtime dependency gap (`scripts/postinstall.mjs:47` & `bin/platodoom.mjs:365`):**
   - `requirements.txt` declares `Pillow>=10.0.0`, but `postinstall.mjs:hasCoreDeps()` only checks `selenium, yaml, pydantic, httpx` and `bin/platodoom.mjs:pythonHasCoreDeps()` only checks `yaml, pydantic`. Existing `~/.platodoom/venv` installs miss `Pillow`; therefore local image normalization MUST support Pillow when present AND verified macOS native `sips` + `osascript` fallback (empirically `~86-152 ms`, meeting FS-025 §4 budgets) with clear fail-fast remediation if neither backend exists.

---

### 2.2 Area 2 — Multimodal Transport, Image Normalization, Eviction & `omp` Harness Integration

#### Current Runtime Flow (Verified Against Live `omp` v18.22.1 Source)
1. `PlatoSession.run_turn()` (`platodoom/session.py:7025-7568`) prepares `omp_call_kwargs` (`L7356-L7392`) and invokes `scripts/omp_qwen_adapter.py:run_omp_turn()` (delegating to persistent `OmpRpcSession._run_turn_locked()` when `persistent_rpc=True` in Build mode, or one-shot `omp --mode rpc` / `omp -p --mode json` in Plan/non-RPC mode).
2. `resolve_omp_model_registration()` (`scripts/omp_qwen_adapter.py:1181-1402`) derives `models.yml` entry:
   - Inspects `live_model_record` (`vision` / `input_modalities`) and optional `vision_override` (`L1325-L1363`) to set `"input": ["text", "image"]` vs `["text"]`.
   - `OMP_MODEL_YML_ALLOWED_KEYS` (`L842-L866`) ALREADY allows `"input"`, `"imageInputDecoder"`, and `"imageCountBudget"`.
3. **Empirically verified native `omp` (`@oh-my-pi/pi-coding-agent` v18.22.1) multimodal contracts:**
   - **RPC `prompt` command (`rpc-types.d.ts`, `src/modes/rpc/rpc-mode.ts` `dispatchOrderedUserInput`):** Natively accepts:
     ```json
     {"id": "prompt-...", "type": "prompt", "message": "...", "images": [{"type": "image", "data": "<b64>", "mimeType": "image/jpeg", "detail": "medium"}]}
     ```
     *(Note: `ImageContent.detail` accepts `"auto" | "low" | "high" | "original"` in `rpc-wire.generated.d.ts`; `openai-completions.ts` forwards `detail` on `image_url` when not `"original"`.)*
   - **Built-in `read` tool (`src/tools/read.ts`):** Already reads raster images (PNG, JPEG, WebP, GIF, HEIF via `loadImageInput`/`loadHeifImageInput`), resizes via `resizeImage()` (`src/utils/image-resize.ts`, 500 KiB default cap), and returns `[{type: "text", text}, {type: "image", data, mimeType}]` natively!
   - **Wire serialization (`pi-ai/src/providers/openai-completions.ts`):**
     - Checks `isOpenAICompletionsVisionSupported(model)` (`model.input.includes("image")`). If `False`, drops images to `NON_VISION_IMAGE_PLACEHOLDER`.
     - For `role: "user"`, converts `image` blocks into `{"type": "image_url", "image_url": {"url": "data:<mime>;base64,<data>"}}`.
     - For `role: "toolResult"` containing `ImageContent`, emits a `role: "tool"` text message followed immediately by a synthetic `role: "user"` message: `[{"type": "text", "text": "Attached image(s) from tool result:"}, ...imageBlocks]` — **placing multiple `image_url` blocks consecutively with NO text separator between them!**
   - **Provider image budget clamping (`src/session/provider-image-budget.ts` & `pi-catalog/src/compat/request-size.ts`):**
     - `clampProviderContextImages(context, model)` natively honors `model.imageCountBudget` from `models.yml` (`resolveImageCountBudget()`), evicting oldest input images to `[image omitted: provider image limit]` while excluding assistant outputs!

#### Discovered `{errors}` & Gaps Against FS-025 §3.3, §3.4, §4, §6
1. **Session Vision state NEVER propagated to `omp` (`platodoom/session.py:7356-7392`):**
   - `omp_call_kwargs` in `PlatoSession.run_turn()` omits `"vision"` completely! It relies purely on opportunistic `verified_live_rec` metadata, violating FS-025 §3.1.3 (*"Session Vision state MUST be propagated explicitly into the agent harness on every turn"*).
   - `invoke_subagent()` (`session.py:7668-7698`) also omits `enable_vision` / `warm_vision_enabled` propagation to child sessions.
2. **No image normalization, magic-byte validation, or 3-tier detail pipeline (`low=672px/<=100KiB`, `medium=1120px/<=250KiB`, `high=1568px/<=500KiB`):**
   - No local pre-send image validator/normalizer exists anywhere in `platodoom/`. Missing: 50 MiB file ceiling check, magic-byte header verification (rejecting corrupt/0-byte/spoofed-extension/unsupported PDF/SVG/video binaries locally in `< 100 ms`), EXIF orientation auto-transpose, sRGB conversion, neutral-background alpha compositing for JPEG, Frame-0 extraction for animated GIFs, HEIC/HEIF transcoding, never-upscale invariant, and adaptive quality/PNG sizing within tier base64 budgets.
3. **No `images` payload support in `OmpRpcSession` or `run_omp_turn` (`scripts/omp_qwen_adapter.py:4656,5746`):**
   - Both `OmpRpcSession._run_turn_locked()` (`L4656`) and non-persistent `run_omp_turn()` (`L5746`) hardcode `{"id": rpc_prompt_req_id, "type": "prompt", "message": eff_prompt}` without `"images"`.
   - When `attempt_use_rpc` is `False` (e.g., Plan mode / `disable_mcp=True` / one-shot `-p` without approval handler), `run_omp_turn` uses `omp -p --mode json` (`L5605`), which cannot accept RPC `images` frames unless `images` forces `--mode rpc --no-ui` (preferred, uniform across all modes!).
4. **`imageCountBudget` missing from `models.yml` & RPC worker fingerprint (`scripts/omp_qwen_adapter.py:1380-1396,4280-4306`):**
   - `resolve_omp_model_registration()` never sets `"imageCountBudget": 4` (configurable active pixel budget) even though `OMP_MODEL_YML_ALLOWED_KEYS` explicitly allows it!
   - `OmpRpcSession.compute_fingerprint()` (`L4280-L4306`) omits `"vision"`, `"input"`, and `"imageCountBudget"`, risking stale worker reuse across Vision toggles.
5. **No multi-turn eviction stubs with filename/dimensions/path metadata + 2.0 MiB request cap (`platodoom/session.py`, `scripts/omp_qwen_adapter.py`, `curation/colab_server.py`):**
   - `omp`'s built-in `IMAGE_OMISSION` emits generic `[image omitted: provider image limit]` without original filename, dimensions, detail tier, or canonical path, and `session.py` does not track attachment metadata or enforce single-turn cap `<= 6` / active pixel budget `<= 4` / outbound request image b64 cap `<= 2.0 MiB` (`session.messages` stores raw prompt strings only).
   - **Critical `llama.cpp` multi-image separator gap:** Neither `omp` (`openai-completions.ts`), `omp_qwen_adapter.py`, nor `curation/colab_server.py:_normalize_chat_messages_roles_and_content` (`L4346-L4482`) inserts `Image 1 (filename.png):`, `Image 2 (filename.png):` text blocks between consecutive `image_url` parts when `>= 2` images appear in a single user or synthetic tool-result message!
   - **Critical `role: "tool"` multimodal destruction bug (`curation/colab_server.py:4404-4409`):** `_normalize_chat_messages_roles_and_content()` unconditionally calls `json.dumps(m_copy["content"])` if a `role: "tool"` message has non-string `content`, which would corrupt native multimodal tool content blocks into raw JSON/base64 text!
6. **Interaction with `Esc`, `/clear`, and `/resume` (`platodoom/session.py` & `scripts/omp_qwen_adapter.py`):**
   - `clear_conversation()` (`session.py:2737`) does not clear pending unsent attachments, reset active image tracking, or prune temporary session clipboard image files.
   - `resume_conversation()` (`session.py:2409`), `save_state()` (`session.py:2048`), and `run_turn()` fallback history builder (`session.py:7279`) call `str(m.get("content") or "")` assuming string `content`; resuming a session with persisted image attachment metadata/stubs must handle structured metadata cleanly even if temporary clipboard files no longer exist on disk.
   - `_sanitize_omp_session_jsonl_after_cancel()` (`omp_qwen_adapter.py`) must preserve valid turn structure when interrupting a multimodal turn via `Esc` without leaving corrupted image/tool blocks.
   - `session._build_omp_capability_addendum()` (`session.py:6558`) does not inform the agent of the active Vision detail tier or how to inspect workspace images cleanly (`read` tool / re-reading evicted image paths).

---

### 2.3 Area 3 — Serving-Layer Vision Artifact Selection, Cache Validation, Stack Forwarding & Readiness Across All 8 Vision Models

#### Verified Authoritative Matrix of All 8 Vision-Capable Catalog Models (`platodoom/catalog.py`)
Verified live via `get_merged_model_catalog()` + `is_vision_capable_model()` + `verify_vram_compatibility()`:

| # | Model Alias | `hf_repo_id` | vLLM Vision-Capable Variants (`gpu_weights_gib` / `ple_ram` / `allowed`) | GGUF Artifacts & `mmproj_filename` Truth | Current `auto` + `enable_vision=True` Bug? |
|---:|---|---|---|---|---|
| 1 | `qwen-9b` | `Qwen/Qwen3.5-9B` | `BF16` (16.8), `Q4` (4.7) | *(none)* | OK (`vllm` on T4..G4; `llama.cpp` rejected) |
| 2 | `qwen-27b` | `Qwen/Qwen3.5-27B` | `BF16` (50.3), `FP8` (25.6), `Q4` (17.5) | `Q4_K_M` (`unsloth/Qwen3.5-27B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 3 | `qwen3.8-27b` | `Qwen/Qwen3.8-27B` | `BF16` (50.3), `FP8` (25.6), `Q4` (17.9) | `Q4_K_M`, `Q8_0` (`unsloth/Qwen3.8-27B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 4 | `qwen-35b-moe` | `Qwen/Qwen3.5-35B-A3B` | `BF16` (65.2), `FP8` (33.1), `Q4` (17.7) | `Q4_K_M` (`unsloth/Qwen3.5-35B-A3B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 5 | `qwen-122b-moe` | `Qwen/Qwen3.5-122B-A10B` | `BF16` (227.2), `FP8` (115.5), `Q4` (67.65) | `Q4_K_M`, `Q8_0` (`unsloth/Qwen3.5-122B-A10B-GGUF`, **`mmproj-F16.gguf`**) | OK on A100-40GB (`llama.cpp` hybrid), A100-80GB..G4 (`vllm`) |
| 6 | `qwen4-35b-official` | `Qwen/Qwen4-35B-A3B-FP8` | `FP8` (35.27 / 19.07 PLE / A100-80GB..G4), `BF16` (65.26 / 38.15 PLE / G4) | *(none)* | OK (`vllm` on A100-80GB..G4; T4/L4/A100 rejected) |
| 7 | `qwen4-cyberfrost-35b` | `Blackfrost-AI/Cyber-Frost-35B-FP8` | `NVFP4` (22.14 / 19.07 / A100..G4), `FP8` (35.27 / 19.07 / A100-80GB..G4), `BF16` (65.26 / 38.15 / A100-80GB..G4) | `Q4_K_M`, `Q8_0` (`freakyskittle/Cyber-Frost-35B-GGUF`, **`mmproj-Cyber-Frost-35B-F16.gguf`**) | OK (`vllm` NVFP4/FP8; `llama.cpp` has verified `mmproj`) |
| 8 | `qwen4-obliteratus-35b` | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | `BF16` (65.26 / 38.15 / A100-80GB..G4), `MXFP4_ONLINE` (21.2 / 38.15 / **A100..G4**) | `Q4_K_M`, `Q4_K_M_BUNDLED`, `Q8_0_BUNDLED` — **ALL THREE HAVE `mmproj_filename=None`!** | **BUG!** On A100-40GB, `auto+vis` & `llama.cpp+vis` select projector-less `Q4_K_M` GGUF and crash in Cell 4! Must skip projector-less GGUF -> route `auto+vis` to `vllm MXFP4_ONLINE` on A100 (or `BF16` on 80GB+) and reject `--engine llama.cpp --vision` locally in `< 1.0 s`! |

*(Spec 024 Issue #7 verification: `verify_stack_vram_compatibility` at `platodoom/catalog.py:5945,6165` already delegates solo `x=1` to `select_engine_and_artifact`, so `qwen3.8-27b`/`qwen-27b`/`qwen-35b-moe` on `T4` and `qwen-122b-moe` on `A100-40GB` pass via `llama.cpp` hybrid with `mmproj-F16.gguf`. This invariant MUST be preserved.)*

#### Discovered Serving-Layer `{errors}` & Gaps Against FS-025 §3.6
1. **Vision-blind engine & artifact selection in ALL THREE routers:**
   - `platodoom/catalog.py:select_engine_and_artifact()` (`L4749-L5300`) & `_match_gguf_artifact()` (`L4700-L4747`):
     - Does NOT reject `enable_vision=True` for text-only models (empirically confirmed: `verify_vram_compatibility("qwen-14b", 15.0, active_gpu_tier="T4", enable_vision=True)` returns `compatible=True`!).
     - Does NOT filter out GGUF artifacts where `mmproj_filename` is `None`/empty when `enable_vision=True` (empirically confirmed: `qwen4-obliteratus-35b` on `A100` returns `engine="llama.cpp"`, `selected_precision="Q4_K_M"` with `mmproj_filename=None`!).
     - Buggy no-op ternary at `L4963`: `"mmproj_filename": (matched_decl or {}).get("mmproj_filename") if enable_vision else (matched_decl or {}).get("mmproj_filename")`.
   - `curation/colab_server.py:select_colab_engine_and_artifact()` (`L734-L1121`) & `_eval_gguf_artifact()` (`L970-L987`):
     - Accepts `enable_vision: bool = False`, then NEVER checks `enable_vision` anywhere in the function body! Neither rejects text-only models nor skips projector-less GGUFs (`not (mmproj_file or ga.get("mmproj_filename"))`)!
   - `scripts/provision_colab_serving.py:_build_cell2_hardware_code()` (`L3079-L3544`):
     - Cell 2 router (`_c2_gguf_fits`, `_select_gguf`, `_select_vllm`) NEVER reads `SANDCASTLE_VLLM_ENABLE_VISION`, NEVER rejects text-only models under Vision, and NEVER skips `mmproj_filename=None` GGUFs when Vision is enabled!
2. **Cache validation parity bugs (Text-only cache followed by Vision-ON launch crashes in Cell 4):**
   - `scripts/provision_colab_serving.py:_build_cell3_dual_source_code()` (`L2168-L2185`):
     - `_verify_colab_checkpoint_fast()` ignores `mmproj` (`entry, _ = _c3_resolve_gguf_entry(...)`) and NEVER checks `preprocessor_config.json` for `vLLM` when `want_vis=True`! Thus a cached text-only GGUF (without `mmproj*.gguf`) or text-only vLLM checkpoint (without `preprocessor_config.json`) on Google Drive or `/content/models` is falsely declared valid, skipping download of the missing multimodal file and crashing in Cell 4!
     - Also at `L2264`: when `want_vis=True` and `mmproj_file` is empty/wildcard, `allow_pats` does not include `*mmproj*.gguf` as fallback.
     - Also when Google Drive holds the text-only GGUF without `mmproj*.gguf`, Cell 3 should stage/fetch the missing `mmproj` cleanly without silently returning the incomplete cache.
   - `curation/colab_server.py:_verify_checkpoint_files_fast()` (`L1448-L1535`) & `stage_checkpoint_to_disk()` (`L1733-L1912`):
     - `_verify_checkpoint_files_fast()` checks `require_mmproj` for `llama.cpp`, but has NO `require_preprocessor_config: bool = False` check for `vLLM` when `enable_vision=True` (so `build_vllm_serve_args` L2860 crashes later on missing `preprocessor_config.json`).
     - `stage_checkpoint_to_disk()` L1810 (GCS path) omits `require_mmproj` / `require_preprocessor_config`; L1850 (exact `gguf_file` path) skips downloading `mmproj` if `enable_vision=True` and `mmproj_file` is `None`.
3. **Multi-model stack Vision & `mmproj` forwarding drops:**
   - `scripts/provision_colab_serving.py` Cell 3 stack loop (`L2346-L2375`) calls `download_model_for_colab_cell3()` WITHOUT `gguf_file`, `gguf_pattern`, `mmproj_file`, or per-slot `enable_vision`, and writes `STAGED_STACK_MODELS` dicts WITHOUT `mmproj_file` or `enable_vision`.
   - `curation/colab_server.py:load_model_stack()` (`L6225-L6375`) applies a single global `eff_vision` instead of respecting per-slot `item_d.get("enable_vision")` / `item_d.get("vision")`, and `_spawn_for_selection()` (`L5683-L5751`) does NOT forward `mmproj_path` from `selection.get("mmproj_filename")` to `_llama_spawner`!
4. **Dropped `enable_vision` arguments across routing & switching call sites:**
   - `scripts/provision_colab_serving.py:3654-3708` (`_build_headless_drive_notebook_bytes` -> `read_gpu_routing_profile`, `_resolve_ssot_multi_model_agents`, `_resolve_ssot_stack`).
   - `scripts/provision_colab_serving.py:6833` (`_attempt_inplace_endpoint_model_switch` -> `verify_vram_compatibility`).
   - `scripts/provision_colab_serving.py:7975` (`main()` -> `read_gpu_routing_profile`).
   - `curation/api_client.py:604` (`route_gpu_for_model_count` -> `resolve_multi_model_agent_allocation`).
   - `platodoom/session.py:4402,4453` (`switch_model` warm-attach / compatible-switch -> `_verify_vram_compatibility`).
5. **Live multimodal readiness probe missing on hot-reload / `/vision on` / Cell 4 warmup:**
   - Cell 6 (`provision_colab_serving.py:2950-3040`) already implements `_make_probe_png_data_url()` and verifies a live `image_url` request when `active_vision=True`.
   - **Gaps:** Cell 4 warmup (`colab_server.py:7215-7236`), `BatchedQwen35ServingEngine.switch_model()` (`colab_server.py:6040-6125`), and `curation/api_client.py:probe_colab_qwen_endpoint()` (`L1960-L2060`, `verify_inference=True`) ONLY send text prompts (`"ping"` / `"Reply with OK."`). When toggling `/vision on` or `/model <alias> --vision` on a warm GPU, no multimodal image probe is executed to prove the live vision encoder/projector actually processes pixels!
   - Furthermore, `curation/colab_server.py` `handle_chat_completion()` (`L6402`) and `_handle_sse_streaming_chat_completion()` (`L6520`) do NOT fail fast (HTTP 400) if incoming messages contain `image_url` blocks while `slot.vision is False`.
6. **Checked-in notebook parity (`notebooks/serve_sandcastle_vllm.ipynb`):**
   - Verified via live inspection: Cell 2 lacks `SANDCASTLE_VLLM_ENABLE_VISION` filtering, Cell 3 lacks `mmproj` and `preprocessor_config.json` cache validation parity, and Cell 4 embeds the pre-FS-025 `colab_server.py` supervisor. Must be resynced whenever `provision_colab_serving.py` / `colab_server.py` change.

---

### 2.4 Area 4 — `RUNTIME_BUNDLE_MANIFEST` & Test Parity
- `platodoom/bundle.py:27-122` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs:16-111` (`RUNTIME_BUNDLE_MANIFEST`) currently contain **94 identical entries**.
- `tests/test_fs015_local_control_plane.py:127-134` (`test_bundle_manifest_parity_between_python_and_mjs`) strictly asserts:
  1. `len(py_manifest) == 94` (hardcoded count!), and
  2. `mjs_manifest == py_manifest` (exact order & contents!).
- `tests/test_fs015_local_control_plane.py:68-125` (`TestZeroCustomMathAndZeroShadowCatalogAudit`) scans `SLICE_A_FILES` for `FORBIDDEN_SYMBOLS` (e.g., `_VISION_CAPABLE_ALIASES`, `_TEXT_ONLY_ALIASES`, `FALLBACK_MODEL_CATALOG`, custom KV math symbols — never introduce any of these!).
- **Mandatory Lockstep Rule:** Any new Python module added under `platodoom/` (such as `platodoom/vision.py`) MUST be added in identical sorted position to:
  1. `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`),
  2. `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`),
  3. `tests/test_fs015_local_control_plane.py:129` (updated exact length assertion + `SLICE_A_FILES` if appropriate).

---

## 3. Existing Modules & Functions to Reuse and Extend

Downstream planners and implementers MUST reuse and extend these existing symbols rather than writing shadow helpers:

| Module | Existing Symbol / Signature | Current Behavior to Reuse / Extend |
| :--- | :--- | :--- |
| `platodoom/catalog.py` | `is_vision_capable_model(model_alias: Any, *, config=None) -> bool` (`L4153`) & `VISION_CAPABLE_MODEL_ALIASES` | O(1) zero-I/O SSOT predicate covering all 8 vision-capable models. Reuse everywhere (CLI pre-boot check, REPL guardrails, catalog router). Do NOT create shadow alias sets (blocked by `test_fs015_local_control_plane.py`). |
| `platodoom/catalog.py` | `select_engine_and_artifact(model_alias_or_repo, *, gpu_tier, vram_total_gib, host_ram_avail_gib, disk_free_gib, engine_preference, requested_precision, gguf_repo_id, gguf_file, enable_vision=False, config=None)` (`L4749`) & `_match_gguf_artifact(...)` (`L4700`) | Extend `enable_vision=True` filtering directly here (reject text-only models; filter GGUFs requiring non-null `mmproj_filename`; preserve `T4`/`A100` hybrid `llama.cpp` Vision for models with `mmproj`). |
| `platodoom/catalog.py` | `verify_vram_compatibility(...)` (`L5381`) & `verify_stack_vram_compatibility(...)` (`L5891`) | Already delegate to `select_engine_and_artifact(..., enable_vision=enable_vision)`; fixing `select_engine_and_artifact` automatically fixes both. |
| `platodoom/repl.py` | `should_prompt_preboot_vision(...)` (`L782`) & `prompt_preboot_vision_choice(...)` (`L806`) | Reuse directly for interactive startup pre-boot prompt (and `/model` active-model re-selection). |
| `platodoom/terminal_ui.py` | `RawTerminalGuard` (`L129`), `read_key_event(fd, disambig_sec=0.035)` (`L255`), `InteractiveLineEditor.readline(prompt, *, on_ctrl_o=None, save_history=True)` (`L513`) | Extend `read_key_event` with `ctrl_v` (`0x16`) and `tab` (`0x09`); extend `InteractiveLineEditor.readline` with `on_ctrl_v`, `on_paste`, `on_tab`, and optional status/attachment badge header callback. |
| `platodoom/session.py` | `WarmVisionMismatchError` (`L389`), `_extract_probe_model_vision_and_context()` (`L592`), `switch_model(..., enable_vision=...)` (`L4237`), `handle_slash_command()` (`L5273`), `clear_conversation()` (`L2737`), `resume_conversation()` (`L2409`) | Extend `PlatoSession` with `vision_detail_tier`, `active_image_budget`, `pending_attachments`, `set_vision_mode()`, `/vision`, `/attach`, `/detach`, and explicit `vision=` + `images=` + `image_count_budget=` passing to `run_omp_turn`. |
| `scripts/omp_qwen_adapter.py` | `OMP_MODEL_YML_ALLOWED_KEYS` (`L842`), `resolve_omp_model_registration(..., vision_override=...)` (`L1181`), `OmpRpcSession._run_turn_locked()` (`L4026`), `run_omp_turn()` (`L5094`) | Reuse `OMP_MODEL_YML_ALLOWED_KEYS` (`imageCountBudget` already whitelisted!); emit `imageCountBudget` in `resolve_omp_model_registration`; accept `images: Optional[Sequence[Mapping[str, Any]]]` and `image_count_budget: Optional[int]` in both `OmpRpcSession` and `run_omp_turn`; forward `"images"` on RPC `prompt` frames. |
| `curation/colab_server.py` | `select_colab_engine_and_artifact()` (`L734`), `_verify_checkpoint_files_fast()` (`L1448`), `stage_checkpoint_to_disk()` (`L1733`), `build_vllm_serve_args()` (`L2723`), `build_llama_server_args()` (`L3054`), `_normalize_chat_messages_roles_and_content()` (`L4346`), `BatchedQwen35ServingEngine.switch_model()` (`L5761`) & `load_model_stack()` (`L6131`) | Extend with `enable_vision` artifact filtering, `require_preprocessor_config`, per-slot stack vision + `mmproj` forwarding, `llama.cpp` ordinal+filename multi-image separators, preserving multimodal `role: "tool"` arrays, fail-fast on image payloads when `not slot.vision`, and live multimodal warmup/readiness probe. |
| `scripts/provision_colab_serving.py` | `_make_probe_png_data_url()` (`L2949`), `_build_cell2_hardware_code()` (`L3079`), `_build_cell3_dual_source_code()` (`L2057`), `_build_cell6_verification_code()` (`L2914`), `_attempt_inplace_endpoint_model_switch()` (`L6792`) | Reuse `_make_probe_png_data_url()` pattern across `colab_server.py` and `curation/api_client.py`; fix Cell 2 vision GGUF filtering, Cell 3 `mmproj` + `preprocessor_config.json` cache validation and stack forwarding, and dropped `enable_vision` kwargs. |
| `curation/api_client.py` | `probe_colab_qwen_endpoint(..., verify_inference=False)` (`L1508`) | Extend with optional `verify_vision_inference: bool = False` (or auto-run tiny PNG probe when `verify_inference=True` and live endpoint reports `vision=True`). |

---

## 4. Required Code Edits, New Components, Callers & Verification Impact

### 4.1 Genuinely Missing New Component
- **`platodoom/vision.py`** *(new pure-local multimodal media & attachment module — add to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`)*:
  - **Detail tiers & budgets:** `VISION_DETAIL_TIERS = {"low": (672, 100*1024), "medium": (1120, 250*1024), "high": (1568, 500*1024)}`, `DEFAULT_VISION_DETAIL = "medium"`, `DEFAULT_ACTIVE_IMAGE_BUDGET = 4`, `MAX_IMAGES_PER_TURN = 6`, `MAX_INPUT_FILE_BYTES = 50 * 1024 * 1024`, `MAX_REQUEST_IMAGE_B64_BYTES = 2 * 1024 * 1024`.
  - **Magic-byte format detection & fail-fast validation (`< 100 ms`):** Inspects file headers for PNG, JPEG, WebP, GIF, BMP, TIFF, HEIC/HEIF (`ftypheic`/`ftypheix`/`ftypmif1`/`ftypmsf1`); rejects nonexistent, empty (0 B), > 50 MiB, corrupt/spoofed-extension, and unsupported binary containers (PDF, SVG, video) with actionable diagnostics naming supported raster formats.
  - **Pre-send image normalization (`<= 300 ms`):** Applies EXIF orientation, normalizes to sRGB, extracts Frame 0 on animated GIFs (with animated notice), composites alpha cleanly over neutral background when encoding JPEG (or retains PNG if within tier byte budget), never upscales native images `<= max_edge`, enforces base64 payload budget (`<= 100 / 250 / 500 KiB`). Primary backend: `Pillow`; deterministic macOS fallback: native `sips` (handles HEIC/TIFF/PNG/JPEG/BMP/GIF); fail-fast with concrete install remediation if neither backend is available.
  - **macOS clipboard image capture (`<= 500 ms`):** Probes clipboard type via `osascript` (never hijacking text paste!); writes PNG/TIFF image payload to session-scoped attachment cache directory; returns non-fatal hint when clipboard is empty or headless/SSH without GUI clipboard.
  - **Drag-and-drop & `@file` path parser:** Unescapes shell-escaped paths (`My\ Screenshot.png`), single/double quotes, Unicode, and `file://` percent-encoded URIs; extracts `@path` mentions while strictly ignoring emails (`user@example.com`), handles (`@poteto`), and decorators (`@dataclass`); distinguishes image files from text files (non-image `@file` stays a lightweight pointer).
  - **Multi-image `llama.cpp` ordinal+filename text separator & eviction stub builders:**
    - Separator: `Image {i} ({filename}):` before every image when `>= 2` images appear in a turn.
    - Eviction stub: `[Image previously inspected and evicted from active pixel buffer: {filename} ({orig_w}×{orig_h} -> {norm_w}×{norm_h}, {detail}) — path: {abs_path}]`.
  - **Session attachment cache management:** Session-scoped temp dir under `<platodoom_home>/cache/vision/<session_slug>/` (`0700`) with deterministic cleanup on `/clear` and TTL pruning.

### 4.2 Exact File-by-File Edit Map & Caller Graph

| File | Required Modifications | Upstream Callers / Downstream Consumers |
| :--- | :--- | :--- |
| **`platodoom/vision.py`** *(new)* | Implement validation, normalization (`low`/`medium`/`high`), Pillow + `sips` fallback, macOS `osascript` clipboard capture, drag-and-drop unescaping, `@file` mention resolver, badge formatting, `llama.cpp` separator & eviction helpers, session temp dir cleanup. | Called by `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/terminal_ui.py`, `platodoom/session.py`, `scripts/omp_qwen_adapter.py`. |
| **`platodoom/config.py`** | Add `"vision"` block to `DEFAULT_USER_CONFIG_SCHEMA` (`default_detail_tier: "medium"`, `active_image_budget: 4`, `max_images_per_turn: 6`, `attachment_cache_ttl_sec: 86400`), add `resolve_vision_cache_dir(session_slug, env)` (`0700`), and mirror default schema in `bin/platodoom.mjs`. | Consumed by `platodoom/session.py`, `platodoom/vision.py`, `platodoom/cli.py`, `platodoom/bundle.py`. |
| **`platodoom/catalog.py`** | Fix `select_engine_and_artifact()` (`L4749`) & `_match_gguf_artifact()` (`L4700`): (1) reject `enable_vision=True` when `not is_vision_capable_model(profile)` with exact vision-capable model list (`code="vision_unsupported_model"`); (2) when `enable_vision=True`, require non-null `mmproj_filename` on GGUF candidates (skipping projector-less GGUFs like `qwen4-obliteratus-35b` so `auto` routes `A100` to `vLLM MXFP4_ONLINE` and explicit `--engine llama.cpp --vision` fails fast `< 1.0 s` with `code="missing_mmproj"`); (3) preserve `T4`/`A100` hybrid `llama.cpp` Vision for models with verified `mmproj` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-cyberfrost-35b`). | Called by `platodoom/session.py`, `platodoom/cli.py`, `curation/api_client.py`, `scripts/provision_colab_serving.py`, `tests/test_fs015_local_control_plane.py`, `tests/test_qwen4_catalog_and_colab_serving.py`. |
| **`platodoom/cli.py`** | (1) Add repeatable `-i` / `--image` CLI flag (`action="append"`) and parse `@<path>` positional image args for one-shot and startup invocations; (2) Pre-boot `< 1.0 s` local Vision compatibility validation via `verify_vram_compatibility(..., enable_vision=True)` whenever `--vision` or images are passed; (3) In interactive TTY when no warm GPU is attached and `enable_vision is None` and model is vision-capable, prompt `Vision? [y/N]:` before booting (respecting `--vision`/`--no-vision`/`--non-interactive`/`--json`/warm adoption); (4) Fail fast `< 1.0 s` in non-interactive (`-p`/`--json`/non-TTY) mode if images are supplied while `Vision: OFF` or on text-only model; (5) Pass initial `images` to `session.run_turn()` (one-shot) or pre-queue on `session` (interactive). | Invoked by `bin/platodoom.mjs` and tests (`test_qwen4_cli_session_vision.py`, `test_fs015_local_control_plane.py`). |
| **`platodoom/terminal_ui.py`** | (1) Decode `0x16` -> `KeyEvent("ctrl_v")` and `0x09` -> `KeyEvent("tab")` in `read_key_event()`; (2) Extend `InteractiveLineEditor.readline()` with optional hooks `on_ctrl_v`, `on_paste`, `on_tab`, and `get_status_lines` (for compact pending attachment badges `[Image #1: ...]`), ensuring plain text paste continues untouched and `@` completion only triggers on path-like tokens. | Consumed by `platodoom/repl.py` and PTY tests (`tests/test_fs024_terminal_ux_and_routing.py`). |
| **`platodoom/repl.py`** | (1) Wire `on_ctrl_v` (clipboard image capture -> attach or fall back to text), `on_paste` (detect drag-and-drop image paths vs plain text, or empty bracketed paste image capture), `on_tab` (`@` workspace path completion), and attachment badge rendering into `_read_repl_line`; (2) Add `/vision`, `/attach`, `/detach` REPL dispatch & Vision-OFF interactive 3-option guardrail (`[1] Enable Vision ON & send / [2] Cancel / [3] Send text-only`); (3) Fix `/model` re-selection on currently active vision-capable model so `Vision? [y/N]:` is NOT suppressed when re-selecting the active model; (4) Add truthful `Vision:` field to `render_session_banner()` (`L989`) matching `render_compact_top_left_welcome()` and `/status`; (5) Prompt `Vision? [y/N]:` before first cold boot in interactive REPL if not yet decided. | Consumed by `platodoom/cli.py` and REPL tests (`test_qwen4_cli_session_vision.py`, `test_fs024_terminal_ux_and_routing.py`). |
| **`platodoom/session.py`** | (1) Add `vision_detail_tier`, `active_image_budget`, `pending_attachments`, and persisted `image_history_index` state on `PlatoSession`; (2) Add `/vision`, `/attach`, `/detach` to `BUILTIN_SLASH_COMMANDS`, `/help`, and `handle_slash_command()`; implement `set_vision_mode(enabled: bool)` calling `switch_model(self.active_model, enable_vision=enabled)` (verifying multimodal probe & updating `warm_vision_enabled` / closing stale `OmpRpcSession`); (3) Pass `vision=effective_vision`, `images=turn_images`, `image_count_budget=self.active_image_budget`, and `vision_detail_tier=self.vision_detail_tier` explicitly in `run_turn()` -> `eff_run_omp_turn(...)` and propagate vision state in `invoke_subagent()`; (4) Enforce single-turn cap `<= 6`, active pixel budget `<= 4` eviction stubs, and total request b64 cap `<= 2.0 MiB`; (5) Pass `enable_vision` into `_verify_vram_compatibility` at `L4402, L4453` and update `will_model_switch_require_boot_or_reload()` to allow vision-state change checks; (6) Update `clear_conversation()` (discard pending attachments + reset pixel window + prune session temp cache) and `resume_conversation()` / `save_state()` / fallback prompt builder (`L2048, L2515, L7279`) so historical image metadata/stubs load cleanly without crashing if temp files were deleted; (7) Add Vision detail-tier / visual inspection guidance to `_build_omp_capability_addendum()`. | Called by `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/swarm.py`, and tests. |
| **`scripts/omp_qwen_adapter.py`** | (1) Add `image_count_budget` to `resolve_omp_model_registration()` (`models.yml` `"imageCountBudget": 4` when `live_vision=True`); (2) Include `"vision"` and `"image_count_budget"` in `OmpRpcSession.compute_fingerprint()` (`L4280`); (3) Accept `images: Optional[Sequence[Mapping[str, Any]]]` and `image_count_budget: Optional[int]` in `OmpRpcSession._run_turn_locked()` and `run_omp_turn()`; send `"images"` on RPC `{"type": "prompt", "message": ..., "images": [...]}` frames and force RPC mode (`--mode rpc --no-ui`) whenever `images` is non-empty even in Plan/one-shot mode; (4) Verify `_sanitize_omp_session_jsonl_after_cancel()` keeps multimodal JSONL history valid after `Esc` interrupts. | Called by `platodoom/session.py`, `scripts/qwen_worktree_agent.py`, `platodoom/rsi/omp_runner.py`, and OMP tests. |
| **`curation/colab_server.py`** | (1) Enforce `enable_vision` in `select_colab_engine_and_artifact()` (`L734`) & `_eval_gguf_artifact()` (`L970`) — reject text-only models and skip `mmproj_filename=None` GGUFs when `enable_vision=True`; (2) Add `require_preprocessor_config` check to `_verify_checkpoint_files_fast()` (`L1448`) and pass it from `stage_checkpoint_to_disk()` (`L1733`, including GCS path `L1810` + wildcard `*mmproj*.gguf` fallback at `L1850`); (3) Forward `mmproj_path` in `_spawn_for_selection()` (`L5700`) and support per-slot `enable_vision` + `mmproj_file` in `load_model_stack()` (`L6225`); (4) Fix `_normalize_chat_messages_roles_and_content()` (`L4346`): preserve list-typed multimodal `role: "tool"` content instead of `json.dumps()` (`L4408`), insert explicit ordinal+filename text separators (`Image N (...):`) whenever `engine == "llama.cpp"` and `>= 2` images exist in a message, honor `max_images_per_prompt` eviction with informative stubs; (5) Fail fast with HTTP 400 (`vision_disabled`) in `handle_chat_completion()` & `_handle_sse_streaming_chat_completion()` if image blocks arrive on a `slot.vision == False` slot; (6) Run tiny PNG multimodal probe during `switch_model()` / Cell 4 warmup whenever `slot.vision is True`. | Single-sourced into Colab Cell 4 via `get_cell4_supervisor_source()`; tested by `test_fs015_colab_dual_engine.py` & `test_qwen4_catalog_and_colab_serving.py`. |
| **`scripts/provision_colab_serving.py`** | (1) Fix Cell 2 (`_build_cell2_hardware_code` `L3079`): read `SANDCASTLE_VLLM_ENABLE_VISION`, reject text-only models, skip `mmproj_filename=None` GGUFs under Vision; (2) Fix Cell 3 (`_build_cell3_dual_source_code` `L2057`): validate `mmproj*.gguf` (for `llama.cpp`) AND `preprocessor_config.json` (for `vLLM`) inside `_verify_colab_checkpoint_fast()` when Vision is enabled (fetching missing multimodal file cleanly instead of declaring text-only cache valid!), add `*mmproj*.gguf` fallback when `want_vis=True`, and forward `gguf_file`/`gguf_pattern`/`mmproj_file`/`enable_vision` in the multi-model stack loop (`L2346-L2375`); (3) Forward `enable_vision` and `engine_preference` in `_build_headless_drive_notebook_bytes()` (`L3654-L3708`), `_attempt_inplace_endpoint_model_switch()` (`L6833`), and `main()` (`L7975`). | Invoked by `platodoom/session.py`, `platodoom/standby.py`, `platodoom/swarm.py`, and serving tests. |
| **`curation/api_client.py`** | (1) Forward `engine_preference` and `enable_vision` at `L604` (`route_gpu_for_model_count`); (2) Add optional `verify_vision_inference: bool = False` (or auto multimodal tiny-PNG probe when `verify_inference=True` and live `/v1/models` reports `vision=True`) in `probe_colab_qwen_endpoint()` (`L1960`). | Called by `platodoom/session.py`, `scripts/provision_colab_serving.py`, `scripts/omp_qwen_adapter.py`. |
| **`notebooks/serve_sandcastle_vllm.ipynb`** | Regenerate / sync static notebook cells (Cell 1–6) from updated `provision_colab_serving.py` and `colab_server.py` (with zero embedded secrets). | Verified by `tests/test_fs015_colab_dual_engine.py:583,1529` & `tests/test_qwen4_catalog_and_colab_serving.py:501`. |
| **`platodoom/bundle.py`**, **`bin/platodoom.mjs`**, **`scripts/postinstall.mjs`** | Add any new module (`platodoom/vision.py`) identically to `RUNTIME_BUNDLE_MANIFEST` in both `bundle.py` and `bin/platodoom.mjs`; mirror `"vision"` defaults in `bin/platodoom.mjs` `defaultCfg`; optionally verify `PIL` in `postinstall.mjs` while keeping native `sips` fallback unconditional. | Verified by `tests/test_fs015_local_control_plane.py:127-134`. |

### 4.3 Existing Test Assertions Affected by FS-025 (Must Coordinate During Implementation)
1. **`tests/test_fs015_local_control_plane.py:129`** — Hardcodes `self.assertEqual(len(py_manifest), 94)`. Update count to match new `RUNTIME_BUNDLE_MANIFEST` length (e.g., `95` if adding `platodoom/vision.py`) and ensure zero `FORBIDDEN_SYMBOLS`.
2. **`tests/test_qwen4_cli_session_vision.py:282`** — `test_cli_main_does_not_prompt_vision_on_bootup_and_respects_explicit_flags` asserts the legacy behavior of skipping `Vision? [y/N]:` at CLI startup. Update to align with FS-025 §3.1.1 / Acceptance `V-1` (prompts `Vision? [y/N]:` on fresh interactive TTY boot for vision-capable models when no warm GPU is adopted and neither `--vision` nor `--no-vision` was passed).
3. **`tests/test_fs015_colab_dual_engine.py:583,1529` & `tests/test_qwen4_catalog_and_colab_serving.py:501`** — Enforce static `notebooks/serve_sandcastle_vllm.ipynb` parity with live `catalog.py`, `colab_server.py`, and `provision_colab_serving.py`. Keep `test_a100_40gb_auto_routes_obliteratus_to_llama_cpp_gguf` (`L636`) passing for text-only (`enable_vision=False`), while adding Vision-ON (`enable_vision=True`) tests verifying `vLLM MXFP4_ONLINE` routing on `A100` and `< 1.0 s` fail-fast on `--engine llama.cpp --vision`.

