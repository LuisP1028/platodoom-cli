"""Operator-owned `QUALITY.md` contract parser, safe provisioning, and immutability verifier.

Single Source of Truth for `STARTER_QUALITY_MD` (re-imported by `project_bootstrap.py`).
Autonomous agents MUST read and satisfy `QUALITY.md` and MUST NEVER modify, weaken, or
delete it.
"""

from __future__ import annotations

import hashlib
import os
import posixpath
import re
import stat
from pathlib import Path
from typing import Any, Dict, Optional

from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.rsi.fs_utils import write_atomic
from platodoom.rsi.git_gh import exec_cmd


class QualityContractError(RuntimeError):
    """Raised when `QUALITY.md` cannot be resolved, read, or safely anchored."""

    def __init__(
        self,
        message: str,
        *,
        quality_path: Optional[str] = None,
        code: str = "QUALITY_CONTRACT_ERROR",
    ) -> None:
        super().__init__(message)
        self.quality_path = quality_path
        self.code = code


class QualityContractTamperedError(QualityContractError):
    """Fail-fast error raised when any autonomous agent modifies, replaces, or deletes `QUALITY.md`."""

    def __init__(
        self,
        message: str,
        *,
        quality_path: Optional[str] = None,
        expected_sha256: Optional[str] = None,
        actual_sha256: Optional[str] = None,
    ) -> None:
        super().__init__(message, quality_path=quality_path, code="QUALITY_CONTRACT_TAMPERED")
        self.expected_sha256 = expected_sha256
        self.actual_sha256 = actual_sha256


STARTER_QUALITY_MD = """# Repository Quality Contract (`QUALITY.md`)

> Operator-owned quality contract for this repository.
> Autonomous coding and testing agents MUST read and satisfy these standards,
> and MUST NEVER modify, weaken, or delete this file.

## 1. Project Profile

- **Quality Tier:** production
  <!-- Allowed values: `production` (default full rigor) | `prototype` (exploratory build off main; relaxes deep refactoring and broad unit-test coverage while preserving live proof and non-stubbed behavior). -->
- **Verify Commands:**
  - **Build / Check:** <none configured>
  - **Tests:** <none configured>
  - **Live Entrypoint:** <none configured>

## 2. Judge Verdict Rules (Read-Only)

- Evaluate every applicable dimension independently using discrete categorical verdicts:
  `PASS`, `BLOCK`, or `INSUFFICIENT_EVIDENCE` (use `NOT_APPLICABLE` only when an optional check genuinely does not apply).
- Never average or blend independent dimensions into a single numeric score.
- Any real defect on any applicable dimension results in a `BLOCK`.
- Always cite concrete observed evidence and rationale before stating each verdict.
- **`PASS`:** Live verification and artifact inspection confirm the standard is met.
- **`BLOCK`:** Real defect or shortcut detected; requires exact **location**, **observed failure & user impact**, and **concrete required fix**.
- **`INSUFFICIENT_EVIDENCE`:** Missing live proof, runtime telemetry, or test output; never wave through as `PASS`.
- **No Shortcuts (Automatic `BLOCK`):** Weakening or deleting tests, silencing errors, fabricating outputs, stubbing controls, editing `QUALITY.md`, or bypassing verification.

## 3. Universal Quality Standards

1. **End-to-End Functionality & Scope:**
   Deliver every requested capability completely; zero stubbed controls, dead interactions,
   fake data pretending to work, or out-of-scope edits and scratch artifacts.
2. **Live Proof & Real-World States:**
   Compiling or static code reading is not proof; verify live against the current build across
   primary flows, empty states, loading/in-progress states, invalid inputs, error states, and
   reload/repeat persistence with zero uncaught or swallowed errors.
3. **Interaction, Clarity & Craft:**
   Across whatever interface this repository exposes, make primary purpose and main actions
   immediately clear without guessing; ensure errors explain what failed and how to recover;
   guard destructive actions with confirmation or undo; deliver cohesive, intentional craft
   rather than generic boilerplate.
4. **Performance, Safety & Resource Hygiene:**
   Operate smoothly within host and runtime budgets; validate untrusted boundaries; never leak
   secrets in code, logs, or errors; leave zero lingering processes, memory leaks, or corrupt state.
5. **Engineering & Test Integrity** *(full rigor in `production`; relaxed in `prototype`)*:
   Fix root causes rather than band-aid hacks, match repository conventions, remove dead code
   and unused abstractions, and verify changes through public interfaces with real behavioral
   tests that fail when logic breaks.
6. **Domain Craft On Demand:**
   Use `platodoom afk tools` to discover and consult relevant domain skills or verification tools
   matching what this repository actually builds rather than relying on static genre checklists.

## 4. Project Direction & Extra Requirements (Operator-Managed)

- **Visual / Product Direction:** <unspecified>
- **References / Inspiration:** <none>
- **Explicit Exclusions:** <none>
- **Additional Non-Negotiables:** <none>
"""

