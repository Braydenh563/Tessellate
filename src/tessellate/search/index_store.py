"""Where `search_index` keeps its rows (L-general-1564).

The index used to be one FTS5 table holding every column, so every indexed
note's text was stored twice: once in `entries.content` and once in the FTS
table's own content shadow (`search_index_content`, 16.4% of a 4,000-note
notebook). Three objects now, one job each:

- `search_index`: the FTS5 table, columns `title`, `body`, `tags` only, and
  *contentless* (`content=''`): it holds the words' positions and no text.
  Not `contentless_delete=1`: measured 2026-12-21, its tombstones stay in the
  idf count (four rows rewritten three times scored `beans` -1.39 instead of
  -1.0e-06, and `optimize` did not restore it), which would move rankings as
  notes are edited. A row leaves through FTS5's own 'delete' command, given
  the text it was indexed with, read back from `search_rows`.
- `search_docs`: one ordinary row per indexed thing, keyed by the same rowid,
  with what the rows are filtered and listed by (kind, ref id, source, space,
  flags, date, title, tags). The body is not kept for notes, boards and maps:
  `extra` holds only what their row adds to `entries.content` (a file's words,
  a board's topics), and `from_entry` says the rest is the entry's own text.
  Every other kind's body is derived text (a document's words, a file's
  reading) and is kept whole in `extra`.
- `search_rows`: a view that puts the old row back together, so a reader
  asks for `title, body, tags, kind, ...` exactly as it did. The body of an
  entry row is `content`, `extra`, or `content` + newline + `extra`, which is
  the shape `index._entry_row` writes.
- Two triggers on `entries`: before a note's text changes or the note goes,
  its index rows leave (FTS 'delete' with the old text, which the view can
  still read at that moment). That keeps the view's text and the indexed
  text the same thing for every row the index holds, which a 'delete' needs.

`convert` turns a database of the old shape into this one (the Alembic
migration and `ensure` at startup share it), `revert` the other way.
"""
from __future__ import annotations

import sqlite3

#: The FTS5 table's indexed columns, in bm25 weight order (`index.BM25_WEIGHTS`).
FTS_COLUMNS = ("title", "body", "tags")

#: The old single table's columns, for `revert` and the old-shape test.
OLD_COLUMNS = ("title", "body", "tags", "kind", "ref_id", "source", "space", "flags", "written")

#: The kinds whose `ref_id` is an `entries.id`: the ones the embedding matrix
#: and the link graph know, so the only ones cosine and graph distance can
#: score. One name for it, because a place that forgot the map would score
#: maps at zero silently.
ENTRY_KINDS = ("note", "board", "map")

_DOCS = (
    "CREATE TABLE IF NOT EXISTS search_docs ("
    "rowid INTEGER PRIMARY KEY, title TEXT NOT NULL DEFAULT '', tags TEXT NOT NULL DEFAULT '', "
    "kind TEXT NOT NULL, ref_id INTEGER NOT NULL, source TEXT NOT NULL, space TEXT NOT NULL DEFAULT 'default', "
    "flags TEXT NOT NULL DEFAULT '', written TEXT NOT NULL DEFAULT '', extra TEXT NOT NULL DEFAULT '', "
    "from_entry INTEGER NOT NULL DEFAULT 0)"
)
_DOCS_COLUMNS = ("rowid", "title", "tags", "kind", "ref_id", "source", "space", "flags", "written", "extra", "from_entry")
_DOCS_INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_search_docs_kind_written ON search_docs (kind, written)",
    "CREATE INDEX IF NOT EXISTS ix_search_docs_ref ON search_docs (ref_id)",
)
_VIEW = (
    "CREATE VIEW IF NOT EXISTS search_rows AS SELECT d.rowid AS rowid, d.title AS title, "
    "CASE WHEN d.from_entry = 0 THEN d.extra "
    "WHEN coalesce(e.content, '') = '' THEN d.extra "
    "WHEN d.extra = '' THEN e.content "
    "ELSE e.content || char(10) || d.extra END AS body, "
    "d.tags AS tags, d.kind AS kind, d.ref_id AS ref_id, d.source AS source, d.space AS space, "
    "d.flags AS flags, d.written AS written "
    "FROM search_docs d LEFT JOIN entries e ON d.from_entry = 1 AND e.id = d.ref_id"
)


