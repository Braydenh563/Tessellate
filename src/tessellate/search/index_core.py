"""The leaf of the search index: the kinds, the `Row` and `Source` shapes, the registry and the
small helpers every source reads with. `index` registers the sources and `index_kinds` holds the
rows of the later kinds; both import this module and neither imports the other, so the two never
meet in a cycle (the split of LEDGER L624, which a lane merge had closed)."""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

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
    #: The entry's own text when `body` begins with it (a note, board or map):
    #: the side table then keeps only the rest (`index_store`, L-general-1564).
    #: Not part of what the row says, so two rows that say the same are equal.
    entry_text: str | None = field(default=None, compare=False)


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


def _written(value: datetime | date | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    return value.isoformat()


#: The things whose words are a private note's own. A recording is not: only its space seals it, so it stays found.
_FOLLOWS_ITS_NOTE = frozenset({"attachments", "reminders"})
#: Tables whose rows a private space seals (`_in_private_space`, which knows only the space the object in memory is in).
_SEALED_BY_ITS_SPACE = frozenset({"conversations", "ask_turns", "bookmarks", "reminders", "recordings", "goals"})


@functools.lru_cache(maxsize=None)
def sealed_sql(model: type) -> str:
    """Whether the notebook itself holds this row (`?` is its id) sealed, or the note it hangs on, or its space.

    `read` answers from the object in memory, and a job that loaded a note before it was made private still has
    its words: its next save put the title back in the index, in the clear. Asked inside the insert, so it costs
    no statement and nothing can be sealed in between. Empty for a kind that is never sealed on its own."""
    columns = model.__table__.columns
    asks = [f"kept.{name} = 1" for name in ("is_private", "in_private_note") if name in columns]
    if model.__tablename__ in _FOLLOWS_ITS_NOTE:
        asks.append("EXISTS (SELECT 1 FROM entries WHERE entries.id = kept.entry_id AND entries.is_private = 1)")
    if "document_id" in columns and model.__tablename__ in _FOLLOWS_ITS_NOTE:
        asks.append("EXISTS (SELECT 1 FROM documents WHERE documents.id = kept.document_id AND documents.is_private = 1)")
    if model.__tablename__ in _SEALED_BY_ITS_SPACE:
        asks.append("EXISTS (SELECT 1 FROM spaces WHERE spaces.id = kept.workspace_id AND spaces.is_private = 1)")
    if model.__tablename__ == "reminders":  # a step's words, private with its goal
        asks.append("EXISTS (SELECT 1 FROM goal_items JOIN goals ON goals.id = goal_items.goal_id"
                    " WHERE goal_items.reminder_id = kept.id AND goals.is_private = 1)")
    if not asks:
        return ""
    return f"EXISTS (SELECT 1 FROM {model.__tablename__} AS kept WHERE kept.id = ? AND ({' OR '.join(asks)}))"  # noqa: S608  # the app's own names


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
