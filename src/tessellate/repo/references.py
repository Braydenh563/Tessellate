"""The scans behind a note's references: the boards it sits on and the notes that name it (L-world-class-820).

`api/routes_entries_refs.py` turns these rows into reference cards. See
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

import json
from collections.abc import Iterable

from sqlalchemy import String, case, cast, func, or_, select, text
from sqlalchemy.orm import Session

from tessellate.core.database import (
    LIKE_ESCAPE, Bookmark, Entry, EntryLink, Goal, GoalItem, Reminder, WhiteboardNode, WhiteboardObject, WhiteboardSketch, like_escape,
)

#: More ids than this are looked for in the rows read, not sent with the question.
NAMED_IN_A_QUERY = 500


def like_part(name: str) -> str:
    """`name` inside a LIKE pattern; "%" when it has letters SQLite cannot case-fold (ASCII only)."""
    return like_escape(name) if name.isascii() else "%"


def boards_holding_cards(session: Session, wanted: set[int]) -> list[tuple[int, int | None, Entry]]:
    """(note id, board id, board) for every card of these notes on a live board, in card order."""
    return [
        tuple(row)
        for row in session.execute(
            select(WhiteboardNode.entry_id, WhiteboardNode.board_id, Entry)
            .join(Entry, Entry.id == WhiteboardNode.board_id)
            .where(WhiteboardNode.entry_id.in_(wanted), Entry.is_deleted.is_(False))
            .order_by(WhiteboardNode.id)
        ).all()
    ]


def boards_holding_note_objects(session: Session, wanted: set[int], like: str) -> list[tuple[int | None, Entry, str | None]]:
    """(board id, board, the object's JSON) for every map `note` object that refers to one of these notes, and every object
    matching the LIKE pattern. Only a `note` object keeps its `ref_id`: another kind's is an id in another table."""
    of_a_note = WhiteboardObject.kind == "note"
    return [
        tuple(row)
        for row in session.execute(
            select(WhiteboardObject.board_id, Entry, case((of_a_note, WhiteboardObject.data), else_=func.json_remove(WhiteboardObject.data, "$.ref_id")))
            .join(Entry, Entry.id == WhiteboardObject.board_id)
            .where(
                func.json_valid(WhiteboardObject.data) == 1,
                #: A private map's object is sealed, not JSON: `json_extract` over it
                #: raised for every note (audit 1222 b2). CASE fixes the order.
                or_(
                    of_a_note & case((func.json_valid(WhiteboardObject.data) == 1, func.json_extract(WhiteboardObject.data, "$.ref_id"))).in_(wanted),
                    cast(WhiteboardObject.data, String).like(like, escape=LIKE_ESCAPE),
                ),
                Entry.is_deleted.is_(False),
                Entry.is_private.is_(False),
            )
            .order_by(WhiteboardObject.id)
        ).all()
    ]


def scan_notes(session: Session, flags: list, phrases: list[str] | None) -> list:
    """Rows of (id, content, one match flag per `flags`) for live, non-private notes where any flag holds, newest first.

    `phrases`, when given, narrows the scan to notes the full-text index
    finds for any of them (one phrase per flag); None reads every note.
    A private note is encrypted at rest, so its content could not match the
    LIKE anyway; the filter keeps that true by decision rather than by side effect.
    """
    where = [Entry.is_deleted.is_(False), Entry.is_private.is_(False), or_(*flags)]
    if phrases is not None:
        where.append(
            Entry.id.in_(
                text(
                    " UNION ".join(
                        f"SELECT rowid FROM entries_fts WHERE entries_fts MATCH :p{i}" for i in range(len(phrases))
                    )
                ).bindparams(**{f"p{i}": phrase for i, phrase in enumerate(phrases)})
            )
        )
    return list(
        session.execute(
            select(Entry.id, Entry.content, *[f.label(f"m{i}") for i, f in enumerate(flags)])
            .where(*where)
            .order_by(Entry.id.desc())
        )
    )


def notes_linking_to(session: Session, wanted: set[int], like: str) -> list[tuple[int | None, int, str]]:
    """(linked-to id, linking note's id, its text) for every link into these notes from a live, non-private note, newest
    linking note first; with no linked-to id, a note whose text matches the LIKE pattern."""
    return [
        tuple(row)
        for row in session.execute(
            select(EntryLink.target_entry_id, Entry.id, Entry.content)
            .select_from(Entry)
            .outerjoin(EntryLink, (EntryLink.source_entry_id == Entry.id) & EntryLink.target_entry_id.in_(wanted))
            .where(or_(EntryLink.id.is_not(None), Entry.content.like(like, escape=LIKE_ESCAPE)))
            .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.is_board.is_(False))
            .order_by(Entry.id.desc())
        )
    ]


def entries_holding(session: Session, like: str) -> list[Entry]:
    """Live, non-private notes and boards whose text matches the LIKE pattern."""
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.content.ilike(like, escape=LIKE_ESCAPE))
            .order_by(Entry.id)
        )
    )


def texts_holding(session: Session, like: str) -> list:
    """(id, content, is_board) of what `entries_holding` gives, for a reader of the words alone."""
    asked = select(Entry.id, Entry.content, Entry.is_board).where(
        Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.content.ilike(like, escape=LIKE_ESCAPE)
    )
    return list(session.execute(asked.order_by(Entry.id)))


def notes_saying(session: Session, likes: Iterable[str], within: set[int] | None = None) -> list[tuple[int, str]]:
    """(id, text) of the live, finished, non-private notes matching any of the LIKE patterns; only of `within` when given."""
    said = [Entry.content.ilike(like, escape=LIKE_ESCAPE) for like in likes]
    if not said:
        return []
    query = select(Entry.id, Entry.content).where(
        Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.is_draft.is_(False), Entry.is_board.is_(False), or_(*said)
    )
    if within is not None and len(within) <= NAMED_IN_A_QUERY:
        query = query.where(Entry.id.in_(within))
    return [(i, text or "") for i, text in session.execute(query) if within is None or i in within]


