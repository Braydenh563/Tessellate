"""Notes matched to the people whose other names they say (w-nicknames-1222), with no model: a note as it is saved
(`read_note`), and the ones already written in the background when a name is kept (`match_notes`)."""

from __future__ import annotations

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    LIKE_ESCAPE,
    Entity,
    EntityMention,
    Entry,
    impersonate_workspace,
    like_escape,
)
from tessellate.entry import people_names as said

CHUNK = 200


def mention(session: Session, entity_id: int, entry_ids: list[int]) -> int:
    """Mentions of the entity in these notes, one each; a note gone, binned for good or private since gets none."""
    if not entry_ids:
        return 0
    have = set(session.scalars(select(EntityMention.entry_id).where(EntityMention.entity_id == entity_id, EntityMention.entry_id.in_(entry_ids))))
    live = session.scalars(select(Entry.id).where(Entry.id.in_(entry_ids), Entry.is_private.is_(False)))
    fresh = [i for i in live if i not in have]
    session.add_all(EntityMention(entity_id=entity_id, entry_id=i) for i in fresh)
    return len(fresh)


def read_note(session: Session, entry: Entry) -> None:
    """A note was written or rewritten: who it names, among the people with other names. A mention a model made is
    left; one only these names could have made goes when the note no longer says them."""
    people = [e for e in said.with_other_names(session) if e.kind in (None, "person")]
    if not people or entry.is_private:
        return
    text = entry.content or ""
    have = set(session.scalars(select(EntityMention.entity_id).where(EntityMention.entry_id == entry.id)))
    for entity in people:
        says = said.says(text, said.names_of(entity))
        if says and entity.id not in have:
            session.add(EntityMention(entity_id=entity.id, entry_id=entry.id))
        elif not says and entity.id in have and entry.entities_extracted_at is None:
            session.execute(delete(EntityMention).where(EntityMention.entry_id == entry.id, EntityMention.entity_id == entity.id))


def match_notes(entity_id: int, chunk: int = CHUNK) -> int:
    """Every note that says one of the person's names is a mention of them. In chunks, each its own commit, so a save
    never waits on it; run twice it adds nothing. How many it added."""
    from tessellate.core import deps

    added, cursor = 0, 0
    with deps.get_db().session() as session, impersonate_workspace(session, ""):
        while True:
            entity = session.get(Entity, entity_id, populate_existing=True)
            if entity is None or entity.merged_into is not None or not entity.aliases:
                break  # gone, folded away, or the name taken back while this ran
            names = said.names_of(entity)
            # The first word is enough to leave most notes unread; `says` decides on the text.
            words = [Entry.content.ilike(f"%{like_escape(n.split()[0])}%", escape=LIKE_ESCAPE) for n in names]
            rows = session.execute(
                select(Entry.id, Entry.content)
                .where(Entry.id > cursor, Entry.is_private.is_(False), Entry.is_deleted.is_(False), or_(*words))
                .order_by(Entry.id)
                .limit(max(1, chunk))
            ).all()
            if not rows:
                break
            added += mention(session, entity_id, [i for i, content in rows if said.says(content, names)])
            cursor = rows[-1][0]
            session.commit()
    return added
