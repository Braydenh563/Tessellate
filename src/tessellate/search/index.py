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

import json
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import event, select, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session, object_session

from tessellate.core import clock
from tessellate.search import title_rank

logger = logging.getLogger("tessellate.search.index")

#: The kinds the engine can return, and the kinds `kind:` accepts. The spec
#: (`tests/test_search_engine_spec.py`) names the first six; `map` came after
#: it. Reported: "Mind maps don't show in the Find anything universal search".
#: A map is a board whose `board_settings` says `type: "map"` (MINDMAP_PLAN
#: §4), and indexing it as a `board` meant the finder could only ever call it
#: one; a previous pass relabelled the board chip "boards & maps" instead of
#: telling the two apart, which the data always could.
#: `chat` came with the search box (decision 46): a saved chat and an Ask
#: turn are both something the person wrote and read, and "where did I ask
#: about that" was the one question the box could not answer.
#: `recording` came with the audio set (ledger libr-1011 row 1218): a kept
#: take is found by its title and by what was said in it.
#: `image`, `diagram`, `code` and `goal` came with "search finds every kind"
#: (L-general-177/178): a picture, a Mermaid diagram, a code file or snippet and a goal
#: were each found as a `file` or a `document`, or not at all, so a chip could not ask
#: for them and a row could not wear their own glyph and word.
KINDS = ("note", "document", "board", "map", "file", "bookmark", "reminder", "chat", "recording", "image", "diagram", "code", "goal")

#: The kinds whose `ref_id` is an `entries.id`: the ones the embedding matrix
#: and the link graph know, so the only ones cosine and graph distance can
#: score. One name for it, because the engine asked "note or board" in five
#: places and a sixth that forgot the map would score maps at zero silently.
ENTRY_KINDS = ("note", "board", "map")

#: The whiteboard object kinds whose `data.content` is words someone wrote:
#: a board's text box and a map's topic. Images carry a url and reference
#: nodes carry an id of something indexed in its own right.
_WORDED_OBJECT_KINDS = ("text", "topic")

#: The FTS5 table's columns, in order. The first three are indexed (they are
#: what a query matches against); the rest are UNINDEXED, which in FTS5 means
#: "stored and readable, but not searchable": they are filters and payload, and
#: indexing them would let a note about "the file" match `has:file`.
_COLUMNS = (
    "title",
    "body",
    "tags",
    "kind",
    "ref_id",
    "source",
    "space",
    "flags",
    "written",
)

#: bm25 weights for the indexed columns, in column order. A title match is
#: worth four body matches and a tag match two: the same shape, and for the
#: same reason, as `entries_fts`'s own `bm25(entries_fts, 1.0, 4.0)`, where the
#: tag column is weighted over content.
BM25_WEIGHTS = (4.0, 1.0, 2.0)

#: How rowids are shared out between sources. A regular FTS5 table can delete
#: by rowid in O(1) and can only delete by anything else with a full scan, so
#: every row's identity has to *be* its rowid: `slot * SLOT_STRIDE + ref_id`.
#: A stride of a trillion leaves room for a trillion rows per source, which is
#: eleven orders of magnitude more than a personal notebook will ever hold, and
#: keeps the arithmetic readable in a debugger.
SLOT_STRIDE = 1_000_000_000_000


@dataclass(frozen=True)
class Row:
    """One indexable thing, as the index wants it."""

    title: str
    body: str
    tags: str = ""
    space: str = "default"
    #: Space-separated words that `is:` and `has:` can ask about, e.g.
    #: `pinned`, `archived`, `done`. Only what the row itself knows: whether a
    #: note has an attachment is a different table's business and is answered
    #: by the engine over the candidates, not by a join on every save.
    flags: str = ""
    #: ISO date, for `before:`/`after:` without parsing text at query time.
    written: str = ""


@dataclass(frozen=True)
class Source:
    """Where one kind's rows come from.

    `read` is the incremental path (one object that just changed, already in
    memory, so no query); `scan` is the rebuild path. `slot` is permanent: it
    is baked into every rowid this source has ever written, so changing one
    orphans that source's rows. New sources take the next free number.
    """

    name: str
    kind: str
    slot: int
    model: type
    read: Callable[[object], Row | None]
    scan: Callable[[Session], Iterable[tuple[int, Row]]]


