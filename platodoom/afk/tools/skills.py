"""Multi-scope progressive-disclosure skill discovery and redacted reader.

Scope precedence:
  project (`.platodoom/skills`, `.agents/skills`, `.claude/skills`, `skills`)
  > user (`platodoom.config.resolve_skills_root_dir(env)` = `~/.platodoom/skills/`)
  > optional builtin (`PLATODOOM_AFK_BUILTIN_SKILLS_DIR`, hidden unless requested)
Strictly zero hard dependency on `~/.gemini/`.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from platodoom.afk.tools.redact import redact_text
from platodoom.config import resolve_skills_root_dir
from platodoom.skills import find_skill_primary_file, parse_skill_frontmatter_only

PROJECT_SKILL_REL_DIRS: Tuple[str, ...] = (
    ".platodoom/skills",
    ".agents/skills",
    ".claude/skills",
    "skills",
)


def _iter_skill_dirs(root: Path) -> List[Path]:
    if not root.is_dir():
        return []
    found: List[Path] = []
    try:
        children = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    for child in children:
        if child.is_dir() and not child.name.startswith("."):
            if find_skill_primary_file(child) is not None:
                found.append(child)
    return found


def _scan_scope_root(root: Path, scope_label: str) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for skill_dir in _iter_skill_dirs(root):
        primary = find_skill_primary_file(skill_dir)
        if primary is None:
            continue
        fm, err = parse_skill_frontmatter_only(primary)
        fm_dict = fm if isinstance(fm, dict) else {}
        name = str(fm_dict.get("name") or skill_dir.name).strip() or skill_dir.name
        desc = redact_text(str(fm_dict.get("description") or "").strip())
        results.append(
            {
                "name": name,
                "dir_name": skill_dir.name,
                "description": desc,
                "scope": scope_label,
                "skill_dir": str(skill_dir.resolve()),
                "skill_file": str(primary.resolve()),
                "frontmatter_error": err,
                "overrides": [],
            }
        )
    return results


def discover_skills(
    *,
    cwd: Optional[Path | str] = None,
    scope: str = "default",
    include_builtin: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Frontmatter-only multi-scope skill discovery with deterministic precedence & override tracking."""
    eff_env = env if env is not None else os.environ
    work_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd().resolve()
    scope_l = str(scope or "default").strip().lower()
    want_builtin = include_builtin or scope_l in ("builtin", "all")

    roots: List[Tuple[str, Path]] = []
    if scope_l in ("default", "all", "project"):
        for rel in PROJECT_SKILL_REL_DIRS:
            roots.append(("project", work_dir / rel))
    if scope_l in ("default", "all", "user"):
        roots.append(("user", resolve_skills_root_dir(env=eff_env)))
    if want_builtin:
        raw_builtin = str(eff_env.get("PLATODOOM_AFK_BUILTIN_SKILLS_DIR") or "").strip()
        if raw_builtin:
            roots.append(("builtin", Path(raw_builtin).expanduser().resolve()))

    by_key: Dict[str, Dict[str, Any]] = {}
    ordered_keys: List[str] = []

    for scope_label, root_path in roots:
        for entry in _scan_scope_root(root_path, scope_label):
            key = entry["name"].lower()
            if key in by_key:
                by_key[key]["overrides"].append(
                    {"scope": entry["scope"], "skill_file": entry["skill_file"]}
                )
            else:
                by_key[key] = entry
                ordered_keys.append(key)

    return [by_key[k] for k in sorted(ordered_keys)]


def read_skill(
    name: str,
    *,
    cwd: Optional[Path | str] = None,
    scope: str = "all",
    include_builtin: bool = True,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Reads the full redacted SKILL.md body + sibling file paths for `name`."""
    target = str(name or "").strip().lower()
    if not target:
        raise ValueError("Skill name must be non-empty")

    skills = discover_skills(cwd=cwd, scope=scope, include_builtin=include_builtin, env=env)
    match: Optional[Dict[str, Any]] = None
    for s in skills:
        if s["name"].lower() == target or s["dir_name"].lower() == target:
            match = s
            break
    if match is None:
        raise FileNotFoundError(f"Skill '{name}' not found")

    skill_file = Path(match["skill_file"])
    skill_dir = Path(match["skill_dir"])
    raw_text = skill_file.read_text(encoding="utf-8", errors="replace")
    redacted_body = redact_text(raw_text)

    siblings: List[str] = []
    try:
        for child in sorted(skill_dir.rglob("*")):
            if child.is_file() and child.resolve() != skill_file.resolve():
                try:
                    siblings.append(str(child.relative_to(skill_dir).as_posix()))
                except ValueError:
                    siblings.append(child.name)
    except OSError:
        pass

    return {
        **match,
        "body": redacted_body,
        "siblings": siblings[:50],
    }
