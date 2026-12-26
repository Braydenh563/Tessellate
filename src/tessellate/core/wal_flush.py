"""What was just saved reaches the disk within a second (L-general-4758).

`synchronous=NORMAL` keeps the notebook whole through a power cut but does not
say when a commit is on the disk: that was left to the system. Measured on an
ext4 disk cut off mid-run with a save every 0.2 s: every save of the 25 s
before the cut was gone. `synchronous=FULL` loses none and makes every commit
wait for the disk, a background job's thousands too (0.6 ms became 1.5 ms on
this fast one). Here a commit wakes one thread, which waits `WAIT` for more
and flushes the log once: at most two flushes a second, and none while idle.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import event

#: The longest a finished save waits before it is on its way to the disk.
WAIT = 0.5

_committed = threading.Event()
_lock = threading.Lock()
_stop: threading.Event | None = None


def watch(engine) -> None:  # noqa: ANN001  # an SQLAlchemy engine
    """Every commit on `engine` wakes the flush."""
    event.listen(engine, "commit", lambda _connection: _committed.set())


def flush(log: Path, last: tuple[int, int] | None) -> tuple[int, int] | None:
    """Send `log` to the disk when it changed since `last`; its state then. A read's commit changes nothing."""
    try:
        with open(log, "r+b") as handle:
            now = os.fstat(handle.fileno())
            state = (now.st_mtime_ns, now.st_size)
            if state != last:
                os.fsync(handle.fileno())
            return state
    except OSError:
        return last  # folded into the notebook file, which SQLite flushes itself


def _loop(stop: threading.Event, notebook: Callable[[], Path | None]) -> None:
    last = None
    while not stop.is_set():
        _committed.wait()
        if stop.wait(WAIT):
            return
        _committed.clear()
        path = notebook()
        if path is not None:
            last = flush(Path(f"{path}-wal"), last)


def _end(stop: threading.Event) -> None:
    stop.set()
    _committed.set()


def _running() -> bool:
    return _stop is not None and not _stop.is_set()


def start(notebook: Callable[[], Path | None]) -> None:
    """Start the thread once; the app calls it as it begins to serve. `notebook` names the open file."""
    global _stop
    from tessellate.core import jobs

    with _lock:
        if _running():
            return
        stop = _stop = threading.Event()
    logging.getLogger(__name__).debug("saves are flushed %s s after they commit", WAIT)
    jobs.thread("wal-flush", lambda: _loop(stop, notebook), stop=lambda: _end(stop))
