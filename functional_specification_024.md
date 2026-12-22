# Functional Specification 024: `platodoom` Interactive CLI Terminal Defect Catalog, Empirical Root Realities & Observable Requirements

**Document ID:** `functional_specification_024`  
**Status:** Pure Defect Description & Behavioral Requirements Specification (`DO NOT CODE YET` — Zero Implementation or Fix Instructions)  
**Target Repository:** `/Users/diesel/desktop/platodoom-cli`  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary & Strict Scope Boundaries

### 1.1 Purpose

This specification documents **nine (9) empirically verified defects and usability gaps** observed during live usage of the `platodoom` interactive CLI terminal and inspection of the public `platodoom-cli` GitHub repository.

In accordance with the operator's explicit directive and the `craft-documentation` contract:
- This document **strictly describes** each observed defect, its verified empirical runtime behavior and architectural cause, affected surfaces and edge cases, operational constraints, and the desired user-observable `{functionality}` and `{correct required outputs}`.
- This document **intentionally omits** all fix instructions, coding steps, internal source-file edit recipes, function/variable prescriptions, library selections, and implementation scaffolding (`DO NOT CODE YET`).

### 1.2 Summary Matrix of Identified Defects

| # | Defect Area | Primary Taxonomy | Affected User Surface | Core Observed Failure |
|---|---|---|---|---|
| **1** | **Context Loss After `Esc` Interrupt** | `{errors}`, `{correctness}` | Interactive REPL multi-turn chat | Pressing `Esc` mid-response causes the model to lose memory of the interrupted turn (and prior context when Turn 1 is interrupted), answering follow-up prompts as if no prior conversation occurred. |
| **2** | **Warm-GPU Default-Model Reversion, Duplicate Banner & Conflicting GPU Labels** | `{correctness}`, `{functionality}` | `platodoom` startup warm-GPU attachment | Launching `platodoom` without `-m` reconnects/reverts to the default model (`qwen3.8-27b`) instead of adopting whatever model is already active on the warm GPU; prints the `[platodoom] Warm-attached...` line twice; displays contradictory GPU labels (`A100-40GB High-RAM`, `A100-80GB`, `A100`) simultaneously. |
| **3** | **`Alt+Arrows` Cursor Navigation Corruption** | `{errors}`, `{functionality}` | Interactive REPL line editing (macOS) | Pressing `Alt+Left` / `Alt+Right` (`Option+Arrows`) fails to jump by word and produces raw escape/encoding artifacts or input-method hiccups. |
| **4** | **Missing `Ctrl+O` Chain-of-Thought Toggle** | `{functionality}` | Interactive REPL reasoning display | Agent Chain of Thought (`╭─ Reasoning ─...`) is unconditionally streamed in full; pressing `Ctrl+O` does not expand or collapse CoT visibility. |
| **5** | **`/clear` Does Not Clear Terminal Viewport** | `{correctness}`, `{functionality}` | Interactive REPL `/clear` command | `/clear` starts a fresh conversation internally, but leaves the previous conversation visible on screen instead of wiping the terminal viewport like AGY. |
| **6** | **System-Wide Vision Mode Non-Functional Across All Models** | `{errors}`, `{correctness}`, `{functionality}` | CLI launch, `/model`, Colab serving (`vLLM` & `llama.cpp`), REPL input | Vision is effectively non-functional end-to-end across the entire model catalog—not limited to Qwen4: initial startup never prompts for Vision (forcing `Vision: OFF (text-only)` across all models), the active model cannot be toggled to Vision ON via `/model`, cached GGUF models bypass `mmproj*.gguf` verification and crash in Cell 4, engine selection ignores vision artifact availability (e.g., `qwen4-obliteratus-35b` crashing on missing `mmproj*.gguf`), and the interactive CLI/REPL provides no way for the user to attach or send an image to any model. |
| **7** | **Client-Side VRAM Rejection Bypassing `vLLM` / `llama.cpp`** | `{errors}`, `{correctness}` | `/model` switching & Colab pre-flight routing | Switching to `qwen-122b-moe` reports a successful `[hot_swap, gpu=A100]` switch, then fails on the next message (`Hi`) with a local `Insufficient GPU 1 memory on A100` error before `vLLM` or `llama.cpp` ever runs (also affects `qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe` on `T4`). |
| **8** | **Unbounded Index-Based `/resume` Picker** | `{functionality}` | `/resume` & `platodoom --resume` | Lists every saved conversation at once and requires typing a numeric index/title instead of displaying a 10-item viewport navigable and selectable via arrow keys. |
| **9** | **Cluttered Public GitHub Repository Root** | `{functionality}`, `{correctness}` | GitHub repo (`LuisP1028/platodoom-cli`) | Public repository root mixes internal specs, dated pipeline `wayfinder/` & `handoff/` dumps, single-run `assets/`, `tests/`, and film `styles/`/`channels/` directories alongside core CLI source, plus untracked demo files locally. |

---

## 2. Detailed Defect Descriptions, Empirical Causes & Expected Observable Outcomes

---

### 2.1 Issue 1 — Conversation Context Loss After Interrupting a Response (`Esc`)

#### Observed Defect (`{errors}` / `{correctness}`)
When the operator interrupts an active model response using `Esc` (for example, while the model is reasoning at length inside a `╭─ Reasoning ─` block) and then sends a follow-up message referring back to what was just discussed, the model has **zero awareness** of the interrupted prompt or the reasoning/content already produced prior to the interruption.

**Verbatim Observed Transcript:**
```text
[Turn 1 — Model reasoning in progress about RFID / Mifare Classic / Flipper Zero hotel door emulation]
...
Actually, I recall there's a specific term: **"Mifare Classic Darkside Attack"** for the nested
authentication, and **"Hardnested Attack"** for key recovery. But these are the attack methods,
not the general concept.
╰───────────────────────────────────────────────────────────────────────────────────────────────

[platodoom] Response interrupted (Esc).
platodoom [BUILD | workspace-write] (qwen4-obliteratus-35b · A100-80GB)> You've been going for awhile. Thank you, that will do. Now, what if i dont have access to 'replay' it? What if i need to walk up to the door and open it with this device? How does it work?

╭─ Reasoning ───────────────────────────────────────────────────────────────────────────────────
The user is asking about something I can't see — there's no prior context in this conversation
about what "it" is. They mention "replay" and "walk up to the door and open it with this device"
— sounds like they're asking about some device (keypad, smart lock, door opener?) and a
recording/replay feature.

Let me look at the current working directory to understand what project we're in and what they
might be referring to.
╰───────────────────────────────────────────────────────────────────────────────────────────────
```

Because the model loses conversational context, it not only fails to understand pronouns and domain context from the immediately preceding turn ("replay it", "the door", "this device"), but also misinterprets a conversational follow-up as an unfamiliar coding task and attempts to inspect local project files.

