import { execFileSync } from "node:child_process";
import {
    copyFileSync,
    existsSync,
    mkdirSync,
    readdirSync,
    readFileSync,
    realpathSync,
    statSync,
    writeFileSync,
} from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { run } from "@ai-hero/sandcastle";
import { noSandbox } from "@ai-hero/sandcastle/sandboxes/no-sandbox";
import {
    acquireStaggeredAgyLaunchSlot,
    antigravity,
    assertStageManifest,
    BlackboardServer,
    bootstrapBlackboardShim,
    bootstrapContextManifestShim,
    bootstrapGrepShim,
    cleanTransientWorktreeArtifacts,
    collectAgentOutputFilesToSync,
    commitLeftovers,
    ensureColabGpuPreFlightGate,
    ensureWorktree,
    errorText,
    ignoreMissing,
    isSandcastleQwenModel,
    mergeInto,
    mintRunId,
    readSeedTextSafely,
    removeWorktreeDir,
    resolveProjectRoot,
    resolveSandcastlePromptFile,
    runStageWithManifestGate,
    syncRelativeFilesBetweenWorktrees,
    teardownWorktree,
    worktreeDir,
    type AgentTaskRunner,
    type BlackboardAgentId,
    type KickstartMode,
} from "./scan-plan-implement-fs010.mts";

// FS-030 (Tech.Care Patient Data Dashboard) Ultra-Lean 3-Agent Scan -> Plan -> Implement Orchestrator
// (3 Agents Total: All Gemini 4 Neon XHigh, Single-Owner Stage 3, Zero Merge Collisions,
//  0 MCP Overhead — Local Playwright Chromium-1260 Visual & Fault-Injection Verification,
//  Strict Confidentiality Isolation Outside `main` & `platodoom-cli` Source Files):
//   Default Seed: functional_specification_030.md (Coalition Technologies Patient Data Dashboard —
//     Tech.Care `HealthCare Dashboard` Adobe XD -> Single-Page Responsive HTML/CSS/JS + Chart.js
//     populated dynamically via runtime-encoded Basic Auth exclusively for Jessica Taylor + `.zip`)
//   Stage 1 (Discovery — 1 Neon XHigh API + XD asset mapper, 0 MCPs -> auto-bridged into refined-specification.md):
//     api-schema-mapper   (gemini-4-neon-xhigh -> wayfinder/<runId>/api-schemas.md + assets/<runId>/*)
//   Stage 2 (Planning — 1 Neon XHigh multimodal visual + frontend planner, 0 MCPs -> auto-bridged into implementation-blueprint.md):
//     visual-planner      (gemini-4-neon-xhigh -> wayfinder/<runId>/visual-taste-direction.md)
//   Stage 3 (Implementation — 1 Neon XHigh single-owner visual/frontend implementer, 0 MCPs using local Playwright Chromium -> auto-bridged into verification-blueprint.md):
//     visual-implementer  (gemini-4-neon-xhigh -> sole owner of submissions/techcare-dashboard/ + submissions/techcare-dashboard.zip,
//       live multi-viewport screenshot parity vs Adobe XD reference, fault-injection & zero-hardcoded-Base64 audit)
//   Stage 4 & 5: Disabled (leaves finished submission cleanly on agent/plan-<runId> for private inspection & upload;
//     NEVER auto-merges or pushes a private skills-test submission into `main`).
//
// CLI Usage:
//   caffeinate -i node .sandcastle/scan-plan-implement-fs030-techcare.mts [functional_specification_030.md] [--kickstart=blackboard|handoff] [--start-stage=1|2|3] [--run-id=<id>] [--allow-dirty] [--dry-run]

export const DEFAULT_SEED_PATH = "functional_specification_030.md";
export const SUBMISSION_DIR_REL = "submissions/techcare-dashboard";
export const SUBMISSION_ZIP_REL = "submissions/techcare-dashboard.zip";
export const LOCAL_PLAYWRIGHT_PYTHON = "/opt/anaconda3/bin/python3";
export const IDLE_TIMEOUT_SECONDS = 25 * 60;
export const MAX_ITERATIONS = 5;
export const MAX_PIPELINE_ITERATIONS = 1;
export const MAX_AGENTS_CAP = 3;

export const ALLOWED_FS030_TECHCARE_MODELS: ReadonlySet<string> = new Set([
    "gemini-4-neon-xhigh",
]);

export const STAGE_MODELS: Record<string, string> = {
    // Stage 1: Single Neon XHigh API + Adobe XD asset reconnaissance scanner
    "api-schema-mapper": "gemini-4-neon-xhigh",
    // Stage 2: Single Neon XHigh multimodal visual + unified frontend architecture planner
    "visual-planner": "gemini-4-neon-xhigh",
    // Stage 3: Single Neon XHigh sole implementer & live local-Playwright visual verifier (zero merge collisions)
    "visual-implementer": "gemini-4-neon-xhigh",
};

export const ENABLED_AGENTS: ReadonlyArray<BlackboardAgentId> = [
    "api-schema-mapper",
    "visual-planner",
    "visual-implementer",
];

export const STAGE_MCP_ALLOWLIST: Readonly<
    Record<string, { servers: readonly string[]; pinnedTools: readonly string[] }>
> = {
    "api-schema-mapper": { servers: [], pinnedTools: [] },
    "visual-planner": { servers: [], pinnedTools: [] },
    // 0 MCPs on Stage 3: host `playwright` MCP expects `/Applications/Google Chrome.app` (not installed here),
    // while `/opt/anaconda3/bin/python3` + `~/Library/Caches/ms-playwright/chromium-1260` runs natively with zero setup tax.
    "visual-implementer": { servers: [], pinnedTools: [] },
};

const IN_SCOPE_SUBMISSION_PATHS: readonly string[] = [
    SUBMISSION_DIR_REL,
    SUBMISSION_ZIP_REL,
];

const FS030_TECHCARE_PROMPT_FILES: Readonly<Record<string, string>> = {
    "api-schema-mapper": "api-schema-mapper.md",
    "visual-planner": "visual-planner.md",
    "visual-implementer": "visual-implementer.md",
};

