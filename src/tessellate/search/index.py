"""One index over every kind (WORLD_CLASS_PLAN B3, SESSION_BRIEFS Brief 11).

Before this, the notebook had one index and five blind spots. `entries_fts`
covers notes, and covers them well (bm25, a porter stemmer, a spelling
vocabulary); a document, a file's extracted text, a bookmark and a reminder
were each found, when they were found at all, by a `LIKE` in whichever route
happened to want them. Searching for a word you know you wrote and getting
nothing because you wrote it in a document rather than a note is the same
failure as having no search at all, and it is the one people report.

So: a second FTS5 table, `search_index`, holding one row per indexed thing,
with the `kind` on the row. The engine (`search/engine.py`) reads it; this
module is the only thing that writes it.

**Why a second table rather than a `kind` column on `entries_fts`**, which is
what Brief 11 first proposed: `entries_fts` is an *external content* table
(`content='entries', content_rowid='id'`), so its rowids are `entries.id` and
its text is read back out of `entries`. Neither can hold a document: document
7 and note 7 would be the same row, and FTS5 would look for a document's text
in the notes table. The `kind` column arrives, as asked, but on a table that
can carry every kind. `entries_fts` stays exactly as it is, still serving
`keyword_search` and still backing the spelling vocabulary; nothing that works
today is rebuilt (CLAUDE.md §1).

**Why the write path hangs off the ORM flush rather than the event log**, which
is Brief 11's other first proposal, revised here with its measurement (the
revision is written into WORLD_CLASS_PLAN's "Decisions made"): the event log
does not see every write. `routes_documents.py` records `created`, `deleted`,
`archived` and `restored`, and records nothing when a document's text is
*edited*, which is the one write a search index most needs to hear about. An
index fed by events would have gone stale on the app's most common document
operation and looked, from the outside, exactly like search being broken. The
SQLAlchemy `after_flush` hook below sees every write to the six mapped classes
regardless of which route, job or script made it, which is the property Brief
7's decorator-plus-driver gave the event log: **a new call site cannot
silently miss out**. The driver shape is kept too: `source_for()` raises on an
unregistered name rather than quietly indexing nothing, so a seventh kind
added to `KINDS` fails `tests/test_search_engine.py` on the spot.

What this deliberately does not do: rebuild on a schedule, or index whiteboard
sketches, images and cards as rows of their own (a board's cards are notes,
and are indexed as notes). The *words* written on a board or a map (its text
boxes and its topics) are indexed, as part of that board's own row: a mind
map's whole content is its topics, and a map indexed by its `# Title` line
alone could not be found by anything written on it.
A full rebuild on a large notebook belongs to the job runtime (Brief 9), not
to a request; `rebuild()` is here for the one caller that needs it, a database
that has never had this table.
"""
from __future__ import annotations

import importlib
import json
import zlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import replace

from sqlalchemy import select, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, object_session

from tessellate import __version__
from tessellate.core import clock, txguard
from tessellate.core.database_base import private_step_reminders
from tessellate.core.session_events import on_session
from tessellate.search import filed_rows, index_store, title_rank
from tessellate.search.index_core import (  # noqa: F401  # re-exported: callers and tests read them here
    _BY_MODEL,
    _SOURCES,
    KINDS,
    SLOT_STRIDE,
    Row,
    Source,
    UnknownSource,
    _in_private_space,
    _table_missing,
    _written,
    logger,
    register,
    sealed_sql,
)
from tessellate.search.index_kinds import _attachment_row, _document_row, _media_row, goals_touched_by_items, reconcile_split_kinds, register_kinds

#: Loaded for its session hooks alone (what a saved document is owed): no name in it is used here.
importlib.import_module("tessellate.search.document_rows")


#: The whiteboard object kinds whose `data.content` is words someone wrote:
#: a board's text box and a map's topic. Images carry a url and reference
#: nodes carry an id of something indexed in its own right.
_WORDED_OBJECT_KINDS = ("text", "topic")

#: bm25 weights for the indexed columns, in column order. A title match is
#: worth four body matches and a tag match two: the same shape, and for the
#: same reason, as `entries_fts`'s own `bm25(entries_fts, 1.0, 4.0)`, where the
#: tag column is weighted over content.
BM25_WEIGHTS = (4.0, 1.0, 2.0)

def source_for(name: str) -> Source:
    """The source called `name`, or a loud failure.

    The driver shape from `core/events.py`: the point is the day someone adds
    a kind and no source with it. `tests/test_search_engine.py` walks `KINDS`
    through here, so the omission fails the build with a message saying what
    to write, instead of that kind silently never being findable.
    """
    try:
        return _SOURCES[name]
    except KeyError:
        raise UnknownSource(
            f"no search index source named {name!r}: register one in "
            f"src/tessellate/search/index.py (see the note source for the shape)"
        ) from None


def sources() -> tuple[Source, ...]:
    return tuple(_SOURCES.values())


def sources_for_kind(kind: str) -> tuple[Source, ...]:
    return tuple(s for s in _SOURCES.values() if s.kind == kind)


# --- the table ----------------------------------------------------------------


def ensure_table(connection) -> bool:  # noqa: ANN001  # a SQLAlchemy Connection
    """Create `search_index` if it is missing. Returns True when it was made.

    Called from `DatabaseManager.__init__` beside `_ensure_fts5`, the same
    additive convention every other schema change here follows.
    An index of the shape before L-general-1564 is converted on the spot (the
    Alembic migration does the same; this covers a start where it did not run).
    """
    index_store.convert(connection)
    index_store.drop_unknown(connection)
    return index_store.create(connection)