_PLACEHOLDER_RE = re.compile(r"^<(?:none|none\s+configured|unspecified|tbd|n/a)>$", re.IGNORECASE)
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")


def _normalize_contract_value(raw: Any) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    cleaned = _HTML_COMMENT_RE.sub("", raw).strip()
    if not cleaned:
        return None
    if cleaned.startswith("`") and cleaned.endswith("`") and len(cleaned) >= 2:
        cleaned = cleaned[1:-1].strip()
    if not cleaned or _PLACEHOLDER_RE.match(cleaned):
        return None
    return cleaned


def _extract_bullet_field(markdown_text: str, label_pattern: str) -> Optional[str]:
    pattern = re.compile(rf"^\s*[-*]\s*\*\*{label_pattern}:?\*\*:?\s*(.*)$", re.IGNORECASE | re.MULTILINE)
    m = pattern.search(markdown_text)
    if not m:
        return None
    return _normalize_contract_value(m.group(1))


def _normalize_quality_rel_path(raw_rel_path: Optional[str]) -> str:
    candidate = raw_rel_path.strip() if isinstance(raw_rel_path, str) and raw_rel_path.strip() else "QUALITY.md"
    if "\0" in candidate or os.path.isabs(candidate) or candidate.startswith("/"):
        raise QualityContractError(
            f"Invalid quality_rel_path '{candidate}': must be a safe repository-relative path",
            code="INVALID_QUALITY_PATH",
        )
    normalized = posixpath.normpath(candidate.replace("\\", "/"))
    if (
        not normalized
        or normalized in (".", "..")
        or normalized.startswith("../")
        or "/../" in normalized
    ):
        raise QualityContractError(
            f"Invalid quality_rel_path '{candidate}': path traversal is forbidden",
            code="INVALID_QUALITY_PATH",
        )
    return normalized


