"""
Standalone PlatoDoom Agent Skills & Frontmatter-Only Progressive-Disclosure Discovery CLI.

Implements FS-019 Pillar 1 (Lauren Tan / `pstack` CLI Discovery Model):
- Reads skills exclusively from `~/.platodoom/skills/` (never `~/.gemini/` at runtime and never
  repo-local `.platodoom/skills/`).
- Strictly separates frontmatter-only scanning (`list` / `search`, <= 150 ms, zero body reads)
  from on-demand full skill loading (`read`, <= 50 ms) and direct user slash invocation (`/<skill>`).
- Enforces `disable-model-invocation: true` dormancy (0 tokens in root prompt, omitted from
  agent `list`/`search` and denied on agent `read`, while always allowed on direct user `/<skill>`).
- Seeds all 17 standalone skills from `~/.gemini/antigravity-cli/skills/` with exact normalized
  frontmatter (11 `disable-model-invocation: false`, 6 `disable-model-invocation: true`).
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None  # type: ignore[assignment]

from platodoom.config import resolve_skills_root_dir

# ---------------------------------------------------------------------------
# Authoritative 17-Skill Seed Matrix (FS-019 §2.1)
# ---------------------------------------------------------------------------

SEED_AUTO_INVOCABLE_SKILLS: Tuple[str, ...] = (
    "craft-documentation",
    "domain_modeling",
    "grilling",
    "grill-me",
    "research",
    "select-sandcastle-agents",
    "pre-factory",
    "functionality-understanding-check",
    "explain-error",
    "documentation-sufficient?",
    "design-agent-harness",
)

SEED_SLASH_ONLY_SKILLS: Tuple[str, ...] = (
    "anatomy",
    "extremely-detailed",
    "feature-addition",
    "find-relevant-files",
    "orthographic-reference",
    "wayfinder",
)

SEED_NORMALIZED_NAMES: Dict[str, str] = {
    "domain_modeling": "domain-modeling",
    "feature-addition": "feature-addition",
}

_SKIPPED_COPY_ENTRIES: Tuple[str, ...] = (
    ".git",
    ".DS_Store",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
)

_MAX_FRONTMATTER_LINES: int = 200
_FRONTMATTER_BOOL_TRUE = {"true", "yes", "1", "on"}
_FRONTMATTER_BOOL_FALSE = {"false", "no", "0", "off"}


# ---------------------------------------------------------------------------
# Immutable Data Structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SkillFrontmatterEntry:
    name: str
    folder_name: str
    aliases: Tuple[str, ...]
    description: str
    disable_model_invocation: bool
    invocation_mode: str
    skill_file: str
    skill_dir: str

    def to_discovery_dict(self) -> Dict[str, str]:
        """Strict frontmatter-only schema for agent discovery (name + description ONLY)."""
        return {
            "name": self.name,
            "description": self.description,
        }

    def to_admin_dict(self) -> Dict[str, Any]:
        """Human/admin inspection schema (used by `/skills` and `platodoom skills all`)."""
        return {
            "name": self.name,
            "folder_name": self.folder_name,
            "aliases": list(self.aliases),
            "description": self.description,
            "disable_model_invocation": self.disable_model_invocation,
            "invocation_mode": self.invocation_mode,
            "skill_file": self.skill_file,
        }


@dataclass
class SkillScanResult:
    skills_dir: str
    exists: bool
    skills: List[SkillFrontmatterEntry]
    by_lookup_key: Dict[str, SkillFrontmatterEntry]
    warnings: List[Dict[str, str]]
    elapsed_ms: float


# ---------------------------------------------------------------------------
# Frontmatter-Only Scanner & Parser
# ---------------------------------------------------------------------------

def _normalize_bool_flag(raw_value: Any) -> Tuple[Optional[bool], Optional[str]]:
    if raw_value is None:
        return False, None
    if isinstance(raw_value, bool):
        return raw_value, None
    if isinstance(raw_value, (int, float)) and raw_value in (0, 1):
        return bool(raw_value), None
    if isinstance(raw_value, str):
        low = raw_value.strip().lower()
        if low in _FRONTMATTER_BOOL_TRUE:
            return True, None
        if low in _FRONTMATTER_BOOL_FALSE:
            return False, None
    return None, f"Invalid boolean value for 'disable-model-invocation': {raw_value!r}"


def find_skill_primary_file(skill_dir: Path) -> Optional[Path]:
    """Case-insensitively locates SKILL.md / skill.md directly inside `skill_dir`."""
    if not skill_dir.is_dir():
        return None
    matches: List[Path] = []
    try:
        for child in skill_dir.iterdir():
            if child.is_file() and child.name.lower() == "skill.md":
                matches.append(child)
    except OSError:
        return None
    if not matches:
        return None
    # Prefer exact 'SKILL.md' if somehow both exist on case-sensitive FS, else deterministic sort.
    matches.sort(key=lambda p: (0 if p.name == "SKILL.md" else 1, p.name))
    return matches[0]


def _parse_simple_yaml_frontmatter_fallback(yaml_block: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Zero-dependency stdlib YAML frontmatter parser used ONLY when PyYAML is absent.
    Supports top-level `key: value`, quoted scalars, folded/literal block scalars (`>-`, `>`, `|`, `|-`),
    and indented nested mappings (e.g., `metadata:`). Rejects malformed lines fail-fast.
    """
    result: Dict[str, Any] = {}
    lines = yaml_block.splitlines()
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw_line[0].isspace():
            return None, f"Unexpected indentation in YAML frontmatter line {i + 1}: {raw_line!r}"
        if ":" not in raw_line:
            return None, f"Malformed YAML frontmatter line {i + 1} (missing ':'): {raw_line!r}"

        key_part, val_part = raw_line.split(":", 1)
        key = key_part.strip()
        if not key or not re.match(r"^[A-Za-z0-9_.-]+$", key):
            return None, f"Invalid YAML frontmatter key {key!r} on line {i + 1}"
        val = val_part.strip()

        if val in (">-", ">", "|", "|-"):
            block_lines: List[str] = []
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip():
                    block_lines.append("")
                    i += 1
                    continue
                if nxt[0].isspace():
                    block_lines.append(nxt.strip())
                    i += 1
                else:
                    break
            sep = " " if val.startswith(">") else "\n"
            result[key] = sep.join(part for part in block_lines if part).strip()
            continue

        if val == "":
            # Nested mapping or empty value
            nested: Dict[str, Any] = {}
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip() or nxt.strip().startswith("#"):
                    i += 1
                    continue
                if nxt[0].isspace():
                    if ":" in nxt:
                        nk, nv = nxt.strip().split(":", 1)
                        nested[nk.strip()] = nv.strip().strip("\"'")
                    i += 1
                else:
                    break
            result[key] = nested if nested else ""
            continue

        # Reject unclosed bracket/brace flow collections
        if (val.startswith("[") and not val.endswith("]")) or (val.startswith("{") and not val.endswith("}")):
            return None, f"Unclosed YAML collection on line {i + 1}: {val!r}"
        if (val.startswith('"') and not val.endswith('"')) or (val.startswith("'") and not val.endswith("'")):
            return None, f"Unclosed quoted string in YAML frontmatter line {i + 1}: {val!r}"

        if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
            result[key] = val[1:-1]
        elif val.lower() == "true":
            result[key] = True
        elif val.lower() == "false":
            result[key] = False
        else:
            result[key] = val
        i += 1

    return result, None