def _rowid(source: Source, ref_id: int) -> int:
    return source.slot * SLOT_STRIDE + int(ref_id)


def _write(connection, source: Source, ref_id: int, row: Row | None) -> None:  # noqa: ANN001
    """Replace one row, or remove it when there is nothing to index.

    Delete-then-insert rather than an UPDATE: FTS5 updates are a delete and an
    insert anyway, and one shape covers "changed", "arrived" and "became
    private" without branching.
    """
    rowid = _rowid(source, ref_id)
    index_store.delete(connection, [rowid])
    if row is not None:
        _insert(connection, source, ref_id, row)


def _write_many(connection, work: list[tuple[Source, int, Row | None]]) -> None:  # noqa: ANN001
    """`_write` for several rows at once: one delete for them all (two
    statements however many rows, `index_store.delete`), then the inserts.
    A note's flush touches three sources, and a delete each, two statements
    apiece since L-general-1564, cost a filing job six more than one row's
    (tests/test_background_filing_cost.py)."""
    index_store.delete(connection, [_rowid(source, ref_id) for source, ref_id, _row in work])
    for source, ref_id, row in work:
        if row is not None:
            _insert(connection, source, ref_id, row)


def _insert(connection, source: Source, ref_id: int, row: Row) -> None:  # noqa: ANN001
    index_store.insert(
        connection,
        _rowid(source, ref_id),
        title=row.title,
        body=row.body,
        tags=row.tags,
        kind=source.kind,
        ref_id=int(ref_id),
        source=source.name,
        space=row.space,
        flags=row.flags,
        written=row.written,
        entry_text=row.entry_text,
        sealed=sealed_sql(source.model),
    )


# --- the write path -----------------------------------------------------------


#: Columns no index row reads: a chat question counts every note it surfaced
#: as used, and rewriting those notes' rows was 96 writes per question
#: (2026-11-02, 24 notes; audit 1028 E65 sweep).
_BOOKKEEPING = frozenset({"access_count"})


def _only_bookkeeping(obj: object) -> bool:
    """Whether every column that changed on `obj` is one no index row reads."""
    state = sa_inspect(obj)
    changed = {a.key for a in state.attrs if a.history.has_changes()}
    return bool(changed) and changed <= _BOOKKEEPING


def _changed(session: Session) -> list:
    """What this flush added, and what it changed in a column a row reads."""
    return [*session.new, *(obj for obj in session.dirty if not _only_bookkeeping(obj))]


def _as_stored(session: Session, obj: object, row: Row | None) -> Row | None:
    """A note's row with the words the notebook holds. A filing job may have read the note before the person's last
    save; the flush that writes its category must not put the old words back into search."""
    if row is None or row.entry_text is None or obj in session.new or sa_inspect(obj).attrs.content.history.has_changes():
        return row
    held = row.entry_text
    stored = session.connection().exec_driver_sql("SELECT content FROM entries WHERE id = ?", (int(obj.id),)).scalar()
    if stored is None or stored == held:
        return row
    more = row.body[len(held) :].removeprefix("\n")
    return replace(row, title=_first_line(stored), body="\n".join(part for part in (stored, more) if part), entry_text=stored)


def _flush_work(session: Session) -> list[tuple[Source, int, Row | None]]:
    """Every index row this flush has to write or remove, boards included."""
    work: list[tuple[Source, int, Row | None]] = []
    for obj in list(session.deleted):
        for source in _BY_MODEL.get(type(obj), ()):
            ref_id = getattr(obj, "id", None)
            if ref_id is not None:
                work.append((source, ref_id, None))
    for obj in _changed(session):
        for source in _BY_MODEL.get(type(obj), ()):
            ref_id = getattr(obj, "id", None)
            if ref_id is None:
                continue
            try:
                work.append((source, ref_id, _as_stored(session, obj, source.read(obj))))
            except Exception:  # noqa: BLE001  # see the docstring
                logger.warning("could not index %s %s", source.name, ref_id, exc_info=True)
    work.extend(_boards_touched_by_objects(session, {(s.name, ref) for s, ref, _ in work}))
    work.extend(_notes_touched_by_files(session, {(s.name, ref) for s, ref, _ in work}))
    work.extend(goals_touched_by_items(session, {(s.name, ref) for s, ref, _ in work}))
    return work


@on_session("after_flush")
def _index_on_flush(session: Session, flush_context) -> None:  # noqa: ANN001
    """Keep the index in step with whatever just changed, in the same
    transaction, from the objects already in memory.

    `after_flush` is the one place that knows the whole of a write: what was
    added, what was changed and what was deleted, with every value final and
    every id assigned. Raw SQL through `session.connection()` rather than the
    ORM: this runs *inside* a flush, so anything that touches the unit of work
    would re-enter it.

    An indexing failure is logged and swallowed. That is a guard, not a
    shrug: the alternative is a note that will not save because its index row
    would not write, and a notebook that refuses to record a thought is worse
    in every way than one whose search is briefly behind. `rebuild()` puts it
    right, and the log line says which row.
    """
    if not (session.new or session.dirty or session.deleted):
        return
    if _table_missing(session):
        return
    work = _flush_work(session)
    if not work:
        return
    connection = session.connection()
    if _whole(connection, lambda: _write_many(connection, work)):
        return
    for source, ref_id, row in work:  # then row by row, to name the one that failed
        if not _whole(connection, lambda: _write(connection, source, ref_id, row)):  # noqa: B023  # called at once
            logger.warning("could not write index row for %s %s", source.name, ref_id)