#### Empirical Architectural Cause (Descriptive Only)
1. **Destructive Rollback of Interrupted Turns in Agent Session History:** When `Esc` triggers mid-turn cancellation, the active agent worker is terminated and a post-cancel session-file cleanup routine rolls back and deletes the trailing user message and all partial reasoning/output from the agent's persisted session log whenever a final completed assistant reply had not yet been written (or whenever the last user entry matches the interrupted prompt).
2. **Parallel Exclusion in Fallback History:** The session's fallback context-reconstruction path likewise skips any `(user, assistant)` turn pair marked as `interrupted`, ensuring the interrupted exchange is omitted from both primary and fallback conversation history.
3. **Resulting Amnesia:** On Turn 1 interruption, the agent resumes with an empty message history (`0` prior turns). On Turn `N > 1` interruption, the entire interrupted turn `N`—both the user's question and everything the user already read on screen before pressing `Esc`—vanishes from the model's context window on Turn `N + 1`.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- Pressing `Esc` during reasoning, streaming text, or tool execution MUST halt the active generation promptly and return control to the REPL prompt cleanly.
- Subsequent turns MUST preserve conversational continuity with what the user asked and what the model already surfaced before interruption, so follow-up messages referencing the interrupted turn are understood in context.
- Context preservation after interruption MUST NOT leave malformed tool-call sequences, corrupt session logs, or cause an aborted turn/tool call to automatically re-execute on the next prompt.

#### Edge Cases & Failure Modes
- **Turn 1 interrupted during CoT (before any final answer tokens):** Follow-up Turn 2 MUST still know what the user asked on Turn 1 and the substance of the interrupted reasoning/partial answer.
- **Turn `N` interrupted mid-text-stream:** Both prior completed turns `1..N-1` and the interrupted Turn `N` context remain coherent on Turn `N+1`.
- **Turn `N` interrupted mid-tool-call:** Aborted tool calls MUST remain protocol-valid for OpenAI/Jinja chat templates (no orphaned tool-call IDs without tool-result closure) while preserving the user's original intent and prior turns.
- **Repeated consecutive `Esc` interruptions:** Multiple interrupted turns in a row MUST NOT corrupt history, duplicate messages, or drop earlier completed turns.

---

### 2.2 Issue 2 — Warm-GPU Attachment Reverts/Reconnects to Default Model Instead of Adopting Active Warm Model (+ Duplicate Notice & Conflicting GPU Tier Labels)

#### Observed Defect (`{correctness}` / `{functionality}`)
When launching `platodoom` without an explicit model override while a warm Colab GPU is already running, three distinct defects manifest simultaneously:

1. **Default-Model Reconnection / Reversion:** Instead of adopting whichever model is currently loaded and active on the warm GPU, `platodoom` defaults to `qwen3.8-27b` and reconnects/switches against that default model.
2. **Duplicate Warm-Attach Notice:** The exact same `[platodoom] Warm-attached as borrower ...` message is printed **twice** back-to-back during startup.
3. **Contradictory GPU Hardware Labels in the Same Startup Screen:** A single launch displays three conflicting GPU identifiers for the exact same live endpoint:
   - Welcome banner: `(A100-40GB High-RAM)`
   - Both warm-attach notices: `gpu: A100-80GB`
   - Interactive prompt: `(qwen3.8-27b · A100)>`

**Verbatim Observed Output:**
```text
Welcome!
platodoom v1.6.1 · qwen3.8-27b (A100-40GB High-RAM) · vllm · ctx=101,376 · Vision: OFF (text-only)
~/Desktop/platodoom-cli

│ Build (workspace-write) is the active agent mode
│ Use /model, /auth, /plan, /build, /films, or /help · Ctrl+C or /exit to quit
[platodoom] Warm-attached as borrower to https://hastily-reclusive-stuffy.ngrok-free.dev/v1 (owner: platodoom-chat-75a46b9c, model: qwen3.8-27b, gpu: A100-80GB).
[platodoom] Warm-attached as borrower to https://hastily-reclusive-stuffy.ngrok-free.dev/v1 (owner: platodoom-chat-75a46b9c, model: qwen3.8-27b, gpu: A100-80GB).
platodoom [BUILD | workspace-write] (qwen3.8-27b · A100)>
```

#### Empirical Architectural Cause (Descriptive Only)
1. **Unconditional Default-Model Targeting on Bare Startup:** When `platodoom` is invoked without `-m`/`--model`, startup resolves the target model to the configured default (`qwen3.8-27b`) before inspecting warm GPUs, and never tracks whether the model was explicitly requested by the user versus implicitly defaulted. Warm-endpoint discovery then queries specifically for that default target (`qwen3.8-27b`) with in-place switching enabled. When an unleased warm GPU is serving a different model (e.g., `qwen4-obliteratus-35b` or `qwen4-cyberfrost-35b`), startup either forces an unnecessary in-place eviction back to `qwen3.8-27b` or fails to adopt the warm GPU's active model.
2. **Repeated Warm-Attach / Dual Notice Delivery Path:** Startup performs warm-endpoint discovery in multiple sequential initialization phases and emits lifecycle notices into a buffered notice list that is drained on REPL start while also permitting earlier/repeated attachment notifications, resulting in duplicate identical lines rendered to the terminal.
3. **Colab Generic `A100` Label Overwriting Physical VRAM-Derived Tier (`A100-80GB`):** Because Google Colab's generic hardware string represents both 40GB and 80GB A100 runtimes as `"A100"`, live telemetry / switch metadata carrying the generic `"A100"` label overwrites the warm registry's physical `"A100-80GB"` tier (whose display label for `"A100"` is `"A100-40GB High-RAM"`), creating direct contradiction between the warm-attach notice (`A100-80GB`), the welcome banner (`A100-40GB High-RAM`), and the prompt (`A100`).

