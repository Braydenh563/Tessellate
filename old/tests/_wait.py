"""A polling wait for tests that watch another thread (L-world-class-772)."""

from __future__ import annotations

import time
from typing import Any, Callable


class Patience:
    """How long a poll keeps looking, in time it could look: `while patience.left():`.

    A deadline on the clock is spent by a pause it had no part in. A CI worker that stood still for 5 s inside the
    first look (main, 2026-12-25, `test_models_api.py`) came back past a 5 s deadline and gave up without a second.
    So one look costs at most `STALL` of the patience, however long the machine took over it."""

    STALL = 0.25

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._spent = 0.0
        self._last = time.monotonic()

    def left(self) -> bool:
        now = time.monotonic()
        self._spent += min(now - self._last, self.STALL)
        self._last = now
        return self._spent < self._seconds


def wait_for(cond: Callable[[], Any], timeout: float = 2.0) -> bool:
    """True once `cond()` holds within `timeout` seconds. The condition is read once more at the deadline: a
    waiting thread that was descheduled past it (a loaded CI worker, a full GC) must not report a timeout for a
    condition it never looked at."""
    patience = Patience(timeout)
    while patience.left():
        if cond():
            return True
        time.sleep(0.005)
    return bool(cond())
