"""Native Recursive Self-Improvement (RSI) outer loop for platodoom-cli (`platodoom rsi`)."""

from __future__ import annotations

from typing import Any

__all__ = ["run_rsi_cli"]


def __getattr__(name: str) -> Any:
    if name == "run_rsi_cli":
        from platodoom.rsi.cli import run_rsi_cli

        return run_rsi_cli
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