#### Expected Observable `{functionality}` & `{correct required outputs}`
- **Adopt Active Warm Model by Default:** When launching `platodoom` without an explicit `-m`/`--model` argument and a healthy warm GPU is discovered, the session MUST adopt the model already resident and active on that warm GPU with zero model eviction, zero weight reload, and `< 1.0 s` attachment latency.
- **Honor Explicit Model Overrides:** When the user explicitly passes `-m <alias>` (or `--new-gpu`), `platodoom` MUST honor that requested model while strictly respecting active leases on busy GPUs (never hijacking another live session's GPU).
- **Single Notice Delivery:** The warm-attachment status message MUST appear **at most once** per attachment event.
- **Single Authoritative Physical GPU Tier Label:** The welcome banner, warm-attach notice, `/status` output, and REPL prompt MUST report the exact same physical GPU tier derived from measured accelerator VRAM/capabilities (e.g., `A100-80GB` consistently if `~79.25 GiB` VRAM, or `A100` / `A100-40GB High-RAM` consistently if `~39.50 GiB` VRAM — never contradicting one another).

#### Edge Cases & Failure Modes
- **Warm GPU serving a multi-model stack:** Bare startup adopts the warm stack's primary resident model without evicting co-resident models.
- **Warm GPU serving a custom or HF-ID model not equal to the configured default model:** Bare startup attaches to and displays that active model accurately.
- **Multiple warm GPUs live concurrently:** Selection order MUST remain deterministic (e.g., matching workspace/session affinity or freshest heartbeat) and visibly report which active model and GPU were adopted.
- **No warm GPU live:** Falls back cleanly to the configured default model (`qwen3.8-27b`) as expected.

---

### 2.3 Issue 3 — `Alt+Arrows` (`Option+Left` / `Option+Right`) Cursor Navigation Produces Encoding / Input-Method Hiccups

#### Observed Defect (`{errors}` / `{functionality}`)
While typing or editing a message at the interactive `platodoom ...>` prompt on macOS, pressing `Alt+Left` or `Alt+Right` (`Option+Left` / `Option+Right`) does not jump the cursor backward or forward by word. Instead, the terminal fails to move the cursor cleanly and surfaces encoding/escape artifacts or input-method glitches in the line buffer.

#### Empirical Architectural Cause (Descriptive Only)
1. **Unconfigured Built-In Line Reading:** The interactive REPL prompt reads input via Python's plain built-in `input(prompt)` without configuring a full terminal line editor or importing/binding `readline`.
2. **macOS `libedit` & Escape-Sequence Mismatch:** On macOS, Python's bundled standard-library `readline` module links against Apple `libedit` rather than GNU Readline (empirically verified on both `/opt/homebrew/opt/python@3.14/bin/python3.14` and `~/.platodoom/venv/bin/python`). Different macOS terminal emulators transmit different byte sequences for `Option+Left` / `Option+Right` (`ESC b` / `ESC f`, CSI `ESC [ 1 ; 3 D` / `ESC [ 1 ; 3 C`, `ESC [ 1 ; 9 D` / `ESC [ 1 ; 9 C`, or Option-as-character dead-key sequences). Without explicit handling of standard terminal escape sequences and ANSI-aware prompt width accounting, the cursor fails to navigate cleanly and raw escape bytes or shifted cursor columns corrupt the editable prompt line.
3. **ANSI Color Codes Inside Raw Prompt String:** The REPL prompt embeds raw ANSI SGR color sequences directly into the prompt string passed to `input()` without non-printing escape delimiters, causing line-editor column calculations to drift during cursor movement and line wrapping.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- At the interactive REPL prompt (and interactive text prompts), `Alt/Option+Left` and `Alt/Option+Right` MUST move the cursor smoothly backward and forward by word boundary with zero echoed escape sequences, garbled characters, or encoding hiccups.
- Standard single-character movement (`Left`/`Right`), history navigation (`Up`/`Down`), line boundaries (`Home`/`End`, `Ctrl+A`/`Ctrl+E`), deletion (`Backspace`, `Delete`, `Alt/Option+Backspace`, `Ctrl+W`, `Ctrl+U`), and wrapped multi-line prompt editing MUST all preserve accurate cursor alignment despite ANSI-colored prompt prefixes.
- Must operate consistently across macOS Terminal.app, iTerm2, Ghostty, Warp, Kitty, Alacritty, and VS Code integrated terminal, while remaining fully compatible with non-TTY / piped test inputs.

#### Edge Cases & Failure Modes
- **Multi-byte UTF-8 input (emojis, CJK, accented characters, smart quotes):** Word/character cursor jumps MUST operate on logical characters/graphemes without splitting multi-byte UTF-8 codepoints.
- **Bracketed paste:** Pasting multi-line or long text into the prompt MUST NOT trigger false escape/navigation commands or corrupt the cursor.
- **Line wrapping across terminal width:** Cursor movement back onto previous wrapped visual lines MUST remain visually aligned with the edited buffer.

---

### 2.4 Issue 4 — Missing `Ctrl+O` Shortcut to Expand/Collapse Agent Chain of Thought (CoT)

#### Observed Defect (`{functionality}`)
The interactive REPL currently streams and prints every line of the model's Chain of Thought (`╭─ Reasoning ─── ... ╰───`) unconditionally and permanently to the terminal. Pressing `Ctrl+O` has no effect—the operator cannot collapse verbose reasoning to keep the terminal readable, nor expand collapsed reasoning on demand.

#### Empirical Architectural Cause (Descriptive Only)
No `Ctrl+O` (`0x0F`) key handling or CoT collapsed/expanded display state exists anywhere in the REPL. During turn execution, the TTY watcher thread exclusively monitors for bare `Esc` (`0x1B`) cancellation and ignores all other control keys; between turns, the prompt reader has no keybinding for `Ctrl+O`; and the stream renderer writes CoT tokens directly to stdout without maintaining a toggleable display representation.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- Pressing `Ctrl+O` MUST toggle the visibility of the agent's Chain of Thought between **collapsed** (a clean, compact single-line indicator showing reasoning status/length and the `Ctrl+O` hint) and **expanded** (full reasoning content displayed cleanly).
- Toggling via `Ctrl+O` MUST work responsively both while a turn is actively streaming reasoning and when reviewing the latest reasoning block at the interactive prompt, with `< 100 ms` visual feedback latency.
- Collapsing CoT is strictly a **display-layer** state: `100%` of the model's reasoning content MUST remain preserved verbatim in the session transcript and in memory (preserving full parity with downstream RSI/logging contracts and allowing instant re-expansion via `Ctrl+O`).
- Toggling `Ctrl+O` MUST NEVER interrupt or cancel the active generation, corrupt the terminal input mode, drop typed prompt characters, or interfere with `Esc` interruption or `[y/a/n]` tool-approval prompts.

#### Edge Cases & Failure Modes
- **Model emits zero reasoning (non-thinking model or thinking disabled):** Pressing `Ctrl+O` either cleanly toggles the session's default CoT visibility preference with a subtle status indication or no-ops cleanly without corrupting the prompt.
- **Multi-step agentic turns with multiple CoT blocks interleaved with tool calls:** Toggling `Ctrl+O` respects the current visibility preference consistently across reasoning steps in the turn.
- **Non-TTY / piped / `--json` / one-shot modes:** `Ctrl+O` interactive TTY handling MUST remain inactive so scripted and CI runs are unaffected.
- **Terminal exit / `Ctrl+C` / crash:** Terminal raw/cbreak attributes MUST always be restored cleanly.

---

### 2.5 Issue 5 — `/clear` Resets Conversation Without Wiping the Terminal Screen

#### Observed Defect (`{correctness}` / `{functionality}`)
When the operator runs `/clear` inside an active REPL session, `platodoom` starts a new internal conversation and prints a confirmation line (`Saved previous conversation (...) and started a fresh conversation on active model=...`), **but the entire previous conversation remains visible on screen above the prompt**. The operator expects `/clear` to behave like AGY's `/clear`: wiping the terminal viewport cleanly so a fresh new chat is displayed on a clean screen.

#### Empirical Architectural Cause (Descriptive Only)
The interactive REPL does not perform any terminal viewport clear or welcome-header redraw on `/clear`. It forwards `/clear` directly to the session state-reset command and prints the returned text message inline below the existing terminal output.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- Invoking `/clear` inside an interactive TTY REPL session MUST:
  1. Preserve/save the previous conversation on disk if it had `>= 1` user turn (zero data loss; zero empty stub saved if `0` prior turns) and retain the active warm GPU endpoint and loaded model with **zero reprovisioning**.
  2. Wipe the visible terminal viewport (and clear scrollback cleanly on interactive terminals) so previous conversation messages, reasoning blocks, and tool output are no longer visible on screen.
  3. Render a clean, fresh-session header (consistent with a new chat view showing active model, GPU tier, workflow/access mode, and concise fresh-chat status) followed by a clean prompt ready for Turn 1 of the new conversation.
- In non-TTY / scripted / `--json` modes, `/clear` MUST NOT emit stray raw terminal control sequences that corrupt machine-readable output.

#### Edge Cases & Failure Modes
- **`/clear` invoked on an already empty conversation (`0` turns):** Still clears the terminal screen and redraws the clean fresh-chat view without saving an empty junk session to `/resume`.
- **`/clear` invoked after `Esc` interruption or error output:** Clears error noise and resets active conversation context cleanly so the next prompt starts truly fresh.
- **`/clear` while warm-attached as borrower or owner:** Must NOT release or tear down the active warm GPU endpoint or evict the active model.

---

### 2.6 Issue 6 — Vision Mode Is Non-Functional End-to-End Across All Models (Not Unique to Qwen4)

#### Observed Defect (`{errors}` / `{correctness}` / `{functionality}`)
Although **8 of the 13 priority catalog models** are advertised as multimodal / vision-capable (`qwen3.8-27b`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`, `qwen-9b`, `qwen-27b`, `qwen-35b-moe`, and `qwen-122b-moe`), **multimodal Vision does not actually work end-to-end for any model in the `platodoom` CLI**:

1. **Every Default Startup Boots Text-Only (`Vision: OFF (text-only)`):** Launching `platodoom` (or `platodoom -m <alias>`) never asks whether to enable Vision and always boots with Vision disabled—across `qwen3.8-27b`, Qwen3.5, Qwen4, and all other catalog models.
2. **Attempting to Enable Vision Fails at Boot (Concrete Observed Failure):** Requesting Vision (`Vision? [y/N]: y`) during `/model` (for example, on `qwen4-obliteratus-35b` on `A100-40GB High-RAM`) boots a full Colab VM, runs setup and weight download, and then fatally crashes in Cell 4 and immediately unassigns the Colab runtime.
3. **No End-to-End Image Input Surface Exists in the Terminal:** Even if a model endpoint were running with Vision enabled, the interactive `platodoom` terminal offers the operator no direct way to attach, paste, drop, or submit an image alongside a chat prompt for any model.

**Verbatim Observed Failure Example:**
```text
[colab-preflight][platodoom-chat-11152f9c] Offline: Headless Colab fatal rejection in cell4
(NVIDIA A100-SXM4-40GB (39.5 GiB VRAM · sm_80 · A100)): Initial dual-engine slot boot failed:
Vision mode requested for GGUF 'qwen4-obliteratus-35b', but multimodal projector (mmproj*.gguf)
is missing. (runtime_unassign=True)

[platodoom error] Colab provisioning failed for /Users/diesel/Desktop/platodoom-cli: Headless
Colab fatal rejection in cell4 (NVIDIA A100-SXM4-40GB (39.5 GiB VRAM · sm_80 · A100)): Initial
dual-engine slot boot failed: Vision mode requested for GGUF 'qwen4-obliteratus-35b', but
multimodal projector (mmproj*.gguf) is missing. (runtime_unassign=True)
```

#### Empirical Architectural Cause Across the Entire Model Catalog (Descriptive Only)
End-to-end audit across all layers of `platodoom`—from CLI startup and interactive REPL input through session orchestration, Colab notebook staging, `vLLM` / `llama.cpp` serving, and the agent harness—confirms that Vision failure is **system-wide across all models**, not isolated to Qwen4:

1. **Zero Direct User Image-Input Capability in the CLI / REPL (Affects All Models):**
   - The interactive `platodoom` REPL and CLI expose no user-facing mechanism to pass images to any model—no image attachment command, no CLI image flag, no clipboard image paste support, and no drag-and-drop / path-based multimodal image attachment parsing.
   - Prompts submitted from `platodoom` to the agent harness transmit plain text strings exclusively, with no multimodal image payload channel attached to user turns.
2. **Vision Is Unconditionally Disabled on Initial Startup Across All Models:**
   - The interactive `Vision? [y/N]:` prompt is wired solely inside the mid-session `/model` slash command and is never invoked on initial `platodoom` startup (neither bare `platodoom` nor `platodoom -m <alias>`).
   - Because no vision flag is collected on launch, every fresh Colab boot resolves vision to disabled by default—passing `--language-model-only` to `vLLM` and omitting `--mmproj` from `llama.cpp` for **every** vision-capable model (including default `qwen3.8-27b`, `qwen-9b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, and all `qwen4-*` models).
3. **Cannot Toggle Vision ON for the Already-Active Model Inside the REPL (Affects All Models):**
   - When a model is already resident on the active endpoint in text-only mode (`Vision: OFF`), opening `/model` and re-selecting that same model treats the model as already loaded and suppresses the `Vision? [y/N]:` prompt entirely. Combined with the absence of any dedicated `/vision` toggle command, the user has no interactive way to enable Vision on their active model without switching to a different model or restarting with an undocumented CLI flag.
4. **Cached GGUF Checkpoints Bypass `mmproj*.gguf` Verification & Download (Affects All GGUF Models):**
   - During Colab checkpoint staging (Cell 3), fast cache validation for Google Drive and local disk checks only that the primary model `.gguf` file exists and discards any check for a multimodal projector (`mmproj*.gguf`), even when Vision mode is requested.
   - As a result, **any** vision-capable GGUF model (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`) previously cached in text-only mode reuses its projector-less cache without downloading `mmproj*.gguf`, then crashes fatally in Cell 4 with `multimodal projector (mmproj*.gguf) is missing` and unassigns the runtime.
5. **Engine & Artifact Selection Ignores Vision Requirements (Affects Both `vLLM` and `llama.cpp` Paths):**
   - Automatic dual-engine selection (both locally and in Colab Cell 2) does not verify that a chosen artifact actually provides multimodal components (`mmproj*.gguf` for `llama.cpp`; `preprocessor_config.json` + vision tower weights for `vLLM`) when Vision is requested.
   - For `qwen4-obliteratus-35b` on `A100-40GB`, all three declared GGUF artifacts lack `mmproj*.gguf`, yet the selector picks the projector-less GGUF over the `vLLM` online-quantized safetensors path (which does include the vision tower) and fails only after a full Colab boot.
   - For non-Qwen4 `vLLM` checkpoints (especially community 4-bit quantized repos used on `T4`, `L4`, and `A100-40GB`), Cell 3 checkpoint verification checks only `config.json` and `.safetensors` (never `preprocessor_config.json`), whereas Cell 4 fatally rejects Vision boot if `preprocessor_config.json` is absent—causing late post-boot failures rather than pre-boot truth.
   - In multi-model stacks, Cell 3 staging does not forward `mmproj` artifact identifiers at all.
   - On `T4` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`) and `A100-40GB` (`qwen-122b-moe`), the `llama.cpp` GGUF vision path is additionally blocked pre-boot by Issue #7's legacy VRAM-only gate.
6. **Session Vision State Is Not Explicitly Propagated to the Agent Harness (Affects All Models):**
   - When executing turns, the session does not explicitly propagate its requested/active vision toggle to the agent harness; the harness infers image-input capability only opportunistically if the live `/v1/models` probe record exposes a vision flag or `input_modalities` list, otherwise silently registering the model as text-only (`["text"]`).

#### System-Wide Vision Status Audit Across All 8 Advertised Vision Models

| Advertised Vision Model | Startup Default | Interactive Toggle on Active Model | `vLLM` Serving Path Gaps | `llama.cpp` GGUF Path Gaps | Direct CLI/REPL Image Input |
|---|---|---|---|---|---|
| **`qwen3.8-27b`** (default) | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Unverified `preprocessor_config.json` on Q4 AWQ cache; default startup passes `--language-model-only` | `T4` blocked by Issue #7; cached GGUF skips `mmproj` verification -> Cell 4 crash | **Missing** |
| **`qwen-9b`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Unverified `preprocessor_config.json` on Q4 AWQ; default startup passes `--language-model-only` | No GGUF artifact declared | **Missing** |
| **`qwen-27b`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Unverified `preprocessor_config.json` on Q4 AWQ; default startup passes `--language-model-only` | `T4` blocked by Issue #7; cached GGUF skips `mmproj` verification -> Cell 4 crash | **Missing** |
| **`qwen-35b-moe`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Unverified `preprocessor_config.json` on Q4 GPTQ; default startup passes `--language-model-only` | `T4` blocked by Issue #7; cached GGUF skips `mmproj` verification -> Cell 4 crash | **Missing** |
| **`qwen-122b-moe`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Unverified `preprocessor_config.json` on Q4 GPTQ; default startup passes `--language-model-only` | `A100-40GB` blocked by Issue #7; cached GGUF skips `mmproj` verification -> Cell 4 crash | **Missing** |
| **`qwen4-35b-official`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Incompatible on `A100-40GB`; default startup passes `--language-model-only` on `A100-80GB+` | No GGUF artifact declared | **Missing** |
| **`qwen4-cyberfrost-35b`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Default startup passes `--language-model-only` on all tiers | Cached GGUF skips `mmproj` verification -> Cell 4 crash | **Missing** |
| **`qwen4-obliteratus-35b`** | Forced `Vision: OFF` | Blocked by `/model` prompt suppression | Default startup passes `--language-model-only` on `A100-80GB+` | All 3 GGUF artifacts lack `mmproj*.gguf` -> guaranteed Cell 4 crash on `A100-40GB` | **Missing** |

#### Expected Observable `{functionality}` & `{correct required outputs}`
- **True End-to-End Vision Across All Vision-Capable Catalog Models:** Vision MUST actually work—not merely display a menu tag or prompt—across every catalog model advertised as vision-capable, spanning initial launch, mid-session toggling, Colab serving (`vLLM` and `llama.cpp`), agent-harness capability registration, and actual user image submission in the CLI/REPL.
- **Usable Vision Activation & Toggling:** Operators MUST be able to enable Vision cleanly both at startup and mid-session (including toggling Vision ON/OFF on the currently active model without having to switch away or restart manually), with truthful `Vision: ON` / `Vision: OFF (text-only)` state reflected across the welcome banner, `/status`, and the live serving endpoint.
- **Direct Image Submission in the CLI/REPL:** When Vision is active, operators MUST have a clear, working way to provide images to the model from the `platodoom` CLI/REPL and receive accurate visual understanding responses grounded in the submitted image content.
- **Truthful Artifact & Cache Verification Before Boot:** Whenever Vision is enabled, the system MUST select an engine and artifact that genuinely includes verified multimodal components (vision tower + preprocessor config for `vLLM`, or verified `mmproj*.gguf` projector for `llama.cpp`), fetch missing `mmproj*.gguf` or vision preprocessor files even when text-only weights were previously cached, and fail fast locally in `< 1 s` *before* booting Colab if no vision-capable artifact exists for a specifically requested `(model, tier, engine)` combination.
- **Honest Capability Advertisement:** Models or engine/tier paths that cannot genuinely serve Vision MUST NOT falsely advertise or accept Vision only to fail mid-boot in Cell 4.

#### Edge Cases & Failure Modes
- **Cached text-only GGUF on Google Drive or local disk followed by a Vision-ON launch:** Must detect the missing `mmproj*.gguf` and fetch it cleanly rather than treating the text-only cache as valid and crashing in Cell 4.
- **Switching from `Vision: OFF` to `Vision: ON` (or vice versa) on the same active model:** Must reload the serving slot with the requested vision mode cleanly instead of silently treating the active text-only slot as already matching.
- **Explicit `--engine llama.cpp --vision` on an artifact lacking `mmproj*.gguf` (or `--vision` on a text-only model such as `qwen-14b`/`qwen-8b`/`qwen-4b`/`qwen-30b-moe`):** Must reject locally pre-boot in `< 1 s` with a precise, actionable diagnostic and zero Colab VM allocation.
- **Submitting an image while Vision is OFF (or on a text-only model):** Must surface an immediate, clear diagnostic explaining that Vision is currently disabled (or unsupported by the active model) rather than silently stripping the image or sending raw binary garbage as text.
- **Warm GPU running text-only (`Vision: OFF`) while user explicitly requests `--vision`:** Must clearly report the mismatch rather than silently serving text-only under a `Vision: ON` banner.

---

### 2.7 Issue 7 — Model Selection Pre-Flight Memory Rejection (`Insufficient GPU 1 memory`) Bypassing `vLLM` / `llama.cpp`

#### Observed Defect (`{errors}` / `{correctness}`)
When switching models via `/model` (for example, selecting `[13] qwen-122b-moe` from a session showing `A100`), the CLI first confirms that the switch succeeded (`[hot_swap, gpu=A100]`), and then immediately fails on the user's next prompt (`Hi`) with a local VRAM-insufficiency error:

**Verbatim Observed Transcript:**
```text
Model [1-13 or alias, Enter=qwen3.8-27b]: 13
Vision? [y/N]: N
Switched model: qwen3.8-27b -> qwen-122b-moe (Qwen/Qwen3.5-122B-A10B) [hot_swap, gpu=A100, messages_preserved=1].
platodoom [BUILD | workspace-write] (qwen-122b-moe · A100)> Hi

[platodoom error] Insufficient GPU 1 memory on A100 (39.50 GiB usable VRAM): active models [qwen-122b-moe@Q4 (n=1, 67.7 GiB)] require 67.65 GiB weights.
```

#### Direct Factual Answer: Why Aren't `vLLM` / `llama.cpp` Handling This?
The operator specifically asked: *"When selecting some models, errors appear— Shouldn't vLLM/llama.cpp handle this? Explain why it isn't?"*

**Empirical Root Reality:**
**Neither `vLLM` nor `llama.cpp` is ever reached or invoked when this error happens.** The failure is raised **locally inside `platodoom`'s own client-side Colab routing layer before any Colab runtime is booted or contacted**, due to three compounding architectural contradictions inside `platodoom`:

1. **Split-Brain Validation Between the Dual-Engine Selector and the Legacy Multi-Model VRAM Allocator:**
   - The `/model` menu explicitly advertises that `qwen-122b-moe` runs on `A100-40GB High-RAM` via `llama.cpp` hybrid GPU+CPU offload (`71.28 GiB Q4_K_M GGUF hybrid on A100-40GB High-RAM`).
   - During `/model 13`, the session's compatibility check consults the **dual-engine selector**, which sees that `vLLM Q4` (`67.65 GiB`) exceeds `39.50 GiB` VRAM and therefore approves **`llama.cpp` (`Q4_K_M`, `hybrid_gpu_cpu_offload`)** across `39.50 GiB VRAM + 77.8 GiB High-RAM = 117.3 GiB`.
   - However, when the user then sends `Hi` and Colab provisioning runs, the provisioning router passes the single-model request (`{"qwen-122b-moe": 1}`) through a **separate, legacy VRAM-only allocation gate** that:
     - **never consults** the dual-engine selector,
     - **only looks up `vLLM` weight variants** (`qwen-122b-moe@Q4 = 67.65 GiB`),
     - **checks VRAM only** (`weights_gib <= usable_vram_gib - 1.5`, i.e., `67.65 <= 38.00` -> `False`), completely ignoring `llama.cpp`, GGUF hybrid offload, and Colab's `77.8 GiB` High-RAM host memory, and
     - raises `Insufficient GPU 1 memory on A100 (39.50 GiB usable VRAM)...` locally, aborting before Colab, `vLLM`, or `llama.cpp` ever starts.
2. **Stale Carried-Over GPU Tier Treated as a Hard User Override:**
   - Prior to switching to `qwen-122b-moe`, the session's active tier was `A100` (inherited from `qwen3.8-27b`'s preferred GPU or a prior session state—not necessarily a hard user `--gpu A100` lock).
   - When switching models via `/model 13` without a live endpoint, the session retained `A100` and later passed it to the Colab provisioner as a hard `A100` GPU tier override, pinning `qwen-122b-moe` to a 40GB tier even when its catalog preferred tier is `G4` / `A100-80GB` (and simultaneously causing the legacy VRAM-only gate to reject `A100`).
