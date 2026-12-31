#!/usr/bin/env node
import { createHash, randomBytes } from "node:crypto";
import {
  chmodSync,
  closeSync,
  copyFileSync,
  existsSync,
  fsyncSync,
  mkdirSync,
  openSync,
  readdirSync,
  readFileSync,
  realpathSync,
  renameSync,
  rmdirSync,
  statSync,
  unlinkSync,
  writeFileSync,
  writeSync,
} from "node:fs";
import { homedir } from "node:os";
import { delimiter, dirname, join, resolve, sep } from "node:path";

const argv = process.argv.slice(2);
if (
  argv.length >= 2 &&
  String(argv[0] || "").toLowerCase() === "films" &&
  (String(argv[1] || "").toLowerCase() === "context" || String(argv[1] || "").toLowerCase() === "message")
) {
  process.exit(runDirectorToolFastPath(argv.slice(1)));
}

const [{ spawn, spawnSync }, { fileURLToPath }] = await Promise.all([
  import("node:child_process"),
  import("node:url"),
]);

const isWin = process.platform === "win32";
const rawScriptPath = fileURLToPath(import.meta.url);
const realScriptPath = existsSync(rawScriptPath) ? realpathSync(rawScriptPath) : rawScriptPath;
const pkgRoot = resolve(dirname(realScriptPath), "..");

const RUNTIME_BUNDLE_MANIFEST = [
  "bin/platodoom.mjs",
  "requirements.txt",
  "scripts/postinstall.mjs",
  "platodoom/__init__.py",
  "platodoom/afk/__init__.py",
  "platodoom/afk/appliance.py",
  "platodoom/afk/blackboard.py",
  "platodoom/afk/chores.py",
  "platodoom/afk/cli.py",
  "platodoom/afk/config_schema.py",
  "platodoom/afk/control_plane.py",
  "platodoom/afk/coordinator.py",
  "platodoom/afk/evaluation_cascade.py",
  "platodoom/afk/event_queue.py",
  "platodoom/afk/git_gh.py",
  "platodoom/afk/git_stacking.py",
  "platodoom/afk/gui_runtime.py",
  "platodoom/afk/holdout_checklist.py",
  "platodoom/afk/human_questions.py",
  "platodoom/afk/llm_runner.py",
  "platodoom/afk/local_watchers.py",
  "platodoom/afk/onboarding.py",
  "platodoom/afk/outer_loop_hook.py",
  "platodoom/afk/paths.py",
  "platodoom/afk/polish_loop.py",
  "platodoom/afk/process_groups.py",
  "platodoom/afk/project_bootstrap.py",
  "platodoom/afk/provider_status.py",
  "platodoom/afk/quality_contract.py",
  "platodoom/afk/sandcastle_engine.py",
  "platodoom/afk/satisfaction_judge.py",
  "platodoom/afk/schedule.py",
  "platodoom/afk/sleep_wake.py",
  "platodoom/afk/state.py",
  "platodoom/afk/static_preview_server.py",
  "platodoom/afk/suggestions.py",
  "platodoom/afk/telegram.py",
  "platodoom/afk/telegram_commands.py",
  "platodoom/afk/tunnel.py",
  "platodoom/afk/visual_evidence.py",
  "platodoom/afk/webhook_server.py",
  "platodoom/afk/prompts/control-plane/exploratory-qa.md",
  "platodoom/afk/prompts/control-plane/holdout-planner.md",
  "platodoom/afk/prompts/control-plane/judge-pairwise.md",
  "platodoom/afk/prompts/control-plane/orchestrator.md",
  "platodoom/afk/prompts/control-plane/satisfaction-judge.md",
  "platodoom/afk/prompts/control-plane/spec-reviewer.md",
  "platodoom/afk/prompts/control-plane/spec.md",
  "platodoom/afk/prompts/control-plane/triage.md",
  "platodoom/afk/prompts/roles/api-schema-mapper.md",
  "platodoom/afk/prompts/roles/architecture-implementer.md",
  "platodoom/afk/prompts/roles/architecture-planner.md",
  "platodoom/afk/prompts/roles/codebase-mapper.md",
  "platodoom/afk/prompts/roles/e2e-validator.md",
  "platodoom/afk/prompts/roles/function-mapper.md",
  "platodoom/afk/prompts/roles/library-installer.md",
  "platodoom/afk/prompts/roles/mcp-provisioner.md",
  "platodoom/afk/prompts/roles/optimization-implementer.md",
  "platodoom/afk/prompts/roles/optimization-planner.md",
  "platodoom/afk/prompts/roles/spec-refiner.md",
  "platodoom/afk/prompts/roles/stack-implementer.md",
  "platodoom/afk/prompts/roles/stack-planner.md",
  "platodoom/afk/prompts/roles/storage-implementer.md",
  "platodoom/afk/prompts/roles/storage-planner.md",
  "platodoom/afk/prompts/roles/visual-implementer.md",
  "platodoom/afk/prompts/roles/visual-planner.md",
  "platodoom/afk/prompts/roles/visual-tester.md",
  "platodoom/afk/tools/__init__.py",
  "platodoom/afk/tools/cli.py",
  "platodoom/afk/tools/cli_discovery.py",
  "platodoom/afk/tools/env_wiring.py",
  "platodoom/afk/tools/format.py",
  "platodoom/afk/tools/mcp_catalog.py",
  "platodoom/afk/tools/mcp_client.py",
  "platodoom/afk/tools/mcp_registry.py",
  "platodoom/afk/tools/mcp_session.py",
  "platodoom/afk/tools/mcp_session_daemon.py",
  "platodoom/afk/tools/redact.py",
  "platodoom/afk/tools/search.py",
  "platodoom/afk/tools/skills.py",
  "platodoom/afk/tools/turn_state.py",
  "platodoom/afk/triggers/__init__.py",
  "platodoom/afk/triggers/exploratory_qa_scheduler.py",
  "platodoom/afk/triggers/github_scanner.py",
  "platodoom/afk/triggers/goals_scanner.py",
  "platodoom/afk/triggers/index.py",
  "platodoom/afk/triggers/live_error_scanner.py",
  "platodoom/afk/triggers/manual_queue_scanner.py",
  "platodoom/afk/triggers/specs_scanner.py",
  "platodoom/batch_orchestrator.py",
  "platodoom/batch_queue.py",
  "platodoom/bundle.py",
  "platodoom/cache_model.py",
  "platodoom/catalog.py",
  "platodoom/channels.py",
  "platodoom/character_swap.py",
  "platodoom/cli.py",
  "platodoom/config.py",
  "platodoom/dialogue_assembler.py",
  "platodoom/director_room.py",
  "platodoom/director_tools.py",
  "platodoom/discovery.py",
  "platodoom/episode_compiler.py",
  "platodoom/films.py",
  "platodoom/films_colab.py",
  "platodoom/films_prompts/00_scene_marker.md",
  "platodoom/films_prompts/01_screenwriter.md",
  "platodoom/films_prompts/02_entity_finder.md",
  "platodoom/films_prompts/04_shot_director.md",
  "platodoom/films_prompts/05a_subject_visual_brief.md",
  "platodoom/films_prompts/05b_setting_visual_brief.md",
  "platodoom/films_prompts/05c_asset_visual_brief.md",
  "platodoom/films_prompts/character_swap_refiner.md",
  "platodoom/films_prompts/character_swap_true_replace.md",
  "platodoom/films_prompts/minimax_h3_ref2va.md",
  "platodoom/films_prompts/qwen_image_2_1_edit.md",
  "platodoom/films_prompts/qwen_image_2_1_t2i.md",
  "platodoom/gcs_storage.py",
  "platodoom/gemini_compiler.py",
  "platodoom/image_prompt_compiler.py",
  "platodoom/image_studio.py",
  "platodoom/leases.py",
  "platodoom/llm_providers.py",
  "platodoom/mcp_bridge.py",
  "platodoom/onboarding.py",
  "platodoom/person_ortho.py",
  "platodoom/prompt_loader.py",
  "platodoom/repl.py",
  "platodoom/response_cache.py",
  "platodoom/rsi/__init__.py",
  "platodoom/rsi/afk.py",
  "platodoom/rsi/agy_runner.py",
  "platodoom/rsi/budget.py",
  "platodoom/rsi/cli.py",
  "platodoom/rsi/config.py",
  "platodoom/rsi/diff_gen.py",
  "platodoom/rsi/extract.py",
  "platodoom/rsi/filter.py",
  "platodoom/rsi/fs_utils.py",
  "platodoom/rsi/git_gh.py",
  "platodoom/rsi/guardrails.py",
  "platodoom/rsi/improve.py",
  "platodoom/rsi/omp_runner.py",
  "platodoom/rsi/preflight.py",
  "platodoom/rsi/qwen_coalesce.py",
  "platodoom/rsi/report.py",
  "platodoom/rsi/score.py",
  "platodoom/rsi/secret_guard.py",
  "platodoom/rsi/state.py",
  "platodoom/rsi/prompts/self-improvement-agent.md",
  "platodoom/rsi/prompts/scorers/ambiguity-handling-scorer.md",
  "platodoom/rsi/prompts/scorers/code-quality-scorer.md",
  "platodoom/rsi/prompts/scorers/cross-session-handoff-scorer.md",
  "platodoom/rsi/prompts/scorers/efficiency-scorer.md",
  "platodoom/rsi/prompts/scorers/redundant-tests-scorer.md",
  "platodoom/rsi/prompts/scorers/skill-attribution-scorer.md",
  "platodoom/rsi/prompts/scorers/task-compliance-scorer.md",
  "platodoom/rsi/prompts/scorers/trust-anti-reward-hacking-scorer.md",
  "platodoom/rsi/prompts/scorers/unnecessary-test-removal-scorer.md",
  "platodoom/rsi/prompts/scorers/verbosity-scorer.md",
  "platodoom/sandcastle.py",
  "platodoom/security.py",
  "platodoom/session.py",
  "platodoom/skills.py",
  "platodoom/social_auth.py",
  "platodoom/standby.py",
  "platodoom/swarm.py",
  "platodoom/terminal_ui.py",
  "platodoom/tools.py",
  "platodoom/vision.py",
  "platodoom/visual_styles.py",
  "platodoom/voice_studio.py",
  "platodoom/watermark.py",
  "platodoom/web_api.py",
  "platodoom/world_deltas.py",
  "platodoom/assets/platodoom_logo.png",
  "platodoom/assets/platodoom_utf8_blocks_truecolor.ansi",
  "curation/__init__.py",
  "curation/api_client.py",
  "curation/colab_server.py",
  "channels/knightcore/aesthetics.md",
  "notebooks/MiniMax_H3_Character_Swap.ipynb",
  "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb",
  "notebooks/MiniMax_H3_Episode_Batch.ipynb",
  "notebooks/MiniMax_H3_Episode_Engine.ipynb",
  "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
  "notebooks/Qwen_Image_2_1_Studio.ipynb",
  "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
  "notebooks/serve_sandcastle_vllm.ipynb",
  "scripts/__init__.py",
  "scripts/batch_cron_orchestrator.py",
  "scripts/migrate_drive_to_gcs.py",
  "scripts/omp_qwen_adapter.py",
  "scripts/overnight_pipeline_watchdog.py",
  "scripts/provision_colab_serving.py",
  "scripts/qwen_worktree_agent.py",
  "scripts/web_api_server.py",
  "server/__init__.py",
  "server/app.py",
  "server/cloudflare_tunnel.py",
  "server/seed_starter_assets.py",
];

