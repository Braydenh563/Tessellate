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

**A torn index says it in other words, or stops the check** (L-ui-modernisation-3001):
"fts5: corruption found reading blob", or "database disk image is malformed"
when one of its pages is overwritten. The page then said the notebook was
damaged and to restore a backup, which loses the notes since; and a save
could fail. So a fault the words do not place is placed by looking: every
table that holds something of the person's is checked by itself, and when all
are whole the fault is the index's.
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
#: Its words for an index whose own records are torn.
_INDEX_TORN = tuple(f'table "{table}"' for table in FTS_TABLES)

#: Everything made from the notes for searching them: the two tables, the ones SQLite keeps under them, and their rows.
_MADE = tuple(FTS_TABLES) + tuple(
    f"{table}_{part}" for table in FTS_TABLES for part in ("data", "idx", "content", "docsize", "config", "vocab")
) + ("search_docs", "search_rows")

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


def _of_an_index(row: str) -> bool:
    return row.startswith(_INDEX_ONLY) or (row.startswith("fts5: ") and row.endswith(_INDEX_TORN))


def split(rows: list[str]) -> tuple[list[str], list[str]]:
    """The check's rows as (damage to the notebook, faults of a search index)."""
    index = [row for row in rows if _of_an_index(row)]
    return [row for row in rows if row != "ok" and row not in index], index


def _faults(connection: sqlite3.Connection, table: str) -> bool:
    """Whether one table, or an index on it, fails the check, or cannot be read."""
    try:
        return connection.execute(f'PRAGMA quick_check("{table}")').fetchone()[0] != "ok"
    except sqlite3.DatabaseError:
        return True


def _only_the_index(connection: sqlite3.Connection, rows: list[str]) -> bool:
    """Every table of the person's own is whole, and what is wrong is in the search tables, or is only
    pages no table uses (what is left when a repair could not finish)."""
    try:
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'sqlite_sequence'")]
    except sqlite3.DatabaseError:
        return False
    if "entries" not in tables or any(_faults(connection, table) for table in tables if table not in _MADE):
        return False
    lines = [line for row in rows for line in row.splitlines() if not line.startswith("*** in database")]
    unused = bool(lines) and all(line.endswith("never used") for line in lines)
    return unused or any(_faults(connection, table) for table in tables if table in _MADE)


def check(connection: sqlite3.Connection, full: bool = False) -> tuple[list[str], list[str]]:
    """`split` of a `quick_check` (or the whole `integrity_check`). A file SQLite
    cannot read raises its own `sqlite3.DatabaseError`, as the pragma does,
    unless what it cannot read is the index."""
    pragma = "PRAGMA integrity_check" if full else "PRAGMA quick_check"
    try:
        rows = [str(row[0]) for row in connection.execute(pragma).fetchmany(_ROWS)] or ["the check gave no answer"]
    except sqlite3.DatabaseError as unread:
        if isinstance(unread, sqlite3.OperationalError) or not _only_the_index(connection, []):
            raise
        return [], [str(unread)]
    damage, index = split(rows)
    if damage and _only_the_index(connection, damage):
        return [], [*index, *damage]
    return damage, index


def _refill(connection: sqlite3.Connection) -> bool:
    """The index merged into one piece, which is enough for the false alarm above, else emptied and filled again."""
    for mend in (optimize_fts, lambda db: importlib.import_module("tessellate.search.index_store").repopulate(db)):
        try:
            mend(connection)
            connection.commit()
        except sqlite3.DatabaseError as torn:
            connection.rollback()
            logger.info("the search index could not be mended where it is: %s", type(torn).__name__)
            continue
        if check(connection) == ([], []):
            return True
    return False


def _take_out(connection: sqlite3.Connection) -> None:
    """The search tables gone from the file, by writing every other table out afresh.

    Not a `DROP`: that frees the pages a torn index claims, and one of them may
    be a note's. Their names leave the schema and `VACUUM` copies what is left,
    so nothing of the index is read or freed. `VACUUM` is one transaction: a
    full disk or a kill leaves the notes as they were."""
    marks = ", ".join("?" * len(_MADE))
    connection.commit()
    connection.execute("PRAGMA writable_schema = ON")
    connection.execute(f"DELETE FROM sqlite_master WHERE name IN ({marks}) OR tbl_name IN ({marks})", (*_MADE, *_MADE))  # noqa: S608  # only placeholders
    connection.execute("DELETE FROM sqlite_master WHERE type = 'trigger' AND (name LIKE 'entries!_fts!_%' ESCAPE '!' OR name LIKE 'search!_docs!_%' ESCAPE '!')")
    #: The app's open connections read the tables' names again, which a delete by hand does not tell them.
    version = connection.execute("PRAGMA schema_version").fetchone()[0]
    connection.execute(f"PRAGMA schema_version = {version + 1}")
    connection.commit()
    connection.execute("PRAGMA writable_schema = RESET")
    connection.execute("VACUUM")


def mend_index(connection: sqlite3.Connection) -> bool:
    """Put a search index that failed its check right. True when the check then
    passes. Never touches a note. An index too torn to fill again is taken out,
    and opening the notebook (`DatabaseManager`) makes it from the notes.

    With damage to the notes as well, nothing is written: `VACUUM` copies only
    the rows it can still read, and a restore or `.recover` may read more."""
    damage, index = check(connection)
    if damage:
        logger.warning("the search index is left as it is: the notes are damaged too")
        return False
    if not all(map(_of_an_index, index)) or not _refill(connection):
        _take_out(connection)
    whole = check(connection) == ([], [])
    logger.info("the search index was %s", "put right" if whole else "made again but still fails its check")
    return whole


def mend_file(db_path: Path) -> bool:
    """`mend_index` for the notebook file whose check at the start named the index. A full disk or a busy file
    stops it with the notes as they were, and the next ask tries again."""
    with contextlib.closing(sqlite3.connect(db_path, timeout=5)) as connection:
        try:
            return mend_index(connection)
        except sqlite3.DatabaseError as stopped:
            logger.warning("the search index could not be put right: %s", type(stopped).__name__)
            return False


def tables_missing(db_path: Path) -> bool:
    """Whether a repair that stopped halfway has left the notebook with no search tables."""
    with contextlib.closing(sqlite3.connect(db_path, timeout=5)) as connection:
        try:
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        except sqlite3.DatabaseError:
            return False
    return "entries" in names and not names.issuperset(FTS_TABLES)
