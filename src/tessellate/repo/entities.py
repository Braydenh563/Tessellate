"""Entities: the reads behind an entity's page and list (`api/routes_entities.py`,
WORLD_CLASS B4). See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entity, EntityMention, Entry, EntryDate
from tessellate.entry import contact_people, name_sources
from tessellate.entry.contact_people import open_notes
from tessellate.repo.references import NAMED_IN_A_QUERY
from tessellate.repo.timeline import LOOSE

#: A note naming more people than this says nothing about any one pair (the graph's co-mention lines, a contact's links).
COMENTION_NOTE_CAP = 12


def visible_note_ids(session: Session) -> set[int]:
    return set(session.scalars(select(Entry.id).where(Entry.is_deleted.is_(False), Entry.is_private.is_(False))))


def find(session: Session, entity_id: int) -> Entity | None:
    return session.get(Entity, entity_id)


def make(session: Session, name: str, kind: str | None) -> Entity:
    """A new name, with its id."""
    entity = Entity(name=name, kind=kind)
    session.add(entity)
    session.flush()
    return entity


def named_with_counts(session: Session) -> list[tuple[Entity, int]]:
    """Every unmerged entity some visible note names, with how many notes
    name it, counted in SQL (audit 1028 K31)."""
    notes = func.count(func.distinct(EntityMention.entry_id))
    named = (
        select(Entity, notes)
        .join(EntityMention, EntityMention.entity_id == Entity.id)
        .join(Entry, Entry.id == EntityMention.entry_id)
        .where(Entity.merged_into.is_(None), Entry.is_deleted.is_(False), Entry.is_private.is_(False))
        .group_by(Entity.id)
    )
    return [(entity, count) for entity, count in session.execute(named)]


def note_ids_naming(session: Session, entity_id: int) -> list[int]:
    return list(session.scalars(select(EntityMention.entry_id).where(EntityMention.entity_id == entity_id)))


def entity_ids_in_note(session: Session, entry_id: int) -> set[int]:
    return set(session.scalars(select(EntityMention.entity_id).where(EntityMention.entry_id == entry_id)))


def add_mention(session: Session, entity_id: int, entry_id: int) -> None:
    """One an "@" in the note makes."""
    session.add(EntityMention(entity_id=entity_id, entry_id=entry_id, found_by=name_sources.AT))


def drop_mention(session: Session, entity_id: int, entry_id: int) -> None:
    session.execute(delete(EntityMention).where(EntityMention.entity_id == entity_id, EntityMention.entry_id == entry_id))


def newest_of(session: Session, ids: set[int]) -> list[int]:
    """`ids` that are live and not private, newest first."""
    query = select(Entry.id).where(Entry.id.in_(ids), Entry.is_deleted.is_(False), Entry.is_private.is_(False))
    return list(session.scalars(query.order_by(Entry.created_at.desc(), Entry.id.desc())))


def mention_pairs(session: Session, note_ids: list[int]) -> list[tuple[int, int]]:
    """(entity id, note id) of every mention in these notes."""
    return [
        (a, b)
        for a, b in session.execute(
            select(EntityMention.entity_id, EntityMention.entry_id).where(EntityMention.entry_id.in_(note_ids))
        )
    ]


def mentions_within(session: Session, within: set[int]) -> list[tuple[int, int]]:
    """`mention_pairs` for any number of notes: a list of thousands of ids costs more to send than every row does to read."""
    if len(within) <= NAMED_IN_A_QUERY:
        return mention_pairs(session, list(within))
    return [pair for pair in all_mentions(session) if pair[1] in within]


def held_by(session: Session, ids: list[int]) -> dict[int, int]:
    """`{entity: how many notes name it}`."""
    query = select(EntityMention.entity_id, func.count(func.distinct(EntityMention.entry_id))).where(EntityMention.entity_id.in_(ids))
    return {a: b for a, b in session.execute(query.group_by(EntityMention.entity_id))} if ids else {}


def by_ids(session: Session, ids: list[int]) -> dict[int, Entity]:
    return {e.id: e for e in session.scalars(select(Entity).where(Entity.id.in_(ids)))} if ids else {}


def notes_by_ids(session: Session, ids: list[int]) -> dict[int, Entry]:
    return {e.id: e for e in session.scalars(select(Entry).where(Entry.id.in_(ids)))} if ids else {}


def dates_in(session: Session, note_ids: list[int], limit: int, today: date) -> tuple[list[EntryDate], int]:
    """The dates these notes name, and how many there are: what is coming, the soonest first, then what has been, the
    latest first, and "last week" and its like after the days ("before Monday" from years ago stood first)."""
    if not note_ids:
        return [], 0
    named = select(EntryDate).where(EntryDate.entry_id.in_(note_ids))
    start = datetime.combine(today, time.min)
    coming = func.coalesce(EntryDate.until, EntryDate.at) >= start
    soonest = case((coming, EntryDate.at))
    order = (EntryDate.precision.in_(LOOSE), coming.desc(), soonest, EntryDate.at.desc(), EntryDate.id)
    total = session.scalar(select(func.count()).select_from(named.subquery())) or 0
    return list(session.scalars(named.order_by(*order).limit(limit))), total


def all_mentions(session: Session) -> list[tuple[int, int]]:
    """(entity id, note id) of every mention."""
    return [(a, b) for a, b in session.execute(select(EntityMention.entity_id, EntityMention.entry_id))]


def unmerged(session: Session) -> list[Entity]:
    return list(session.scalars(select(Entity).where(Entity.merged_into.is_(None))))


def sayable(session: Session) -> list[Entity]:
    """`unmerged`, less the people whose contact is private: a brief names nobody it would not list. While anything
    private is shut, only people with an open contact, so that a name left out says nothing (L-general-9500)."""
    from tessellate.repo import other_names

    shown, hidden = contact_people.sides(session)
    if other_names.shut(session):
        return [entity for entity in unmerged(session) if entity.id in shown]
    return [entity for entity in unmerged(session) if entity.id not in hidden]


def name_of(session: Session, entity_id: int) -> str:
    return session.scalar(select(Entity.name).where(Entity.id == entity_id)) or ""


def mention_names(session: Session) -> list[tuple[str, int]]:
    """(entity name, note id) of every mention."""
    return [
        (name, entry_id)
        for name, entry_id in session.execute(
            select(Entity.name, EntityMention.entry_id).join(Entity, Entity.id == EntityMention.entity_id)
        )
    ]


def notes_naming_each(session: Session, entity_ids: set[int]) -> dict[tuple[int, str], set[int]]:
    """`{(entity id, space): the ids of the open notes there that name it}`, for a list that counts them. An
    archived note is in no count (L-general-526)."""
    out: dict[tuple[int, str], set[int]] = {}
    if entity_ids:
        rows = session.execute(
            select(EntityMention.entity_id, Entry.id, Entry.workspace_id)
            .join(Entry, Entry.id == EntityMention.entry_id)
            .where(EntityMention.entity_id.in_(entity_ids), Entry.is_deleted.is_(False), Entry.archived_at.is_(None), open_notes(session))
        )
        for entity_id, note_id, space in rows:
            out.setdefault((entity_id, space), set()).add(note_id)
    return out


def newest_notes_naming(
    session: Session, entity_ids: list[int], workspace_id: str, skip: int | None, limit: int
) -> list[tuple[Entry, list[int]]]:
    """The newest visible notes in `workspace_id` that name any of
    `entity_ids`, newest edit first, each with which of them it names, for a
    reminder's brief (L-general-11). Entities are notebook-wide, so the space
    is the reminder's own, never the view's: the all view would otherwise
    bring another space's notes. `skip` is the note the reminder is about."""
    if not entity_ids:
        return []
    named = select(EntityMention.entry_id).where(EntityMention.entity_id.in_(entity_ids))
    query = select(Entry).where(
        Entry.id.in_(named),
        Entry.workspace_id == workspace_id,
        Entry.is_deleted.is_(False),
        Entry.archived_at.is_(None),
        open_notes(session),
    )
    if skip is not None:
        query = query.where(Entry.id != skip)
    notes = list(session.scalars(query.order_by(Entry.updated_at.desc(), Entry.id.desc()).limit(limit)))
    pairs = session.execute(
        select(EntityMention.entry_id, EntityMention.entity_id).where(
            EntityMention.entry_id.in_([n.id for n in notes]), EntityMention.entity_id.in_(entity_ids)
        )
    )
    names: dict[int, list[int]] = {}
    for entry_id, entity_id in pairs:
        names.setdefault(entry_id, []).append(entity_id)
    return [(note, names.get(note.id, [])) for note in notes]