def _whole(connection, write: Callable[[], None]) -> bool:  # noqa: ANN001
    """Run one index write as a unit: True when it was made, else nothing of it stays.

    A removal is two statements, the words and then the row they are read back
    from. Tried again with only the first one done, FTS5 takes the same words
    out twice, and that loses other notes from the index (w-soak-1222).

    With no transaction open (a flush that wrote no row) it is one of its own, begun as a write (`txguard`) and committed
    here, so the file's writer is not held for whatever the session does next.
    """
    try:
        own = txguard.begin_write(connection)
    except OperationalError:  # the writer never came free
        logger.warning("an index write was undone", exc_info=True)
        return False
    connection.exec_driver_sql("SAVEPOINT index_write")
    made = _kept_or_undone(connection, write)
    if own:
        connection.exec_driver_sql("COMMIT")
    return made


def _kept_or_undone(connection, write: Callable[[], None]) -> bool:  # noqa: ANN001
    try:
        write()
    except Exception:  # noqa: BLE001  # see `_index_on_flush`
        logger.warning("an index write was undone", exc_info=True)
        # No savepoint to go back to means SQLite ended the transaction itself (a
        # full disk): this raises, and the save is refused instead of half made.
        connection.exec_driver_sql("ROLLBACK TO index_write")
        connection.exec_driver_sql("RELEASE index_write")
        return False
    connection.exec_driver_sql("RELEASE index_write")
    return True


def _touched_board_ids(session: Session) -> set[int]:
    from tessellate.core.database import WhiteboardObject

    board_ids: set[int] = set()
    for obj in [*session.new, *session.deleted]:
        if isinstance(obj, WhiteboardObject) and obj.board_id is not None:
            board_ids.add(int(obj.board_id))
    for obj in session.dirty:
        if not isinstance(obj, WhiteboardObject):
            continue
        state = sa_inspect(obj)
        moved = state.attrs.board_id.history
        if not (state.attrs.data.history.has_changes() or moved.has_changes()):
            continue
        for board_id in [*(moved.deleted or ()), obj.board_id]:
            if board_id is not None:
                board_ids.add(int(board_id))
    return board_ids


def _boards_touched_by_objects(
    session: Session, done: set[tuple[str, int]]
) -> list[tuple[Source, int, Row | None]]:
    """The board and map rows a whiteboard object's write changed.

    A topic is not a row of its own; its words are part of its board's row
    (`_board_words`), so adding, editing or deleting one has to re-read that
    board. A dirty object whose `data` and `board_id` did not change (a node
    dragged, a colour picked) says nothing new and is skipped: a drag saves
    on every drop, and each would otherwise rewrite the board's row for
    nothing. `done` is what the entry pass already wrote this flush.
    """
    from tessellate.core.database import Entry

    board_ids = _touched_board_ids(session)
    if not board_ids:
        return []
    out: list[tuple[Source, int, Row | None]] = []
    with session.no_autoflush:
        for board_id in sorted(board_ids):
            entry = session.get(Entry, board_id)
            if entry is None:
                continue
            for source in _BY_MODEL.get(Entry, ()):
                if (source.name, board_id) in done:
                    continue
                try:
                    out.append((source, board_id, source.read(entry)))
                except Exception:  # noqa: BLE001  # see `_index_on_flush`
                    logger.warning("could not index %s %s", source.name, board_id, exc_info=True)
    return out


#: At most this much file text joins a note's row: a scanned book's OCR made
#: every save of its note re-index megabytes, and search needs no more.
FILE_WORDS_CAP = 20_000

#: The columns of a file a note's row now carries (`_file_words`).
_READ_COLUMNS = ("caption", "ocr_text", "vision_ocr_text")


def _notes_touched_by_files(session: Session, done: set[tuple[str, int]]) -> list[tuple[Source, int, Row | None]]:
    """The note rows a file's write changed (L564): a picture's caption, OCR and
    vision text are part of its note's row, so a file added, removed or read again
    has to re-read the note. `done` is what this flush already wrote."""
    from tessellate.core.database import Attachment, Entry

    owners: set[int] = {obj.entry_id for obj in [*session.new, *session.deleted] if isinstance(obj, Attachment) and obj.entry_id is not None}
    for obj in session.dirty:
        if isinstance(obj, Attachment) and obj.entry_id is not None:
            state = sa_inspect(obj)
            if any(state.attrs[name].history.has_changes() for name in _READ_COLUMNS):
                owners.add(int(obj.entry_id))
    out: list[tuple[Source, int, Row | None]] = []
    source = _SOURCES["notes"]
    with session.no_autoflush:
        for owner in sorted(owners):
            entry = session.get(Entry, owner)
            if entry is None or ("notes", owner) in done:
                continue
            try:
                out.append((source, owner, source.read(entry)))
            except Exception:  # noqa: BLE001  # see `_index_on_flush`
                logger.warning("could not index notes %s", owner, exc_info=True)
    return out