const SYNTHETIC_INITS = {
  "curation/__init__.py": '"""Minimal runtime curation package for platodoom."""\n',
  "scripts/__init__.py": '"""Minimal runtime scripts package for platodoom."""\n',
};

function resolveWorkspaceDir(cwd) {
  let ws = resolve(cwd);
  if (ws.endsWith("/.platodoom/runtime")) {
    return resolve(ws, "..", "..");
  }
  if (ws.endsWith("/.platodoom")) {
    return resolve(ws, "..");
  }
  return ws;
}

function computeSourceDigest(srcRoot) {
  const hash = createHash("sha256");
  for (const rel of RUNTIME_BUNDLE_MANIFEST) {
    const fp = join(srcRoot, rel);
    let buf;
    if (existsSync(fp)) {
      buf = readFileSync(fp);
    } else if (rel in SYNTHETIC_INITS) {
      buf = Buffer.from(SYNTHETIC_INITS[rel], "utf8");
    } else {
      return null;
    }
    hash.update(`${rel}:${buf.length}\0`);
    hash.update(buf);
  }
  return hash.digest("hex").slice(0, 16);
}

function bootstrapLocalPlatodoomRuntime(cwd, sourceRoot) {
  const wsDir = resolveWorkspaceDir(cwd);
  const platoDir = join(wsDir, ".platodoom");
  const runtimeDir = join(platoDir, "runtime");

  for (const sub of [
    platoDir,
    join(platoDir, "sessions"),
    join(platoDir, "leases"),
    join(platoDir, "cache"),
    join(platoDir, "cache", "responses"),
    join(platoDir, "cache", "vision"),
    join(platoDir, "standby"),
  ]) {
    mkdirSync(sub, { recursive: true, mode: 0o700 });
    try {
      chmodSync(sub, 0o700);
    } catch {}
  }

  const digest = computeSourceDigest(sourceRoot);
  const versionFile = join(runtimeDir, "VERSION");
  const currentVersion = existsSync(versionFile) ? readFileSync(versionFile, "utf8").trim() : "";
  const actualRuntimeDigest = existsSync(join(runtimeDir, "platodoom", "cli.py"))
    ? computeSourceDigest(runtimeDir)
    : null;

  // Always verify actual file contents of runtimeDir (never trust a repo-committed VERSION file alone).
  if (
    resolve(sourceRoot) !== resolve(runtimeDir) &&
    digest &&
    (currentVersion !== digest || actualRuntimeDigest !== digest)
  ) {
    for (const rel of RUNTIME_BUNDLE_MANIFEST) {
      const srcFp = join(sourceRoot, rel);
      const dstFp = join(runtimeDir, rel);
      mkdirSync(dirname(dstFp), { recursive: true });
      if (existsSync(srcFp)) {
        copyFileSync(srcFp, dstFp);
      } else if (rel in SYNTHETIC_INITS) {
        writeFileSync(dstFp, SYNTHETIC_INITS[rel], "utf8");
      }
    }
    for (const execRel of [
      "bin/platodoom.mjs",
      "platodoom/cli.py",
      "scripts/batch_cron_orchestrator.py",
      "scripts/web_api_server.py",
      "server/app.py",
    ]) {
      const execFp = join(runtimeDir, execRel);
      if (existsSync(execFp)) {
        try {
          chmodSync(execFp, 0o755);
        } catch {}
      }
    }
    writeFileSync(versionFile, `${digest}\n`, "utf8");
  }

  const configPath = join(platoDir, "config.json");
  if (!existsSync(configPath)) {
    const defaultCfg = {
      version: 1,
      default_model: "qwen3.8-27b",
      default_gpu: "auto",
      default_engine: "auto",
      default_stack: null,
      default_access: "confirm-writes",
      default_backend: "colab",
      colab: {
        launch_mode: "ask",
        max_concurrent_sessions: 1,
        subscription_tier: "pro_plus",
        keepalive_interval_sec: 20,
      },
      batch: {
        lease_ttl_sec: 900,
        heartbeat_interval_sec: 60,
        max_transient_retries: 2,
        session_soft_limit_sec: 36000,
        nvme_min_free_gb: 15.0,
        gemini_compiler_model: "gemini-2.5-flash",
        archive_completed_after_hours: 48,
        cron_headless: true,
        cron_lock_path: "~/.platodoom/locks/batch_orchestrator.lock",
        cron_log_dir: "~/.platodoom/logs/batch_runs",
      },
      storage: {
        cache_backend: "hf_hub",
        gcs_bucket: null,
        gcs_project_id: "986841091516",
        gcs_credentials_path: null,
        gcs_models_prefix: "models/",
        gdrive_models_dir: "/content/drive/MyDrive/platodoom_models",
      },
      response_cache: {
        enabled: true,
        ttl_seconds: 604800,
        cache_nondeterministic: false,
      },
      vision: {
        default_detail_tier: "medium",
        active_image_budget: 4,
        max_images_per_turn: 6,
        max_request_image_b64_bytes: 2097152,
        max_input_file_bytes: 52428800,
        attachment_cache_ttl_sec: 86400,
      },
      auth: {
        hf_token_env: "PLATODOOM_HF_TOKEN",
        hf_token: null,
        ngrok_authtoken: null,
        tunnel_provider: "ngrok",
        google_token_path: "~/.mcp-colab/token.json",
        google_credentials_path: "~/.mcp-colab/credentials.json",
      },
      onboarding: {
        completed: false,
        skipped: false,
      },
      films: {
        refs_root_name: "PLATODOOM_FILMS_REFS",
        default_conflict_policy: "unique_suffix",
        oauth_client_id: null,
        oauth_client_secret: null,
        oauth_credentials_path: null,
        gemini_api_key: null,
        channels: {
          knightcore: {
            channel_kind: "ref2va",
            aspect_ratio: "9:16",
            render_profile: "realism_30step",
            default_visual_style: null,
            base_steps: 30,
            compiler_backend: "auto",
            default_clip_count: 6,
            autopilot: false,
            watermark_enabled: true,
          },
          "character-swap": {
            channel_kind: "character_swap",
            display_title: "character-swap — Video-to-Video Character Swap (LoRA V1.5)",
            render_profile: "swap_turbo_8step",
            compiler_backend: "auto",
            default_swap_style: "true_replace",
            default_prompt_refiner: true,
            default_sam_target: "person",
            default_resolution_cap: "768",
            default_prompt_refiner_mode: "refined",
            default_mask_expansion_px: 64,
            watermark_enabled: true,
          },
        },
      },
      llm_providers: {
        default_provider: "auto",
        lane2_cli_concurrency: 2,
        lane1_api_concurrency: 4,
        capability_cache_ttl_sec: 300,
        providers: {
          hf_router: {
            base_url: "https://router.huggingface.co/v1",
            model_id: "Qwen/Qwen4-35B-A3B",
            default_thinking: "high",
          },
          anthropic: {
            base_url: "https://api.anthropic.com/v1/messages",
            api_key: null,
            model_id: null,
            default_thinking: "default",
          },
          gemini: {
            base_url: "https://generativelanguage.googleapis.com/v1beta/models",
            model_id: "gemini-2.5-flash",
            default_thinking: "default",
          },
          openai_compat: {
            preset: null,
            base_url: null,
            api_key: null,
            model_id: null,
            default_thinking: "default",
            manual_wire_protocol: null,
          },
        },
      },
      models: {
        custom: {},
      },
      rsi: {
        home: null,
        mycastle_repo: null,
        skills_repo: null,
      },
      security: {
        extra_denylist_globs: [],
        redact_env_secrets: true,
      },
    };
    writeFileSync(configPath, `${JSON.stringify(defaultCfg, null, 2)}\n`, { encoding: "utf8", mode: 0o600 });
    try {
      chmodSync(configPath, 0o600);
    } catch {}
  }

  const gitExclude = join(wsDir, ".git", "info", "exclude");
  if (existsSync(join(wsDir, ".git"))) {
    try {
      mkdirSync(dirname(gitExclude), { recursive: true });
      const existing = existsSync(gitExclude) ? readFileSync(gitExclude, "utf8") : "";
      const lines = new Set(existing.split("\n").map((l) => l.trim()));
      if (!lines.has(".platodoom/") && !lines.has(".platodoom")) {
        const prefix = !existing || existing.endsWith("\n") ? "" : "\n";
        writeFileSync(gitExclude, `${existing}${prefix}.platodoom/\n`, "utf8");
      }
    } catch {}
  }

  return { platoDir, runtimeDir };
}