def sealed_entries(session: Session) -> list[Entry]:
    """Live private notes and boards."""
    return list(session.scalars(select(Entry).where(Entry.is_deleted.is_(False), Entry.is_private.is_(True))))


def notes_marked(session: Session, like: str) -> list[Entry]:
    """Every note that may hold the LIKE pattern, the binned ones too: the plain ones that do, and each private one,
    whose text only its reader can search."""
    query = select(Entry).where(Entry.is_board.is_(False), or_(Entry.is_private.is_(True), Entry.content.ilike(like, escape=LIKE_ESCAPE)))
    return list(session.scalars(query.order_by(Entry.id)))


def privately_linked(session: Session, entry_id: int) -> bool:
    """Whether a live private note holds a `[[link]]` connection to this one."""
    query = (
        select(EntryLink.id)
        .join(Entry, Entry.id == EntryLink.source_entry_id)
        .where(EntryLink.target_entry_id == entry_id, EntryLink.origin == "wiki")
        .where(Entry.is_private.is_(True), Entry.is_deleted.is_(False))
    )
    return session.scalar(query.limit(1)) is not None


def board_objects(session: Session, private: bool = False) -> list[str]:
    """Every freeform board object's JSON, on any board that is not binned and is as private as `private` says."""
    query = (
        select(WhiteboardObject.data)
        .outerjoin(Entry, Entry.id == WhiteboardObject.board_id)
        .where(or_(Entry.id.is_(None), Entry.is_deleted.is_(False) & Entry.is_private.is_(private)))
    )
    return list(session.scalars(query))


def boards_writing(session: Session, words_like: list[str]) -> list[tuple[Entry, object]]:
    """(board, its words as JSON) for each object, sketch and card comment holding any of these words, on live, open boards."""
    likes = [f"%{like_part(json.dumps(words)[1:-1])}%" for words in words_like]
    rows = []
    for board_id, words in (
        (WhiteboardObject.board_id, WhiteboardObject.data),
        (WhiteboardSketch.board_id, WhiteboardSketch.data),
        (WhiteboardNode.board_id, WhiteboardNode.comments),
    ):
        query = (
            select(Entry, words)
            .join(Entry, Entry.id == board_id)
            .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), or_(*(cast(words, String).ilike(like, escape=LIKE_ESCAPE) for like in likes)))
            .order_by(Entry.id.desc())
        )
        rows += [(board, json.loads(held) if isinstance(held, str) else held) for board, held in session.execute(query)]
    return rows


def reminders_holding(session: Session, like: str) -> list[Reminder]:
    """Reminders not in the bin, on no private or binned note, whose words match the LIKE pattern."""
    query = (
        select(Reminder)
        .outerjoin(Entry, Entry.id == Reminder.entry_id)
        .where(
            Reminder.deleted_at.is_(None),
            or_(Reminder.entry_id.is_(None), Entry.is_deleted.is_(False) & Entry.is_private.is_(False)),
            or_(cast(Reminder.text, String).ilike(like, escape=LIKE_ESCAPE), cast(Reminder.description, String).ilike(like, escape=LIKE_ESCAPE)),
        )
    )
    return list(session.scalars(query))


def goals_writing(session: Session, like: str) -> list[Goal]:
    """Goals and lists not in the bin whose title or a step matches the LIKE pattern."""
    #: Opened first: in a private space the column holds ciphertext, which no pattern matches.
    title, text = func.opened(Goal.title, type_=String), func.opened(GoalItem.text, type_=String)
    step = select(GoalItem.goal_id).where(text.ilike(like, escape=LIKE_ESCAPE))
    return list(session.scalars(select(Goal).where(Goal.deleted_at.is_(None), or_(title.ilike(like, escape=LIKE_ESCAPE), Goal.id.in_(step)))))


def step_texts(session: Session, goal_id: int) -> list[str]:
    return list(session.scalars(select(GoalItem.text).where(GoalItem.goal_id == goal_id)))


def bookmarks_writing(session: Session, like: str) -> list[Bookmark]:
    """Saved links not in the bin whose title or note matches the LIKE pattern."""
    held = or_(cast(Bookmark.title, String).ilike(like, escape=LIKE_ESCAPE), cast(Bookmark.note, String).ilike(like, escape=LIKE_ESCAPE))
    return list(session.scalars(select(Bookmark).where(Bookmark.deleted_at.is_(None), held)))


def has_private(session: Session) -> bool:
    """Whether any note is private, live or binned."""
    return session.scalar(select(Entry.id).where(Entry.is_private.is_(True)).limit(1)) is not None


def objects_holding(session: Session, like: str) -> list[tuple[Entry, str]]:
    """(board, an object's JSON) for each object matching the LIKE pattern on live, open boards and maps, newest board first."""
    query = (
        select(Entry, WhiteboardObject.data)
        .join(Entry, Entry.id == WhiteboardObject.board_id)
        .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), cast(WhiteboardObject.data, String).like(like, escape=LIKE_ESCAPE))
        .order_by(Entry.id.desc())
    )
    return [tuple(row) for row in session.execute(query)]


def goals_with_step(session: Session, reminder_id: int) -> list[Goal]:
    """The goals, not in the bin, one of whose steps is this reminder."""
    query = select(Goal).join(GoalItem, GoalItem.goal_id == Goal.id).where(GoalItem.reminder_id == reminder_id, Goal.deleted_at.is_(None))
    return list(session.scalars(query.distinct().order_by(Goal.id.desc())))