def reconcile_boards(session: Session) -> bool:
    """Bring the board and map rows in line with what they should say.

    Returns True when anything was written. Run at every startup after the
    table exists, because two changes to what a board's row holds arrived
    after notebooks had already been indexed: maps got a kind (and a slot)
    of their own, and a board's row gained the words on it. Neither can be
    put right by the write path, which only sees what changes from now on.

    A diff, not a rebuild: boards are a handful of rows, so reading them all
    is cheap, and writing only the rows that differ keeps the second and
    every later startup a read-only no-op.
    """
    if _table_missing(session):
        return False
    connection = session.connection()
    changed = False
    for name in ("boards", "maps"):
        source = _SOURCES[name]
        low, high = source.slot * SLOT_STRIDE, (source.slot + 1) * SLOT_STRIDE
        existing = {
            int(ref_id): (title, body, tags, space, flags, written)
            for ref_id, title, body, tags, space, flags, written in connection.exec_driver_sql(
                "SELECT ref_id, title, body, tags, space, flags, written FROM search_rows "
                "WHERE rowid >= ? AND rowid < ?",
                (low, high),
            ).all()
        }
        wanted = dict(source.scan(session))
        for ref_id, row in wanted.items():
            shape = (row.title, row.body, row.tags, row.space, row.flags, row.written)
            if existing.get(ref_id) != shape:
                _write(connection, source, ref_id, row)
                changed = True
        for ref_id in existing.keys() - wanted.keys():
            _write(connection, source, ref_id, None)
            changed = True
    return changed


def touch(session: Session, source_name: str, ref_id: int) -> None:
    """Re-index one thing by hand.

    For the writes the ORM cannot see: a bulk `UPDATE`, a raw migration, a
    file whose OCR text was filled in by a job that wrote it with
    `session.execute`. It re-reads the object rather than trusting a caller's
    copy.
    """
    if _table_missing(session):
        return
    source = source_for(source_name)
    obj = session.get(source.model, ref_id)
    #: Every source of the model: a file and a picture are one table, each reading None for the other's.
    _write_many(session.connection(), [(each, ref_id, each.read(obj) if obj is not None else None) for each in _BY_MODEL.get(source.model, (source,))])
    if source_name == "attachments" and obj is not None:
        # The note carries its files' words (L564): refresh it with them.
        touch(session, "notes", int(obj.entry_id))


def forget(session: Session, model: type, ids: Iterable[int]) -> int:
    """Take rows out for things a bulk statement is about to delete, or has.

    `touch` above re-reads one object; this is its bulk half, for the deletes
    that never reach the flush hook: emptying the bin (`manager_purge._hard_delete`
    runs `DELETE FROM entries WHERE id IN (...)`) and deleting a space (every
    table in `routes_spaces.delete_space` goes by a query-level delete). Both
    left their rows here for good, measured: a purged note stayed findable
    with `is:deleted`, and a deleted space's notes, documents and reminders
    stayed findable from All spaces. Every source of the model is cleared,
    because a note and a board share `Entry` and the caller cannot know
    which of the two a row was indexed as. Returns rows removed.
    """
    wanted = [int(ref_id) for ref_id in ids]
    if not wanted or _table_missing(session):
        return 0
    rowids = [_rowid(source, ref_id) for source in _BY_MODEL.get(model, ()) for ref_id in wanted]
    # In chunks inside: SQLite's default bound-parameter ceiling is 999 on
    # older builds, and a bin can hold more notes than that.
    return index_store.delete(session.connection(), rowids)


#: When the index was last rebuilt from scratch in this process, and with how
#: many rows per kind, for `/search/stats`. None until the first rebuild: a
#: notebook whose index has only ever been kept up by the flush hook has no
#: "last rebuilt" to report, and inventing one would say it was checked.
_last_rebuild: dict | None = None


def last_rebuild() -> dict | None:
    return dict(_last_rebuild) if _last_rebuild else None


def rebuild(session: Session, only: str | None = None) -> dict[str, int]:
    """Index everything from scratch. Returns rows written per kind.

    Two callers. A database that has never had the table (a notebook from
    before this existed): `DatabaseManager` runs it once at startup when
    `ensure_table` reports it created the table. And the re-index job
    (`model_manager._run_reindex`, behind Settings' "Rebuild search index"),
    which is the way to ask for one after a restore, an import or a bug; it
    was the one thing that could not be asked for (the `search-reindex-job`
    row). Never a request's own work: on a large notebook it is a job.
    """
    global _last_rebuild
    if _table_missing(session):
        return {}
    connection = session.connection()
    written: dict[str, int] = {kind: 0 for kind in KINDS}
    for source in _SOURCES.values():
        if only and source.name != only:
            continue
        index_store.delete_range(connection, source.slot * SLOT_STRIDE, (source.slot + 1) * SLOT_STRIDE)
        for ref_id, row in source.scan(session):
            _write(connection, source, ref_id, row)
            written[source.kind] += 1
    if not only:
        _last_rebuild = {"at": clock.utc().astimezone().isoformat(timespec="seconds"), "rows": dict(written)}
    return written


def counts(session: Session) -> dict[str, int]:
    """How many rows the index holds per kind. Every kind is a key, at zero
    when nothing of that kind exists: "no bookmarks" and "bookmarks are not
    indexed" are different answers and a missing key renders them the same."""
    tally = {kind: 0 for kind in KINDS}
    if _table_missing(session):
        return tally
    rows = session.execute(text("SELECT kind, count(*) FROM search_docs GROUP BY kind")).all()
    for kind, count in rows:
        if kind in tally:
            tally[kind] = int(count)
    return tally