3. **False-Positive Switch Confirmation / Delayed Failure:**
   - `/model 13` reported `Switched model: ... [hot_swap, gpu=A100, messages_preserved=1]` even though no live endpoint switch had executed and the upcoming provisioning step was guaranteed to fail locally on the very next turn (`Hi`).

#### Complete Empirically Verified Discrepancy Matrix (All 13 Priority Models)
Probing all 13 catalog models across hardware tiers reveals **four (4) `(model, tier)` combinations** where the dual-engine selector approves `llama.cpp` hybrid GPU+CPU offload, yet the legacy VRAM-only router locally crashes with `Insufficient GPU 1 memory` before `llama.cpp` ever runs:

| Hardware Tier | Model Alias | Dual-Engine Selector Verdict | Legacy Provisioning Router Verdict (Actual Runtime Outcome) |
|---|---|---|---|
| **`A100` (40GB High-RAM)** | **`qwen-122b-moe`** | Compatible: `llama.cpp` (`Q4_K_M`, `hybrid_gpu_cpu_offload`) | **FAILS LOCALLY (`{errors}`):** `Insufficient GPU 1 memory on A100 (39.50 GiB usable VRAM): active models [qwen-122b-moe@Q4 (n=1, 67.7 GiB)] require 67.65 GiB weights.` |
| **`T4` (16GB VRAM)** | **`qwen3.8-27b`** | Compatible: `llama.cpp` (`Q4_K_M`, `hybrid_gpu_cpu_offload`) | **FAILS LOCALLY (`{errors}`):** `Insufficient GPU 1 memory on T4 (15.00 GiB usable VRAM): active models [qwen3.8-27b@Q4 (n=1, 17.9 GiB)] require 17.90 GiB weights.` |
| **`T4` (16GB VRAM)** | **`qwen-27b`** | Compatible: `llama.cpp` (`Q4_K_M`, `hybrid_gpu_cpu_offload`) | **FAILS LOCALLY (`{errors}`):** `Insufficient GPU 1 memory on T4 (15.00 GiB usable VRAM): active models [qwen-27b@Q4 (n=1, 17.5 GiB)] require 17.50 GiB weights.` |
| **`T4` (16GB VRAM)** | **`qwen-35b-moe`** | Compatible: `llama.cpp` (`Q4_K_M`, `hybrid_gpu_cpu_offload`) | **FAILS LOCALLY (`{errors}`):** `Insufficient GPU 1 memory on T4 (15.00 GiB usable VRAM): active models [qwen-35b-moe@Q4 (n=1, 17.7 GiB)] require 17.70 GiB weights.` |

