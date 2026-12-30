# FS-049 Part 1 Stage 2 Reconciliation Index & Verification Summary (`stack-planner`)

**Run ID:** `20261229T232245-073-zcg8`  
**Branch:** `agent/stack-planner-20261229T232245-073-zcg8`  
**Governance:** Strictly Research-Only & Implementation-Free (`functional_specification_049.md` §1.3, §6 `EC-08`, §7.1 #1–#2, #4; `LANGUAGE.md`). Zero application code, tests, scripts, configs, or Part 2 deliverables touched.

---

## 1. Primary Deliverables Produced
- **Mandatory Final Part 1 Research Dossier:** [docs/ompi_harness_tool_hindrance_audit_research.md](file:///Users/diesel/Desktop/platodoom-cli/docs/ompi_harness_tool_hindrance_audit_research.md)
- **Stage 2 Index & Verification Summary:** [wayfinder/20261229T232245-073-zcg8/stack-usage-guide.md](file:///Users/diesel/Desktop/platodoom-cli/wayfinder/20261229T232245-073-zcg8/stack-usage-guide.md)
- **Handoff Manifest:** [handoff/20261229T232245-073-zcg8/stack-planner.txt](file:///Users/diesel/Desktop/platodoom-cli/handoff/20261229T232245-073-zcg8/stack-planner.txt)

## 2. Reconciled Stage 1 Inputs & Evidence Bundles
- Track A (Wrapper, Isolation & Cross-Launcher Audit): `wayfinder/20261229T232245-073-zcg8/codebase-map.md` (`W-01`–`W-17`)
- Track B (Installed `omp/18.22.1` Internals, Schemas & Live Telemetry): `wayfinder/20261229T232245-073-zcg8/api-schemas.md` (`U-01`–`U-16`, `M-01`–`M-11`)
- Redacted JSON Evidence Artifacts:
  - `assets/20261229T232245-073-zcg8/api-schema-mapper-obj1-baseline-evidence.json`
  - `assets/20261229T232245-073-zcg8/api-schema-mapper-models-yml-probe.json`
  - `assets/20261229T232245-073-zcg8/api-schema-mapper-telemetry-forensics.json`

## 3. Stage 2 Direct Source Reconciliations Completed
Direct read-only verification against `platodoom-cli` (`main` `d251b1c`) and `/opt/homebrew/lib/node_modules/@oh-my-pi/pi-coding-agent/src/` (`omp/18.22.1`, Bun `1.4.4`, `MIT`, `330 MB` package / `19.4 MB` `dist/cli.js`) resolved seven Stage 1 discrepancies before finalizing the dossier:
1. **MCP Isolation Breach (`DEF-11` / `W-04` vs. `U-04`):** Verified `--no-extensions` does not disable `<agent_dir>/mcp.json`, while `omp/18.22.1` registers **7** third-party user-home MCP providers (`cursor`, `windsurf`, `claude`, `claude-plugins`, `gemini`, `codex`, `opencode`), force-activates MCP tools (`src/sdk.ts:3085-3087, 4688-4704`) even under `--tools read,grep,glob`, and injects `deviceOnlyWrite` `write` (`src/tools/index.ts:926-941`). Confirmed all 7 third-party user-home paths (`~/.cursor/mcp.json`, `~/.codeium/windsurf/mcp_config.json`, `~/.claude.json`, `~/.claude/plugins/`, `~/.gemini/settings.json`, `~/.codex/config.toml`, `~/.config/opencode/{opencode,config}.json`) were absent on the audited developer host (structurally verified in source).
2. **`wait` Registration Under `async.enabled: false` (`DEF-04` / `W-10`):** Verified `launch.enabled` defaults `true` (`src/tools/settings.ts:645-648`) and `isIrcEnabled()` defaults `true` (`src/irc/messaging.ts:16-20`), keeping `WaitTool` registered while standard async backgrounding is disabled (`omp_qwen_adapter.py:2322-2324`) and `launch.persist: true` is forced on non-interactive runs (`src/main.ts:2068-2070`).
3. **`--auto-approve` vs. `tools.approval.browser` (Negative Confirmation #13):** Verified `browser` prelude uses `approval: "exec"` (`prelude-definition.ts:63`) and `--auto-approve` resolves `approvalMode: "yolo"` (`src/tools/approval.ts:99-104`), covering `browser` even without `tools.approval.browser: "allow"`.
4. **`ast_edit` Under Explicit Write `--tools`:** Verified `createTools()` auto-instantiates `ast_edit` into `toolRegistry` (`src/tools/index.ts:746-752`), while `initialToolNames` keeps it inactive unless explicitly listed (`src/sdk.ts:4187-4195, 4660-4688`).
5. **Double Turn-1 Title Generation (`DEF-09` / `W-15`):** Verified `PI_NO_TITLE=1` is auto-set by `omp/18.22.1` for `--mode rpc`, `--mode rpc-ui`, and `--mode acp` (`src/main.ts:2034-2040`), scoping duplicate title risk strictly to `--mode json` with `no_session=False`.
6. **KDL Provider Rules & `provider.appendOnlyContext: "auto"` Loss Under `"sandcastle"` (`DEF-16`):** Verified `supportsNamedToolChoice: false` (`providers/llama.cpp.kdl:3`), `thinkingFormat: "qwen"` (`providers/llama.cpp.kdl:10`), `qwenTemplateReasoningEffort: true` (`providers/llama.cpp.kdl:24`, `classes/qwen.kdl:52`), and `provider.appendOnlyContext: "auto"` (`src/config/append-only-context-mode.ts:45-65`, `pi-catalog/src/compat/behavior.ts:216-218`) all fail to activate for custom provider `"sandcastle"` over public HTTPS tunnels—raising local-serving safeguard loss from 5 to **6**.
7. **Exact Citation, `models.yml` Allowlist, Parallel Tool-Call & Commit Provenance Harmonization:** Verified exact line numbers directly against tracked files (`omp_qwen_adapter.py:842-867, 1340-1364, 2288, 2318-2342, 3008-3012, 4411-4418, 4486-4494, 4526-4534, 4578, 4998-5025, 5611-5619, 5720-5728, 5763-5779, 5859`; `catalog.py:7246-7260, 7471, 7487-7494`; `mcp_bridge.py:775-787`; `afk/llm_runner.py:1588-1612, 2070`; `rsi/omp_runner.py:1281-1282, 1397, 1407`; `sandcastle.py:1108-1131`; `src/sdk.ts:3085-3087, 4187-4195, 4688-4704`; `src/tools/index.ts:926-941`; `src/tools/browser/prelude-definition.ts:63`; `src/main.ts:2034-2040, 2068-2070`), audited all 22 `OMP_MODEL_YML_ALLOWED_KEYS` + parallel tool-call / tool-call ID normalization (`openai-completions.ts:2427-2446`), and verified all 12 historical commit dates via `git show -s`.

## 4. FS-049 Part 1 `{sufficient}` Gate Checklist
- [x] Provenance & Audited Versions Manifest (`platodoom-cli` `d251b1c`, `omp/18.22.1`, `376` sessions / `206` logs, Bun probe) — **Section 1**
- [x] Complete Verified Objective 1 Baseline (`web_search` outage, `be38077` `"web"` blocklist, A/B `28,672` B / `0`-row SQLite proof, double-layer masking, false capability advertisement, blast radius) — **Section 2**
- [x] Complete **17 Built-In Tools + Bridged MCPs × 7 Launchers** Truth Table (`REPL Build`, `REPL Plan`, `One-Shot -p`, `Swarm`, `Sandcastle`, `RSI`, `AFK`) + overlay surface — **Section 3**
- [x] Exhaustive Numbered Defect Catalog (**`DEF-01`–`DEF-28`** across all 7 domains `2A`–`2G`) with Origin Attribution (`EC-01`), Hindrance Mechanism, Severity Tier, Evidence State, Motivating Optimization (`EC-02`), Blast Radius (`EC-07`), and Primary-Source Citations — **Section 4**
- [x] Explicit Negative Confirmations (**15** verified healthy subsystems across wrapper and upstream `omp/18.22.1`) — **Section 5**
- [x] Explicit `UNVERIFIED_REQUIRES_EMPIRICAL_BENCHMARK` Register (**7** unmeasured runtime behaviors) — **Section 6**
- [x] Concise `omp/18.22.1` Baseline #0 Capability & Defect Profile across **`E-01`–`E-10`** ready for Part 2 consumption — **Section 7**
- [x] Strict Zero-Implementation & Read-Only Tree Integrity (`EC-08`, `assertReadOnlyResearchTree()`): ZERO edits outside `docs/ompi_harness_tool_hindrance_audit_research.md`, `wayfinder/20261229T232245-073-zcg8/stack-usage-guide.md`, and `handoff/20261229T232245-073-zcg8/stack-planner.txt`; ZERO fix prescriptions or Objective 3 external harness evaluations.
