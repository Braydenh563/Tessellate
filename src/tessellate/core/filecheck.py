"""SQLite's own check of a notebook file, read for what it means to the notes.

**A fault in a search index is not damage to the notebook.** The two full-text
tables are made from the notes and can be filled again from them. SQLite 3.44.0
to 3.46.0 reports "malformed inverted index" on an index whose rows were
deleted and written again with `secure-delete` on (`search/index_store.py`),
which filing a note does, while every search still answers right; 3.46.1 fixed
it (measured across thirteen releases). 3.45.1 is what Ubuntu 24.04 ships. So
six saved notes made the start say the notebook was damaged, and a restore
refuse a good copy. The checks before a backup, before a restore and at the
start all read SQLite through here.
"""

from __future__ import annotations

import contextlib
import importlib
import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

#: The full-text tables a note's words are tokenised into. Both are FTS5,
#: and FTS5 deletes by writing a marker: the old tokens stay in the segment
#: blobs until a merge rewrites them.
FTS_TABLES = ("entries_fts", "search_index")

#: SQLite's words for a full-text index that does not match itself (3.44 and
#: later), and for one it could not finish checking (3.46 and later).
_INDEX_ONLY = ("malformed inverted index for FTS", "unable to validate the inverted index for FTS")

#: More rows than the index can have complaints, so damage past them is seen.
_ROWS = 20


def optimize_fts(connection) -> None:  # noqa: ANN001  # SQLAlchemy or sqlite3 connection
    """Merge every FTS5 segment into one, which drops the tokens of deleted
    rows for good (SEC-03, security audit 2026-10-05). Takes a SQLAlchemy
    connection (the live database, `manager_private.scrub_private_leftovers`) or a
    plain sqlite3 one (a backup copy)."""
    run = getattr(connection, "exec_driver_sql", None) or connection.execute
    for table in FTS_TABLES:
        found = run(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if found:
            run(f"INSERT INTO {table}({table}) VALUES('optimize')")  # noqa: S608  # a fixed name


def split(rows: list[str]) -> tuple[list[str], list[str]]:
    """The check's rows as (damage to the notebook, faults of a search index)."""
    index = [row for row in rows if row.startswith(_INDEX_ONLY)]
    return [row for row in rows if row != "ok" and row not in index], index


def check(connection: sqlite3.Connection, full: bool = False) -> tuple[list[str], list[str]]:
    """`split` of a `quick_check` (or the whole `integrity_check`). A file SQLite
    cannot read raises its own `sqlite3.DatabaseError`, as the pragma does."""
    pragma = "PRAGMA integrity_check" if full else "PRAGMA quick_check"
    return split([str(row[0]) for row in connection.execute(pragma).fetchmany(_ROWS)] or ["the check gave no answer"])


def mend_index(connection: sqlite3.Connection) -> bool:
    """Put a search index that failed its check right: merged into one piece,
    which is enough for the false alarm above, else filled again from the
    notes. True when the check then passes. Never touches a note."""
    optimize_fts(connection)
    connection.commit()
    if check(connection)[1]:
        importlib.import_module("tessellate.search.index_store").repopulate(connection)
        connection.commit()
    left = check(connection)[1]
    logger.info("the search index was %s", "made again but still fails its check" if left else "put right")
    return not left


def mend_file(db_path: Path) -> bool:
    """`mend_index` for the notebook file whose check at the start named the index."""
    with contextlib.closing(sqlite3.connect(db_path, timeout=5)) as connection:
        return mend_index(connection)
