"""A name read out of notes goes when nothing uses it any more (L-general-3000).

The entity table is not sealed and nothing lists a name no note says, so one left behind by a note made private, or
deleted for good, was only readable in the file. It stays while a note, an open contact in any space, another name
merged into it or the person's own work on it (a name, a kind, a merge: each is a row in the log) still uses it.
A sealed contact keeps nobody once their last note goes: its own row says the name, and a plain copy beside it is what
sealing is against. One somebody worked on keeps the row and loses the name (`entry/name_sources.py`, 6)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, aliased

from tessellate.core import database
from tessellate.core.database import Contact, Entity, EntityMention
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import contact_people

#: The log's row for a name or a kind set by hand; it says neither.
EDITED = "entity_edited"
_CHUNK = 500


def named_in(session: Session, entry_ids: Iterable[int]) -> set[int]:
    """The names these notes say, to be asked for before their mentions go."""
    return set(session.scalars(select(EntityMention.entity_id).where(EntityMention.entry_id.in_(list(entry_ids)))))


def unmake(session: Session, entity: Entity) -> bool:
    """Take back a name typed by hand while it is still only that (one row in the log, its making): false once a model
    has found it, or it was given a kind, another name, a contact or a merge. Its log row goes with it: the next name
    made may have its number."""
    log = (AuditLog.entity_type == "entity", AuditLog.entity_id == entity.id)
    with database.impersonate_workspace(session, ""):  # a contact in any space
        held = session.scalar(select(Contact.id).where(or_(Contact.entity_id == entity.id, Contact.made_entity_id == entity.id)).limit(1))
    merged = session.scalar(select(Entity.id).where(Entity.merged_into == entity.id).limit(1))
    actions = list(session.scalars(select(AuditLog.action).where(*log)))
    if entity.model or entity.aliases or held or merged or actions != [EDITED]:
        return False
    session.execute(delete(AuditLog).where(*log))
    session.execute(delete(EntityMention).where(EntityMention.entity_id == entity.id))
    session.delete(entity)
    return True


def unlink(session: Session, contact_id: int, person: int) -> None:
    """The contact has no person now, and keeps the number it had so that it can be given one again."""
    held = session.identity_map.get(session.identity_key(Contact, contact_id))
    if held is not None:
        held.entity_id, held.made_entity_id = None, person
        return
    table = Contact.__table__  # sealed columns and a locked space's rows are left as they are
    session.execute(update(table).where(table.c.id == contact_id).values(entity_id=None, made_entity_id=person))


def mentioned(session: Session, person: int) -> bool:
    return session.scalar(select(EntityMention.id).where(EntityMention.entity_id == person).limit(1)) is not None


def _kept(pointing: list[tuple[int, int, bool, bool, bool]], sweep: bool) -> set[int]:
    """The people a contact keeps. A sweep deletes only what is provably the app's: a sealed contact's person, if it made them."""
    return {person for _, person, sealed, binned, made in pointing if (not sealed and not binned) or (sweep and sealed and not made)}


def _unname(session: Session, entity_ids: Iterable[int]) -> None:
    """The sealed people no note names who are still there (somebody worked on them): the row waits for the contact, its name does not."""
    ids = sorted(contact_people.hidden(session) & set(entity_ids))
    named = select(EntityMention.id).where(EntityMention.entity_id == Entity.id).exists()
    for at in range(0, len(ids), _CHUNK):
        theirs = update(Entity).where(Entity.id.in_(ids[at : at + _CHUNK]), Entity.name != "", ~named)
        session.execute(theirs.values(name="").execution_options(synchronize_session="fetch"))


def let_go(session: Session, entity_ids: Iterable[int] | None = None) -> int:
    """Delete those of `entity_ids` (every name, when None) that nothing uses. The caller commits."""
    session.flush()
    folded = aliased(Entity)
    unused = select(Entity).where(
        Entity.merged_into.is_(None),
        ~select(EntityMention.id).where(EntityMention.entity_id == Entity.id).exists(),
        ~select(folded.id).where(folded.merged_into == Entity.id).exists(),
        ~select(AuditLog.id).where(AuditLog.entity_type == "entity", AuditLog.entity_id == Entity.id).exists(),
    )
    with database.impersonate_workspace(session, ""):  # a contact in any space
        pointing = contact_people.pointing(session)
        kept = _kept(pointing, sweep=entity_ids is None)
        if entity_ids is None:
            rows = list(session.scalars(unused))
        else:
            ids = sorted(entity_ids)
            rows = [row for at in range(0, len(ids), _CHUNK) for row in session.scalars(unused.where(Entity.id.in_(ids[at : at + _CHUNK])))]
        gone = [row.id for row in rows if row.id not in kept and not row.aliases]
        lost = set(gone)
        for contact_id, person, *_ in pointing:
            if person in lost:  # its number may be another name's one day; `made_entity_id` says there was one, to relink
                unlink(session, contact_id, person)
        for at in range(0, len(gone), _CHUNK):
            session.execute(delete(Entity).where(Entity.id.in_(gone[at : at + _CHUNK])).execution_options(synchronize_session="fetch"))
        if entity_ids is not None:  # a sweep has not asked the contacts to keep the name first
            _unname(session, entity_ids)
    session.flush()
    return len(gone)
