"""Two contacts for one person made one (L-general-4747), and parted again exactly.

The contact joined into keeps its name and its place; the other's words, details, fields, log and other names come
over and the other goes. What it takes to part them is given back to the caller (`joined`) and kept nowhere here: the
activity log is not sealed, and a contact can be made private later. A private contact is never joined, since a join
writes one's name as the other's other name, in the open."""

from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.ai.entities import MergeUndoError, merge_with_undo, undo_merge
from tessellate.core.database import Contact, ContactInteraction, Entity
from tessellate.entry import people_names as said
from tessellate.entry.name_matching import let_go_of_matches
from tessellate.repo import Conflict, Invalid, contact_relations, contacts, goal_links, other_names

CHANGED = "They have changed since they were joined, so this can't be undone."


class Words(BaseModel):
    """What a join writes on the contact it keeps, as stored."""

    description: str = Field(default="", max_length=20_000)
    details: str = Field(default="[]", max_length=200_000)
    fields: str = Field(default="[]", max_length=200_000)
    birthday: str = Field(default="", max_length=20)
    entity_id: int | None = None
    made_entity_id: int | None = None


class Joined(BaseModel):
    """A join, as its Undo hands it back."""

    id: int
    name: str = Field(max_length=200)
    created_at: datetime
    other: Words
    before: Words
    after: Words
    lines: list[int] = Field(default_factory=list, max_length=100_000)
    merge_undo_id: int | None = None
    #: Its links to other contacts as they were, `[id, contact_id, other_id, kind]` (L-general-6352).
    relations: list[tuple[int, int, int, str]] = Field(default_factory=list, max_length=10_000)
    made: list[int] = Field(default_factory=list, max_length=2)
    #: The goals and steps that linked to it (`goal_links.move`).
    goals: list[tuple[int, int | None, bool]] = Field(default_factory=list, max_length=10_000)


def named(session: Session, name: str, but: int | None = None) -> list[dict]:
    """The contacts that already go by this name, their other names counted; one that is locked is never said."""
    want = said.folded(" ".join(name.split()))
    rows = contacts.listing(session) if want else []
    return [r for r in rows if r["id"] != but and not r["locked"] and want in {said.folded(n) for n in (r["name"], *r["also_called"])}]


def _words(contact: Contact) -> Words:
    return Words(description=contact.description or "", details=contact.details or "[]", fields=contact.fields or "[]", birthday=contact.birthday or "", entity_id=contact.entity_id, made_entity_id=contact.made_entity_id)


def _write(contact: Contact, words: Words) -> None:
    for key, value in words.model_dump().items():
        setattr(contact, key, value)


def _both(ours: str, theirs: str, key, limit: int, what: str) -> str:  # noqa: ANN001  # key(row) -> what makes two rows the same
    rows, seen = [], set()
    for row in (*json.loads(ours or "[]"), *json.loads(theirs or "[]")):
        if key(row) not in seen:
            seen.add(key(row))
            rows.append(row)
    if len(rows) > limit:
        raise Invalid(f"Together they have more than {limit} {what}. Take some off first.")
    return json.dumps(rows)


def _about(ours: str, theirs: str) -> str:
    ours, theirs = (ours or "").strip(), (theirs or "").strip()
    if not theirs or theirs.casefold() in ours.casefold():
        return ours
    return f"{ours}\n\n{theirs}" if ours else theirs


def _entity(session: Session, contact: Contact) -> Entity | None:
    return said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None


def _one_person(session: Session, keep: Contact, other: Contact) -> tuple[int | None, list[int]]:
    """Make the notes' person the same for both. `(the merge's undo, entities made only for it)`."""
    made: list[int] = []
    if said.folded(keep.name) != said.folded(other.name):
        made = [
            other_names._own_entity(session, contact).id  # noqa: SLF001  # the one maker of a contact's person
            for contact in (keep, other)
            if _entity(session, contact) is None
        ]
    ours, theirs = _entity(session, keep), _entity(session, other)
    if theirs is None or (ours is not None and ours.id == theirs.id):
        return None, made
    if ours is None:
        keep.entity_id, keep.made_entity_id = other.entity_id, other.made_entity_id
        return None, made
    return merge_with_undo(session, ours, theirs)[1], made