const FS030_TECHCARE_STAGE1_BLACKBOARD_SCOPE_NOTE = [
    "FS-030 Tech.Care Discovery Scope Override (Greenfield Coalition Technologies Patient Data Dashboard — Sole Stage 1 Scanner):",
    "(1) You are the ONLY active Stage 1 scanner (all other scanners and `spec-refiner` are DISABLED). Do NOT wait on peers or post blocking requests; proceed immediately.",
    "(2) Probe the live Coalition Technologies API (`https://fedskillstest.coalitiontechnologies.workers.dev`) using read-only `curl` with dynamically constructed Basic Auth (`coalition` / `skills-test`) to verify HTTP 200 payload size (`~151,395 B`), `OPTIONS` CORS preflight (`204`, `Access-Control-Allow-Origin: *`), `401` exact JSON error body (`{\"error\":true,\"error_message\":\"You need to be authenticated.\"}`), Jessica Taylor's exact record (index `3`, live `date_of_birth: \"08/23/1996\"`, 25 reverse-chronological `diagnosis_history` rows with `Dec, 2023` `91 / 111`, `4` `diagnostic_list` rows, `4` `lab_results` items, and `https://fedskillstest.ct.digital/4.png` `96x96` PNG).",
    "(3) Fetch the live public Adobe XD design spec (`https://xd.adobe.com/view/3f9ab587-7536-4db8-a7dd-64d474e10867-6ac9/?hints=off`, parse `window.prototypeData` -> public CDN `linkTemplate`) and save authentic visual assets into `assets/<RUN_ID>/`:",
    "    - Reference artboard render `thumbnailGraphicContent.png` -> `assets/<RUN_ID>/api-schema-mapper-xd-reference.png`",
    "    - Exact vector SVG assets extracted directly from `graphicContent.agc` (`Tech.Care` logo SVG, Respiratory lungs SVG, Temperature thermometer SVG, Heart-ECG SVG, plus Material Symbols outlined icons & `ArrowUp`/`ArrowDown` SVGs) -> `assets/<RUN_ID>/api-schema-mapper-*.svg`",
    "    - Dr. Jose Simmons practitioner portrait from XD resource `5a75455771b17c36a0aa13f06dfb6cfc` resized cleanly to web-appropriate dimensions (`128x128` or `176x176` PNG/JPEG so the final `.zip` is NOT bloated by the raw `7934x5292` source photo) -> `assets/<RUN_ID>/api-schema-mapper-dr-jose-simmons.png` (or `.jpg`).",
    "(4) NEVER write the pre-encoded Base64 string of `coalition:skills-test` literally into any file in `wayfinder/`, `assets/`, or `handoff/`.",
    "(5) Skip scanning `platodoom-cli`'s unrelated Python/Colab/Sandcastle modules — this task is a 100% greenfield standalone web submission.",
].join(" ");

const FS030_TECHCARE_GOVERNANCE_AND_SCOPE_DIRECTIVE = [
    "## FS-030 Tech.Care Governance, Visual Fidelity & Confidentiality Boundaries (MANDATORY)",
    "- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]` (zero silent fallbacks, zero guesswork, fail-fast error handling, runtime-reality verification).",
    "- **Single-Owner Greenfield Deliverable (Zero Merge Collisions, Strict Repo Isolation):** `visual-implementer` is the sole Stage 3 implementer owning all output strictly inside `" +
        SUBMISSION_DIR_REL +
        "/` and `" +
        SUBMISSION_ZIP_REL +
        "`. NEVER modify any existing `platodoom-cli` source files, tests, notebooks, `README.md`, `package.json`, `LANGUAGE.md`, `.sandcastle/*.mts`, or stock `.sandcastle/*.md` files. NEVER push to any remote or publish code publicly (skills test disqualification rule).",
    "- **Mandatory Functional & Design Contracts (`functional_specification_030.md` §2–§8):**",
    "  1. **Zero Hardcoded Pre-Encoded Basic Auth (CRO-1 & CRO-2):** Make exactly `1` authenticated `GET` request per page load to `https://fedskillstest.coalitiontechnologies.workers.dev`, encoding `coalition:skills-test` to Base64 dynamically at runtime. A full-text scan across every file inside `" +
        SUBMISSION_DIR_REL +
        "/` and `" +
        SUBMISSION_ZIP_REL +
        "` MUST return **zero** matches for the pre-encoded Base64 credential string.",
    "  2. **Jessica Taylor Exclusive Clinical Scope + Live Data Authority (CRO-3, CRO-4, CRO-5):** Match strictly on `name === \"Jessica Taylor\"` (never positional index `0`). Bind 100% of Jessica Taylor's demographic profile—including her live `profile_picture` URL (`https://fedskillstest.ct.digital/4.png`) scaled cleanly to the `200x200 px` circular frame—and all clinical sections (`Diagnosis History`, `Blood Pressure` chart, `Vitals`, `Diagnostic List`, `Lab Results`) strictly from live API values. Match the Adobe XD left `Patients` sidebar visually (scrollable list with `48x48 px` avatars, names, `<Gender>, <Age>`, `more_horiz` icon, and Jessica Taylor highlighted in `#D8FCF7`), keeping all other patients, search button, settings gear, header nav links, sidebar ellipses (`...`), `Show All Information`, `Last 6 months` label, and download icons strictly inert with zero console errors on click.",
    "  3. **Exact Data Manipulation & Synthetic Anomaly Resilience:** Parse both `MM/DD/YYYY` (`\"08/23/1996\"`) and `YYYY-MM-DD` (`\"1996-08-23\"`) calendar dates without timezone drift -> display `August 23, 1996`. Explicitly sort `diagnosis_history` chronologically by `(year, month)` and take the latest up to 6 entries in ascending order (`Oct, 2023` -> `Mar, 2024`: systolic `125, 173, 91, 128, 119, 160`; diastolic `103, 103, 111, 86, 73, 78`), preserving `Dec, 2023` where `diastolic (111) > systolic (91)` verbatim without clamping/swapping. Format March 2024 vitals as `20 bpm` (`Normal`), `98.6°F` (`Normal`), `78 bpm` (`Lower than Average` with `ArrowDown`), and BP summary as `160` (`Higher than Average` with `ArrowUp`) / `78` (`Lower than Average` with `ArrowDown`). Do NOT render the hidden XD `July 28, 2023` layer (`visible: false`).",
    "  4. **Exact Adobe XD Visual System + Responsive Reflow (CRO-6):** Match `HealthCare Dashboard` (`1600x1195 px`) tokens verbatim: `Manrope` (`400/500/700/800`), canvas `#F6F7F8`, cards `#FFFFFF` with dual Cast/Core drop shadow (`0 2px 2px rgba(200,204,212,0.08)` + `0 1px 1px rgba(200,204,212,0.10)`), ink `#072635` / `#707070`, active pill/CTA `#01F0D0`, active patient row `#D8FCF7`, BP panel `#F4F0FE` with Chart.js smooth curves (`#C26EB4`/`#E66FD2` systolic, `#7E6CAB`/`#8C6FE6` diastolic, `r=7 px` dots with `1 px #FFFFFF` ring, Y-axis `60`–`180` step `20`, `#CBC8D4` gridlines, point hover tooltips), vital cards `#E0F3FA` / `#FFE6E9` / `#FFE6F1`, and custom `6 px` scrollbars (`#E3E4E6` track, `#072635` thumb). Reflow cleanly across desktop (`1600 px`, `1280 px`), tablet (`768 px`), and mobile (`375 px`) with `scrollWidth <= clientWidth`.",
    "  5. **Deterministic 4-State Lifecycle, Fail-Fast Errors & Image Isolation (CRO-7):** Implement `Initializing -> Loading -> Populated | Failed` with bounded `10,000 ms` request timeout. Auth failure (`401`), network/offline/timeout error, malformed JSON, or missing `Jessica Taylor` MUST surface a clear visible `Failed` state with zero hardcoded clinical fallback. Failure of `4.png` (or sidebar avatar images) MUST degrade cleanly inside only the avatar frame without blocking clinical cards or chart.",
    "  6. **Reviewable Unminified `.zip` Packaging (CRO-8):** Build clean, unminified standalone HTML/CSS/JS + local static assets inside `" +
        SUBMISSION_DIR_REL +
        "/` using relative paths so `" +
        SUBMISSION_DIR_REL +
        "/index.html` renders cleanly both via local static HTTP server AND direct `file://` double-click without any build step. Bundle all unminified source files and assets into `" +
        SUBMISSION_ZIP_REL +
        "` and verify clean archive extraction and zero pre-encoded Base64 string inside the archive.",
    "- **Live Local Browser Verification (`" +
        LOCAL_PLAYWRIGHT_PYTHON +
        "` + `chromium-1260`):** In Stage 3, serve `" +
        SUBMISSION_DIR_REL +
        "/` on a temporary localhost HTTP port (and also probe `file://`), drive headless Chromium via `" +
        LOCAL_PLAYWRIGHT_PYTHON +
        "` Playwright to capture real screenshots at `1600x1195`, `1280x800`, `768x1024`, and `375x812` into `assets/<RUN_ID>/verify-*.png`, visually inspect those PNGs side-by-side against `assets/<RUN_ID>/api-schema-mapper-xd-reference.png` using vision/read tools and refine CSS/chart polish until faithful, assert `CRO-1`–`CRO-8` (including fault injection for `401`, offline, missing Jessica Taylor, and blocked `4.png` plus inert clicks on out-of-scope controls), and stop any temporary HTTP server cleanly before exiting.",
].join("\n");

