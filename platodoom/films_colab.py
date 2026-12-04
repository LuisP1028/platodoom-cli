"""
Google Colab Notebook Staging & Automated Execution for PLATODOOM // FILMS (GCS-Backed).

Bridges the `platodoom films` localhost Studio UI with the tracked, single-purpose
MiniMax-H3 Direct Studio Colab notebooks WITHOUT mutating tracked `.ipynb` files and
with ZERO Google Drive API calls or interactive Drive mount OAuth popups:

  Ref2VA Episode Channels:
  - `realism_30step`   -> `notebooks/MiniMax_H3_Episode_Engine.ipynb`
  - `turbo_8step`      -> `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`

  Character Swap (Video-to-Video) Channels:
  - `swap_turbo_8step` -> `notebooks/MiniMax_H3_Character_Swap.ipynb`
  - `swap_hero_30step` -> `notebooks/MiniMax_H3_Character_Swap.ipynb`

Supports both operator launch modes:
  1. `open_tab`: publishes/verifies `episode.json` or `swap_job.json` in GCS, stamps
     `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`/`JOB_ID` `@param` fields
     in memory, writes a `0o600` local `.ipynb` + GCS backup copy, and returns
     `colab_url = "https://colab.research.google.com/#create=true"` + 1-click download URL.
  2. `autorun`: stages the notebook, launches an isolated Chromium/Brave Selenium
     session using `~/.mcp-colab/chrome_profiles/colab_auth_mock`, uploads the stamped
     local `.ipynb` directly into Google Colab, triggers `Run All`, auto-confirms only
     Colab trust warnings (`Run anyway`), and streams live cell progress back to Studio.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from platodoom.channels import (
    CHANNEL_KIND_CHARACTER_SWAP,
    CHANNEL_KIND_REF2VA,
    ChannelGCSStore,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_RENDER_PROFILE_ID,
    get_channel_kind,
    get_sticky_render_profile,
    resolve_aspect_ratio_dimensions,
    resolve_render_profile,
    validate_channel_id,
)
from platodoom.character_swap import (
    CHARACTER_SWAP_BACKING_NOTEBOOK,
    CHARACTER_SWAP_NOTEBOOK_NAME,
    resolve_character_swap_profile,
)
from platodoom.films import FilmsError, FilmsValidationError

COLAB_CREATE_UPLOAD_URL: str = "https://colab.research.google.com/#create=true"
DEFAULT_GCS_PROJECT_ID: str = "986841091516"

# ---------------------------------------------------------------------------
# JavaScript helpers for Colab cell hydration & trust dialog auto-click
# (Zero Google Drive mount dialogs — GCS headless I/O only)
# ---------------------------------------------------------------------------
COLAB_CELL_COUNT_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
const cells = nb && typeof nb.getCells === "function" ? nb.getCells() : [];
const codeCells = cells.filter(c => c.getType && c.getType() === "code");
return {
    hasNotebook: Boolean(nb),
    totalCells: cells.length,
    codeCells: codeCells.length,
    url: String(window.location.href || ""),
    title: String(document.title || "")
};
"""