def _sha256_hex(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def parse_quality_contract(markdown_text: str) -> Dict[str, Any]:
    """Parses an operator-owned or starter `QUALITY.md` strictly read-only without mutating it."""
    text = markdown_text if isinstance(markdown_text, str) else ""
    lines = text.splitlines()
    line_count = len(lines)

    raw_tier = _extract_bullet_field(text, r"Quality\s+Tier")
    quality_tier = "production"
    if raw_tier:
        low = raw_tier.lower()
        if low.startswith("prototype"):
            quality_tier = "prototype"
        elif low.startswith("production"):
            quality_tier = "production"

    verify_commands = {
        "build_check": _extract_bullet_field(text, r"Build\s*/\s*Check"),
        "tests": _extract_bullet_field(text, r"Tests"),
        "live_entrypoint": _extract_bullet_field(text, r"Live\s+Entrypoint"),
    }

    direction = {
        "visual_product_direction": _extract_bullet_field(text, r"Visual\s*/\s*Product\s+Direction"),
        "references": _extract_bullet_field(text, r"References\s*/\s*Inspiration"),
        "exclusions": _extract_bullet_field(text, r"Explicit\s+Exclusions"),
        "additional_non_negotiables": _extract_bullet_field(text, r"Additional\s+Non-Negotiables"),
    }
    has_custom_direction = any(bool(v) for v in direction.values())

    return {
        "quality_tier": quality_tier,
        "verify_commands": verify_commands,
        "direction": direction,
        "line_count": line_count,
        "has_custom_direction": has_custom_direction,
    }


def _assert_regular_file_inside_worktree(abs_worktree: Path, abs_file: Path) -> Dict[str, Any]:
    try:
        st = os.lstat(abs_file)
    except FileNotFoundError:
        return {"exists": False, "stat": None}
    except OSError as exc:
        raise QualityContractError(
            f"Failed inspecting QUALITY.md at '{abs_file}': {exc}",
            quality_path=str(abs_file),
            code="QUALITY_UNREADABLE",
        ) from exc

    if stat.S_ISDIR(st.st_mode):
        raise QualityContractError(
            f"QUALITY.md path '{abs_file}' is a directory, expected a regular file",
            quality_path=str(abs_file),
            code="QUALITY_NOT_FILE",
        )
    if stat.S_ISLNK(st.st_mode):
        try:
            real_target = os.path.realpath(abs_file)
            real_wt = os.path.realpath(abs_worktree)
            if not os.path.isfile(real_target):
                raise QualityContractError(
                    f"QUALITY.md symlink at '{abs_file}' does not resolve to a regular file",
                    quality_path=str(abs_file),
                    code="QUALITY_SYMLINK_BROKEN",
                )
        except QualityContractError:
            raise
        except OSError as exc:
            raise QualityContractError(
                f"QUALITY.md symlink at '{abs_file}' is broken or unreadable: {exc}",
                quality_path=str(abs_file),
                code="QUALITY_SYMLINK_BROKEN",
            ) from exc
        if real_target != real_wt and not real_target.startswith(f"{real_wt}{os.sep}"):
            raise QualityContractError(
                f"QUALITY.md symlink at '{abs_file}' escapes worktree root '{real_wt}'",
                quality_path=str(abs_file),
                code="QUALITY_SYMLINK_ESCAPE",
            )
    elif not stat.S_ISREG(st.st_mode):
        raise QualityContractError(
            f"QUALITY.md path '{abs_file}' is not a regular file",
            quality_path=str(abs_file),
            code="QUALITY_NOT_FILE",
        )
    return {"exists": True, "stat": st}


def ensure_repo_quality_contract(
    worktree_path: Path | str,
    quality_rel_path: str = "QUALITY.md",
    logger: Any = None,
) -> Dict[str, Any]:
    """Anchors `QUALITY.md` inside the turn worktree strictly read-only when present.

    If absent, writes `STARTER_QUALITY_MD` and commits ONLY `quality_rel_path` onto the
    isolated turn branch so subsequent `git reset --hard` preserves it.
    """
    if not isinstance(worktree_path, (str, Path)) or not str(worktree_path).strip():
        raise QualityContractError("ensure_repo_quality_contract requires worktree_path", code="INVALID_WORKTREE")
    abs_wt = Path(worktree_path).expanduser().resolve()
    clean_rel = _normalize_quality_rel_path(quality_rel_path)
    abs_quality = (abs_wt / clean_rel).resolve()

    if abs_quality != abs_wt and not str(abs_quality).startswith(f"{abs_wt}{os.sep}"):
        raise QualityContractError(
            f"quality_rel_path '{clean_rel}' resolves outside worktree '{abs_wt}'",
            quality_path=str(abs_quality),
            code="INVALID_QUALITY_PATH",
        )

    probe = _assert_regular_file_inside_worktree(abs_wt, abs_quality)
    provisioned = False
    if probe["exists"]:
        try:
            raw_bytes = abs_quality.read_bytes()
            raw_text = raw_bytes.decode("utf-8")
        except OSError as exc:
            raise QualityContractError(
                f"Failed reading QUALITY.md at '{abs_quality}': {exc}",
                quality_path=str(abs_quality),
                code="QUALITY_UNREADABLE",
            ) from exc
    else:
        raw_text = STARTER_QUALITY_MD
        raw_bytes = raw_text.encode("utf-8")
        abs_quality.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(abs_quality, raw_text, mode=0o644)
        add_res = exec_cmd(["git", "add", "--", clean_rel], cwd=str(abs_wt), timeout_sec=10.0)
        if add_res.get("code") == 0:
            # Ensure git author exists in isolated repos
            for k, v in (("user.name", "PlatoDoom AFK Factory"), ("user.email", "afk-factory@local.invalid")):
                chk = exec_cmd(["git", "config", "--get", k], cwd=str(abs_wt), timeout_sec=5.0)
                if chk.get("code") != 0 or not str(chk.get("stdout") or "").strip():
                    exec_cmd(["git", "config", k, v], cwd=str(abs_wt), timeout_sec=5.0)
            cm_res = exec_cmd(
                ["git", "commit", "-m", f"chore(afk): provision starter {clean_rel}", "--", clean_rel],
                cwd=str(abs_wt),
                timeout_sec=15.0,
            )
            if cm_res.get("code") != 0 and logger is not None and hasattr(logger, "warn"):
                logger.warn(f"[quality] starter commit returned non-zero: {cm_res.get('stderr')}")
        provisioned = True

    sha = _sha256_hex(raw_bytes)
    anchor_sha = git_resolve_ref_sha(abs_wt, "HEAD") or ""
    parsed = parse_quality_contract(raw_text)
    if logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[quality] Anchored {clean_rel} (provisioned={provisioned}, tier={parsed['quality_tier']}, "
            f"sha256={sha[:12]}, anchor_sha={anchor_sha[:12]})"
        )

    return {
        "quality_path": str(abs_quality),
        "quality_rel_path": clean_rel,
        "provisioned": provisioned,
        "sha256": sha,
        "quality_anchor_sha": anchor_sha,
        "parsed": parsed,
        "raw_text": raw_text,
    }


def verify_quality_contract_immutable(
    worktree_path: Path | str,
    expected_sha256: str,
    quality_rel_path: str = "QUALITY.md",
) -> Dict[str, Any]:
    """Verifies `QUALITY.md` has not been modified, replaced, symlink-swapped, or deleted."""
    abs_wt = Path(worktree_path).expanduser().resolve()
    clean_rel = _normalize_quality_rel_path(quality_rel_path)
    abs_quality = (abs_wt / clean_rel).resolve()

    probe = _assert_regular_file_inside_worktree(abs_wt, abs_quality)
    if not probe["exists"]:
        raise QualityContractTamperedError(
            f"Operator-owned {clean_rel} was deleted during autonomous execution!",
            quality_path=str(abs_quality),
            expected_sha256=expected_sha256,
            actual_sha256=None,
        )

    actual_sha = _sha256_hex(abs_quality.read_bytes())
    if actual_sha != expected_sha256:
        raise QualityContractTamperedError(
            f"Operator-owned {clean_rel} was modified (expected sha256={expected_sha256[:12]}, "
            f"actual={actual_sha[:12]}). Agents MUST NEVER edit QUALITY.md.",
            quality_path=str(abs_quality),
            expected_sha256=expected_sha256,
            actual_sha256=actual_sha,
        )

    st_res = exec_cmd(["git", "status", "--porcelain", "--", clean_rel], cwd=str(abs_wt), timeout_sec=8.0)
    porcelain = str(st_res.get("stdout") or "").strip()
    if porcelain:
        raise QualityContractTamperedError(
            f"Operator-owned {clean_rel} has dirty git status ({porcelain!r}); agents MUST NEVER touch QUALITY.md.",
            quality_path=str(abs_quality),
            expected_sha256=expected_sha256,
            actual_sha256=actual_sha,
        )

    return {"intact": True, "sha256": actual_sha, "quality_rel_path": clean_rel}
