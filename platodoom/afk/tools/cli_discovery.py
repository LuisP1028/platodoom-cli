"""Zero-subprocess PATH & repo-script CLI discovery with stat-keyed atomic version caching."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.state import with_cross_process_lock
from platodoom.afk.tools.redact import redact_text
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json

_MAKE_TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:(?!=)")
_PYPROJECT_SCRIPTS_HEADER_RE = re.compile(r"^\s*\[(?:project\.scripts|tool\.poetry\.scripts)\]\s*$")
_PYPROJECT_KV_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*[\"']([^\"']+)[\"']")
_CURATED_COMMON_CLIS = (
    "git",
    "gh",
    "python3",
    "node",
    "npm",
    "npx",
    "pnpm",
    "yarn",
    "pytest",
    "rg",
    "jq",
    "curl",
    "docker",
    "cloudflared",
    "ffmpeg",
    "platodoom",
    "make",
    "cargo",
    "go",
    "uv",
)


def _discover_repo_scripts(work_dir: Path) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    pkg_json = work_dir / "package.json"
    if pkg_json.is_file():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8"))
            scripts = data.get("scripts") if isinstance(data, dict) else None
            if isinstance(scripts, dict):
                for name, cmd in sorted(scripts.items()):
                    if isinstance(name, str) and name.strip():
                        items.append(
                            {
                                "name": f"npm:{name.strip()}",
                                "kind": "project_script",
                                "source": "package.json",
                                "command": redact_text(str(cmd or "")),
                                "path": str(pkg_json.resolve()),
                            }
                        )
        except Exception:
            pass

    makefile = work_dir / "Makefile"
    if makefile.is_file():
        try:
            for line in makefile.read_text(encoding="utf-8", errors="replace").splitlines():
                m = _MAKE_TARGET_RE.match(line)
                if m:
                    target = m.group(1)
                    if not target.startswith("."):
                        items.append(
                            {
                                "name": f"make:{target}",
                                "kind": "project_script",
                                "source": "Makefile",
                                "command": f"make {target}",
                                "path": str(makefile.resolve()),
                            }
                        )
        except OSError:
            pass

    pyproject = work_dir / "pyproject.toml"
    if pyproject.is_file():
        try:
            in_scripts = False
            for line in pyproject.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = line.strip()
                if stripped.startswith("["):
                    in_scripts = bool(_PYPROJECT_SCRIPTS_HEADER_RE.match(line))
                    continue
                if in_scripts:
                    m = _PYPROJECT_KV_RE.match(line)
                    if m:
                        items.append(
                            {
                                "name": m.group(1),
                                "kind": "project_script",
                                "source": "pyproject.toml",
                                "command": m.group(2),
                                "path": str(pyproject.resolve()),
                            }
                        )
        except OSError:
            pass

    scripts_dir = work_dir / "scripts"
    if scripts_dir.is_dir():
        try:
            for child in sorted(scripts_dir.iterdir(), key=lambda p: p.name.lower()):
                if child.is_file() and os.access(child, os.X_OK):
                    items.append(
                        {
                            "name": f"scripts/{child.name}",
                            "kind": "project_script",
                            "source": "scripts/",
                            "command": str(child.resolve()),
                            "path": str(child.resolve()),
                        }
                    )
        except OSError:
            pass

    return items


def discover_cli_tools(
    *,
    cwd: Optional[Path | str] = None,
    include_scripts: bool = True,
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Zero-subprocess scan of executable binaries on `PATH` plus repo-local scripts."""
    eff_env = env if env is not None else os.environ
    work_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd().resolve()

    found: Dict[str, Dict[str, Any]] = {}
    if include_scripts:
        for script_item in _discover_repo_scripts(work_dir):
            found[script_item["name"]] = script_item

    path_str = str(eff_env.get("PATH") or "")
    for raw_dir in path_str.split(os.pathsep):
        d = raw_dir.strip()
        if not d:
            continue
        dir_path = Path(d)
        if not dir_path.is_dir():
            continue
        try:
            entries = list(dir_path.iterdir())
        except OSError:
            continue
        for entry in entries:
            name = entry.name
            if name in found or name.startswith("."):
                continue
            try:
                if entry.is_file() and os.access(entry, os.X_OK):
                    found[name] = {
                        "name": name,
                        "kind": "cli",
                        "source": str(dir_path),
                        "path": str(entry),
                    }
            except OSError:
                continue

    def _sort_key(item: Dict[str, Any]) -> tuple:
        if item["kind"] == "project_script":
            return (0, item["name"].lower())
        if item["name"] in _CURATED_COMMON_CLIS:
            return (1, _CURATED_COMMON_CLIS.index(item["name"]), item["name"].lower())
        return (2, 0, item["name"].lower())

    return sorted(found.values(), key=_sort_key)


