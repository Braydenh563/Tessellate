"""Notes written by an older version after an upgrade (L-general-4757).

An upgrade renames `memorymap.db` to `tessellate.db` (`config._adopt_old_db`).
An older version opened on the folder afterwards finds no file of its name,
starts a blank one and saves there, and this version never looked at it again:
the notes were on the disk and nowhere in the app. At the start such a file
becomes a backup, which Look inside brings notes back from one by one, and is
then kept aside under another name, so it is offered once and never lost.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from tessellate.core import aside, backup, selfcheck
from tessellate.core.backup_read import open_file
from tessellate.core.config import DB_NAME, OLD_DB_NAME

ORIGIN = "older"

#: What this start found, for the notice (`GET /backups/integrity`).
_found: dict[str, str] = {}


def _rows(path: Path, table: str) -> int:
    """How many it holds. Not `backup_read.notebook_counts`: an older schema lacks columns that asks for."""
    connection = open_file(path)
    try:
        return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608  # two names of ours
    except sqlite3.DatabaseError:
        return 0
    finally:
        connection.close()


def keep(data_dir: Path) -> bool:
    """Whether a notebook an older version wrote beside this one was kept as a backup."""
    old = Path(data_dir) / OLD_DB_NAME
    if not (Path(data_dir) / DB_NAME).exists() or not old.exists():
        return False
    things = sum(_rows(old, table) for table in ("entries", "documents"))
    if not things:
        return False
    made = backup.backup_now(old, Path(data_dir), origin=ORIGIN)
    try:
        kept = aside.set_aside_database(old, "older-version")
    except OSError:
        backup.delete_backup(made)  # held open (Windows): the next start does both again
        raise
    is_are, noun = ("is", "thing") if things == 1 else ("are", "things")
    selfcheck.note(f"An older version had saved {things} {noun} in {OLD_DB_NAME}. They are in Backups, and the file was kept as {kept.name}.")
    _found["said"] = (
        f"{things} {noun} you wrote in an older version {is_are} not in this notebook. Open backups, then "
        f"Look inside the one marked “{backup.ORIGINS[ORIGIN]}” to bring them in."
    )
    return True


def said() -> str:
    """The sentence for the notice, or empty when this start found nothing."""
    return _found.get("said", "")
