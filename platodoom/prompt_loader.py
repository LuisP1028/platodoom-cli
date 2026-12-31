"""
Dynamic 12-Prompt Markdown Loader & Authoring-Invariant Linter for PLATODOOM // FILMS.

Pure Python stdlib Layer 0 leaf module (zero internal `platodoom.*` imports, < 5 ms cold import).
Loads canonical `.md` prompts directly from `<active_runtime_root>/platodoom/films_prompts/`
as raw UTF-8 text on every invocation with zero inline fallbacks and fail-fast
`PromptFileMissingError` (`PROMPT_FILE_MISSING`) diagnostics.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

PROMPT_FILE_MISSING_CODE: str = "PROMPT_FILE_MISSING"

CANONICAL_DIRECTOR_PROMPTS: Tuple[str, ...] = (
    "00_scene_marker.md",
    "01_screenwriter.md",
    "02_entity_finder.md",
    "04_shot_director.md",
    "05a_subject_visual_brief.md",
    "05b_setting_visual_brief.md",
    "05c_asset_visual_brief.md",
)

CANONICAL_COMPILER_PROMPTS: Tuple[str, ...] = (
    "minimax_h3_ref2va.md",
    "qwen_image_2_1_t2i.md",
    "qwen_image_2_1_edit.md",
    "character_swap_true_replace.md",
    "character_swap_refiner.md",
)

CANONICAL_FILMS_PROMPTS: Tuple[str, ...] = (
    CANONICAL_DIRECTOR_PROMPTS + CANONICAL_COMPILER_PROMPTS
)

_CANONICAL_SET: frozenset[str] = frozenset(CANONICAL_FILMS_PROMPTS)

_YAML_FRONTMATTER_RE: re.Pattern[str] = re.compile(r"\A---[ \t]*(?:\r?\n|\Z)")

_INVARIANT_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str]], ...] = (
    (
        "forbidden_examples",
        "Prompt must not contain example/sample list phrases ('such as', 'for example', 'e.g.', 'i.e.').",
        re.compile(r"\b(?:such as|for example|e\.g\.|i\.e\.)", re.IGNORECASE),
    ),
    (
        "prohibitive_negative",
        "Prompt must use strictly affirmative phrasing without prohibitive negative directives.",
        re.compile(
            r"\b(?:do not|don't|never|avoid|must not|should not|forbid|prohibit)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "stopwatch_guessing",
        "Prompt must not include stopwatch or speaking-rate arithmetic heuristics.",
        re.compile(
            r"\b(?:words per second|seconds per word|syllables per second|wpm)\b",
            re.IGNORECASE,
        ),
    ),
)


class PromptFileMissingError(RuntimeError):
    """Fail-fast error raised whenever a required externalized `.md` prompt is missing or invalid."""

    code: str = PROMPT_FILE_MISSING_CODE
    status_code: int = 500

    def __init__(
        self,
        *,
        filename: str,
        resolved_path: str,
        reason: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.code = PROMPT_FILE_MISSING_CODE
        self.status_code = 500
        self.filename = str(filename)
        self.resolved_path = str(resolved_path)
        self.reason = str(reason)
        self.details: Dict[str, Any] = dict(details or {})
        self.details.setdefault("filename", self.filename)
        self.details.setdefault("resolved_path", self.resolved_path)
        self.details.setdefault("reason", self.reason)
        message = (
            f"[{self.code}] Externalized prompt '{self.filename}' could not be loaded "
            f"from '{self.resolved_path}': {self.reason}"
        )
        super().__init__(message)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "code": self.code,
            "status_code": self.status_code,
            "filename": self.filename,
            "resolved_path": self.resolved_path,
            "reason": self.reason,
            "message": str(self),
            "details": dict(self.details),
        }


def resolve_active_runtime_root(
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """
    Resolves the active runtime root containing `platodoom/films_prompts/`.
    Precedence: explicit `runtime_root` -> `PLATODOOM_RUNTIME_ROOT` -> package root.
    """
    if runtime_root is not None and str(runtime_root).strip():
        return Path(str(runtime_root).strip()).expanduser().resolve()
    eff_env = env if env is not None else os.environ
    env_root = str(eff_env.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
    if env_root:
        return Path(env_root).expanduser().resolve()
    return Path(__file__).resolve().parent.parent


def resolve_films_prompts_dir(
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Returns `<active_runtime_root>/platodoom/films_prompts`."""
    return resolve_active_runtime_root(runtime_root=runtime_root, env=env) / "platodoom" / "films_prompts"


def normalize_prompt_filename(
    name: str,
    *,
    require_canonical: bool = False,
) -> str:
    """
    Validates and normalizes a prompt filename (accepting bare stem or `.md`).
    Rejects empty strings, null bytes, path separators, traversal (`..`), and non-`.md` extensions.
    """
    raw = str(name or "").strip()
    if not raw:
        raise PromptFileMissingError(
            filename=raw,
            resolved_path="",
            reason="Prompt filename must be a non-empty string.",
        )
    if "\x00" in raw or "/" in raw or "\\" in raw or ".." in raw or raw.startswith("."):
        raise PromptFileMissingError(
            filename=raw,
            resolved_path=raw,
            reason="Prompt filename must be a plain basename with no path separators or traversal.",
        )
    if raw.lower().endswith(".md"):
        normalized = raw
    elif "." in raw:
        raise PromptFileMissingError(
            filename=raw,
            resolved_path=raw,
            reason="Prompt filename must use the '.md' extension.",
        )
    else:
        normalized = f"{raw}.md"

    if require_canonical and normalized not in _CANONICAL_SET:
        raise PromptFileMissingError(
            filename=normalized,
            resolved_path=normalized,
            reason=f"Prompt '{normalized}' is not in CANONICAL_FILMS_PROMPTS ({len(CANONICAL_FILMS_PROMPTS)} files).",
        )
    return normalized