_SOURCES: dict[str, Source] = {}
_BY_MODEL: dict[type, list[Source]] = {}


class UnknownSource(KeyError):
    """Asked for a source that was never registered. See `source_for`."""


def register(source: Source) -> Source:
    """Add a source. Called once per kind at import time, below."""
    if source.name in _SOURCES:
        raise ValueError(f"search index source {source.name!r} is registered twice")
    for existing in _SOURCES.values():
        if existing.slot == source.slot:
            raise ValueError(
                f"search index source {source.name!r} reuses slot {source.slot}, "
                f"which belongs to {existing.name!r}: slots are permanent"
            )
    if source.kind not in KINDS:
        raise ValueError(f"search index source {source.name!r} has kind {source.kind!r}, not in KINDS")
    _SOURCES[source.name] = source
    _BY_MODEL.setdefault(source.model, []).append(source)
    return source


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
    """
    existed = connection.exec_driver_sql(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='search_index'"
    ).scalar()
    if existed:
        return False
    columns = ", ".join(
        column if column in ("title", "body", "tags") else f"{column} UNINDEXED"
        for column in _COLUMNS
    )
    connection.exec_driver_sql(
        f"CREATE VIRTUAL TABLE search_index USING fts5({columns}, tokenize='porter unicode61')"
    )
    return True


def _rowid(source: Source, ref_id: int) -> int:
    return source.slot * SLOT_STRIDE + int(ref_id)


def _write(connection, source: Source, ref_id: int, row: Row | None) -> None:  # noqa: ANN001
    """Replace one row, or remove it when there is nothing to index.

    Delete-then-insert rather than an UPDATE: FTS5 updates are a delete and an
    insert anyway, and one shape covers "changed", "arrived" and "became
    private" without branching.
    """
    rowid = _rowid(source, ref_id)
    connection.exec_driver_sql("DELETE FROM search_index WHERE rowid = ?", (rowid,))
    if row is None:
        return
    connection.exec_driver_sql(
        f"INSERT INTO search_index(rowid, {', '.join(_COLUMNS)}) "
        f"VALUES ({', '.join('?' * (len(_COLUMNS) + 1))})",
        (
            rowid,
            row.title,
            row.body,
            row.tags,
            source.kind,
            int(ref_id),
            source.name,
            row.space,
            row.flags,
            row.written,
        ),
    )


# --- the write path -----------------------------------------------------------


def _table_missing(session: Session) -> bool:
    """True when this database has no `search_index` yet.

    Cached per session: a test that builds a bare `Base.metadata` database
    without `DatabaseManager` has no such table, and a failed write on every
    flush would be both noisy and slow.
    """
    known = session.info.get("memorymap_index_table")
    if known is None:
        known = bool(
            session.execute(
                text("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='search_index'")
            ).scalar()
        )
        session.info["memorymap_index_table"] = known
    return not known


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
                work.append((source, ref_id, source.read(obj)))
            except Exception:  # noqa: BLE001  # see the docstring
                logger.warning("could not index %s %s", source.name, ref_id, exc_info=True)
    work.extend(_boards_touched_by_objects(session, {(s.name, ref) for s, ref, _ in work}))
    work.extend(_notes_touched_by_files(session, {(s.name, ref) for s, ref, _ in work}))
    work.extend(_goals_touched_by_items(session, {(s.name, ref) for s, ref, _ in work}))
    return work


@event.listens_for(Session, "after_flush")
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
    for source, ref_id, row in work:
        try:
            _write(connection, source, ref_id, row)
        except Exception:  # noqa: BLE001  # see the docstring
            logger.warning("could not write index row for %s %s", source.name, ref_id, exc_info=True)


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


def _goals_touched_by_items(session: Session, done: set[tuple[str, int]]) -> list[tuple[Source, int, Row | None]]:
    """The goal rows a goal item's write changed: the items' lines are part of the goal's
    row (`_goal_row`), so an item added, ticked or removed re-reads its goal."""
    from tessellate.core.database import Goal, GoalItem

    owners = {int(obj.goal_id) for obj in [*session.new, *session.deleted, *session.dirty] if isinstance(obj, GoalItem) and obj.goal_id is not None}
    out: list[tuple[Source, int, Row | None]] = []
    source = _SOURCES["goals"]
    with session.no_autoflush:
        for owner in sorted(owners):
            goal = session.get(Goal, owner)
            if goal is None or ("goals", owner) in done:
                continue
            try:
                out.append((source, owner, source.read(goal)))
            except Exception:  # noqa: BLE001  # see `_index_on_flush`
                logger.warning("could not index goals %s", owner, exc_info=True)
    return out


def reconcile_split_kinds(session: Session) -> bool:
    """Take a document, picture or file row out of the slot it was written under before
    diagrams, code files and images were kinds of their own. Run before `reconcile_sources`,
    which then fills the new slots. Ids and types only (no content is read), and a second
    startup finds nothing to delete."""
    if _table_missing(session):
        return False
    from tessellate.core.database import Attachment, Document, MediaUpload

    moved: dict[str, list[int]] = {
        "documents": [i for i, file_type in session.execute(select(Document.id, Document.file_type)) if _document_kind(file_type) != "document"],
        "attachments": [i for i, mime in session.execute(select(Attachment.id, Attachment.mime)) if _is_image(mime)],
        "media": [i for i, name in session.execute(select(MediaUpload.id, MediaUpload.filename)) if _media_is_image(name)],
    }
    connection = session.connection()
    removed = 0
    for name, ids in moved.items():
        slot = _SOURCES[name].slot
        for start in range(0, len(ids), 500):
            chunk = [slot * SLOT_STRIDE + int(ref_id) for ref_id in ids[start : start + 500]]
            result = connection.exec_driver_sql(
                f"DELETE FROM search_index WHERE rowid IN ({', '.join('?' * len(chunk))})", tuple(chunk)
            )
            removed += max(result.rowcount or 0, 0)
    return removed > 0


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
                "SELECT ref_id, title, body, tags, space, flags, written FROM search_index "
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
    for each in _BY_MODEL.get(source.model, (source,)):
        _write(session.connection(), each, ref_id, each.read(obj) if obj is not None else None)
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
    removed = 0
    connection = session.connection()
    # In chunks: SQLite's default bound-parameter ceiling is 999 on older
    # builds, and a bin can hold more notes than that.
    for start in range(0, len(rowids), 500):
        chunk = rowids[start : start + 500]
        result = connection.exec_driver_sql(
            f"DELETE FROM search_index WHERE rowid IN ({', '.join('?' * len(chunk))})",
            tuple(chunk),
        )
        removed += max(result.rowcount or 0, 0)
    return removed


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
        connection.exec_driver_sql(
            "DELETE FROM search_index WHERE rowid >= ? AND rowid < ?",
            (source.slot * SLOT_STRIDE, (source.slot + 1) * SLOT_STRIDE),
        )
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
    rows = session.execute(text("SELECT kind, count(*) FROM search_index GROUP BY kind")).all()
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


def _written(value: datetime | date | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    return value.isoformat()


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
    try:
        parsed = json.loads(getattr(entry, "board_settings", None) or "{}")
    except (TypeError, ValueError):
        return "board"
    if isinstance(parsed, dict) and parsed.get("type") == "map":
        return "map"
    return "board"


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
        BoardLibraryItem,
        Document,
        Entry,
        Goal,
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
    for name, kind, slot in (("diagrams", "diagram", 12), ("code_files", "code", 13)):
        register(
            Source(
                name=name,
                kind=kind,
                slot=slot,
                model=Document,
                read=lambda obj, kind=kind: _document_row(obj, want=kind),
                scan=lambda session, kind=kind: (
                    (doc.id, _document_row(doc, want=kind)) for doc in session.scalars(select(Document))
                ),
            )
        )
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
            name="attachment_images",
            kind="image",
            slot=14,
            model=Attachment,
            read=lambda obj: _attachment_row(obj, want="image"),
            scan=lambda session: (
                (att.id, _attachment_row(att, want="image")) for att in session.scalars(select(Attachment))
            ),
        )
    )
    register(
        Source(
            name="media_images",
            kind="image",
            slot=15,
            model=MediaUpload,
            read=lambda obj: _media_row(obj, want="image"),
            scan=lambda session: (
                (media.id, _media_row(media, want="image")) for media in session.scalars(select(MediaUpload))
            ),
        )
    )
    register(
        Source(
            name="snippets",
            kind="code",
            slot=16,
            model=BoardLibraryItem,
            read=_snippet_row,
            scan=lambda session: (
                (item.id, _snippet_row(item)) for item in session.scalars(select(BoardLibraryItem).where(BoardLibraryItem.kind == "snippet"))
            ),
        )
    )
    register(
        Source(
            name="goals",
            kind="goal",
            slot=17,
            model=Goal,
            read=_goal_row,
            scan=lambda session: ((goal.id, _goal_row(goal)) for goal in session.scalars(select(Goal))),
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


def _document_kind(file_type: str | None) -> str:
    """`diagram` for a Mermaid document, `code` for a file of a language, else `document`.

    The Code group of `filetypes`, not `is_code`, which also counts plain text and data
    files: the Library draws those by their lines, but a text file is not code to find."""
    from tessellate.core import filetypes

    if (file_type or "md") == "mmd":
        return "diagram"
    return "code" if filetypes.get(file_type).group == "Code" else "document"


def _document_row(doc, want: str = "document") -> Row | None:  # noqa: ANN001
    #: A binned document is out of search until it is restored (5 item 10),
    #: and a private one (INBOX 1727) never is in, as a private note is not.
    if doc is None or getattr(doc, "deleted_at", None) is not None or getattr(doc, "is_private", False):
        return None
    if _document_kind(getattr(doc, "file_type", "")) != want:
        return None
    flags = ["archived"] if getattr(doc, "archived_at", None) else []
    return Row(
        title=doc.title or "",
        body=doc.content or "",
        tags=getattr(doc, "file_type", "") or "",
        space=getattr(doc, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(doc, "created_at", None)),
    )


def _is_image(mime: str | None) -> bool:
    return (mime or "").lower().startswith("image/")


def _attachment_row(att, want: str = "file") -> Row | None:  # noqa: ANN001
    """A file attached to a note: its name and whatever it says.

    The caption, the OCR text and the vision reading are one body rather than
    three columns: a person searching for a word in a scanned page does not
    know or care which extractor found it, and B3's promise is that the file's
    *text* is findable.
    """
    if att is None or _is_image(att.mime) != (want == "image"):
        return None
    from tessellate.core import readings
    from tessellate.core.database import Entry

    # SEC-A2: a private note's files are never indexed, as the note is not.
    owner = object_session(att)
    if owner is not None and getattr(owner.get(Entry, att.entry_id), "is_private", False):
        return None
    if _in_private_space(att):
        return None
    return Row(
        title=att.filename or "",
        # Every reading, pages included (F10, `core/readings.text_of`).
        body=readings.text_of(att, "attachment"),
        tags=getattr(att, "mime", "") or "",
        space=getattr(att, "workspace_id", "default") or "default",
        written=_written(getattr(att, "created_at", None)),
    )


_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".avif", ".tif", ".tiff", ".svg", ".heic"})


def _media_is_image(filename: str | None) -> bool:
    """An upload is a picture by its file's extension: `MediaUpload` stores no MIME."""
    return "." in (filename or "") and "." + (filename or "").rsplit(".", 1)[-1].lower() in _IMAGE_SUFFIXES


