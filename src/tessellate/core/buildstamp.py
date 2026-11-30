"""Which build and which run is answering: the source commit, the start time and
whether the data directory can be written (L-general-6). Shown by `/health` and
Settings, About, so "is this the code I just changed?" has an answer."""

from __future__ import annotations

import functools
import os
import subprocess
from pathlib import Path

from tessellate.core import clock
from tessellate.core.subproc import NO_WINDOW

_ROOT = Path(__file__).resolve().parents[3]
STARTED_AT = clock.utc().strftime("%Y-%m-%dT%H:%M:%SZ")


@functools.lru_cache(maxsize=1)
def source_commit() -> str:
    """The commit this code was built from: `TESSELLATE_COMMIT` (a packaged build sets it), else
    the checkout's HEAD, else empty. Never raises: a missing git is not a fault."""
    env = os.getenv("TESSELLATE_COMMIT", "").strip()
    if env:
        return env
    if not (_ROOT / ".git").exists():
        return ""
    try:
        out = subprocess.run(
            ["git", "-C", str(_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def data_dir_writable(path: str | os.PathLike[str]) -> bool:
    return os.access(path, os.W_OK | os.X_OK)