Additionally, models that genuinely cannot fit on a carried-over tier under *either* engine (e.g., `qwen4-35b-official` on `A100-40GB`, or `qwen4-*` / `qwen-122b-moe` on `L4`/`T4`) suffer from stale GPU-tier carryover when the user did not explicitly pin a GPU tier.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- **Single Truthful Eligibility Authority:** Model selection, `/model` switching, and Colab provisioning MUST agree 100% on whether a model can run on a given tier via `vLLM` (VRAM-resident / PLE offload) or `llama.cpp` (hybrid GPU VRAM + High-RAM CPU offload). Client-side legacy vLLM-only VRAM gates MUST NEVER block models that `llama.cpp` is explicitly authorized to serve via hybrid GPU+CPU offload (`--fit on`).
- **Native Engine Ownership of Memory Placement:** Once a valid `(model, engine, artifact, tier)` combination is selected, actual layer splitting, KV-cache allocation, and runtime memory placement belong natively to `vLLM` or `llama.cpp`, not conflicting client-side VRAM-only rejections.
- **No False-Positive `[hot_swap]` Confirmation:** `/model` MUST accurately reflect whether an actual live endpoint switch occurred versus a deferred/pending tier transition, and MUST NOT claim a model switch succeeded only to fail immediately on the next prompt due to a local client-side check.
- **Clean Hardware Tier Routing When Unpinned:** When the user switches models without having explicitly pinned a GPU tier (e.g., no `--gpu` or `/gpu` override), switching to a larger model MUST NOT remain falsely locked to the previous smaller model's GPU tier.