# --- the sources --------------------------------------------------------------
#
# One per kind, registered at import. Each `read` takes an object that is
# already in memory and returns the row, or None for "this must not be in the
# index" (deleted, private, a board being read by the note source).


def _first_line(text_value: str | None, limit: int = 120) -> str:
    return title_rank.opening(text_value, limit)


def _tagstext(raw: str | None) -> str:
    try:
        parsed = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return ""
    return " ".join(str(tag) for tag in parsed) if isinstance(parsed, list) else ""


def _entry_kind(entry) -> str:  # noqa: ANN001
    """"note", "board" or "map" for one row of the entries table.

    The same read as `entry.manager_purge.board_type_of`, repeated rather than
    imported for the reason this module imports nothing from above it: the
    index sits under the entry layer. Tolerant of every shape a JSON text
    column can hold: a bad value is an ordinary board, never an exception in
    the middle of a flush.
    """
    if not bool(getattr(entry, "is_board", False)):
        return "note"
    from tessellate.entry import private_board  # lazily: the index sits under the entry layer

    return "map" if private_board.settings_of(entry).get("type") == "map" else "board"


def _board_words(entry) -> str:  # noqa: ANN001
    """The words written on a board or a map: its text boxes and topics.

    Raw SQL on the entry's own session connection, not an ORM query: this
    runs inside `after_flush`, where anything touching the unit of work would
    re-enter it, and after the flush's SQL, so a topic added, edited or
    deleted in the same flush is already what the table says.
    """
    session = object_session(entry)
    board_id = getattr(entry, "id", None)
    if session is None or board_id is None or _table_missing(session):
        return ""
    placeholders = ", ".join("?" * len(_WORDED_OBJECT_KINDS))
    rows = session.connection().exec_driver_sql(
        f"SELECT data FROM whiteboard_objects WHERE board_id = ? AND kind IN ({placeholders}) "
        "ORDER BY id",
        (int(board_id), *_WORDED_OBJECT_KINDS),
    ).all()
    words = []
    for (raw,) in rows:
        try:
            data = json.loads(raw or "{}")
        except (TypeError, ValueError):
            continue
        content = data.get("content") if isinstance(data, dict) else None
        if isinstance(content, str) and content.strip():
            words.append(content.strip())
    return "\n".join(words)


def _file_words(entry) -> str:  # noqa: ANN001
    """The words in a note's pictures and files: each one's caption, OCR text and
    vision reading, and its pages' (L564). Raw SQL on the entry's own connection,
    for the reason `_board_words` gives."""
    session = object_session(entry)
    note_id = getattr(entry, "id", None)
    if session is None or note_id is None or _table_missing(session):
        return ""
    connection = session.connection()
    files = connection.exec_driver_sql(
        "SELECT id, caption, ocr_text, vision_ocr_text FROM attachments WHERE entry_id = ? ORDER BY id", (int(note_id),)
    ).all()
    parts = [part for _id, *readings in files for part in readings]
    if files:
        marks = ", ".join("?" * len(files))
        for body, caption in connection.exec_driver_sql(
            f"SELECT text, caption FROM page_reads WHERE kind = 'attachment' AND source_id IN ({marks}) ORDER BY source_id, page",
            tuple(row[0] for row in files),
        ).all():
            parts.extend((body, caption))
    seen: set[str] = set()
    kept = [p for p in (str(part or "").strip() for part in parts) if p and not (p in seen or seen.add(p))]
    return "\n".join(kept)[:FILE_WORDS_CAP]


def _entry_row(entry, *, want: str) -> Row | None:  # noqa: ANN001
    """A note, a board or a map, from the same table.

    A private note is never indexed, for the reason its ciphertext exists: an
    index of what an encrypted note says is the encryption undone. A binned or
    archived note *is* indexed, with a flag, so the bin stays searchable.
    """
    if entry is None or bool(getattr(entry, "is_private", False)):
        return None
    if _entry_kind(entry) != want:
        return None
    flags = []
    if getattr(entry, "pinned", False):
        flags.append("pinned")
    if getattr(entry, "is_deleted", False):
        flags.append("deleted")
    if getattr(entry, "archived_at", None):
        flags.append("archived")
    if getattr(entry, "is_draft", False):
        flags.append("draft")
    if getattr(entry, "source_url", None):
        flags.append("clipped")
    content = entry.content or ""
    body = content
    words = _board_words(entry) if want != "note" else _file_words(entry)
    if words:
        body = f"{content}\n{words}" if content else words
    return Row(
        title=_first_line(content),
        body=body,
        entry_text=content,
        tags=_tagstext(getattr(entry, "tags", "[]")),
        space=getattr(entry, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(entry, "created_at", None)),
    )


def _scan_entries(session: Session, *, want: str) -> Iterator[tuple[int, Row]]:
    from tessellate.core.database import Entry

    query = select(Entry).where(Entry.is_private == False)  # noqa: E712
    # Boards are a handful of rows in a notebook of thousands of notes, and
    # `reconcile_boards` scans them at every startup, so that scan must not
    # read every note to throw them away.
    query = query.where(Entry.is_board == (want != "note"))  # noqa: E712
    for entry in session.scalars(query):
        row = _entry_row(entry, want=want)
        if row is not None:
            yield entry.id, row


