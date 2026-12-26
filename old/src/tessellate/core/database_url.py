"""The address SQLite opens for a notebook's file, whatever its folder is called (L-general-5506).

It was written as text, `sqlite:///{path}`: a `?` in a folder's name ended the path there, so the notebook was one
file beside that folder, and a `%` was read as an escape (another folder's notebook, or none) and stopped the
migrations. Built from its parts, nothing in a name means anything.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy.engine import URL

_logger = logging.getLogger("tessellate.database")


def url(db_path: Path | str) -> URL:
    return URL.create("sqlite", database=str(db_path))


def _is_notebook(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        with closing(sqlite3.connect(path)) as db:
            return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'entries'").fetchone() is not None
    except sqlite3.DatabaseError:
        return False


def bring_in(db_path: Path) -> bool:
    """A notebook an older version kept in the file beside its folder (`q` for `q?x/tessellate.db`), copied to where
    it belongs. Only when there is none there yet; the old file stays, since a folder `q?y` was read from it too."""
    before, asked, _rest = str(db_path).partition("?")
    beside = Path(before)
    if not asked or _is_notebook(db_path) or not _is_notebook(beside):
        return False
    arriving = db_path.with_name(f"{db_path.name}.arriving")
    arriving.unlink(missing_ok=True)
    with closing(sqlite3.connect(beside)) as was, closing(sqlite3.connect(arriving)) as now:
        was.backup(now)
        now.execute("PRAGMA journal_mode=DELETE")  # whole in its one file, so it can be put in place by name
    for ending in ("-wal", "-shm"):  # of the empty file this replaces
        Path(f"{db_path}{ending}").unlink(missing_ok=True)
    os.replace(arriving, db_path)
    _logger.warning("Brought the notebook in from %s, where a ? in the folder's name had put it. That file is not used any more.", beside)
    return True