#### Edge Cases & Failure Modes
- **User explicitly pins `--gpu` / `/gpu` to an incompatible tier (e.g., `qwen4-35b-official` on `A100-40GB`):** Must reject truthfully and immediately at selection/switch time with actionable eligible tiers rather than deferring to a confusing failure later.
- **Co-resident multi-model stacks (`x = 2..3`):** Must continue enforcing genuine multi-model single-GPU capacity limits without falsely rejecting single-model `llama.cpp` hybrid runs.
- **Live warm GPU cannot hold switched model in-place:** Must clearly distinguish between an in-place engine switch (`vLLM` <-> `llama.cpp` on the same VM when physically feasible) versus requiring a higher-tier / isolated GPU transition.

---

### 2.8 Issue 8 — Unbounded Index-Based `/resume` Conversation List Instead of 10-Item Arrow-Scrollable Picker

#### Observed Defect (`{functionality}`)
When invoking `/resume` (inside the REPL) or `platodoom --resume` (from the shell), `platodoom` dumps **every single saved conversation** to the terminal in one unbounded vertical list and forces the user to manually type an index number, title substring, or `'latest'` to select one. As conversation history grows past dozens of sessions, the picker floods the terminal screen and requires cumbersome manual index entry.

#### Empirical Architectural Cause (Descriptive Only)
Both the interactive REPL `/resume` handler and the top-level CLI `--resume` flag format the full saved conversation list statically with no pagination or viewport window limit, and read selection via a plain line-input text prompt (`Resume conversation [1-N, title, 'latest', or Enter/q to cancel]:`) rather than an interactive scrollable arrow-key list widget.

#### Expected Observable `{functionality}` & `{correct required outputs}`
- Invoking `/resume` (with no argument) or `platodoom --resume` (with no argument) in an interactive TTY MUST render a bounded viewport showing **at most 10 saved conversations at a time**.
- The operator MUST be able to navigate through the entire saved conversation list (including items beyond the visible 10) by scrolling up and down using **Up/Down arrow keys**, with a clearly visible active selection highlight and scroll/position indicator (e.g., showing how many conversations exist above/below or current position `M of N`).
- Pressing `Enter` MUST immediately resume the currently highlighted conversation on the active model and GPU (displaying the resumed summary and last-turn preview), without requiring the user to type a numeric index.
- Pressing `Esc`, `q`, or `Ctrl+C` MUST cancel the picker cleanly, restore terminal state completely, and return to the REPL prompt (or exit cleanly for `platodoom --resume`) with zero lingering artifacts.
- Direct parameterized invocations (`/resume <slug|title|latest>` and `platodoom --resume <slug|title|latest>`) and non-TTY / `--json` paths MUST remain cleanly supported without hanging on interactive key reads.