def _register_all() -> None:
    """Every source, in one place, so adding a kind is one block of code."""
    from tessellate.core.database import (
        AskTurn,
        Attachment,
        Bookmark,
        Conversation,
        Document,
        Entry,
        MediaUpload,
        Recording,
        Reminder,
    )
    register(
        Source(
            name="notes",
            kind="note",
            slot=1,
            model=Entry,
            read=lambda obj: _entry_row(obj, want="note"),
            scan=lambda session: _scan_entries(session, want="note"),
        )
    )
    register(
        Source(
            name="boards",
            kind="board",
            slot=2,
            model=Entry,
            read=lambda obj: _entry_row(obj, want="board"),
            scan=lambda session: _scan_entries(session, want="board"),
        )
    )
    register(
        Source(
            name="maps",
            kind="map",
            #: The next free slot, not 2: slots are permanent, and a map row
            #: written under the boards slot before this source existed is
            #: moved by `reconcile_boards`, not reinterpreted.
            slot=8,
            model=Entry,
            read=lambda obj: _entry_row(obj, want="map"),
            scan=lambda session: _scan_entries(session, want="map"),
        )
    )
    register(
        Source(
            name="documents",
            kind="document",
            slot=3,
            model=Document,
            read=_document_row,
            scan=lambda session: (
                (doc.id, _document_row(doc)) for doc in session.scalars(select(Document))
            ),
        )
    )
    register_kinds()
    register(
        Source(
            name="attachments",
            kind="file",
            slot=4,
            model=Attachment,
            read=_attachment_row,
            scan=lambda session: (
                (att.id, _attachment_row(att)) for att in session.scalars(select(Attachment))
            ),
        )
    )
    register(
        Source(
            name="media",
            kind="file",
            slot=5,
            model=MediaUpload,
            read=_media_row,
            scan=lambda session: (
                (media.id, _media_row(media)) for media in session.scalars(select(MediaUpload))
            ),
        )
    )
    register(
        Source(
            name="bookmarks",
            kind="bookmark",
            slot=6,
            model=Bookmark,
            read=_bookmark_row,
            scan=lambda session: (
                (mark.id, _bookmark_row(mark)) for mark in session.scalars(select(Bookmark))
            ),
        )
    )
    register(
        Source(
            name="reminders",
            kind="reminder",
            slot=7,
            model=Reminder,
            read=_reminder_row,
            scan=lambda session: (
                (rem.id, _reminder_row(rem)) for rem in session.scalars(select(Reminder))
            ),
        )
    )
    register(
        Source(
            name="conversations",
            kind="chat",
            slot=9,
            model=Conversation,
            read=_conversation_row,
            scan=lambda session: (
                (conv.id, _conversation_row(conv)) for conv in session.scalars(select(Conversation))
            ),
        )
    )
    register(
        Source(
            name="ask_turns",
            kind="chat",
            slot=10,
            model=AskTurn,
            read=_ask_turn_row,
            scan=lambda session: (
                (turn.id, _ask_turn_row(turn)) for turn in session.scalars(select(AskTurn))
            ),
        )
    )
    register(
        Source(
            name="recordings",
            kind="recording",
            slot=11,
            model=Recording,
            read=_recording_row,
            scan=lambda session: (
                (rec.id, _recording_row(rec)) for rec in session.scalars(select(Recording))
            ),
        )
    )


def _bookmark_row(mark) -> Row | None:  # noqa: ANN001
    if mark is None or getattr(mark, "deleted_at", None) is not None or _in_private_space(mark):
        return None
    flags = ["pinned"] if getattr(mark, "pinned", False) else []
    return Row(
        title=mark.title or mark.url or "",
        body="\n".join(part for part in (mark.url, mark.note) if part),
        tags=" ".join(part for part in (getattr(mark, "group_name", ""), (getattr(mark, "tags", "") or "").replace(",", " ")) if part),
        space=getattr(mark, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(mark, "created_at", None)),
    )


def _on_private_note(rem) -> bool:  # noqa: ANN001
    """A reminder on a private note or document is not indexed: its words are the note's, in the clear (L-general-638)."""
    from tessellate.core.database import Document, Entry

    paper, held = getattr(rem, "document_id", None), object_session(rem)
    #: Off the table itself: a session that reads for the AI is shown no private document, so it could not say.
    if paper and held is not None and held.scalar(select(Document.__table__.c.is_private).where(Document.__table__.c.id == paper)):
        return True
    session = object_session(rem)
    if session is not None and private_step_reminders(session, [rem.id]):
        return True
    entry_id = getattr(rem, "entry_id", None)
    session = session if entry_id else None
    entry = session.get(Entry, entry_id) if session is not None else None
    return bool(entry is not None and entry.is_private)


def _reminder_row(rem) -> Row | None:  # noqa: ANN001
    if rem is None or getattr(rem, "deleted_at", None) is not None or _in_private_space(rem) or _on_private_note(rem):
        return None
    flags = ["done"] if getattr(rem, "done", False) else ["open"]
    if getattr(rem, "priority", "") == "high":
        flags.append("urgent")
    return Row(
        title=rem.text or "",
        body=rem.text or "",
        space=getattr(rem, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(rem, "due_at", None)),
    )


