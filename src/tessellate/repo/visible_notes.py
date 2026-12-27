"""Reads of visible notes (not deleted, not private) that a chat turn binds to.

The turn's follow-on scope (`api/chat_service_scope.py`: `_cited_scope`, `_framed_scope`,
`_visible_elsewhere`) reads ids the client sent back and words the user typed,
so every read here keeps the bin and private floors. Reads only: see
`repo/__init__.py` (flush, never commit).
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape, writes
from tessellate.core.read_scope import once


def _visible():  # noqa: ANN202
    return (Entry.is_deleted == False, Entry.is_private == False)  # noqa: E712


def how_many(session: Session, floor: Iterable) -> int:
    """How many notes pass the caller's own floor (the reading tools' leaves out boards and what a token may not see)."""
    return session.scalar(select(func.count(Entry.id)).where(*floor)) or 0


def holding(session: Session, words: str, *, limit: int, besides: Iterable[int] = ()) -> list:
    """(id, content) of visible notes whose text holds `words`, outside `besides`."""
    query = select(Entry.id, Entry.content).where(
        *_visible(), Entry.content.ilike(f"%{like_escape(words)}%", escape=LIKE_ESCAPE)
    )
    besides = list(besides)
    if besides:
        query = query.where(Entry.id.notin_(besides))
    return session.execute(query.limit(limit)).all()


def among_ids(statement: Select, model: type, ids_json: str) -> Select:
    """`statement` with only the rows of `model` in this JSON list: one bound value however many were found, where a
    common word is in more notes than SQLite takes parameters."""
    listed = func.json_each(ids_json).table_valued("value")
    return statement.where(model.id.in_(select(listed.c.value)))


def named_with(session: Session, word: str, *, limit: int) -> list:
    """(id, the start of its text, created_at) of the newest notes that hold `word` near the top: what
    `entry/again.py` reads names from. No draft and no board."""
    start = func.substr(Entry.content, 1, 600)
    return session.execute(
        select(Entry.id, start, Entry.created_at)
        .where(*_visible(), Entry.is_board == False, Entry.is_draft == False, start.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE))  # noqa: E712
        .order_by(Entry.created_at.desc()).limit(limit)
    ).all()


def by_ids(session: Session, ids: Iterable[int]) -> list:
    """(id, content) of the visible notes among `ids`: client input, so read again."""
    return session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(list(ids)), *_visible())).all()


def recent(session: Session, *, limit: int) -> list:
    """(id, content) of the newest visible notes: what an overview with no topic tells."""
    return session.execute(select(Entry.id, Entry.content).where(*_visible()).order_by(Entry.id.desc()).limit(limit)).all()


def all_rows(session: Session, *, boards: bool | None = None) -> list[Entry]:
    """Every visible entry (runs read their notes, L-chat-629); `boards` True keeps boards only (L-chat-636)."""
    query = select(Entry).where(*_visible())
    if boards is not None:
        query = query.where(Entry.is_board == boards)  # noqa: E712
    return list(session.scalars(query).all())


def texts(session: Session) -> list:
    """(id, content, tags, created_at) of every visible note, boards left out: what a question reads the whole notebook
    for. Columns, not entries: a turn reads this several times, and 2,000 entries took 60 ms to build each time.
    Read from the database once a turn (15 ms at 5,000 notes, four to seven times)."""
    asked = select(Entry.id, Entry.content, Entry.tags, Entry.created_at).where(*_visible(), Entry.is_board == False)  # noqa: E712
    return list(once(session, "visible_texts", writes(Entry), lambda: tuple(session.execute(asked))))


def content_of(session: Session, note_id: int) -> str | None:
    """The text of one visible note (not a board either: the note tools' floor), or None."""
    return session.scalar(
        select(Entry.content).where(Entry.id == note_id, *_visible(), Entry.is_board == False)  # noqa: E712
    )


def written(session: Session, ids: Iterable[int]) -> dict[int, tuple[str, object]]:
    """`{id: (content, created_at)}` for the visible notes among `ids`, for a quoted answer's sources."""
    rows = session.execute(select(Entry.id, Entry.content, Entry.created_at).where(Entry.id.in_(list(ids)), *_visible()))
    return {row.id: (row.content or "", row.created_at) for row in rows}


def note_texts(session: Session, ids: Iterable[int]) -> dict[int, str]:
    """`{id: content}` of the visible notes among `ids`, no board among them."""
    query = select(Entry.id, Entry.content).where(Entry.id.in_(list(ids)), *_visible(), Entry.is_board == False)  # noqa: E712
    return {row.id: row.content or "" for row in session.execute(query)}


def facets(session: Session, ids: Iterable[int]) -> dict[int, tuple[str, object]]:
    """`{id: (stored tags JSON, created_at)}` of the visible notes among `ids`: why two notes sit together."""
    rows = session.execute(select(Entry.id, Entry.tags, Entry.created_at).where(Entry.id.in_(list(ids)), *_visible()))
    return {row.id: (row.tags or "[]", row.created_at) for row in rows}


def matching(session: Session, like: str, *, limit: int) -> list[Entry]:
    """Visible notes whose text matches the escaped LIKE pattern `like`, newest first.

    A private note is encrypted at rest, so its content would not match anyway;
    the floor is here so that stays true by decision rather than by side effect."""
    query = select(Entry).where(*_visible(), Entry.content.ilike(like, escape=LIKE_ESCAPE))
    return list(session.scalars(query.order_by(Entry.id.desc()).limit(limit)))


def with_figures(session: Session, *, limit: int) -> list:
    """(id, content, created_at) of the newest notes holding a digit: what the kept numbers are read from
    (`ai/kept_numbers_store.py`). No draft and no board: neither is a thing the person has written down yet."""
    return session.execute(
        select(Entry.id, Entry.content, Entry.created_at)
        .where(*_visible(), Entry.is_board == False, Entry.is_draft == False, Entry.content.op("GLOB")("*[0-9]*"))  # noqa: E712
        .order_by(Entry.created_at.desc()).limit(limit)
    ).all()


def ids_anywhere(session: Session) -> set[int]:
    """The ids of the visible notes in every space, the locked and the hidden ones too: whether a note still is, for a
    memory of it to be dropped. Read on the connection, so no space narrows it; ids only."""
    return set(session.connection().execute(select(Entry.id).where(*_visible())).scalars())
