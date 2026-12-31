#!/usr/bin/env node
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { chmodSync, copyFileSync, existsSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const isWin = process.platform === "win32";
const rawScriptPath = fileURLToPath(import.meta.url);
const realScriptPath = existsSync(rawScriptPath) ? realpathSync(rawScriptPath) : rawScriptPath;
const pkgRoot = resolve(dirname(realScriptPath), "..");

const argv = process.argv.slice(2);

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
