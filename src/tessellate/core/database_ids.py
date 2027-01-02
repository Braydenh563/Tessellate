"""Ids that are never handed out twice (L-general-126).

SQLite gives a table without AUTOINCREMENT `max(id) + 1` for its next row, so
purging the newest note made the next note take its id. The events log, links,
nav history and the client all keep that id, so the new note inherited the
purged one's history (restorable into it) and a stale link opened it.

New databases get AUTOINCREMENT from the models (`sqlite_autoincrement`). An
older one cannot be altered in place, so `make_ids_permanent` does the
standard rebuild once per table: make the table with the right shape, copy the
rows, swap the names, and seed the sequence above every id the history still
names, so an id purged before this ran is not handed out either.

The same rebuild moves `categories.name`'s UNIQUE from the column to (space,
name): v0.1.0's made a second space unusable, a 500 on the first note there that
wanted a category name another space had. It had a rebuild of its own with the
columns typed out, which dropped each column the model gained later: every list
of a v0.1.0 notebook's notes answered 500 (L-general-6552).
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import DateTime, MetaData, literal
from sqlalchemy.engine import Engine
from sqlalchemy.schema import CreateTable

from tessellate.core import clock

_logger = logging.getLogger("tessellate.database")

#: Each table whose id is stored somewhere else (events, links, nav history, the
#: client), and the queries that find the highest id any such place remembers.
HISTORY: dict[str, tuple[str, ...]] = {
    "entries": (
        "SELECT MAX(entity_id) FROM audit_log WHERE entity_type IN ('entry', 'note', 'entries', 'board', 'map')",
        "SELECT MAX(entry_id) FROM entry_revisions",
        "SELECT MAX(board_id) FROM whiteboard_nodes",
    ),
    "documents": (
        "SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'document'",
        "SELECT MAX(document_id) FROM document_revisions",
    ),
    "whiteboard_nodes": ("SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'whiteboard_node'",),
    "whiteboard_objects": ("SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'whiteboard_object'",),
    "whiteboard_sketches": ("SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'whiteboard_sketch'",),
    "board_library_items": ("SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'library_item'",),
    "categories": ("SELECT MAX(entity_id) FROM audit_log WHERE entity_type = 'category'",),
    #: Uploads and attachments are in `/media/{id}` links, and a stored page
    #: reading is keyed by the id alone.
    "media_uploads": ("SELECT MAX(source_id) FROM page_reads WHERE kind = 'upload'",),
    "attachments": ("SELECT MAX(source_id) FROM page_reads WHERE kind = 'attachment'",),
    "conversations": (),
    "reminders": (),
    "goals": (),
    "bookmarks": (),
    "recordings": (),
    "contact_relations": (),
}


def _highest_remembered(conn, table: str, tables: set[str]) -> int:  # noqa: ANN001
    """The highest id this table ever held that a row or an event still names."""
    top = conn.exec_driver_sql(f'SELECT COALESCE(MAX(id), 0) FROM "{table}"').scalar() or 0
    for query in HISTORY.get(table, ()):
        source = query.split(" FROM ", 1)[1].split()[0]
        if source not in tables:
            continue
        top = max(top, conn.exec_driver_sql(query).scalar() or 0)
    return int(top)


def _filled(column, dialect) -> str:  # noqa: ANN001
    """The column as the copy reads it: a column added to an old table is NULL in the rows that were
    there where its default is worked out in Python, and the model's table takes no NULL."""
    name = f'"{column.name}"'
    if column.nullable or column.primary_key:
        return name
    if isinstance(column.type, DateTime):
        return f"COALESCE({name}, CURRENT_TIMESTAMP)"
    default = column.default.arg if column.default is not None and column.default.is_scalar else None
    if default is None:
        return name
    return f"COALESCE({name}, {literal(default, column.type).compile(dialect=dialect, compile_kwargs={'literal_binds': True})})"


def _one_name_everywhere(conn, table: str) -> bool:  # noqa: ANN001
    """Whether `name` alone is unique in this table, so two spaces cannot both have it."""
    unique = [row[1] for row in conn.exec_driver_sql(f'PRAGMA index_list("{table}")').fetchall() if row[2]]
    return any([r[2] for r in conn.exec_driver_sql(f'PRAGMA index_info("{i}")').fetchall()] == ["name"] for i in unique)


