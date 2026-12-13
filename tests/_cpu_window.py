"""A CPU window that cannot be charged for a thread it did not start (L-general-79).

A TestClient request runs the app on a portal thread, so a budget on it must
count the whole process (`time.process_time`), not the calling thread. That
clock also bills any other live thread, so the window first records the
threads that exist, and on exit joins every thread started inside it and
fails if one outlives the join. The budget is read after that: it holds the
request's own threads and nothing that was already running or is left running.
"""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager


class CpuWindow:
    elapsed: float = 0.0


@contextmanager
def cpu_window(join_seconds: float = 30.0):
    before = set(threading.enumerate())
    box = CpuWindow()
    started = time.process_time()
    yield box
    stray = [
        t for t in threading.enumerate() if t not in before and t is not threading.current_thread()
    ]
    for thread in stray:
        thread.join(timeout=join_seconds)
    left = [t.name for t in stray if t.is_alive()]
    assert not left, f"thread outlived the timed window: {left}"
    box.elapsed = time.process_time() - started
