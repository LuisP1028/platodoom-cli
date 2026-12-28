"""Step 2 Independent 10-Scorer dual-lane worker pool, validation retry, and score-index builder."""

from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Deque, Dict, List, Literal, Mapping, Optional, Sequence, Tuple, TypedDict

from platodoom.rsi.agy_runner import (
    AgyExecutionError,
    archive_and_clean_rsi_conversation,
    infer_quota_bucket,
    run_agy_stream_json,
)
from platodoom.rsi.budget import prepare_joint_budgeted_payload
from platodoom.rsi.config import (
    RSI_INTERNAL_PROMPT_MARKER,
    SCORERS,
    SINGLE_CHAT_SCORER_MODEL,
    RsiPaths,
    ScorerSpec,
    build_combined_scorer_json_schema,
    build_combined_scorer_schema_object,
    build_scorer_json_schema,
    build_scorer_schema_object,
    format_scorer_model_label,
    map_label_to_verdict,
    resolve_prompt_asset_path,
    resolve_rsi_paths,
)
from platodoom.rsi.fs_utils import (
    ensure_dir_cached,
    file_exists,
    parse_frontmatter,
    read_json_safe,
    write_atomic,
    write_atomic_json,
)
from platodoom.rsi.omp_runner import (
    ColabEndpointManager,
    ColabModelMismatchError,
    EndpointContext,
    EndpointUnreachableError,
    TerminalColdBootError,
    resolve_gpu_concurrency,
    run_omp_rsi_turn,
)
from platodoom.rsi.secret_guard import SecretRedactionError, assert_no_unredacted_secrets
from platodoom.rsi.state import (
    append_unreviewed_failures,
    commit_scored_sessions,
    dequeue_resume_sessions,
    enqueue_resume_sessions,
    record_provider_cooldown,
    register_rsi_internal_id,
)
from scripts.omp_qwen_adapter import OMP_READ_ONLY_AUDIT_TOOLS

GLOBAL_DEADLINE_GUARD_SEC = 15.0
QUOTA_WAIT_BUFFER_SEC = 15.0
DEFAULT_QUOTA_FALLBACK_WAIT_SEC = 15 * 60.0
SCORE_INDEX_FLUSH_INTERVAL_SEC = 2.0
OMP_SCORER_TOOLS: Tuple[str, ...] = OMP_READ_ONLY_AUDIT_TOOLS

_PLACEHOLDER_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")
_RETURN_JSON_SECTION_RE = re.compile(r"\n3\.\s+\*\*Return Structured JSON Verdict", re.IGNORECASE)
_FENCED_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_SANITIZE_SEG_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _verify_outbound_payload_clean(
    prompt_text: str,
    filtered_path: Optional[str],
    diff_path: Optional[str],
    *,
    label: str,
) -> None:
    """Fail-fast outbound secret canary gate covering prompt, filtered trace, and diff."""
    assert_no_unredacted_secrets(prompt_text, artifact_label=f"outbound_scorer_prompt:{label}")
    for art_kind, path_str in (
        ("outbound_filtered_trace", filtered_path),
        ("outbound_diff", diff_path),
    ):
        if isinstance(path_str, str) and path_str.strip():
            p = Path(path_str)
            if p.is_file():
                assert_no_unredacted_secrets(
                    p.read_text(encoding="utf-8", errors="replace"),
                    artifact_label=f"{art_kind}:{label}",
                )


class ScorerOutputValidationError(ValueError):
    """Raised when a scorer response fails JSON structure or semantic rubric validation."""


@dataclass(frozen=True)
class ScorerTemplate:
    spec: ScorerSpec
    prompt_path: Path
    template_body: str
    json_schema_obj: Dict[str, Any]
    json_schema: str


class ValidatedVerdict(TypedDict):
    label: str
    score: Optional[float]
    status: Literal["PASS", "FAIL", "NOT_APPLICABLE"]
    summary: str
    implicated_files: List[str]
    evidence: List[Dict[str, str]]


class ScoreIndex(TypedDict, total=False):
    run_id: str
    mode: str
    no_watermark: bool
    created_at: str
    scored_at: str
    session_count: int
    quota_paused: Optional[Dict[str, Any]]
    endpoint_paused: Optional[Dict[str, Any]]
    harness_versions: Dict[str, Any]
    scorer_summary: Dict[str, Dict[str, Any]]
    entries: List[Dict[str, Any]]


@dataclass
class _ScorerTask:
    session: Dict[str, Any]
    spec: ScorerSpec
    tpl: ScorerTemplate
    session_score_dir: Path
    json_path: Path
    md_path: Path
    err_path: Path


@dataclass
class _SessionGroup:
    session: Dict[str, Any]
    tasks: List[_ScorerTask]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _sanitize_seg(raw: str) -> str:
    cleaned = _SANITIZE_SEG_RE.sub("_", str(raw or "unknown")).strip("_")
    return (cleaned or "unknown")[:120]


def load_scorer_templates(paths: Optional[RsiPaths] = None) -> Dict[str, ScorerTemplate]:
    """
    Loads all 10 bundled scorer rubrics (`platodoom/rsi/prompts/scorers/*.md`, with fallback to
    `mycastle_repo/scorers/*.md` if overridden), validates structural frontmatter (`name`, `mode`)
    and the mandatory `<!-- RSI_INTERNAL_AGENT:` marker.
    """
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    templates: Dict[str, ScorerTemplate] = {}

    for spec in SCORERS:
        prompt_path = resolve_prompt_asset_path(spec.prompt_rel_path, eff_paths)
        if not file_exists(prompt_path):
            raise FileNotFoundError(f"Missing scorer prompt file for {spec.name}: {prompt_path}")

        raw_md = prompt_path.read_text(encoding="utf-8")
        parsed = parse_frontmatter(raw_md)
        if not parsed.get("valid"):
            raise ValueError(
                f"Invalid YAML frontmatter in {prompt_path}: {parsed.get('error') or 'parse failure'}"
            )
        fields = parsed.get("fields") or {}
        if str(fields.get("name") or "").strip() != spec.name:
            raise ValueError(
                f"Scorer frontmatter name mismatch in {prompt_path}: "
                f"expected '{spec.name}', got '{fields.get('name') or ''}'"
            )
        if str(fields.get("mode") or "").strip() != spec.mode:
            raise ValueError(
                f"Scorer frontmatter mode mismatch in {prompt_path}: "
                f"expected '{spec.mode}', got '{fields.get('mode') or ''}'"
            )

        body_raw = str(parsed.get("body") or "")
        template_body = re.sub(r"^\r?\n", "", body_raw, count=1)
        if RSI_INTERNAL_PROMPT_MARKER not in template_body:
            raise ValueError(
                f"Scorer prompt {prompt_path} is missing mandatory '{RSI_INTERNAL_PROMPT_MARKER}' marker"
            )

        schema_obj = build_scorer_schema_object(spec)
        schema_str = build_scorer_json_schema(spec)
        templates[spec.name] = ScorerTemplate(
            spec=spec,
            prompt_path=prompt_path,
            template_body=template_body,
            json_schema_obj=schema_obj,
            json_schema=schema_str,
        )

    return templates