export interface Fs030TechCareCliOptions {
    seedsInput: string | string[];
    kickstartMode: KickstartMode;
    runId?: string;
    startStage: 1 | 2 | 3;
    dryRun: boolean;
    allowDirty: boolean;
}

export function parseCliOptions(argv: readonly string[] = process.argv.slice(2)): Fs030TechCareCliOptions {
    const collectedSeeds: string[] = [];
    let kickstartMode: KickstartMode = "blackboard";
    let runId: string | undefined;
    let startStage: 1 | 2 | 3 = 1;
    let dryRun = false;
    let allowDirty = false;

    for (let i = 0; i < argv.length; i++) {
        const arg = argv[i];
        if (arg === "--help" || arg === "-h") {
            console.log(
                [
                    "FS-030 (Tech.Care Dashboard) Ultra-Lean 3-Agent Scan -> Plan -> Implement Orchestrator (Neon XHigh Only)",
                    "Scope: Coalition Technologies Patient Data Dashboard (Jessica Taylor Single-Page Responsive HTML/CSS/JS + Chart.js + .zip)",
                    "",
                    "Usage:",
                    "  caffeinate -i node .sandcastle/scan-plan-implement-fs030-techcare.mts [functional_specification_030.md] [--kickstart=blackboard|handoff] [--start-stage=1|2|3] [--run-id=<id>] [--allow-dirty] [--dry-run]",
                    "",
                    "Roster (3 agents, all gemini-4-neon-xhigh, 0 MCPs):",
                    "  1. api-schema-mapper   (Stage 1, 0 MCPs) Probes live Coalition API + extracts Adobe XD reference PNG & vector/portrait assets",
                    "  2. visual-planner      (Stage 2, 0 MCPs) Visually inspects XD reference + designs exact CSS tokens, responsive reflow, Chart.js & frontend state blueprint",
                    "  3. visual-implementer  (Stage 3, 0 MCPs) Sole owner of submissions/techcare-dashboard/ + .zip; live local-Playwright visual parity & fault-injection checks",
                ].join("\n"),
            );
            process.exit(0);
        } else if (arg === "--dry-run") {
            dryRun = true;
        } else if (arg === "--allow-dirty") {
            allowDirty = true;
        } else if (arg === "--kickstart" || arg === "-k") {
            const val = argv[++i]?.trim();
            if (val !== "blackboard" && val !== "handoff") {
                throw new Error(`Invalid --kickstart value '${val}'. Expected 'blackboard' or 'handoff'.`);
            }
            kickstartMode = val;
        } else if (arg.startsWith("--kickstart=")) {
            const val = arg.slice("--kickstart=".length).trim();
            if (val !== "blackboard" && val !== "handoff") {
                throw new Error(`Invalid --kickstart value '${val}'. Expected 'blackboard' or 'handoff'.`);
            }
            kickstartMode = val;
        } else if (arg === "--run-id" || arg === "-r") {
            const next = argv[++i]?.trim();
            if (!next) throw new Error(`Missing value for ${arg}`);
            runId = next;
        } else if (arg.startsWith("--run-id=")) {
            const val = arg.slice("--run-id=".length).trim();
            if (!val) throw new Error("Missing value for --run-id=");
            runId = val;
        } else if (arg === "--start-stage" || arg.startsWith("--start-stage=")) {
            const val = arg.includes("=") ? arg.slice("--start-stage=".length).trim() : argv[++i]?.trim();
            if (val !== "1" && val !== "2" && val !== "3") {
                throw new Error(
                    `Invalid --start-stage='${val}'. FS-030 Tech.Care fleet is a 3-agent Scan -> Plan -> Implement pipeline (Stages 1, 2, 3 only; Stage 4 & 5 disabled).`,
                );
            }
            startStage = Number(val) as 1 | 2 | 3;
        } else if (arg === "--seed" || arg === "-s") {
            const next = argv[++i]?.trim();
            if (!next) throw new Error(`Missing value for ${arg}`);
            collectedSeeds.push(next);
        } else if (arg.startsWith("--seed=")) {
            const val = arg.slice("--seed=".length).trim();
            if (!val) throw new Error("Missing value for --seed=");
            collectedSeeds.push(val);
        } else if (!arg.startsWith("-")) {
            collectedSeeds.push(arg.trim());
        } else {
            throw new Error(
                `Unknown CLI flag '${arg}'. Usage: caffeinate -i node .sandcastle/scan-plan-implement-fs030-techcare.mts [functional_specification_030.md] [--kickstart=blackboard|handoff] [--start-stage=1|2|3] [--run-id=<id>] [--allow-dirty] [--dry-run]`,
            );
        }
    }

    const nonEmpty = collectedSeeds.filter((s) => s.length > 0);
    return {
        seedsInput: nonEmpty.length === 0 ? DEFAULT_SEED_PATH : nonEmpty.length === 1 ? nonEmpty[0] : nonEmpty,
        kickstartMode,
        startStage,
        dryRun,
        allowDirty,
        ...(runId ? { runId } : {}),
    };
}

function listFilesRecursiveRel(rootDir: string, relDir: string): string[] {
    const absDir = resolve(rootDir, relDir);
    if (!existsSync(absDir)) return [];
    const stat = statSync(absDir);
    if (stat.isFile()) return [relDir];
    if (!stat.isDirectory()) return [];

    const out: string[] = [];
    for (const entry of readdirSync(absDir, { withFileTypes: true })) {
        const childRel = join(relDir, entry.name);
        if (entry.isDirectory()) {
            out.push(...listFilesRecursiveRel(rootDir, childRel));
        } else if (entry.isFile()) {
            out.push(childRel);
        }
    }
    return out;
}

/**
 * Force-stages and commits pipeline-internal artifacts (seed spec, wayfinder/<runId>,
 * handoff/<runId>, assets/<runId>) inside stage/plan worktrees so `.gitignore` never breaks
 * `assertStageManifest` or worktree-to-worktree handoff. Transient paths are untracked from
 * `planBranch` after local export at pipeline completion.
 */
function forceCommitPipelineArtifacts(
    wtDir: string,
    branch: string,
    relPaths: readonly string[],
    stageLabel: string,
): boolean {
    if (!existsSync(wtDir)) return false;
    const existing = relPaths.filter((rel) => existsSync(resolve(wtDir, rel)));
    if (existing.length === 0) return false;
    execFileSync("git", ["add", "-f", "--", ...existing], {
        cwd: wtDir,
        stdio: "pipe",
    });
    try {
        execFileSync("git", ["diff", "--cached", "--quiet"], {
            cwd: wtDir,
            stdio: "ignore",
        });
        return false;
    } catch {
        execFileSync(
            "git",
            ["commit", "-m", `chore(${stageLabel}): stage pipeline handoff artifacts on ${branch}`],
            { cwd: wtDir, stdio: "inherit" },
        );
        return true;
    }
}

