"""Operational interruption error taxonomy and lightweight wall-vs-monotonic sleep/wake monitor."""

from __future__ import annotations

import datetime as _dt
import threading
import time
from typing import Any, Callable, Dict, Optional


class SleepInterruptedError(RuntimeError):
    """Raised when an active factory operation is interrupted by a host sleep/wake transition."""

    def __init__(
        self,
        message: str = "Turn interrupted by host sleep/wake transition",
        *,
        gap_sec: float = 0.0,
    ) -> None:
        super().__init__(message)
        self.is_sleep_interrupted = True
        self.gap_sec = float(gap_sec)


class ShutdownInterruptedError(RuntimeError):
    """Raised when an active factory operation is interrupted by graceful shutdown."""

    def __init__(
        self,
        message: str = "Turn interrupted by graceful factory shutdown",
        *,
        signal_name: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.is_shutdown_interrupted = True
        self.signal_name = signal_name


def is_sleep_interruption_error(err: Any, stop_reason: Any = None) -> bool:
    return bool(
        isinstance(err, SleepInterruptedError)
        or getattr(err, "is_sleep_interrupted", False) is True
        or isinstance(stop_reason, SleepInterruptedError)
        or getattr(stop_reason, "is_sleep_interrupted", False) is True
    )


def is_shutdown_interruption_error(err: Any, stop_reason: Any = None) -> bool:
    return bool(
        isinstance(err, ShutdownInterruptedError)
        or getattr(err, "is_shutdown_interrupted", False) is True
        or isinstance(stop_reason, ShutdownInterruptedError)
        or getattr(stop_reason, "is_shutdown_interrupted", False) is True
    )


def is_operational_interruption_error(err: Any, stop_reason: Any = None) -> bool:
    return is_shutdown_interruption_error(err, stop_reason) or is_sleep_interruption_error(
        err, stop_reason
    )


def get_operational_interruption_error(
    err: Any,
    stop_reason: Any = None,
) -> Optional[RuntimeError]:
    if is_shutdown_interruption_error(err):
        return err if isinstance(err, RuntimeError) else ShutdownInterruptedError(str(err))
    if is_shutdown_interruption_error(stop_reason):
        return (
            stop_reason
            if isinstance(stop_reason, RuntimeError)
            else ShutdownInterruptedError(str(stop_reason))
        )
    if is_sleep_interruption_error(err):
        return err if isinstance(err, RuntimeError) else SleepInterruptedError(str(err))
    if is_sleep_interruption_error(stop_reason):
        return (
            stop_reason
            if isinstance(stop_reason, RuntimeError)
            else SleepInterruptedError(str(stop_reason))
        )
    return None


def throw_if_operational_interruption(
    stop_reason: Any = None,
    err: Any = None,
) -> None:
    interruption = get_operational_interruption_error(err, stop_reason)
    if interruption is not None:
        raise interruption


class SleepWakeMonitor:
    """Compares wall clock (`time.time`) against monotonic clock (`time.monotonic`) to detect sleep/wake."""

    def __init__(
        self,
        *,
        check_interval_sec: float = 5.0,
        wake_gap_threshold_sec: float = 20.0,
        drift_threshold_sec: float = 15.0,
        on_wake: Optional[Callable[[Dict[str, Any]], Any]] = None,
        logger: Any = None,
        wall_fn: Callable[[], float] = time.time,
        mono_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.check_interval_sec = max(0.025, float(check_interval_sec))
        self.wake_gap_threshold_sec = float(wake_gap_threshold_sec)
        self.drift_threshold_sec = float(drift_threshold_sec)
        self._on_wake = on_wake
        self._logger = logger
        self._wall_fn = wall_fn
        self._mono_fn = mono_fn

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._wake_lock = threading.Lock()
        self._recovering = False
        self._wake_count = 0
        self._last_wake_at: Optional[str] = None
        self._last_wall = self._wall_fn()
        self._last_mono = self._mono_fn()

    def _dispatch_wake(self, wake_info: Dict[str, Any]) -> bool:
        if self._stop_event.is_set():
            return False
        if not self._wake_lock.acquire(blocking=False):
            if self._logger is not None and hasattr(self._logger, "info"):
                self._logger.info(
                    "[sleep-wake] Wake recovery already in progress; coalescing overlapping wake trigger."
                )
            return False
        try:
            self._recovering = True
            self._wake_count += 1
            self._last_wake_at = wake_info["detected_at"]
            if self._logger is not None and hasattr(self._logger, "info"):
                self._logger.info(
                    f"[sleep-wake] Detected host wake transition "
                    f"(wall_delta={wake_info['wall_delta_sec']:.2f}s, "
                    f"mono_delta={wake_info['mono_delta_sec']:.2f}s, "
                    f"drift={wake_info['drift_sec']:.2f}s); running recovery..."
                )
            if callable(self._on_wake):
                try:
                    self._on_wake(wake_info)
                except Exception as exc:
                    if self._logger is not None and hasattr(self._logger, "warn"):
                        self._logger.warn(f"[sleep-wake] Wake recovery warning: {exc}")
            return True
        finally:
            self._recovering = False
            self._last_wall = self._wall_fn()
            self._last_mono = self._mono_fn()
            self._wake_lock.release()

    def _check_tick(self) -> None:
        if self._stop_event.is_set():
            return
        cur_wall = self._wall_fn()
        cur_mono = self._mono_fn()
        wall_delta = cur_wall - self._last_wall
        mono_delta = cur_mono - self._last_mono
        drift = abs(wall_delta - mono_delta)

        self._last_wall = cur_wall
        self._last_mono = cur_mono

        if wall_delta > self.wake_gap_threshold_sec or drift > self.drift_threshold_sec:
            detected_at = (
                _dt.datetime.fromtimestamp(cur_wall, tz=_dt.timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            )
            self._dispatch_wake(
                {
                    "wall_delta_sec": wall_delta,
                    "mono_delta_sec": mono_delta,
                    "drift_sec": drift,
                    "detected_at": detected_at,
                    "manual": False,
                }
            )

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.check_interval_sec):
            self._check_tick()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._last_wall = self._wall_fn()
        self._last_mono = self._mono_fn()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="platodoom-afk-sleep-wake",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_sec: float = 2.0) -> None:
        self._stop_event.set()
        t = self._thread
        self._thread = None
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=timeout_sec)

    def trigger_manual_wake_for_test(self, gap_sec: float = 60.0) -> bool:
        detected_at = (
            _dt.datetime.fromtimestamp(self._wall_fn(), tz=_dt.timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
        return self._dispatch_wake(
            {
                "wall_delta_sec": float(gap_sec),
                "mono_delta_sec": self.check_interval_sec,
                "drift_sec": max(0.0, float(gap_sec) - self.check_interval_sec),
                "detected_at": detected_at,
                "manual": True,
            }
        )

    def get_stats(self) -> Dict[str, Any]:
        return {
            "wake_count": self._wake_count,
            "last_wake_at": self._last_wake_at,
            "recovering": self._recovering,
        }
