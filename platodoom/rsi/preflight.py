"""Zero-LLM, zero-GPU-boot preflight checks for `platodoom rsi`."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, TypedDict

from curation.api_client import normalize_colab_endpoint_url, probe_colab_qwen_endpoint
from platodoom.catalog import (
    QWEN4_MODEL_ALIASES,
    is_qwen4_model,
    normalize_hardware_tier,
    resolve_model_precision_variant,
    resolve_model_profile,
    select_optimal_gpu_tier,
    validate_model_gpu_compatibility,
)
from platodoom.onboarding import get_auth_status
from platodoom.rsi.config import (
    BUNDLED_PROMPTS_DIR,
    DEFAULT_MODEL_ALIAS,
    RSI_INTERNAL_PROMPT_MARKER,
    SCORERS,
    SELF_IMPROVEMENT_SPEC,
    RsiPaths,
    RsiRepos,
    resolve_prompt_asset_path,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.fs_utils import file_exists, parse_frontmatter
from platodoom.rsi.git_gh import check_gh_auth, exec_cmd, verify_repo_and_remote
from scripts.omp_qwen_adapter import (
    OMP_READ_ONLY_AUDIT_TOOLS,
    OMP_WORKTREE_CODING_TOOLS,
    parse_omp_help_builtin_tools,
    resolve_omp_runtime_env,
    validate_omp_session_tools,
)
from scripts.provision_colab_serving import discover_warm_colab_endpoints

VALID_FLEETS = frozenset({"colab", "colab-agy"})
VALID_QWEN4_GPU_TIERS = ("G4", "H100", "A100-80GB")
_GH_ACCOUNT_RE = re.compile(r"account\s+([A-Za-z0-9_-]+)", re.IGNORECASE)


class PreflightError(RuntimeError):
    """Raised when one or more RSI preflight invariants fail."""

    def __init__(self, failures: Sequence[str] | str) -> None:
        items = [failures] if isinstance(failures, str) else [str(f) for f in failures]
        plural = "" if len(items) == 1 else "s"
        joined = "\n- ".join(items)
        super().__init__(f"RSI preflight failed ({len(items)} issue{plural}):\n- {joined}")
        self.failures: List[str] = items


class PreflightReport(TypedDict):
    ok: bool
    fleet: str
    model: str
    gpu_tier: str
    precision: str
    omp_version: str
    bun_version: str
    agy_version: Optional[str]
    colab_auth: Dict[str, Any]
    gh_user: Optional[str]
    repos: Dict[str, Dict[str, Any]]


def validate_qwen4_hardware_compatibility(
    model_alias: str,
    gpu_tier: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Validates that `model_alias` is a supported Qwen4 model and `gpu_tier` (or its default)
    is hardware/precision-compatible via `platodoom.catalog`.
    Returns `(canonical_alias, resolved_gpu_tier, precision)`.
    """
    raw_model = str(model_alias or "").strip()
    if not raw_model:
        raise ValueError(
            f"Empty --model value. Valid Qwen4 models: {', '.join(QWEN4_MODEL_ALIASES)}"
        )

    base_alias = raw_model
    inline_prec: Optional[str] = None
    if "@" in raw_model and not Path(raw_model).expanduser().exists():
        base_alias, raw_prec = raw_model.split("@", 1)
        base_alias = base_alias.strip()
        inline_prec = raw_prec.strip() or None

    profile = resolve_model_profile(base_alias)
    if not (is_qwen4_model(raw_model) or is_qwen4_model(profile)):
        raise ValueError(
            f"Model '{raw_model}' is not a supported Qwen4 model for `platodoom rsi`. "
            f"Valid Qwen4 models: {', '.join(QWEN4_MODEL_ALIASES)}."
        )

    canonical_alias = str(profile.get("alias") or base_alias)
    requested_gpu = str(gpu_tier).strip() if (gpu_tier is not None and str(gpu_tier).strip()) else "auto"

    try:
        resolved_tier = select_optimal_gpu_tier(raw_model, requested_gpu=requested_gpu)
    except ValueError as exc:
        raise ValueError(
            f"Incompatible GPU tier '{requested_gpu}' for Qwen4 model '{raw_model}': {exc} "
            f"(valid Qwen4 GPU tiers: {', '.join(VALID_QWEN4_GPU_TIERS)})."
        ) from exc

    if resolved_tier not in VALID_QWEN4_GPU_TIERS:
        raise ValueError(
            f"Unsupported hardware tier '{resolved_tier}' for Qwen4 model '{raw_model}'. "
            f"Valid Qwen4 GPU tiers: {', '.join(VALID_QWEN4_GPU_TIERS)}."
        )

    ok, diag = validate_model_gpu_compatibility(raw_model, resolved_tier)
    if not ok:
        raise ValueError(
            f"Incompatible Qwen4 model/GPU combination ({raw_model} on {resolved_tier}): {diag} "
            f"(valid Qwen4 GPU tiers: {', '.join(VALID_QWEN4_GPU_TIERS)})."
        )

    var_info = resolve_model_precision_variant(
        canonical_alias,
        precision=inline_prec,
        gpu_tier=resolved_tier,
    )
    allowed_gpus = var_info.get("allowed_gpus")
    if isinstance(allowed_gpus, (list, tuple)) and allowed_gpus and resolved_tier not in allowed_gpus:
        raise ValueError(
            f"Precision '{var_info.get('precision')}' for '{canonical_alias}' is not supported on "
            f"'{resolved_tier}'. Allowed GPU tiers for this precision: {', '.join(str(g) for g in allowed_gpus)}."
        )

    precision = str(var_info.get("precision") or "FP8")
    return canonical_alias, resolved_tier, precision


