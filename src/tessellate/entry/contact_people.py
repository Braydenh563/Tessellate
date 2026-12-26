"""Whose contacts are open and whose are sealed, asked once for every reader that says a name on its own.

A contact is sealed by its own mark (`is_private`) or by its space, and a locked space's contacts are in no read a
request makes. A reader that only looked at the mark, or only at the contacts it could see, matched and offered a
name its owner had sealed. So this reads the table itself: every space, locked or not, and the bin."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from tessellate.core import database
from tessellate.core.database import Contact, Entity, Entry

_CONTACT, _ENTITY = Contact.__table__, Entity.__table__


def in_private_space(session: Session, workspace_id: str | None) -> bool:
    return (workspace_id or "default") in database._private_space_ids(session)  # noqa: SLF001 - as `repo/other_names.is_sealed`


def open_notes(session: Session):  # noqa: ANN201
    """A condition on `Entry`: neither the note nor its space is private."""
    private = database._private_space_ids(session)  # noqa: SLF001
    return and_(Entry.is_private.is_(False), Entry.workspace_id.not_in(private)) if private else Entry.is_private.is_(False)


def _shut_spaces(session: Session) -> set[str]:
    return database._private_space_ids(session) - {session.info.get("workspace_id")}  # noqa: SLF001


def shown_contacts(session: Session):  # noqa: ANN201
    """A condition on `Contact`: one whose words may leave its own page. Not a private one, and a private space's
    only inside that space: open, it is in the view of every space too, where nothing says its name."""
    shut = _shut_spaces(session)
    return and_(Contact.is_private.is_(False), Contact.workspace_id.not_in(shut)) if shut else Contact.is_private.is_(False)


def left_out(session: Session) -> Callable[[Contact], bool]:
    """`shown_contacts`, the other way round and for contacts already read."""
    shut = _shut_spaces(session)
    return lambda contact: bool(contact.is_private) or (contact.workspace_id or "default") in shut


def pointing(session: Session) -> list[tuple[int, int, bool, bool, bool]]:
    """`(contact id, entity id, sealed, binned, made)` for every contact that has a person; `made` says the contact made them."""
    session.flush()  # a table read flushes nothing by itself
    private = database._private_space_ids(session)  # noqa: SLF001 - what `repo/other_names.is_sealed` asks
    c = _CONTACT.c
    rows = session.execute(select(c.id, c.entity_id, c.is_private, c.workspace_id, c.deleted_at, c.made_entity_id).where(c.entity_id.is_not(None)))
    return [(i, person, bool(own) or space in private, binned is not None, made == person) for i, person, own, space, binned, made in rows]


def unlinked_names(session: Session) -> list[str]:
    """The name of every open contact that points at nobody."""
    private = database._private_space_ids(session)  # noqa: SLF001
    c = _CONTACT.c
    open_one = and_(c.entity_id.is_(None), c.is_private.is_(False), c.deleted_at.is_(None))
    return [name for name, space in session.execute(select(c.name, c.workspace_id).where(open_one)) if space not in private]


def sides(session: Session) -> tuple[set[int], set[int]]:
    """The people with an open contact, and those whose only contacts are sealed; each the one a merge ends at."""
    into = dict(session.execute(select(_ENTITY.c.id, _ENTITY.c.merged_into).where(_ENTITY.c.merged_into.is_not(None))).all())

    def end(person: int) -> int:
        for _ in range(10):
            if person not in into:
                break
            person = into[person]
        return person

    rows = pointing(session)
    shown = {end(person) for _, person, sealed, binned, _ in rows if not sealed and not binned}
    return shown, {end(person) for _, person, sealed, _, _ in rows if sealed} - shown


def hidden(session: Session) -> set[int]:
    """The people no list, match or brief may name: every contact of theirs is sealed."""
    return sides(session)[1]
