"""The notes the promises are read from, and the person's marks on them. Reads and flushes; the route commits (see
`repo/__init__.py`)."""

from __future__ import annotations

from datetime import datetime
from itertools import batched
from typing import NamedTuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import clock, read_scope, text_memo
from tessellate.core.database import WRITTEN_MODELS, Contact, Entity, Entry, EntryDate, EntryRevision, PromiseMark, Space, writes
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import contact_people, manager, people_names

#: The names and the marks `seen` was last made from.
_KNOWN = text_memo.Rows(4)

#: Every word a mark can hold (`PromiseMark.state`).
STATES = frozenset({"done", "dropped", "open", "right", "wrong", "partly", "asked", "guess", "not"})


def _readable(space: str | None) -> list:
    """Which notes a promise can be read from."""
    return [
        Entry.is_deleted.is_(False),
        Entry.is_private.is_(False),
        Entry.is_board.is_(False),
        Entry.is_draft.is_(False),
        *([Entry.workspace_id == space] if space else []),
    ]


class NotesState(NamedTuple):
    """`notes_state`'s key, its parts by name."""

    notebook: str
    space: str | None
    workspace: str | None
    sees: tuple
    writes: int
    count: int
    ids: int
    newest: datetime | None
    size: int
    archived: int

    @property
    def reader(self) -> tuple:
        """Whose view of which notebook this is."""
        return self[:4]

    @property
    def tally(self) -> tuple[int, int, int]:
        return self.count, self.ids, self.size


def notes_state(session: Session, space: str | None = None) -> NotesState | None:
    """What `notes` would answer, as a key and in one statement: it changes when a note or what this session may see
    does. None while the session holds writes it has not committed, so a rolled back one is never remembered."""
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
    #: `writes(Entry)`: two edits in one clock tick share every column above.
    return NotesState(str(session.get_bind().url), space, info.get("workspace_id"), sees, writes(Entry), *row)


def seen(session: Session, space: str | None = None) -> tuple | None:
    """What the promises are worked out from, as a key: the notes, the names and the marks."""
    held = notes_state(session, space)
    if held is None:
        return None
    #: Four statements, read again only once a name, a mark or a space is written or the session reads other rows:
    #: the reminder list asks for the ledger on every load.
    wrote = (read_scope.scope(session), *(writes(model) for model in (Contact, Entity, PromiseMark, Space)))
    known = _KNOWN.get(wrote) or _KNOWN.put(
        wrote, (tuple(sorted(people(session))), (*sorted(marks(session).items()), *sorted(same_people(session).items())))
    )
    return (*held, *known)


def _of(column, only: list[int] | None) -> list:  # noqa: ANN001
    return [] if only is None else [column.in_(only)]


def notes(session: Session, space: str | None = None, only: list[int] | None = None) -> list:
    """`(id, content, created_at, archived_at, edited_at)` of every note a promise can be read from, oldest first: not binned,
    private, a board or a draft. An archived note is here because it can still settle a promise. `space` keeps
    to one space's notes, for a reminder's brief in the all view; `only` to these notes, for a reader that holds the rest."""
    rows = session.execute(
        select(Entry.id, Entry.content, Entry.created_at, Entry.archived_at, Entry.edited_at).where(*_readable(space), *_of(Entry.id, only))
    )
    #: Put in order here: every row is read whichever way, and the database would sort the notes' words along with them.
    return sorted(rows, key=lambda row: (row.created_at, row.id))


def saved_pages(session: Session, only: list[int] | None = None) -> set[int]:
    """Pages saved from the web: somebody else's words, which change nothing of yours."""
    return set(session.scalars(select(Entry.id).where(*_readable(None), Entry.source_url.is_not(None), *_of(Entry.id, only))))


def named_days(session: Session, only: list[int] | None = None) -> list:
    """`(note id, the words, the day and time they meant, a range's last day)` for every day those notes name."""
    return list(
        session.execute(
            select(EntryDate.entry_id, EntryDate.phrase, EntryDate.at, EntryDate.until)
            .join(Entry, Entry.id == EntryDate.entry_id)
            .where(*_readable(None), EntryDate.precision.not_in(("week", "year")), *_of(EntryDate.entry_id, only))
            .order_by(EntryDate.id)
        )
    )


def versions(session: Session, ids: list[int]) -> dict[int, list[tuple[str, datetime]]]:
    """What each of these notes said before each edit, and when that edit was, oldest first. A note keeps its newest
    revisions only; the log has what they said before that, so a diary's lines do not change their day as it grows."""
    out: dict[int, list[tuple[str, datetime]]] = {}
    for some in batched(ids, 500):
        found = session.execute(
            select(EntryRevision.entry_id, EntryRevision.content, EntryRevision.created_at)
            .where(EntryRevision.entry_id.in_(some))
            .order_by(EntryRevision.created_at, EntryRevision.id)
        )
        for entry_id, content, at in found:
            out.setdefault(entry_id, []).append((content or "", clock.aware_utc(at)))
    full = [entry_id for entry_id, kept in out.items() if len(kept) >= manager.MAX_REVISIONS]
    logged = session.execute(
        select(AuditLog.entity_id, AuditLog.payload, AuditLog.created_at)
        .where(AuditLog.action == "revised", AuditLog.entity_type == "entry", AuditLog.entity_id.in_(full))
        .order_by(AuditLog.id.desc())
    ) if full else ()
    for entry_id, payload, at in logged:
        before = ((payload or {}).get("before") or {}).get("content")
        if before and clock.aware_utc(at) < out[entry_id][0][1]:
            out[entry_id].insert(0, (before, clock.aware_utc(at)))
    return out


def note(session: Session, entry_id: int) -> Entry | None:
    return session.get(Entry, entry_id)


def readable(session: Session, entry_id: int) -> Entry | None:
    """One note, when a promise or a guess can be read from it and it still asks for something."""
    return session.scalar(select(Entry).where(Entry.id == entry_id, Entry.archived_at.is_(None), *_readable(None)))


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


def done_keys(session: Session, ids: list[int]) -> dict[int, set[str]]:
    """The keys of these notes' sentences that are marked done."""
    out: dict[int, set[str]] = {}
    for some in batched([i for i in ids if i], 500):
        for entry_id, key in session.execute(select(PromiseMark.entry_id, PromiseMark.key).where(PromiseMark.entry_id.in_(some), PromiseMark.state == "done")):
            out.setdefault(entry_id, set()).add(key)
    return out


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
        if 0 < len(key) <= 24 and state in STATES:
            mark(session, entry_id, key, state, clock.aware_utc(when))