#: A binned note's or document's reminder keeps its row (nothing rewrites it on the way to the bin or back), so
#: every read leaves it out here instead.
NOT_ON_A_BINNED_THING = (
    "AND NOT (kind = 'reminder' AND ref_id IN (SELECT id FROM reminders WHERE "
    "entry_id IN (SELECT id FROM entries WHERE is_deleted = 1) OR document_id IN (SELECT id FROM documents WHERE deleted_at IS NOT NULL)))"
)

def _run(connection, sql: str, params: tuple = ()):  # noqa: ANN001, ANN202  # SQLAlchemy Connection or sqlite3
    run = getattr(connection, "exec_driver_sql", None) or connection.execute
    return run(sql, params)


def _exists(connection, name: str, kind: str = "table") -> bool:  # noqa: ANN001
    return bool(_run(connection, "SELECT count(*) FROM sqlite_master WHERE type = ? AND name = ?", (kind, name)).fetchone()[0])


def left_empty(connection) -> bool:  # noqa: ANN001
    """Whether the index is still to be made, or holds nothing in a notebook that has notes to find: a start of
    an earlier version ended between making the table and filling it (L-general-6552)."""
    if not _exists(connection, "search_docs"):
        return True
    if _run(connection, "SELECT EXISTS (SELECT 1 FROM search_docs)").fetchone()[0]:
        return False
    return bool(_run(connection, "SELECT EXISTS (SELECT 1 FROM entries WHERE NOT is_deleted AND NOT is_private)").fetchone()[0])


#: Take every index row of entry `OLD.id` out, with the text it was indexed with.
_LEAVE = (
    "INSERT INTO search_index (search_index, rowid, title, body, tags) "
    "SELECT 'delete', rowid, title, body, tags FROM search_rows WHERE rowid IN "
    "(SELECT rowid FROM search_docs WHERE from_entry = 1 AND ref_id = OLD.id); "
    "DELETE FROM search_docs WHERE from_entry = 1 AND ref_id = OLD.id;"
)
_TRIGGERS = (
    "CREATE TRIGGER IF NOT EXISTS search_docs_entry_text BEFORE UPDATE OF content ON entries "
    f"WHEN OLD.content IS NOT NEW.content BEGIN {_LEAVE} END",
    f"CREATE TRIGGER IF NOT EXISTS search_docs_entry_gone BEFORE DELETE ON entries BEGIN {_LEAVE} END",
)


#: Before this SQLite, `secure-delete` damages the index as rows leave it (300 of 300 random runs on 3.43.2 to
#: 3.46.0, none on 3.46.1 and later), and every later backup fails its check and is refused.
SECURE_DELETE_FROM = (3, 46, 1)


def _secure(connection, table: str) -> bool:  # noqa: ANN001
    row = _run(connection, f"SELECT v FROM {table}_config WHERE k = 'secure-delete'").fetchone()  # noqa: S608  # a fixed name
    return bool(row and row[0])


def secure_delete(connection, table: str) -> None:  # noqa: ANN001
    """Have FTS5 take a deleted row's words out as it goes, not leave them behind a marker for a
    later merge (SEC-03). An SQLite that cannot do it safely keeps the merge alone, and an index it
    was on for there is filled again. Written only when it changes: each write moves the index's own
    counter, so a restored notebook would differ from its backup on every start."""
    safe, was_on = sqlite3.sqlite_version_info >= SECURE_DELETE_FROM, _secure(connection, table)
    if safe != was_on:
        _run(connection, f"INSERT INTO {table} ({table}, rank) VALUES ('secure-delete', {int(safe)})")  # noqa: S608  # a fixed name
    if was_on and not safe:
        _fill(connection, table)


def _fill(connection, table: str) -> None:  # noqa: ANN001
    """Empty one index and fill it from its rows."""
    if table == "entries_fts":
        _run(connection, "INSERT INTO entries_fts (entries_fts) VALUES ('rebuild')")
        return
    _run(connection, "INSERT INTO search_index (search_index) VALUES ('delete-all')")
    _run(connection, "INSERT INTO search_index (rowid, title, body, tags) SELECT rowid, title, body, tags FROM search_rows")


def repopulate(connection) -> None:  # noqa: ANN001
    """Empty the index and fill it from the rows, once, for a notebook from before `secure_delete`."""
    for table in ("search_index", "entries_fts"):
        if _exists(connection, table):
            secure_delete(connection, table)
            _fill(connection, table)