def validate_model_hardware_compatibility(
    model_alias: str,
    gpu_tier: Optional[str] = None,
    *,
    config: Optional[Dict[str, Any]] = None,
    allow_custom_served: bool = False,
) -> Tuple[str, str, str]:
    """
    Generalized hardware & precision validator for `platodoom rsi` accepting ANY supported
    PlatoDoom catalog model across all 8 GPU/TPU tiers, plus custom HuggingFace repo IDs
    (`org/model`) or live-served models when attached to an active Colab session.
    Returns `(canonical_alias, resolved_gpu_tier, precision)`.
    """
    raw_model = str(model_alias or "").strip()
    if raw_model.lower().startswith("selected:"):
        raw_model = raw_model.split(":", 1)[1].strip()
    if raw_model.lower() in ("active", "selected"):
        norm_gpu = "auto"
        if gpu_tier is not None and str(gpu_tier).strip():
            try:
                norm_gpu = normalize_hardware_tier(str(gpu_tier).strip())
            except ValueError:
                norm_gpu = str(gpu_tier).strip()
        return DEFAULT_MODEL_ALIAS, norm_gpu, "live"
    if not raw_model:
        raise ValueError(
            "Empty --model value. Select an active Colab model or pass a valid catalog model alias."
        )

    base_alias = raw_model
    inline_prec: Optional[str] = None
    if "@" in raw_model and not Path(raw_model).expanduser().exists():
        base_alias, raw_prec = raw_model.split("@", 1)
        base_alias = base_alias.strip()
        inline_prec = raw_prec.strip() or None

    profile: Optional[Dict[str, Any]] = None
    try:
        profile = resolve_model_profile(base_alias, config=config)
    except ValueError:
        profile = None

    if profile is None:
        if "/" in base_alias or allow_custom_served:
            norm_gpu = "auto"
            if gpu_tier is not None and str(gpu_tier).strip():
                try:
                    norm_gpu = normalize_hardware_tier(str(gpu_tier).strip())
                except ValueError:
                    norm_gpu = str(gpu_tier).strip()
            return base_alias, norm_gpu, (inline_prec or "live")
        raise ValueError(
            f"Model '{raw_model}' is not recognized in the PlatoDoom catalog and is not a "
            "HuggingFace repo identifier (`org/model`)."
        )

    canonical_alias = str(profile.get("alias") or base_alias)
    requested_gpu = str(gpu_tier).strip() if (gpu_tier is not None and str(gpu_tier).strip()) else "auto"

    try:
        resolved_tier = select_optimal_gpu_tier(raw_model, requested_gpu=requested_gpu, config=config)
    except ValueError as exc:
        raise ValueError(
            f"Incompatible GPU tier '{requested_gpu}' for model '{raw_model}': {exc}"
        ) from exc

    ok, diag = validate_model_gpu_compatibility(raw_model, resolved_tier, config=config)
    if not ok:
        raise ValueError(
            f"Incompatible model/GPU combination ({raw_model} on {resolved_tier}): {diag}"
        )

    var_info = resolve_model_precision_variant(
        canonical_alias,
        precision=inline_prec,
        gpu_tier=resolved_tier,
        config=config,
    )
    allowed_gpus = var_info.get("allowed_gpus")
    if isinstance(allowed_gpus, (list, tuple)) and allowed_gpus and resolved_tier not in allowed_gpus:
        raise ValueError(
            f"Precision '{var_info.get('precision')}' for '{canonical_alias}' is not supported on "
            f"'{resolved_tier}'. Allowed GPU tiers: {', '.join(str(g) for g in allowed_gpus)}."
        )

    precision = str(var_info.get("precision") or profile.get("precision") or "FP8")
    return canonical_alias, resolved_tier, precision