const { platoDir, runtimeDir } = bootstrapLocalPlatodoomRuntime(process.cwd(), pkgRoot);
const verifiedPkgDigest = computeSourceDigest(pkgRoot);
const verifiedRuntimeDigest = existsSync(join(runtimeDir, "platodoom", "cli.py"))
  ? computeSourceDigest(runtimeDir)
  : null;
const effectiveRuntimeRoot =
  verifiedPkgDigest && verifiedRuntimeDigest === verifiedPkgDigest ? runtimeDir : pkgRoot;

if (argv.length === 1 && (argv[0] === "-v" || argv[0] === "--version")) {
  const digestLabel = verifiedPkgDigest || "unknown";
  console.log(`platodoom v1.7.0 (runtime: ${digestLabel}, root: ${effectiveRuntimeRoot})`);
  for (const gDir of ["/opt/homebrew/share/platodoom/runtime", "/usr/local/share/platodoom/runtime"]) {
    const vFile = join(gDir, "VERSION");
    if (existsSync(vFile)) {
      try {
        const gDigest = readFileSync(vFile, "utf8").trim();
        if (verifiedPkgDigest && gDigest && gDigest !== verifiedPkgDigest) {
          console.error(
            `[platodoom] Warning: global runtime template (${gDir}, digest ${gDigest}) differs from active runtime (${verifiedPkgDigest}). Run 'python3 -m platodoom.bundle --install-global --force' to sync.`
          );
        }
      } catch {}
      break;
    }
  }
  process.exit(0);
}

const managedVenvPython = isWin
  ? join(homedir(), ".platodoom", "venv", "Scripts", "python.exe")
  : join(homedir(), ".platodoom", "venv", "bin", "python3");

function pythonHasCoreDeps(pyCmd) {
  const probe = spawnSync(pyCmd, ["-c", "import yaml, pydantic"], { stdio: "ignore" });
  return probe.status === 0;
}

// Never execute untrusted workspace-local binaries (.platodoom/.venv or .sandcastle/bin).
const candidates = isWin
  ? [managedVenvPython, "python", "python3"]
  : [
      managedVenvPython,
      "/opt/anaconda3/bin/python",
      "python3",
      "python",
    ];

let pythonBin =
  candidates.find((c) => (c === "python3" || c === "python" || existsSync(c)) && pythonHasCoreDeps(c)) ||
  null;

if (!pythonBin) {
  const postinstallScript = join(pkgRoot, "scripts", "postinstall.mjs");
  if (existsSync(postinstallScript)) {
    spawnSync(process.execPath, [postinstallScript], { stdio: "inherit" });
  }
  if (existsSync(managedVenvPython)) {
    pythonBin = managedVenvPython;
  } else {
    pythonBin =
      candidates.find((c) => c === "python3" || c === "python" || existsSync(c)) ||
      (isWin ? "python" : "python3");
  }
}

const hasExplicitHome = Boolean(
  (process.env.PLATODOOM_CONFIG_DIR && process.env.PLATODOOM_CONFIG_DIR.trim()) ||
  (process.env.PLATODOOM_HOME && process.env.PLATODOOM_HOME.trim())
);
const resolvedUserHome = hasExplicitHome
  ? (process.env.PLATODOOM_CONFIG_DIR || process.env.PLATODOOM_HOME)
  : (process.env.PLATODOOM_USER_HOME && process.env.PLATODOOM_USER_HOME.trim()) || join(homedir(), ".platodoom");

const childEnv = {
  ...process.env,
  PLATODOOM_RUNTIME_ROOT: effectiveRuntimeRoot,
  PLATODOOM_HOME: process.env.PLATODOOM_CONFIG_DIR || process.env.PLATODOOM_HOME || platoDir,
  PLATODOOM_USER_HOME: resolvedUserHome,
  PLATODOOM_HOME_IS_WORKSPACE: hasExplicitHome ? "0" : "1",
  PLATODOOM_WORKSPACE_HOME: platoDir,
  PYTHONPATH: process.env.PYTHONPATH
    ? `${effectiveRuntimeRoot}${delimiter}${process.env.PYTHONPATH}`
    : effectiveRuntimeRoot,
};

const child = spawn(pythonBin, ["-m", "platodoom.cli", ...argv], {
  stdio: "inherit",
  env: childEnv,
});

for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(sig, () => {
    try {
      if (child && !child.killed && child.exitCode === null) {
        child.kill(sig);
      }
    } catch {}
  });
}

child.on("error", (err) => {
  console.error(`[platodoom] Failed to launch Python CLI (${pythonBin}): ${err?.message || err}`);
  process.exit(1);
});

child.on("exit", (code, sig) => {
  if (sig === "SIGINT") {
    process.exit(130);
  }
  if (sig === "SIGTERM") {
    process.exit(143);
  }
  if (sig === "SIGHUP") {
    process.exit(129);
  }
  process.exit(code ?? 0);
});

// ---------------------------------------------------------------------------
// Pure-Node <= 50 ms Fast-Path for `platodoom films context|message` (FS-050 Part 3)
// 100% interoperable with `platodoom/director_tools.py` (zero Python spawn).
// ---------------------------------------------------------------------------