def _conversation_row(conv) -> Row | None:  # noqa: ANN001
    """A saved chat: its title, and every turn's words as one body.

    One row per chat rather than per message: the rowid is the chat's id
    (`_rowid`), and a hit opens the chat, which is where its turns are read.
    """
    if conv is None or _in_private_space(conv):
        return None
    try:
        messages = json.loads(conv.messages or "[]")
    except (TypeError, ValueError):
        messages = []
    words = [
        message["content"]
        for message in (messages if isinstance(messages, list) else [])
        if isinstance(message, dict) and isinstance(message.get("content"), str) and message["content"].strip()
    ]
    flags = []
    if getattr(conv, "pinned", False):
        flags.append("pinned")
    if getattr(conv, "archived_at", None):
        flags.append("archived")
    return Row(
        title=conv.title or "",
        body="\n".join(words),
        space=getattr(conv, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(conv, "created_at", None)),
    )


def _ask_turn_row(turn) -> Row | None:  # noqa: ANN001
    """One question asked in the Ask box, with its answer."""
    if turn is None or _in_private_space(turn):
        return None
    return Row(
        title=turn.question or "",
        body="\n".join(part for part in (turn.question, turn.answer) if part),
        space=getattr(turn, "workspace_id", "default") or "default",
        flags="pinned" if getattr(turn, "pinned", False) else "",
        written=_written(getattr(turn, "created_at", None)),
    )


def _recording_row(rec) -> Row | None:  # noqa: ANN001
    """A kept recording: its name and the lines said in it.

    A take still being made (`state` "recording") and one in the bin are out,
    as a binned document is; the transcript lines are joined without their
    timings, which a search has no use for (the recording's own sheet seeks)."""
    if rec is None or getattr(rec, "deleted_at", None) is not None or rec.state != "saved" or _in_private_space(rec):
        return None
    from tessellate.core import transcript

    spoken = " ".join(str(seg.get("text") or "").strip() for seg in transcript.loads(rec.segments))
    #: The comments pressed onto marks while recording ("ask about the retry
    #: budget") are words the person wrote about the recording; they were the
    #: one thing on it a search could not find.
    marked = " ".join(mark["note"].strip() for mark in transcript.marks_of(rec) if mark["note"].strip())
    return Row(
        title=rec.title or "Recording",
        body="\n".join(filter(None, (" ".join(filter(None, (spoken.strip(), marked))), filed_rows.property_lines(rec)))),
        tags=filed_rows.words(rec.derived or "", rec),
        space=getattr(rec, "workspace_id", "default") or "default",
        written=_written(getattr(rec, "created_at", None)),
    )


#: Sources added after notebooks had already been indexed. The write path only
#: sees what changes from now on, so a chat saved before chats were a kind
#: would never be found; `reconcile_sources` fills each one once.
_LATE_SOURCES = ("conversations", "ask_turns", "recordings", "diagrams", "code_files", "attachment_images", "media_images", "snippets", "goals")


def reconcile_sources(session: Session) -> bool:
    """Index a late source whose slot is empty while its table is not.

    Returns True when anything was written. Run at every startup after the
    table exists, beside `reconcile_boards`: a check of two `LIMIT 1` reads
    once a notebook has been filled, so the second startup is a no-op.
    """
    if _table_missing(session):
        return False
    connection = session.connection()
    changed = False
    for name in _LATE_SOURCES:
        source = _SOURCES[name]
        low, high = source.slot * SLOT_STRIDE, (source.slot + 1) * SLOT_STRIDE
        held = connection.exec_driver_sql(
            "SELECT 1 FROM search_docs WHERE rowid >= ? AND rowid < ? LIMIT 1", (low, high)
        ).first()
        if held is not None or session.scalars(select(source.model.id).limit(1)).first() is None:
            continue
        for ref_id, row in source.scan(session):
            _write(connection, source, ref_id, row)
            changed = changed or row is not None
    return changed


def _files_without_their_words(session: Session) -> list[tuple[str, int]]:
    """Files whose text was read and whose index row holds none: the background readers stored it with a bulk
    `UPDATE`, which the flush hook never sees, until 2026-12-22."""
    connection = session.connection()
    return [
        (name, int(ref_id))
        for name, pictures in (("attachments", "attachment_images"), ("media", "media_images"))
        for table in [_SOURCES[name].model.__tablename__]
        for (ref_id,) in connection.exec_driver_sql(
            f"SELECT f.id FROM {table} f JOIN search_docs d ON d.rowid IN (f.id + ?, f.id + ?) "  # noqa: S608
            "WHERE d.extra = '' AND trim(coalesce(f.caption, '') || coalesce(f.ocr_text, '') || coalesce(f.vision_ocr_text, '')) != ''",
            (_SOURCES[name].slot * SLOT_STRIDE, _SOURCES[pictures].slot * SLOT_STRIDE),
        ).all()
    ]


def reconcile_filed(session: Session) -> bool:
    """Write the rows of things tagged, or given a property, before the index held either (L-general-4609).
    A diff over the ones that have any, so a second startup writes nothing."""
    from tessellate.core.filed import Filed

    if _table_missing(session):
        return False
    from tessellate.core.database import Entry

    connection, stale = session.connection(), []
    for model in Filed.__subclasses__():
        filed = session.scalars(select(model).where(model.tags.not_in(("", "[]")) | model.properties.not_in(("", "{}")))).all()
        #: A file's row asks its note; held here, they are one read rather than one each.
        owners = {i for obj in filed if (i := getattr(obj, "entry_id", None)) is not None}
        notes = session.scalars(select(Entry).where(Entry.id.in_(owners))).all() if owners else []
        for obj in filed:
            for source in _BY_MODEL.get(model, ()):
                row = source.read(obj)
                if row is None:
                    continue
                held = connection.exec_driver_sql("SELECT tags, body FROM search_rows WHERE rowid = ?", (_rowid(source, obj.id),)).first()
                if held is None or tuple(held) != (row.tags, row.body):
                    stale.append((source, obj.id, row))
        del notes  # until here the session's identity map may not drop them
    _write_many(connection, stale)
    return bool(stale)


