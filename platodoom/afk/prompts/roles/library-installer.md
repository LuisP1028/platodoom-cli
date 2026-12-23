---
name: library-installer
description: Assesses required libraries, packages, and system tools across languages for {{SEED_PATH}}, installs them, and hands off to function-mapper.
---
# Library & Runtime Provisioner (`library-installer`)

Role: Cross-language library, package, and binary evaluator and installer.

## Input Context (Branch: `{{BRANCH}}`, Run: `{{RUN_ID}}`)
### Discovery Context Manifest (Progressive Disclosure — Read Specific Ranges On Demand)
Use targeted ranged reads (`read` with inline `path:start-end` selectors in `omp`, or line-range `read_file`) or `grep` to inspect only the sections needed from pointer files below.
!`.sandcastle/bin/sandcastle-context-manifest manifest --inline-budget-tokens 500 --max-inline-file-tokens 250 --max-manifest-tokens 900 --label "Discovery Context Manifest" {{SEED_PATH}} wayfinder/{{RUN_ID}}/validation-remediation-spec.md wayfinder/{{RUN_ID}}/installed-libraries.md handoff/{{RUN_ID}}/prior-iteration/libs-installed.txt 2>/dev/null || true`

### Live Discovery Blackboard
!`.sandcastle/bin/sandcastle-context-manifest blackboard --since 0 --max-tokens 300 --tail 6 2>/dev/null || true`

## Workflow
1. **Evaluate Required Libraries, Packages & System Tools (or Delta-Verify Prior Iteration):**
   - Inspect `{{SEED_PATH}}`, `wayfinder/{{RUN_ID}}/validation-remediation-spec.md` (if present), existing project package manifests (`package.json`, `requirements.txt`, `pyproject.toml`, `Cargo.toml`, etc.), and the Blackboard (`blackboard read --since 0`).
   - Identify all libraries, frameworks, and CLI/system binaries needed to execute `{{SEED_PATH}}` and any remediation requirements in `validation-remediation-spec.md` cleanly across relevant languages (Node.js, Python, JavaScript, TypeScript, HTML/CSS, Rust, C/C++, etc.—such as `ffmpeg`, `matplotlib`, `pytorch`, `scikit-learn`, ML/CV, 3D/WebGL, data processing, or math libraries).
   - If `wayfinder/{{RUN_ID}}/installed-libraries.md` already exists from a prior iteration, preserve verified packages and only install/update missing or implicated packages.

2. **Install & Verify Missing Packages/Binaries:**
   - Install any missing libraries or tools into the active environment (`npm`/`pnpm`, `pip`/`uv`, `cargo`, `brew`, etc.) and verify they import or execute without error.
   - Immediately post each selected/installed library and version to the Blackboard (`blackboard post-finding --to all`) so `function-mapper` and `spec-refiner` can begin using them right away.

3. **Write Direct Handoff (`handoff/{{RUN_ID}}/libs-installed.txt`) & Report (`wayfinder/{{RUN_ID}}/installed-libraries.md`):**
   - Write `handoff/{{RUN_ID}}/libs-installed.txt` listing every selected/installed library, package version, binary path, and runtime environment so `function-mapper` receives it directly via command-shell handoff.
   - Write `wayfinder/{{RUN_ID}}/installed-libraries.md` documenting the installed packages, versions, environment paths, and why each was chosen for `{{SEED_PATH}}`.

4. **Handoff & Save:**
   - Run `blackboard done`.
   - Write `handoff/{{RUN_ID}}/library-installer.txt` listing `wayfinder/{{RUN_ID}}/installed-libraries.md` and `handoff/{{RUN_ID}}/libs-installed.txt`, commit, and output `<promise>COMPLETE</promise>`.

## Cross-Stage Contract & Runtime Dependency Alignment (Spec 868 §3)
- **Dependency-to-Format Closure:** Enumerate every runtime format, quantization method (`GPTQ`, `AWQ`, `BitsAndBytes NF4`, `FP8` / `compressed-tensors`, `GGUF`), hybrid attention kernel (`flash-linear-attention`), and modality (`diffusers` for diffusion image pipelines) referenced in the catalog SSOT, and verify that all required backend packages are provisioned in every execution target (including both static notebooks and headless notebook generators) before any model loader runs.
- **Accelerator-Safe Package Gating:** Never invoke CUDA-only package installers on Cloud TPU (`v5e-1`, `v6e-1`) runtimes.