def _stat_cache_key(exe_path: Path) -> Optional[str]:
    try:
        real = exe_path.resolve()
        st = real.stat()
        return f"{real}|{st.st_mtime_ns}|{st.st_size}|{st.st_ino}"
    except OSError:
        return None


def inspect_cli_tool(
    name: str,
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
    timeout_sec: float = 3.0,
) -> Dict[str, Any]:
    """Inspects a CLI binary's `--version` & `--help` (<= 3s) backed by stat-keyed atomic cache (`0o600`)."""
    clean_name = str(name or "").strip()
    if not clean_name:
        raise ValueError("CLI tool name must be non-empty")
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_paths = paths or resolve_afk_paths(env=eff_env)

    # Check repo scripts first
    work_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd().resolve()
    for sc in _discover_repo_scripts(work_dir):
        if sc["name"] == clean_name:
            return {**sc, "cached": False, "version": None, "help_excerpt": sc.get("command")}

    exe = shutil.which(clean_name, path=eff_env.get("PATH"))
    if not exe:
        raise FileNotFoundError(f"CLI executable '{clean_name}' not found on PATH")
    exe_path = Path(exe)
    cache_key = _stat_cache_key(exe_path)
    cache_path = resolved_paths.cli_version_cache_path

    if cache_key:
        raw_cache = read_json_safe(cache_path)
        if isinstance(raw_cache, dict):
            entries = raw_cache.get("entries") if isinstance(raw_cache.get("entries"), dict) else {}
            hit = entries.get(cache_key)
            if isinstance(hit, dict):
                return {
                    "name": clean_name,
                    "kind": "cli",
                    "path": str(exe_path),
                    "realpath": str(exe_path.resolve()),
                    "version": hit.get("version"),
                    "help_excerpt": hit.get("help_excerpt"),
                    "cached": True,
                }

    def _run_probe(flag: str) -> str:
        try:
            proc = subprocess.run(
                [str(exe_path), flag],
                cwd=str(work_dir),
                env=eff_env,
                capture_output=True,
                text=True,
                timeout=max(0.5, float(timeout_sec)),
            )
            combined = (proc.stdout or proc.stderr or "").strip()
            return redact_text(combined)
        except (subprocess.TimeoutExpired, OSError):
            return ""

    ver_out = _run_probe("--version")
    version_line = ver_out.splitlines()[0][:200] if ver_out else None
    help_out = _run_probe("--help")
    help_excerpt = "\n".join(help_out.splitlines()[:25])[:1200] if help_out else None

    if cache_key:
        with with_cross_process_lock(cache_path):
            raw_cache = read_json_safe(cache_path)
            doc = dict(raw_cache) if isinstance(raw_cache, dict) else {"version": 1, "entries": {}}
            entries = dict(doc.get("entries") or {})
            entries[cache_key] = {
                "name": clean_name,
                "version": version_line,
                "help_excerpt": help_excerpt,
            }
            if len(entries) > 500:
                for old_k in list(entries.keys())[: len(entries) - 500]:
                    del entries[old_k]
            doc["version"] = 1
            doc["entries"] = entries
            write_atomic_json(cache_path, doc, fsync_dir=True, mode=0o600)

    return {
        "name": clean_name,
        "kind": "cli",
        "path": str(exe_path),
        "realpath": str(exe_path.resolve()),
        "version": version_line,
        "help_excerpt": help_excerpt,
        "cached": False,
    }
