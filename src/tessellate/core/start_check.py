"""Before the notebook is opened: can it be written, and is it free?

A full disk, a folder turned read-only and a file held by a backup or an
antivirus each stopped the app with a traceback, or on the desktop with no
window at all (w-soak-1222). None of them touches a note. So each is one
sentence: what happened, that the notes are safe, and what to do; and a file
that is only held for a while is waited for.
"""

from __future__ import annotations

import errno
import os
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from tessellate.core import spare_room, startup_status

#: Room SQLite needs beside the notebook to open it at all: the shared-memory
#: file and the first pages of the log.
ROOM = 256 * 1024
#: How long a start waits for a program that holds the file: under the loading
#: window's own 45 s, so the window says this and not that nothing answered.
WAIT = 35.0
_FULL = {errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)}

NEWER = (
    "This notebook was last opened by a newer Tessellate, which this version cannot read. "
    "Your notes are safe. Install the newest version, then open it again."
)


class CannotOpenError(RuntimeError):
    """The notebook cannot be opened now. The words are for the person."""


def _probe(path: Path) -> None:
    with path.open("xb") as probe:
        probe.write(b"\0" * ROOM)


def folder_trouble(data_dir: Path) -> str:
    """One sentence when the notebook's folder cannot be written, else ""."""
    path = Path(data_dir) / f".start-{uuid.uuid4().hex}.tmp"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            _probe(path)
        except OSError as refused:
            if refused.errno not in _FULL or not spare_room.give(data_dir):
                raise
            path.unlink(missing_ok=True)
            _probe(path)
    except OSError as refused:
        if refused.errno in _FULL:
            return (
                f"This computer has run out of disk space, so Tessellate cannot open your notebook in {data_dir}. "
                "Your notes are safe. Free some space, then start Tessellate again."
            )
        return (
            f"Tessellate cannot write to its folder, {data_dir}. Your notes are safe. "
            "Make the folder writable, or reconnect its drive, then start Tessellate again."
        )
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass  # never made, or already gone: what was asked is answered above
    return ""


def _held(db_path: Path) -> bool:
    try:
        with closing(sqlite3.connect(db_path, timeout=0.2, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("ROLLBACK")
    except sqlite3.OperationalError as refused:
        return "locked" in str(refused) or "busy" in str(refused)
    except sqlite3.DatabaseError:
        return False  # damage has its own words (`backup.damaged_notebook_words`)
    return False


def held_trouble(db_path: Path, wait: float = WAIT) -> str:
    """Wait for a program that holds the notebook; one sentence when it never lets go."""
    if not db_path.is_file():
        return ""
    end = time.monotonic() + wait
    while _held(db_path):
        if time.monotonic() >= end:
            return (
                "Another program is using your notebook file, such as a backup or an antivirus scan. "
                "Your notes are safe. Let it finish, then start Tessellate again."
            )
        startup_status.set_phase("Waiting for another program to finish with your notebook file…")
        time.sleep(0.2)
    return ""


def ready(data_dir: Path, db_path: Path) -> None:
    """Raise `CannotOpenError`, with the words also in the loading window, when the notebook cannot be opened."""
    words = folder_trouble(data_dir) or held_trouble(db_path)
    if words:
        startup_status.fail(words)
        raise CannotOpenError(words)
