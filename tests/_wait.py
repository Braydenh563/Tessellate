"""A polling wait for tests that watch another thread (L-world-class-772)."""

from __future__ import annotations

import time
from typing import Any, Callable


def wait_for(cond: Callable[[], Any], timeout: float = 2.0) -> bool:
    """True once `cond()` holds within `timeout` seconds. The condition is read once more at the deadline: a
    waiting thread that was descheduled past it (a loaded CI worker, a full GC) must not report a timeout for a
    condition it never looked at."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return bool(cond())