def load_prompt(
    name: str,
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    require_canonical: bool = False,
) -> str:
    """
    Loads a raw UTF-8 Markdown prompt directly from `<active_runtime_root>/platodoom/films_prompts/<name>`.
    Never caches stale file contents and never falls back to hardcoded inline prompt strings.
    """
    prompts_dir = resolve_films_prompts_dir(runtime_root=runtime_root, env=env)
    prompts_dir_resolved = prompts_dir.resolve()

    try:
        filename = normalize_prompt_filename(name, require_canonical=require_canonical)
    except PromptFileMissingError as exc:
        if not exc.resolved_path or exc.resolved_path == str(name or "").strip():
            raise PromptFileMissingError(
                filename=exc.filename or str(name or ""),
                resolved_path=str(prompts_dir_resolved / str(name or "").strip()),
                reason=exc.reason,
            ) from None
        raise

    raw_target = prompts_dir_resolved / filename
    try:
        resolved_target = raw_target.resolve()
    except OSError as exc:
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(raw_target),
            reason=f"Failed to resolve prompt path: {exc}",
        ) from exc

    if resolved_target.parent != prompts_dir_resolved:
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason="Resolved prompt path escapes the active films_prompts directory.",
        )

    if not resolved_target.exists():
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason="Prompt file does not exist on disk.",
        )
    if not resolved_target.is_file():
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason="Resolved prompt path is not a regular file.",
        )

    try:
        raw_text = resolved_target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason=f"Failed to read UTF-8 prompt file: {exc}",
        ) from exc

    if not raw_text or not raw_text.strip():
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason="Prompt file is empty or whitespace-only.",
        )

    if _YAML_FRONTMATTER_RE.match(raw_text):
        raise PromptFileMissingError(
            filename=filename,
            resolved_path=str(resolved_target),
            reason="Externalized prompt files must be raw Markdown with zero YAML frontmatter.",
        )

    return raw_text.rstrip("\r\n")


load_films_prompt = load_prompt


def load_all_films_prompts(
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Loads all 12 canonical prompts from disk, failing fast on the first missing or invalid file."""
    loaded: Dict[str, str] = {}
    for filename in CANONICAL_FILMS_PROMPTS:
        loaded[filename] = load_prompt(
            filename,
            runtime_root=runtime_root,
            env=env,
            require_canonical=True,
        )
    return loaded


def verify_all_films_prompts_present(
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Verifies all 12 canonical `.md` prompts exist and load cleanly from the active runtime root."""
    prompts_dir = resolve_films_prompts_dir(runtime_root=runtime_root, env=env).resolve()
    present: List[str] = []
    missing: List[Dict[str, str]] = []
    for filename in CANONICAL_FILMS_PROMPTS:
        try:
            load_prompt(
                filename,
                runtime_root=runtime_root,
                env=env,
                require_canonical=True,
            )
            present.append(filename)
        except PromptFileMissingError as exc:
            missing.append(
                {
                    "filename": exc.filename,
                    "resolved_path": exc.resolved_path,
                    "reason": exc.reason,
                }
            )
    return {
        "ok": len(missing) == 0 and len(present) == len(CANONICAL_FILMS_PROMPTS),
        "prompts_dir": str(prompts_dir),
        "present": present,
        "missing": missing,
        "count": len(present),
        "expected_count": len(CANONICAL_FILMS_PROMPTS),
    }


def audit_prompt_invariants(
    text: str,
    *,
    filename: str = "",
) -> List[Dict[str, str]]:
    """
    Deterministic linter checking all 4 universal prompt authoring invariants:
      - Non-empty UTF-8 Markdown with zero YAML frontmatter
      - Zero example / sample lists (`such as`, `for example`, `e.g.`, `i.e.`)
      - Strictly affirmative phrasing (zero prohibitive negatives)
      - Zero stopwatch / speaking-rate guessing heuristics
    Returns an empty list when clean.
    """
    violations: List[Dict[str, str]] = []
    raw = str(text or "")
    if not raw.strip():
        violations.append(
            {
                "filename": str(filename),
                "rule": "empty_prompt",
                "match": "",
                "message": "Prompt must be non-empty UTF-8 text.",
            }
        )
        return violations

    if _YAML_FRONTMATTER_RE.match(raw):
        violations.append(
            {
                "filename": str(filename),
                "rule": "yaml_frontmatter",
                "match": "---",
                "message": "Prompt must not begin with YAML frontmatter.",
            }
        )

    for rule_name, message, pattern in _INVARIANT_PATTERNS:
        for match in pattern.finditer(raw):
            violations.append(
                {
                    "filename": str(filename),
                    "rule": rule_name,
                    "match": match.group(0),
                    "message": message,
                }
            )

    return violations


__all__ = [
    "PROMPT_FILE_MISSING_CODE",
    "CANONICAL_DIRECTOR_PROMPTS",
    "CANONICAL_COMPILER_PROMPTS",
    "CANONICAL_FILMS_PROMPTS",
    "PromptFileMissingError",
    "resolve_active_runtime_root",
    "resolve_films_prompts_dir",
    "normalize_prompt_filename",
    "load_prompt",
    "load_films_prompt",
    "load_all_films_prompts",
    "verify_all_films_prompts_present",
    "audit_prompt_invariants",
]
