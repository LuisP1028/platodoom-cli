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