def _media_row(media, want: str = "file") -> Row | None:  # noqa: ANN001
    #: A picture only a board uses is not searchable until Save to Library (K18).
    if media is None or getattr(media, "board_only", False) or _in_private_space(media):
        return None
    if _media_is_image(getattr(media, "filename", "")) != (want == "image"):
        return None
    from tessellate.core import readings

    return Row(
        title=getattr(media, "original_name", "") or "",
        # Every reading (F10): the vision model's reading of an upload, and
        # its pages, were the two the search could not find words in.
        body=readings.text_of(media, "upload"),
        space=getattr(media, "workspace_id", "default") or "default",
        written=_written(getattr(media, "created_at", None)),
    )


def _snippet_row(item) -> Row | None:  # noqa: ANN001
    """A saved code snippet: its name, its language and its code (the code editor's library)."""
    if item is None or item.kind != "snippet" or getattr(item, "deleted_at", None) is not None:
        return None
    payload = item.payload if isinstance(item.payload, dict) else {}
    tags = [str(tag) for tag in (item.tags or [])]
    return Row(
        title=item.name or "",
        body=str(payload.get("code") or ""),
        tags=" ".join(part for part in (str(payload.get("language") or ""), *tags) if part),
        flags="pinned" if getattr(item, "favourite", False) else "",
        written=_written(getattr(item, "created_at", None)),
    )