def _create_fts(connection) -> None:  # noqa: ANN001
    _run(connection, f"CREATE VIRTUAL TABLE search_index USING fts5({', '.join(FTS_COLUMNS)}, tokenize='porter unicode61', content='')")
    secure_delete(connection, "search_index")
    for statement in _TRIGGERS:
        _run(connection, statement)


def is_old_shape(connection) -> bool:  # noqa: ANN001
    """The single-table index from before L-general-1564: `search_index` with its `kind` column."""
    if not _exists(connection, "search_index"):
        return False
    columns = {row[1] for row in _run(connection, "PRAGMA table_info(search_index)").fetchall()}
    return "kind" in columns


def fits(connection) -> bool:  # noqa: ANN001
    """The three objects are the form this release writes."""
    def columns(table: str) -> tuple:
        return tuple(row[1] for row in _run(connection, f"PRAGMA table_info({table})").fetchall())

    return columns("search_index") == FTS_COLUMNS and columns("search_docs") == _DOCS_COLUMNS and _exists(connection, "search_rows", "view")


def drop_unknown(connection) -> None:  # noqa: ANN001
    """Take out an index a later release left in a form this one can not write (L-general-7051), for `create`
    to make again: every row in it comes from the notebook."""
    if not _exists(connection, "search_index") or fits(connection):
        return
    triggers = _run(connection, "SELECT name FROM sqlite_master WHERE type = 'trigger' AND (sql LIKE '%search_docs%' OR sql LIKE '%search_index%')")
    for (name,) in triggers.fetchall():
        _run(connection, f'DROP TRIGGER "{name}"')
    _run(connection, "DROP VIEW IF EXISTS search_rows")
    _run(connection, "DROP TABLE IF EXISTS search_index")
    _run(connection, "DROP TABLE IF EXISTS search_docs")


def create(connection) -> bool:  # noqa: ANN001
    """Make the three objects on a database that has none. True when made."""
    if _exists(connection, "search_index"):
        return False
    _run(connection, _DOCS)
    for statement in _DOCS_INDEXES:
        _run(connection, statement)
    _run(connection, _VIEW)
    _create_fts(connection)
    return True


#: The old body split into what `entries.content` already holds and what is left.
#: A row whose body does not start with its entry's text (written before a later
#: edit the index missed) keeps its whole body, so it reads back as it was.
_SPLIT = (
    "INSERT INTO search_docs (rowid, title, tags, kind, ref_id, source, space, flags, written, extra, from_entry) "
    "SELECT s.rowid, coalesce(s.title, ''), coalesce(s.tags, ''), s.kind, s.ref_id, s.source, coalesce(s.space, 'default'), "
    "coalesce(s.flags, ''), coalesce(s.written, ''), "
    "CASE WHEN e.id IS NULL THEN coalesce(s.body, '') "
    "WHEN coalesce(s.body, '') = coalesce(e.content, '') THEN '' "
    "WHEN coalesce(e.content, '') = '' THEN coalesce(s.body, '') "
    "WHEN substr(s.body, 1, length(e.content) + 1) = e.content || char(10) THEN substr(s.body, length(e.content) + 2) "
    "ELSE coalesce(s.body, '') END, "
    "CASE WHEN e.id IS NULL THEN 0 "
    "WHEN coalesce(s.body, '') = coalesce(e.content, '') OR coalesce(e.content, '') = '' "
    "OR substr(s.body, 1, length(e.content) + 1) = e.content || char(10) THEN 1 ELSE 0 END "
    "FROM search_index_old s LEFT JOIN entries e ON s.kind IN ('note', 'board', 'map') AND e.id = s.ref_id"
)


def convert(connection) -> bool:  # noqa: ANN001
    """Turn an old-shape index into the three objects, row for row. True when converted.

    The old table is renamed aside, read once into `search_docs`, and dropped;
    the new FTS table is filled from the view, so it indexes exactly the text
    the old one did.
    """
    if not is_old_shape(connection):
        return False
    _run(connection, "ALTER TABLE search_index RENAME TO search_index_old")
    _run(connection, "DROP VIEW IF EXISTS search_rows")
    _run(connection, "DROP TABLE IF EXISTS search_docs")
    _run(connection, _DOCS)
    _run(connection, _SPLIT)
    _run(connection, "DROP TABLE search_index_old")
    for statement in _DOCS_INDEXES:
        _run(connection, statement)
    _run(connection, _VIEW)
    _create_fts(connection)
    _run(connection, "INSERT INTO search_index (rowid, title, body, tags) SELECT rowid, title, body, tags FROM search_rows")
    return True


