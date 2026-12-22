# platodoom

Standalone open-source terminal AI coding, reasoning, and dual-engine (`vLLM` + `llama.cpp` GGUF) Colab GPU CLI powered by HuggingFace open weights (`qwen3.8-27b` default, plus Qwen4, Qwen3.5 122B MoE, and DeepSeek-R1 families).

## Requirements

- **Node.js 18+**
- **Python 3.10+**
- **Chrome or Brave** (for optional one-click Google Colab browser sign-in)

## Install via npm

```bash
npm install -g platodoom
```

On install, `platodoom` creates an isolated Python virtual environment at `~/.platodoom/venv` with its local runtime dependencies (`selenium`, `webdriver-manager`, `PyYAML`, `pydantic`, `httpx`, `google-genai`, `Pillow`, `numpy`, `scipy`, `google-cloud-storage`).

## Quick Start

Run `platodoom` from **any project directory**:

```bash
cd your-project
platodoom
```

On your first launch:
1. A self-contained `.platodoom/` folder is initialized inside the current directory (automatically excluded from git via `.git/info/exclude`).
2. A **skippable 3-step setup** walks you through:
   - **Step 1 — Google Colab Browser Sign-In:** Opens your browser once to sign into Google Colab (no Google Cloud OAuth app required).
   - **Step 2 — HuggingFace Token (Optional):** Paste your token or press `[o]` to open `huggingface.co/settings/tokens`.
   - **Step 3 — Tunnel Provider (Optional):** Uses free, zero-account **Cloudflare Quick Tunnels** by default, or lets you add an `NGROK_AUTHTOKEN`.
3. Every step can be skipped immediately and revisited anytime via `platodoom auth` or `/auth`.

## Common Commands

```bash
platodoom                     # Launch interactive chat (auto-adopts active warm GPU model, or defaults to qwen3.8-27b)
platodoom auth                # Sign into Google Colab or update HF / tunnel tokens
platodoom auth status         # Show redacted credential & tunnel status
platodoom films               # Launch localhost Google Drive reference uploader GUI (people/scenes/assets)
platodoom models              # List all cataloged Qwen3.8, Qwen4, Qwen3.5 MoE, and DeepSeek-R1 models
platodoom -m qwen-122b-moe    # Launch with a specific model alias (vLLM or llama.cpp GGUF hybrid auto-selected)
platodoom --gpu A100          # Pin a specific Colab hardware tier (or use auto routing)
platodoom --plan              # Start in read-only Plan Mode
platodoom --build             # Start in Build Mode (confirm-writes)
platodoom --resume            # Open 10-item arrow-key scrollable saved conversation picker
platodoom --endpoint URL      # Connect to any OpenAI-compatible /v1 server directly
```

## Inside the REPL

### Slash Commands
- `/model` — interactive numbered model picker (`qwen3.8-27b`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`, `qwen-122b-moe`, `qwen-35b-moe`, `qwen-27b`, `qwen-9b`, `r1-32b`, `r1-14b`, and more) with dual-engine `vLLM` + `llama.cpp` GGUF hybrid routing
- `/gpu [tier|auto]` — pin a Colab hardware tier (`G4`, `H100`, `A100-80GB`, `A100`, `L4`, `T4`, `v6e-1`, `v5e-1`) or run `/gpu auto` to unpin
- `/stack` — configure co-resident multi-model stacks (`x = 2..3`)
- `/plan` / `/build` — switch between read-only analysis and file editing
- `/clear` — save the active conversation, wipe the terminal viewport cleanly, and start a fresh chat without reprovisioning the warm GPU
- `/resume [slug|title|latest]` — open the 10-item arrow-key scrollable conversation picker (`↑`/`↓`, `PgUp`/`PgDn`, `Enter` to resume, `Esc`/`q` to cancel) or jump straight to a conversation
- `/sessions` / `/status` — inspect saved conversations, live GPU tier, engine, and lease status
- `/auth` / `/films` / `/skills` / `/mcp` / `/help` — authentication, studio uploader, standalone skills, MCP servers, and help
- `/exit` or `Ctrl+C` / `Ctrl+D` — save session state, release leases cleanly, and exit

### Interactive Terminal Shortcuts
- **`Alt/Option + Left / Right`** — jump by word boundary cleanly across UTF-8 & ANSI-colored wrapped prompts (`Alt+Backspace` / `Ctrl+W` deletes previous word; `↑`/`↓` recalls history)
- **`Ctrl+O`** — expand or collapse Agent Chain-of-Thought (CoT) reasoning live during streaming or at the idle prompt without interrupting generation or altering persisted transcripts
- **`Esc`** — promptly interrupt an in-flight response while preserving prior conversation context and tool-call protocol integrity for the next turn

## Repository Layout

- `bin/` & `src/` — Node.js CLI entry point (`platodoom`) and programmatic launcher
- `platodoom/` — Core CLI, interactive REPL, pure-stdlib POSIX terminal UI (`terminal_ui.py`), session control plane, catalog SSOT, lease registry, bundle manager, skills, RSI, and films modules
- `curation/` — Colab dual-engine OpenAI-compatible serving supervisor (`vLLM` + `llama.cpp`) and API client
- `scripts/` — `omp` harness adapter, headless Colab provisioning, and runtime utilities
- `notebooks/` — Colab serving (`serve_sandcastle_vllm.ipynb`) and films notebooks
- `channels/` & `styles/` — Runtime style and channel definitions packaged with `platodoom films`
- `server/` & `web/` — Optional films web delivery backend and static frontend
- `tests/` — Automated runtime PTY, loopback HTTP, catalog, and control-plane test suite

## Privacy & Security

- Credentials (`auth.hf_token`, `auth.ngrok_authtoken`) are saved strictly in `.platodoom/config.json` with `0600` file permissions and are never written to git-tracked files or printed in logs.
- Built-in Zero-Trust Guardrails block model tools from reading sensitive files (`~/.ssh`, `~/.aws`, `.platodoom/config.json`, `*.pem`, `*.key`) and redact `.env` secrets automatically.

## License

MIT — see [LICENSE](./LICENSE).
