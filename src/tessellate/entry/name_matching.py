"""Notes matched to the people kept by hand (a contact, or somebody with other names, w-nicknames-1222), with no model:
a note as it is saved (`read_note`), and the ones already written in the background when a name is kept (`match_all`)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Contact, Entity, EntityMention, Entry, impersonate_workspace, like_escape
from tessellate.entry import people_names as said

CHUNK = 200


def _in_contacts(session: Session) -> set[int]:
    """The people with a contact in any space, less a private or binned one's: a private name is matched to nothing."""
    with impersonate_workspace(session, ""):
        return set(session.scalars(select(Contact.entity_id).where(
            Contact.entity_id.is_not(None), Contact.is_private.is_(False), Contact.deleted_at.is_(None))))


def kept_by_hand(session: Session) -> list[Entity]:
    """The people somebody has told the notebook about: a contact's, and those with other names."""
    named = {e.id: e for e in said.with_other_names(session)}
    rest = _in_contacts(session) - named.keys()
    named |= {e.id: e for e in session.scalars(select(Entity).where(Entity.id.in_(rest), Entity.merged_into.is_(None)))} if rest else {}
    return [named[i] for i in sorted(named) if named[i].kind in (None, "person")]


def _may_say(low: str, names: list[str]) -> bool:
    """A name's first word is in the text: enough to leave most people unread, and `says` decides."""
    return any(name.split()[0].casefold() in low for name in names)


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
    """A note was written or rewritten: who it names, among the people kept by hand. A mention a model made is
    left; one only these names could have made goes when the note no longer says them."""
    people = [] if entry.is_private else kept_by_hand(session)
    if not people:
        return
    text = entry.content or ""
    low = text.casefold()
    have = set(session.scalars(select(EntityMention.entity_id).where(EntityMention.entry_id == entry.id)))
    for entity in people:
        names = said.names_of(entity)
        says = _may_say(low, names) and said.says(text, names)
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
            if entity is None or entity.merged_into is not None or not (entity.aliases or entity.id in _in_contacts(session)):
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


def match_all(entity_ids: Iterable[int]) -> int:
    """One job for everybody one save kept: an address book of 500 is one line in the job list, not 500."""
    return sum(match_notes(entity_id) for entity_id in entity_ids)


def unmatched_contacts(session: Session) -> list[int]:
    """The contacts' people no note is a mention of: made before contacts were matched, or named in none."""
    named = select(EntityMention.entity_id)
    rows = session.scalars(select(Entity.id).where(Entity.id.in_(_in_contacts(session)), Entity.merged_into.is_(None), Entity.id.not_in(named)))
    return sorted(rows)


def let_go_of_matches(session: Session, entity: Entity, contact: Contact) -> None:
    """Take back the mentions only this matching can have made of the person `contact` made: in a note no model has
    read, or none since the contact. What a model found later is the notes' own, and stays."""
    unread = select(Entry.id).where(or_(Entry.entities_extracted_at.is_(None), Entry.entities_extracted_at < contact.created_at))
    with impersonate_workspace(session, ""):
        session.execute(
            delete(EntityMention).where(EntityMention.entity_id == entity.id, EntityMention.entry_id.in_(unread)),
            execution_options={"synchronize_session": False},
        )