COLAB_AUTO_CONFIRM_DIALOGS_JS = """
function findAndClickButton(rootNode, maxDepth = 10, depth = 0) {
    if (!rootNode || depth > maxDepth) return null;
    try {
        const candidates = rootNode.querySelectorAll
            ? Array.from(rootNode.querySelectorAll("button, mwc-button, md-text-button, md-filled-button, paper-button, [role='button']"))
            : [];
        for (const el of candidates) {
            const txt = String(el.innerText || el.textContent || el.getAttribute("aria-label") || "").trim().toLowerCase();
            if (txt === "run anyway" || txt === "ok") {
                if (txt === "ok") {
                    const host = el.closest && el.closest("colab-dialog, mwc-dialog, md-dialog, [role='dialog']");
                    const hostTxt = String((host && (host.innerText || host.textContent)) || "").toLowerCase();
                    if (!/not authored by google|warning|permit this notebook/i.test(hostTxt)) {
                        continue;
                    }
                }
                el.click();
                return txt;
            }
        }
        const allNodes = rootNode.querySelectorAll ? Array.from(rootNode.querySelectorAll("*")) : [];
        for (const node of allNodes) {
            if (node && node.shadowRoot) {
                const hit = findAndClickButton(node.shadowRoot, maxDepth, depth + 1);
                if (hit) return hit;
            }
        }
    } catch (e) {}
    return null;
}
return findAndClickButton(document, 10);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_platodoom_home(env: Optional[Mapping[str, str]] = None) -> Path:
    eff = env if env is not None else os.environ
    raw = str(eff.get("PLATODOOM_HOME") or "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.cwd() / ".platodoom").resolve()


def _resolve_notebook_template_path(
    backing_notebook: str,
    *,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    rel = str(backing_notebook or "").strip().lstrip("/")
    if not rel:
        raise FilmsError("NOTEBOOK_NOT_FOUND", "Render profile did not specify a backing notebook path.", status_code=500)

    eff = env if env is not None else os.environ
    candidates = []
    if repo_dir:
        candidates.append(Path(repo_dir).expanduser().resolve() / rel)
    rt_root = str(eff.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
    if rt_root:
        candidates.append(Path(rt_root).expanduser().resolve() / rel)
    pkg_parent = Path(__file__).resolve().parent.parent
    candidates.append(pkg_parent / rel)
    candidates.append(Path.cwd().resolve() / rel)

    seen = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        if cand.is_file():
            return cand

    raise FilmsError(
        "NOTEBOOK_NOT_FOUND",
        f"Tracked Colab notebook template '{rel}' was not found in runtime or workspace directories.",
        status_code=500,
        details={"backing_notebook": rel, "searched": [str(c) for c in candidates]},
    )


def _stamp_param_line(line: str, name: str, py_literal: str) -> Tuple[str, bool]:
    """
    Replaces `<NAME> = <old_val>  #@param ...` while preserving indentation,
    the trailing `#@param ...` annotation, and line ending.
    """
    pattern = re.compile(
        rf"^(\s*{re.escape(name)}\s*=\s*)(.+?)(\s*#@param\b.*?)(\r?\n?)$"
    )
    m = pattern.match(line)
    if not m:
        return line, False
    return f"{m.group(1)}{py_literal}{m.group(3)}{m.group(4)}", True


def _assert_notebook_has_no_hardcoded_secrets(nb_obj: Mapping[str, Any], notebook_name: str) -> None:
    """Fail-fast guard ensuring zero hardcoded HF / Google / GCP service-account secrets appear inside a staged notebook."""
    raw = json.dumps(nb_obj, ensure_ascii=False)
    cell_chunks: list[str] = []
    for cell in (nb_obj.get("cells") or []):
        if isinstance(cell, Mapping):
            src = cell.get("source")
            if isinstance(src, str):
                cell_chunks.append(src)
            elif isinstance(src, list):
                cell_chunks.append("".join(str(x) for x in src))
    searchable_texts = (raw, "\n".join(cell_chunks))
    patterns = (
        r"\bhf_[A-Za-z0-9]{20,}\b",
        r"\bAIzaSy[A-Za-z0-9_-]{20,}\b",
        r"\bya29\.[A-Za-z0-9._-]{25,}\b",
        r"-----BEGIN\s+(?:RSA\s+|EC\s+|OPENSSH\s+|ENCRYPTED\s+)?PRIVATE\s+KEY-----",
        r'\\?"private_key\\?"\s*:\s*\\?"-----BEGIN',
        r'\\?"client_secret\\?"\s*:\s*\\?"[^"\\]+',
    )
    for text in searchable_texts:
        for pat in patterns:
            if re.search(pat, text):
                raise FilmsError(
                    "NOTEBOOK_SECRET_LEAK",
                    f"Refusing to stage '{notebook_name}': detected hardcoded secret token or credential pattern.",
                    status_code=500,
                )


def build_configured_episode_notebook_dict(
    *,
    channel_id: str,
    episode_id: str,
    gcs_bucket: str = "",
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    render_profile: Any = None,
    reroll_clip: int = 0,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    studio_root_name: Optional[str] = None,
    refs_root_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], str, str]:
    """
    Loads the tracked notebook matching `render_profile` (`realism_30step` or `turbo_8step`)
    into memory and stamps the exact GCS/episode `@param` values without mutating disk files.

    Returns `(notebook_dict, resolved_profile, notebook_filename, template_path_str)`.
    """
    _ = (studio_root_name, refs_root_name)
    cid = validate_channel_id(channel_id)
    ep_id = str(episode_id or "").strip()
    if not ep_id:
        raise FilmsValidationError("MISSING_EPISODE_ID", "episode_id is required to configure a Colab notebook.")
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage a Colab episode notebook.",
            status_code=400,
        )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID
    ar_info = resolve_aspect_ratio_dimensions(aspect_ratio or DEFAULT_ASPECT_RATIO, strict=False)

    if isinstance(render_profile, Mapping):
        resolved_profile = resolve_render_profile(
            profile_id=render_profile.get("profile_id") or render_profile.get("render_profile_id"),
            workflow_mode=render_profile.get("workflow_mode"),
            use_realism_lora=render_profile.get("use_realism_lora"),
            realism_lora_strength=render_profile.get("realism_lora_strength"),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    elif isinstance(render_profile, str) and render_profile.strip():
        resolved_profile = resolve_render_profile(
            render_profile.strip(),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    else:
        resolved_profile = get_sticky_render_profile(cid, env=env)
        if str(resolved_profile.get("channel_kind") or CHANNEL_KIND_REF2VA) != CHANNEL_KIND_REF2VA:
            raise FilmsValidationError(
                "CHANNEL_KIND_MISMATCH",
                f"Channel '{cid}' is not a Ref2VA Episode channel and cannot build an episode notebook.",
                status_code=400,
            )

    backing_nb = str(resolved_profile.get("backing_notebook") or "").strip()
    nb_name = str(resolved_profile.get("notebook_name") or Path(backing_nb).name).strip()
    template_path = _resolve_notebook_template_path(backing_nb, repo_dir=repo_dir, env=env)

    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse tracked notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    try:
        reroll_int = max(0, int(reroll_clip or 0))
    except (TypeError, ValueError):
        reroll_int = 0

    steps_int = int(resolved_profile.get("steps") or (8 if resolved_profile["profile_id"] == "turbo_8step" else 30))
    realism_strength = float(resolved_profile.get("realism_lora_strength") or 0.75)

    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "CHANNEL_ID": json.dumps(cid),
        "EPISODE_ID": json.dumps(ep_id),
        "REROLL_CLIP": str(reroll_int),
        "PRODUCTION_STEPS": str(steps_int),
        "STEPS": str(steps_int),
        "REALISM_LORA_STRENGTH": f"{realism_strength:.2f}".rstrip("0").rstrip(".") if "." in f"{realism_strength:.2f}" else str(realism_strength),
        "DRAFT_RESOLUTION": json.dumps(ar_info["draft_resolution"]),
        "ASPECT_RATIO": json.dumps(ar_info["aspect_ratio"]),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)

        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {"GCS_BUCKET", "GCS_PROJECT_ID", "CHANNEL_ID", "EPISODE_ID"}
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked notebook '{nb_name}' is missing expected GCS @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    nb.setdefault("metadata", {}).setdefault("colab", {})["name"] = nb_name
    return nb, resolved_profile, nb_name, str(template_path)


def resolve_staged_local_notebook_path(
    channel_id: str,
    target_id: str,
    notebook_name: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Resolves the canonical `0o600` local staged `.ipynb` path under `<PLATODOOM_HOME>/colab_staged/`."""
    home = _resolve_platodoom_home(env=env)
    safe_cid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(channel_id or "channel"))
    safe_tid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(target_id or "episode"))
    safe_nb = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(notebook_name or "episode.ipynb").name)
    return (home / "colab_staged" / safe_cid / safe_tid / safe_nb).resolve()