def _dump_simple_yaml_frontmatter_fallback(ordered: Mapping[str, Any]) -> str:
    """Zero-dependency YAML frontmatter serializer used ONLY when PyYAML is absent."""
    out_lines: List[str] = []
    for k, v in ordered.items():
        if isinstance(v, bool):
            out_lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, dict):
            out_lines.append(f"{k}:")
            for nk, nv in v.items():
                out_lines.append(f"  {nk}: {json.dumps(str(nv), ensure_ascii=False)}")
        elif isinstance(v, (int, float)):
            out_lines.append(f"{k}: {v}")
        else:
            s = str(v)
            needs_quote = (
                not s
                or any(ch in s for ch in (":", "#", "{", "}", "[", "]", "\n", '"', "'", "?", "*"))
                or s.lower() in ("true", "false", "null", "yes", "no")
            )
            if needs_quote:
                out_lines.append(f"{k}: {json.dumps(s, ensure_ascii=False)}")
            else:
                out_lines.append(f"{k}: {s}")
    return "\n".join(out_lines)


def parse_skill_frontmatter_only(skill_file: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Reads ONLY leading YAML frontmatter line-by-line until the closing `---` delimiter
    (capped at 200 lines; ZERO Markdown body bytes read).

    Returns `(parsed_dict, None)` on success or `(None, error_message)` on invalid/missing metadata.
    Never raises unhandled exceptions on malformed YAML.
    """
    try:
        with open(skill_file, "r", encoding="utf-8", errors="replace") as fh:
            first_line = fh.readline()
            if not first_line:
                return None, "Skill file is empty"
            if first_line.lstrip("\ufeff").strip() != "---":
                return None, "Missing opening YAML frontmatter delimiter ('---')"

            fm_lines: List[str] = []
            closed = False
            for _ in range(_MAX_FRONTMATTER_LINES):
                line = fh.readline()
                if not line:
                    break
                if line.strip() == "---":
                    closed = True
                    break
                fm_lines.append(line)
            if not closed:
                return None, f"Missing closing YAML frontmatter delimiter ('---') within {_MAX_FRONTMATTER_LINES} lines"
    except OSError as exc:
        return None, f"Failed to read skill frontmatter: {exc}"

    yaml_block = "".join(fm_lines)
    if yaml is not None:
        try:
            parsed = yaml.safe_load(yaml_block)
        except Exception as exc:
            return None, f"Malformed YAML frontmatter: {exc}"
    else:
        parsed, fb_err = _parse_simple_yaml_frontmatter_fallback(yaml_block)
        if fb_err is not None:
            return None, fb_err

    if not isinstance(parsed, dict):
        return None, "YAML frontmatter must be a mapping with 'name' and 'description'"

    raw_name = parsed.get("name")
    name = str(raw_name).strip() if isinstance(raw_name, str) else ""
    if not name:
        return None, "YAML frontmatter missing required non-empty 'name' field"

    raw_desc = parsed.get("description")
    description = " ".join(str(raw_desc).split()).strip() if isinstance(raw_desc, str) else ""
    if not description:
        return None, "YAML frontmatter missing required non-empty 'description' field"

    disable_flag, flag_err = _normalize_bool_flag(parsed.get("disable-model-invocation"))
    if flag_err is not None or disable_flag is None:
        return None, flag_err or "Invalid 'disable-model-invocation' flag"

    return (
        {
            "name": name,
            "description": description,
            "disable_model_invocation": bool(disable_flag),
            "raw_frontmatter": parsed,
        },
        None,
    )


def _resolve_target_skills_dir(
    skills_dir: Optional[Path | str] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    if skills_dir is not None and str(skills_dir).strip():
        return Path(str(skills_dir).strip()).expanduser().resolve()
    return resolve_skills_root_dir(env=env)


def scan_standalone_skills(
    skills_dir: Optional[Path | str] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> SkillScanResult:
    """
    Scans ONLY `~/.platodoom/skills/` (or explicit `skills_dir` / `PLATODOOM_SKILLS_DIR`).
    Never scans `~/.gemini/` or repo-local `.platodoom/skills/`.
    Reads strictly YAML frontmatter (<= 150 ms budget).
    """
    t0 = time.perf_counter()
    root = _resolve_target_skills_dir(skills_dir, env=env)
    warnings: List[Dict[str, str]] = []
    entries: List[SkillFrontmatterEntry] = []
    by_lookup_key: Dict[str, SkillFrontmatterEntry] = {}

    if not root.exists() or not root.is_dir():
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        warnings.append(
            {
                "skill_dir": str(root),
                "file": "",
                "error": (
                    f"Standalone skills directory does not exist: {root}. "
                    "Run `platodoom skills seed` to populate it."
                ),
            }
        )
        return SkillScanResult(
            skills_dir=str(root),
            exists=False,
            skills=[],
            by_lookup_key={},
            warnings=warnings,
            elapsed_ms=elapsed_ms,
        )

    try:
        subdirs = sorted(
            (p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")),
            key=lambda p: p.name.lower(),
        )
    except OSError as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        warnings.append({"skill_dir": str(root), "file": "", "error": f"Unable to scan skills directory: {exc}"})
        return SkillScanResult(
            skills_dir=str(root),
            exists=True,
            skills=[],
            by_lookup_key={},
            warnings=warnings,
            elapsed_ms=elapsed_ms,
        )

    for sdir in subdirs:
        primary_file = find_skill_primary_file(sdir)
        if primary_file is None:
            warnings.append(
                {
                    "skill_dir": str(sdir),
                    "file": "",
                    "error": f"Skill folder '{sdir.name}' is missing SKILL.md / skill.md",
                }
            )
            continue

        parsed, err = parse_skill_frontmatter_only(primary_file)
        if err is not None or parsed is None:
            warnings.append(
                {
                    "skill_dir": str(sdir),
                    "file": str(primary_file),
                    "error": err or "Unknown frontmatter parse error",
                }
            )
            continue

        canonical_name = str(parsed["name"]).strip()
        folder_name = sdir.name
        aliases_list: List[str] = []
        if folder_name.lower() != canonical_name.lower():
            aliases_list.append(folder_name)
        # Support hyphen/underscore convenience alias for folder/name parity without duplicates
        alt_underscore = canonical_name.replace("-", "_")
        alt_hyphen = folder_name.replace("_", "-")
        for cand in (alt_underscore, alt_hyphen):
            if cand.lower() != canonical_name.lower() and cand.lower() not in {a.lower() for a in aliases_list}:
                # Only add underscore/hyphen alias when folder_name itself uses the opposite separator
                if (cand == folder_name) or (folder_name.lower() != canonical_name.lower()):
                    aliases_list.append(cand)

        disable_flag = bool(parsed["disable_model_invocation"])
        entry = SkillFrontmatterEntry(
            name=canonical_name,
            folder_name=folder_name,
            aliases=tuple(aliases_list),
            description=str(parsed["description"]),
            disable_model_invocation=disable_flag,
            invocation_mode="slash-only" if disable_flag else "auto-invocable",
            skill_file=str(primary_file.resolve()),
            skill_dir=str(sdir.resolve()),
        )

        # Prevent duplicate canonical entries if two folders claim the same name
        canon_key = canonical_name.lower()
        if canon_key in by_lookup_key:
            existing = by_lookup_key[canon_key]
            warnings.append(
                {
                    "skill_dir": str(sdir),
                    "file": str(primary_file),
                    "error": (
                        f"Duplicate skill name '{canonical_name}' ignored "
                        f"(already defined in '{existing.folder_name}')"
                    ),
                }
            )
            continue

        entries.append(entry)
        by_lookup_key[canon_key] = entry
        for alias in (folder_name, *aliases_list):
            akey = alias.lower()
            if akey not in by_lookup_key:
                by_lookup_key[akey] = entry

    entries.sort(key=lambda e: e.name.lower())
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return SkillScanResult(
        skills_dir=str(root),
        exists=True,
        skills=entries,
        by_lookup_key=by_lookup_key,
        warnings=warnings,
        elapsed_ms=elapsed_ms,
    )


# ---------------------------------------------------------------------------
# Discovery API (List / Search / Read)
# ---------------------------------------------------------------------------

def list_discoverable_skills(
    *,
    include_all: bool = False,
    skills_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Lists standalone PlatoDoom skills from frontmatter ONLY.
    - `include_all=False` (agent discovery): strictly omits `disable-model-invocation: true`
      and returns ONLY `{"name", "description"}` per skill.
    - `include_all=True` (human/admin `/skills` or `platodoom skills all`): returns all skills
      with `invocation_mode` (`auto-invocable` vs `slash-only`).
    """
    scan = scan_standalone_skills(skills_dir=skills_dir, env=env)
    if include_all:
        selected = [e.to_admin_dict() for e in scan.skills]
    else:
        selected = [e.to_discovery_dict() for e in scan.skills if not e.disable_model_invocation]

    return {
        "ok": scan.exists,
        "skills_dir": scan.skills_dir,
        "exists": scan.exists,
        "include_all": bool(include_all),
        "count": len(selected),
        "skills": selected,
        "warnings": list(scan.warnings),
        "elapsed_ms": scan.elapsed_ms,
    }


def _tokenize_search_query(query: str) -> List[str]:
    cleaned = str(query or "").strip().lower()
    if not cleaned:
        return []
    # Preserve ?, -, _ inside tokens while splitting on whitespace and common punctuation
    raw_tokens = re.findall(r"[a-z0-9_?/-]+", cleaned)
    return [t for t in raw_tokens if t]


def search_discoverable_skills(
    query: str,
    *,
    include_all: bool = False,
    skills_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Frontmatter-only keyword/intent search across `name`, `aliases`, and `description`.
    Preserves literal `?`, `-`, `_` (zero glob/regex injection) and never reads Markdown bodies.
    """
    scan = scan_standalone_skills(skills_dir=skills_dir, env=env)
    raw_q = str(query or "").strip()
    q_low = raw_q.lower()
    tokens = _tokenize_search_query(raw_q)

    candidates = scan.skills if include_all else [e for e in scan.skills if not e.disable_model_invocation]
    scored: List[Tuple[int, str, SkillFrontmatterEntry]] = []

    for entry in candidates:
        name_low = entry.name.lower()
        folder_low = entry.folder_name.lower()
        aliases_low = [a.lower() for a in entry.aliases]
        desc_low = entry.description.lower()

        if not q_low:
            scored.append((1, name_low, entry))
            continue

        score = 0
        if q_low == name_low or q_low == folder_low or q_low in aliases_low:
            score += 100
        elif q_low in name_low or q_low in folder_low or any(q_low in a for a in aliases_low):
            score += 60
        if q_low in desc_low:
            score += 40

        if tokens:
            matched_tokens = 0
            for tok in tokens:
                if tok in name_low or tok in folder_low or any(tok in a for a in aliases_low):
                    score += 25
                    matched_tokens += 1
                elif tok in desc_low:
                    score += 12
                    matched_tokens += 1
            if matched_tokens == len(tokens) and len(tokens) > 1:
                score += 20

        if score > 0:
            scored.append((score, name_low, entry))

    scored.sort(key=lambda item: (-item[0], item[1]))
    results = [
        entry.to_admin_dict() if include_all else entry.to_discovery_dict()
        for _, _, entry in scored
    ]

    return {
        "ok": scan.exists,
        "query": raw_q,
        "skills_dir": scan.skills_dir,
        "exists": scan.exists,
        "include_all": bool(include_all),
        "count": len(results),
        "skills": results,
        "warnings": list(scan.warnings),
        "elapsed_ms": scan.elapsed_ms,
    }


def _extract_markdown_body(raw_content: str) -> str:
    text = raw_content.lstrip("\ufeff")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text
    for idx in range(1, min(len(lines), _MAX_FRONTMATTER_LINES + 2)):
        if lines[idx].strip() == "---":
            return "".join(lines[idx + 1 :]).lstrip("\r\n")
    return text


def _list_sibling_files(skill_dir: Path, primary_file: Path) -> List[Dict[str, str]]:
    """Enumerates sibling assets (playbooks/, scripts/, references/, extra docs) with absolute paths."""
    primary_resolved = primary_file.resolve()
    siblings: List[Dict[str, str]] = []
    skipped_set = set(_SKIPPED_COPY_ENTRIES)

    for root_str, dirnames, filenames in os.walk(skill_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in skipped_set and not d.startswith("."))
        root_p = Path(root_str)
        for fname in sorted(filenames):
            if fname in skipped_set or fname.startswith("."):
                continue
            fpath = (root_p / fname).resolve()
            if fpath == primary_resolved:
                continue
            try:
                rel = fpath.relative_to(skill_dir.resolve()).as_posix()
            except ValueError:
                rel = fname
            siblings.append(
                {
                    "relative_path": rel,
                    "absolute_path": str(fpath),
                }
            )
    return siblings


def read_standalone_skill(
    name: str,
    *,
    caller_mode: str = "user",
    skills_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Loads a standalone PlatoDoom skill's full SKILL.md / skill.md body and lists absolute paths
    of any sibling supporting files.

    `caller_mode`:
      - `"agent"`: denies `disable-model-invocation: true` skills.
      - `"user"`: direct `/<skill-name>` invocation; allows BOTH auto-invocable and slash-only skills.
      - `"active_skill"`: explicit path/skill follow-up from an already-active skill; allows both.
    """
    t0 = time.perf_counter()
    mode = str(caller_mode or "user").strip().lower()
    if mode not in ("agent", "user", "active_skill"):
        mode = "user"

    raw_query = str(name or "").strip()
    clean_query = raw_query[1:].strip() if raw_query.startswith("/") else raw_query

    scan = scan_standalone_skills(skills_dir=skills_dir, env=env)
    if not scan.exists:
        return {
            "ok": False,
            "name": clean_query,
            "denied": False,
            "skills_dir": scan.skills_dir,
            "error": (
                f"Standalone skills directory does not exist: {scan.skills_dir}. "
                "Run `platodoom skills seed` to populate `~/.platodoom/skills/`."
            ),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    if not clean_query:
        return {
            "ok": False,
            "name": "",
            "denied": False,
            "skills_dir": scan.skills_dir,
            "error": "Skill name must be non-empty.",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    entry = scan.by_lookup_key.get(clean_query.lower())
    if entry is None:
        searchable_keys = [
            e.name
            for e in scan.skills
            if (mode != "agent" or not e.disable_model_invocation)
        ]
        suggestions = difflib.get_close_matches(clean_query, searchable_keys, n=3, cutoff=0.45)
        hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
        return {
            "ok": False,
            "name": clean_query,
            "denied": False,
            "skills_dir": scan.skills_dir,
            "suggestions": suggestions,
            "error": f"Skill '{clean_query}' not found in {scan.skills_dir}.{hint}",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    if mode == "agent" and entry.disable_model_invocation:
        return {
            "ok": False,
            "name": entry.name,
            "folder_name": entry.folder_name,
            "denied": True,
            "disable_model_invocation": True,
            "invocation_mode": entry.invocation_mode,
            "skills_dir": scan.skills_dir,
            "error": (
                f"Skill '{entry.name}' has `disable-model-invocation: true` (slash-only) and "
                f"cannot be auto-loaded by the model. The user can invoke it directly via '/{entry.name}'."
            ),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    skill_file = Path(entry.skill_file)
    skill_dir = Path(entry.skill_dir)
    try:
        raw_content = skill_file.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {
            "ok": False,
            "name": entry.name,
            "denied": False,
            "skills_dir": scan.skills_dir,
            "error": f"Failed to read skill file {skill_file}: {exc}",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    body = _extract_markdown_body(raw_content)
    sibling_files = _list_sibling_files(skill_dir, skill_file)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "ok": True,
        "name": entry.name,
        "folder_name": entry.folder_name,
        "aliases": list(entry.aliases),
        "description": entry.description,
        "disable_model_invocation": entry.disable_model_invocation,
        "invocation_mode": entry.invocation_mode,
        "skill_file": entry.skill_file,
        "skill_dir": entry.skill_dir,
        "body": body,
        "raw_content": raw_content,
        "sibling_files": sibling_files,
        "elapsed_ms": elapsed_ms,
        "error": None,
    }


# ---------------------------------------------------------------------------
# Seeding Routine (~/.gemini/antigravity-cli/skills -> ~/.platodoom/skills)
# ---------------------------------------------------------------------------

def _normalize_destination_frontmatter(
    skill_file: Path,
    *,
    folder_name: str,
    disable_model_invocation: bool,
    forced_name: Optional[str] = None,
) -> None:
    """
    Normalizes YAML frontmatter on the copied destination SKILL.md / skill.md ONLY
    (never touches source files), preserving the Markdown body byte-for-byte.
    """
    raw = skill_file.read_text(encoding="utf-8", errors="replace")
    text = raw.lstrip("\ufeff")
    lines = text.splitlines(keepends=True)

    fm_dict: Dict[str, Any] = {}
    body_text = text
    if lines and lines[0].strip() == "---":
        closing_idx: Optional[int] = None
        for idx in range(1, min(len(lines), _MAX_FRONTMATTER_LINES + 2)):
            if lines[idx].strip() == "---":
                closing_idx = idx
                break
        if closing_idx is not None:
            fm_raw = "".join(lines[1:closing_idx])
            body_text = "".join(lines[closing_idx + 1 :])
            if yaml is not None:
                loaded = yaml.safe_load(fm_raw)
                if isinstance(loaded, dict):
                    fm_dict = dict(loaded)
            else:
                loaded, _ = _parse_simple_yaml_frontmatter_fallback(fm_raw)
                if isinstance(loaded, dict):
                    fm_dict = dict(loaded)

    # Preserve canonical ordering: name, description, disable-model-invocation, then remaining keys
    existing_name = str(fm_dict.get("name") or "").strip()
    canonical_name = forced_name or existing_name or folder_name
    existing_desc = str(fm_dict.get("description") or "").strip()
    if not existing_desc:
        existing_desc = f"PlatoDoom standalone skill '{canonical_name}'."

    ordered: Dict[str, Any] = {
        "name": canonical_name,
        "description": existing_desc,
        "disable-model-invocation": bool(disable_model_invocation),
    }
    for k, v in fm_dict.items():
        if k in ("name", "description", "disable-model-invocation"):
            continue
        ordered[k] = v

    if yaml is not None:
        dumped = yaml.safe_dump(
            ordered,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
            width=1000,
        ).rstrip("\n")
    else:
        dumped = _dump_simple_yaml_frontmatter_fallback(ordered)

    normalized_text = f"---\n{dumped}\n---\n{body_text}"
    skill_file.write_text(normalized_text, encoding="utf-8")


def _copy_skill_directory(src_dir: Path, dst_dir: Path) -> None:
    """Copies a skill directory recursively, skipping .git, .DS_Store, __pycache__, node_modules."""
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    ignore_fn = shutil.ignore_patterns(*_SKIPPED_COPY_ENTRIES)
    shutil.copytree(src_dir, dst_dir, ignore=ignore_fn, symlinks=False)


def seed_standalone_skills(
    source_dir: Optional[Path | str] = None,
    dest_dir: Optional[Path | str] = None,
    *,
    force: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Performs a strictly read-only copy of all 17 Gemini skills from `~/.gemini/antigravity-cli/skills/`
    into `~/.platodoom/skills/` (mode 0700), normalizing destination frontmatter only:
      - 11 skills -> `disable-model-invocation: false` (including flipping `grill-me`)
      - 6 skills  -> `disable-model-invocation: true` (including adding `name: feature-addition`)
    """
    src_root = (
        Path(str(source_dir)).expanduser().resolve()
        if source_dir is not None and str(source_dir).strip()
        else (Path.home() / ".gemini" / "antigravity-cli" / "skills").resolve()
    )
    dst_root = _resolve_target_skills_dir(dest_dir, env=env)

    if not src_root.exists() or not src_root.is_dir():
        return {
            "ok": False,
            "source_dir": str(src_root),
            "dest_dir": str(dst_root),
            "copied": [],
            "skipped": [],
            "normalized": [],
            "auto_invocable_count": 0,
            "slash_only_count": 0,
            "warnings": [{"skill_dir": str(src_root), "file": "", "error": f"Source skills directory not found: {src_root}"}],
            "error": f"Source skills directory not found: {src_root}",
        }

    if src_root == dst_root:
        return {
            "ok": False,
            "source_dir": str(src_root),
            "dest_dir": str(dst_root),
            "copied": [],
            "skipped": [],
            "normalized": [],
            "auto_invocable_count": 0,
            "slash_only_count": 0,
            "warnings": [],
            "error": "Source and destination skill directories must be distinct.",
        }

    dst_root.parent.mkdir(parents=True, exist_ok=True)
    dst_root.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(dst_root), 0o700)
    except OSError:
        pass

    expected_policy: Dict[str, bool] = {}
    for folder in SEED_AUTO_INVOCABLE_SKILLS:
        expected_policy[folder] = False
    for folder in SEED_SLASH_ONLY_SKILLS:
        expected_policy[folder] = True

    copied: List[str] = []
    skipped: List[str] = []
    normalized: List[str] = []
    warnings: List[Dict[str, str]] = []

    src_folders = sorted(
        (p for p in src_root.iterdir() if p.is_dir() and not p.name.startswith(".")),
        key=lambda p: p.name.lower(),
    )

    for src_skill_dir in src_folders:
        folder = src_skill_dir.name
        src_primary = find_skill_primary_file(src_skill_dir)
        if src_primary is None:
            warnings.append(
                {
                    "skill_dir": str(src_skill_dir),
                    "file": "",
                    "error": f"Skipping source folder '{folder}' without SKILL.md / skill.md",
                }
            )
            continue

        dst_skill_dir = dst_root / folder
        if dst_skill_dir.exists() and not force:
            skipped.append(folder)
        else:
            _copy_skill_directory(src_skill_dir, dst_skill_dir)
            copied.append(folder)

        dst_primary = find_skill_primary_file(dst_skill_dir)
        if dst_primary is None:
            warnings.append(
                {
                    "skill_dir": str(dst_skill_dir),
                    "file": "",
                    "error": f"Destination folder '{folder}' missing primary skill file after copy",
                }
            )
            continue

        if folder in expected_policy:
            _normalize_destination_frontmatter(
                dst_primary,
                folder_name=folder,
                disable_model_invocation=expected_policy[folder],
                forced_name=SEED_NORMALIZED_NAMES.get(folder),
            )
            normalized.append(folder)

    # Verify the seeded directory via frontmatter-only scan
    verified = scan_standalone_skills(skills_dir=dst_root, env=env)
    warnings.extend(verified.warnings)
    auto_count = sum(1 for e in verified.skills if not e.disable_model_invocation)
    slash_count = sum(1 for e in verified.skills if e.disable_model_invocation)

    return {
        "ok": verified.exists and len(verified.skills) > 0,
        "source_dir": str(src_root),
        "dest_dir": str(dst_root),
        "copied": copied,
        "skipped": skipped,
        "normalized": normalized,
        "total_skills": len(verified.skills),
        "auto_invocable_count": auto_count,
        "slash_only_count": slash_count,
        "warnings": warnings,
        "elapsed_ms": verified.elapsed_ms,
        "error": None,
    }


# ---------------------------------------------------------------------------
# Prompt Pointer, Direct Slash Formatting, Collisions & Subagent Propagation
# ---------------------------------------------------------------------------

def build_skill_discovery_prompt_pointer(*, env: Optional[Mapping[str, str]] = None) -> str:
    """
    Concise (< 150 tokens) root system prompt pointer for PlatoDoom's standalone Skill Discovery CLI
    and in-session Sandcastle / AFK RSI workflows.
    Contains ZERO skill bodies and ZERO manual-only skill names.
    """
    _ = env
    return (
        "PlatoDoom CLI Capabilities:\n"
        "- Standalone Skills (`~/.platodoom/skills/`): Discover on demand via bash using "
        "`platodoom skills list`, `platodoom skills search \"<query>\"`, and `platodoom skills read \"<name>\"` "
        "only when a task matches a reusable workflow.\n"
        "- Active-Model Sandcastles: When asked to launch a Sandcastle for a task or spec, run "
        "`platodoom sandcastle \"<task or spec>\"` (supports `--fleet selected|hybrid|agy`, "
        "`--role <stage>=<selected|agy:<model>>`, `--roster <json>`, `--skill <name>`).\n"
        "- Active-Model AFK RSI Factory: Run `platodoom rsi preflight|run|status|trend` to reuse the active Colab model."
    )


def format_slash_skill_turn_prompt(
    skill_res: Mapping[str, Any],
    user_task: str = "",
) -> str:
    """
    Builds the direct slash-invocation turn payload injecting the full SKILL.md body,
    absolute skill file path, absolute sibling asset paths, and user task text.
    """
    skill_name = str(skill_res.get("name") or "skill").strip()
    skill_file = str(skill_res.get("skill_file") or "").strip()
    skill_dir = str(skill_res.get("skill_dir") or "").strip()
    body = str(skill_res.get("body") or "").strip()
    siblings = list(skill_res.get("sibling_files") or [])

    lines: List[str] = [
        f"[Direct User Skill Invocation: /{skill_name}]",
        f"Skill File: {skill_file}",
        f"Skill Directory: {skill_dir}",
    ]
    if siblings:
        lines.append("Supporting Skill Files (load on demand only if needed):")
        for sib in siblings[:40]:
            rel = str(sib.get("relative_path") or "").strip()
            abs_p = str(sib.get("absolute_path") or "").strip()
            if abs_p:
                lines.append(f"- {rel}: {abs_p}")
        if len(siblings) > 40:
            lines.append(f"- ... (+{len(siblings) - 40} more files under {skill_dir})")

    lines.extend(
        [
            "",
            "Follow the skill instructions below faithfully for this turn. "
            "If you delegate work to any subagent or Sandcastle worker that must follow this skill, "
            f"pass its explicit absolute path (`{skill_file}`).",
            "",
            "<active_skill_instructions>",
            body,
            "</active_skill_instructions>",
            "",
        ]
    )

    clean_task = str(user_task or "").strip()
    if clean_task:
        lines.append(f"User Request:\n{clean_task}")
    else:
        lines.append(
            f"User invoked `/{skill_name}` directly with no extra arguments. "
            "Begin the skill's workflow cleanly and ask for any required input."
        )
    return "\n".join(lines)


def detect_builtin_skill_collisions(
    builtin_commands: Sequence[str],
    scan_res: SkillScanResult,
) -> List[Dict[str, str]]:
    """Detects any standalone skill name/alias shadowed by a built-in REPL slash command."""
    builtin_set = {str(cmd).strip().lstrip("/").lower() for cmd in builtin_commands if str(cmd).strip()}
    collisions: List[Dict[str, str]] = []
    for entry in scan_res.skills:
        keys = [entry.name, *entry.aliases]
        for key in keys:
            k_low = key.lower()
            if k_low in builtin_set:
                collisions.append(
                    {
                        "command": f"/{k_low}",
                        "skill_name": entry.name,
                        "folder_name": entry.folder_name,
                        "message": (
                            f"Built-in command '/{k_low}' shadows standalone skill "
                            f"'{entry.name}' ({entry.skill_file})."
                        ),
                    }
                )
    return collisions


def suggest_unknown_slash_command(
    raw_cmd: str,
    builtin_commands: Sequence[str],
    scan_res: SkillScanResult,
) -> List[str]:
    """Returns closest built-in command or standalone skill suggestions for unknown `/<cmd>` inputs."""
    cleaned = str(raw_cmd or "").strip().lstrip("/").lower()
    if not cleaned:
        return []
    pool: List[str] = []
    seen: set[str] = set()
    for b in builtin_commands:
        nb = str(b).strip().lstrip("/")
        if nb and nb.lower() not in seen:
            seen.add(nb.lower())
            pool.append(nb)
    for entry in scan_res.skills:
        for cand in (entry.name, *entry.aliases):
            if cand and cand.lower() not in seen:
                seen.add(cand.lower())
                pool.append(cand)
    matches = difflib.get_close_matches(cleaned, [p.lower() for p in pool], n=3, cutoff=0.45)
    low_to_orig = {p.lower(): p for p in pool}
    return [f"/{low_to_orig[m]}" for m in matches if m in low_to_orig]


def resolve_skill_paths(
    skills_or_paths: Optional[Sequence[str | Path]],
    *,
    skills_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, str]]:
    """
    Resolves skill names or explicit filesystem paths to authoritative absolute `SKILL.md` paths
    inside `~/.platodoom/skills/` for subagent & Sandcastle propagation (FS-019 §2.2.4).
    """
    if not skills_or_paths:
        return []
    resolved: List[Dict[str, str]] = []
    seen_paths: set[str] = set()

    for raw_item in skills_or_paths:
        item_str = str(raw_item or "").strip()
        if not item_str:
            continue
        p = Path(item_str).expanduser()
        if p.exists():
            target_file = find_skill_primary_file(p) if p.is_dir() else p
            if target_file is not None and target_file.is_file():
                abs_str = str(target_file.resolve())
                if abs_str not in seen_paths:
                    seen_paths.add(abs_str)
                    parsed, _ = parse_skill_frontmatter_only(target_file)
                    s_name = (parsed or {}).get("name") or target_file.parent.name
                    resolved.append({"name": str(s_name), "skill_file": abs_str})
                continue

        # Treat as standalone skill name (active_skill caller_mode allows both auto and slash-only)
        res = read_standalone_skill(
            item_str,
            caller_mode="active_skill",
            skills_dir=skills_dir,
            env=env,
        )
        if not res.get("ok"):
            raise ValueError(str(res.get("error") or f"Unable to resolve skill '{item_str}'"))
        abs_str = str(res["skill_file"])
        if abs_str not in seen_paths:
            seen_paths.add(abs_str)
            resolved.append({"name": str(res["name"]), "skill_file": abs_str})

    return resolved


def format_propagated_skill_paths_block(resolved_skills: Sequence[Mapping[str, str]]) -> str:
    """Formats explicit absolute `SKILL.md` path directives for downstream subagent/Sandcastle prompts."""
    if not resolved_skills:
        return ""
    lines = [
        "[Active Skill Instructions — Required Reading]",
        "Before acting, read and strictly follow the exact standalone skill instruction file(s) below:",
    ]
    for item in resolved_skills:
        s_name = str(item.get("name") or "skill")
        s_path = str(item.get("skill_file") or "")
        if s_path:
            lines.append(f"- `{s_name}`: `{s_path}`")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI Entrypoint (`platodoom skills` / `python3 -m platodoom.skills`)
# ---------------------------------------------------------------------------

def _build_skills_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="platodoom skills",
        description="Standalone PlatoDoom Agent Skills frontmatter-only discovery CLI (~/.platodoom/skills/).",
    )
    parser.add_argument("--skills-dir", default=None, help="Override standalone skills directory")
    sub = parser.add_subparsers(dest="subcommand")

    p_list = sub.add_parser("list", help="List auto-invocable skills (frontmatter name + description only)")
    p_list.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    p_list.add_argument("--all", action="store_true", dest="include_all", help="Include slash-only skills")

    p_search = sub.add_parser("search", help="Search auto-invocable skills by frontmatter name/description")
    p_search.add_argument("query", nargs="+", help="Search query terms")
    p_search.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    p_search.add_argument("--all", action="store_true", dest="include_all", help="Include slash-only skills")

    p_read = sub.add_parser("read", help="Read full SKILL.md body and list sibling supporting file paths")
    p_read.add_argument("name", help="Skill name or folder alias (e.g. documentation-sufficient?)")
    p_read.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    p_read.add_argument(
        "--allow-manual",
        action="store_true",
        help="Allow reading slash-only (disable-model-invocation: true) skills (user / active-skill mode)",
    )

    p_all = sub.add_parser("all", help="Inspect all standalone skills with auto-invocable vs slash-only status")
    p_all.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_seed = sub.add_parser("seed", help="Copy and normalize all 17 skills into ~/.platodoom/skills/")
    p_seed.add_argument("--source", default=None, help="Source skills directory (default ~/.gemini/antigravity-cli/skills)")
    p_seed.add_argument("--force", action="store_true", help="Overwrite existing skill directories in destination")
    p_seed.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    return parser


def run_skills_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    parser = _build_skills_arg_parser()
    raw_args = list(argv if argv is not None else sys.argv[1:])
    if not raw_args:
        raw_args = ["list"]
    args = parser.parse_args(raw_args)
    cmd = args.subcommand or "list"
    skills_dir = args.skills_dir

    if cmd in ("list", "all"):
        include_all = (cmd == "all") or bool(getattr(args, "include_all", False))
        res = list_discoverable_skills(include_all=include_all, skills_dir=skills_dir, env=env)
        if getattr(args, "as_json", False):
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            if not res["exists"]:
                print(
                    f"[platodoom skills] Standalone skills directory not found: {res['skills_dir']}\n"
                    "Run `platodoom skills seed` to populate `~/.platodoom/skills/`.",
                    file=sys.stderr,
                )
                return 1
            mode_label = "all skills" if include_all else "auto-invocable skills"
            print(f"Standalone PlatoDoom Skills ({res['count']} {mode_label}) — {res['skills_dir']}")
            for item in res["skills"]:
                if include_all:
                    badge = f"[{item['invocation_mode']}]"
                    print(f"  /{item['name']}  {badge}  — {item['description']}")
                else:
                    print(f"  {item['name']}: {item['description']}")
            for warn in res["warnings"]:
                print(f"  [warning] {warn.get('skill_dir')}: {warn.get('error')}", file=sys.stderr)
        return 0 if res["exists"] else 1

    if cmd == "search":
        query_str = " ".join(args.query).strip()
        include_all = bool(getattr(args, "include_all", False))
        res = search_discoverable_skills(query_str, include_all=include_all, skills_dir=skills_dir, env=env)
        if getattr(args, "as_json", False):
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            if not res["exists"]:
                print(
                    f"[platodoom skills] Standalone skills directory not found: {res['skills_dir']}\n"
                    "Run `platodoom skills seed` to populate `~/.platodoom/skills/`.",
                    file=sys.stderr,
                )
                return 1
            if not res["skills"]:
                print(f"No matching skills found for query: {query_str!r}")
            else:
                print(f"Matching skills ({res['count']}) for {query_str!r}:")
                for item in res["skills"]:
                    if include_all:
                        print(f"  /{item['name']}  [{item['invocation_mode']}]  — {item['description']}")
                    else:
                        print(f"  {item['name']}: {item['description']}")
            for warn in res["warnings"]:
                print(f"  [warning] {warn.get('skill_dir')}: {warn.get('error')}", file=sys.stderr)
        return 0 if res["exists"] else 1

    if cmd == "read":
        caller_mode = "user" if bool(getattr(args, "allow_manual", False)) else "agent"
        res = read_standalone_skill(args.name, caller_mode=caller_mode, skills_dir=skills_dir, env=env)
        if getattr(args, "as_json", False):
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res.get("ok") else 1
        if not res.get("ok"):
            print(f"[platodoom skills] {res.get('error')}", file=sys.stderr)
            return 1
        print(f"# Skill: {res['name']}")
        print(f"Path: {res['skill_file']}")
        print(f"Mode: {res['invocation_mode']}")
        if res.get("sibling_files"):
            print("Sibling Files:")
            for sib in res["sibling_files"]:
                print(f"  - {sib['relative_path']}: {sib['absolute_path']}")
        print("")
        print(res["body"])
        return 0

    if cmd == "seed":
        res = seed_standalone_skills(
            source_dir=getattr(args, "source", None),
            dest_dir=skills_dir,
            force=bool(getattr(args, "force", False)),
            env=env,
        )
        if getattr(args, "as_json", False):
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            if not res.get("ok"):
                print(f"[platodoom skills seed] Error: {res.get('error')}", file=sys.stderr)
                return 1
            print(
                f"Seeded {res['total_skills']} standalone PlatoDoom skills into {res['dest_dir']} "
                f"({res['auto_invocable_count']} auto-invocable, {res['slash_only_count']} slash-only; "
                f"copied={len(res['copied'])}, skipped={len(res['skipped'])}, normalized={len(res['normalized'])})."
            )
            for warn in res.get("warnings") or []:
                print(f"  [warning] {warn.get('skill_dir')}: {warn.get('error')}", file=sys.stderr)
        return 0 if res.get("ok") else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(run_skills_cli())
