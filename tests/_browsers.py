"""A browser script at a time per core, across every test process of the run (L-general-7502).

Each browser test module starts its own, some four at once, so four xdist workers put sixteen Chromiums on four
cores: scripts ran past their timeouts and workers went down. A slot is a file lock, so it holds between processes
and goes with one that dies. A script's `timeout` is counted from when it starts, not from when it began to wait."""

from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: CI runs the browser tests on Linux
    fcntl = None

SLOTS = max(2, os.cpu_count() or 2)


@contextlib.contextmanager
def slot(folder: Path | None = None, slots: int = SLOTS):
    """Hold one of `slots` places until the block ends."""
    if fcntl is None:
        yield
        return
    folder = folder or Path(tempfile.gettempdir()) / f"tessellate-browser-slots-{os.getuid()}"
    folder.mkdir(exist_ok=True)
    while True:
        for index in range(slots):
            handle = (folder / str(index)).open("w")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.close()
                continue
            try:
                yield
            finally:
                handle.close()
            return
        time.sleep(0.2)


def browser_run(*args, **kwargs) -> subprocess.CompletedProcess:
    """`subprocess.run` for a script that opens a browser."""
    with slot():
        return subprocess.run(*args, **kwargs)  # noqa: S603, PLW1510
