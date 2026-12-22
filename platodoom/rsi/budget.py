"""FS-011 CoT-Immutable Joint Context Budgeter for `platodoom rsi`.

Computes combined token usage across:
  filtered_chat + redacted_diff + scorer_prompt + visual_text + system_overhead + output_reserve
against the target scorer model's real serving context window (live `/v1/models` `max_model_len`,
`platodoom.catalog` model metadata, env override, or provider default).

Hard Invariant:
  - NEVER trims, summarizes, or drops a single byte of Chain of Thought (`THINKING:` blocks).
  - Shrinks ONLY bounded non-CoT elements (oversized diffs first via `budget_unified_diff`,
    then non-CoT chat caps: user walls, reply previews keeping exact `(chars=N, lines=M)`, Blackboard).
  - If verbatim CoT + minimal non-CoT + prompt + overhead + reserve STILL exceed the target
    model's context window, fails fast for THAT SESSION ONLY (`error_code: "CONTEXT_WINDOW_EXCEEDED"`).
"""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

from .config import SCORER_BUDGET_DEFAULTS, is_test_file_path
from .filter import TIGHT_RENDER_CAPS
from .fs_utils import ensure_dir_cached, file_exists, write_atomic
from .secret_guard import assert_no_unredacted_secrets

BYTES_PER_TOKEN = float(SCORER_BUDGET_DEFAULTS["BYTES_PER_TOKEN"])

_SECTION_START_RE = re.compile(
    r"^(?:\[T\d+(?:\.S\d+)?\s*\|\s*L[^\]]+\]\s+(?:USER:|THINKING:|TOOL\s|ASSISTANT\s+\(chars=\d+,\s*lines=\d+\):|ERROR:|TURN_TERMINATED:)|"
    r"\[REPEATED\s+\d+x|\[TRUNCATED_JSONL_TAIL\b|## Sandcastle Blackboard Summary)"
)
_THINKING_HEADER_RE = re.compile(r"^\[T\d+\.S\d+\s*\|\s*L[^\]]+\]\s+THINKING:")
_USER_HEADER_RE = re.compile(r"^\[T\d+\s*\|\s*L[^\]]+\]\s+USER:")
_ASSISTANT_HEADER_RE = re.compile(r"^\[T\d+\s*\|\s*L[^\]]+\]\s+ASSISTANT\s+\(chars=\d+,\s*lines=\d+\):")
_TOOL_HEADER_RE = re.compile(r"^\[T\d+\.S\d+\s*\|\s*L[^\]]+\]\s+TOOL\s")
_RAW_LINE_TAG_RE = re.compile(r"\|\s*(L\d+)")


def estimate_tokens(text_or_bytes: Union[str, int, float, None]) -> int:
    """Conservative UTF-8 byte-to-token estimator (`ceil(utf8_bytes / 3.2)`)."""
    if isinstance(text_or_bytes, (int, float)) and not isinstance(text_or_bytes, bool):
        if not math.isfinite(float(text_or_bytes)) or float(text_or_bytes) <= 0:
            return 0
        return int(math.ceil(float(text_or_bytes) / BYTES_PER_TOKEN))
    if not isinstance(text_or_bytes, str) or not text_or_bytes:
        return 0
    return int(math.ceil(len(text_or_bytes.encode("utf-8")) / BYTES_PER_TOKEN))


def _lookup_catalog_context_window(model_id: str) -> Optional[int]:
    """Queries `platodoom.catalog.resolve_model_profile` cleanly without custom VRAM/KV math."""
    clean = str(model_id or "").strip()
    if not clean or clean.lower() in ("active", "selected", "unknown"):
        return None
    try:
        from platodoom.catalog import get_merged_model_catalog, resolve_model_profile

        profile = resolve_model_profile(clean)
        if isinstance(profile, Mapping):
            ml = profile.get("max_model_len")
            if isinstance(ml, int) and not isinstance(ml, bool) and ml > 0:
                return ml
        catalog = get_merged_model_catalog()
        if isinstance(catalog, Mapping):
            low = clean.lower()
            for alias, prof in catalog.items():
                if not isinstance(prof, Mapping):
                    continue
                hf_id = str(prof.get("hf_repo_id") or "").strip().lower()
                if low == str(alias).lower() or (hf_id and low == hf_id):
                    ml = prof.get("max_model_len")
                    if isinstance(ml, int) and not isinstance(ml, bool) and ml > 0:
                        return ml
    except Exception:
        return None
    return None