def _rebuild(conn, table, tables: set[str]) -> None:  # noqa: ANN001
    name = table.name
    temp = f"{name}__ids"
    # The model's own CREATE, under a temporary name (the table's foreign keys
    # still name its real parents, and itself, which is what the swap restores).
    create = str(CreateTable(table).compile(dialect=conn.dialect)).strip()
    head = f"CREATE TABLE {conn.dialect.identifier_preparer.format_table(table)} ("
    if not create.startswith(head):
        raise ValueError(f"unexpected CREATE TABLE for {table.name}")
    conn.exec_driver_sql(f'DROP TABLE IF EXISTS "{temp}"')
    conn.exec_driver_sql(f'CREATE TABLE "{temp}" (' + create[len(head) :])
    old = {row[1] for row in conn.exec_driver_sql(f'PRAGMA table_info("{name}")')}
    held = [c for c in table.columns if c.name in old]
    columns = ", ".join(f'"{c.name}"' for c in held)
    values = ", ".join(_filled(c, conn.dialect) for c in held)
    conn.exec_driver_sql(f'INSERT INTO "{temp}" ({columns}) SELECT {values} FROM "{name}"')
    # Its own row is there when `keep_ahead` put it, for a backup from before AUTOINCREMENT.
    kept = conn.exec_driver_sql("SELECT MAX(seq) FROM sqlite_sequence WHERE name = ?", (name,)).scalar() or 0
    seed = max(_highest_remembered(conn, name, tables), kept)
    conn.exec_driver_sql(f'DROP TABLE "{name}"')
    conn.exec_driver_sql(f'ALTER TABLE "{temp}" RENAME TO "{name}"')
    conn.exec_driver_sql("DELETE FROM sqlite_sequence WHERE name = ?", (name,))
    conn.exec_driver_sql("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (name, seed))
    for index in table.indexes:
        conn.exec_driver_sql(str(_create_index(index, conn.dialect)))


def _create_index(index, dialect):  # noqa: ANN001, ANN202
    from sqlalchemy.schema import CreateIndex

    return CreateIndex(index, if_not_exists=True).compile(dialect=dialect)


def make_ids_permanent(engine: Engine, metadata: MetaData) -> list[str]:
    """Rebuild every table in `HISTORY` that lacks AUTOINCREMENT, and `categories` where a name is still
    unique across spaces; the names rebuilt.

    All in one transaction (SQLite DDL rolls back), so a failure leaves the
    database as it was, with the old limitation, rather than half rebuilt: it
    is logged and never stops the app from starting.
    """
    rebuilt: list[str] = []
    with engine.connect() as raw:
        conn = raw.execution_options(isolation_level="AUTOCOMMIT")
        tables = {r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table'")}
        due = [
            metadata.tables[t]
            for t in HISTORY
            if t in tables
            and (
                "AUTOINCREMENT" not in (conn.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name = ?", (t,)).scalar() or "").upper()
                or (t == "categories" and _one_name_everywhere(conn, t))
            )
        ]
        if not due:
            return rebuilt
        try:
            # Off for the swap (a dropped parent must not cascade into its
            # children) and the legacy rename, so a view or trigger naming the
            # table for that instant does not fail the rename's re-parse.
            conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
            conn.exec_driver_sql("PRAGMA legacy_alter_table=ON")
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                for table in due:
                    _logger.info("rebuilding %s to the shape a new notebook has", table.name)
                    _rebuild(conn, table, tables)
                    rebuilt.append(table.name)
                conn.exec_driver_sql("COMMIT")
            except Exception:
                conn.exec_driver_sql("ROLLBACK")
                rebuilt.clear()
                raise
        except Exception:
            _logger.warning("couldn't rebuild the old tables; purged ids may be reused, and spaces may share category names", exc_info=True)
        finally:
            conn.exec_driver_sql("PRAGMA legacy_alter_table=OFF")
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
    return rebuilt


def _given_out(replaced: Path) -> tuple[dict[str, int], int]:
    """The highest id each table of the notebook being replaced ever gave out, and the last line of its log."""
    if not replaced.exists():
        return {}, 0
    try:
        with closing(sqlite3.connect(replaced)) as was:
            made = {name for (name,) in was.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            ids = dict(was.execute("SELECT name, seq FROM sqlite_sequence")) if "sqlite_sequence" in made else {}
            for table in made & HISTORY.keys():
                ids[table] = max(ids.get(table) or 0, was.execute(f'SELECT max(id) FROM "{table}"').fetchone()[0] or 0)
            return ids, was.execute("SELECT max(id) FROM audit_log").fetchone()[0] or 0
    except sqlite3.Error:
        _logger.warning("the notebook being replaced could not be read; its ids are not kept")
        return {}, 0


def keep_ahead(replaced: Path, restored: Path) -> None:
    """A backup about to take the place of `replaced` gives out no id that notebook gave out after it was made: the
    paired computers know those rows by them, and read this notebook's log from the last line they saw (L-general-3385).
    A replaced file that is gone or cannot be read has no ids to tell, and the backup goes in as it is.

    `sqlite_sequence` binds only a table made with AUTOINCREMENT. In a backup from before that, the tables in `HISTORY`
    have none, so the numbers wait there for `make_ids_permanent`, which rebuilds those tables on the first start. The
    log is not in `HISTORY`, so a line of its own holds its place. No other table's id leaves this notebook."""
    ids, last = _given_out(replaced)
    if not ids and not last:
        return
    with closing(sqlite3.connect(restored)) as now, now:
        have = {name for (name,) in now.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "sqlite_sequence" not in have:  # SQLite makes it with the first such table, and never drops it
            now.execute("CREATE TABLE ids_kept (id INTEGER PRIMARY KEY AUTOINCREMENT)")
            now.execute("DROP TABLE ids_kept")
        known = dict(now.execute("SELECT name, seq FROM sqlite_sequence"))
        now.executemany("UPDATE sqlite_sequence SET seq = ? WHERE name = ? AND seq < ?", [(n, k, n) for k, n in ids.items() if k in known])
        now.executemany("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", [
            (k, n) for k, n in ids.items() if k in have and k not in known])
        if "audit_log" in have and last > (now.execute("SELECT max(id) FROM audit_log").fetchone()[0] or 0):
            now.execute("INSERT INTO audit_log (id, action, entity_type, detail, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (last + 1, "restored", "backup", "a backup was put back", "system:restore",
                         clock.naive_utc(clock.utc()).isoformat(" ", "microseconds")))