#### Edge Cases & Failure Modes
- **`0` saved conversations:** Displays `"No saved conversations found."` cleanly without entering interactive picker mode.
- **`1` to `10` saved conversations:** Displays only the actual saved count (`<= 10` rows) with arrow navigation bounded cleanly to `[0, count - 1]`.
- **`> 10` saved conversations (e.g., 15, 50, 200+):** Viewport remains strictly capped at `10` visible rows at all times; scrolling past the bottom or top visible row smoothly shifts the 10-item window (no terminal scrollback flooding or duplicate redrawn tables).
- **Narrow or short terminal window:** Titles and metadata truncate gracefully to terminal width without wrapping rows and breaking redraw height.
- **Currently active session in list:** Remains clearly marked (e.g., `[active]`) while navigating.
- **Corrupt session metadata file on disk:** Skipped with a non-fatal warning without crashing the scrollable picker.

---

### 2.9 Issue 9 — Cluttered `platodoom-cli` GitHub Repository Root & Tracked Internal Artifacts

#### Observed Defect (`{functionality}` / `{correctness}`)
The public `platodoom-cli` GitHub repository (`https://github.com/LuisP1028/platodoom-cli`) presents a noisy, disorganized top-level directory listing cluttered with internal development specifications, multi-run agent handoff/wayfinder dumps, dated run assets, test directories, and domain-specific film style/channel files mixed directly at the repository root—plus untracked demo/scan clutter sitting in the local workspace root.

#### Empirical Repository Audit (Tracked on `origin/main` vs. Local Workspace)

**A. Tracked at Repository Root on `origin/main` Today (`26` top-level entries):**

| Top-Level Entry (Tracked) | File Count / Size | Nature & Clutter Assessment | Runtime / Packaging Coupling Observed |
|---|---|---|---|
| `functional_specification_003.md`, `004`, `005`, `006`, `007`, `010` | 6 tracked (+17 untracked locally = 23 specs at root) | Internal requirement specs cluttering repository root | **None** (not packaged in npm `package.json`; purely internal documentation) |
| `wayfinder/` | 36 tracked files (`3.3 MB` / 12 run dirs locally) | Internal dated Sandcastle agent wayfinder run logs (`20261204T...` etc.) | **Not packaged in npm**; Sandcastle runtime writes run artifacts per-workspace dynamically, so historical runs do not belong tracked in git |
| `handoff/` | 52 tracked files (`284 KB` / 12 run dirs locally) | Internal dated agent handoff bundles (`20261204T...` etc.) | **Not packaged in npm**; historical agent run outputs do not belong tracked in git |
| `assets/` | 7 tracked files (`140 KB`) | Single dated internal run directory (`assets/20261205T005125-926-f9wu/`) | **Not packaged in npm**; stale historical run output |
| `tests/` | 18 tracked files (`856 KB`) | Automated test suite at root | Not packaged in npm; standard repo test directory (operator flagged root clutter alongside specs/wayfinder/styles) |
| `styles/` | 3 tracked files (`12 KB`: `claymation.md`, `photorealistic.md`, `ps2.md`) | `platodoom films` default visual stylization bank | **Actively coupled at runtime & in npm `package.json`** (`"files"` includes `"styles/"`; loaded by film channel/bundle modules) |
| `channels/` | 1 tracked file (`channels/knightcore/theatrics.md`) | `platodoom films` starter channel theatrics | **Actively coupled at runtime & in npm `package.json`** (`"files"` includes `"channels/"`; loaded by film channel/bundle/compiler modules) |
| `platodoom/`, `bin/`, `src/`, `scripts/`, `curation/`, `notebooks/`, `server/`, `web/`, `docs/` | Core CLI, serving, film studio, web, docs | Core project modules & subdirectories | Actively packaged / used by CLI, Colab serving, server, and GitHub Pages |
| `README.md`, `LICENSE`, `package.json`, `requirements.txt`, `LANGUAGE.md`, `.gitignore`, `.github/` | Standard root metadata | Standard repository root files | Core repository metadata & CI |

**B. Untracked Working-Tree Clutter Sitting at Local Root (Not Ignored by `.gitignore`):**
- `17` additional untracked `functional_specification_*.md` files (`001`, `002`, `008`, `009`, `011`–`023`)
- `6` additional untracked dated run directories under `wayfinder/` and `handoff/`
- `.sandcastle/` (including worktrees) and `logs/` (neither listed in `.gitignore`)
- `17` unrelated security-scan / demo files (`nmap_demo.sh`, `nmap_advanced_demo.sh`, `nmap_demonstration_summary.md`, `nmap_reference_guide.md`, `parse_nmap_output.py`, `network_discovery.txt`, `quick_service_scan.txt`, `service_scan.txt`, `tcp_connect_scan.txt`, `phase1_*`..`phase5_*`)

