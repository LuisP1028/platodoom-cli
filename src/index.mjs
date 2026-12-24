import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { chmodSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const PLATODOOM_VERSION = "1.6.1";

export function resolveUserPlatoConfigPath(env = process.env) {
  const customHome = env.PLATODOOM_CONFIG_DIR || env.PLATODOOM_HOME;
  const baseDir = customHome && customHome.trim() ? resolve(customHome.trim()) : join(homedir(), ".platodoom");
  return join(baseDir, "config.json");
}

export function generatePlatoBearerToken() {
  return `sk-plato-${randomBytes(32).toString("hex")}`;
}

export function createInteractiveSessionSlug(sessionId) {
  const suffix = sessionId && sessionId.trim() ? sessionId.trim() : randomBytes(4).toString("hex");
  return suffix.startsWith("platodoom-chat-") ? suffix : `platodoom-chat-${suffix}`;
}

function normalizeEnginePreference(raw) {
  const clean = String(raw ?? "auto").trim().toLowerCase();
  if (!clean || clean === "auto") return "auto";
  if (clean === "vllm") return "vllm";
  if (clean === "llama.cpp" || clean === "llama_cpp" || clean === "llamacpp" || clean === "gguf") {
    return "llama.cpp";
  }
  return "auto";
}

function normalizeColabLaunchMode(raw, defaultMode = "ask") {
  if (raw === null || raw === undefined) return defaultMode;
  const clean = String(raw).trim().toLowerCase();
  if (!clean) return defaultMode;
  if (clean === "ask" || clean === "prompt" || clean === "interactive") return "ask";
  if (clean === "manual" || clean === "browser" || clean === "manual-colab" || clean === "manual_colab") {
    return "manual";
  }
  if (
    clean === "background" ||
    clean === "headless" ||
    clean === "selenium" ||
    clean === "auto" ||
    clean === "background-colab" ||
    clean === "background_colab"
  ) {
    return "background";
  }
  throw new Error(`Invalid colab launch mode '${raw}'. Valid values: ask, manual, background.`);
}

export function resolvePlatoConfig(cliOverrides = {}, cwd = process.cwd(), env = process.env) {
  const base = {
    version: 1,
    default_model: "qwen3.8-27b",
    default_gpu: "auto",
    default_engine: "auto",
    gguf_repo_id: null,
    gguf_file: null,
    max_model_len: null,
    default_stack: null,
    default_access: "confirm-writes",
    default_backend: "colab",
    colab: {
      launch_mode: "ask",
      max_concurrent_sessions: 3,
      subscription_tier: "pro_plus",
      keepalive_interval_sec: 20,
    },
    storage: {
      cache_backend: "hf_hub",
      gcs_bucket: null,
      gcs_project_id: null,
      gcs_models_prefix: "models/",
      gdrive_models_dir: "/content/drive/MyDrive/platodoom_models",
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
    models: { custom: {} },
    security: { extra_denylist_globs: [], redact_env_secrets: true },
    response_cache: { enabled: true, ttl_seconds: 604800, cache_nondeterministic: false },
  };

  const userCfgPath = resolveUserPlatoConfigPath(env);
  if (existsSync(userCfgPath)) {
    try {
      const parsed = JSON.parse(readFileSync(userCfgPath, "utf8"));
      if (parsed && typeof parsed === "object") {
        const mergedColab =
          parsed.colab && typeof parsed.colab === "object"
            ? { ...base.colab, ...parsed.colab }
            : base.colab;
        Object.assign(base, parsed);
        base.colab = mergedColab;
      }
    } catch {}
  }

  const projCfgPath = join(resolve(cwd), ".platodoom.json");
  if (existsSync(projCfgPath)) {
    try {
      const proj = JSON.parse(readFileSync(projCfgPath, "utf8"));
      if (proj && typeof proj === "object") {
        if (typeof proj.model === "string") base.default_model = proj.model;
        if (typeof proj.gpu === "string") base.default_gpu = proj.gpu;
        if (typeof proj.engine === "string") base.default_engine = normalizeEnginePreference(proj.engine);
        if (typeof proj.gguf_repo_id === "string") base.gguf_repo_id = proj.gguf_repo_id;
        if (typeof proj.gguf_file === "string") base.gguf_file = proj.gguf_file;
        if (Number.isInteger(proj.max_model_len) && proj.max_model_len > 0) base.max_model_len = proj.max_model_len;
        if (typeof proj.stack === "string" || proj.stack === null) base.default_stack = proj.stack;
        if (typeof proj.access === "string") base.default_access = proj.access;
        const projLaunchMode =
          proj.colab && typeof proj.colab === "object" && proj.colab.launch_mode !== undefined
            ? proj.colab.launch_mode
            : proj.colab_launch_mode !== undefined
              ? proj.colab_launch_mode
              : proj.launch_mode;
        if (typeof projLaunchMode === "string" && projLaunchMode.trim()) {
          base.colab = { ...(base.colab || {}), launch_mode: normalizeColabLaunchMode(projLaunchMode) };
        }
      }
    } catch {}
  }

  if (env.PLATODOOM_MODEL) base.default_model = env.PLATODOOM_MODEL;
  if (env.PLATODOOM_GPU) base.default_gpu = env.PLATODOOM_GPU;
  if (env.PLATODOOM_ENGINE) base.default_engine = normalizeEnginePreference(env.PLATODOOM_ENGINE);
  if (env.PLATODOOM_GGUF_REPO) base.gguf_repo_id = env.PLATODOOM_GGUF_REPO.trim();
  if (env.PLATODOOM_GGUF_FILE) base.gguf_file = env.PLATODOOM_GGUF_FILE.trim();
  if (env.PLATODOOM_MAX_MODEL_LEN) {
    const parsedLen = Number.parseInt(env.PLATODOOM_MAX_MODEL_LEN, 10);
    if (Number.isFinite(parsedLen) && parsedLen > 0) base.max_model_len = parsedLen;
  }
  if (env.PLATODOOM_GDRIVE_MODELS_DIR) {
    base.storage = { ...(base.storage || {}), gdrive_models_dir: env.PLATODOOM_GDRIVE_MODELS_DIR.trim() };
  }
  if (env.PLATODOOM_STACK) base.default_stack = env.PLATODOOM_STACK;
  if (env.PLATODOOM_ACCESS) base.default_access = env.PLATODOOM_ACCESS;
  const envLaunchMode = env.PLATODOOM_COLAB_LAUNCH_MODE || env.PLATODOOM_COLAB_LAUNCH;
  if (envLaunchMode && String(envLaunchMode).trim()) {
    base.colab = { ...(base.colab || {}), launch_mode: normalizeColabLaunchMode(envLaunchMode) };
  }

  if (typeof cliOverrides.model === "string") base.default_model = cliOverrides.model;
  if (typeof cliOverrides.default_model === "string") base.default_model = cliOverrides.default_model;
  if (typeof cliOverrides.gpu === "string") base.default_gpu = cliOverrides.gpu;
  if (typeof cliOverrides.default_gpu === "string") base.default_gpu = cliOverrides.default_gpu;
  if (typeof cliOverrides.engine === "string") base.default_engine = normalizeEnginePreference(cliOverrides.engine);
  if (typeof cliOverrides.default_engine === "string") base.default_engine = normalizeEnginePreference(cliOverrides.default_engine);
  if (typeof cliOverrides.gguf_repo_id === "string") base.gguf_repo_id = cliOverrides.gguf_repo_id;
  if (typeof cliOverrides.gguf_file === "string") base.gguf_file = cliOverrides.gguf_file;
  if (Number.isInteger(cliOverrides.max_model_len) && cliOverrides.max_model_len > 0) {
    base.max_model_len = cliOverrides.max_model_len;
  }
  const cliLaunchMode =
    cliOverrides.colab_launch_mode ?? cliOverrides.colab_launch ?? cliOverrides.launch_mode;
  if (typeof cliLaunchMode === "string" && cliLaunchMode.trim()) {
    base.colab = { ...(base.colab || {}), launch_mode: normalizeColabLaunchMode(cliLaunchMode) };
  }
  base.default_engine = normalizeEnginePreference(base.default_engine);
  base.colab = {
    ...(base.colab || {}),
    launch_mode: normalizeColabLaunchMode(base.colab?.launch_mode, "ask"),
  };
  base.colab_launch_mode = base.colab.launch_mode;
  return base;
}

export function loadModelCatalog(env = process.env) {
  const pkgRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const launcher = join(pkgRoot, "bin", "platodoom.mjs");
  const res = spawnSync(process.execPath, [launcher, "models", "--json"], {
    encoding: "utf8",
    env: {
      ...env,
      PYTHONPATH: env.PYTHONPATH ? `${pkgRoot}${delimiter}${env.PYTHONPATH}` : pkgRoot,
    },
  });
  if (res.status !== 0 || !res.stdout) {
    throw new Error(
      `Failed to load SSOT model catalog from platodoom CLI (exit=${res.status}): ${res.stderr || "empty output"}`,
    );
  }
  return JSON.parse(res.stdout);
}

export function savePlatoConfig(config, env = process.env) {
  const cfgPath = resolveUserPlatoConfigPath(env);
  mkdirSync(dirname(cfgPath), { recursive: true, mode: 0o700 });
  const merged = { ...resolvePlatoConfig({}, process.cwd(), env), ...config };
  writeFileSync(cfgPath, `${JSON.stringify(merged, null, 2)}
`, { encoding: "utf8", mode: 0o600 });
  try {
    chmodSync(cfgPath, 0o600);
  } catch {}
  return cfgPath;
}

export function runPlatoCli(argv = process.argv.slice(2), env = process.env) {
  const pkgRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const launcher = join(pkgRoot, "bin", "platodoom.mjs");
  return new Promise((resolvePromise) => {
    const child = spawn(process.execPath, [launcher, ...argv], {
      stdio: "inherit",
      env: {
        ...env,
        PYTHONPATH: env.PYTHONPATH ? `${pkgRoot}${delimiter}${env.PYTHONPATH}` : pkgRoot,
      },
    });
    child.on("error", () => resolvePromise(1));
    child.on("close", (code, sig) => resolvePromise(sig === "SIGINT" && code === null ? 130 : (code ?? 0)));
  });
}

export const launchPlatoCli = runPlatoCli;
export const loadPlatoConfig = resolvePlatoConfig;