def _validate_colab_auth_state(env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], List[str]]:
    """Checks `platodoom.onboarding.get_auth_status()` and verifies real SQLite Google/Colab cookies."""
    failures: List[str] = []
    status = dict(get_auth_status(env=env) or {})
    colab_auth = {
        "colab_logged_in": bool(status.get("colab_logged_in")),
        "colab_profile_path": str(status.get("colab_profile_path") or ""),
        "tunnel_provider": str(status.get("tunnel_provider") or "ngrok"),
        "hf_token_configured": bool(status.get("hf_token_configured")),
        "ngrok_token_configured": bool(status.get("ngrok_token_configured")),
    }

    if status.get("is_mock") is True:
        failures.append(
            "Colab auth reports a mock/unauthenticated profile. Run `platodoom auth` to sign in to Google Colab."
        )
        return colab_auth, failures

    if not colab_auth["colab_logged_in"]:
        failures.append(
            f"Google Colab browser session is not signed in ({colab_auth['colab_profile_path'] or 'no profile'}). "
            "Run `platodoom auth` to sign in to Google Colab."
        )
        return colab_auth, failures

    profile_raw = colab_auth["colab_profile_path"]
    if profile_raw:
        cookies_path = Path(profile_raw) / "Default" / "Cookies"
        if not cookies_path.is_file():
            failures.append(
                f"Colab auth cookies file not found at {cookies_path}. Run `platodoom auth` to sign in."
            )
            return colab_auth, failures
        try:
            st_size = cookies_path.stat().st_size
            with open(cookies_path, "rb") as fh:
                header = fh.read(16)
        except OSError as exc:
            failures.append(f"Unable to read Colab auth cookies at {cookies_path}: {exc}")
            return colab_auth, failures

        if st_size < 100 or header != b"SQLite format 3\x00":
            failures.append(
                f"Colab auth profile at {profile_raw} has an invalid/mock Cookies file (not a valid Chromium SQLite DB). "
                "Run `platodoom auth` to sign in with a real Google Colab account."
            )
            return colab_auth, failures

        conn: Optional[sqlite3.Connection] = None
        try:
            conn = sqlite3.connect(f"file:{cookies_path}?mode=ro", uri=True, timeout=2.0)
            row = conn.execute(
                "SELECT COUNT(*) FROM cookies WHERE host_key LIKE '%google%' OR host_key LIKE '%colab%'"
            ).fetchone()
            cookie_count = int(row[0]) if row else 0
            if cookie_count <= 0:
                failures.append(
                    f"Colab auth profile at {profile_raw} contains 0 Google/Colab session cookies "
                    "(unauthenticated/mock profile). Run `platodoom auth` to sign in."
                )
        except sqlite3.Error as exc:
            failures.append(
                f"Colab auth Cookies database at {cookies_path} is unreadable/invalid ({exc}). "
                "Run `platodoom auth` to refresh your Google Colab login."
            )
        finally:
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass

    return colab_auth, failures