function untrackTransientPipelineArtifacts(
    planWt: string,
    planBranch: string,
    runId: string,
    seed: string,
): void {
    if (!existsSync(planWt)) return;
    const targets = [`wayfinder/${runId}`, `handoff/${runId}`, `assets/${runId}`, ".playwright-mcp", "logs"];
    if (seed && !seed.startsWith("/")) {
        targets.push(seed);
    }
    ignoreMissing(["git", "rm", "-r", "--cached", "--ignore-unmatch", "--", ...targets], planWt);
    try {
        execFileSync("git", ["diff", "--cached", "--quiet"], {
            cwd: planWt,
            stdio: "ignore",
        });
    } catch {
        execFileSync(
            "git",
            ["commit", "-m", `chore(fs030-techcare): untrack transient pipeline artifacts on ${planBranch}`],
            { cwd: planWt, stdio: "inherit" },
        );
    }
}

export function assertFs030TechCarePrerequisites(
    repoDir: string,
    seeds: readonly string[],
    options: { dryRun?: boolean; allowDirty?: boolean } = {},
): void {
    if (ENABLED_AGENTS.length > MAX_AGENTS_CAP) {
        throw new Error(
            `FS-030 Tech.Care fleet invariant violated: ${ENABLED_AGENTS.length} agents enabled, exceeding cap of ${MAX_AGENTS_CAP}.`,
        );
    }

    const forbiddenRoles = new Set<string>([
        "codebase-mapper",
        "library-installer",
        "function-mapper",
        "mcp-provisioner",
        "spec-refiner",
        "planning-coordinator",
        "architecture-planner",
        "storage-planner",
        "stack-planner",
        "optimization-planner",
        "implementation-coordinator",
        "architecture-implementer",
        "storage-implementer",
        "stack-implementer",
        "optimization-implementer",
        "verification-coordinator",
        "architecture-tester",
        "storage-tester",
        "stack-tester",
        "optimization-tester",
        "visual-tester",
        "e2e-validator",
        "branch-merger",
    ]);

    for (const agent of ENABLED_AGENTS) {
        if (forbiddenRoles.has(agent)) {
            throw new Error(`FS-030 Tech.Care 3-agent fleet forbids role '${agent}'.`);
        }
        const model = STAGE_MODELS[agent];
        if (!model || isSandcastleQwenModel(model) || !ALLOWED_FS030_TECHCARE_MODELS.has(model)) {
            throw new Error(
                `FS-030 Tech.Care fleet requires Neon XHigh only (${Array.from(ALLOWED_FS030_TECHCARE_MODELS).join(", ")}). Agent '${agent}' has disallowed model '${model ?? ""}'.`,
            );
        }
        const promptFileName = FS030_TECHCARE_PROMPT_FILES[agent];
        if (!promptFileName) {
            throw new Error(`Missing prompt mapping for enabled agent '${agent}'.`);
        }
        const promptAbs = resolve(repoDir, resolveSandcastlePromptFile(promptFileName, repoDir));
        if (!existsSync(promptAbs) || !statSync(promptAbs).isFile()) {
            throw new Error(`Missing required Sandcastle prompt file for '${agent}': ${promptAbs}`);
        }
    }

    for (const seed of seeds) {
        const seedAbs = resolve(repoDir, seed);
        if (!existsSync(seedAbs) || !statSync(seedAbs).isFile()) {
            throw new Error(`Seed specification file not found: ${seedAbs}`);
        }
    }

    try {
        execFileSync("which", ["agy"], { stdio: "ignore" });
    } catch {
        const fallbackAgy = join(homedir(), ".local", "bin", "agy");
        if (!existsSync(fallbackAgy)) {
            throw new Error("Missing required 'agy' CLI binary on PATH (and ~/.local/bin/agy not found).");
        }
    }

    try {
        execFileSync("which", ["zip"], { stdio: "ignore" });
    } catch {
        throw new Error("Missing required 'zip' CLI utility on PATH for final submission packaging.");
    }

    if (!existsSync(LOCAL_PLAYWRIGHT_PYTHON)) {
        throw new Error(
            `Missing local Playwright Python runtime at '${LOCAL_PLAYWRIGHT_PYTHON}' required for Stage 3 visual verification.`,
        );
    }
    try {
        execFileSync(LOCAL_PLAYWRIGHT_PYTHON, ["-c", "import playwright.sync_api"], {
            stdio: "ignore",
        });
    } catch {
        throw new Error(
            `Python at '${LOCAL_PLAYWRIGHT_PYTHON}' cannot import 'playwright.sync_api'. Install Playwright or configure browser verification before running.`,
        );
    }

    try {
        const statusOut = execFileSync("git", ["status", "--porcelain", "--", ...IN_SCOPE_SUBMISSION_PATHS], {
            cwd: repoDir,
            encoding: "utf8",
            stdio: ["ignore", "pipe", "pipe"],
        }).trim();
        if (statusOut.length > 0) {
            const msg = [
                "[fs030-techcare] Uncommitted local files exist in submission paths (Sandcastle worktrees branch from committed HEAD):",
                statusOut,
                "Clean/move those files first before launching a live run, or pass --allow-dirty to intentionally branch from current HEAD.",
            ].join("\n");
            if (!options.dryRun && !options.allowDirty) {
                throw new Error(msg);
            }
            console.warn(msg);
        }
    } catch (err) {
        if (err instanceof Error && err.message.startsWith("[fs030-techcare]")) {
            throw err;
        }
    }
}

function syncFs030TechCarePrerequisites(
    planWt: string,
    planBranch: string,
    seed: string,
    repoDir: string,
): void {
    const copiedRelPaths: string[] = [];
    const copyFileAlways = (relPath: string): void => {
        const src = resolve(repoDir, relPath);
        const dst = resolve(planWt, relPath);
        if (existsSync(src) && statSync(src).isFile()) {
            mkdirSync(dirname(dst), { recursive: true });
            writeFileSync(dst, readFileSync(src));
            copiedRelPaths.push(relPath);
        }
    };

    copyFileAlways(seed);
    copyFileAlways("LANGUAGE.md");

    if (copiedRelPaths.length > 0) {
        forceCommitPipelineArtifacts(planWt, planBranch, copiedRelPaths, "fs030-techcare-prereq-sync");
        commitLeftovers(planWt, planBranch, "fs030-techcare-prereq-sync");
    }
}

async function seedStage1BlackboardScopeNote(blackboard: BlackboardServer): Promise<void> {
    const baseUrl = blackboard.getSnapshot().url;
    if (!baseUrl) return;
    const resp = await fetch(`${baseUrl}/api/finding`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
            sender: "api-schema-mapper",
            target: "all",
            content: FS030_TECHCARE_STAGE1_BLACKBOARD_SCOPE_NOTE,
        }),
    });
    if (!resp.ok) {
        throw new Error(`Failed to seed FS-030 Tech.Care Stage 1 Blackboard scope note: HTTP ${resp.status}`);
    }
}