def revert(connection) -> bool:  # noqa: ANN001
    """Put the single full-content table back (the migration's downgrade). True when reverted."""
    if not _exists(connection, "search_docs"):
        return False
    _run(connection, "DROP TABLE IF EXISTS search_index")
    columns = ", ".join(c if c in FTS_COLUMNS else f"{c} UNINDEXED" for c in OLD_COLUMNS)
    _run(connection, f"CREATE VIRTUAL TABLE search_index USING fts5({columns}, tokenize='porter unicode61')")
    names = ", ".join(OLD_COLUMNS)
    _run(connection, f"INSERT INTO search_index (rowid, {names}) SELECT rowid, {names} FROM search_rows")  # noqa: S608  # fixed names
    _run(connection, "DROP TRIGGER IF EXISTS search_docs_entry_text")
    _run(connection, "DROP TRIGGER IF EXISTS search_docs_entry_gone")
    _run(connection, "DROP VIEW search_rows")
    _run(connection, "DROP TABLE search_docs")
    return True


def delete(connection, rowids: list[int]) -> int:  # noqa: ANN001
    """Remove rows from both tables, in chunks under SQLite's parameter ceiling. Returns rows removed."""
    removed = 0
    for start in range(0, len(rowids), 500):
        chunk = tuple(int(r) for r in rowids[start : start + 500])
        marks = ", ".join("?" * len(chunk))
        _run(connection, f"INSERT INTO search_index (search_index, rowid, title, body, tags) SELECT 'delete', rowid, title, body, tags FROM search_rows WHERE rowid IN ({marks})", chunk)  # noqa: S608  # only placeholders
        result = _run(connection, f"DELETE FROM search_docs WHERE rowid IN ({marks})", chunk)  # noqa: S608  # only placeholders
        removed += max(getattr(result, "rowcount", 0) or 0, 0)
    return removed


def delete_range(connection, low: int, high: int) -> None:  # noqa: ANN001
    """Remove every row of one source's slot, `low <= rowid < high`."""
    _run(connection, "INSERT INTO search_index (search_index, rowid, title, body, tags) SELECT 'delete', rowid, title, body, tags FROM search_rows WHERE rowid >= ? AND rowid < ?", (low, high))
    _run(connection, "DELETE FROM search_docs WHERE rowid >= ? AND rowid < ?", (low, high))


def insert(connection, rowid: int, *, title: str, body: str, tags: str, kind: str, ref_id: int, source: str,  # noqa: ANN001, PLR0913
           space: str, flags: str, written: str, entry_text: str | None, sealed: str = "") -> None:
    """Write one row. `entry_text` is the entry's own text when `body` begins with it
    (an entry kind); the side table then keeps only what follows.
    With `sealed` (`index_core.sealed_sql`) nothing is written for a row the notebook holds as private."""
    unless, asked = (f" WHERE NOT {sealed}", (int(ref_id),)) if sealed else ("", ())
    extra, from_entry = body, 0
    if entry_text is not None:
        if body == entry_text:
            extra, from_entry = "", 1
        elif entry_text == "":
            from_entry = 1
        elif body.startswith(entry_text + "\n"):
            extra, from_entry = body[len(entry_text) + 1 :], 1
    _run(
        connection,
        "INSERT INTO search_docs (rowid, title, tags, kind, ref_id, source, space, flags, written, extra, from_entry) "
        f"SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?{unless}",
        (rowid, title or "", tags or "", kind, int(ref_id), source, space or "default", flags or "", written or "", extra or "", from_entry, *asked),
    )
    #: The words are read back from the row, never taken from `body`: a writer holding an older copy of a note would index
    #: other words than the 'delete' reads later, and FTS5 answers that with "database disk image is malformed".
    _run(connection, "INSERT INTO search_index (rowid, title, body, tags) SELECT rowid, title, body, tags FROM search_rows WHERE rowid = ?", (rowid,))