def write_local_configured_episode_notebook(
    notebook_obj: Mapping[str, Any],
    *,
    channel_id: str,
    episode_id: str,
    notebook_name: str,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Writes a 0o600 local copy of the configured `.ipynb` for direct Colab upload / 1-click download."""
    out_path = resolve_staged_local_notebook_path(
        channel_id,
        episode_id,
        notebook_name,
        env=env,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(out_path.parent), 0o700)
    except OSError:
        pass

    payload = json.dumps(notebook_obj, indent=1, ensure_ascii=False)
    out_path.write_text(payload, encoding="utf-8")
    try:
        os.chmod(str(out_path), 0o600)
    except OSError:
        pass
    return out_path


def _align_manifest_for_target_profile(
    manifest: Mapping[str, Any],
    target_profile: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Aligns a draft episode manifest's `render_profile` and Realism trigger word (`r34l1sm`)
    with the explicitly selected target render profile before publishing to GCS.
    """
    aligned = copy.deepcopy(dict(manifest))
    aligned["render_profile"] = dict(target_profile)
    use_realism = bool(target_profile.get("use_realism_lora", True))
    clips = aligned.get("clips")
    if isinstance(clips, list):
        for clip in clips:
            if not isinstance(clip, dict):
                continue
            prompt = str(clip.get("prompt") or "")
            if not prompt:
                continue
            has_voices = bool(clip.get("voice_references"))
            ref_prefix = "[reference generation + audio reference]" if has_voices else "[reference generation]"
            if not use_realism:
                clip["prompt"] = re.sub(r"\br34l1sm\b[\.,:]*[ \t]*", "", prompt, flags=re.IGNORECASE).strip()
            else:
                if not re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
                    if re.search(r"(?im)^summary:\s*$", prompt):
                        def _inject_summary_trigger(match: re.Match[str]) -> str:
                            hdr = match.group(1)
                            existing_bracket = (match.group(2) or "").strip()
                            bracket = existing_bracket or ref_prefix
                            return f"{hdr}{bracket} r34l1sm "

                        clip["prompt"] = re.sub(
                            r"(?im)(^summary:\s*\n)(\[reference generation[^\]]*\][ \t]*)?",
                            _inject_summary_trigger,
                            prompt,
                            count=1,
                        )
                    else:
                        clip["prompt"] = f"{ref_prefix} r34l1sm {prompt}"
    return aligned


def stage_episode_colab_notebook(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    episode_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    reroll_clip: int = 0,
    publish_first: bool = True,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Publishes (if launching from a draft) or verifies an existing GCS episode,
    configures the matching tracked `.ipynb` in memory with `GCS_BUCKET`/`GCS_PROJECT_ID`,
    writes a `0o600` local `.ipynb` copy + GCS backup object (zero Drive API calls),
    and idempotently syncs `studio_assets/platodoom_logo.png`.
    """
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    if get_channel_kind(cid, env=eff_env) == CHANNEL_KIND_CHARACTER_SWAP:
        raise FilmsValidationError(
            "CHANNEL_KIND_MISMATCH",
            f"Channel '{cid}' is a Character Swap channel. Use stage_swap_colab_notebook / Character Swap launch.",
            status_code=400,
        )
    gcs = store._gcs()
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)

    published_now = False
    publish_result: Optional[Dict[str, Any]] = None

    explicit_profile: Optional[Dict[str, Any]] = None
    if isinstance(render_profile, Mapping):
        explicit_profile = resolve_render_profile(
            profile_id=render_profile.get("profile_id") or render_profile.get("render_profile_id"),
            workflow_mode=render_profile.get("workflow_mode"),
            use_realism_lora=render_profile.get("use_realism_lora"),
            realism_lora_strength=render_profile.get("realism_lora_strength"),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    elif isinstance(render_profile, str) and render_profile.strip():
        explicit_profile = resolve_render_profile(
            render_profile.strip(),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )

    ep_id = str(episode_id or "").strip()
    ep_folder_link = ""
    manifest_object_path = ""
    aspect_ratio = DEFAULT_ASPECT_RATIO
    effective_profile: Optional[Dict[str, Any]] = explicit_profile

    if isinstance(manifest, Mapping) and manifest:
        prepared_manifest = copy.deepcopy(dict(manifest))
        prepared_manifest["channel_id"] = cid
        if effective_profile is None and isinstance(prepared_manifest.get("render_profile"), Mapping):
            rp = prepared_manifest["render_profile"]
            effective_profile = resolve_render_profile(
                profile_id=rp.get("profile_id") or rp.get("render_profile_id"),
                workflow_mode=rp.get("workflow_mode"),
                use_realism_lora=rp.get("use_realism_lora"),
                realism_lora_strength=rp.get("realism_lora_strength"),
                strict=True,
            )
        if effective_profile is None:
            effective_profile = get_sticky_render_profile(cid, env=eff_env)
        prepared_manifest = _align_manifest_for_target_profile(prepared_manifest, effective_profile)
        vs = prepared_manifest.get("video_spec") if isinstance(prepared_manifest.get("video_spec"), Mapping) else {}
        aspect_ratio = str(vs.get("aspect_ratio") or prepared_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)

        if publish_first:
            publish_result = store.publish_episode_manifest(cid, prepared_manifest)
            published_now = True
            ep_id = str(publish_result["episode_id"])
            ep_folder_link = str(publish_result.get("episode_folder_link") or "")
            manifest_object_path = str(publish_result.get("object_path") or "")
            ep_obj = publish_result.get("episode") if isinstance(publish_result.get("episode"), Mapping) else {}
            aspect_ratio = str(ep_obj.get("aspect_ratio") or aspect_ratio)
        else:
            ep_id = str(ep_id or prepared_manifest.get("episode_id") or "").strip()

    if not manifest_object_path:
        if not ep_id:
            raise FilmsValidationError(
                "MISSING_EPISODE_ID",
                "Select an episode or compile a draft before launching Google Colab.",
                status_code=400,
            )
        manifest_object_path = f"channels/{cid}/episodes/{ep_id}/episode.json"
        loaded_ep, _ = gcs.get_json(manifest_object_path, default=None)
        if not isinstance(loaded_ep, Mapping):
            raise FilmsError(
                "EPISODE_NOT_FOUND",
                f"Episode '{ep_id}' was not found in GCS at gs://{gcs_bucket}/{manifest_object_path}. Publish it first.",
                status_code=404,
            )
        store.validate_episode_assets_on_gcs(loaded_ep)
        ep_folder_link = store.gcs_console_prefix_url(f"channels/{cid}/episodes/{ep_id}/") or ""
        vs = loaded_ep.get("video_spec") if isinstance(loaded_ep.get("video_spec"), Mapping) else {}
        aspect_ratio = str(vs.get("aspect_ratio") or loaded_ep.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)
        if effective_profile is None:
            rp = loaded_ep.get("render_profile") if isinstance(loaded_ep, Mapping) else None
            if isinstance(rp, Mapping):
                effective_profile = resolve_render_profile(
                    profile_id=rp.get("profile_id") or rp.get("render_profile_id"),
                    workflow_mode=rp.get("workflow_mode"),
                    use_realism_lora=rp.get("use_realism_lora"),
                    realism_lora_strength=rp.get("realism_lora_strength"),
                    strict=False,
                )

    if effective_profile is None:
        effective_profile = get_sticky_render_profile(cid, env=eff_env)

    nb_dict, resolved_profile, nb_name, template_path = build_configured_episode_notebook_dict(
        channel_id=cid,
        episode_id=ep_id,
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        aspect_ratio=aspect_ratio,
        render_profile=effective_profile,
        reroll_clip=reroll_clip,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_episode_notebook(
        nb_dict,
        channel_id=cid,
        episode_id=ep_id,
        notebook_name=nb_name,
        env=eff_env,
    )
    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    gcs_nb_path = f"channels/{cid}/episodes/{ep_id}/{nb_name}"
    uploaded_nb = gcs.put_bytes(
        gcs_nb_path,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    watermark_logo_synced = False
    watermark_logo_sync_error: Optional[str] = None
    try:
        wm_sync = store.sync_watermark_logo_to_gcs(repo_dir=repo_dir, env=eff_env)
        watermark_logo_synced = bool(wm_sync.get("synced"))
    except Exception as exc:
        watermark_logo_sync_error = str(exc)
        print(
            f"[platodoom] Warning: failed to sync watermark logo to GCS studio_assets/platodoom_logo.png: {exc}",
            file=sys.stderr,
        )

    download_url = (
        f"/api/channels/{urllib.parse.quote(cid, safe='')}"
        f"/notebooks/{urllib.parse.quote(ep_id, safe='')}"
        f"/{urllib.parse.quote(nb_name, safe='')}"
    )

    return {
        "ok": True,
        "storage_backend": "gcs",
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "aspect_ratio": aspect_ratio,
        "channel_id": cid,
        "episode_id": ep_id,
        "published": published_now,
        "publish_result": publish_result,
        "render_profile": resolved_profile,
        "notebook_name": nb_name,
        "backing_notebook": resolved_profile["backing_notebook"],
        "template_path": template_path,
        "gcs_notebook_object_path": gcs_nb_path,
        "gcs_notebook_uri": str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{gcs_nb_path}"),
        "colab_url": COLAB_CREATE_UPLOAD_URL,
        "download_url": download_url,
        "web_view_link": store.gcs_console_object_url(gcs_nb_path),
        "episode_folder_link": ep_folder_link,
        "manifest_object_path": manifest_object_path,
        "local_notebook_path": str(local_nb_path),
        "reroll_clip": int(reroll_clip or 0),
        "watermark_logo_synced": watermark_logo_synced,
        "watermark_logo_sync_error": watermark_logo_sync_error,
    }


def build_configured_swap_notebook_dict(
    *,
    channel_id: str,
    job_id: str,
    gcs_bucket: str = "",
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    studio_root_name: Optional[str] = None,
    refs_root_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], str, str]:
    """
    Loads the dedicated tracked `notebooks/MiniMax_H3_Character_Swap.ipynb` template into memory
    and stamps the exact GCS + Character Swap `@param` fields without mutating disk files.

    Returns `(notebook_dict, resolved_profile, notebook_filename, template_path_str)`.
    """
    _ = (studio_root_name, refs_root_name)
    cid = validate_channel_id(channel_id)
    jid = str(job_id or "").strip()
    if not jid:
        raise FilmsValidationError("MISSING_JOB_ID", "job_id is required to configure the Character Swap Colab notebook.")
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage the Character Swap Colab notebook.",
            status_code=400,
        )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID

    if isinstance(render_profile, Mapping):
        resolved_profile = resolve_character_swap_profile(render_profile, strict=True)
    elif isinstance(render_profile, str) and render_profile.strip():
        resolved_profile = resolve_character_swap_profile(render_profile.strip(), strict=True)
    else:
        sticky = get_sticky_render_profile(cid, env=env)
        resolved_profile = resolve_character_swap_profile(sticky, strict=True)

    prec = str(precision or "auto").strip().lower()
    if prec not in ("auto", "int8_convrot", "fp8_scaled", "bf16"):
        raise FilmsValidationError(
            "INVALID_PRECISION",
            f"Unsupported precision '{precision}'. Allowed: auto, int8_convrot, fp8_scaled, bf16.",
            status_code=400,
        )

    try:
        hero_steps_int = max(0, int(hero_steps_override or 0))
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "INVALID_HERO_STEPS",
            f"hero_steps_override must be an integer >= 0 (got {hero_steps_override!r}).",
            status_code=400,
        ) from exc

    template_path = _resolve_notebook_template_path(
        CHARACTER_SWAP_BACKING_NOTEBOOK,
        repo_dir=repo_dir,
        env=env,
    )
    nb_name = CHARACTER_SWAP_NOTEBOOK_NAME

    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse Character Swap notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Character Swap notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "CHANNEL_ID": json.dumps(cid),
        "JOB_ID": json.dumps(jid),
        "PRECISION": json.dumps(prec),
        "HERO_STEPS_OVERRIDE": str(hero_steps_int),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)

        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {"GCS_BUCKET", "GCS_PROJECT_ID", "CHANNEL_ID", "JOB_ID"}
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked notebook '{nb_name}' is missing expected GCS @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    nb.setdefault("metadata", {}).setdefault("colab", {})["name"] = nb_name
    return nb, resolved_profile, nb_name, str(template_path)


def stage_swap_colab_notebook(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    job_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    publish_first: bool = True,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Publishes or verifies a GCS Character Swap job (`channels/<cid>/jobs/<job_id>/swap_job.json`),
    stamps `MiniMax_H3_Character_Swap.ipynb` with `GCS_BUCKET`/`GCS_PROJECT_ID`/`JOB_ID`,
    writes a `0o600` local `.ipynb` + GCS channel copy (zero Drive API calls), and syncs the
    canonical `studio_assets/platodoom_logo.png`.
    """
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    if get_channel_kind(cid, env=eff_env) != CHANNEL_KIND_CHARACTER_SWAP:
        raise FilmsValidationError(
            "CHANNEL_KIND_MISMATCH",
            f"Channel '{cid}' is not a Character Swap channel.",
            status_code=400,
        )

    gcs = store._gcs()
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)

    published_now = False
    publish_result: Optional[Dict[str, Any]] = None

    explicit_profile: Optional[Dict[str, Any]] = None
    if isinstance(render_profile, Mapping):
        explicit_profile = resolve_character_swap_profile(render_profile, strict=True)
    elif isinstance(render_profile, str) and render_profile.strip():
        explicit_profile = resolve_character_swap_profile(render_profile.strip(), strict=True)

    jid = str(job_id or "").strip()
    job_folder_link = ""
    manifest_object_path = ""
    execution_mode = "full_swap"
    effective_profile: Optional[Dict[str, Any]] = explicit_profile

    if isinstance(manifest, Mapping) and manifest:
        prepared_manifest = copy.deepcopy(dict(manifest))
        prepared_manifest["channel_id"] = cid
        if jid and not str(prepared_manifest.get("job_id") or "").strip():
            prepared_manifest["job_id"] = jid
        if effective_profile is None and prepared_manifest.get("render_profile") is not None:
            effective_profile = resolve_character_swap_profile(prepared_manifest.get("render_profile"), strict=True)
        if effective_profile is None:
            effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)
        prepared_manifest["render_profile"] = dict(effective_profile)

        if publish_first:
            publish_result = store.publish_swap_job_manifest(cid, prepared_manifest)
            published_now = True
            jid = str(publish_result["job_id"])
            job_folder_link = str(publish_result.get("job_folder_link") or "")
            manifest_object_path = str(publish_result.get("object_path") or "")
            execution_mode = str((publish_result.get("job") or {}).get("execution_mode") or "full_swap")
        else:
            jid = str(jid or prepared_manifest.get("job_id") or "").strip()
            execution_mode = str(prepared_manifest.get("execution_mode") or "full_swap")

    if not manifest_object_path:
        if not jid:
            raise FilmsValidationError(
                "MISSING_JOB_ID",
                "Select a Character Swap job or bind <Video 1> and <Picture 1> before launching Google Colab.",
                status_code=400,
            )
        loaded_job, _job_prefix, job_folder_link = store.read_swap_job_manifest(cid, jid)
        store.validate_swap_job_assets_on_gcs(loaded_job)
        manifest_object_path = f"channels/{cid}/jobs/{jid}/swap_job.json"
        execution_mode = str(loaded_job.get("execution_mode") or "full_swap")
        if effective_profile is None:
            if loaded_job.get("render_profile") is not None:
                effective_profile = resolve_character_swap_profile(loaded_job.get("render_profile"), strict=True)
            else:
                effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)

    if effective_profile is None:
        effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)

    nb_dict, resolved_profile, nb_name, template_path = build_configured_swap_notebook_dict(
        channel_id=cid,
        job_id=jid,
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        render_profile=effective_profile,
        precision=precision,
        hero_steps_override=hero_steps_override,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_episode_notebook(
        nb_dict,
        channel_id=cid,
        episode_id=jid,
        notebook_name=nb_name,
        env=eff_env,
    )
    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    gcs_nb_path = f"channels/{cid}/{nb_name}"
    uploaded_nb = gcs.put_bytes(
        gcs_nb_path,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    watermark_logo_synced = False
    watermark_logo_sync_error: Optional[str] = None
    try:
        wm_sync = store.sync_watermark_logo_to_gcs(repo_dir=repo_dir, env=eff_env)
        watermark_logo_synced = bool(wm_sync.get("synced"))
    except Exception as exc:
        watermark_logo_sync_error = str(exc)
        print(
            f"[platodoom] Warning: failed to sync watermark logo to GCS studio_assets/platodoom_logo.png: {exc}",
            file=sys.stderr,
        )

    download_url = (
        f"/api/channels/{urllib.parse.quote(cid, safe='')}"
        f"/notebooks/{urllib.parse.quote(jid, safe='')}"
        f"/{urllib.parse.quote(nb_name, safe='')}"
    )

    return {
        "ok": True,
        "storage_backend": "gcs",
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "job_id": jid,
        "episode_id": jid,
        "execution_mode": execution_mode,
        "published": published_now,
        "publish_result": publish_result,
        "render_profile": resolved_profile,
        "notebook_name": nb_name,
        "backing_notebook": resolved_profile["backing_notebook"],
        "template_path": template_path,
        "gcs_notebook_object_path": gcs_nb_path,
        "gcs_notebook_uri": str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{gcs_nb_path}"),
        "colab_url": COLAB_CREATE_UPLOAD_URL,
        "download_url": download_url,
        "web_view_link": store.gcs_console_object_url(gcs_nb_path),
        "job_folder_link": job_folder_link,
        "episode_folder_link": job_folder_link,
        "manifest_object_path": manifest_object_path,
        "local_notebook_path": str(local_nb_path),
        "watermark_logo_synced": watermark_logo_synced,
        "watermark_logo_sync_error": watermark_logo_sync_error,
    }


# ---------------------------------------------------------------------------
# Per-Run Cancelable Selenium Auto-Run Manager
# ---------------------------------------------------------------------------
_AUTORUN_LOCK = threading.Lock()
_ACTIVE_CANCEL_EVENT: Optional[threading.Event] = None
_ACTIVE_WORKER_THREAD: Optional[threading.Thread] = None
_AUTORUN_STATE: Dict[str, Any] = {
    "run_id": "",
    "active": False,
    "state": "idle",
    "mode": "",
    "channel_id": "",
    "channel_kind": "",
    "episode_id": "",
    "job_id": "",
    "execution_mode": "",
    "profile_id": DEFAULT_RENDER_PROFILE_ID,
    "profile_label": "",
    "notebook_name": "",
    "colab_url": "",
    "download_url": "",
    "episode_folder_link": "",
    "job_folder_link": "",
    "cell_current": 0,
    "cell_total": 0,
    "kernel_state": "",
    "message": "Idle",
    "error": None,
    "output_tail": "",
    "started_at": "",
    "updated_at": "",
    "finished_at": "",
}


def get_episode_colab_autorun_status() -> Dict[str, Any]:
    with _AUTORUN_LOCK:
        return dict(_AUTORUN_STATE)


def _update_autorun_state(run_id: str, **updates: Any) -> bool:
    with _AUTORUN_LOCK:
        if run_id and _AUTORUN_STATE.get("run_id") != run_id:
            return False
        _AUTORUN_STATE.update(updates)
        _AUTORUN_STATE["updated_at"] = _utc_now_iso()
        return True


def stop_episode_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]:
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD
    with _AUTORUN_LOCK:
        ev = _ACTIVE_CANCEL_EVENT
        worker = _ACTIVE_WORKER_THREAD
        if ev is not None:
            ev.set()
        if _AUTORUN_STATE.get("active"):
            _AUTORUN_STATE["state"] = "stopping"
            _AUTORUN_STATE["message"] = "Stopping Colab auto-run and closing browser session..."
            _AUTORUN_STATE["updated_at"] = _utc_now_iso()
    if wait_sec > 0 and worker is not None and worker.is_alive():
        worker.join(timeout=float(wait_sec))
    return get_episode_colab_autorun_status()


def _import_provision_colab_helpers() -> Any:
    try:
        from scripts import provision_colab_serving as pcs
        return pcs
    except Exception:
        runtime_root = str(os.environ.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
        pkg_root = str(Path(__file__).resolve().parent.parent)
        for cand in (runtime_root, pkg_root):
            if cand and cand not in sys.path:
                sys.path.insert(0, cand)
        from scripts import provision_colab_serving as pcs
        return pcs


def _preflight_autorun_environment() -> Tuple[Any, str]:
    """
    Verifies Selenium, local Chromium/Brave binary, and Colab browser login profile
    synchronously BEFORE spawning the background Auto-Run worker so setup issues
    fail fast with clear HTTP 503 messages.
    """
    try:
        import selenium  # noqa: F401
    except ImportError as exc:
        raise FilmsError(
            "SELENIUM_UNAVAILABLE",
            (
                "Python 'selenium' package is not installed in this runtime. "
                "Install selenium (`pip install selenium`) or click 'Open in Colab ↗' to run in your regular browser."
            ),
            status_code=503,
        ) from exc

    pcs = _import_provision_colab_helpers()
    detected_browser = pcs._detect_chromium_browser_binary()
    if not detected_browser:
        raise FilmsError(
            "BROWSER_UNAVAILABLE",
            (
                "No Chromium/Brave/Chrome browser binary was found for Colab Auto-Run. "
                "Click 'Open in Colab ↗' to launch in your regular browser."
            ),
            status_code=503,
        )

    if not pcs._has_colab_auth_mock_profile():
        raise FilmsError(
            "COLAB_BROWSER_AUTH_REQUIRED",
            (
                "No saved Google Colab browser login profile was found (~/.mcp-colab/chrome_profiles/colab_auth_mock). "
                "Run `platodoom auth` to sign into Google Colab for Auto-Run, or click 'Open in Colab ↗' to run in your regular browser."
            ),
            status_code=503,
        )

    return pcs, str(detected_browser)


def _run_selenium_colab_episode_worker(
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    max_runtime_sec: float = 5400.0,
) -> None:
    """
    Background worker that opens the staged notebook in Brave/Chrome via Selenium,
    waits for Colab cells to hydrate (falling back to local `.ipynb` upload if
    Drive URL access is mismatched), triggers `Run All`, auto-confirms Drive mount
    prompts, and streams cell execution progress until completion or cancellation.
    """
    driver = None
    final_state = "failed"
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService

        pcs = _import_provision_colab_helpers()
        cid = str(staged.get("channel_id") or "knightcore")
        colab_url = str(staged.get("colab_url") or "")
        local_nb = Path(str(staged.get("local_notebook_path") or ""))
        nb_name = str(staged.get("notebook_name") or "episode.ipynb")

        _update_autorun_state(
            run_id,
            state="launching",
            message=f"Starting Brave/Chrome session for {nb_name}...",
        )

        project_root = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        profile_dir = pcs._sync_headless_browser_profile(project_root, session_slug=f"films_{cid}")

        options = webdriver.ChromeOptions()
        detected_browser = pcs._detect_chromium_browser_binary()
        if detected_browser:
            options.binary_location = detected_browser
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,960")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        cd_bin = pcs._resolve_chromedriver_executable()
        if cd_bin:
            driver = webdriver.Chrome(service=ChromeService(executable_path=cd_bin), options=options)
        else:
            driver = webdriver.Chrome(options=options)

        if cancel_event.is_set():
            final_state = "stopped"
            return

        _update_autorun_state(
            run_id,
            state="opening",
            message=f"Uploading stamped {nb_name} directly into Google Colab (zero Drive OAuth)...",
        )
        if not local_nb.is_file():
            raise RuntimeError(f"Locally staged notebook '{local_nb}' is missing.")

        code_cell_count = 0
        uploaded_ok = bool(pcs._upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=30.0))
        if uploaded_ok:
            hydrate_deadline = time.time() + 25.0
            while time.time() < hydrate_deadline:
                if cancel_event.is_set():
                    final_state = "stopped"
                    return
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url:
                    raise RuntimeError(
                        "Google Colab redirected to sign-in (accounts.google.com). "
                        "Run `platodoom auth` to refresh your Colab browser session, or use 'Open in Colab ↗'."
                    )
                try:
                    info = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                    code_cell_count = int(info.get("codeCells") or 0)
                    if code_cell_count >= 3:
                        cur_u = str(info.get("url") or cur_url)
                        if cur_u:
                            _update_autorun_state(run_id, colab_url=cur_u)
                        break
                except Exception:
                    pass
                cancel_event.wait(1.0)

        if code_cell_count < 3:
            raise RuntimeError(
                f"Colab did not finish loading '{nb_name}' code cells (detected {code_cell_count} code cells). "
                "Verify your Colab login (`platodoom auth`) or click 'Open in Colab ↗' to upload manually."
            )

        _update_autorun_state(
            run_id,
            state="triggering",
            cell_total=code_cell_count,
            message=f"Loaded {code_cell_count} code cells in {nb_name}. Triggering Run All...",
        )

        # Trigger Run All with verified boolean return (up to 3 attempts)
        triggered = False
        for attempt in range(1, 4):
            if cancel_event.is_set():
                final_state = "stopped"
                return
            try:
                res = driver.execute_script(pcs.COLAB_RUN_ALL_JS)
                if bool(res):
                    triggered = True
                    break
            except Exception:
                pass
            cancel_event.wait(2.0)

        if not triggered:
            raise RuntimeError(
                f"Opened '{nb_name}' in Colab, but Run All could not be triggered automatically. "
                "Click 'Open in Colab ↗' or trigger Runtime -> Run all in Colab."
            )

        run_started_mono = time.time()
        last_keepalive_mono = run_started_mono
        _update_autorun_state(
            run_id,
            state="running",
            cell_current=1,
            cell_total=code_cell_count,
            message=f"Run All triggered on {nb_name} (Cell 1/{code_cell_count})...",
        )

        # Monitor live execution until completion, failure, cancellation, or max runtime
        while time.time() - run_started_mono < float(max_runtime_sec):
            if cancel_event.wait(2.5):
                final_state = "stopped"
                return

            # Auto-click Colab "Run anyway" trust dialogs in Shadow DOM (zero Drive mount dialogs)
            try:
                clicked = driver.execute_script(COLAB_AUTO_CONFIRM_DIALOGS_JS)
                if clicked:
                    _update_autorun_state(
                        run_id,
                        message=f"Auto-confirmed Colab dialog ('{clicked}')...",
                    )
            except Exception:
                pass

            try:
                dom = driver.execute_script(pcs.COLAB_DOM_INSPECT_JS) or {}
            except Exception as exc:
                raise RuntimeError(f"Lost connection to Colab browser window: {exc}") from exc

            kernel_state = str(dom.get("kernelState") or "")
            active_idx = int(dom.get("activeIdx") if dom.get("activeIdx") is not None else -1)
            completed_count = int(dom.get("completedCount") or 0)
            cell_errors = [str(e) for e in (dom.get("cellErrors") or []) if str(e).strip()]
            dialog_errors = [str(e) for e in (dom.get("dialogErrors") or []) if str(e).strip()]
            outage_banners = [str(e) for e in (dom.get("outageBanners") or []) if str(e).strip()]
            session_limit_dialogs = [str(e) for e in (dom.get("sessionLimitDialogs") or []) if str(e).strip()]
            combined_out = str(dom.get("combinedOutput") or "")
            output_tail = combined_out[-1600:] if combined_out else ""

            try:
                cinfo = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                detected_total = int(cinfo.get("codeCells") or 0)
                if detected_total >= 3:
                    code_cell_count = detected_total
            except Exception:
                pass

            if cell_errors:
                raise RuntimeError(f"Colab notebook error: {cell_errors[0]}")
            if session_limit_dialogs:
                raise RuntimeError(f"Colab session limit reached: {session_limit_dialogs[0][:240]}")
            if outage_banners:
                raise RuntimeError(f"Colab runtime provisioning error: {outage_banners[0][:240]}")
            if dialog_errors:
                raise RuntimeError(f"Colab runtime error: {dialog_errors[0][:240]}")

            elapsed = time.time() - run_started_mono
            if (
                elapsed >= 15.0
                and code_cell_count >= 3
                and completed_count >= code_cell_count
                and active_idx == -1
            ):
                final_state = "completed"
                if str(staged.get("channel_kind") or "") == CHANNEL_KIND_CHARACTER_SWAP:
                    exec_mode = str(staged.get("execution_mode") or "full_swap")
                    done_msg = (
                        f"Colab SAM Mask Preview completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Mask preview saved to GCS."
                        if exec_mode == "mask_preview_only"
                        else f"Colab Character Swap completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Swapped video, web proxy, poster & feed catalog saved to GCS."
                    )
                else:
                    done_msg = (
                        f"Colab render completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Videos saved to GCS & published to feed catalog."
                    )
                _update_autorun_state(
                    run_id,
                    active=False,
                    state="completed",
                    cell_current=code_cell_count,
                    cell_total=code_cell_count,
                    kernel_state=kernel_state,
                    output_tail=output_tail,
                    error=None,
                    message=done_msg,
                    finished_at=_utc_now_iso(),
                )
                return

            display_cell = (active_idx + 1) if active_idx >= 0 else max(1, min(completed_count + 1, code_cell_count))
            k_suffix = f" | kernel: {kernel_state}" if kernel_state else ""
            status_msg = (
                f"Running Cell {display_cell}/{code_cell_count} "
                f"({completed_count} done{k_suffix})..."
            )

            _update_autorun_state(
                run_id,
                state="running",
                cell_current=display_cell,
                cell_total=code_cell_count,
                kernel_state=kernel_state,
                output_tail=output_tail,
                message=status_msg,
            )

            if time.time() - last_keepalive_mono >= 20.0:
                try:
                    driver.execute_script(pcs.COLAB_KEEPALIVE_PING_JS)
                except Exception:
                    pass
                last_keepalive_mono = time.time()

        raise RuntimeError(
            f"Colab Auto-Run exceeded the {int(max_runtime_sec // 60)}-minute monitor timeout. "
            "Check GCS or open the Colab URL directly to inspect progress."
        )

    except Exception as exc:
        final_state = "failed"
        _update_autorun_state(
            run_id,
            active=False,
            state="failed",
            error=str(exc),
            message=f"Auto-Run failed: {exc}",
            finished_at=_utc_now_iso(),
        )
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        if final_state == "stopped":
            _update_autorun_state(
                run_id,
                active=False,
                state="stopped",
                error=None,
                message="Colab Auto-Run stopped by operator.",
                finished_at=_utc_now_iso(),
            )


def launch_episode_on_colab(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    mode: str = "open_tab",
    episode_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    reroll_clip: int = 0,
    publish_first: bool = True,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., None]] = None,
) -> Dict[str, Any]:
    """
    Stages the configured Colab notebook in GCS + local `0o600` cache (zero Drive API calls) and either:
      - `mode="open_tab"`: returns `colab_url` + 1-click `.ipynb` `download_url` for immediate browser tab opening, or
      - `mode="autorun"`: pre-flights Selenium/Brave/auth, cancels any prior worker,
        and launches the per-run cancelable Colab Auto-Run background worker.
    """
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    # Pre-flight Auto-Run dependencies BEFORE staging if running real Selenium worker
    if eff_mode == "autorun" and worker_fn is None:
        _preflight_autorun_environment()

    staged = stage_episode_colab_notebook(
        store,
        channel_id,
        episode_id=episode_id,
        manifest=manifest,
        render_profile=render_profile,
        reroll_clip=reroll_clip,
        publish_first=publish_first,
        repo_dir=repo_dir,
        env=env,
    )

    rp = staged["render_profile"]
    rp_label = str(rp.get("display_label") or rp.get("short_label") or rp.get("profile_id") or "")
    now_iso = _utc_now_iso()

    if eff_mode == "open_tab":
        with _AUTORUN_LOCK:
            if not _AUTORUN_STATE.get("active"):
                _AUTORUN_STATE.update(
                    {
                        "run_id": f"tab_{secrets.token_hex(4)}",
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "channel_id": staged["channel_id"],
                        "channel_kind": CHANNEL_KIND_REF2VA,
                        "episode_id": staged["episode_id"],
                        "job_id": "",
                        "execution_mode": "",
                        "profile_id": rp["profile_id"],
                        "profile_label": rp_label,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged.get("download_url", ""),
                        "episode_folder_link": staged["episode_folder_link"],
                        "job_folder_link": "",
                        "cell_current": 0,
                        "cell_total": 0,
                        "kernel_state": "",
                        "message": (
                            f"Staged {staged['notebook_name']} ({rp_label}) for {staged['episode_id']}. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "output_tail": "",
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "staged": staged,
            "colab_url": staged["colab_url"],
            "download_url": staged.get("download_url", ""),
            "episode_id": staged["episode_id"],
            "notebook_name": staged["notebook_name"],
            "render_profile": rp,
            "autorun": get_episode_colab_autorun_status(),
        }

    # Cancel any existing active Auto-Run worker cleanly before spawning the new one
    stop_episode_colab_autorun(wait_sec=2.0)

    run_id = f"run_{secrets.token_hex(6)}"
    cancel_event = threading.Event()
    target_fn = worker_fn if worker_fn is not None else _run_selenium_colab_episode_worker

    with _AUTORUN_LOCK:
        _ACTIVE_CANCEL_EVENT = cancel_event
        _AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "channel_id": staged["channel_id"],
                "channel_kind": CHANNEL_KIND_REF2VA,
                "episode_id": staged["episode_id"],
                "job_id": "",
                "execution_mode": "",
                "profile_id": rp["profile_id"],
                "profile_label": rp_label,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged.get("download_url", ""),
                "episode_folder_link": staged["episode_folder_link"],
                "job_folder_link": "",
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']} ({rp_label}) for {staged['episode_id']}. Launching Colab Auto-Run...",
                "error": None,
                "output_tail": "",
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )
        worker = threading.Thread(
            target=target_fn,
            args=(run_id, cancel_event, staged),
            kwargs={"headless": bool(headless), "repo_dir": repo_dir},
            name=f"films-colab-{run_id}",
            daemon=True,
        )
        _ACTIVE_WORKER_THREAD = worker
        worker.start()

    return {
        "ok": True,
        "mode": "autorun",
        "staged": staged,
        "colab_url": staged["colab_url"],
        "download_url": staged.get("download_url", ""),
        "episode_id": staged["episode_id"],
        "notebook_name": staged["notebook_name"],
        "render_profile": rp,
        "autorun": get_episode_colab_autorun_status(),
    }


def launch_swap_on_colab(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    mode: str = "open_tab",
    job_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    publish_first: bool = True,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., None]] = None,
) -> Dict[str, Any]:
    """
    Stages `MiniMax_H3_Character_Swap.ipynb` via GCS + local `0o600` cache (zero Drive API calls)
    and either:
      - `mode="open_tab"`: returns `colab_url` + 1-click `.ipynb` `download_url` for immediate browser tab opening, or
      - `mode="autorun"`: pre-flights Selenium/Brave/auth, cancels any prior worker,
        and launches the per-run cancelable Colab Auto-Run background worker (5400s ceiling).
    """
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    if eff_mode == "autorun" and worker_fn is None:
        _preflight_autorun_environment()

    staged = stage_swap_colab_notebook(
        store,
        channel_id,
        job_id=job_id,
        manifest=manifest,
        render_profile=render_profile,
        precision=precision,
        hero_steps_override=hero_steps_override,
        publish_first=publish_first,
        repo_dir=repo_dir,
        env=env,
    )

    rp = staged["render_profile"]
    rp_label = str(rp.get("display_label") or rp.get("short_label") or rp.get("profile_id") or "")
    exec_mode = str(staged.get("execution_mode") or "full_swap")
    exec_tag = "Mask Preview Only" if exec_mode == "mask_preview_only" else rp_label
    now_iso = _utc_now_iso()

    if eff_mode == "open_tab":
        with _AUTORUN_LOCK:
            if not _AUTORUN_STATE.get("active"):
                _AUTORUN_STATE.update(
                    {
                        "run_id": f"tab_{secrets.token_hex(4)}",
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "channel_id": staged["channel_id"],
                        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                        "episode_id": staged["job_id"],
                        "job_id": staged["job_id"],
                        "execution_mode": exec_mode,
                        "profile_id": rp["profile_id"],
                        "profile_label": rp_label,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged.get("download_url", ""),
                        "episode_folder_link": staged["job_folder_link"],
                        "job_folder_link": staged["job_folder_link"],
                        "cell_current": 0,
                        "cell_total": 0,
                        "kernel_state": "",
                        "message": (
                            f"Staged {staged['notebook_name']} ({exec_tag}) for {staged['job_id']}. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "output_tail": "",
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "staged": staged,
            "colab_url": staged["colab_url"],
            "download_url": staged.get("download_url", ""),
            "job_id": staged["job_id"],
            "episode_id": staged["job_id"],
            "execution_mode": exec_mode,
            "notebook_name": staged["notebook_name"],
            "render_profile": rp,
            "autorun": get_episode_colab_autorun_status(),
        }

    stop_episode_colab_autorun(wait_sec=2.0)

    run_id = f"run_{secrets.token_hex(6)}"
    cancel_event = threading.Event()
    target_fn = worker_fn if worker_fn is not None else _run_selenium_colab_episode_worker

    with _AUTORUN_LOCK:
        _ACTIVE_CANCEL_EVENT = cancel_event
        _AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "channel_id": staged["channel_id"],
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "episode_id": staged["job_id"],
                "job_id": staged["job_id"],
                "execution_mode": exec_mode,
                "profile_id": rp["profile_id"],
                "profile_label": rp_label,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged.get("download_url", ""),
                "episode_folder_link": staged["job_folder_link"],
                "job_folder_link": staged["job_folder_link"],
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']} ({exec_tag}) for {staged['job_id']}. Launching Colab Auto-Run...",
                "error": None,
                "output_tail": "",
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )
        worker = threading.Thread(
            target=target_fn,
            args=(run_id, cancel_event, staged),
            kwargs={"headless": bool(headless), "repo_dir": repo_dir, "max_runtime_sec": 5400.0},
            name=f"films-colab-swap-{run_id}",
            daemon=True,
        )
        _ACTIVE_WORKER_THREAD = worker
        worker.start()

    return {
        "ok": True,
        "mode": "autorun",
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "staged": staged,
        "colab_url": staged["colab_url"],
        "download_url": staged.get("download_url", ""),
        "job_id": staged["job_id"],
        "episode_id": staged["job_id"],
        "execution_mode": exec_mode,
        "notebook_name": staged["notebook_name"],
        "render_profile": rp,
        "autorun": get_episode_colab_autorun_status(),
    }