function createFs030TechCareTaskRunner(repoDir: string): AgentTaskRunner {
    return ({
        name,
        branch,
        promptFile,
        model,
        manifestPaths,
        baseRef,
        runId,
        seed,
        planBranch,
        env,
        onAttemptStart,
        onStageSettled,
    }) =>
        runStageWithManifestGate(
            name,
            branch,
            manifestPaths,
            async () => {
                const wtDir = worktreeDir(branch, repoDir);
                const srcSeed = resolve(repoDir, seed);
                const dstSeed = resolve(wtDir, seed);
                if (existsSync(wtDir) && existsSync(srcSeed) && !existsSync(dstSeed)) {
                    mkdirSync(dirname(dstSeed), { recursive: true });
                    writeFileSync(dstSeed, readFileSync(srcSeed));
                }
                await acquireStaggeredAgyLaunchSlot(name, repoDir);
                const allowlist = STAGE_MCP_ALLOWLIST[name] ?? { servers: [], pinnedTools: [] };
                const scopedEnv: Record<string, string> = {
                    ...env,
                    SANDCASTLE_MCP_SERVERS: allowlist.servers.join(","),
                    SANDCASTLE_MCP_PINNED_TOOLS: allowlist.pinnedTools.join(","),
                };
                const cliLogFile = resolve(repoDir, ".sandcastle", "logs", `${runId}-${name}-cli.log`);
                try {
                    return await run({
                        name,
                        cwd: repoDir,
                        agent: antigravity(model, scopedEnv, cliLogFile),
                        sandbox: noSandbox(),
                        maxIterations: MAX_ITERATIONS,
                        promptFile,
                        promptArgs: {
                            BRANCH: branch,
                            RUN_ID: runId,
                            SEED_PATH: seed,
                            PLAN_BRANCH: planBranch,
                        },
                        branchStrategy: { type: "branch", branch, baseBranch: baseRef },
                        logging: {
                            type: "file",
                            verbose: true,
                            path: `.sandcastle/logs/${runId}-${name}.log`,
                        },
                        idleTimeoutSeconds: IDLE_TIMEOUT_SECONDS,
                    });
                } finally {
                    if (existsSync(wtDir)) {
                        ignoreMissing(["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", ".playwright-mcp", "logs"], wtDir);
                        ignoreMissing(["git", "clean", "-fd", "--", ".playwright-mcp", "logs"], wtDir);
                    }
                    // Force-commit gitignored wayfinder/handoff + extracted assets BEFORE assertStageManifest.
                    forceCommitPipelineArtifacts(
                        wtDir,
                        branch,
                        [`wayfinder/${runId}`, `handoff/${runId}`, `assets/${runId}`],
                        `fs030-techcare-${name}-artifacts`,
                    );
                }
            },
            {
                repoDir,
                baseRef,
                onAttemptStart,
                onStageSettled,
            },
        );
}

export function ensureSynthesizedFs030TechCareStage1Bridge(
    runId: string,
    seed: string,
    planBranch: string,
    repoDir: string = process.cwd(),
): void {
    const planWt = worktreeDir(planBranch, repoDir);
    const refinedSpecRel = `wayfinder/${runId}/refined-specification.md`;
    const refinedReadyRel = `handoff/${runId}/refined-spec-ready.txt`;
    const refinedSpecAbs = join(planWt, refinedSpecRel);
    const refinedReadyAbs = join(planWt, refinedReadyRel);

    let modified = false;
    if (!existsSync(refinedSpecAbs)) {
        mkdirSync(dirname(refinedSpecAbs), { recursive: true });
        const capturedAssets = listFilesRecursiveRel(planWt, `assets/${runId}`).sort();
        const sections: string[] = [
            `# Refined Specification (Auto-Bridged Stage 1 for Run \`${runId}\`)`,
            "",
            "## Active FS-030 Tech.Care Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs)",
            `- **Stage 1 Completed (1 Scanner, 0 MCPs):** \`api-schema-mapper\` (\`gemini-4-neon-xhigh\` -> \`wayfinder/${runId}/api-schemas.md\` + \`assets/${runId}/*\`).`,
            `- **Stage 2 Active Planner ONLY (0 MCPs):** \`visual-planner\` (\`gemini-4-neon-xhigh\`; \`planning-coordinator\`, \`architecture-planner\`, \`storage-planner\`, \`stack-planner\`, \`optimization-planner\`, and \`implementation-coordinator\` are ALL DISABLED). \`visual-planner\` owns the complete unified visual + frontend module/state blueprint (\`wayfinder/${runId}/visual-taste-direction.md\`) across every section of \`${seed}\` and MUST start immediately without waiting on or replying to disabled coordinators/peers.`,
            `- **Stage 3 Active Implementer ONLY (0 MCPs; uses local \`${LOCAL_PLAYWRIGHT_PYTHON}\` Playwright Chromium-1260):** \`visual-implementer\` (\`gemini-4-neon-xhigh\`, single worktree, zero parallel Stage 3 collision risk; sole owner of \`${SUBMISSION_DIR_REL}/\` and \`${SUBMISSION_ZIP_REL}\`).`,
            `- **Stage 4 & 5 Disabled:** Finished work stays isolated on \`agent/plan-${runId}\` for private human review and upload (never auto-merged or published).`,
            "",
            FS030_TECHCARE_GOVERNANCE_AND_SCOPE_DIRECTIVE,
            "",
            "## Captured Stage 1 Reference & Vector Assets",
            capturedAssets.length > 0
                ? capturedAssets.map((p) => `- \`${p}\``).join("\n")
                : `- (none saved under \`assets/${runId}/\` — inspect \`wayfinder/${runId}/api-schemas.md\` and fetch directly from the public Adobe XD URL in \`${seed}\`)`,
            "",
            `## Seed Specification (\`${seed}\`)`,
            readSeedTextSafely(seed, planWt),
        ];

        const apiSchemasAbs = join(planWt, "wayfinder", runId, "api-schemas.md");
        if (existsSync(apiSchemasAbs)) {
            sections.push("", "## Discovery Artifact: `api-schemas.md`", readFileSync(apiSchemasAbs, "utf8"));
        }
        writeFileSync(refinedSpecAbs, sections.join("\n") + "\n", "utf8");
        modified = true;
    }
    if (!existsSync(refinedReadyAbs)) {
        mkdirSync(dirname(refinedReadyAbs), { recursive: true });
        writeFileSync(refinedReadyAbs, `AUTO_BRIDGED_STAGE1 runId=${runId}\n${refinedSpecRel}\n`, "utf8");
        modified = true;
    }
    if (modified) {
        forceCommitPipelineArtifacts(
            planWt,
            planBranch,
            [refinedSpecRel, refinedReadyRel],
            "fs030-techcare-stage1-auto-bridge",
        );
    }
}

