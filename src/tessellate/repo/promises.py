"""The notes the promises are read from, and the person's marks on them. Reads and flushes; the route commits (see
`repo/__init__.py`)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Contact, Entity, Entry, PromiseMark


def notes(session: Session, space: str | None = None) -> list:
    """`(id, content, created_at, archived_at)` of every note a promise can be read from, oldest first: not binned,
    private, a board or a draft. An archived note is here because it can still settle a promise. `space` keeps
    to one space's notes, for a reminder's brief in the all view."""
    return list(
        session.execute(
            select(Entry.id, Entry.content, Entry.created_at, Entry.archived_at)
            .where(
                Entry.is_deleted.is_(False),
                Entry.is_private.is_(False),
                Entry.is_board.is_(False),
                Entry.is_draft.is_(False),
                *([Entry.workspace_id == space] if space else []),
            )
            .order_by(Entry.created_at, Entry.id)
        )
    )


def people(session: Session) -> list[str]:
    """Every person this notebook has a name for: its contacts (a private one is sealed, and left out) and the people
    its notes name, with their other names."""
    names = list(session.scalars(select(Contact.name).where(Contact.is_private.is_(False))))
    for name, aliases in session.execute(
        select(Entity.name, Entity.aliases).where(Entity.kind == "person", Entity.merged_into.is_(None))
    ):
        names.append(name)
        names.extend(a for a in aliases or [] if isinstance(a, str))
    return [name for name in names if name and name.strip()]


def marks(session: Session) -> dict[tuple[int, str], tuple[str, datetime]]:
    """`{(note id, sentence key): (state, when)}`."""
    rows = session.execute(select(PromiseMark.entry_id, PromiseMark.key, PromiseMark.state, PromiseMark.at))
    return {(entry_id, key): (state, at) for entry_id, key, state, at in rows}


def mark(session: Session, entry_id: int, key: str, state: str, now: datetime) -> None:
    row = session.scalar(select(PromiseMark).where(PromiseMark.entry_id == entry_id, PromiseMark.key == key))
    if row is None:
        row = PromiseMark(entry_id=entry_id, key=key, state=state, at=now)
        session.add(row)
    row.state, row.at = state, now
    session.flush()


def unmark(session: Session, entry_id: int, key: str) -> None:
    row = session.scalar(select(PromiseMark).where(PromiseMark.entry_id == entry_id, PromiseMark.key == key))
    if row is not None:
        session.delete(row)
        session.flush()