def verify_prompt_assets(prompts_or_repo_dir: Path | str) -> List[str]:
    """
    Validates structural integrity of all 10 bundled scorer rubrics (`scorers/*.md`) and
    `self-improvement-agent.md` (with backward compatibility for legacy `myCastle/rsi/self-improvement-agent.md`).
    """
    base_dir = Path(prompts_or_repo_dir)
    asset_checks: List[Tuple[str, str, Optional[str], bool]] = [
        (spec.prompt_rel_path, spec.name, spec.mode, True) for spec in SCORERS
    ]
    asset_checks.append(
        (SELF_IMPROVEMENT_SPEC.prompt_rel_path, SELF_IMPROVEMENT_SPEC.name, None, False)
    )

    def _resolve_under_base(rel_path: str) -> Path:
        direct = base_dir / rel_path
        if file_exists(direct):
            return direct
        if rel_path.startswith("rsi/"):
            stripped = base_dir / rel_path[len("rsi/"):]
            if file_exists(stripped):
                return stripped
        return direct

    def _check_one(item: Tuple[str, str, Optional[str], bool]) -> List[str]:
        rel_path, expected_name, expected_mode, is_scorer = item
        errs: List[str] = []
        full_path = _resolve_under_base(rel_path)
        if not file_exists(full_path):
            errs.append(f"Missing prompt asset: {full_path}")
            return errs

        try:
            raw = full_path.read_text(encoding="utf-8")
        except OSError as exc:
            errs.append(f"Unreadable prompt asset {full_path}: {exc}")
            return errs

        fm = parse_frontmatter(raw)
        if not fm.get("valid"):
            errs.append(f"Invalid frontmatter in {rel_path}: {fm.get('error') or 'parse error'}")
            return errs

        fields = fm.get("fields") or {}
        if not fields.get("name") or not fields.get("description"):
            errs.append(f"Missing name/description in frontmatter of {rel_path}")
        elif str(fields.get("name")).strip() != expected_name:
            errs.append(
                f"Frontmatter name mismatch in {rel_path}: expected '{expected_name}', got '{fields.get('name')}'"
            )

        if is_scorer:
            fm_mode = str(fields.get("mode") or "").strip()
            if not fm_mode:
                errs.append(f"Missing mode in scorer frontmatter of {rel_path}")
            elif expected_mode and fm_mode != expected_mode:
                errs.append(
                    f"Frontmatter mode mismatch in {rel_path}: expected '{expected_mode}', got '{fm_mode}'"
                )

        body = str(fm.get("body") or "")
        if RSI_INTERNAL_PROMPT_MARKER not in body:
            errs.append(
                f"Prompt asset {rel_path} is missing mandatory '{RSI_INTERNAL_PROMPT_MARKER}' marker"
            )
        return errs

    failures: List[str] = []
    with ThreadPoolExecutor(max_workers=min(8, len(asset_checks))) as pool:
        for res_errs in pool.map(_check_one, asset_checks):
            failures.extend(res_errs)
    return failures