def join(session: Session, keep: Contact, other: Contact) -> Joined:
    """Bring `other` into `keep`. The caller commits."""
    if keep.id == other.id:
        raise Invalid("That is one contact already.")
    if other_names.is_sealed(session, keep) or other_names.is_sealed(session, other):
        raise Conflict("A private contact can't be joined. Make it ordinary first.")
    before, theirs = _words(keep), _words(other)
    details = _both(keep.details, other.details, lambda d: (d.get("kind"), str(d.get("value", "")).casefold()), contacts.MAX_DETAILS, "contact details")
    fields = _both(keep.fields, other.fields, lambda f: (str(f.get("label", "")).casefold(), str(f.get("value", "")).casefold()), contacts.MAX_FIELDS, "fields")
    merge_undo_id, made = _one_person(session, keep, other)
    keep.description, keep.details, keep.fields = _about(keep.description, other.description)[:20_000], details, fields
    keep.birthday = keep.birthday or other.birthday
    lines = list(session.scalars(select(ContactInteraction.id).where(ContactInteraction.contact_id == other.id)))
    _move(session, lines, other.id, keep.id)
    relations = contact_relations.move(session, other.id, keep.id)
    done = Joined(id=other.id, name=other.name, created_at=other.created_at, other=theirs, before=before, after=_words(keep), lines=lines,
                  merge_undo_id=merge_undo_id, made=made, relations=relations, goals=goal_links.move(session, "contact", other.id, keep.id))
    contacts.remove(session, other)
    keep.updated_at = contacts._now()  # noqa: SLF001
    session.flush()
    contacts._log(session, "joined", keep)  # noqa: SLF001  # by id only, as every contact change is
    return done


def _move(session: Session, lines: list[int], old: int, new: int) -> None:
    for at in range(0, len(lines), 500):
        some = ContactInteraction.id.in_(lines[at : at + 500])
        session.execute(update(ContactInteraction).where(some, ContactInteraction.contact_id == old).values(contact_id=new).execution_options(synchronize_session="fetch"))


def part(session: Session, keep: Contact, joined: Joined) -> Contact:
    """Undo a join: both as they were, unless the one kept has been changed since. The caller commits."""
    if other_names.is_sealed(session, keep) or _words(keep) != joined.after or contacts.find(session, joined.id) is not None:
        raise Conflict(CHANGED)
    if joined.merge_undo_id is not None:
        try:
            undo_merge(session, joined.merge_undo_id)
        except MergeUndoError as exc:
            raise Conflict(CHANGED) from exc
        other_names.forget_merge(session, joined.merge_undo_id)
    _write(keep, joined.before)
    other = Contact(id=joined.id, name=joined.name, created_at=joined.created_at, workspace_id=keep.workspace_id, updated_at=contacts._now())  # noqa: SLF001
    _write(other, joined.other)
    session.add(other)
    session.flush()
    _move(session, joined.lines, keep.id, other.id)
    contact_relations.put_back(session, joined.relations, joined.id, keep.id)
    goal_links.move_back(session, "contact", joined.goals, joined.id, keep.id)
    for entity_id in joined.made:
        entity = session.get(Entity, entity_id)
        if entity is not None and not contacts.note_ids_naming(session, entity_id):
            session.delete(entity)
    session.flush()
    #: A name both go by is shared again, so it says nobody: each keeps only the notes their other names give.
    theirs = [session.get(Entity, i) for i in (keep.entity_id, other.entity_id) if i is not None]
    for name in (keep.name, other.name):
        theirs += said.holders(session, name)
    for entity in {e.id: e for e in theirs if e is not None}.values():
        let_go_of_matches(session, entity, unsaid_only=True)
    contacts._log(session, "parted", keep)  # noqa: SLF001
    return other