export function ensureSynthesizedFs030TechCareStage2Bridge(
    runId: string,
    seed: string,
    planBranch: string,
    repoDir: string = process.cwd(),
): void {
    const planWt = worktreeDir(planBranch, repoDir);
    const blueprintRel = `wayfinder/${runId}/implementation-blueprint.md`;
    const blueprintReadyRel = `handoff/${runId}/implementation-blueprint-ready.txt`;
    const blueprintAbs = join(planWt, blueprintRel);
    const blueprintReadyAbs = join(planWt, blueprintReadyRel);

    let modified = false;
    if (!existsSync(blueprintAbs)) {
        mkdirSync(dirname(blueprintAbs), { recursive: true });
        const capturedAssets = listFilesRecursiveRel(planWt, `assets/${runId}`).sort();
        const sections: string[] = [
            `# Implementation Blueprint (Auto-Bridged Stage 2 for Run \`${runId}\`)`,
            "",
            "## Sole Stage 3 Implementer Notice",
            "- `visual-implementer` is the **ONLY** active Stage 3 agent (all other implementers and coordinators are DISABLED). Proceed immediately without waiting on peers or `implementation-coordinator`.",
            `- Own 100% of \`${SUBMISSION_DIR_REL}/\` and \`${SUBMISSION_ZIP_REL}\` with zero edits to unrelated \`platodoom-cli\` files.`,
            "",
            FS030_TECHCARE_GOVERNANCE_AND_SCOPE_DIRECTIVE,
            "",
            "## Authoritative Reference Artifacts",
            `- Seed Specification: \`${seed}\``,
            `- Refined Specification & Live API Map: \`wayfinder/${runId}/refined-specification.md\`, \`wayfinder/${runId}/api-schemas.md\``,
            `- Visual Direction & Frontend Blueprint: \`wayfinder/${runId}/visual-taste-direction.md\``,
            ...(capturedAssets.length > 0 ? capturedAssets.map((p) => `- Captured Asset: \`${p}\``) : []),
        ];

        const visualPlanAbs = join(planWt, "wayfinder", runId, "visual-taste-direction.md");
        if (existsSync(visualPlanAbs)) {
            sections.push(
                "",
                "## Visual Direction & Frontend Blueprint (`visual-taste-direction.md`)",
                readFileSync(visualPlanAbs, "utf8"),
            );
        }
        writeFileSync(blueprintAbs, sections.join("\n") + "\n", "utf8");
        modified = true;
    }
    if (!existsSync(blueprintReadyAbs)) {
        mkdirSync(dirname(blueprintReadyAbs), { recursive: true });
        writeFileSync(blueprintReadyAbs, `AUTO_BRIDGED_STAGE2 runId=${runId}\n${blueprintRel}\n`, "utf8");
        modified = true;
    }
    if (modified) {
        forceCommitPipelineArtifacts(
            planWt,
            planBranch,
            [blueprintRel, blueprintReadyRel],
            "fs030-techcare-stage2-auto-bridge",
        );
    }
}

export function ensureSynthesizedFs030TechCareStage3Bridge(
    runId: string,
    seed: string,
    planBranch: string,
    repoDir: string = process.cwd(),
): void {
    const planWt = worktreeDir(planBranch, repoDir);
    const verifyRel = `wayfinder/${runId}/verification-blueprint.md`;
    const verifyReadyRel = `handoff/${runId}/verification-blueprint-ready.txt`;
    const verifyAbs = join(planWt, verifyRel);
    const verifyReadyAbs = join(planWt, verifyReadyRel);

    let modified = false;
    if (!existsSync(verifyAbs)) {
        mkdirSync(dirname(verifyAbs), { recursive: true });
        const impManifestAbs = join(planWt, "handoff", runId, "visual-implementer.txt");
        const impManifestBody = existsSync(impManifestAbs)
            ? readFileSync(impManifestAbs, "utf8").trim()
            : "(no handoff/visual-implementer.txt found)";

        const sections: string[] = [
            `# Verification Blueprint (Auto-Bridged Stage 3 Summary for Run \`${runId}\`)`,
            "",
            "## Implementer Manifest (`handoff/" + runId + "/visual-implementer.txt`)",
            "```text",
            impManifestBody,
            "```",
            "",
            "## Deliverable Paths (Isolated on `agent/plan-" + runId + "` — Do NOT Push Publicly)",
            `- Standalone Unminified Source & HTML Directory: \`${SUBMISSION_DIR_REL}/\``,
            `- Final Submission Archive: \`${SUBMISSION_ZIP_REL}\``,
            "",
            "## Reference Artifacts",
            `- Seed Specification: \`${seed}\``,
            `- Refined Specification: \`wayfinder/${runId}/refined-specification.md\``,
            `- Live API & Asset Schema Map: \`wayfinder/${runId}/api-schemas.md\``,
            `- Visual Direction & Frontend Blueprint: \`wayfinder/${runId}/visual-taste-direction.md\``,
            `- Implementation Blueprint: \`wayfinder/${runId}/implementation-blueprint.md\``,
        ];

        writeFileSync(verifyAbs, sections.join("\n") + "\n", "utf8");
        modified = true;
    }
    if (!existsSync(verifyReadyAbs)) {
        mkdirSync(dirname(verifyReadyAbs), { recursive: true });
        writeFileSync(verifyReadyAbs, `AUTO_BRIDGED_STAGE3 runId=${runId}\n${verifyRel}\n`, "utf8");
        modified = true;
    }
    if (modified) {
        forceCommitPipelineArtifacts(
            planWt,
            planBranch,
            [verifyRel, verifyReadyRel],
            "fs030-techcare-stage3-auto-bridge",
        );
    }
}

function exportArtifactsToLocalWorkspace(planWt: string, runId: string, repoDir: string): string[] {
    const exported: string[] = [];
    const candidateRelPaths = [
        `wayfinder/${runId}/api-schemas.md`,
        `wayfinder/${runId}/refined-specification.md`,
        `wayfinder/${runId}/visual-taste-direction.md`,
        `wayfinder/${runId}/implementation-blueprint.md`,
        `wayfinder/${runId}/verification-blueprint.md`,
        `handoff/${runId}/api-schema-mapper.txt`,
        `handoff/${runId}/visual-planner.txt`,
        `handoff/${runId}/visual-implementer.txt`,
        ...listFilesRecursiveRel(planWt, `assets/${runId}`),
    ];

    const seen = new Set<string>();
    for (const rel of candidateRelPaths) {
        if (seen.has(rel)) continue;
        seen.add(rel);
        const src = resolve(planWt, rel);
        if (existsSync(src) && statSync(src).isFile()) {
            const dst = resolve(repoDir, rel);
            mkdirSync(dirname(dst), { recursive: true });
            copyFileSync(src, dst);
            exported.push(rel);
        }
    }
    return exported;
}

export async function runFs030TechCareDiscoverySession(options: {
    runId: string;
    seed: string;
    planBranch: string;
    repoDir: string;
    taskRunner: AgentTaskRunner;
}): Promise<void> {
    const { runId, seed, planBranch, repoDir, taskRunner } = options;
    const planWt = await ensureWorktree(planBranch, repoDir, "HEAD");
    syncFs030TechCarePrerequisites(planWt, planBranch, seed, repoDir);

    const scannerDef = {
        name: "api-schema-mapper" as BlackboardAgentId,
        branch: `agent/api-schema-mapper-${runId}`,
        promptFile: resolveSandcastlePromptFile(FS030_TECHCARE_PROMPT_FILES["api-schema-mapper"], repoDir),
        manifest: `handoff/${runId}/api-schema-mapper.txt`,
        syncFiles: [`wayfinder/${runId}/api-schemas.md`, `handoff/${runId}/api-schema-mapper.txt`],
    };

    await ensureWorktree(scannerDef.branch, repoDir, planBranch);
    const scannerWt = worktreeDir(scannerDef.branch, repoDir);

    const blackboard = new BlackboardServer(runId, {
        repoDir,
        sessionName: "stage1-discovery-fs030-techcare",
        activeAgents: [scannerDef.name],
        workerAgents: [scannerDef.name],
    });
    await blackboard.start();

    try {
        await seedStage1BlackboardScopeNote(blackboard);
        await taskRunner({
            name: scannerDef.name,
            branch: scannerDef.branch,
            promptFile: scannerDef.promptFile,
            model: STAGE_MODELS[scannerDef.name],
            manifestPaths: scannerDef.manifest,
            baseRef: planBranch,
            runId,
            seed,
            planBranch,
            env: blackboard.agentEnv(scannerDef.name),
            onAttemptStart: () => blackboard.markAgentActive(scannerDef.name),
            onStageSettled: (outcome, err) => {
                const assetFiles = listFilesRecursiveRel(scannerWt, `assets/${runId}`);
                const files = collectAgentOutputFilesToSync({
                    sourceWorktree: scannerWt,
                    branch: scannerDef.branch,
                    baseRef: planBranch,
                    manifestPaths: scannerDef.manifest,
                    explicitSyncFiles: [...scannerDef.syncFiles, ...assetFiles],
                    repoDir,
                });
                syncRelativeFilesBetweenWorktrees(scannerWt, planWt, files);
                forceCommitPipelineArtifacts(
                    planWt,
                    planBranch,
                    [...scannerDef.syncFiles, `assets/${runId}`],
                    "fs030-techcare-stage1-sync",
                );
                if (outcome === "settled") {
                    blackboard.markAgentSettled(scannerDef.name);
                } else {
                    blackboard.markAgentTerminated(scannerDef.name, errorText(err));
                }
            },
        });
    } finally {
        await blackboard.close();
    }

    assertStageManifest(scannerDef.name, scannerDef.branch, scannerDef.manifest, repoDir);
    mergeInto(planBranch, scannerDef.branch, repoDir);
    teardownWorktree(scannerDef.branch, {
        repoDir,
        deleteBranch: true,
        verifiedTargetRef: planBranch,
    });

    ensureSynthesizedFs030TechCareStage1Bridge(runId, seed, planBranch, repoDir);
}