def run_preflight(
    *,
    fleet: str = "colab",
    model: str = DEFAULT_MODEL_ALIAS,
    gpu_tier: Optional[str] = None,
    full_remote_check: bool = True,
    require_colab: bool = True,
    require_agy: bool = False,
    warm_only: bool = False,
    standalone: Optional[bool] = None,
    paths: Optional[RsiPaths] = None,
    repos: Optional[RsiRepos] = None,
    env: Optional[Mapping[str, str]] = None,
    active_endpoint: Optional[Mapping[str, Any]] = None,
) -> PreflightReport:
    """
    Executes all independent preflight checks concurrently with zero LLM calls and zero GPU boots.
    Standalone `platodoom-cli` mode uses bundled `platodoom/rsi/prompts/` with zero `myCastle` dependency.
    Raises `PreflightError` aggregating every failure.
    """
    eff_paths = paths if paths is not None else resolve_rsi_paths(env=env)
    eff_repos = repos if repos is not None else resolve_rsi_repos(paths=eff_paths, env=env)
    eff_standalone = (repos is None) if standalone is None else bool(standalone)
    probe_env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
    default_user_home = (Path.home() / ".platodoom").resolve()
    if eff_paths.platodoom_user_home.resolve() != default_user_home:
        probe_env["PLATODOOM_USER_HOME"] = str(eff_paths.platodoom_user_home)
        probe_env.setdefault("PLATODOOM_HOME", str(eff_paths.platodoom_user_home))

    failures: List[str] = []
    if fleet not in VALID_FLEETS:
        failures.append(f"Invalid --fleet '{fleet}' (expected one of: {', '.join(sorted(VALID_FLEETS))})")

    canonical_model = str(model or DEFAULT_MODEL_ALIAS)
    resolved_gpu_tier = str(gpu_tier or "")
    resolved_precision = ""
    omp_version = "not-required"
    bun_version = "not-required"
    agy_version: Optional[str] = None
    colab_auth: Dict[str, Any] = {
        "colab_logged_in": False,
        "colab_profile_path": "",
        "tunnel_provider": "ngrok",
        "hf_token_configured": False,
        "ngrok_token_configured": False,
    }
    gh_user: Optional[str] = None
    agy_skills_info: Dict[str, Any] = {}
    mycastle_info: Dict[str, Any] = {}

    has_live_endpoint = bool(
        isinstance(active_endpoint, Mapping)
        and str(active_endpoint.get("endpoint_url") or "").strip()
    )

    def _check_hardware() -> Tuple[Optional[Tuple[str, str, str]], List[str]]:
        if not require_colab:
            return None, []
        try:
            return (
                validate_model_hardware_compatibility(
                    model,
                    gpu_tier,
                    allow_custom_served=(has_live_endpoint or warm_only),
                ),
                [],
            )
        except Exception as exc:
            return None, [str(exc)]

    def _check_colab() -> Tuple[Dict[str, Any], List[str]]:
        if not require_colab:
            return colab_auth, []
        if has_live_endpoint and isinstance(active_endpoint, Mapping):
            ep_url = normalize_colab_endpoint_url(str(active_endpoint.get("endpoint_url") or ""))
            bearer = str(active_endpoint.get("bearer_token") or active_endpoint.get("api_key") or "").strip()
            exp_m = None if str(model or "").strip().lower() in ("", "active", "selected") else model
            probe = probe_colab_qwen_endpoint(
                ep_url,
                api_key=None if bearer in ("", "EMPTY") else bearer,
                bearer_token=None if bearer in ("", "EMPTY") else bearer,
                expected_model=exp_m,
                timeout_sec=5.0,
                verify_inference=False,
            )
            attached_auth = {
                "colab_logged_in": bool(probe.get("ok")),
                "attached_active_session": True,
                "endpoint_url": ep_url,
                "colab_profile_path": "",
                "tunnel_provider": "active-session",
                "hf_token_configured": True,
                "ngrok_token_configured": True,
            }
            if not probe.get("ok"):
                err = str(probe.get("error") or "endpoint unreachable")
                return attached_auth, [
                    f"Active Colab session endpoint {ep_url} failed live health probe: {err}"
                ]
            return attached_auth, []
        if warm_only:
            warm_res = discover_warm_colab_endpoints(
                repo_dir=eff_paths.platodoom_user_home if eff_paths.platodoom_user_home.resolve() != default_user_home else Path.cwd(),
                target_model=model or DEFAULT_MODEL_ALIAS,
                required_gpu_tier=gpu_tier,
                allow_leased_switch=False,
                probe_timeout_sec=1.2,
                env=probe_env,
            )
            if warm_res.get("match_type") == "exact_model_loaded" and isinstance(warm_res.get("candidate"), dict):
                cand = warm_res["candidate"]
                return (
                    {
                        "colab_logged_in": True,
                        "attached_active_session": True,
                        "warm_borrowed": True,
                        "endpoint_url": str(cand.get("endpoint_url") or ""),
                        "colab_profile_path": "",
                        "tunnel_provider": "warm-borrow",
                        "hf_token_configured": True,
                        "ngrok_token_configured": True,
                    },
                    [],
                )
            mm_list = warm_res.get("leased_other_endpoints") or warm_res.get("mismatched_live_endpoints") or []
            if mm_list:
                first_mm = mm_list[0]
                return colab_auth, [
                    f"Colab model mismatch at {first_mm.get('endpoint_url')}: requested '{model}', "
                    f"but live warm session serves {first_mm.get('resident_models')} "
                    "(warm-only mode; refusing to hijack or switch)."
                ]
            return colab_auth, [
                f"Colab unavailable in warm-only mode: no compatible warm Colab GPU session is online for '{model}' (0 notebooks booted)."
            ]
        # Even outside warm-only, if a compatible warm GPU is already online in this environment, avoid demanding browser cookies
        try:
            warm_res = discover_warm_colab_endpoints(
                repo_dir=eff_paths.platodoom_user_home if eff_paths.platodoom_user_home.resolve() != default_user_home else Path.cwd(),
                target_model=model or DEFAULT_MODEL_ALIAS,
                required_gpu_tier=gpu_tier,
                allow_leased_switch=False,
                probe_timeout_sec=0.8,
                env=probe_env,
            )
            if warm_res.get("match_type") == "exact_model_loaded" and isinstance(warm_res.get("candidate"), dict):
                cand = warm_res["candidate"]
                return (
                    {
                        "colab_logged_in": True,
                        "attached_active_session": True,
                        "warm_borrowed": True,
                        "endpoint_url": str(cand.get("endpoint_url") or ""),
                        "colab_profile_path": "",
                        "tunnel_provider": "warm-borrow",
                        "hf_token_configured": True,
                        "ngrok_token_configured": True,
                    },
                    [],
                )
        except Exception:
            pass
        return _validate_colab_auth_state(env=env)

    def _check_omp_bun() -> Tuple[str, str, List[str]]:
        if not require_colab:
            return "not-required", "not-required", []
        errs: List[str] = []
        try:
            omp_bin, bun_bin, runtime_env = resolve_omp_runtime_env(base_env=env)
        except FileNotFoundError as exc:
            return "", "", [str(exc)]

        omp_res = exec_cmd([omp_bin, "--version"], env=runtime_env)
        if omp_res["code"] != 0:
            errs.append(f"omp binary check failed ('{omp_bin} --version'): {omp_res['stderr'].strip() or omp_res['code']}")
            omp_ver = ""
        else:
            omp_ver = ((omp_res["stdout"] or omp_res["stderr"]).strip().splitlines() or ["unknown"])[0]
            help_res = exec_cmd([omp_bin, "--help"], env=runtime_env)
            if help_res["code"] != 0:
                errs.append(
                    f"omp capability probe failed ('{omp_bin} --help'): {help_res['stderr'].strip() or help_res['code']}"
                )
            else:
                omp_caps = parse_omp_help_builtin_tools(help_res["stdout"] or help_res["stderr"])
                for stage_lbl, tool_profile in (
                    ("Step 2 score", OMP_READ_ONLY_AUDIT_TOOLS),
                    ("Step 3 improve", OMP_WORKTREE_CODING_TOOLS),
                ):
                    _, profile_errs = validate_omp_session_tools(
                        tool_profile,
                        headless=True,
                        no_judge=True,
                        no_lsp=True,
                        no_extensions=True,
                        capabilities=omp_caps,
                    )
                    for perr in profile_errs:
                        errs.append(f"omp {stage_lbl} tool profile invalid: {perr}")

        bun_res = exec_cmd([bun_bin, "--version"], env=runtime_env)
        if bun_res["code"] != 0:
            errs.append(f"bun binary check failed ('{bun_bin} --version'): {bun_res['stderr'].strip() or bun_res['code']}")
            bun_ver = ""
        else:
            bun_ver = ((bun_res["stdout"] or bun_res["stderr"]).strip().splitlines() or ["unknown"])[0]
        return omp_ver, bun_ver, errs

    def _check_agy() -> Tuple[Optional[str], List[str]]:
        if not require_agy:
            return None, []
        res = exec_cmd([str(eff_paths.agy_bin), "--version"], env=env)
        if res["code"] != 0:
            detail = res["stderr"].strip() or f"exit {res['code']}"
            return None, [f"Antigravity CLI ('{eff_paths.agy_bin} --version') failed: {detail}"]
        ver = ((res["stdout"] or res["stderr"]).strip().splitlines() or ["unknown"])[0]
        return ver, []

    def _check_mycastle() -> Tuple[Dict[str, Any], List[str]]:
        repo_path = eff_repos.my_castle.local_path
        if eff_standalone:
            if not file_exists(repo_path) or not file_exists(repo_path / ".git"):
                return {"path": str(repo_path), "sha": "standalone", "dirty": False, "remote_url": None}, []
            try:
                return verify_repo_and_remote(repo_path, check_remote=False), []
            except Exception:
                return {"path": str(repo_path), "sha": "standalone", "dirty": False, "remote_url": None}, []
        if not file_exists(repo_path):
            return {}, [
                f"myCastle repository not found at {repo_path}. Configure it via "
                f"`platodoom config set rsi.mycastle_repo <path>` or `export RSI_MYCASTLE_REPO=<path>`."
            ]
        try:
            info = verify_repo_and_remote(repo_path, check_remote=full_remote_check)
            return info, []
        except Exception as exc:
            return {}, [str(exc)]

    def _check_skills() -> Tuple[Dict[str, Any], List[str]]:
        if eff_standalone:
            sk_dir = eff_paths.platodoom_skills_dir
            if file_exists(sk_dir) and file_exists(sk_dir / ".git"):
                try:
                    return verify_repo_and_remote(sk_dir, check_remote=False), []
                except Exception:
                    pass
            return {"path": str(sk_dir), "sha": "local", "dirty": False, "remote_url": None}, []
        repo_path = eff_repos.agy_skills.local_path
        if not file_exists(repo_path):
            return {}, [
                f"agy-skills repository not found at {repo_path}. Configure it via "
                f"`platodoom config set rsi.skills_repo <path>` or `export RSI_SKILLS_REPO=<path>`."
            ]
        errs: List[str] = []
        info: Dict[str, Any] = {}
        try:
            info = verify_repo_and_remote(repo_path, check_remote=full_remote_check)
        except Exception as exc:
            errs.append(str(exc))
        gemini_md = Path(repo_path) / "GEMINI.md"
        if not file_exists(gemini_md):
            errs.append(f"Missing baseline rules file at {gemini_md}")
        return info, errs

    def _check_gh() -> Tuple[Optional[str], List[str]]:
        if not full_remote_check or eff_standalone:
            return None, []
        ok, detail = check_gh_auth(str(eff_paths.gh_bin))
        if not ok:
            return None, [f"GitHub CLI authentication check failed ('{eff_paths.gh_bin} auth status'): {detail}"]
        match = _GH_ACCOUNT_RE.search(detail)
        return (match.group(1) if match else "authenticated"), []

    def _check_prompts() -> List[str]:
        prompts_root = getattr(eff_paths, "prompts_dir", BUNDLED_PROMPTS_DIR)
        if file_exists(prompts_root):
            return verify_prompt_assets(prompts_root)
        if file_exists(eff_repos.my_castle.local_path):
            return verify_prompt_assets(eff_repos.my_castle.local_path)
        return [f"Bundled RSI prompt assets directory missing: {prompts_root}"]

    with ThreadPoolExecutor(max_workers=8) as pool:
        hw_fut = pool.submit(_check_hardware)
        colab_fut = pool.submit(_check_colab)
        omp_fut = pool.submit(_check_omp_bun)
        agy_fut = pool.submit(_check_agy)
        mc_fut = pool.submit(_check_mycastle)
        sk_fut = pool.submit(_check_skills)
        gh_fut = pool.submit(_check_gh)
        pr_fut = pool.submit(_check_prompts)

        hw_val, hw_errs = hw_fut.result()
        if hw_val is not None:
            canonical_model, resolved_gpu_tier, resolved_precision = hw_val
        failures.extend(hw_errs)

        colab_auth, colab_errs = colab_fut.result()
        failures.extend(colab_errs)

        omp_version, bun_version, omp_errs = omp_fut.result()
        failures.extend(omp_errs)

        agy_version, agy_errs = agy_fut.result()
        failures.extend(agy_errs)

        mycastle_info, mc_errs = mc_fut.result()
        failures.extend(mc_errs)

        agy_skills_info, sk_errs = sk_fut.result()
        failures.extend(sk_errs)

        gh_user, gh_errs = gh_fut.result()
        failures.extend(gh_errs)

        failures.extend(pr_fut.result())

    if failures:
        raise PreflightError(failures)

    return PreflightReport(
        ok=True,
        fleet=fleet,
        model=canonical_model,
        gpu_tier=resolved_gpu_tier,
        precision=resolved_precision,
        omp_version=omp_version,
        bun_version=bun_version,
        agy_version=agy_version,
        colab_auth=colab_auth,
        gh_user=gh_user,
        repos={
            "agySkills": agy_skills_info,
            "myCastle": mycastle_info,
        },
    )