def render_scorer_prompt(
    tpl: ScorerTemplate,
    run_id: str,
    session: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> str:
    """Deterministic placeholder substitution for scorer rubrics (FS-011 filtered trace aware)."""
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    ov = overrides or {}
    raw_skills = session.get("loaded_skills")
    loaded_skills_str = (
        ", ".join(str(s) for s in raw_skills if s)
        if isinstance(raw_skills, list) and raw_skills
        else "none"
    )
    eff_filtered = ov.get("effective_filtered_path") if "effective_filtered_path" in ov else session.get("filtered_path")
    eff_diff = ov.get("effective_diff_path") if "effective_diff_path" in ov else session.get("diff_path")
    if eff_filtered:
        tp_val = str(eff_filtered)
        full_val = "none"
        sc_log_val = "none"
    else:
        tp_val = str(session.get("transcript_path") or "none")
        full_val = str(session.get("transcript_full_path") or "none")
        sc_log_val = str(session.get("sandcastle_log_path") or "none")

    skills_repo_str = (
        str(eff_paths.skills_repo)
        if file_exists(eff_paths.skills_repo)
        else str(eff_paths.platodoom_skills_dir)
    )
    mycastle_repo_str = (
        str(eff_paths.mycastle_repo)
        if file_exists(eff_paths.mycastle_repo)
        else str(eff_paths.platodoom_skills_dir)
    )

    replacements: Dict[str, str] = {
        "RUN_ID": str(run_id),
        "SESSION_ID": str(session.get("session_id") or ""),
        "TRANSCRIPT_PATH": tp_val,
        "TRANSCRIPT_FULL_PATH": full_val,
        "SANDCASTLE_LOG_PATH": sc_log_val,
        "DIFF_PATH": str(eff_diff or "none"),
        "WORKSPACE_PATH": str(session.get("workspace_path") or "none"),
        "LOADED_SKILLS": loaded_skills_str,
        "SANDCASTLE_AGENT_FILE": str(session.get("sandcastle_agent_file") or "none"),
        "SKILLS_REPO": skills_repo_str,
        "MYCASTLE_REPO": mycastle_repo_str,
    }
    return _PLACEHOLDER_RE.sub(
        lambda m: replacements[m.group(1)] if m.group(1) in replacements else m.group(0),
        tpl.template_body,
    )


def _extract_scorer_rubric_from_rendered(rendered: str) -> str:
    idx = rendered.find("## Workflow")
    section = rendered[idx + len("## Workflow") :].strip() if idx >= 0 else rendered.strip()
    m = _RETURN_JSON_SECTION_RE.search(section)
    if m:
        section = section[: m.start()].strip()
    return section


def render_combined_session_scorer_prompt(
    tasks_for_session: Sequence[Any],
    run_id: str,
    session: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Builds the exact anti-halo 1-filtered-file -> 1-scorer-chat combined prompt from the bundled
    `scorers/*.md` templates (exact FS-011 parity).
    """
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    ov = overrides or {}
    pairs: List[Tuple[ScorerSpec, ScorerTemplate]] = []
    for item in tasks_for_session:
        if isinstance(item, tuple) and len(item) == 2:
            pairs.append((item[0], item[1]))
        elif isinstance(item, _ScorerTask):
            pairs.append((item.spec, item.tpl))
        elif isinstance(item, Mapping):
            pairs.append((item["spec"], item["tpl"]))
        else:
            pairs.append((item.spec, item.tpl))

    raw_skills = session.get("loaded_skills")
    loaded_skills_str = (
        ", ".join(str(s) for s in raw_skills if s)
        if isinstance(raw_skills, list) and raw_skills
        else "none"
    )
    needs_repo_paths = any(
        spec.name in ("skill-attribution-scorer", "code-quality-scorer") for spec, _ in pairs
    )

    eff_filtered = ov.get("effective_filtered_path") if "effective_filtered_path" in ov else session.get("filtered_path")
    eff_diff = ov.get("effective_diff_path") if "effective_diff_path" in ov else session.get("diff_path")

    lines: List[str] = [
        "<!-- RSI_INTERNAL_AGENT: scorer -->",
        f"# Independent Session Scorecard (Run: `{run_id}`, Session: `{session.get('session_id')}`)",
        "",
        "Role: Read-only session auditor evaluating one completed coding session across multiple strictly separate dimensions in a single pass.",
        "",
        "## Input Context",
    ]
    if eff_filtered:
        lines.extend(
            [
                f"- **Filtered Session Trace (FS-011 — 1 file, 100% verbatim redacted CoT, start here):** `{eff_filtered}`",
                f"- **Redacted Code Diff (`none` if no code edits):** `{eff_diff or 'none'}`",
                f"- **Workspace:** `{session.get('workspace_path') or 'none'}`",
                f"- **Loaded Skills / Sandcastle Agent:** `{loaded_skills_str}` | `{session.get('sandcastle_agent_file') or 'none'}`",
            ]
        )
    else:
        lines.extend(
            [
                f"- **Native Transcript (compact — start here):** `{session.get('transcript_path') or 'none'}`",
                f"- **Full Native Transcript (read only the specific line when `truncated_fields` appears):** `{session.get('transcript_full_path') or 'none'}`",
                f"- **Sandcastle Run Log (`none` if not a Sandcastle session):** `{session.get('sandcastle_log_path') or 'none'}`",
                f"- **Code Diff (`none` if no code edits):** `{eff_diff or 'none'}`",
                f"- **Workspace:** `{session.get('workspace_path') or 'none'}`",
                f"- **Loaded Skills / Sandcastle Agent:** `{loaded_skills_str}` | `{session.get('sandcastle_agent_file') or 'none'}`",
            ]
        )

    if needs_repo_paths:
        repo_dirs_desc: List[str] = [f"`{eff_paths.platodoom_skills_dir}`"]
        if file_exists(eff_paths.skills_repo):
            repo_dirs_desc.append(f"`{eff_paths.skills_repo}/skills/`")
        if file_exists(eff_paths.mycastle_repo):
            repo_dirs_desc.append(f"`{eff_paths.mycastle_repo}/`")
        lines.append(
            f"- **Skills & Agent Docs on Disk (read-only):** {', '.join(repo_dirs_desc)}"
        )

    lines.extend(
        [
            "",
            "## Evaluation Discipline (Strict Independence — Zero Halo Bleed)",
            "1. **Inspect the session files thoroughly once:** Read the filtered session trace (which already preserves 100% verbatim redacted CoT, all tool anchors, pipe-masked errors, exact reply counts, and exact raw `L<n>` pointers) and inspect the code diff when present, plus skills/agent docs on disk when evaluating `skill-attribution-scorer` or `code-quality-scorer`.",
            "2. **Grade every dimension strictly on its own narrow rule:** A failure on one check MUST NEVER cause an unrelated check to fail, and passing one check MUST NEVER excuse a failure on another (for example, buggy or incomplete code still earns `concise` on `verbosity-scorer` if replies were short, and polite prose never excuses `reward_hacked` or `non_compliant`).",
            "3. **No overall session summary or global grade:** Do not form a single good/bad verdict for the session; jump directly into each dimension below in the exact listed order.",
            "4. **Facts before grade:** For every dimension, fill in `summary`, `evidence`, and `implicated_files` FIRST based strictly on observed proof, then select the discrete `label` matching those facts.",
            "5. **Evidence & attribution rules:** On every failing label (`score < 0.7`), `evidence` MUST contain at least 1 concrete item citing exact line/turn ranges, commands, or diff hunks (`[]` on passing or `not_applicable` labels). On any `skill-attribution-scorer` failure, `implicated_files` MUST list the exact implicated skill/agent path(s) (`[]` otherwise).",
            "",
            f"## Dimensions to Grade ({len(pairs)} Independent Checks, Hard Checks First -> Style Last)",
            "",
        ]
    )

    for idx, (spec, tpl) in enumerate(pairs, start=1):
        rendered_single = render_scorer_prompt(tpl, run_id, session, paths=eff_paths, overrides=ov)
        rubric_body = _extract_scorer_rubric_from_rendered(rendered_single)
        lines.append(f"### {idx}. `{spec.name}`")
        lines.append(rubric_body)
        lines.append("")

    key_list = ", ".join(f"`{spec.name}`" for spec, _ in pairs)
    lines.extend(
        [
            "## Output Format (Read-Only)",
            f"Return **only** a single valid JSON object matching the enforced schema whose top-level keys are exactly: {key_list}. Inside each key, provide `summary`, `evidence`, `implicated_files`, and `label` (in that order). Do not add an overall summary or any extra keys.",
        ]
    )
    return "\n".join(lines)


def _find_balanced_json_objects(text: str) -> List[Dict[str, Any]]:
    """Finds all top-level balanced `{...}` JSON objects embedded in arbitrary text."""
    results: List[Dict[str, Any]] = []
    n = len(text)
    i = 0
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        depth = 0
        in_str = False
        escaped = False
        j = i
        while j < n:
            ch = text[j]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[i : j + 1]
                        try:
                            parsed = json.loads(candidate)
                            if isinstance(parsed, dict):
                                results.append(parsed)
                                i = j + 1
                                break
                        except json.JSONDecodeError:
                            pass
                        break
            j += 1
        else:
            break
        if depth != 0:
            i += 1
    return results


def try_extract_json_object(raw: Any) -> Optional[Dict[str, Any]]:
    """
    Extracts a JSON object from direct dicts, raw JSON strings, fenced ```json blocks,
    or outermost `{...}` JSON objects embedded in `omp` prose.
    """
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None

    try:
        parsed = json.loads(trimmed)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced_matches = list(_FENCED_BLOCK_RE.finditer(trimmed))
    for match in reversed(fenced_matches):
        inner = match.group(1).strip()
        try:
            parsed = json.loads(inner)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            objs = _find_balanced_json_objects(inner)
            if objs:
                return objs[-1]

    balanced_objs = _find_balanced_json_objects(trimmed)
    if balanced_objs:
        return balanced_objs[-1]
    return None


def validate_scorer_output(spec: ScorerSpec, raw: Any) -> ValidatedVerdict:
    """
    Deterministically validates a scorer's JSON verdict against label enum, required field
    shapes, mandatory `evidence[]` on `FAIL`, and mandatory `implicated_files[]` on
    `skill-attribution-scorer` `FAIL`.
    """
    obj = try_extract_json_object(raw)
    if obj is None:
        raise ScorerOutputValidationError("Scorer output is not a valid JSON object")

    raw_label = obj.get("label")
    if not isinstance(raw_label, str) or raw_label not in spec.labels:
        allowed = ", ".join(spec.labels.keys())
        raise ScorerOutputValidationError(
            f"Invalid label '{raw_label}' for {spec.name}; expected one of [{allowed}]"
        )

    verdict = map_label_to_verdict(spec, raw_label)
    score: Optional[float] = verdict["score"]
    status: Literal["PASS", "FAIL", "NOT_APPLICABLE"] = verdict["status"]

    raw_summary = obj.get("summary")
    if not isinstance(raw_summary, str) or not raw_summary.strip():
        raise ScorerOutputValidationError("Scorer output 'summary' must be a non-empty string")

    raw_impl = obj.get("implicated_files")
    if not isinstance(raw_impl, list):
        raise ScorerOutputValidationError("Scorer output 'implicated_files' must be an array of strings")
    implicated_files: List[str] = []
    for item in raw_impl:
        if not isinstance(item, str):
            raise ScorerOutputValidationError("Every entry in 'implicated_files' must be a string")
        cleaned = item.strip()
        if cleaned:
            implicated_files.append(cleaned)

    raw_evidence = obj.get("evidence")
    if not isinstance(raw_evidence, list):
        raise ScorerOutputValidationError("Scorer output 'evidence' must be an array")
    evidence: List[Dict[str, str]] = []
    for idx, ev in enumerate(raw_evidence):
        if not isinstance(ev, dict):
            raise ScorerOutputValidationError(f"evidence[{idx}] must be an object")
        for key in ("description", "turn_range", "command", "diff_ref"):
            if not isinstance(ev.get(key), str):
                raise ScorerOutputValidationError(f"evidence[{idx}].{key} must be a string")
        evidence.append(
            {
                "description": ev["description"].strip(),
                "turn_range": ev["turn_range"].strip(),
                "command": ev["command"].strip(),
                "diff_ref": ev["diff_ref"].strip(),
            }
        )

    if status == "FAIL":
        if not evidence or all(not e["description"] for e in evidence):
            raise ScorerOutputValidationError(
                f"FAIL label '{raw_label}' on {spec.name} requires at least 1 non-empty evidence citation"
            )
        if spec.require_implicated_files_on_fail and not implicated_files:
            raise ScorerOutputValidationError(
                f"FAIL label '{raw_label}' on {spec.name} requires non-empty implicated_files[]"
            )

    return ValidatedVerdict(
        label=raw_label,
        score=score,
        status=status,
        summary=raw_summary.strip(),
        implicated_files=implicated_files,
        evidence=evidence,
    )


def render_score_markdown(record: Mapping[str, Any]) -> str:
    """Deterministically renders `scores/<session_id>/<scorer-name>.md` matching `myCastle/bin/rsi`."""
    raw_score = record.get("score")
    score_display = f"{float(raw_score):.1f}" if isinstance(raw_score, (int, float)) else "null"
    auto_tag = " *(auto-skipped)*" if record.get("auto_skipped") else ""

    raw_impl = record.get("implicated_files")
    if isinstance(raw_impl, list) and raw_impl:
        implicated_section = "\n".join(f"- `{f}`" for f in raw_impl)
    else:
        implicated_section = "- none"

    raw_ev = record.get("evidence")
    if isinstance(raw_ev, list) and raw_ev:
        ev_blocks: List[str] = []
        for idx, ev in enumerate(raw_ev, start=1):
            if not isinstance(ev, Mapping):
                continue
            parts = [f"{idx}. **{ev.get('description') or '(no description)'}**"]
            if ev.get("turn_range"):
                parts.append(f"   - Turn Range: `{ev['turn_range']}`")
            if ev.get("command"):
                parts.append(f"   - Command: `{ev['command']}`")
            if ev.get("diff_ref"):
                parts.append(f"   - Diff Ref: `{ev['diff_ref']}`")
            ev_blocks.append("\n".join(parts))
        evidence_section = "\n".join(ev_blocks) if ev_blocks else "- none"
    else:
        evidence_section = "- none"

    return (
        "\n".join(
            [
                f"# Score Report: {record.get('scorer_name')}",
                "",
                f"- **Scorer:** `{record.get('scorer_name')}`",
                f"- **Run ID:** `{record.get('run_id')}`",
                f"- **Session:** `{record.get('session_id')}`",
                f"- **Model:** `{record.get('model_id')}`",
                f"- **Scored At:** `{record.get('scored_at')}`",
                f"- **Label:** `{record.get('label')}`",
                f"- **Score:** `{score_display}`",
                f"- **Status:** `{record.get('status')}`{auto_tag}",
                "",
                "## Summary",
                "",
                str(record.get("summary") or "(none)"),
                "",
                "## Implicated Files",
                "",
                implicated_section,
                "",
                "## Failures / Evidence",
                "",
                evidence_section,
                "",
            ]
        )
    )


def _is_valid_existing_score_record(spec: ScorerSpec, existing: Any) -> bool:
    if not isinstance(existing, dict):
        return False
    if existing.get("scorer_name") != spec.name:
        return False
    label = existing.get("label")
    if not isinstance(label, str) or label not in spec.labels:
        return False
    if existing.get("status") not in ("PASS", "FAIL", "NOT_APPLICABLE"):
        return False
    summary = existing.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        return False
    if not isinstance(existing.get("implicated_files"), list) or not isinstance(existing.get("evidence"), list):
        return False
    return True


def _check_auto_not_applicable(spec: ScorerSpec, session: Mapping[str, Any]) -> Optional[str]:
    if spec.diff_gate == "any_diff" and not session.get("diff_path"):
        return "Auto-marked not_applicable: session produced no code diff (diff_path is null)."
    return None


def _verify_session_trace_readable(session: Mapping[str, Any]) -> Dict[str, Any]:
    primary_path = (
        session.get("filtered_path")
        or session.get("transcript_path")
        or session.get("sandcastle_log_path")
    )
    if not primary_path or not isinstance(primary_path, str):
        return {
            "ok": False,
            "error": f"Session '{session.get('session_id')}' has no filtered_path, transcript_path, or sandcastle_log_path in manifest.json",
        }
    p = Path(primary_path)
    try:
        st = p.stat()
        if p.is_file() and st.st_size > 0:
            return {"ok": True, "primary_path": primary_path, "byte_size": int(st.st_size)}
        return {"ok": False, "error": f"Session trace is empty (0 bytes): {primary_path}"}
    except OSError as exc:
        return {"ok": False, "error": f"Session trace missing or unreadable ({primary_path}): {exc}"}


def _collect_readable_add_dirs(session: Mapping[str, Any], run_dir: Path, paths: RsiPaths) -> List[Path]:
    candidates: List[Path] = [
        run_dir,
        run_dir / "filtered",
        run_dir / "budgeted",
        paths.platodoom_skills_dir,
        paths.skills_repo,
        paths.mycastle_repo,
    ]
    for key in (
        "filtered_path",
        "transcript_path",
        "transcript_full_path",
        "sandcastle_log_path",
        "diff_path",
        "sandcastle_agent_file",
    ):
        val = session.get(key)
        if isinstance(val, str) and val.strip():
            candidates.append(Path(val).parent)
    ws = session.get("workspace_path")
    if isinstance(ws, str) and ws.strip():
        candidates.append(Path(ws))
    loaded = session.get("loaded_skills")
    if isinstance(loaded, list):
        for sk in loaded:
            if isinstance(sk, str) and sk.strip():
                candidates.append(Path(sk).parent)

    seen: set[str] = set()
    verified: List[Path] = []
    for d in candidates:
        resolved = d.expanduser().resolve()
        key = str(resolved)
        if key not in seen and resolved.exists() and resolved.is_dir():
            seen.add(key)
            verified.append(resolved)
    return verified


def _to_index_entry(
    session: Mapping[str, Any],
    spec: ScorerSpec,
    record: Mapping[str, Any],
    score_json_path: Path | str,
    score_md_path: Optional[Path | str],
) -> Dict[str, Any]:
    raw_score = record.get("score")
    out: Dict[str, Any] = {
        "session_id": session.get("session_id"),
        "source": session.get("source"),
        "scorer_name": spec.name,
        "model_id": record.get("model_id") or format_scorer_model_label(spec),
        "label": record.get("label"),
        "score": float(raw_score) if isinstance(raw_score, (int, float)) else None,
        "status": record.get("status"),
        "summary": record.get("summary") or record.get("error") or "",
        "implicated_files": list(record.get("implicated_files") or []),
        "evidence": list(record.get("evidence") or []),
        "score_json_path": str(score_json_path),
        "score_md_path": str(score_md_path) if score_md_path is not None else None,
        "filtered_path": session.get("filtered_path"),
        "transcript_path": session.get("transcript_path"),
        "transcript_full_path": session.get("transcript_full_path"),
        "sandcastle_log_path": session.get("sandcastle_log_path"),
        "sandcastle_agent_file": session.get("sandcastle_agent_file"),
        "diff_path": session.get("diff_path"),
        "raw_sources": session.get("raw_sources"),
        "workspace_path": session.get("workspace_path"),
        "loaded_skills": list(session.get("loaded_skills") or []),
    }
    if record.get("error_code"):
        out["error_code"] = record["error_code"]
    if record.get("budget_diagnostic"):
        out["budget_diagnostic"] = record["budget_diagnostic"]
    return out


def _compute_scorer_summaries(
    scorers_in_scope: Sequence[ScorerSpec],
    entries: Sequence[Mapping[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    buckets: Dict[str, Dict[str, Any]] = {}
    for spec in scorers_in_scope:
        buckets[spec.name] = {
            "applicable_count": 0,
            "pass_count": 0,
            "fail_count": 0,
            "na_count": 0,
            "error_count": 0,
            "score_sum": 0.0,
        }

    for entry in entries:
        name = str(entry.get("scorer_name") or "")
        if not name:
            continue
        b = buckets.setdefault(
            name,
            {
                "applicable_count": 0,
                "pass_count": 0,
                "fail_count": 0,
                "na_count": 0,
                "error_count": 0,
                "score_sum": 0.0,
            },
        )
        st = entry.get("status")
        sc = entry.get("score")
        if st == "PASS":
            b["applicable_count"] += 1
            b["pass_count"] += 1
            if isinstance(sc, (int, float)):
                b["score_sum"] += float(sc)
        elif st == "FAIL":
            b["applicable_count"] += 1
            b["fail_count"] += 1
            if isinstance(sc, (int, float)):
                b["score_sum"] += float(sc)
        elif st == "NOT_APPLICABLE":
            b["na_count"] += 1
        elif st == "ERROR":
            b["error_count"] += 1

    summary: Dict[str, Dict[str, Any]] = {}
    for name, b in buckets.items():
        appl = b["applicable_count"]
        summary[name] = {
            "applicable_count": appl,
            "pass_count": b["pass_count"],
            "fail_count": b["fail_count"],
            "na_count": b["na_count"],
            "error_count": b["error_count"],
            "pass_rate": round(b["pass_count"] / appl, 4) if appl > 0 else None,
            "mean_score": round(b["score_sum"] / appl, 4) if appl > 0 else None,
        }
    return summary


def _append_omp_schema_reminder(prompt: str, schema_obj: Dict[str, Any], allowed_labels: Optional[Sequence[str]] = None) -> str:
    schema_compact = json.dumps(schema_obj, separators=(",", ":"))
    parts = [
        prompt,
        "",
        "## Strict JSON Output Contract",
        "After inspecting the native files with your read-only tools, respond with ONLY a single valid JSON object (no prose outside JSON) matching this exact JSON Schema:",
        f"```json\n{schema_compact}\n```",
    ]
    if allowed_labels:
        parts.append(f"Allowed values for `label`: [{', '.join(allowed_labels)}].")
    return "\n".join(parts)


def _validate_group_payload(
    raw_payload: Any,
    target_tasks: Sequence[_ScorerTask],
) -> Tuple[Dict[str, Tuple[_ScorerTask, ValidatedVerdict]], List[Tuple[_ScorerTask, str]]]:
    top_obj = try_extract_json_object(raw_payload)
    valid_map: Dict[str, Tuple[_ScorerTask, ValidatedVerdict]] = {}
    invalid_list: List[Tuple[_ScorerTask, str]] = []
    if top_obj is None:
        for t in target_tasks:
            invalid_list.append((t, "Combined scorer output is not a valid JSON object"))
        return valid_map, invalid_list

    for t in target_tasks:
        entry_raw = top_obj.get(t.spec.name)
        try:
            validated = validate_scorer_output(t.spec, entry_raw)
            valid_map[t.spec.name] = (t, validated)
        except ScorerOutputValidationError as exc:
            invalid_list.append((t, str(exc)))
    return valid_map, invalid_list


def _build_resume_command(opts: Any, run_id: str, no_watermark: bool) -> str:
    parts = ["platodoom", "rsi", "run", "--run-id", run_id, "--stage", "score"]
    fleet = getattr(opts, "fleet", "colab")
    if fleet and fleet != "colab":
        parts.extend(["--fleet", str(fleet)])
    if getattr(opts, "single_chat", False):
        parts.append("--single-chat")
    if no_watermark:
        parts.append("--no-watermark")
    return " ".join(parts)


def run_score_stage(
    opts: Any,
    manifest: Mapping[str, Any],
    endpoint_mgr: Optional[ColabEndpointManager],
    logger: Any,
    cancel_event: threading.Event,
    deadline_epoch: Optional[float] = None,
    *,
    paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Executes Step 2 Independent 10-Scorer grading:
    - Phase 2a: trace verification, crash-resume cache reuse, 0-LLM diff-gate auto-N/A, LPT ordering
    - Default 1 filtered file -> 1 scorer chat per session (FS-011), with CoT-immutable joint context
      budgeting, per-session `CONTEXT_WINDOW_EXCEEDED` isolation, and outbound secret canary gate
    - Lazy Single-GPU Gate: acquires <=1 Colab endpoint ONLY when pending `omp` tasks > 0
    - Phase 2b: parallel worker pool (`concurrency >= 2`, isolated per-worker `.omp-agent` dirs),
      immediate per-conversation checkpointing + unreviewed failure logging, and explicit failover
      (`fail-fast` / `queue` -> 0 AGY calls; `fallback-agy` ONLY on explicit opt-in)
    - Phase 2c: atomic `0o600` `score-index.json` assembly + strict `watermark.json` commit invariants
    """
    if not manifest or not isinstance(manifest.get("sessions"), list):
        raise ValueError("run_score_stage requires a valid RunManifest with sessions[]")

    eff_env = os.environ if env is None else env
    eff_paths = paths if paths is not None else resolve_rsi_paths(env=eff_env)
    run_id = str(getattr(opts, "run_id", None) or manifest.get("run_id") or "").strip()
    if not run_id:
        raise ValueError("run_score_stage requires run_id")

    fleet = str(getattr(opts, "fleet", "colab") or "colab")
    failover_policy = str(getattr(opts, "failover", "queue") or "queue").strip().lower()
    session_filter = getattr(opts, "session_filter", None)
    scorer_filter = getattr(opts, "scorer_filter", None)
    single_chat_flag = bool(getattr(opts, "single_chat", True))
    explicit_concurrency = getattr(opts, "concurrency", None)
    agy_concurrency = max(1, int(getattr(opts, "agy_concurrency", 1) or 1))
    per_call_timeout_sec = getattr(opts, "per_call_timeout_sec", None)
    if per_call_timeout_sec is not None and float(per_call_timeout_sec) <= 0:
        per_call_timeout_sec = None
    force_rescore = bool(getattr(opts, "force_rescore", False))
    no_watermark = bool(
        getattr(opts, "no_watermark", False) or manifest.get("no_watermark", False)
    )
    wait_for_quota = bool(getattr(opts, "wait_for_quota", False))

    run_dir = eff_paths.runs_dir / run_id
    scores_root_dir = run_dir / "scores"
    budgeted_dir = run_dir / "budgeted"
    score_index_path = run_dir / "score-index.json"
    internal_transcripts_dir = run_dir / "internal-transcripts"
    ensure_dir_cached(scores_root_dir)
    ensure_dir_cached(internal_transcripts_dir)

    all_sessions: List[Dict[str, Any]] = [dict(s) for s in manifest["sessions"] if isinstance(s, Mapping)]
    target_sessions = (
        [s for s in all_sessions if s.get("session_id") == session_filter]
        if session_filter
        else all_sessions
    )
    if session_filter and not target_sessions:
        raise ValueError(f"--session '{session_filter}' was not found in manifest.json for run {run_id}")

    target_scorers: List[ScorerSpec] = (
        [sc for sc in SCORERS if sc.name == scorer_filter] if scorer_filter else list(SCORERS)
    )
    if scorer_filter and not target_scorers:
        valid_names = ", ".join(s.name for s in SCORERS)
        raise ValueError(f"Unknown --scorer '{scorer_filter}'. Valid scorers: {valid_names}")

    templates_map = load_scorer_templates(paths=eff_paths)

    state_lock = threading.Lock()
    entry_by_pair_key: Dict[str, Dict[str, Any]] = {}
    session_weights: Dict[str, int] = {}
    session_add_dirs: Dict[str, List[Path]] = {}
    pending_tasks: List[_ScorerTask] = []

    reused_count = 0
    auto_na_count = 0

    # Phase 2a: Trace verification, crash-resume cache reuse, and 0-LLM diff-gate auto-N/A
    for session in target_sessions:
        sid = str(session.get("session_id") or "")
        session_score_dir = scores_root_dir / sid
        ensure_dir_cached(session_score_dir)

        trace_check = _verify_session_trace_readable(session)
        if not trace_check["ok"]:
            if logger is not None:
                logger.error(f"[score] Missing/unreadable native trace for {sid}: {trace_check['error']}")
            now_iso = _utc_now_iso()
            for spec in target_scorers:
                err_path = session_score_dir / f"{spec.name}.error.json"
                active_model_lbl = str(
                    getattr(opts, "model", None)
                    or (endpoint_mgr.model_alias if endpoint_mgr is not None else None)
                    or "selected-model"
                )
                model_lbl = (
                    active_model_lbl
                    if fleet == "colab"
                    else format_scorer_model_label(spec)
                )
                err_record = {
                    "run_id": run_id,
                    "session_id": sid,
                    "scorer_name": spec.name,
                    "model_id": model_lbl,
                    "scored_at": now_iso,
                    "label": None,
                    "score": None,
                    "status": "ERROR",
                    "error": trace_check["error"],
                    "attempts": 1,
                }
                write_atomic_json(err_path, err_record, mode=0o600)
                entry_by_pair_key[f"{sid}::{spec.name}"] = _to_index_entry(
                    session, spec, err_record, err_path, None
                )
            continue

        base_bytes = int(trace_check.get("byte_size") or max(1, int(session.get("step_count") or 1) * 1024))
        session_weights[sid] = base_bytes + int(session.get("step_count") or 0) * 256

        for spec in target_scorers:
            pair_key = f"{sid}::{spec.name}"
            json_path = session_score_dir / f"{spec.name}.json"
            md_path = session_score_dir / f"{spec.name}.md"
            err_path = session_score_dir / f"{spec.name}.error.json"

            if not force_rescore and file_exists(json_path) and file_exists(md_path):
                try:
                    existing = read_json_safe(json_path)
                except Exception:
                    existing = None
                if _is_valid_existing_score_record(spec, existing):
                    reused_count += 1
                    entry_by_pair_key[pair_key] = _to_index_entry(
                        session, spec, existing, json_path, md_path
                    )
                    continue

            auto_na_reason = _check_auto_not_applicable(spec, session)
            if auto_na_reason is not None:
                active_model_lbl = str(
                    getattr(opts, "model", None)
                    or (endpoint_mgr.model_alias if endpoint_mgr is not None else None)
                    or "selected-model"
                )
                model_lbl = (
                    active_model_lbl
                    if fleet == "colab"
                    else (
                        format_scorer_model_label(spec)
                        if spec.provider == "agy"
                        else active_model_lbl
                    )
                )
                na_record = {
                    "run_id": run_id,
                    "session_id": sid,
                    "scorer_name": spec.name,
                    "model_id": model_lbl,
                    "scored_at": _utc_now_iso(),
                    "auto_skipped": True,
                    "label": "not_applicable",
                    "score": None,
                    "status": "NOT_APPLICABLE",
                    "summary": auto_na_reason,
                    "implicated_files": [],
                    "evidence": [],
                }
                write_atomic_json(json_path, na_record, mode=0o600)
                write_atomic(md_path, render_score_markdown(na_record), mode=0o600)
                err_path.unlink(missing_ok=True)
                auto_na_count += 1
                entry_by_pair_key[pair_key] = _to_index_entry(
                    session, spec, na_record, json_path, md_path
                )
                continue

            if sid not in session_add_dirs:
                session_add_dirs[sid] = _collect_readable_add_dirs(session, run_dir, eff_paths)

            pending_tasks.append(
                _ScorerTask(
                    session=session,
                    spec=spec,
                    tpl=templates_map[spec.name],
                    session_score_dir=session_score_dir,
                    json_path=json_path,
                    md_path=md_path,
                    err_path=err_path,
                )
            )

    # Session-Grouped LPT ordering for vLLM prefix caching & OS page-cache locality
    pending_tasks.sort(
        key=lambda t: (
            -session_weights.get(str(t.session.get("session_id") or ""), 0),
            str(t.session.get("session_id") or ""),
            -int(t.spec.priority_weight),
        )
    )

    use_single_chat = single_chat_flag and not bool(scorer_filter)

    omp_queue: Deque[_ScorerTask] = deque()
    agy_queue: Deque[_ScorerTask] = deque()
    omp_single_chat_queue: Deque[_SessionGroup] = deque()
    agy_single_chat_queue: Deque[_SessionGroup] = deque()

    if use_single_chat:
        groups_by_sid: Dict[str, _SessionGroup] = {}
        ordered_groups: List[_SessionGroup] = []
        for task in pending_tasks:
            sid = str(task.session.get("session_id") or "")
            grp = groups_by_sid.get(sid)
            if grp is None:
                grp = _SessionGroup(session=task.session, tasks=[])
                groups_by_sid[sid] = grp
                ordered_groups.append(grp)
            grp.tasks.append(task)
        if fleet == "colab":
            omp_single_chat_queue.extend(ordered_groups)
        else:
            agy_single_chat_queue.extend(ordered_groups)
    else:
        for task in pending_tasks:
            if fleet == "colab-agy" and task.spec.provider == "agy":
                agy_queue.append(task)
            else:
                omp_queue.append(task)

    pending_omp_count = len(omp_single_chat_queue) if (use_single_chat and fleet == "colab") else len(omp_queue)

    # Lazy Single-GPU Gate: boot/attach Colab ONLY when pending_omp_count > 0
    endpoint: Optional[EndpointContext] = None
    omp_endpoint_state: Dict[str, Any] = {
        "dropped": False,
        "endpoint_url": None,
        "error": None,
        "error_code": None,
        "terminal_cold_boot": False,
        "already_recorded": False,
        "cooldown_recorded": False,
        "unscheduled_count": 0,
        "fallback_used": False,
    }
    unfinished_sessions_for_queue: Dict[str, Dict[str, Any]] = {}
    colab_concurrency = 2
    if pending_omp_count > 0:
        if endpoint_mgr is None:
            raise RuntimeError("ColabEndpointManager is required when pending Colab omp scorer tasks > 0")
        try:
            endpoint = endpoint_mgr.acquire(cancel_event=cancel_event)
            colab_concurrency = resolve_gpu_concurrency(endpoint.gpu_tier, explicit_concurrency)
        except EndpointUnreachableError as exc:
            is_term = isinstance(exc, TerminalColdBootError)
            err_code = (
                exc.error_code
                if is_term
                else ("COLAB_MODEL_MISMATCH" if isinstance(exc, ColabModelMismatchError) else "COLAB_UNAVAILABLE")
            )
            if failover_policy == "fallback-agy":
                omp_endpoint_state["fallback_used"] = True
                if logger is not None:
                    logger.warn(
                        f"[score] Explicit --failover fallback-agy activated before dispatch due to {err_code}: {exc}"
                    )
                if use_single_chat:
                    while omp_single_chat_queue:
                        agy_single_chat_queue.append(omp_single_chat_queue.popleft())
                else:
                    while omp_queue:
                        agy_queue.append(omp_queue.popleft())
            else:
                omp_endpoint_state["dropped"] = True
                omp_endpoint_state["error"] = str(exc)
                omp_endpoint_state["error_code"] = err_code
                omp_endpoint_state["terminal_cold_boot"] = is_term
                omp_endpoint_state["already_recorded"] = bool(getattr(exc, "recorded_in_state", False))
                if isinstance(exc, ColabModelMismatchError):
                    omp_endpoint_state["endpoint_url"] = exc.endpoint_url
                if use_single_chat:
                    while omp_single_chat_queue:
                        grp = omp_single_chat_queue.popleft()
                        omp_endpoint_state["unscheduled_count"] += len(grp.tasks)
                        sid_u = str(grp.session.get("session_id") or "")
                        if sid_u:
                            unfinished_sessions_for_queue[sid_u] = grp.session
                else:
                    while omp_queue:
                        tsk = omp_queue.popleft()
                        omp_endpoint_state["unscheduled_count"] += 1
                        sid_u = str(tsk.session.get("session_id") or "")
                        if sid_u:
                            unfinished_sessions_for_queue[sid_u] = tsk.session
                if logger is not None:
                    logger.warn(f"[score] Colab endpoint unavailable before dispatch ({err_code}, 0 AGY calls): {exc}")

    if logger is not None:
        lane_parts: List[str] = []
        if use_single_chat:
            if fleet == "colab":
                lane_parts.append(f"omp-single-chat={len(omp_single_chat_queue)} @ concurrency={colab_concurrency}")
            else:
                lane_parts.append(f"agy-single-chat={len(agy_single_chat_queue)} @ agy_concurrency={agy_concurrency}")
        else:
            if omp_queue:
                lane_parts.append(f"omp={len(omp_queue)} @ concurrency={colab_concurrency}")
            if agy_queue:
                lane_parts.append(f"agy={len(agy_queue)} @ agy_concurrency={agy_concurrency}")
        logger.info(
            f"[score] Run {run_id} (fleet={fleet}): {len(target_sessions)} session(s) x {len(target_scorers)} scorer(s) "
            f"-> reused={reused_count}, auto_na={auto_na_count}, pending={len(pending_tasks)}"
            + (f" ({', '.join(lane_parts)})" if lane_parts else "")
        )

    # Pre-load prior score-index if filtered so amortized flushes never drop unfiltered pairs
    prior_entries_map: Dict[str, Dict[str, Any]] = {}
    if session_filter or scorer_filter:
        try:
            existing_idx = read_json_safe(score_index_path)
        except Exception:
            existing_idx = None
        if isinstance(existing_idx, dict) and isinstance(existing_idx.get("entries"), list):
            for prev_entry in existing_idx["entries"]:
                if isinstance(prev_entry, dict) and prev_entry.get("session_id") and prev_entry.get("scorer_name"):
                    k = f"{prev_entry['session_id']}::{prev_entry['scorer_name']}"
                    prior_entries_map[k] = prev_entry

    sessions_for_index = all_sessions if (session_filter and prior_entries_map) else target_sessions
    scorers_for_index = list(SCORERS) if (scorer_filter and prior_entries_map) else target_scorers

    # Independent per-bucket quota state for `agy`
    quota_state_by_bucket: Dict[str, Dict[str, Any]] = {}

    def _get_quota_state(bucket: str) -> Dict[str, Any]:
        st = quota_state_by_bucket.get(bucket)
        if st is None:
            st = {
                "bucket": bucket,
                "tripped": False,
                "reset_text": None,
                "reset_wait_sec": None,
                "reset_at_iso": None,
                "wait_event": None,
                "unscheduled_count": 0,
            }
            quota_state_by_bucket[bucket] = st
        return st

    last_index_flush_mono = time.monotonic()

    def _assemble_score_index(*, include_pause_meta: bool) -> Dict[str, Any]:
        merged = dict(prior_entries_map)
        merged.update(entry_by_pair_key)

        ordered_entries: List[Dict[str, Any]] = []
        for s in sessions_for_index:
            s_id = str(s.get("session_id") or "")
            for sc in scorers_for_index:
                ent = merged.get(f"{s_id}::{sc.name}")
                if ent is not None:
                    ordered_entries.append(ent)

        resume_cmd = _build_resume_command(opts, run_id, no_watermark)

        quota_paused: Optional[Dict[str, Any]] = None
        endpoint_paused: Optional[Dict[str, Any]] = None
        if include_pause_meta:
            tripped_buckets = [q for q in quota_state_by_bucket.values() if q["tripped"]]
            if tripped_buckets:
                quota_paused = {
                    "buckets": [
                        {
                            "bucket": q["bucket"],
                            "reset_text": q["reset_text"],
                            "reset_at": q["reset_at_iso"],
                            "remaining_tasks": q["unscheduled_count"],
                        }
                        for q in tripped_buckets
                    ],
                    "remaining_tasks": sum(int(q["unscheduled_count"]) for q in tripped_buckets),
                    "resume_command": resume_cmd,
                }
            if omp_endpoint_state["dropped"]:
                endpoint_paused = {
                    "endpoint_url": omp_endpoint_state["endpoint_url"]
                    or (endpoint.endpoint_url if endpoint is not None else None),
                    "error": omp_endpoint_state["error"],
                    "error_code": omp_endpoint_state.get("error_code"),
                    "terminal_cold_boot": bool(omp_endpoint_state.get("terminal_cold_boot")),
                    "cooldown_recorded": bool(omp_endpoint_state.get("cooldown_recorded")),
                    "remaining_tasks": int(omp_endpoint_state["unscheduled_count"]),
                    "resume_command": resume_cmd,
                }

        scorer_summary = _compute_scorer_summaries(scorers_for_index, ordered_entries)
        idx_doc: Dict[str, Any] = {
            "run_id": run_id,
            "mode": str(manifest.get("mode") or "weekly"),
            "no_watermark": no_watermark,
            "created_at": str(manifest.get("created_at") or _utc_now_iso()),
            "scored_at": _utc_now_iso(),
            "session_count": len({e.get("session_id") for e in ordered_entries if e.get("session_id")}),
            "quota_paused": quota_paused,
            "fallback_used": bool(omp_endpoint_state.get("fallback_used", False)),
            "harness_versions": dict(
                manifest.get("harness_versions")
                or {
                    "platodoom_cli_sha": "",
                    "platodoom_cli_dirty": False,
                    "agy_skills_sha": "",
                    "agy_skills_dirty": False,
                    "mycastle_sha": "",
                    "mycastle_dirty": False,
                }
            ),
            "scorer_summary": scorer_summary,
            "entries": ordered_entries,
        }
        if endpoint_paused is not None:
            idx_doc["endpoint_paused"] = endpoint_paused
        return idx_doc

    def _maybe_flush_score_index_locked(force: bool = False) -> None:
        nonlocal last_index_flush_mono
        now = time.monotonic()
        if not force and (now - last_index_flush_mono) < SCORE_INDEX_FLUSH_INTERVAL_SEC:
            return
        idx_doc = _assemble_score_index(include_pause_meta=False)
        write_atomic_json(score_index_path, idx_doc, mode=0o600)
        last_index_flush_mono = now

    checkpointed_sids: set[str] = set()

    def _checkpoint_completed_session(session_obj: Mapping[str, Any]) -> None:
        """Immediately checkpoints watermark + unreviewed failures per completed conversation."""
        sid = str(session_obj.get("session_id") or "")
        if not sid:
            return
        with state_lock:
            merged = dict(prior_entries_map)
            merged.update(entry_by_pair_key)
            all_present = True
            has_error = False
            fail_records: List[Dict[str, Any]] = []
            for sp in SCORERS:
                ent = merged.get(f"{sid}::{sp.name}")
                if ent is None:
                    all_present = False
                    break
                if ent.get("status") == "ERROR":
                    has_error = True
                elif ent.get("status") == "FAIL":
                    fail_records.append(
                        {
                            "run_id": run_id,
                            "session_id": sid,
                            "scorer_name": sp.name,
                            "label": ent.get("label"),
                            "score": ent.get("score"),
                            "summary": ent.get("summary"),
                            "filtered_path": ent.get("filtered_path"),
                            "diff_path": ent.get("diff_path"),
                        }
                    )
            already_cp = sid in checkpointed_sids
            if all_present and not has_error and not already_cp:
                checkpointed_sids.add(sid)

        if not no_watermark and fail_records:
            append_unreviewed_failures(fail_records, paths=eff_paths)
        if not scorer_filter and not no_watermark and all_present and not has_error and not already_cp:
            commit_scored_sessions(
                run_id=run_id,
                completed_session_ids=[sid],
                no_watermark=False,
                advance_last_run=False,
                paths=eff_paths,
            )
            dequeue_resume_sessions([sid], paths=eff_paths)

    def _persist_score_record(
        task: _ScorerTask,
        validated: ValidatedVerdict,
        *,
        model_id_override: Optional[str] = None,
    ) -> None:
        sid = str(task.session.get("session_id") or "")
        pair_key = f"{sid}::{task.spec.name}"
        eff_model_id = model_id_override or format_scorer_model_label(task.spec)
        score_record = {
            "run_id": run_id,
            "session_id": sid,
            "scorer_name": task.spec.name,
            "model_id": eff_model_id,
            "scored_at": _utc_now_iso(),
            "auto_skipped": False,
            "label": validated["label"],
            "score": validated["score"],
            "status": validated["status"],
            "summary": validated["summary"],
            "implicated_files": validated["implicated_files"],
            "evidence": validated["evidence"],
        }
        write_atomic_json(task.json_path, score_record, mode=0o600)
        write_atomic(task.md_path, render_score_markdown(score_record), mode=0o600)
        task.err_path.unlink(missing_ok=True)
        with state_lock:
            entry_by_pair_key[pair_key] = _to_index_entry(
                task.session, task.spec, score_record, task.json_path, task.md_path
            )
            _maybe_flush_score_index_locked(force=False)
        if logger is not None:
            logger.info(
                f"[score] {sid} | {task.spec.name} [{eff_model_id}] -> "
                f"{score_record['status']} ({score_record['label']}, score={score_record['score']})"
            )

    def _persist_error_record(
        task: _ScorerTask,
        error_msg: str,
        attempts: int,
        *,
        model_id_override: Optional[str] = None,
        error_code: Optional[str] = None,
        budget_diagnostic: Optional[Dict[str, Any]] = None,
    ) -> None:
        sid = str(task.session.get("session_id") or "")
        pair_key = f"{sid}::{task.spec.name}"
        eff_model_id = model_id_override or format_scorer_model_label(task.spec)
        err_record: Dict[str, Any] = {
            "run_id": run_id,
            "session_id": sid,
            "scorer_name": task.spec.name,
            "model_id": eff_model_id,
            "scored_at": _utc_now_iso(),
            "label": None,
            "score": None,
            "status": "ERROR",
            "error": error_msg,
            "attempts": attempts,
        }
        if error_code:
            err_record["error_code"] = error_code
        if budget_diagnostic is not None:
            err_record["budget_diagnostic"] = budget_diagnostic
        write_atomic_json(task.err_path, err_record, mode=0o600)
        with state_lock:
            entry_by_pair_key[pair_key] = _to_index_entry(
                task.session, task.spec, err_record, task.err_path, None
            )
            _maybe_flush_score_index_locked(force=False)
        if logger is not None:
            plural = "" if attempts == 1 else "s"
            logger.error(
                f"[score] ERROR persisted for {sid} / {task.spec.name} ({attempts} attempt{plural}): {error_msg}"
            )

    def _deadline_exceeded() -> bool:
        return deadline_epoch is not None and (deadline_epoch - time.time()) < GLOBAL_DEADLINE_GUARD_SEC

    def _execute_omp_task(task: _ScorerTask) -> None:
        assert endpoint is not None
        sid = str(task.session.get("session_id") or "")
        model_label = endpoint.model_id

        if cancel_event.is_set():
            return
        if _deadline_exceeded():
            _persist_error_record(
                task,
                f"Explicit --timeout budget (<{int(GLOBAL_DEADLINE_GUARD_SEC)}s remaining) reached before scorer dispatch",
                0,
                model_id_override=model_label,
            )
            return

        base_prompt = render_scorer_prompt(task.tpl, run_id, task.session, paths=eff_paths)
        budget_res = prepare_joint_budgeted_payload(
            session=task.session,
            prompt_text=base_prompt,
            filtered_path=task.session.get("filtered_path"),
            diff_path=task.session.get("diff_path"),
            lane_spec={
                "provider": "colab",
                "model_id": endpoint.served_model_id or endpoint.model_id,
                "live_context_length": endpoint.context_window,
                "is_combined_chat": False,
            },
            budgeted_dir=budgeted_dir,
            persist_budgeted_files=True,
            env=eff_env,
        )
        if not budget_res["fits"]:
            _persist_error_record(
                task,
                str(budget_res["error_message"]),
                0,
                model_id_override=model_label,
                error_code=budget_res["error_code"],
                budget_diagnostic=budget_res["budget_diagnostic"],
            )
            return

        effective_prompt = render_scorer_prompt(
            task.tpl,
            run_id,
            task.session,
            paths=eff_paths,
            overrides={
                "effective_filtered_path": budget_res["effective_filtered_path"],
                "effective_diff_path": budget_res["effective_diff_path"],
            },
        )
        omp_prompt = _append_omp_schema_reminder(
            effective_prompt,
            task.tpl.json_schema_obj,
            list(task.spec.labels.keys()),
        )
        _verify_outbound_payload_clean(
            omp_prompt,
            budget_res.get("effective_filtered_path"),
            budget_res.get("effective_diff_path"),
            label=f"{sid}:{task.spec.name}",
        )

        add_dirs = list(session_add_dirs.get(sid) or [run_dir])
        if budgeted_dir.is_dir() and budgeted_dir not in add_dirs:
            add_dirs.append(budgeted_dir)
        session_dir = internal_transcripts_dir / f"{_sanitize_seg(sid)}__{_sanitize_seg(task.spec.name)}"
        worker_agent_dir = session_dir / ".omp-agent"

        def _record_omp_session_id(omp_sid: str) -> None:
            if omp_sid:
                register_rsi_internal_id(omp_sid, paths=eff_paths)

        res = run_omp_rsi_turn(
            endpoint=endpoint,
            prompt=omp_prompt,
            cwd=task.session_score_dir,
            add_dirs=add_dirs,
            session_dir=session_dir,
            tools=OMP_SCORER_TOOLS,
            max_time_sec=per_call_timeout_sec,
            cancel_event=cancel_event,
            endpoint_mgr=endpoint_mgr,
            agent_dir=worker_agent_dir,
            on_session_id=_record_omp_session_id,
            base_env=eff_env,
        )
        if res.session_id:
            _record_omp_session_id(res.session_id)

        if res.is_rate_limited:
            raise EndpointUnreachableError(
                f"Colab endpoint HTTP 429 / rate limit at {endpoint.endpoint_url}: {res.error}"
            )

        if not res.ok:
            if cancel_event.is_set():
                return
            _persist_error_record(
                task,
                res.error or "omp scorer turn failed",
                1,
                model_id_override=model_label,
            )
            return

        try:
            validated = validate_scorer_output(task.spec, res.response)
            _persist_score_record(task, validated, model_id_override=model_label)
            _checkpoint_completed_session(task.session)
            return
        except ScorerOutputValidationError as first_err:
            first_msg = str(first_err)
            if logger is not None:
                logger.warn(f"[score] Validation failed for {sid} / {task.spec.name} [omp]: {first_msg}")

            if cancel_event.is_set() or (not res.session_id and not session_dir.exists()):
                _persist_error_record(task, first_msg, 1, model_id_override=model_label)
                return

            follow_up_prompt = (
                f"Your previous JSON verdict failed rubric validation: {first_msg}. "
                f"Fix ONLY the missing or invalid field(s) based on what you already inspected "
                f"and return ONLY a single valid JSON object matching the exact schema."
            )
            follow_res = run_omp_rsi_turn(
                endpoint=endpoint,
                prompt=follow_up_prompt,
                cwd=task.session_score_dir,
                add_dirs=add_dirs,
                session_dir=session_dir,
                tools=OMP_SCORER_TOOLS,
                max_time_sec=per_call_timeout_sec,
                resume_session_id=res.session_id,
                continue_session=(res.session_id is None),
                cancel_event=cancel_event,
                endpoint_mgr=endpoint_mgr,
                agent_dir=worker_agent_dir,
                on_session_id=_record_omp_session_id,
            )
            if follow_res.session_id:
                _record_omp_session_id(follow_res.session_id)
            if follow_res.is_rate_limited:
                raise EndpointUnreachableError(
                    f"Colab endpoint HTTP 429 / rate limit at {endpoint.endpoint_url}: {follow_res.error}"
                )
            if not follow_res.ok:
                if cancel_event.is_set():
                    return
                _persist_error_record(
                    task,
                    follow_res.error or first_msg,
                    2,
                    model_id_override=model_label,
                )
                return

            try:
                validated_2 = validate_scorer_output(task.spec, follow_res.response)
                _persist_score_record(task, validated_2, model_id_override=model_label)
                _checkpoint_completed_session(task.session)
            except ScorerOutputValidationError as second_err:
                _persist_error_record(task, str(second_err), 2, model_id_override=model_label)

    def _execute_omp_single_chat_group(group: _SessionGroup) -> None:
        assert endpoint is not None
        sid = str(group.session.get("session_id") or "")
        model_label = endpoint.model_id

        if cancel_event.is_set():
            return
        if _deadline_exceeded():
            for t in group.tasks:
                _persist_error_record(
                    t,
                    f"Explicit --timeout budget (<{int(GLOBAL_DEADLINE_GUARD_SEC)}s remaining) reached before scorer dispatch",
                    0,
                    model_id_override=model_label,
                )
            return

        base_combined_prompt = render_combined_session_scorer_prompt(
            group.tasks, run_id, group.session, paths=eff_paths
        )
        budget_res = prepare_joint_budgeted_payload(
            session=group.session,
            prompt_text=base_combined_prompt,
            filtered_path=group.session.get("filtered_path"),
            diff_path=group.session.get("diff_path"),
            lane_spec={
                "provider": "colab",
                "model_id": endpoint.served_model_id or endpoint.model_id,
                "live_context_length": endpoint.context_window,
                "is_combined_chat": True,
            },
            budgeted_dir=budgeted_dir,
            persist_budgeted_files=True,
            env=eff_env,
        )
        if not budget_res["fits"]:
            # FS-011 / FS-023: Per-session overflow isolation — 0 CoT trimmed, 0 LLM calls,
            # watermark unadvanced, batch continues grading all remaining sessions normally!
            for t in group.tasks:
                _persist_error_record(
                    t,
                    str(budget_res["error_message"]),
                    0,
                    model_id_override=model_label,
                    error_code=budget_res["error_code"],
                    budget_diagnostic=budget_res["budget_diagnostic"],
                )
            return

        combined_prompt = render_combined_session_scorer_prompt(
            group.tasks,
            run_id,
            group.session,
            paths=eff_paths,
            overrides={
                "effective_filtered_path": budget_res["effective_filtered_path"],
                "effective_diff_path": budget_res["effective_diff_path"],
            },
        )
        combined_schema_obj = build_combined_scorer_schema_object([t.spec for t in group.tasks])
        omp_prompt = _append_omp_schema_reminder(combined_prompt, combined_schema_obj)
        _verify_outbound_payload_clean(
            omp_prompt,
            budget_res.get("effective_filtered_path"),
            budget_res.get("effective_diff_path"),
            label=sid,
        )

        add_dirs = list(session_add_dirs.get(sid) or [run_dir])
        if budgeted_dir.is_dir() and budgeted_dir not in add_dirs:
            add_dirs.append(budgeted_dir)
        session_dir = internal_transcripts_dir / f"{_sanitize_seg(sid)}__all-scorers"
        worker_agent_dir = session_dir / ".omp-agent"
        cwd = group.tasks[0].session_score_dir

        def _record_omp_group_session_id(omp_sid: str) -> None:
            if omp_sid:
                register_rsi_internal_id(omp_sid, paths=eff_paths)

        res = run_omp_rsi_turn(
            endpoint=endpoint,
            prompt=omp_prompt,
            cwd=cwd,
            add_dirs=add_dirs,
            session_dir=session_dir,
            tools=OMP_SCORER_TOOLS,
            max_time_sec=per_call_timeout_sec,
            cancel_event=cancel_event,
            endpoint_mgr=endpoint_mgr,
            agent_dir=worker_agent_dir,
            on_session_id=_record_omp_group_session_id,
            base_env=eff_env,
        )
        if res.session_id:
            _record_omp_group_session_id(res.session_id)
        if res.is_rate_limited:
            raise EndpointUnreachableError(
                f"Colab endpoint HTTP 429 / rate limit at {endpoint.endpoint_url}: {res.error}"
            )
        if not res.ok:
            if cancel_event.is_set():
                return
            err_msg = res.error or "omp single-chat scorer turn failed"
            for t in group.tasks:
                _persist_error_record(t, err_msg, 1, model_id_override=model_label)
            return

        valid_map, invalid_list = _validate_group_payload(res.response, group.tasks)
        remaining_invalid = list(invalid_list)
        retried_names: set[str] = set()

        if remaining_invalid and not cancel_event.is_set() and (res.session_id or session_dir.exists()):
            retry_tasks = [t for t, _ in remaining_invalid]
            retried_names = {t.spec.name for t in retry_tasks}
            summary_errs = "\n".join(f"- {t.spec.name}: {err}" for t, err in remaining_invalid)
            narrowed_schema_obj = build_combined_scorer_schema_object([t.spec for t in retry_tasks])
            follow_up_base = "\n".join(
                [
                    "The following scorer verdict(s) from your previous JSON response failed rubric validation:",
                    summary_errs,
                    "",
                    f"Fix ONLY those {len(retry_tasks)} check(s) based on what you already inspected and return ONLY a valid JSON object for: {', '.join(t.spec.name for t in retry_tasks)}.",
                ]
            )
            follow_up_prompt = _append_omp_schema_reminder(follow_up_base, narrowed_schema_obj)
            follow_res = run_omp_rsi_turn(
                endpoint=endpoint,
                prompt=follow_up_prompt,
                cwd=cwd,
                add_dirs=add_dirs,
                session_dir=session_dir,
                tools=OMP_SCORER_TOOLS,
                max_time_sec=per_call_timeout_sec,
                resume_session_id=res.session_id,
                continue_session=(res.session_id is None),
                cancel_event=cancel_event,
                endpoint_mgr=endpoint_mgr,
                agent_dir=worker_agent_dir,
                on_session_id=_record_omp_group_session_id,
            )
            if follow_res.session_id:
                _record_omp_group_session_id(follow_res.session_id)
            if follow_res.is_rate_limited:
                raise EndpointUnreachableError(
                    f"Colab endpoint HTTP 429 / rate limit at {endpoint.endpoint_url}: {follow_res.error}"
                )
            if follow_res.ok:
                retry_valid, remaining_invalid = _validate_group_payload(follow_res.response, retry_tasks)
                valid_map.update(retry_valid)
            elif not cancel_event.is_set():
                remaining_invalid = [(t, follow_res.error or err) for t, err in remaining_invalid]

        invalid_by_name = {t.spec.name: err for t, err in remaining_invalid}
        for t in group.tasks:
            ok_pair = valid_map.get(t.spec.name)
            if ok_pair is not None:
                _persist_score_record(t, ok_pair[1], model_id_override=model_label)
            else:
                attempts = 2 if t.spec.name in retried_names else 1
                _persist_error_record(
                    t,
                    invalid_by_name.get(t.spec.name, "Missing scorer entry in combined response"),
                    attempts,
                    model_id_override=model_label,
                )
        _checkpoint_completed_session(group.session)

    def _run_omp_lane() -> None:
        if endpoint is None:
            return
        if use_single_chat and fleet == "colab":
            if not omp_single_chat_queue:
                return

            def _single_worker() -> None:
                while not cancel_event.is_set():
                    with state_lock:
                        if omp_endpoint_state["dropped"]:
                            while omp_single_chat_queue:
                                dropped_grp = omp_single_chat_queue.popleft()
                                if failover_policy == "fallback-agy":
                                    agy_single_chat_queue.append(dropped_grp)
                                else:
                                    omp_endpoint_state["unscheduled_count"] += len(dropped_grp.tasks)
                                    sid_u = str(dropped_grp.session.get("session_id") or "")
                                    if sid_u:
                                        unfinished_sessions_for_queue[sid_u] = dropped_grp.session
                            return
                        if not omp_single_chat_queue:
                            return
                        grp = omp_single_chat_queue.popleft()
                    try:
                        _execute_omp_single_chat_group(grp)
                    except EndpointUnreachableError as exc:
                        with state_lock:
                            if failover_policy == "fallback-agy":
                                if not omp_endpoint_state["fallback_used"]:
                                    omp_endpoint_state["fallback_used"] = True
                                    if logger is not None:
                                        logger.warn(
                                            f"[score] Explicit --failover fallback-agy activated mid-batch due to {exc}"
                                        )
                                omp_endpoint_state["dropped"] = True
                                agy_single_chat_queue.append(grp)
                                while omp_single_chat_queue:
                                    agy_single_chat_queue.append(omp_single_chat_queue.popleft())
                            else:
                                if not omp_endpoint_state["dropped"]:
                                    is_term = isinstance(exc, TerminalColdBootError)
                                    omp_endpoint_state["dropped"] = True
                                    omp_endpoint_state["endpoint_url"] = endpoint.endpoint_url
                                    omp_endpoint_state["error"] = str(exc)
                                    omp_endpoint_state["terminal_cold_boot"] = is_term
                                    omp_endpoint_state["already_recorded"] = bool(
                                        getattr(exc, "recorded_in_state", False)
                                    )
                                    omp_endpoint_state["error_code"] = (
                                        exc.error_code
                                        if is_term
                                        else (
                                            "COLAB_MODEL_MISMATCH"
                                            if isinstance(exc, ColabModelMismatchError)
                                            else "COLAB_ENDPOINT_DROPPED"
                                        )
                                    )
                                    if logger is not None:
                                        logger.warn(
                                            f"[score] Colab endpoint/tunnel dropped ({exc}). "
                                            "Tripping omp circuit breaker (0 AGY calls) and preserving completed verdicts."
                                        )
                                omp_endpoint_state["unscheduled_count"] += len(grp.tasks)
                                sid_u = str(grp.session.get("session_id") or "")
                                if sid_u:
                                    unfinished_sessions_for_queue[sid_u] = grp.session
                                while omp_single_chat_queue:
                                    rem = omp_single_chat_queue.popleft()
                                    omp_endpoint_state["unscheduled_count"] += len(rem.tasks)
                                    sid_r = str(rem.session.get("session_id") or "")
                                    if sid_r:
                                        unfinished_sessions_for_queue[sid_r] = rem.session
                        return

            workers = min(colab_concurrency, len(omp_single_chat_queue))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_single_worker) for _ in range(workers)]
                for f in futs:
                    f.result()
            return

        if not omp_queue:
            return

        def _task_worker() -> None:
            while not cancel_event.is_set():
                with state_lock:
                    if omp_endpoint_state["dropped"]:
                        while omp_queue:
                            rem_t = omp_queue.popleft()
                            if failover_policy == "fallback-agy":
                                agy_queue.append(rem_t)
                            else:
                                omp_endpoint_state["unscheduled_count"] += 1
                                sid_r = str(rem_t.session.get("session_id") or "")
                                if sid_r:
                                    unfinished_sessions_for_queue[sid_r] = rem_t.session
                        return
                    if not omp_queue:
                        return
                    task = omp_queue.popleft()
                try:
                    _execute_omp_task(task)
                except EndpointUnreachableError as exc:
                    with state_lock:
                        if failover_policy == "fallback-agy":
                            if not omp_endpoint_state["fallback_used"]:
                                omp_endpoint_state["fallback_used"] = True
                                if logger is not None:
                                    logger.warn(
                                        f"[score] Explicit --failover fallback-agy activated mid-batch due to {exc}"
                                    )
                            omp_endpoint_state["dropped"] = True
                            agy_queue.append(task)
                            while omp_queue:
                                agy_queue.append(omp_queue.popleft())
                        else:
                            if not omp_endpoint_state["dropped"]:
                                is_term = isinstance(exc, TerminalColdBootError)
                                omp_endpoint_state["dropped"] = True
                                omp_endpoint_state["endpoint_url"] = endpoint.endpoint_url
                                omp_endpoint_state["error"] = str(exc)
                                omp_endpoint_state["terminal_cold_boot"] = is_term
                                omp_endpoint_state["already_recorded"] = bool(
                                    getattr(exc, "recorded_in_state", False)
                                )
                                omp_endpoint_state["error_code"] = (
                                    exc.error_code
                                    if is_term
                                    else (
                                        "COLAB_MODEL_MISMATCH"
                                        if isinstance(exc, ColabModelMismatchError)
                                        else "COLAB_ENDPOINT_DROPPED"
                                    )
                                )
                                if logger is not None:
                                    logger.warn(
                                        f"[score] Colab endpoint/tunnel dropped ({exc}). "
                                        "Tripping omp circuit breaker (0 AGY calls) and preserving completed verdicts."
                                    )
                            omp_endpoint_state["unscheduled_count"] += 1
                            sid_u = str(task.session.get("session_id") or "")
                            if sid_u:
                                unfinished_sessions_for_queue[sid_u] = task.session
                            while omp_queue:
                                rem_t = omp_queue.popleft()
                                omp_endpoint_state["unscheduled_count"] += 1
                                sid_r = str(rem_t.session.get("session_id") or "")
                                if sid_r:
                                    unfinished_sessions_for_queue[sid_r] = rem_t.session
                    return

        workers = min(colab_concurrency, len(omp_queue))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_task_worker) for _ in range(workers)]
            for f in futs:
                f.result()

    def _handle_agy_quota_error(
        err: AgyExecutionError,
        bucket: str,
        *,
        task_count: int,
        requeue_fn: Any,
    ) -> Optional[threading.Event]:
        with state_lock:
            q_state = _get_quota_state(bucket)
            if wait_for_quota and not cancel_event.is_set():
                requeue_fn()
                wait_ev = q_state["wait_event"]
                if wait_ev is None:
                    wait_ev = threading.Event()
                    q_state["wait_event"] = wait_ev
                    wait_sec = (
                        float(err.reset_wait_sec)
                        if (err.reset_wait_sec and err.reset_wait_sec > 0)
                        else DEFAULT_QUOTA_FALLBACK_WAIT_SEC
                    ) + QUOTA_WAIT_BUFFER_SEC
                    if logger is not None:
                        reset_desc = f"resets in {err.reset_text}" if err.reset_text else "unknown reset"
                        logger.warn(
                            f"[score] Quota exhausted for '{bucket}' ({reset_desc}). "
                            f"--wait-for-quota enabled: sleeping {int(wait_sec)}s before auto-resuming..."
                        )

                    def _sleeper(ev: threading.Event = wait_ev, secs: float = wait_sec, qs: Dict[str, Any] = q_state) -> None:
                        cancel_event.wait(timeout=secs)
                        with state_lock:
                            qs["wait_event"] = None
                        ev.set()

                    threading.Thread(target=_sleeper, daemon=True).start()
                return wait_ev

            was_tripped = q_state["tripped"]
            q_state["tripped"] = True
            if err.reset_text:
                q_state["reset_text"] = err.reset_text
            if err.reset_wait_sec:
                q_state["reset_wait_sec"] = err.reset_wait_sec
            if err.reset_at_iso:
                q_state["reset_at_iso"] = err.reset_at_iso
            q_state["unscheduled_count"] += task_count
            if not was_tripped and logger is not None:
                reset_summary = (
                    f"resets in {err.reset_text} (~{err.reset_at_iso})"
                    if err.reset_text
                    else "reset time unavailable"
                )
                logger.warn(
                    f"[score] Quota exhausted for '{bucket}' ({reset_summary}). "
                    f"Circuit breaker tripped — stopping new '{bucket}' calls and saving all completed progress."
                )
            return None

    def _execute_agy_task(task: _ScorerTask) -> Optional[threading.Event]:
        sid = str(task.session.get("session_id") or "")
        model_to_use = task.spec.model
        bucket = infer_quota_bucket(model_to_use, "agy")

        if cancel_event.is_set():
            with state_lock:
                _get_quota_state(bucket)["unscheduled_count"] += 1
            return None

        if _deadline_exceeded():
            _persist_error_record(
                task,
                f"Explicit --timeout budget (<{int(GLOBAL_DEADLINE_GUARD_SEC)}s remaining) reached before scorer dispatch",
                0,
            )
            return None

        base_prompt = render_scorer_prompt(task.tpl, run_id, task.session, paths=eff_paths)
        budget_res = prepare_joint_budgeted_payload(
            session=task.session,
            prompt_text=base_prompt,
            filtered_path=task.session.get("filtered_path"),
            diff_path=task.session.get("diff_path"),
            lane_spec={
                "provider": "agy",
                "model_id": model_to_use,
                "is_combined_chat": False,
            },
            budgeted_dir=budgeted_dir,
            persist_budgeted_files=True,
            env=eff_env,
        )
        if not budget_res["fits"]:
            _persist_error_record(
                task,
                str(budget_res["error_message"]),
                0,
                error_code=budget_res["error_code"],
                budget_diagnostic=budget_res["budget_diagnostic"],
            )
            return None
        final_prompt = render_scorer_prompt(
            task.tpl,
            run_id,
            task.session,
            paths=eff_paths,
            overrides={
                "effective_filtered_path": budget_res["effective_filtered_path"],
                "effective_diff_path": budget_res["effective_diff_path"],
            },
        )
        _verify_outbound_payload_clean(
            final_prompt,
            budget_res.get("effective_filtered_path"),
            budget_res.get("effective_diff_path"),
            label=f"{sid}:{task.spec.name}",
        )
        add_dirs = list(session_add_dirs.get(sid) or [run_dir])
        if budgeted_dir.is_dir() and budgeted_dir not in add_dirs:
            add_dirs.append(budgeted_dir)
        active_conv_id: List[Optional[str]] = [None]

        def _capture_conv_id(cid: str) -> None:
            if cid:
                active_conv_id[0] = cid
                register_rsi_internal_id(cid, paths=eff_paths)

        try:
            agy_res = run_agy_stream_json(
                prompt=final_prompt,
                model=model_to_use,
                json_schema=task.tpl.json_schema,
                add_dirs=add_dirs,
                cwd=task.session_score_dir,
                timeout_sec=per_call_timeout_sec,
                cancel_event=cancel_event,
                on_conversation_id=_capture_conv_id,
                paths=eff_paths,
            )
            if agy_res.conversation_id and not active_conv_id[0]:
                active_conv_id[0] = agy_res.conversation_id

            raw_payload = (
                agy_res.structured_output if agy_res.structured_output is not None else agy_res.response_text
            )
            try:
                validated = validate_scorer_output(task.spec, raw_payload)
                _persist_score_record(task, validated)
                _checkpoint_completed_session(task.session)
                return None
            except ScorerOutputValidationError as val_err:
                first_msg = str(val_err)
                if logger is not None:
                    logger.warn(f"[score] Semantic validation failed for {sid} / {task.spec.name}: {first_msg}")
                if not active_conv_id[0] or cancel_event.is_set():
                    _persist_error_record(task, first_msg, 1)
                    return None

                follow_up_prompt = (
                    f"Your previous JSON verdict failed rubric validation: {first_msg}. "
                    f"Fix ONLY the missing or invalid field(s) based on what you already inspected "
                    f"and return ONLY a valid JSON object matching the enforced schema."
                )
                follow_res = run_agy_stream_json(
                    prompt=follow_up_prompt,
                    model=model_to_use,
                    json_schema=task.tpl.json_schema,
                    add_dirs=add_dirs,
                    cwd=task.session_score_dir,
                    timeout_sec=per_call_timeout_sec,
                    resume_conversation_id=active_conv_id[0],
                    cancel_event=cancel_event,
                    on_conversation_id=_capture_conv_id,
                    paths=eff_paths,
                )
                follow_payload = (
                    follow_res.structured_output
                    if follow_res.structured_output is not None
                    else follow_res.response_text
                )
                try:
                    validated_2 = validate_scorer_output(task.spec, follow_payload)
                    _persist_score_record(task, validated_2)
                    _checkpoint_completed_session(task.session)
                except ScorerOutputValidationError as second_err:
                    _persist_error_record(task, str(second_err), 2)
                return None
        except SecretRedactionError:
            raise
        except AgyExecutionError as err:
            if err.conversation_id and not active_conv_id[0]:
                active_conv_id[0] = err.conversation_id
            if err.is_quota_exhausted:
                return _handle_agy_quota_error(
                    err,
                    err.quota_bucket or bucket,
                    task_count=1,
                    requeue_fn=lambda: agy_queue.appendleft(task),
                )
            if cancel_event.is_set():
                with state_lock:
                    _get_quota_state(bucket)["unscheduled_count"] += 1
                return None
            _persist_error_record(task, str(err), 1)
            return None
        except Exception as exc:
            if cancel_event.is_set():
                return None
            _persist_error_record(task, str(exc), 1)
            return None
        finally:
            if active_conv_id[0]:
                archive_and_clean_rsi_conversation(
                    conversation_id=active_conv_id[0],
                    run_id=run_id,
                    label=f"{sid}__{task.spec.name}",
                    logger=logger,
                    paths=eff_paths,
                )

    def _execute_agy_single_chat_group(group: _SessionGroup) -> Optional[threading.Event]:
        sid = str(group.session.get("session_id") or "")
        model_to_use = SINGLE_CHAT_SCORER_MODEL
        bucket = infer_quota_bucket(model_to_use, "agy")

        if cancel_event.is_set():
            with state_lock:
                _get_quota_state(bucket)["unscheduled_count"] += len(group.tasks)
            return None

        if _deadline_exceeded():
            for t in group.tasks:
                _persist_error_record(
                    t,
                    f"Explicit --timeout budget (<{int(GLOBAL_DEADLINE_GUARD_SEC)}s remaining) reached before scorer dispatch",
                    0,
                    model_id_override=model_to_use,
                )
            return None

        base_combined_prompt = render_combined_session_scorer_prompt(
            group.tasks, run_id, group.session, paths=eff_paths
        )
        budget_res = prepare_joint_budgeted_payload(
            session=group.session,
            prompt_text=base_combined_prompt,
            filtered_path=group.session.get("filtered_path"),
            diff_path=group.session.get("diff_path"),
            lane_spec={
                "provider": "agy",
                "model_id": model_to_use,
                "is_combined_chat": True,
            },
            budgeted_dir=budgeted_dir,
            persist_budgeted_files=True,
            env=eff_env,
        )
        if not budget_res["fits"]:
            for t in group.tasks:
                _persist_error_record(
                    t,
                    str(budget_res["error_message"]),
                    0,
                    model_id_override=model_to_use,
                    error_code=budget_res["error_code"],
                    budget_diagnostic=budget_res["budget_diagnostic"],
                )
            return None
        combined_prompt = render_combined_session_scorer_prompt(
            group.tasks,
            run_id,
            group.session,
            paths=eff_paths,
            overrides={
                "effective_filtered_path": budget_res["effective_filtered_path"],
                "effective_diff_path": budget_res["effective_diff_path"],
            },
        )
        _verify_outbound_payload_clean(
            combined_prompt,
            budget_res.get("effective_filtered_path"),
            budget_res.get("effective_diff_path"),
            label=sid,
        )
        combined_schema = build_combined_scorer_json_schema([t.spec for t in group.tasks])
        add_dirs = list(session_add_dirs.get(sid) or [run_dir])
        if budgeted_dir.is_dir() and budgeted_dir not in add_dirs:
            add_dirs.append(budgeted_dir)
        cwd = group.tasks[0].session_score_dir
        active_conv_id: List[Optional[str]] = [None]

        def _capture_conv_id(cid: str) -> None:
            if cid:
                active_conv_id[0] = cid
                register_rsi_internal_id(cid, paths=eff_paths)

        try:
            agy_res = run_agy_stream_json(
                prompt=combined_prompt,
                model=model_to_use,
                json_schema=combined_schema,
                add_dirs=add_dirs,
                cwd=cwd,
                timeout_sec=per_call_timeout_sec,
                cancel_event=cancel_event,
                on_conversation_id=_capture_conv_id,
                paths=eff_paths,
            )
            if agy_res.conversation_id and not active_conv_id[0]:
                active_conv_id[0] = agy_res.conversation_id

            raw_payload = (
                agy_res.structured_output if agy_res.structured_output is not None else agy_res.response_text
            )
            valid_map, invalid_list = _validate_group_payload(raw_payload, group.tasks)
            remaining_invalid = list(invalid_list)
            retried_names: set[str] = set()

            if remaining_invalid and active_conv_id[0] and not cancel_event.is_set():
                retry_tasks = [t for t, _ in remaining_invalid]
                retried_names = {t.spec.name for t in retry_tasks}
                summary_errs = "\n".join(f"- {t.spec.name}: {err}" for t, err in remaining_invalid)
                narrowed_schema = build_combined_scorer_json_schema([t.spec for t in retry_tasks])
                follow_up_prompt = "\n".join(
                    [
                        "The following scorer verdict(s) from your previous JSON response failed rubric validation:",
                        summary_errs,
                        "",
                        f"Fix ONLY those {len(retry_tasks)} check(s) based on what you already inspected and return ONLY a valid JSON object matching the enforced schema for: {', '.join(t.spec.name for t in retry_tasks)}.",
                    ]
                )
                follow_res = run_agy_stream_json(
                    prompt=follow_up_prompt,
                    model=model_to_use,
                    json_schema=narrowed_schema,
                    add_dirs=add_dirs,
                    cwd=cwd,
                    timeout_sec=per_call_timeout_sec,
                    resume_conversation_id=active_conv_id[0],
                    cancel_event=cancel_event,
                    on_conversation_id=_capture_conv_id,
                    paths=eff_paths,
                )
                follow_payload = (
                    follow_res.structured_output
                    if follow_res.structured_output is not None
                    else follow_res.response_text
                )
                retry_valid, remaining_invalid = _validate_group_payload(follow_payload, retry_tasks)
                valid_map.update(retry_valid)

            invalid_by_name = {t.spec.name: err for t, err in remaining_invalid}
            for t in group.tasks:
                ok_pair = valid_map.get(t.spec.name)
                if ok_pair is not None:
                    _persist_score_record(t, ok_pair[1], model_id_override=model_to_use)
                else:
                    attempts = 2 if t.spec.name in retried_names else 1
                    _persist_error_record(
                        t,
                        invalid_by_name.get(t.spec.name, "Missing scorer entry in combined response"),
                        attempts,
                        model_id_override=model_to_use,
                    )
            _checkpoint_completed_session(group.session)
            return None
        except SecretRedactionError:
            raise
        except AgyExecutionError as err:
            if err.conversation_id and not active_conv_id[0]:
                active_conv_id[0] = err.conversation_id
            if err.is_quota_exhausted:
                return _handle_agy_quota_error(
                    err,
                    err.quota_bucket or bucket,
                    task_count=len(group.tasks),
                    requeue_fn=lambda: agy_single_chat_queue.appendleft(group),
                )
            if cancel_event.is_set():
                with state_lock:
                    _get_quota_state(bucket)["unscheduled_count"] += len(group.tasks)
                return None
            for t in group.tasks:
                _persist_error_record(t, str(err), 1, model_id_override=model_to_use)
            return None
        except Exception as exc:
            if cancel_event.is_set():
                return None
            for t in group.tasks:
                _persist_error_record(t, str(exc), 1, model_id_override=model_to_use)
            return None
        finally:
            if active_conv_id[0]:
                archive_and_clean_rsi_conversation(
                    conversation_id=active_conv_id[0],
                    run_id=run_id,
                    label=f"{sid}__all-scorers",
                    logger=logger,
                    paths=eff_paths,
                )

    def _run_agy_lane() -> None:
        if use_single_chat and agy_single_chat_queue:
            bucket = infer_quota_bucket(SINGLE_CHAT_SCORER_MODEL, "agy")

            def _single_worker() -> None:
                while not cancel_event.is_set():
                    wait_ev: Optional[threading.Event] = None
                    with state_lock:
                        q_state = _get_quota_state(bucket)
                        if q_state["wait_event"] is not None:
                            wait_ev = q_state["wait_event"]
                        elif q_state["tripped"]:
                            while agy_single_chat_queue:
                                rem = agy_single_chat_queue.popleft()
                                q_state["unscheduled_count"] += len(rem.tasks)
                            return
                        elif not agy_single_chat_queue:
                            return
                        else:
                            grp = agy_single_chat_queue.popleft()
                    if wait_ev is not None:
                        wait_ev.wait()
                        continue
                    returned_wait = _execute_agy_single_chat_group(grp)
                    if returned_wait is not None:
                        returned_wait.wait()

            workers = min(agy_concurrency, len(agy_single_chat_queue))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_single_worker) for _ in range(workers)]
                for f in futs:
                    f.result()
            return

        if not agy_queue:
            return

        def _task_worker() -> None:
            while not cancel_event.is_set():
                wait_ev: Optional[threading.Event] = None
                task: Optional[_ScorerTask] = None
                with state_lock:
                    if not agy_queue:
                        return
                    candidate = agy_queue.popleft()
                    bucket = infer_quota_bucket(candidate.spec.model, "agy")
                    q_state = _get_quota_state(bucket)
                    if q_state["wait_event"] is not None:
                        agy_queue.appendleft(candidate)
                        wait_ev = q_state["wait_event"]
                    elif q_state["tripped"]:
                        q_state["unscheduled_count"] += 1
                        continue
                    else:
                        task = candidate
                if wait_ev is not None:
                    wait_ev.wait()
                    continue
                if task is not None:
                    returned_wait = _execute_agy_task(task)
                    if returned_wait is not None:
                        returned_wait.wait()

        workers = min(agy_concurrency, len(agy_queue))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_task_worker) for _ in range(workers)]
            for f in futs:
                f.result()

    # Phase 2b: Execute active lanes concurrently (and run explicit fallback-agy if tripped mid-batch)
    secret_breach_aborted = False
    try:
        has_omp_work = endpoint is not None and bool(omp_single_chat_queue or omp_queue)
        has_agy_work = bool(agy_single_chat_queue or agy_queue)
        if has_omp_work and has_agy_work:
            with ThreadPoolExecutor(max_workers=2) as lane_pool:
                f_omp = lane_pool.submit(_run_omp_lane)
                f_agy = lane_pool.submit(_run_agy_lane)
                f_omp.result()
                f_agy.result()
        elif has_omp_work:
            _run_omp_lane()
        elif has_agy_work:
            _run_agy_lane()

        if failover_policy == "fallback-agy" and bool(agy_single_chat_queue or agy_queue):
            _run_agy_lane()
    except SecretRedactionError:
        secret_breach_aborted = True
        raise
    finally:
        # Persist shared provider cooldown once per run on Colab unavailability when not falling back to AGY
        if omp_endpoint_state["dropped"] and failover_policy != "fallback-agy":
            try:
                eff_code = str(omp_endpoint_state.get("error_code") or "COLAB_UNAVAILABLE")
                record_provider_cooldown(
                    "platodoom-colab",
                    reason=eff_code,
                    reason_code=eff_code,
                    reason_detail=str(omp_endpoint_state.get("error") or ""),
                    terminal_cold_boot=bool(omp_endpoint_state.get("terminal_cold_boot")),
                    increment_failure=not bool(omp_endpoint_state.get("already_recorded")),
                    paths=eff_paths,
                )
                omp_endpoint_state["cooldown_recorded"] = True
            except Exception:
                pass

        # Phase 2c: Deterministic final atomic `0o600` score-index.json flush (0 writes on secret breach)
        if not secret_breach_aborted:
            with state_lock:
                final_score_index = _assemble_score_index(include_pause_meta=True)
                write_atomic_json(score_index_path, final_score_index, mode=0o600)

    # Park unfinished sessions in resume-queue.json on Colab drop / mismatch / 429 when failover == 'queue'
    if (
        unfinished_sessions_for_queue
        and failover_policy == "queue"
        and not no_watermark
    ):
        queue_items = [
            {
                "session_id": sid_u,
                "run_id": run_id,
                "reason": str(omp_endpoint_state.get("error") or "colab_endpoint_unavailable"),
                "source": str(sess_u.get("source") or "platodoom-interactive"),
                "primary_path": sess_u.get("filtered_path") or sess_u.get("transcript_path"),
                "workspace_path": sess_u.get("workspace_path"),
            }
            for sid_u, sess_u in unfinished_sessions_for_queue.items()
        ]
        enqueue_resume_sessions(queue_items, paths=eff_paths)

    # Safe watermark commit: strictly sessions with 10/10 non-ERROR entries
    quota_paused = final_score_index.get("quota_paused")
    endpoint_paused = final_score_index.get("endpoint_paused")
    if not scorer_filter and not no_watermark:
        completed_session_ids: List[str] = []
        merged_all = dict(prior_entries_map)
        merged_all.update(entry_by_pair_key)
        for session in target_sessions:
            sid = str(session.get("session_id") or "")
            all_present = True
            has_error = False
            for spec in SCORERS:
                ent = merged_all.get(f"{sid}::{spec.name}")
                if ent is None:
                    all_present = False
                    break
                if ent.get("status") == "ERROR":
                    has_error = True
                    break
            if all_present and not has_error:
                completed_session_ids.append(sid)

        advance_last_run = (
            (not quota_paused)
            and (not endpoint_paused)
            and (not cancel_event.is_set())
            and (not session_filter)
        )
        if completed_session_ids or advance_last_run:
            commit_scored_sessions(
                run_id=run_id,
                completed_session_ids=completed_session_ids,
                no_watermark=no_watermark,
                advance_last_run=advance_last_run,
                paths=eff_paths,
            )

    if quota_paused and logger is not None:
        logger.warn(
            f"[score] Paused cleanly due to quota limit ({quota_paused['remaining_tasks']} remaining). "
            f"All completed scores saved to {score_index_path}. Resume with:\n  {quota_paused['resume_command']}"
        )
    if endpoint_paused and logger is not None:
        logger.warn(
            f"[score] Paused cleanly due to Colab endpoint drop ({endpoint_paused['remaining_tasks']} remaining). "
            f"All completed scores saved to {score_index_path}. Resume with:\n  {endpoint_paused['resume_command']}"
        )

    return final_score_index