export async function runFs030TechCarePlanningSession(options: {
    runId: string;
    seed: string;
    planBranch: string;
    repoDir: string;
    taskRunner: AgentTaskRunner;
}): Promise<void> {
    const { runId, seed, planBranch, repoDir, taskRunner } = options;
    const planWt = await ensureWorktree(planBranch, repoDir, "HEAD");
    syncFs030TechCarePrerequisites(planWt, planBranch, seed, repoDir);
    ensureSynthesizedFs030TechCareStage1Bridge(runId, seed, planBranch, repoDir);

    const plannerDef = {
        name: "visual-planner" as BlackboardAgentId,
        branch: `agent/visual-planner-${runId}`,
        promptFile: resolveSandcastlePromptFile(FS030_TECHCARE_PROMPT_FILES["visual-planner"], repoDir),
        manifest: `handoff/${runId}/visual-planner.txt`,
        syncFiles: [`wayfinder/${runId}/visual-taste-direction.md`, `handoff/${runId}/visual-planner.txt`],
    };

    await ensureWorktree(plannerDef.branch, repoDir, planBranch);
    const plannerWt = worktreeDir(plannerDef.branch, repoDir);

    const blackboard = new BlackboardServer(runId, {
        repoDir,
        sessionName: "stage2-planning-fs030-techcare",
        activeAgents: [plannerDef.name],
        workerAgents: [plannerDef.name],
    });
    await blackboard.start();

    try {
        await taskRunner({
            name: plannerDef.name,
            branch: plannerDef.branch,
            promptFile: plannerDef.promptFile,
            model: STAGE_MODELS[plannerDef.name],
            manifestPaths: plannerDef.manifest,
            baseRef: planBranch,
            runId,
            seed,
            planBranch,
            env: blackboard.agentEnv(plannerDef.name),
            onAttemptStart: () => blackboard.markAgentActive(plannerDef.name),
            onStageSettled: (outcome, err) => {
                const assetFiles = listFilesRecursiveRel(plannerWt, `assets/${runId}`);
                const files = collectAgentOutputFilesToSync({
                    sourceWorktree: plannerWt,
                    branch: plannerDef.branch,
                    baseRef: planBranch,
                    manifestPaths: plannerDef.manifest,
                    explicitSyncFiles: [...plannerDef.syncFiles, ...assetFiles],
                    repoDir,
                });
                syncRelativeFilesBetweenWorktrees(plannerWt, planWt, files);
                forceCommitPipelineArtifacts(
                    planWt,
                    planBranch,
                    [...plannerDef.syncFiles, `assets/${runId}`],
                    "fs030-techcare-stage2-sync",
                );
                if (outcome === "settled") {
                    blackboard.markAgentSettled(plannerDef.name);
                } else {
                    blackboard.markAgentTerminated(plannerDef.name, errorText(err));
                }
            },
        });
    } finally {
        await blackboard.close();
    }

    assertStageManifest(plannerDef.name, plannerDef.branch, plannerDef.manifest, repoDir);
    mergeInto(planBranch, plannerDef.branch, repoDir);
    teardownWorktree(plannerDef.branch, {
        repoDir,
        deleteBranch: true,
        verifiedTargetRef: planBranch,
    });

    ensureSynthesizedFs030TechCareStage2Bridge(runId, seed, planBranch, repoDir);
}

export async function runFs030TechCareImplementationSession(options: {
    runId: string;
    seed: string;
    planBranch: string;
    repoDir: string;
    taskRunner: AgentTaskRunner;
}): Promise<void> {
    const { runId, seed, planBranch, repoDir, taskRunner } = options;
    const planWt = await ensureWorktree(planBranch, repoDir, "HEAD");
    syncFs030TechCarePrerequisites(planWt, planBranch, seed, repoDir);
    ensureSynthesizedFs030TechCareStage2Bridge(runId, seed, planBranch, repoDir);

    const implementerDef = {
        name: "visual-implementer" as BlackboardAgentId,
        branch: `agent/visual-implementer-${runId}`,
        promptFile: resolveSandcastlePromptFile(FS030_TECHCARE_PROMPT_FILES["visual-implementer"], repoDir),
        manifest: `handoff/${runId}/visual-implementer.txt`,
    };

    await ensureWorktree(implementerDef.branch, repoDir, planBranch);

    const blackboard = new BlackboardServer(runId, {
        repoDir,
        sessionName: "stage3-implementation-fs030-techcare",
        activeAgents: [implementerDef.name],
        workerAgents: [implementerDef.name],
    });
    await blackboard.start();

    try {
        await taskRunner({
            name: implementerDef.name,
            branch: implementerDef.branch,
            promptFile: implementerDef.promptFile,
            model: STAGE_MODELS[implementerDef.name],
            manifestPaths: implementerDef.manifest,
            baseRef: planBranch,
            runId,
            seed,
            planBranch,
            env: blackboard.agentEnv(implementerDef.name),
            onAttemptStart: () => blackboard.markAgentActive(implementerDef.name),
            onStageSettled: (outcome, err) => {
                if (outcome === "settled") {
                    blackboard.markAgentSettled(implementerDef.name);
                } else {
                    blackboard.markAgentTerminated(implementerDef.name, errorText(err));
                }
            },
        });
    } finally {
        await blackboard.close();
    }

    const impWt = worktreeDir(implementerDef.branch, repoDir);
    if (existsSync(impWt)) {
        ignoreMissing(["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", ".playwright-mcp", "logs"], impWt);
        ignoreMissing(["git", "clean", "-fd", "--", ".playwright-mcp", "logs"], impWt);
        forceCommitPipelineArtifacts(
            impWt,
            implementerDef.branch,
            [`handoff/${runId}`, `assets/${runId}`],
            "fs030-techcare-stage3-manifest",
        );
        commitLeftovers(impWt, implementerDef.branch, `fs030-techcare-stage3-${implementerDef.name}`);
    }
    assertStageManifest(implementerDef.name, implementerDef.branch, implementerDef.manifest, repoDir);
    mergeInto(planBranch, implementerDef.branch, repoDir);
    teardownWorktree(implementerDef.branch, {
        repoDir,
        deleteBranch: true,
        verifiedTargetRef: planBranch,
    });

    ensureSynthesizedFs030TechCareStage3Bridge(runId, seed, planBranch, repoDir);
}

