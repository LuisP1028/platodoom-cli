"""Thin 3-pass cross-artifact secret scrubbing & fail-fast canary coordinator for `platodoom rsi`.

Reuses `platodoom.security` (`redact_secrets_strict`, `assert_no_unredacted_secrets`,
`SecretRedactionError`) directly — zero duplicated regex engines.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Set, Tuple

from platodoom.security import (
    SecretRedactionError,
    _is_safe_sentinel_value,
    assert_no_unredacted_secrets,
    redact_secrets_strict,
)

DEFAULT_PLACEHOLDER = "[REDACTED_SECRET]"


@dataclass(frozen=True)
class ScrubPairResult:
    chat_text: str
    diff_text: Optional[str]
    chat_redactions: int
    diff_redactions: int


def propagate_redacted_literals(
    text: str,
    literals_set: Set[str],
    placeholder: str = DEFAULT_PLACEHOLDER,
) -> Tuple[str, int]:
    """Pass 2: replaces every bare occurrence of previously discovered high-entropy secret literals
    (sorted longest-first) across `text`."""
    if not isinstance(text, str) or not text or not literals_set:
        return (text if isinstance(text, str) else ""), 0

    candidates = sorted(
        (
            lit
            for lit in literals_set
            if isinstance(lit, str) and len(lit) >= 10 and not _is_safe_sentinel_value(lit)
        ),
        key=len,
        reverse=True,
    )
    out = text
    count = 0
    for lit in candidates:
        if lit not in out:
            continue
        occurrences = out.count(lit)
        if occurrences > 0:
            out = out.replace(lit, placeholder)
            count += occurrences
    return out, count


def scrub_and_verify_pair(
    chat_text: str = "",
    diff_text: Optional[str] = None,
    *,
    chat_label: str = "filtered_chat",
    diff_label: str = "code_diff",
    placeholder: str = DEFAULT_PLACEHOLDER,
    post_redact_hook: Optional[
        Callable[[Dict[str, Optional[str]]], Optional[Dict[str, Optional[str]]]]
    ] = None,
) -> ScrubPairResult:
    """Coordinated 3-pass scrubber across a session's filtered chat and attached code diff:
      - Pass 1: 7-class redaction on BOTH chat_text and diff_text collecting into one shared literals set.
      - Pass 2: Cross-artifact bare literal propagation across BOTH artifacts.
      - Pass 3: Fail-fast canary assertion on BOTH artifacts BEFORE any disk write or network send.
    """
    shared_literals: Set[str] = set()

    chat_str = chat_text if isinstance(chat_text, str) else str(chat_text or "")
    chat_p1, chat_c1 = redact_secrets_strict(
        chat_str,
        placeholder=placeholder,
        collect_literals=shared_literals,
    )

    has_diff = isinstance(diff_text, str) and len(diff_text) > 0
    if has_diff:
        diff_p1, diff_c1 = redact_secrets_strict(
            diff_text,
            placeholder=placeholder,
            collect_literals=shared_literals,
        )
    else:
        diff_p1 = "" if diff_text == "" else None
        diff_c1 = 0

    chat_p2, chat_c2 = propagate_redacted_literals(chat_p1, shared_literals, placeholder)
    if has_diff and isinstance(diff_p1, str):
        diff_p2, diff_c2 = propagate_redacted_literals(diff_p1, shared_literals, placeholder)
    else:
        diff_p2, diff_c2 = diff_p1, 0

    final_chat = chat_p2
    final_diff = diff_p2

    if callable(post_redact_hook):
        hooked = post_redact_hook({"chat_text": final_chat, "diff_text": final_diff})
        if isinstance(hooked, dict):
            if hooked.get("chat_text") is not None:
                final_chat = str(hooked["chat_text"])
            if "diff_text" in hooked:
                final_diff = hooked["diff_text"]

    assert_no_unredacted_secrets(final_chat, artifact_label=chat_label)
    if isinstance(final_diff, str) and final_diff:
        assert_no_unredacted_secrets(final_diff, artifact_label=diff_label)

    return ScrubPairResult(
        chat_text=final_chat,
        diff_text=final_diff,
        chat_redactions=chat_c1 + chat_c2,
        diff_redactions=diff_c1 + diff_c2,
    )


__all__ = [
    "DEFAULT_PLACEHOLDER",
    "ScrubPairResult",
    "SecretRedactionError",
    "assert_no_unredacted_secrets",
    "propagate_redacted_literals",
    "redact_secrets_strict",
    "scrub_and_verify_pair",
]