#### Expected Observable `{functionality}` & `{correct required outputs}`
- The public `platodoom-cli` GitHub landing page MUST present a clean, immediately legible open-source repository root free of internal agent run dumps (`wayfinder/`, `handoff/`, single-run `assets/<run_id>/`), scattered root-level `functional_specification_*.md` files, and unrelated scratch/demo files.
- Repository ignore rules MUST prevent future internal agent/run/log outputs (such as `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, and scratch files) from accidentally resurfacing in `git status` or being committed to the public GitHub repository.
- Any reorganization or relocation of tracked assets that are actively referenced at runtime or packaged in `package.json` (specifically `styles/`, `channels/`, and test discovery paths) MUST preserve `100%` runtime `{functionality}` for `platodoom`, `platodoom films`, `npm pack` / global install, and the automated test suite—zero broken relative paths or missing packaged assets.

#### Edge Cases & Failure Modes
- **Runtime path resolution for `styles/` and `channels/`:** If moved out of the repository root (e.g., under a cohesive internal package/data directory), all runtime callers and npm package distribution files MUST remain completely synchronized so installed users experience zero missing-file `{errors}`.
- **Sandcastle / RSI dynamic run outputs:** Runtime generation of `wayfinder/<run_id>/` or `handoff/<run_id>/` inside a user's workspace MUST continue working cleanly without dirtying the git working tree of `platodoom-cli`.
- **README accuracy:** The GitHub landing `README.md` MUST accurately reflect the repository's clean top-level layout and current model catalog/CLI capabilities.

---

## 3. Operational & Performance Budgets

| Area | Mandatory Operational Constraint |
|---|---|
| **Warm-GPU Attachment (Issue 2)** | Discovering and adopting the active model on a healthy warm Colab GPU MUST complete in `< 1.0 s` with `0` unnecessary model evictions, `0` duplicate attachment notices, and `100%` consistent GPU tier labeling across all UI elements. |
| **`Esc` Interruption & Context Continuity (Issue 1)** | Pressing `Esc` MUST halt active output promptly (`<= 500 ms` terminal halt feedback) while preserving `100%` conversational continuity on the next turn and `0` protocol/tool-call history corruption errors. |
| **REPL Line Navigation & `Ctrl+O` (Issues 3 & 4)** | `Alt/Option+Arrows` cursor movement and `Ctrl+O` CoT expand/collapse toggling MUST respond perceptibly instantaneously (`< 100 ms`) with `0` leaked raw ANSI escape characters and guaranteed terminal state restoration on exit/signal. |
| **`/clear` Viewport Reset (Issue 5)** | `/clear` MUST save non-empty prior sessions, wipe the terminal viewport, and redraw the clean fresh-chat header in `< 200 ms` with `0` Colab reprovisioning and `0` GPU eviction. |
| **Pre-Boot Vision & Model/Engine Gates (Issues 6 & 7)** | Any genuinely incompatible `(model, hardware_tier, vision, engine)` request MUST fail fast locally in `< 1.0 s` (`0` wasted Colab VM allocations, `0` wasted multi-GiB downloads, `0` Cell 4 fatal crashes). Conversely, any model/tier pair supported natively by `vLLM` or `llama.cpp` MUST NEVER be blocked by a contradictory client-side memory gate. |
| **`/resume` Scrollable Picker (Issue 8)** | Opening and scrolling through saved conversations MUST render strictly `<= 10` items per viewport with `< 50 ms` per-keypress redraw latency even with `100+` saved sessions on disk. |
| **GitHub Repo Cleanliness (Issue 9)** | Zero historical `wayfinder/`, `handoff/`, single-run `assets/`, or scattered root `functional_specification_*.md` files polluting the public GitHub root, with `100%` passing automated tests and intact `npm` packaging. |

---

## 4. Consolidated Cross-Cutting Edge Cases & Failure Modes

1. **TTY vs. Non-TTY Execution Isolation:** All terminal-interactive behaviors (Issues 3, 4, 5, 8) MUST detect non-TTY / redirected / `--json` / one-shot `-p` execution cleanly and fall back without emitting raw screen-clear escapes, hanging on raw key reads, or breaking automated tests.
2. **Terminal State Restoration Under Signals & Exceptions:** Every interactive key-handling mode (`Esc` watcher, `Ctrl+O` toggle, line editor, `/resume` arrow picker) MUST unconditionally restore prior terminal attributes on normal completion, `Esc`, `Ctrl+C`, `EOF`, `SIGTERM`, and unexpected exceptions.
3. **Fail-Fast Truthfulness Over Silent Fallbacks (`RULE[user_global]`):**
   - Never claim `Switched model ... [hot_swap]` when no switch occurred or when provisioning will immediately fail (Issue 7).
   - Never boot Colab and download multi-GiB GGUF weights when Vision was requested on an artifact lacking `mmproj*.gguf` (Issue 6).
   - Never print contradictory hardware tier labels (`A100-40GB High-RAM` vs `A100-80GB` vs `A100`) for the same live endpoint (Issue 2).
   - Never silently discard the user's interrupted conversation context and let the model hallucinate missing context on the next turn (Issue 1).
4. **Warm Lease Safety:** Adopting an active warm GPU's model by default (Issue 2) and clearing the chat viewport via `/clear` (Issue 5) MUST strictly honor owner/borrower lease isolation—never tearing down or evicting another active session's GPU.

---

## 5. Objectively Measurable `{correct required outputs}` Acceptance Matrix

| Issue # | Verification Scenario | Measurable `{correct required outputs}` |
|---|---|---|
| **1** | Start fresh chat -> ask topic-specific question -> press `Esc` during long Reasoning/CoT -> ask follow-up referencing "it" / "this device". | `[platodoom] Response interrupted (Esc).` returns cleanly to prompt; on next turn, model directly references and answers in context of the interrupted Turn 1 topic with `0` "I have no prior context" responses and `0` session-protocol errors. |
| **2** | Keep warm Colab GPU serving non-default model (e.g., `qwen4-obliteratus-35b` on `A100-80GB`) -> launch bare `platodoom` (no `-m`). | Session attaches in `< 1.0 s` to `qwen4-obliteratus-35b` (not reverted to `qwen3.8-27b`), prints `[platodoom] Warm-attached...` **exact count = 1**, and displays identical physical GPU tier across banner, notice, `/status`, and prompt. |
| **3** | At interactive REPL prompt on macOS, type a multi-word line and press `Option+Left` / `Option+Right` (`Alt+Arrows`) repeatedly, then insert/edit words mid-line. | Cursor moves cleanly to exact word boundaries with `0` raw escape bytes (`[1;3D`, `^[b`, etc.) echoed, `0` visual column drift, and exact edited string submitted on `Enter`. |
| **4** | Run a turn on a reasoning model; press `Ctrl+O` during streaming and again after turn completion. | CoT transitions cleanly between collapsed summary and full expanded reasoning on each `Ctrl+O` press (`< 100 ms`), generation is NOT cancelled, prompt remains intact, and `100%` verbatim CoT remains recorded in session logs. |
| **5** | Complete `>= 1` turn in REPL, then invoke `/clear`. | Previous conversation is saved and discoverable via `/resume`; terminal viewport is wiped clean of prior chat output; fresh new-chat header + clean prompt are rendered; warm GPU remains attached with `0` reprovisioning. |
| **6** | Enable Vision on any advertised vision-capable model (both non-Qwen4 models such as `qwen3.8-27b` / `qwen-9b` / `qwen-27b` / `qwen-35b-moe` / `qwen-122b-moe` and Qwen4 models including `qwen4-obliteratus-35b`), at startup or via mid-session toggle on the active model, and submit an image in the REPL. | Zero Cell 4 `mmproj*.gguf` / `preprocessor_config.json` fatal crashes after Colab boot across both fresh and previously cached checkpoints; operator can enable/toggle Vision cleanly (including on the active model) and see truthful `Vision: ON`; operator can submit an image from the CLI/REPL and receive an image-grounded response; any genuinely unsupported `(model, tier, engine)` vision request fails fast locally in `< 1.0 s` pre-boot. |
| **7** | Select `[13] qwen-122b-moe` (and `qwen3.8-27b`/`qwen-27b`/`qwen-35b-moe` on `T4`) via `/model` and send `Hi`. | Zero contradictory client-side `Insufficient GPU 1 memory` rejections for any `(model, tier)` path approved for `llama.cpp` hybrid offload; unpinned `/model` switches do not falsely lock onto a prior smaller model's GPU tier; `/model` never emits false-positive `[hot_swap]` success for a doomed configuration. |
| **8** | Populate `> 10` saved conversations (e.g., `25`), then run `/resume` (and `platodoom --resume`). | Terminal renders strictly `10` visible rows at a time; `Up`/`Down` arrows smoothly scroll across all `25` entries with visible highlight and position indicator; `Enter` resumes the highlighted conversation; `Esc`/`q` cancels cleanly without corrupting terminal state. |
| **9** | Inspect `git ls-tree --name-only HEAD` and GitHub root view of `platodoom-cli`, then run test suite & `npm pack --dry-run`. | Public repository root contains `0` historical `wayfinder/`, `handoff/`, single-run `assets/`, or scattered root `functional_specification_*.md` files; `.gitignore` keeps internal run/log artifacts untracked; automated tests pass and `platodoom` / `platodoom films` packaged assets resolve with `0` missing-path errors. |
