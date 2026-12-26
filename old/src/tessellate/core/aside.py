"""A file the app cannot read is kept beside itself, never deleted or written over.

Apart from `core/selfcheck.py`, which reports it, because a restore
(`core/backup.py`) keeps a damaged notebook the same way and the report reads
the backups: one module for both would be an import cycle.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from tessellate.core import clock


def _now() -> datetime:
    """The clock, one seam for the tests' fixed one."""
    return clock.utc()


def _stamp() -> str:
    return _now().strftime("%Y%m%d-%H%M%S")


def set_aside(path: Path, label: str) -> Path:
    """Rename an unreadable file beside itself, never over another one.

    A rename, not a copy: the bytes are exactly what was there, and the app
    then starts as if the file were missing. `label` names why."""
    stem = f"{path.name}.{label}-{_stamp()}"
    target = path.with_name(stem)
    number = 1
    while target.exists():
        number += 1
        target = path.with_name(f"{stem}-{number}")
    os.replace(path, target)
    return target


def kept_beside(notebook: Path) -> list[Path]:
    """The notebooks kept beside this one under any label, and an older version's not looked at yet (`older_notebook`)."""
    aside = [path for path in notebook.parent.glob("*.db.*-*") if not path.name.endswith(("-wal", "-shm")) and ".db.partial" not in path.name]
    others = [path for path in notebook.parent.glob("*.db") if path.name != notebook.name]
    return [path for path in sorted([*aside, *others]) if path.is_file()]


def set_aside_database(db_path: Path, label: str = "damaged") -> Path:
    """`set_aside` for a damaged notebook and its two sidecars, which left
    beside a good copy would replay the damaged pages onto it."""
    kept = set_aside(db_path, label)
    for suffix in ("-wal", "-shm"):
        side = db_path.with_name(db_path.name + suffix)
        if side.exists():
            os.replace(side, kept.with_name(kept.name + suffix))
    return kept