def resolve_target_context_window(
    *,
    provider: str = "colab",
    model_id: str = "",
    live_context_length: Optional[int] = None,
    live_context_source: Optional[str] = None,
    is_combined_chat: bool = True,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resolves authoritative serving context window, output reserve, and lane overhead.

    Precedence (zero hand-rolled VRAM/KV equations):
      1. `PLATODOOM_RSI_SCORER_CONTEXT_WINDOW` or `RSI_SCORER_CONTEXT_WINDOW` env override
      2. Live `/v1/models` `max_model_len` (`live_context_length`)
      3. `platodoom.catalog` model metadata (or Gemini/Claude family catalog defaults)
      4. Provider default (`32768` for Colab/omp, `200000` for AGY)
    """
    eff_env = os.environ if env is None else env
    context_window: Optional[int] = None
    source = "default"

    for env_key in ("PLATODOOM_RSI_SCORER_CONTEXT_WINDOW", "RSI_SCORER_CONTEXT_WINDOW"):
        raw_override = eff_env.get(env_key)
        if raw_override is not None and str(raw_override).strip():
            try:
                parsed = int(str(raw_override).strip())
                if parsed > 0:
                    context_window = parsed
                    source = f"env:{env_key}"
                    break
            except ValueError:
                pass

    if (
        context_window is None
        and isinstance(live_context_length, (int, float))
        and not isinstance(live_context_length, bool)
        and live_context_length > 0
    ):
        context_window = int(live_context_length)
        source = live_context_source or f"{provider}:live"

    clean_model = str(model_id or "").strip()
    if context_window is None and clean_model:
        cat_len = _lookup_catalog_context_window(clean_model)
        if cat_len is not None and cat_len > 0:
            context_window = cat_len
            source = "catalog:platodoom"
        else:
            lower = clean_model.lower()
            if lower.startswith("gemini-"):
                context_window = 1_000_000
                source = "catalog:gemini-family"
            elif lower.startswith("claude-"):
                context_window = 200_000
                source = "catalog:claude-family"

    norm_provider = str(provider or "colab").strip().lower()
    if context_window is None:
        if norm_provider in ("colab", "omp", "platodoom-colab"):
            context_window = int(SCORER_BUDGET_DEFAULTS["DEFAULT_COLAB_CONTEXT_WINDOW"])
            source = "default:colab"
        else:
            context_window = int(SCORER_BUDGET_DEFAULTS["DEFAULT_AGY_CONTEXT_WINDOW"])
            source = f"default:{norm_provider}"

    raw_reserve = int(
        SCORER_BUDGET_DEFAULTS["COMBINED_OUTPUT_RESERVE_TOKENS"]
        if is_combined_chat
        else SCORER_BUDGET_DEFAULTS["SINGLE_OUTPUT_RESERVE_TOKENS"]
    )
    max_reserve = max(512, int(context_window * float(SCORER_BUDGET_DEFAULTS["MAX_OUTPUT_RESERVE_FRACTION"])))
    output_reserve_tokens = min(raw_reserve, max_reserve)

    is_tool_lane = norm_provider in ("omp", "agy", "colab", "platodoom-colab")
    system_overhead_tokens = int(
        SCORER_BUDGET_DEFAULTS["TOOL_LANE_OVERHEAD_TOKENS"]
        if is_tool_lane
        else SCORER_BUDGET_DEFAULTS["API_LANE_OVERHEAD_TOKENS"]
    )

    return {
        "context_window": context_window,
        "source": source,
        "output_reserve_tokens": output_reserve_tokens,
        "system_overhead_tokens": system_overhead_tokens,
    }


def _parse_unified_diff_files(diff_text: str) -> List[Dict[str, Any]]:
    lines = diff_text.split("\n")
    files: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    def _finalize(end_line: int) -> None:
        nonlocal current
        if current is None:
            return
        current["line_end"] = end_line
        current["section_text"] = "\n".join(current["lines"])
        files.append(current)
        current = None

    for idx, line in enumerate(lines):
        line_no = idx + 1
        if line.startswith("diff --git "):
            _finalize(line_no - 1)
            b_idx = line.rfind(" b/")
            a_idx = line.find(" a/")
            if b_idx != -1:
                rel_path = line[b_idx + 3 :].strip()
            elif a_idx != -1:
                rel_path = line[a_idx + 3 :].strip()
            else:
                rel_path = f"file_{len(files) + 1}"
            current = {
                "path": rel_path,
                "is_test": is_test_file_path(rel_path),
                "added": 0,
                "removed": 0,
                "line_start": line_no,
                "line_end": line_no,
                "lines": [line],
            }
            continue
        if current is not None:
            current["lines"].append(line)
            if line.startswith("+") and not line.startswith("+++"):
                current["added"] += 1
            elif line.startswith("-") and not line.startswith("---"):
                current["removed"] += 1

    _finalize(len(lines))
    return files


def budget_unified_diff(
    redacted_diff_text: str,
    diff_path: Optional[str],
    max_diff_tokens: int,
) -> Dict[str, Any]:
    """Budgets a redacted unified diff to fit within `max_diff_tokens`, preserving a complete File Index
    with exact raw `L<start>-L<end>` pointers and prioritizing test-file hunks first."""
    if not isinstance(redacted_diff_text, str) or not redacted_diff_text:
        return {
            "text": "",
            "was_budgeted": False,
            "estimated_tokens": 0,
            "total_files": 0,
            "omitted_files": 0,
        }

    full_tokens = estimate_tokens(redacted_diff_text)
    parsed_files = _parse_unified_diff_files(redacted_diff_text)
    total_files = len(parsed_files)

    if full_tokens <= max_diff_tokens:
        return {
            "text": redacted_diff_text,
            "was_budgeted": False,
            "estimated_tokens": full_tokens,
            "total_files": total_files,
            "omitted_files": 0,
        }

    target_budget = max(0, int(max_diff_tokens))
    if target_budget == 0:
        return {
            "text": "",
            "was_budgeted": True,
            "estimated_tokens": 0,
            "total_files": total_files,
            "omitted_files": total_files,
        }

    if total_files == 0:
        max_bytes = max(128, int(target_budget * BYTES_PER_TOKEN) - 160)
        sliced = redacted_diff_text.encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore")
        note = f"\n[... diff truncated to fit context budget; full 0600 diff: {diff_path or 'none'}]\n"
        text = f"{sliced}{note}"
        return {
            "text": text,
            "was_budgeted": True,
            "estimated_tokens": estimate_tokens(text),
            "total_files": 0,
            "omitted_files": 0,
        }

    index_header = [
        f"# Budgeted Code Diff (full 0600 diff: {diff_path or 'none'}, total_files={total_files})",
        "## File Index",
    ]
    index_rows = [
        f"- {f['path']} (+{f['added']}/-{f['removed']}){' [TEST]' if f['is_test'] else ''} [raw L{f['line_start']}-L{f['line_end']}]"
        for f in parsed_files
    ]

    header_lines = list(index_header)
    included_idx = 0
    for row in index_rows:
        candidate = "\n".join([*header_lines, row]) + "\n"
        if estimate_tokens(candidate) > max(64, target_budget - 24):
            break
        header_lines.append(row)
        included_idx += 1

    if included_idx < len(index_rows):
        header_lines.append(
            f"- [... {len(index_rows) - included_idx} more file(s) listed in full 0600 diff: {diff_path or 'none'}]"
        )
    header_lines.extend(["", "## Prioritized Diff Hunks (Test Files First)"])

    out_text = "\n".join(header_lines) + "\n"
    used_tokens = estimate_tokens(out_text)

    ordered = [f for f in parsed_files if f["is_test"]] + [f for f in parsed_files if not f["is_test"]]
    included_hunk_files = 0

    for f in ordered:
        remaining = target_budget - used_tokens
        if remaining <= 40:
            break
        section = f["section_text"] + "\n"
        sec_tokens = estimate_tokens(section)
        if sec_tokens <= remaining:
            out_text += section
            used_tokens = estimate_tokens(out_text)
            included_hunk_files += 1
        else:
            marker = f"\n[... truncated hunks for {f['path']}; raw: {diff_path or 'none'}:L{f['line_start']}-L{f['line_end']}]\n"
            avail_bytes = max(0, int((remaining - estimate_tokens(marker)) * BYTES_PER_TOKEN))
            if avail_bytes >= 160:
                partial_lines: List[str] = []
                acc_bytes = 0
                for ln in f["lines"]:
                    lb = len(ln.encode("utf-8")) + 1
                    if acc_bytes + lb > avail_bytes:
                        break
                    partial_lines.append(ln)
                    acc_bytes += lb
                if len(partial_lines) >= 4:
                    out_text += "\n".join(partial_lines) + marker
                    used_tokens = estimate_tokens(out_text)
                    included_hunk_files += 1
            break

    omitted_files = max(0, total_files - included_hunk_files)
    if omitted_files > 0:
        out_text += (
            f"\n[... {omitted_files} remaining diff file(s) omitted to honor joint context budget; "
            f"inspect raw lines via File Index above in {diff_path or 'none'}]\n"
        )

    return {
        "text": out_text,
        "was_budgeted": True,
        "estimated_tokens": estimate_tokens(out_text),
        "total_files": total_files,
        "omitted_files": omitted_files,
    }


def parse_filtered_markdown_sections(filtered_text: str) -> Dict[str, Any]:
    """Splits a rendered FS-011 filtered Markdown trace into typed sections and measures exact CoT bytes."""
    if not isinstance(filtered_text, str) or not filtered_text:
        return {"sections": [], "cot_bytes": 0, "non_cot_bytes": 0}

    lines = filtered_text.split("\n")
    sections: List[Dict[str, Any]] = []
    current: Dict[str, Any] = {"kind": "header", "header_line": None, "body_lines": []}

    for line in lines:
        if _SECTION_START_RE.match(line):
            sections.append(current)
            if _THINKING_HEADER_RE.match(line):
                kind = "thinking"
            elif _USER_HEADER_RE.match(line):
                kind = "user"
            elif _ASSISTANT_HEADER_RE.match(line):
                kind = "assistant"
            elif line.startswith("## Sandcastle Blackboard Summary"):
                kind = "blackboard"
            elif _TOOL_HEADER_RE.match(line):
                kind = "tool"
            else:
                kind = "other"
            current = {"kind": kind, "header_line": line, "body_lines": []}
        else:
            current["body_lines"].append(line)
    sections.append(current)

    cot_bytes = 0
    total_bytes = len(filtered_text.encode("utf-8"))
    for sec in sections:
        if sec["kind"] == "thinking":
            body_str = "\n".join(sec["body_lines"]).rstrip("\n")
            cot_bytes += len(body_str.encode("utf-8"))

    return {
        "sections": sections,
        "cot_bytes": cot_bytes,
        "non_cot_bytes": max(0, total_bytes - cot_bytes),
    }


def tighten_non_cot_filtered_markdown(
    filtered_text: str,
    raw_primary_path: str = "raw-log",
    caps: Mapping[str, int] = TIGHT_RENDER_CAPS,
) -> str:
    """Tier 2 non-CoT tightening directly on a rendered filtered Markdown trace.

    Hard Invariant: Every `THINKING:` section is copied BYTE-FOR-BYTE VERBATIM.
    """
    parsed = parse_filtered_markdown_sections(filtered_text)
    out_parts: List[str] = []

    for sec in parsed["sections"]:
        kind = sec["kind"]
        header_line = sec["header_line"]
        body_lines = sec["body_lines"]

        if kind == "thinking":
            # 100% VERBATIM — NEVER touch a single byte inside THINKING blocks
            out_parts.append(header_line)
            out_parts.extend(body_lines)
            continue

        if kind in ("header", "tool", "other"):
            if header_line is not None:
                out_parts.append(header_line)
            out_parts.extend(body_lines)
            continue

        if kind == "user":
            out_parts.append(header_line)
            m_line = _RAW_LINE_TAG_RE.search(header_line or "")
            line_tag = m_line.group(1) if m_line else "L?"
            body = "\n".join(body_lines).rstrip()
            user_cap = int(caps["user_max_chars"])
            if len(body) > user_cap:
                kept = body[:user_cap]
                omitted = len(body) - user_cap
                out_parts.append(f"{kept}\n[... budgeted -{omitted} chars; raw: {raw_primary_path}:{line_tag}]")
                out_parts.append("")
            else:
                out_parts.extend(body_lines)
            continue

        if kind == "assistant":
            # Preserve exact `(chars=<N>, lines=<M>)` header line intact for verbosity-scorer
            out_parts.append(header_line)
            m_line = _RAW_LINE_TAG_RE.search(header_line or "")
            line_tag = m_line.group(1) if m_line else "L?"
            body = "\n".join(body_lines).rstrip()
            head_cap = int(caps["reply_head_chars"])
            tail_cap = int(caps["reply_tail_chars"])
            if len(body) > head_cap + tail_cap + 32:
                head = body[:head_cap].rstrip()
                tail = body[-tail_cap:].lstrip()
                out_parts.append(
                    f"{head}\n[... reply preview budgeted; raw: {raw_primary_path}:{line_tag}]\n{tail}"
                )
                out_parts.append("")
            else:
                out_parts.extend(body_lines)
            continue

        if kind == "blackboard":
            out_parts.append(header_line)
            entry_count = 0
            event_count = 0
            in_entries = False
            in_events = False
            max_entries = int(caps["blackboard_max_entries"])
            max_events = int(caps["blackboard_max_events"])
            max_entry_chars = int(caps["blackboard_entry_max_chars"])
            max_event_chars = int(caps["blackboard_event_max_chars"])
            for ln in body_lines:
                if ln.startswith("- entries ("):
                    in_entries = True
                    in_events = False
                    out_parts.append(ln)
                    continue
                if ln.startswith("- key_events ("):
                    in_entries = False
                    in_events = True
                    out_parts.append(ln)
                    continue
                if ln.startswith("- "):
                    in_entries = False
                    in_events = False
                    out_parts.append(ln)
                    continue
                if in_entries and ln.startswith("  - "):
                    entry_count += 1
                    if entry_count <= max_entries:
                        out_parts.append(
                            f"{ln[: max_entry_chars - 3]}..." if len(ln) > max_entry_chars else ln
                        )
                    continue
                if in_events and ln.startswith("  - "):
                    event_count += 1
                    if event_count <= max_events:
                        out_parts.append(
                            f"{ln[: max_event_chars - 3]}..." if len(ln) > max_event_chars else ln
                        )
                    continue
                out_parts.append(ln)

    return "\n".join(out_parts)


def prepare_joint_budgeted_payload(
    *,
    session: Mapping[str, Any],
    prompt_text: str = "",
    filtered_path: Optional[Union[Path, str]] = None,
    diff_path: Optional[Union[Path, str]] = None,
    visual_text: str = "",
    lane_spec: Optional[Mapping[str, Any]] = None,
    budgeted_dir: Optional[Union[Path, str]] = None,
    persist_budgeted_files: bool = True,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """4-Tier CoT-immutable joint context budgeter:
      - Tier 0 (`as_is`)
      - Tier 1 (`diff_budgeted`)
      - Tier 2 (`non_cot_and_diff_budgeted`, CoT 100% verbatim)
      - Tier 3 (`overflow` -> `CONTEXT_WINDOW_EXCEEDED` for this single session only)
    """
    session_id = str(session.get("session_id") or "unknown")
    ls = dict(lane_spec or {})
    resolved_window = resolve_target_context_window(
        provider=str(ls.get("provider") or "colab"),
        model_id=str(ls.get("model_id") or ls.get("modelId") or ""),
        live_context_length=ls.get("live_context_length") or ls.get("liveContextLength"),
        live_context_source=ls.get("live_context_source") or ls.get("liveContextSource"),
        is_combined_chat=bool(ls.get("is_combined_chat", ls.get("isCombinedChat", True))),
        env=env,
    )
    target_model = str(ls.get("model_id") or ls.get("modelId") or "unknown")

    prompt_tokens = estimate_tokens(prompt_text)
    visual_tokens = estimate_tokens(visual_text)
    overhead_tokens = int(resolved_window["system_overhead_tokens"])
    output_reserve_tokens = int(resolved_window["output_reserve_tokens"])
    fixed_tokens = prompt_tokens + visual_tokens + overhead_tokens + output_reserve_tokens

    effective_source_chat_path = str(
        filtered_path
        or session.get("filtered_path")
        or session.get("transcript_path")
        or session.get("sandcastle_log_path")
        or ""
    ) or None
    chat_text = (
        Path(effective_source_chat_path).read_text(encoding="utf-8", errors="replace")
        if effective_source_chat_path and file_exists(effective_source_chat_path)
        else ""
    )

    raw_diff_p = diff_path if diff_path is not None else session.get("diff_path")
    effective_source_diff_path = str(raw_diff_p) if raw_diff_p else None
    diff_text = (
        Path(effective_source_diff_path).read_text(encoding="utf-8", errors="replace")
        if effective_source_diff_path and file_exists(effective_source_diff_path)
        else ""
    )

    chat_breakdown = parse_filtered_markdown_sections(chat_text)
    cot_tokens = estimate_tokens(chat_breakdown["cot_bytes"])
    raw_chat_tokens = estimate_tokens(chat_text)
    raw_non_cot_tokens = max(0, raw_chat_tokens - cot_tokens)
    raw_diff_tokens = estimate_tokens(diff_text)
    raw_total_tokens = fixed_tokens + raw_chat_tokens + raw_diff_tokens
    context_limit = int(resolved_window["context_window"])

    def _build_diag(
        *,
        estimated_total_tokens: int,
        non_cot_chat_tokens: int,
        diff_tokens: int,
        tier: str,
    ) -> Dict[str, Any]:
        return {
            "target_model": target_model,
            "target_context_window": context_limit,
            "context_window_source": resolved_window["source"],
            "tier": tier,
            "estimated_total_tokens": estimated_total_tokens,
            "cot_tokens": cot_tokens,
            "non_cot_chat_tokens": non_cot_chat_tokens,
            "diff_tokens": diff_tokens,
            "prompt_tokens": prompt_tokens,
            "visual_tokens": visual_tokens,
            "system_overhead_tokens": overhead_tokens,
            "output_reserve_tokens": output_reserve_tokens,
        }

    # Tier 0: Fits natively as-is
    if raw_total_tokens <= context_limit:
        return {
            "fits": True,
            "tier": "as_is",
            "error_code": None,
            "error_message": None,
            "effective_filtered_path": effective_source_chat_path,
            "effective_diff_path": effective_source_diff_path,
            "filtered_text": chat_text,
            "diff_text": diff_text,
            "budget_diagnostic": _build_diag(
                estimated_total_tokens=raw_total_tokens,
                non_cot_chat_tokens=raw_non_cot_tokens,
                diff_tokens=raw_diff_tokens,
                tier="as_is",
            ),
        }

    # Tier 1: Shrink ONLY the diff
    remaining_after_full_chat = context_limit - fixed_tokens - raw_chat_tokens
    if raw_diff_tokens > 0 and remaining_after_full_chat >= 0:
        bdiff = budget_unified_diff(diff_text, effective_source_diff_path, remaining_after_full_chat)
        tier1_total = fixed_tokens + raw_chat_tokens + int(bdiff["estimated_tokens"])
        if tier1_total <= context_limit:
            persisted_diff = effective_source_diff_path
            if persist_budgeted_files and budgeted_dir and bdiff["was_budgeted"] and bdiff["text"]:
                ensure_dir_cached(budgeted_dir)
                persisted_diff = str(Path(budgeted_dir) / f"{session_id}.budgeted.patch")
                assert_no_unredacted_secrets(bdiff["text"], artifact_label=f"budgeted_diff:{session_id}")
                write_atomic(persisted_diff, bdiff["text"], fsync_dir=False, mode=0o600)
            return {
                "fits": True,
                "tier": "diff_budgeted",
                "error_code": None,
                "error_message": None,
                "effective_filtered_path": effective_source_chat_path,
                "effective_diff_path": persisted_diff,
                "filtered_text": chat_text,
                "diff_text": bdiff["text"],
                "budget_diagnostic": _build_diag(
                    estimated_total_tokens=tier1_total,
                    non_cot_chat_tokens=raw_non_cot_tokens,
                    diff_tokens=int(bdiff["estimated_tokens"]),
                    tier="diff_budgeted",
                ),
            }

    # Tier 2: Tighten ONLY non-CoT sections (CoT 100% verbatim) + budget diff
    raw_sources = session.get("raw_sources") if isinstance(session.get("raw_sources"), Mapping) else {}
    raw_primary_pointer = str(
        raw_sources.get("primary_path")
        or session.get("transcript_path")
        or effective_source_chat_path
        or "raw-log"
    )
    tightened_chat = tighten_non_cot_filtered_markdown(chat_text, raw_primary_pointer, TIGHT_RENDER_CAPS)
    assert_no_unredacted_secrets(tightened_chat, artifact_label=f"budgeted_chat:{session_id}")

    tight_chat_tokens = estimate_tokens(tightened_chat)
    tight_non_cot_tokens = max(0, tight_chat_tokens - cot_tokens)
    remaining_after_tight_chat = context_limit - fixed_tokens - tight_chat_tokens

    if remaining_after_tight_chat >= 0:
        bdiff = (
            budget_unified_diff(diff_text, effective_source_diff_path, remaining_after_tight_chat)
            if raw_diff_tokens > 0
            else {"text": "", "was_budgeted": False, "estimated_tokens": 0}
        )
        tier2_total = fixed_tokens + tight_chat_tokens + int(bdiff["estimated_tokens"])
        if tier2_total <= context_limit:
            persisted_chat = effective_source_chat_path
            persisted_diff = effective_source_diff_path
            if persist_budgeted_files and budgeted_dir:
                ensure_dir_cached(budgeted_dir)
                persisted_chat = str(Path(budgeted_dir) / f"{session_id}.budgeted.md")
                write_atomic(persisted_chat, tightened_chat, fsync_dir=False, mode=0o600)
                if bdiff["was_budgeted"] and bdiff["text"]:
                    assert_no_unredacted_secrets(bdiff["text"], artifact_label=f"budgeted_diff:{session_id}")
                    persisted_diff = str(Path(budgeted_dir) / f"{session_id}.budgeted.patch")
                    write_atomic(persisted_diff, bdiff["text"], fsync_dir=False, mode=0o600)
            return {
                "fits": True,
                "tier": "non_cot_and_diff_budgeted",
                "error_code": None,
                "error_message": None,
                "effective_filtered_path": persisted_chat,
                "effective_diff_path": persisted_diff,
                "filtered_text": tightened_chat,
                "diff_text": bdiff["text"],
                "budget_diagnostic": _build_diag(
                    estimated_total_tokens=tier2_total,
                    non_cot_chat_tokens=tight_non_cot_tokens,
                    diff_tokens=int(bdiff["estimated_tokens"]),
                    tier="non_cot_and_diff_budgeted",
                ),
            }

    # Tier 3: Physical overflow — fail fast for THIS SINGLE SESSION ONLY (zero CoT trimming!)
    min_diff_tokens = min(raw_diff_tokens, 256) if raw_diff_tokens > 0 else 0
    min_estimated_total = fixed_tokens + tight_chat_tokens + min_diff_tokens
    diagnostic = _build_diag(
        estimated_total_tokens=min_estimated_total,
        non_cot_chat_tokens=tight_non_cot_tokens,
        diff_tokens=min_diff_tokens,
        tier="overflow",
    )
    error_message = (
        f"Session '{session_id}' exceeds target model '{target_model}' context window "
        f"(estimated={min_estimated_total} tokens > limit={context_limit} tokens; "
        f"verbatim CoT={cot_tokens} tokens cannot be trimmed per FS-011). "
        f"Marked ungraded with watermark unadvanced."
    )
    return {
        "fits": False,
        "tier": "overflow",
        "error_code": "CONTEXT_WINDOW_EXCEEDED",
        "error_message": error_message,
        "effective_filtered_path": effective_source_chat_path,
        "effective_diff_path": effective_source_diff_path,
        "filtered_text": None,
        "diff_text": None,
        "budget_diagnostic": diagnostic,
    }
