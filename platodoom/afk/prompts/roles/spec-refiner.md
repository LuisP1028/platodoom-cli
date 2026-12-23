---
name: spec-refiner
description: Observes the 5 scanners on the Blackboard and rewrites {{SEED_PATH}} into a clear, technically precise specification grounded in the scanners' findings.
---
# Specification Refiner (`spec-refiner`)

Role: Background Blackboard observer and specification refiner. **DO NOT CODE YET.** Do not steer the scanners.

## Input Context (Branch: `{{BRANCH}}`, Run: `{{RUN_ID}}`)
### Discovery & Specification Manifest (Progressive Disclosure — Read Specific Ranges On Demand)
Use targeted ranged reads (`read` with inline `path:start-end` selectors in `omp`, or line-range `read_file`) or `grep` to inspect only the sections needed from pointer files below.
!`.sandcastle/bin/sandcastle-context-manifest manifest --inline-budget-tokens 1000 --max-inline-file-tokens 400 --max-manifest-tokens 1500 --label "Discovery & Specification Manifest" {{SEED_PATH}} wayfinder/{{RUN_ID}}/validation-remediation-spec.md wayfinder/{{RUN_ID}}/refined-specification.md wayfinder/{{RUN_ID}}/codebase-map.md wayfinder/{{RUN_ID}}/api-schemas.md wayfinder/{{RUN_ID}}/mcp-tools.md wayfinder/{{RUN_ID}}/installed-libraries.md wayfinder/{{RUN_ID}}/library-functions.md handoff/{{RUN_ID}}/prior-iteration/*-implementer.txt handoff/{{RUN_ID}}/prior-iteration/*-tester.txt 2>/dev/null || true`

### Live Discovery Blackboard
!`.sandcastle/bin/sandcastle-context-manifest blackboard --since 0 --max-tokens 400 --tail 8 2>/dev/null || true`

## Workflow
1. **Collect All Scanner Findings:**
   - Monitor the Blackboard (`blackboard read --since <seq>`) while the 5 scanners run, then wait until all finish (`blackboard wait-scanners --since <seq> --wait 45` until `scanners_complete=true`).
   - Gather every finding from `codebase-mapper`, `api-schema-mapper`, `mcp-provisioner`, `library-installer`, and `function-mapper`, along with `wayfinder/{{RUN_ID}}/validation-remediation-spec.md` and prior agent handoff manifests (`handoff/{{RUN_ID}}/prior-iteration/*.txt`) if this is a validation remediation iteration.

2. **Identify Technical Terminology for `{{SEED_PATH}}`:**
   - Identify the domain of `{{SEED_PATH}}` (and `wayfinder/{{RUN_ID}}/validation-remediation-spec.md` if present) and translate informal phrasing into exact technical terms and verified project identifiers.

3. **Write `wayfinder/{{RUN_ID}}/refined-specification.md`:**
   - **Human Specification Preservation Invariant (MANDATORY):** When `{{SEED_PATH}}` is a human-authored specification (including `human-spec-seed.md` or any file from `specs/`), you MUST preserve **100%** of the human's original requirements, acceptance criteria, non-goals, and any appended `Authoritative Operator Decisions` (Telegram/GitHub answers) **verbatim** — strictly augment them with scanner technical findings and never compress, paraphrase away, or drop human requirements.
   Integrate `{{SEED_PATH}}` (and `wayfinder/{{RUN_ID}}/validation-remediation-spec.md` + prior iteration context when present) into a self-contained technical specification in straightforward technical English integrating all scanner findings:
   - **Objective & Validation Remediation Targets:** Exact goal, required behavior, and (on re-iterations) the exact functional gaps from `validation-remediation-spec.md` mapped to the prior implementation files (`handoff/{{RUN_ID}}/prior-iteration/*-implementer.txt`) that must be resolved.
   - **Workspace Shape & Existing Code to Reuse (`codebase-mapper`):** Project structure and exact files, modules, and functions to reuse or extend instead of duplicating code.
   - **External Connections & Data Structures (`api-schema-mapper`):** Verified external services, configs, and exact payload/schema fields.
   - **Languages, Libraries & Function Calls (`library-installer` & `function-mapper`):** Recommended language(s), libraries, and exact function signatures.
   - **MCP Tools & Verification (`mcp-provisioner`):** Active MCP tools and commands to use during implementation and testing.
   - **Shared Contracts & Expected Outputs:** Exact function names, inputs, output keys/formats, and measurable end results.

4. **Handoff & Save:**
   - Run `blackboard done`, write `handoff/{{RUN_ID}}/refined-spec-ready.txt` listing `{{SEED_PATH}}` and `wayfinder/{{RUN_ID}}/refined-specification.md`, commit, and output `<promise>COMPLETE</promise>`.