def _goal_row(goal) -> Row | None:  # noqa: ANN001
    """A goal or a list: its title and its items' lines. Raw SQL for the items, as
    `_board_words` does: this runs inside a flush."""
    if goal is None:
        return None
    session = object_session(goal)
    lines: list[str] = []
    if session is not None and getattr(goal, "id", None) is not None and not _table_missing(session):
        lines = [
            str(line or "").strip()
            for (line,) in session.connection().exec_driver_sql(
                "SELECT text FROM goal_items WHERE goal_id = ? ORDER BY id", (int(goal.id),)
            ).all()
        ]
    return Row(
        title=goal.title or "",
        body="\n".join(line for line in lines if line),
        tags=getattr(goal, "term", "") or "",
        flags="done" if getattr(goal, "done_at", None) else "open",
        written=_written(getattr(goal, "created_at", None)),
    )


def _bookmark_row(mark) -> Row | None:  # noqa: ANN001
    if mark is None or _in_private_space(mark):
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


def _in_private_space(obj) -> bool:  # noqa: ANN001
    """A chat, an Ask turn, a reminder, a link, a recording or a file of a private space is sealed
    (INBOX 1727) and so never indexed, like a private note. Raw SQL on the
    flush's own connection: this runs inside a flush."""
    from sqlalchemy import text
    from sqlalchemy.orm import object_session

    session = object_session(obj)
    space = getattr(obj, "workspace_id", None)
    if session is None or not space:
        return False
    found = session.connection().execute(text("SELECT 1 FROM spaces WHERE id = :id AND is_private = 1"), {"id": space})
    return found.first() is not None


