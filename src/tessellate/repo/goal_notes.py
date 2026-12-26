"""Notes a goal or one of its steps points to (L-chat-279): link, unlink and list. The list names only notes
that are neither private nor in the bin, so a goal card or an answer never shows a private title."""

from __future__ import annotations

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, Goal, GoalNote
from tessellate.core.database_base import stamp


def _same(goal_id: int, entry_id: int, item_id: int | None):  # noqa: ANN202
    return (GoalNote.goal_id == goal_id, GoalNote.entry_id == entry_id, GoalNote.item_id.is_(None) if item_id is None else GoalNote.item_id == item_id)


def link(session: Session, goal_id: int, entry_id: int, item_id: int | None = None) -> GoalNote | None:
    """The new link, or None when the note is already on that goal or step."""
    if session.scalar(select(GoalNote.id).where(*_same(goal_id, entry_id, item_id))) is not None:
        return None
    row = GoalNote(goal_id=goal_id, entry_id=entry_id, item_id=item_id)
    session.add(row)
    session.flush()
    return row


def unlink(session: Session, goal_id: int, entry_id: int, item_id: int | None = None) -> bool:
    """Whether a link was there to take off."""
    gone = session.execute(sa_delete(GoalNote).where(*_same(goal_id, entry_id, item_id))).rowcount
    if gone and (goal := session.get(Goal, goal_id)) is not None:
        goal.updated_at = stamp()  # a statement passes `core/changed.py` by
    session.flush()
    return bool(gone)


def links_of(session: Session, goal_id: int) -> list[dict]:
    """Every link as `{item_id, entry_id}`, ids only, private and binned notes too: what a deleted goal's Undo puts back."""
    rows = session.execute(select(GoalNote.item_id, GoalNote.entry_id).where(GoalNote.goal_id == goal_id).order_by(GoalNote.id))
    return [{"item_id": item_id, "entry_id": entry_id} for item_id, entry_id in rows]


def relink(session: Session, goal_id: int, links: list[dict], item_ids: dict) -> None:
    """`links_of`'s answer onto a restored goal; `item_ids` maps a step's old id to its new one. A purged note or unknown step is skipped."""
    for row in links:
        old = row.get("item_id")
        if (old is None or old in item_ids) and session.get(Entry, row.get("entry_id") or 0) is not None:
            link(session, goal_id, row["entry_id"], item_ids.get(old))


def drop_goal(session: Session, goal_id: int) -> None:
    session.execute(sa_delete(GoalNote).where(GoalNote.goal_id == goal_id))


def drop_item(session: Session, goal_id: int, item_id: int) -> None:
    session.execute(sa_delete(GoalNote).where(GoalNote.goal_id == goal_id, GoalNote.item_id == item_id))


def notes_of(session: Session, goal_id: int) -> list[dict]:
    """`{id, title, item_id}` for each linked note that is not private or binned, oldest link first."""
    return by_goal(session, [goal_id]).get(goal_id, [])


def by_goal(session: Session, goal_ids: list[int]) -> dict[int, list[dict]]:
    from tessellate.ai.study import (
        title_of as note_title,  # the one name reader, outside the composer boundary
    )

    found: dict[int, list[dict]] = {}
    if not goal_ids:
        return found
    rows = session.execute(
        select(GoalNote.goal_id, GoalNote.item_id, Entry.id, Entry.content).join(Entry, Entry.id == GoalNote.entry_id)
        .where(GoalNote.goal_id.in_(goal_ids), Entry.is_private.is_(False), Entry.deleted_at.is_(None)).order_by(GoalNote.id)
    ).all()
    for goal_id, item_id, entry_id, content in rows:
        found.setdefault(goal_id, []).append({"id": entry_id, "title": note_title(content or "", size=80), "item_id": item_id})
    return found


def count(session: Session) -> int:
    return session.scalar(select(func.count(GoalNote.id))) or 0
