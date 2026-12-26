"""The notes the promises are read from, and the person's marks on them. Reads and flushes; the route commits (see
`repo/__init__.py`)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import WRITTEN_MODELS, Contact, Entity, Entry, PromiseMark, writes
from tessellate.entry import contact_people, people_names


def _readable(space: str | None) -> list:
    """Which notes a promise can be read from."""
    return [
        Entry.is_deleted.is_(False),
        Entry.is_private.is_(False),
        Entry.is_board.is_(False),
        Entry.is_draft.is_(False),
        *([Entry.workspace_id == space] if space else []),
    ]


def seen(session: Session, space: str | None = None) -> tuple | None:
    """What the ledger is worked out from, as a key: it changes when a note, a mark, a name or what this session may
    see does. None while the session holds writes it has not committed, so a rolled back one is never remembered."""
    row = session.execute(
        select(
            func.count(Entry.id),
            func.coalesce(func.sum(Entry.id), 0),
            func.max(Entry.updated_at),
            func.coalesce(func.sum(func.length(Entry.content)), 0),
            func.count(Entry.archived_at),
        ).where(*_readable(space))
    ).one()
    if session.info.get(WRITTEN_MODELS):
        return None
    info = session.info
    sees = tuple(frozenset(info.get(name) or ()) for name in ("sealed_workspaces", "hidden_workspaces"))
    names, marked = tuple(sorted(people(session))), (*sorted(marks(session).items()), *sorted(same_people(session).items()))
    #: `writes(Entry)`: two edits in one clock tick share every column above.
    return (str(session.get_bind().url), space, info.get("workspace_id"), sees, writes(Entry), *row, names, marked)


def notes(session: Session, space: str | None = None) -> list:
    """`(id, content, created_at, archived_at)` of every note a promise can be read from, oldest first: not binned,
    private, a board or a draft. An archived note is here because it can still settle a promise. `space` keeps
    to one space's notes, for a reminder's brief in the all view."""
    return list(
        session.execute(
            select(Entry.id, Entry.content, Entry.created_at, Entry.archived_at)
            .where(*_readable(space))
            .order_by(Entry.created_at, Entry.id)
        )
    )


def note(session: Session, entry_id: int) -> Entry | None:
    return session.get(Entry, entry_id)


def people(session: Session) -> list[str]:
    """Every person this notebook has a name for: its contacts (a private one, or a private space's outside it, is left out) and the people
    its notes name, with their other names."""
    names = list(session.scalars(select(Contact.name).where(contact_people.shown_contacts(session))))
    for name, aliases in session.execute(
        select(Entity.name, Entity.aliases).where(Entity.kind == "person", Entity.merged_into.is_(None))
    ):
        names.append(name)
        names.extend(a for a in aliases or [] if isinstance(a, str))
    return [name for name in names if name and name.strip()]


def same_people(session: Session) -> dict[str, str]:
    """`{other name: the person's own name}`, so what is owed to Gen and to Genevieve is one list. A name two
    people go by is neither's."""
    book = people_names.book(session)
    return {other: person.name for person in book.people for other in person.others if book.who(other) is person}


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


def carried(session: Session) -> dict[int, list[dict]]:
    """Every mark as an export holds it, by its note."""
    out: dict[int, list[dict]] = {}
    for (entry_id, key), (state, at) in sorted(marks(session).items()):
        out.setdefault(entry_id, []).append({"key": key, "state": state, "at": at.isoformat()})
    return out


def take_in(session: Session, entry_id: int, carried_marks: object) -> None:
    """The marks an imported note came with. A file is anybody's to edit, so what is not a mark is left out."""
    for one in carried_marks if isinstance(carried_marks, list) else []:
        key, state, at = (str(one.get(name) or "") for name in ("key", "state", "at")) if isinstance(one, dict) else ("", "", "")
        try:
            when = datetime.fromisoformat(at)
        except ValueError:
            continue
        if 0 < len(key) <= 24 and state in ("done", "dropped", "open", "right", "wrong", "partly"):
            mark(session, entry_id, key, state, clock.aware_utc(when))