def _reminder_row(rem) -> Row | None:  # noqa: ANN001
    if rem is None or getattr(rem, "deleted_at", None) is not None or _in_private_space(rem):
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
        body=" ".join(part for part in (spoken.strip(), marked) if part),
        tags=rec.derived or "",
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
            "SELECT 1 FROM search_index WHERE rowid >= ? AND rowid < ? LIMIT 1", (low, high)
        ).first()
        if held is not None or session.scalars(select(source.model.id).limit(1)).first() is None:
            continue
        for ref_id, row in source.scan(session):
            _write(connection, source, ref_id, row)
            changed = changed or row is not None
    return changed


def reconcile_note_files(session: Session) -> bool:
    """Put the files' words into the rows of notes that hold files read before
    this existed (L564). A diff over the notes that hold a file with a reading:
    a second startup writes nothing."""
    if _table_missing(session):
        return False
    from tessellate.core.database import Entry

    connection = session.connection()
    owners = [int(i) for (i,) in connection.exec_driver_sql(
        "SELECT DISTINCT entry_id FROM attachments WHERE coalesce(caption, '') != '' OR coalesce(ocr_text, '') != '' "
        "OR coalesce(vision_ocr_text, '') != '' OR id IN (SELECT source_id FROM page_reads WHERE kind = 'attachment')"
    ).all()]
    source = _SOURCES["notes"]
    changed = False
    for owner in owners:
        entry = session.get(Entry, owner)
        row = source.read(entry) if entry is not None else None
        held = connection.exec_driver_sql("SELECT body FROM search_index WHERE rowid = ?", (_rowid(source, owner),)).first()
        if row is not None and held is not None and held[0] != row.body:
            _write(connection, source, owner, row)
            changed = True
    return changed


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
                "SELECT ref_id FROM search_index WHERE rowid >= ? AND rowid < ?", (low, high)
            ).all()
        }
        for ref_id in held & private:
            _write(connection, source, ref_id, None)
            stale.add(ref_id)
    return bool(stale)


_register_all()