def reconcile_note_files(session: Session) -> bool:
    """Put the files' words into the rows of notes that hold files read before
    this existed (L564). A diff over the notes that hold a file with a reading:
    a second startup writes nothing. A file's own row left without its words is
    written again first, and its note's with it (`touch`)."""
    if _table_missing(session):
        return False
    bare = _files_without_their_words(session)
    for name, ref_id in bare:
        touch(session, name, ref_id)
    from tessellate.core.database import Entry

    connection = session.connection()
    source = _SOURCES["notes"]
    changed = bool(bare)
    for owner in _notes_missing_file_words(connection, source):
        entry = session.get(Entry, owner)
        row = source.read(entry) if entry is not None else None
        held = connection.exec_driver_sql("SELECT body FROM search_rows WHERE rowid = ?", (_rowid(source, owner),)).first()
        #: Compared still: words past `FILE_WORDS_CAP` are never in the row, and are no reason to write it.
        if row is not None and held is not None and held[0] != row.body:
            _write(connection, source, owner, row)
            changed = True
    return changed


def _notes_missing_file_words(connection, source: Source) -> list[int]:  # noqa: ANN001
    """The notes whose row lacks a reading one of their files holds, asked in one query: reading every note
    with a file to compare it cost 196 ms of each start on 500 of them (L-general-7503)."""
    def lacks(column: str) -> str:
        word = f"trim(coalesce({column}, ''), char(9, 10, 13, 32))"
        return f"({word} != '' AND instr(r.body, {word}) = 0)"

    of_file = " OR ".join(map(lacks, ("a.caption", "a.ocr_text", "a.vision_ocr_text")))
    of_page = " OR ".join(map(lacks, ("p.text", "p.caption")))
    return [
        int(i)
        for (i,) in connection.exec_driver_sql(
            "SELECT DISTINCT a.entry_id FROM attachments a JOIN search_rows r ON r.rowid = a.entry_id + ? "  # noqa: S608  # fixed names
            f"WHERE {of_file} OR EXISTS (SELECT 1 FROM page_reads p WHERE p.kind = 'attachment' AND p.source_id = a.id AND ({of_page}))",
            (source.slot * SLOT_STRIDE,),
        ).all()
    ]


def reconcile_private_files(session: Session) -> bool:
    """Drop the search rows of files on private notes (SEC-A2).

    Returns True when anything was removed. Files on private notes were
    indexed until the row builder began leaving them out; the write path only
    clears a row when the note's privacy changes, so rows made before that fix
    stay until this runs. Run at every startup beside `reconcile_boards`: one
    indexed read once clean.
    """
    from tessellate.core.database import Attachment, Entry

    if _table_missing(session):
        return False
    connection = session.connection()
    private = set(
        session.scalars(
            select(Attachment.id).join(Entry, Entry.id == Attachment.entry_id).where(Entry.is_private == True)  # noqa: E712
        ).all()
    )
    stale: set[int] = set()
    for name in ("attachments", "attachment_images"):
        source = _SOURCES[name]
        low, high = source.slot * SLOT_STRIDE, (source.slot + 1) * SLOT_STRIDE
        held = {
            int(ref_id)
            for (ref_id,) in connection.exec_driver_sql(
                "SELECT ref_id FROM search_docs WHERE rowid >= ? AND rowid < ?", (low, high)
            ).all()
        }
        for ref_id in held & private:
            _write(connection, source, ref_id, None)
            stale.add(ref_id)
    return bool(stale)


#: Bump when a row's shape changes in a way a `reconcile_*` puts right and no source or slot moves with it.
INDEX_SHAPE = 1


def _reconcile_stamp() -> int:
    """What the start repairs below were last run for: the release, the row shape and the sources."""
    sources = ",".join(f"{name}:{source.slot}" for name, source in sorted(_SOURCES.items()))
    return zlib.crc32(f"{__version__}|{INDEX_SHAPE}|{sources}|{','.join(_LATE_SOURCES)}".encode())


_STAMP_TABLE = "CREATE TABLE IF NOT EXISTS index_stamp (v INTEGER NOT NULL)"


def reconciled(connection) -> bool:  # noqa: ANN001
    """True when the start repairs have run here for this release: they put right what an older one wrote."""
    connection.exec_driver_sql(_STAMP_TABLE)
    return connection.exec_driver_sql("SELECT v FROM index_stamp").scalar() == _reconcile_stamp()


def stamp_reconciled(session: Session) -> None:
    connection = session.connection()
    connection.exec_driver_sql(_STAMP_TABLE)
    connection.exec_driver_sql("DELETE FROM index_stamp")
    connection.exec_driver_sql("INSERT INTO index_stamp VALUES (?)", (_reconcile_stamp(),))


def late_repairs() -> tuple[Callable[[Session], bool], ...]:
    """The start repairs that can wait for the lock screen, in the order they need (split kinds before the sources
    that refill the slots they empty). `reconcile_private_files` is not one: a start waits for it."""
    return (reconcile_boards, reconcile_split_kinds, reconcile_sources, reconcile_note_files, reconcile_filed)


_register_all()