function runDirectorToolFastPath(toolArgv) {
  const SCHEMA_VERSION = 1;
  const CHANNEL_ID_RE = /^[a-z0-9][a-z0-9_-]{1,39}$/;
  const CHAPTER_ID_RE = /^[a-z0-9][a-z0-9_-]{0,63}$/;
  const RECORD_ID_RE = /^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$/;
  const VALID_CONTEXT_KINDS = [
    "chapter",
    "scenes",
    "entities",
    "shots",
    "sequences",
    "world_deltas",
    "visual_briefs",
    "messages",
    "prior_chapters",
  ];
  const SINGLETON_KINDS = ["chapter", "entities", "world_deltas", "messages"];
  const COLLECTION_KINDS = ["scenes", "shots", "visual_briefs"];
  const VALID_ROLES = ["screenwriter", "entity_finder", "shot_director", "visual_designer", "operator", "system"];
  const ROLE_ALIASES = {
    "01": "screenwriter",
    "01_screenwriter": "screenwriter",
    "02": "entity_finder",
    "02_entity_finder": "entity_finder",
    "04": "shot_director",
    "04_shot_director": "shot_director",
    "05": "visual_designer",
    "05a": "visual_designer",
    "05b": "visual_designer",
    "05c": "visual_designer",
    "05a_subject_visual_brief": "visual_designer",
    "05b_setting_visual_brief": "visual_designer",
    "05c_asset_visual_brief": "visual_designer",
    subject_visual_designer: "visual_designer",
    setting_visual_designer: "visual_designer",
    environment_designer: "visual_designer",
    asset_visual_designer: "visual_designer",
  };
  const VALID_MESSAGE_STATUSES = ["open", "replied", "acknowledged"];
  const STALL_ABORT_THRESHOLD = 3;
  const LOCK_STALE_MS = 5000;
  const LOCK_WAIT_TIMEOUT_MS = 5000;
  const SECRET_PATTERNS = [
    /\bhf_[A-Za-z0-9]{10,}\b/g,
    /\bsk-ant-[A-Za-z0-9_-]{12,}\b/g,
    /\bsk-or-[A-Za-z0-9_-]{12,}\b/g,
    /\bsk-[A-Za-z0-9_-]{16,}\b/g,
    /\bxai-[A-Za-z0-9_-]{12,}\b/g,
    /\bAIza[0-9A-Za-z_-]{20,}\b/g,
    /\bya29\.[0-9A-Za-z._-]+\b/g,
    /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}/gi,
  ];
  const ENV_SECRET_KEYS = [
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "PLATODOOM_HF_TOKEN",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENROUTER_API_KEY",
    "XAI_API_KEY",
    "PLATODOOM_LLM_API_KEY",
  ];

  const env = process.env;
  const extraSecrets = [];
  for (const k of ENV_SECRET_KEYS) {
    const v = String(env[k] || "").trim();
    if (v.length >= 8) extraSecrets.push(v);
  }

  function utcNowIso() {
    return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  }

  function expandTilde(p) {
    if (!p) return p;
    if (p === "~") return homedir();
    if (p.startsWith("~/") || p.startsWith("~\\")) return join(homedir(), p.slice(2));
    return p;
  }

  function resolvePathSafe(p) {
    const abs = resolve(expandTilde(p));
    const trailing = [];
    let cur = abs;
    while (!existsSync(cur)) {
      const parent = dirname(cur);
      if (parent === cur) break;
      trailing.unshift(cur.slice(parent.length + (parent.endsWith(sep) ? 0 : 1)));
      cur = parent;
    }
    let base = cur;
    if (existsSync(cur)) {
      try {
        base = realpathSync(cur);
      } catch {
        base = cur;
      }
    }
    return trailing.length ? join(base, ...trailing) : base;
  }

  function scrubSecrets(val) {
    if (typeof val === "string") {
      let out = val;
      for (const pat of SECRET_PATTERNS) {
        out = out.replace(pat, "[REDACTED]");
      }
      for (const lit of extraSecrets) {
        if (lit && out.includes(lit)) {
          out = out.split(lit).join("[REDACTED]");
        }
      }
      return out;
    }
    if (Array.isArray(val)) {
      return val.map((item) => scrubSecrets(item));
    }
    if (val && typeof val === "object") {
      const out = {};
      for (const [k, v] of Object.entries(val)) {
        out[scrubSecrets(k)] = scrubSecrets(v);
      }
      return out;
    }
    return val;
  }

  class FastToolError extends Error {
    constructor(code, message, statusCode = 400, details = {}) {
      super(`[${code}] ${message}`);
      this.code = String(code || "DIRECTOR_TOOL_ERROR");
      this.cleanMessage = String(scrubSecrets(String(message || this.code)));
      this.statusCode = Number(statusCode || 400);
      this.details = scrubSecrets(details && typeof details === "object" ? details : {});
    }
    toDict() {
      return {
        ok: false,
        error_code: this.code,
        message: this.cleanMessage,
        status_code: this.statusCode,
        details: this.details,
      };
    }
  }

  function resolveDirectorUserHome() {
    const explicitCfg = String(env.PLATODOOM_CONFIG_DIR || "").trim();
    if (explicitCfg) return resolvePathSafe(explicitCfg);

    const explicitHome = String(env.PLATODOOM_HOME || "").trim();
    const isWsDefault = String(env.PLATODOOM_HOME_IS_WORKSPACE || "").trim() === "1";
    const wsHomeRaw = String(env.PLATODOOM_WORKSPACE_HOME || "").trim();
    if (explicitHome) {
      const homePath = resolvePathSafe(explicitHome);
      let wsMatches = false;
      if (isWsDefault) {
        if (!wsHomeRaw) {
          wsMatches = true;
        } else {
          try {
            wsMatches = homePath === resolvePathSafe(wsHomeRaw);
          } catch {
            wsMatches = true;
          }
        }
      }
      if (!wsMatches) return homePath;
    }

    const userOverride = String(env.PLATODOOM_USER_HOME || "").trim();
    if (userOverride) return resolvePathSafe(userOverride);

    return resolvePathSafe(join(homedir(), ".platodoom"));
  }

  function hasUnsafePathChars(raw) {
    if (!raw || raw.includes("..") || raw.includes("/") || raw.includes("\\") || raw.includes("\0")) {
      return true;
    }
    for (let i = 0; i < raw.length; i += 1) {
      const c = raw.charCodeAt(i);
      if (c < 32 || c === 127) return true;
    }
    return false;
  }

  function validateScopedId(value, kind) {
    if (typeof value !== "string") {
      throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Scoped identifier for '${kind}' must be a non-empty string.`, 403, { kind });
    }
    const cleaned = value.trim();
    if (hasUnsafePathChars(cleaned)) {
      throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Forbidden path characters in ${kind}: '${cleaned.slice(0, 80)}'.`, 403, { kind });
    }
    if (kind === "channel_id") {
      if (!CHANNEL_ID_RE.test(cleaned)) {
        throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Invalid channel_id '${cleaned}'.`, 403, { kind, value: cleaned });
      }
      return cleaned;
    }
    if (kind === "chapter_id") {
      if (!CHAPTER_ID_RE.test(cleaned)) {
        throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Invalid chapter_id '${cleaned}'.`, 403, { kind, value: cleaned });
      }
      return cleaned;
    }
    if (kind === "record_id") {
      if (!RECORD_ID_RE.test(cleaned)) {
        throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Invalid record_id '${cleaned}'.`, 403, { kind, value: cleaned });
      }
      return cleaned;
    }
    throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Unknown scoped identifier kind '${kind}'.`, 403, { kind });
  }

  function assertWithinScope(candidate, allowedRoots) {
    const resolvedCand = resolvePathSafe(candidate);
    for (const root of allowedRoots) {
      const resolvedRoot = resolvePathSafe(root);
      if (resolvedCand === resolvedRoot || resolvedCand.startsWith(resolvedRoot + sep)) {
        return resolvedCand;
      }
    }
    throw new FastToolError(
      "WORKSPACE_SCOPE_VIOLATION",
      `Path '${resolvedCand}' escapes confined Director workspace scope.`,
      403,
      { candidate: resolvedCand }
    );
  }

  function normalizeRole(role) {
    let raw = String(role || "").trim().toLowerCase();
    if (raw in ROLE_ALIASES) raw = ROLE_ALIASES[raw];
    if (!VALID_ROLES.includes(raw)) {
      throw new FastToolError("INVALID_ROLE", `Unsupported Production Room role '${role}'.`, 400, { role: String(role || "") });
    }
    return raw;
  }

  function ensureDir0700(dirPath) {
    if (existsSync(dirPath)) {
      try {
        if ((statSync(dirPath).mode & 0o777) !== 0o700) chmodSync(dirPath, 0o700);
      } catch {}
      return;
    }
    mkdirSync(dirPath, { recursive: true, mode: 0o700 });
    try {
      chmodSync(dirPath, 0o700);
    } catch {}
  }

  function sortKeysDeep(val) {
    if (Array.isArray(val)) return val.map(sortKeysDeep);
    if (val && typeof val === "object") {
      const out = {};
      for (const k of Object.keys(val).sort()) {
        out[k] = sortKeysDeep(val[k]);
      }
      return out;
    }
    return val;
  }

  function atomicWriteJson0600(targetPath, payload) {
    ensureDir0700(dirname(targetPath));
    const serialized = `${JSON.stringify(sortKeysDeep(payload), null, 2)}\n`;
    const buf = Buffer.from(serialized, "utf8");
    const tmpPath = join(
      dirname(targetPath),
      `.tmp.${targetPath.split(sep).pop()}.${process.pid}.${randomBytes(4).toString("hex")}`
    );
    let fd = null;
    try {
      fd = openSync(tmpPath, "wx", 0o600);
      writeSync(fd, buf, 0, buf.length, 0);
      fsyncSync(fd);
      closeSync(fd);
      fd = null;
      renameSync(tmpPath, targetPath);
      try {
        chmodSync(targetPath, 0o600);
      } catch {}
    } catch (err) {
      if (fd !== null) {
        try {
          closeSync(fd);
        } catch {}
      }
      try {
        if (existsSync(tmpPath)) unlinkSync(tmpPath);
      } catch {}
      throw err;
    }
  }

  function sleepMs(ms) {
    try {
      const arr = new Int32Array(new SharedArrayBuffer(4));
      Atomics.wait(arr, 0, 0, Math.max(1, ms));
    } catch {
      const end = Date.now() + ms;
      while (Date.now() < end) {}
    }
  }

  function isPidAlive(pid) {
    if (!Number.isInteger(pid) || pid <= 0) return false;
    try {
      process.kill(pid, 0);
      return true;
    } catch (err) {
      return err && err.code === "EPERM";
    }
  }

  function withDirLock(lockDir, fn) {
    ensureDir0700(dirname(lockDir));
    const ownerFile = join(lockDir, "owner.json");
    const deadline = Date.now() + LOCK_WAIT_TIMEOUT_MS;
    let attempt = 0;
    let acquired = false;
    while (true) {
      try {
        mkdirSync(lockDir, { mode: 0o700 });
        acquired = true;
        try {
          writeFileSync(ownerFile, `${JSON.stringify({ pid: process.pid, acquired_at: Date.now() / 1000 })}\n`, {
            encoding: "utf8",
            mode: 0o600,
          });
        } catch {}
        break;
      } catch (err) {
        if (!err || err.code !== "EEXIST") throw err;
        try {
          const st = statSync(lockDir);
          if (Date.now() - st.mtimeMs >= LOCK_STALE_MS) {
            let alive = false;
            try {
              const ownerDoc = JSON.parse(readFileSync(ownerFile, "utf8"));
              alive = isPidAlive(Number(ownerDoc.pid || 0));
            } catch {
              alive = false;
            }
            if (!alive) {
              try {
                if (existsSync(ownerFile)) unlinkSync(ownerFile);
              } catch {}
              try {
                rmdirSync(lockDir);
              } catch {}
            }
          }
        } catch {}
        if (Date.now() >= deadline) {
          throw new FastToolError("WORKSPACE_LOCK_TIMEOUT", `Timed out waiting for workspace lock '${lockDir}'.`, 409);
        }
        attempt += 1;
        sleepMs(2 + (attempt % 5) * 2);
      }
    }
    try {
      return fn();
    } finally {
      if (acquired) {
        try {
          if (existsSync(ownerFile)) unlinkSync(ownerFile);
        } catch {}
        try {
          rmdirSync(lockDir);
        } catch {}
      }
    }
  }

  function readJsonScoped(fp, allowedRoots) {
    const safeFp = assertWithinScope(fp, allowedRoots);
    if (!existsSync(safeFp)) return null;
    try {
      const parsed = JSON.parse(readFileSync(safeFp, "utf8"));
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        throw new FastToolError("WORKSPACE_CORRUPT_JSON", `Workspace file '${safeFp}' must contain a JSON object.`, 500);
      }
      return parsed;
    } catch (err) {
      if (err instanceof FastToolError) throw err;
      throw new FastToolError("WORKSPACE_CORRUPT_JSON", `Corrupt JSON in workspace file '${safeFp}': ${err.message}`, 500);
    }
  }

  function parseFlags(tokens) {
    const positionals = [];
    const values = Object.create(null);
    const flags = new Set();
    const boolFlags = new Set(["--needs-reply", "--help", "-h"]);
    let i = 0;
    while (i < tokens.length) {
      const tok = tokens[i];
      if (tok === "--") {
        positionals.push(...tokens.slice(i + 1));
        break;
      }
      if (tok.startsWith("--")) {
        const eqIdx = tok.indexOf("=");
        if (eqIdx !== -1) {
          const k = tok.slice(0, eqIdx);
          const v = tok.slice(eqIdx + 1);
          (values[k] ||= []).push(v);
          i += 1;
        } else if (boolFlags.has(tok)) {
          flags.add(tok);
          i += 1;
        } else if (i + 1 < tokens.length) {
          (values[tok] ||= []).push(tokens[i + 1]);
          i += 2;
        } else {
          flags.add(tok);
          i += 1;
        }
      } else if (tok === "-h") {
        flags.add("-h");
        i += 1;
      } else {
        positionals.push(tok);
        i += 1;
      }
    }
    return { positionals, values, flags };
  }

  function firstVal(values, keys, defVal = null) {
    for (const k of keys) {
      const arr = values[k];
      if (arr && arr.length) return arr[arr.length - 1];
    }
    return defVal;
  }

  function emit(payload, exitCode) {
    const clean = scrubSecrets(payload);
    process.stdout.write(`${JSON.stringify(clean)}\n`);
    return exitCode;
  }

  try {
    if (!toolArgv || !toolArgv.length) {
      throw new FastToolError("INVALID_CLI_USAGE", "Expected subcommand 'context' or 'message'.", 400);
    }
    const toolName = String(toolArgv[0] || "").trim().toLowerCase();
    const { positionals, values, flags } = parseFlags(toolArgv.slice(1));

    if (flags.has("--help") || flags.has("-h")) {
      return emit(
        {
          ok: true,
          usage: [
            "platodoom films context list [--kind <k>] [--channel <cid>] [--chapter <chap>]",
            "platodoom films context search --query <q> [--kind <k>] [--limit <n>] [--channel <cid>] [--chapter <chap>]",
            "platodoom films context get --kind <k> [--id <id>] [--channel <cid>] [--chapter <chap>]",
            "platodoom films message send --from <role> --to <role> --body <text> [--needs-reply] [--reply-to <msg_id>] [--artifact-ref <id> ...]",
            "platodoom films message list [--to <role>] [--from <role>] [--status open|replied|acknowledged]",
          ],
        },
        0
      );
    }

    const rawChannel = firstVal(values, ["--channel", "--channel-id"], env.PLATODOOM_DIRECTOR_CHANNEL_ID || null);
    const rawChapter = firstVal(values, ["--chapter", "--chapter-id"], env.PLATODOOM_DIRECTOR_CHAPTER_ID || null);
    if (!rawChannel || !rawChapter) {
      throw new FastToolError(
        "MISSING_WORKSPACE_SCOPE",
        "Both --channel (or PLATODOOM_DIRECTOR_CHANNEL_ID) and --chapter (or PLATODOOM_DIRECTOR_CHAPTER_ID) are required.",
        400
      );
    }

    const channelId = validateScopedId(rawChannel, "channel_id");
    const chapterId = validateScopedId(rawChapter, "chapter_id");
    const workerId = firstVal(values, ["--worker-id"], env.PLATODOOM_DIRECTOR_WORKER_ID || null);
    const turnId = firstVal(values, ["--turn-id"], env.PLATODOOM_DIRECTOR_TURN_ID || null);

    const userHome = resolveDirectorUserHome();
    const directorRoot = resolvePathSafe(join(userHome, "films", "director"));
    const channelDir = assertWithinScope(join(directorRoot, channelId), [directorRoot]);
    const chapterDir = assertWithinScope(join(channelDir, chapterId), [channelDir]);
    const continuityPath = join(channelDir, "channel_continuity.json");
    const writeLockDir = join(chapterDir, ".write.lock");
    const stallStatePath = join(chapterDir, "stall_state.json");

    function ensureWorkspaceLayout() {
      if (existsSync(chapterDir)) return;
      for (const d of [
        userHome,
        join(userHome, "films"),
        directorRoot,
        channelDir,
        chapterDir,
        join(chapterDir, "scenes"),
        join(chapterDir, "shots"),
        join(chapterDir, "visual_briefs"),
      ]) {
        ensureDir0700(d);
      }
    }

    function iterCollectionDocs(kind) {
      const subdir = join(chapterDir, kind);
      if (!existsSync(subdir)) return [];
      assertWithinScope(subdir, [chapterDir]);
      const files = readdirSync(subdir)
        .filter((f) => f.endsWith(".json") && !f.startsWith(".tmp."))
        .sort();
      const out = [];
      for (const f of files) {
        const doc = readJsonScoped(join(subdir, f), [chapterDir]);
        if (doc) out.push([f.slice(0, -5), doc]);
      }
      return out;
    }

    function loadContinuity() {
      const doc = readJsonScoped(continuityPath, [channelDir]);
      if (!doc) {
        return {
          schema_version: SCHEMA_VERSION,
          version: 0,
          channel_id: channelId,
          completed_chapters: [],
          entities: {},
          closing_scene_end_state: [],
          surviving_world_deltas: {},
          updated_at: null,
        };
      }
      return doc;
    }

    function listPriorChapters() {
      const out = [];
      const seen = new Set();
      if (existsSync(channelDir)) {
        for (const name of readdirSync(channelDir).sort()) {
          if (name.startsWith(".") || name === chapterId || !CHAPTER_ID_RE.test(name)) continue;
          const child = join(channelDir, name);
          let safeChild;
          try {
            if (!statSync(child).isDirectory()) continue;
            safeChild = assertWithinScope(child, [channelDir]);
          } catch {
            continue;
          }
          const chapFile = join(safeChild, "chapter.json");
          if (existsSync(chapFile)) {
            const doc = readJsonScoped(chapFile, [channelDir]) || {};
            seen.add(name);
            out.push({
              chapter_id: name,
              episode_title: String(doc.episode_title || ""),
              status: String(doc.status || ""),
              version: Number(doc.version || 0),
              scene_count: Array.isArray(doc.scene_boundaries) ? doc.scene_boundaries.length : 0,
              updated_at: doc.updated_at ?? null,
            });
          }
        }
      }
      const cont = loadContinuity();
      for (const entry of Array.isArray(cont.completed_chapters) ? cont.completed_chapters : []) {
        if (!entry || typeof entry !== "object") continue;
        const cid = String(entry.chapter_id || "").trim();
        if (cid && cid !== chapterId && !seen.has(cid)) {
          seen.add(cid);
          out.push({
            chapter_id: cid,
            episode_title: String(entry.episode_title || ""),
            status: "completed",
            version: Number(cont.version || 0),
            scene_count: Number(entry.scene_count || 0),
            updated_at: entry.completed_at ?? null,
          });
        }
      }
      return out;
    }

    function readPriorChapter(recordId) {
      if (!recordId || !String(recordId).trim() || String(recordId).trim().toLowerCase() === "continuity") {
        return loadContinuity();
      }
      const rawId = String(recordId).trim();
      if (hasUnsafePathChars(rawId)) {
        throw new FastToolError(
          "WORKSPACE_SCOPE_VIOLATION",
          `Forbidden traversal or path separator in prior_chapters id '${rawId.slice(0, 80)}'.`,
          403
        );
      }
      const parts = rawId.split(":");
      const priorChapId = validateScopedId(parts[0], "chapter_id");
      if (priorChapId === chapterId) {
        throw new FastToolError(
          "WORKSPACE_SCOPE_VIOLATION",
          `Chapter '${priorChapId}' is the active chapter; query active kinds instead of prior_chapters.`,
          403
        );
      }
      const priorDir = assertWithinScope(join(channelDir, priorChapId), [channelDir]);
      if (!existsSync(priorDir) || !statSync(priorDir).isDirectory()) {
        const cont = loadContinuity();
        for (const entry of Array.isArray(cont.completed_chapters) ? cont.completed_chapters : []) {
          if (entry && typeof entry === "object" && String(entry.chapter_id || "") === priorChapId) {
            return {
              chapter_id: priorChapId,
              continuity_entry: entry,
              entities: cont.entities || {},
              closing_scene_end_state: cont.closing_scene_end_state || [],
              surviving_world_deltas: cont.surviving_world_deltas || {},
            };
          }
        }
        throw new FastToolError("RECORD_NOT_FOUND", `Prior chapter '${priorChapId}' was not found in channel '${channelId}'.`, 404);
      }
      if (parts.length === 1) {
        return {
          chapter_id: priorChapId,
          chapter: readJsonScoped(join(priorDir, "chapter.json"), [channelDir]) || {},
          entities: readJsonScoped(join(priorDir, "entities.json"), [channelDir]) || {},
          world_deltas: readJsonScoped(join(priorDir, "world_deltas.json"), [channelDir]) || {},
        };
      }
      const subkind = parts[1].trim().toLowerCase();
      if (SINGLETON_KINDS.includes(subkind) && parts.length === 2) {
        const doc = readJsonScoped(join(priorDir, `${subkind}.json`), [channelDir]);
        if (!doc) throw new FastToolError("RECORD_NOT_FOUND", `Prior chapter record '${rawId}' not found.`, 404);
        return doc;
      }
      if (COLLECTION_KINDS.includes(subkind) && parts.length === 3) {
        const subRecId = validateScopedId(parts[2], "record_id");
        const doc = readJsonScoped(join(priorDir, subkind, `${subRecId}.json`), [channelDir]);
        if (!doc) throw new FastToolError("RECORD_NOT_FOUND", `Prior chapter record '${rawId}' not found.`, 404);
        return doc;
      }
      throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Malformed prior_chapters selector '${rawId}'.`, 403);
    }

    function computeSequences() {
      const seqs = {};
      for (const [sceneId, sdoc] of iterCollectionDocs("scenes")) {
        for (const beat of Array.isArray(sdoc.beats) ? sdoc.beats : []) {
          if (!beat || typeof beat !== "object") continue;
          const seqId = String(beat.sequence_id || "").trim();
          if (!seqId) continue;
          const bucket = (seqs[seqId] ||= {
            sequence_id: seqId,
            scene_ids: [],
            beat_ids: [],
            shot_ids: [],
            beats: [],
            shots: [],
          });
          if (!bucket.scene_ids.includes(sceneId)) bucket.scene_ids.push(sceneId);
          const bid = String(beat.beat_id || "").trim();
          if (bid && !bucket.beat_ids.includes(bid)) bucket.beat_ids.push(bid);
          bucket.beats.push({ scene_id: sceneId, ...beat });
        }
      }
      for (const [sceneId, shdoc] of iterCollectionDocs("shots")) {
        for (const shot of Array.isArray(shdoc.shots) ? shdoc.shots : []) {
          if (!shot || typeof shot !== "object") continue;
          const seqId = String(shot.sequence_id || "").trim();
          if (!seqId) continue;
          const bucket = (seqs[seqId] ||= {
            sequence_id: seqId,
            scene_ids: [],
            beat_ids: [],
            shot_ids: [],
            beats: [],
            shots: [],
          });
          if (!bucket.scene_ids.includes(sceneId)) bucket.scene_ids.push(sceneId);
          const sid = String(shot.shot_id || "").trim();
          if (sid && !bucket.shot_ids.includes(sid)) bucket.shot_ids.push(sid);
          bucket.shots.push({ scene_id: sceneId, ...shot });
        }
      }
      return seqs;
    }

    function computeVersionStamp() {
      const entries = [];
      for (const sKind of SINGLETON_KINDS) {
        const fp = join(chapterDir, `${sKind}.json`);
        if (existsSync(fp)) {
          try {
            const doc = JSON.parse(readFileSync(fp, "utf8"));
            entries.push(`${sKind}.json:${doc.version ?? 0}:${doc.updated_at ?? ""}`);
          } catch {
            entries.push(`${sKind}.json:err`);
          }
        }
      }
      for (const cKind of COLLECTION_KINDS) {
        const subdir = join(chapterDir, cKind);
        if (existsSync(subdir)) {
          for (const fname of readdirSync(subdir).filter((f) => f.endsWith(".json") && !f.startsWith(".tmp.")).sort()) {
            try {
              const doc = JSON.parse(readFileSync(join(subdir, fname), "utf8"));
              entries.push(`${cKind}/${fname}:${doc.version ?? 0}:${doc.updated_at ?? ""}`);
            } catch {
              entries.push(`${cKind}/${fname}:err`);
            }
          }
        }
      }
      if (existsSync(continuityPath)) {
        try {
          const cdoc = JSON.parse(readFileSync(continuityPath, "utf8"));
          entries.push(`continuity:${cdoc.version ?? 0}:${cdoc.updated_at ?? ""}`);
        } catch {
          entries.push("continuity:err");
        }
      }
      return createHash("sha256").update(entries.join("\n"), "utf8").digest("hex").slice(0, 24);
    }

    function recordStallCheck(tool, op, argsObj) {
      if (!workerId && !turnId) return null;
      const wKey = `${String(workerId || "worker").trim()}::${String(turnId || "default").trim()}`;
      const canonicalArgs = JSON.stringify(sortKeysDeep(argsObj));
      const argsHash = createHash("sha256").update(canonicalArgs, "utf8").digest("hex").slice(0, 24);
      const stateDigest = computeVersionStamp();
      const callSig = `${tool}|${op}|${argsHash}`;
      ensureWorkspaceLayout();
      let streak = 1;
      withDirLock(writeLockDir, () => {
        const stallDoc = readJsonScoped(stallStatePath, [chapterDir]) || {
          schema_version: SCHEMA_VERSION,
          trackers: {},
        };
        if (!stallDoc.trackers || typeof stallDoc.trackers !== "object") stallDoc.trackers = {};
        const prev = stallDoc.trackers[wKey];
        if (prev && prev.call_sig === callSig && prev.state_digest === stateDigest) {
          streak = Number(prev.streak || 1) + 1;
        } else {
          streak = 1;
        }
        stallDoc.trackers[wKey] = {
          call_sig: callSig,
          tool,
          op,
          args_hash: argsHash,
          state_digest: stateDigest,
          streak,
          updated_at: utcNowIso(),
        };
        stallDoc.updated_at = utcNowIso();
        atomicWriteJson0600(stallStatePath, stallDoc);
      });
      if (streak >= STALL_ABORT_THRESHOLD) {
        throw new FastToolError(
          "WORKER_TOOL_LOOP_STALL",
          `Worker '${wKey}' repeated identical unchanged ${tool}(${op}) call ${streak} consecutive times (threshold=${STALL_ABORT_THRESHOLD}); aborting wedged turn.`,
          422,
          { worker_id: workerId, turn_id: turnId, tool, op, args_hash: argsHash, state_digest: stateDigest, streak }
        );
      }
      if (streak === 2) {
        return `Deduplication notice: identical ${tool}(${op}) query repeated with unchanged workspace state; proceed using the returned record rather than re-querying (a 3rd consecutive repeat aborts with WORKER_TOOL_LOOP_STALL).`;
      }
      return null;
    }

    function flattenFields(obj, prefix = "", out = []) {
      if (typeof obj === "string") {
        if (obj.trim()) out.push([prefix || "value", obj]);
      } else if (Array.isArray(obj)) {
        for (let i = 0; i < obj.length; i += 1) {
          flattenFields(obj[i], `${prefix}[${i}]`, out);
        }
      } else if (obj && typeof obj === "object") {
        for (const [k, v] of Object.entries(obj)) {
          flattenFields(v, prefix ? `${prefix}.${k}` : k, out);
        }
      }
      return out;
    }

    function scoreRecord(doc, queryLower, tokens) {
      let score = 0;
      const matchedFields = [];
      let bestExcerpt = "";
      for (const [fieldPath, text] of flattenFields(doc)) {
        const low = text.toLowerCase();
        let hits = 0;
        if (queryLower && low.includes(queryLower)) {
          score += 5;
          hits += 1;
        }
        for (const tok of tokens) {
          if (low.includes(tok)) {
            score += 1;
            hits += 1;
          }
        }
        if (hits > 0) {
          if (matchedFields.length < 8 && !matchedFields.includes(fieldPath)) matchedFields.push(fieldPath);
          if (!bestExcerpt) bestExcerpt = text.replace(/\s+/g, " ").trim().slice(0, 220);
        }
      }
      return { score, matchedFields, bestExcerpt };
    }

    if (toolName === "context") {
      const op = String(positionals[0] || firstVal(values, ["--op"], "") || "").trim().toLowerCase();
      if (!["list", "search", "get"].includes(op)) {
        throw new FastToolError("INVALID_CONTEXT_OP", `Unsupported films_context operation '${op}'. Expected 'list', 'search', or 'get'.`, 400);
      }
      const rawKind = firstVal(values, ["--kind"], null);
      let normKind = null;
      if (rawKind !== null && String(rawKind).trim()) {
        const kStr = String(rawKind).trim();
        if (hasUnsafePathChars(kStr)) {
          throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Forbidden path characters in context kind '${kStr.slice(0, 80)}'.`, 403);
        }
        normKind = kStr.toLowerCase();
        if (!VALID_CONTEXT_KINDS.includes(normKind)) {
          throw new FastToolError("INVALID_CONTEXT_KIND", `Unknown context kind '${rawKind}'.`, 400);
        }
      }
      const rawRecId = firstVal(values, ["--id", "--record-id"], null);
      const cleanRecId = rawRecId !== null && String(rawRecId).trim() ? String(rawRecId).trim() : null;
      const cleanQuery = String(firstVal(values, ["--query", "--q"], "") || "").trim();
      const rawLimit = firstVal(values, ["--limit"], "20");
      const cleanLimit = Math.max(1, Math.min(200, Number.parseInt(String(rawLimit), 10) || 20));

      const dedupNotice = recordStallCheck("films_context", op, {
        kind: normKind || "",
        record_id: cleanRecId || "",
        query: cleanQuery.toLowerCase(),
        limit: cleanLimit,
      });

      if (op === "list") {
        const kindsToList = normKind ? [normKind] : VALID_CONTEXT_KINDS;
        const inventory = {};
        for (const k of kindsToList) {
          if (SINGLETON_KINDS.includes(k)) {
            const doc = readJsonScoped(join(chapterDir, `${k}.json`), [chapterDir]);
            if (!doc) {
              inventory[k] = [];
            } else {
              const entry = {
                id: k === "chapter" ? chapterId : k,
                version: Number(doc.version || 0),
                updated_at: doc.updated_at ?? null,
              };
              if (k === "entities") {
                entry.counts = {
                  subjects: Object.keys(doc.subjects || {}).length,
                  settings: Object.keys(doc.settings || {}).length,
                  assets: Object.keys(doc.assets || {}).length,
                };
              } else if (k === "messages") {
                const msgs = Array.isArray(doc.messages) ? doc.messages : [];
                entry.total = msgs.length;
                entry.open_needs_reply = msgs.filter((m) => m && m.needs_reply && m.status === "open").length;
              }
              inventory[k] = [entry];
            }
          } else if (COLLECTION_KINDS.includes(k)) {
            inventory[k] = iterCollectionDocs(k).map(([rid, doc]) => ({
              id: rid,
              version: Number(doc.version || 0),
              updated_at: doc.updated_at ?? null,
            }));
          } else if (k === "sequences") {
            const seqs = computeSequences();
            inventory[k] = Object.keys(seqs)
              .sort()
              .map((seqId) => ({
                id: seqId,
                scene_ids: seqs[seqId].scene_ids,
                beat_count: seqs[seqId].beat_ids.length,
                shot_count: seqs[seqId].shot_ids.length,
              }));
          } else if (k === "prior_chapters") {
            const cont = loadContinuity();
            const items = [
              {
                id: "continuity",
                version: Number(cont.version || 0),
                completed_chapters: Array.isArray(cont.completed_chapters) ? cont.completed_chapters.length : 0,
                entity_count: Object.keys(cont.entities || {}).length,
              },
            ];
            for (const p of listPriorChapters()) {
              items.push({
                id: p.chapter_id,
                version: p.version,
                episode_title: p.episode_title,
                status: p.status,
              });
            }
            inventory[k] = items;
          }
        }
        const res = {
          ok: true,
          op: "list",
          channel_id: channelId,
          chapter_id: chapterId,
          workspace_version_stamp: computeVersionStamp(),
          inventory,
        };
        if (dedupNotice) res.deduplication_notice = dedupNotice;
        return emit(res, 0);
      }

      if (op === "get") {
        if (!normKind) {
          throw new FastToolError("MISSING_CONTEXT_KIND", "films_context(op='get') requires 'kind'.", 400);
        }
        let record;
        if (normKind === "sequences") {
          const seqs = computeSequences();
          if (!cleanRecId) {
            record = { schema_version: SCHEMA_VERSION, sequences: seqs, sequence_ids: Object.keys(seqs).sort() };
          } else {
            const rid = validateScopedId(cleanRecId, "record_id");
            if (!(rid in seqs)) {
              throw new FastToolError("RECORD_NOT_FOUND", `Sequence '${rid}' was not found in chapter '${chapterId}'.`, 404);
            }
            record = seqs[rid];
          }
        } else if (normKind === "prior_chapters") {
          record = readPriorChapter(cleanRecId);
        } else if (SINGLETON_KINDS.includes(normKind)) {
          if (cleanRecId) {
            const rid = validateScopedId(cleanRecId, "record_id");
            if (normKind === "chapter" && rid !== chapterId && rid !== "chapter") {
              throw new FastToolError("WORKSPACE_SCOPE_VIOLATION", `Cannot access chapter record '${rid}' from chapter '${chapterId}'.`, 403);
            }
          }
          record = readJsonScoped(join(chapterDir, `${normKind}.json`), [chapterDir]);
          if (!record) {
            throw new FastToolError("RECORD_NOT_FOUND", `Workspace record (${normKind}, ${cleanRecId || normKind}) does not exist.`, 404);
          }
        } else {
          if (!cleanRecId) {
            throw new FastToolError("MISSING_RECORD_ID", `record_id is required for collection kind '${normKind}'.`, 400);
          }
          const rid = validateScopedId(cleanRecId, "record_id");
          record = readJsonScoped(join(chapterDir, normKind, `${rid}.json`), [chapterDir]);
          if (!record) {
            throw new FastToolError("RECORD_NOT_FOUND", `Workspace record (${normKind}, ${rid}) does not exist.`, 404);
          }
        }
        const res = {
          ok: true,
          op: "get",
          kind: normKind,
          id: cleanRecId || (normKind === "chapter" ? chapterId : normKind),
          version: Number((record && record.version) || 0),
          record,
        };
        if (dedupNotice) res.deduplication_notice = dedupNotice;
        return emit(res, 0);
      }

      // op === "search"
      if (!cleanQuery) {
        throw new FastToolError("MISSING_SEARCH_QUERY", "films_context(op='search') requires a non-empty 'query'.", 400);
      }
      const queryLower = cleanQuery.toLowerCase();
      const tokens = queryLower.match(/[a-z0-9_]+/g) || [];
      const searchKinds = normKind ? [normKind] : VALID_CONTEXT_KINDS;
      const candidates = [];
      for (const k of searchKinds) {
        if (SINGLETON_KINDS.includes(k)) {
          const doc = readJsonScoped(join(chapterDir, `${k}.json`), [chapterDir]);
          if (doc) candidates.push([k, k === "chapter" ? chapterId : k, Number(doc.version || 0), doc]);
        } else if (COLLECTION_KINDS.includes(k)) {
          for (const [rid, doc] of iterCollectionDocs(k)) {
            candidates.push([k, rid, Number(doc.version || 0), doc]);
          }
        } else if (k === "sequences") {
          const seqs = computeSequences();
          for (const seqId of Object.keys(seqs).sort()) {
            candidates.push([k, seqId, 0, seqs[seqId]]);
          }
        } else if (k === "prior_chapters") {
          const cont = loadContinuity();
          if (Number(cont.version || 0) > 0 || Object.keys(cont.entities || {}).length || (cont.completed_chapters || []).length) {
            candidates.push([k, "continuity", Number(cont.version || 0), cont]);
          }
          for (const p of listPriorChapters()) {
            try {
              candidates.push([k, p.chapter_id, Number(p.version || 0), readPriorChapter(p.chapter_id)]);
            } catch {}
          }
        }
      }
      const hits = [];
      for (const [k, rid, ver, doc] of candidates) {
        const { score, matchedFields, bestExcerpt } = scoreRecord(doc, queryLower, tokens);
        if (score > 0) {
          hits.push({
            kind: k,
            id: rid,
            version: ver,
            score: Math.round(score * 1000) / 1000,
            matched_fields: matchedFields,
            excerpt: bestExcerpt,
          });
        }
      }
      hits.sort((a, b) => b.score - a.score || a.kind.localeCompare(b.kind) || a.id.localeCompare(b.id));
      const res = {
        ok: true,
        op: "search",
        query: cleanQuery,
        kind: normKind,
        total_matches: hits.length,
        results: hits.slice(0, cleanLimit),
      };
      if (dedupNotice) res.deduplication_notice = dedupNotice;
      return emit(res, 0);
    }

    if (toolName === "message") {
      const subOp = String(positionals[0] || "send").trim().toLowerCase();
      if (subOp === "list") {
        const toR = firstVal(values, ["--to", "--to-role"], null);
        const fromR = firstVal(values, ["--from", "--from-role"], null);
        const st = firstVal(values, ["--status"], null);
        const normTo = toR && String(toR).trim() ? normalizeRole(toR) : null;
        const normFrom = fromR && String(fromR).trim() ? normalizeRole(fromR) : null;
        const normSt = st && String(st).trim() ? String(st).trim().toLowerCase() : null;
        if (normSt && !VALID_MESSAGE_STATUSES.includes(normSt)) {
          throw new FastToolError("INVALID_MESSAGE_STATUS", `Unsupported message status '${st}'.`, 400);
        }
        const doc = readJsonScoped(join(chapterDir, "messages.json"), [chapterDir]) || { version: 0, messages: [] };
        const matched = (Array.isArray(doc.messages) ? doc.messages : []).filter((m) => {
          if (!m || typeof m !== "object") return false;
          if (normTo && m.to_role !== normTo) return false;
          if (normFrom && m.from_role !== normFrom) return false;
          if (normSt && m.status !== normSt) return false;
          return true;
        });
        return emit(
          {
            ok: true,
            messages_version: Number(doc.version || 0),
            count: matched.length,
            messages: matched,
          },
          0
        );
      }
      if (subOp !== "send") {
        throw new FastToolError("INVALID_MESSAGE_OP", `Unsupported films message action '${subOp}'. Expected 'send' or 'list'.`, 400);
      }

      const normFrom = normalizeRole(firstVal(values, ["--from", "--from-role"], env.PLATODOOM_DIRECTOR_ROLE || ""));
      const normTo = normalizeRole(firstVal(values, ["--to", "--to-role"], ""));
      const rawBody = String(firstVal(values, ["--body", "--message"], "") || "").trim();
      if (!rawBody) {
        throw new FastToolError("EMPTY_MESSAGE_BODY", "films_message requires a non-empty 'body'.", 400);
      }
      const needsReplyVal = String(firstVal(values, ["--needs-reply"], "") || "").toLowerCase();
      const needsReply = flags.has("--needs-reply") || ["1", "true", "yes"].includes(needsReplyVal);
      const rawReplyTo = firstVal(values, ["--reply-to", "--reply-to-message-id"], null);
      const cleanReplyTo = rawReplyTo && String(rawReplyTo).trim() ? validateScopedId(String(rawReplyTo).trim(), "record_id") : null;
      const rawServicing = firstVal(values, ["--servicing-message-id"], env.PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID || null);
      const cleanServicing = rawServicing && String(rawServicing).trim() ? validateScopedId(String(rawServicing).trim(), "record_id") : null;
      const rawExpVer = firstVal(values, ["--expected-version"], null);
      const expectedVersion = rawExpVer !== null && String(rawExpVer).trim() ? Number.parseInt(String(rawExpVer), 10) : null;

      if (needsReply && (cleanServicing !== null || cleanReplyTo !== null)) {
        throw new FastToolError(
          "MESSAGE_RECURSION_BLOCKED",
          "Single-Hop Reply Invariant violated: a worker servicing an incoming needs_reply=true message (or replying to a message) cannot emit another needs_reply=true request.",
          409,
          { from_role: normFrom, to_role: normTo, servicing_message_id: cleanServicing, reply_to_message_id: cleanReplyTo }
        );
      }

      const artRefs = [];
      for (const rawRef of [...(values["--artifact-ref"] || []), ...(values["--artifact-refs"] || [])]) {
        for (const piece of String(rawRef).split(",")) {
          if (piece.trim()) artRefs.push(String(scrubSecrets(piece.trim())));
        }
      }
      const scrubbedBody = String(scrubSecrets(rawBody));

      ensureWorkspaceLayout();
      const targetPath = join(chapterDir, "messages.json");
      let newMsg = null;
      let newVersion = 1;
      withDirLock(writeLockDir, () => {
        const existing = readJsonScoped(targetPath, [chapterDir]);
        const currentVersion = existing ? Number(existing.version || 0) : 0;
        if (expectedVersion !== null && currentVersion !== expectedVersion) {
          throw new FastToolError(
            "WORKSPACE_VERSION_CONFLICT",
            `Optimistic concurrency conflict writing messages.json: expected_version=${expectedVersion}, current_version=${currentVersion}.`,
            409,
            { artifact: "messages.json", expected_version: expectedVersion, current_version: currentVersion }
          );
        }
        const messages = existing && Array.isArray(existing.messages) ? existing.messages.map((m) => ({ ...m })) : [];
        const now = utcNowIso();
        const seqStr = String(messages.length + 1).padStart(4, "0");
        const msgId = `msg_${seqStr}_${randomBytes(4).toString("hex")}`;

        if (cleanReplyTo !== null) {
          const parent = messages.find((m) => m && String(m.message_id || "") === cleanReplyTo);
          if (!parent) {
            throw new FastToolError("RECORD_NOT_FOUND", `Cannot reply to unknown message_id '${cleanReplyTo}'.`, 404, {
              reply_to_message_id: cleanReplyTo,
            });
          }
          parent.status = "replied";
          parent.replied_at = now;
          parent.replied_by_message_id = msgId;
        }

        newMsg = {
          message_id: msgId,
          from_role: normFrom,
          to_role: normTo,
          needs_reply: Boolean(needsReply),
          reply_to_message_id: cleanReplyTo,
          artifact_refs: artRefs,
          body: scrubbedBody,
          created_at: now,
          status: needsReply ? "open" : "acknowledged",
        };
        messages.push(newMsg);
        newVersion = currentVersion + 1;
        atomicWriteJson0600(targetPath, {
          schema_version: SCHEMA_VERSION,
          version: newVersion,
          messages,
          updated_at: now,
        });
      });

      return emit({ ok: true, message: newMsg, messages_version: newVersion }, 0);
    }

    throw new FastToolError("INVALID_CLI_USAGE", `Unsupported director tool '${toolName}'. Expected 'context' or 'message'.`, 400);
  } catch (err) {
    if (err instanceof FastToolError) {
      return emit(err.toDict(), 1);
    }
    return emit(
      {
        ok: false,
        error_code: "DIRECTOR_TOOL_INTERNAL_ERROR",
        message: String(scrubSecrets(err && err.message ? err.message : String(err))),
        status_code: 500,
        details: {},
      },
      1
    );
  }
}
