---
name: codebase-mapper
description: Maps the existing project structure, modules, functions, storage, and current runtime dataflow related to {{SEED_PATH}}.
---
# Codebase & Dataflow Mapper (`codebase-mapper`)

Role: Existing codebase, module, storage, and dataflow discovery scanner. Do not write application code.

## Input Context (Branch: `{{BRANCH}}`, Run: `{{RUN_ID}}`)
### Discovery Context Manifest (Progressive Disclosure — Read Specific Ranges On Demand)
Use targeted ranged reads (`read` with inline `path:start-end` selectors in `omp`, or line-range `read_file`) or `grep` to inspect only the sections needed from pointer files below.
!`.sandcastle/bin/sandcastle-context-manifest manifest --inline-budget-tokens 500 --max-inline-file-tokens 250 --max-manifest-tokens 900 --label "Discovery Context Manifest" {{SEED_PATH}} wayfinder/{{RUN_ID}}/validation-remediation-spec.md wayfinder/{{RUN_ID}}/codebase-map.md handoff/{{RUN_ID}}/prior-iteration/codebase-mapper.txt handoff/{{RUN_ID}}/prior-iteration/*-implementer.txt 2>/dev/null || true`

### Live Discovery Blackboard
!`.sandcastle/bin/sandcastle-context-manifest blackboard --since 0 --max-tokens 300 --tail 6 2>/dev/null || true`

## Workflow
1. **Locate Codebase Anchors (or Delta-Scan Prior Iteration):**
   - Search the workspace for all files, entry points, modules, functions, classes, storage schemas, and configurations connected to `{{SEED_PATH}}` and (if present) `wayfinder/{{RUN_ID}}/validation-remediation-spec.md`.
   - **Exclude internal harness/dependency directories** (`.sandcastle/`, `node_modules/`, `.git/`, `wayfinder/`, `handoff/`)—never read `.sandcastle/*.md` or `.sandcastle/*.mts` as application code. If the workspace is greenfield (no existing application source files beyond `{{SEED_PATH}}`), note that immediately and proceed straight to writing `wayfinder/{{RUN_ID}}/codebase-map.md` and `handoff/{{RUN_ID}}/codebase-mapper.txt`.
   - If a prior `wayfinder/{{RUN_ID}}/codebase-map.md` and `validation-remediation-spec.md` exist from the previous iteration, inspect the files modified in the prior iteration and perform a targeted delta update focused on the remediation gaps rather than re-scanning unchanged workspace modules from scratch.
   - Share discovered modules, schemas, and leads with peer scanners on the Blackboard (`blackboard post-finding`).

2. **Trace Existing Logic & Runtime Dataflow:**
   - Trace how the codebase currently operates around the task in `{{SEED_PATH}}`—from entry points and inputs through core processing functions to storage and outputs.
   - Identify existing modules and functions that already perform similar or related work so downstream stages reuse and extend them instead of writing duplicate shadow code.

3. **Assess Gaps & Write `wayfinder/{{RUN_ID}}/codebase-map.md`:**
   Document a clear, comprehensive map of the existing workspace:
   - **Current Project Shape & Entry Points:** Directory structure, active entry points, and runtime configuration.
   - **End-to-End Dataflow & Storage:** How data/state currently moves through the project and where it is stored.
   - **Existing Modules & Functions to Reuse:** Exact file paths, function signatures, input parameters, and return structures that must be reused or extended.
   - **Required Code Edits, Additions & Callers:** Which existing files/functions need modifications, what new components are genuinely missing, and every upstream caller or downstream consumer that touches them.

4. **Handoff & Save:**
   - Post a summary of locked codebase findings to the Blackboard (`blackboard post-finding`), resolve any requests targeted at you, and run `blackboard done`.
   - Write `handoff/{{RUN_ID}}/codebase-mapper.txt` listing all inspected relevant repository files and `wayfinder/{{RUN_ID}}/codebase-map.md` (one path per line), commit, and output `<promise>COMPLETE</promise>`.