export async function runFs030TechCarePipeline(options: {
    seedsInput?: string | readonly string[];
    kickstartMode?: KickstartMode;
    runId?: string;
    startStage?: 1 | 2 | 3;
    dryRun?: boolean;
    allowDirty?: boolean;
    repoDir?: string;
    taskRunner?: AgentTaskRunner;
} = {}): Promise<void> {
    const repoDir = resolveProjectRoot(options.repoDir ?? process.cwd());
    const kickstartMode = options.kickstartMode ?? "blackboard";
    const startStage = options.startStage ?? 1;
    const dryRun = options.dryRun ?? false;
    const allowDirty = options.allowDirty ?? false;
    const taskRunner = options.taskRunner ?? createFs030TechCareTaskRunner(repoDir);
    const rawSeedsInput = options.seedsInput ?? DEFAULT_SEED_PATH;
    const seeds = Array.isArray(rawSeedsInput) ? [...rawSeedsInput] : [rawSeedsInput as string];

    assertFs030TechCarePrerequisites(repoDir, seeds, { dryRun, allowDirty });
    bootstrapGrepShim(repoDir);
    bootstrapBlackboardShim(repoDir);
    bootstrapContextManifestShim(repoDir);

    await ensureColabGpuPreFlightGate({
        repoDir,
        stageModels: STAGE_MODELS,
        enabledAgents: ENABLED_AGENTS,
        skipLiveProvision: true,
    });

    if (dryRun) {
        const previewRunId = options.runId ?? mintRunId();
        const mcpSummary = ENABLED_AGENTS.map(
            (role) => `${role}:${STAGE_MCP_ALLOWLIST[role]?.servers.join("+") || "none"}(${STAGE_MCP_ALLOWLIST[role]?.pinnedTools.length ?? 0})`,
        ).join(", ");
        console.log(
            `[fs030-techcare] Dry-run preflight PASSED (0 LLM calls): seeds=${seeds.join(",")}, previewRunId=${previewRunId}, ` +
                `agents=${ENABLED_AGENTS.join(",")} (${ENABLED_AGENTS.length}/${MAX_AGENTS_CAP}), models=all:gemini-4-neon-xhigh, ` +
                `startStage=${startStage}, kickstart=${kickstartMode}, mcps=[${mcpSummary}], ` +
                `localPlaywright=${LOCAL_PLAYWRIGHT_PYTHON}, output=${SUBMISSION_DIR_REL}/ + ${SUBMISSION_ZIP_REL}, ` +
                `gitignoreSafeArtifacts=on, stage4=disabled, stage5=disabled`,
        );
        return;
    }

    cleanTransientWorktreeArtifacts(repoDir);
    mkdirSync(join(repoDir, ".sandcastle", "logs"), { recursive: true });

    for (const seed of seeds) {
        const runId = options.runId ?? mintRunId();
        const planBranch = `agent/plan-${runId}`;
        console.log(`[fs030-techcare] Run ID: ${runId}`);
        console.log(`[fs030-techcare] Target Branch: ${planBranch} (isolated from main; do NOT push publicly)`);
        console.log(`[fs030-techcare] Seed: ${resolve(repoDir, seed)}`);
        console.log(`[fs030-techcare] Start Stage: ${startStage}`);
        console.log(`[fs030-techcare] Roster (${ENABLED_AGENTS.length} agents, all gemini-4-neon-xhigh):`);
        for (const role of ENABLED_AGENTS) {
            const allow = STAGE_MCP_ALLOWLIST[role];
            const srvLabel = allow && allow.servers.length > 0 ? allow.servers.join(",") : "none";
            const pinCount = allow?.pinnedTools.length ?? 0;
            console.log(`  - ${role}: ${STAGE_MODELS[role]} (mcps=${srvLabel}, pinnedTools=${pinCount})`);
        }

        try {
            if (startStage <= 1) {
                await runFs030TechCareDiscoverySession({ runId, seed, planBranch, repoDir, taskRunner });
            }
            if (startStage <= 2) {
                await runFs030TechCarePlanningSession({ runId, seed, planBranch, repoDir, taskRunner });
            }
            if (startStage <= 3) {
                await runFs030TechCareImplementationSession({ runId, seed, planBranch, repoDir, taskRunner });
            }

            const planWt = worktreeDir(planBranch, repoDir);
            const exported = existsSync(planWt)
                ? exportArtifactsToLocalWorkspace(planWt, runId, repoDir)
                : [];
            if (existsSync(planWt)) {
                untrackTransientPipelineArtifacts(planWt, planBranch, runId, seed);
            }

            console.log(`\n[fs030-techcare] Stage 1 -> 2 -> 3 COMPLETE!`);
            console.log(`[fs030-techcare] Branch: ${planBranch} (isolated private branch — DO NOT push publicly)`);
            console.log(`[fs030-techcare] Plan:   wayfinder/${runId}/visual-taste-direction.md`);
            console.log(`[fs030-techcare] Files:  handoff/${runId}/visual-implementer.txt`);
            console.log(`[fs030-techcare] Output: ${SUBMISSION_DIR_REL}/ and ${SUBMISSION_ZIP_REL} on ${planBranch}`);
            if (exported.length > 0) {
                console.log(`[fs030-techcare] Exported review artifacts:\n  - ${exported.join("\n  - ")}`);
            }
            console.log(
                `[fs030-techcare] Next:   Inspect git diff --stat HEAD..${planBranch} or extract privately with ` +
                    `git checkout ${planBranch} -- ${SUBMISSION_DIR_REL} ${SUBMISSION_ZIP_REL}`,
            );
        } finally {
            for (const b of [
                `agent/api-schema-mapper-${runId}`,
                `agent/visual-planner-${runId}`,
                `agent/visual-implementer-${runId}`,
            ]) {
                if (existsSync(worktreeDir(b, repoDir))) {
                    removeWorktreeDir(b, { repoDir, consolidateBeforeRemove: false });
                }
            }
            removeWorktreeDir(planBranch, { repoDir, consolidateBeforeRemove: true });
            ignoreMissing(["git", "worktree", "prune"], repoDir);
        }
    }
}

function isMainEntry(): boolean {
    if (!process.argv[1]) return false;
    try {
        return realpathSync(fileURLToPath(import.meta.url)) === realpathSync(resolve(process.argv[1]));
    } catch {
        return resolve(fileURLToPath(import.meta.url)) === resolve(process.argv[1]);
    }
}

if (isMainEntry()) {
    try {
        const cliOpts = parseCliOptions(process.argv.slice(2));
        runFs030TechCarePipeline({
            seedsInput: cliOpts.seedsInput,
            kickstartMode: cliOpts.kickstartMode,
            runId: cliOpts.runId,
            startStage: cliOpts.startStage,
            dryRun: cliOpts.dryRun,
            allowDirty: cliOpts.allowDirty,
        })
            .then(() => {
                process.exit(0);
            })
            .catch((error) => {
                console.error(errorText(error));
                process.exit(1);
            });
    } catch (error) {
        console.error(errorText(error));
        process.exit(1);
    }
}
