"""A person's other names, set by hand: add, remove, undo (w-nicknames-1222; the owner: "also do contacts and people
recognise nicknames? can they be set?"). What they match is `entry/people_names.py`'s.

**Where they are kept.** On the person's entity (`Entity.aliases`), which every reader already follows. A contact with
no entity of its own gets one with its first other name. A **private** contact, or one in a private space, keeps them
in its own sealed row (a `details` item of kind `also_called`), because nothing seals the entity table: making a
contact private moves them there, and what only they had matched is taken back, so no reader can say one. Making it
ordinary puts them back. No column was needed.

**A name already somebody's** is refused (409, `taken_by`) until the caller says `anyway`. A bare name the notes gave
(no contact, no other names) is then the same person and is folded in, as a merge is; anyone else keeps the name, and
it counts for both.

**Notes already written** are matched in the background (`entry/name_matching.py`), in chunks. Removing a name takes back the
mentions in notes that say it and none of the person's other names. Undo is an audit row, as a merge's is; the
sealed names keep none (the log is not sealed), and are put back by the opposite call.

**What goes with a contact.** Sealed or binned, a contact takes the names it brought and no others: which those are,
and who found each mention, is what `entry/name_sources.py` keeps."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable

from sqlalchemy import and_, delete, false, func, or_, select, update
from sqlalchemy.orm import Session

from tessellate.ai.entities import MERGE_ACTION, merge_entities
from tessellate.core import database
from tessellate.core.database import LIKE_ESCAPE, Contact, Entity, EntityMention, Entry, like_escape
from tessellate.core.database_models_more import AuditLog
from tessellate.core.session_events import on_session
from tessellate.entry import contact_people, name_sources, names_let_go, said_names
from tessellate.entry import people_names as said
from tessellate.entry.name_matching import let_go_of_matches, match_all
from tessellate.entry.name_matching import mention as mention_in
from tessellate.repo import Conflict, Invalid, NotFound

logger = logging.getLogger("tessellate.other_names")

#: The audit action an added or removed name is kept under, for its Undo.
ACTION = "other_name"
_TO_MATCH = "other_names_to_match"
SEALED_KIND = "also_called"
MAX_NAMES = 20
LOCKED = "Unlock the app first: the encryption key isn't loaded."
#: One refusal for every person with no contact that can be read, so it tells of none (`shut`).
SHUT = "Open your private spaces first. Until then only a person with an ordinary contact can be changed."
NOT_THEIRS = "That isn't one of their other names."


class Taken(Conflict):
    """The name is somebody else's already: who, and whether they look like the same person."""

    def __init__(self, message: str, by: dict, same: bool) -> None:
        super().__init__(message)
        self.detail = {"message": message, "taken_by": by, "same": same}


# ---- whose record ------------------------------------------------------------------------------------------


def merged_into(session: Session, entity_ids: list[int]) -> dict[int, int]:
    """Every entity merged (in one or more hops) into one of `entity_ids`, mapped to it."""
    found = {i: i for i in entity_ids}
    frontier = list(entity_ids)
    for _ in range(10):
        if not frontier:
            break
        rows = session.execute(select(Entity.id, Entity.merged_into).where(Entity.merged_into.in_(frontier))).all()
        frontier = []
        for gone, into in rows:
            if gone not in found:
                found[gone] = found[into]
                frontier.append(gone)
    return found


def contact_of(session: Session, entity: Entity) -> Contact | None:
    """The contact that records this person, through merges, among those that can be read: a private one while there is
    no key is a row without a name, and whose it is must not show in any answer."""
    chain = list(merged_into(session, [entity.id]))
    rows = session.scalars(select(Contact).where(Contact.entity_id.in_(chain)).order_by(Contact.id))
    return next((row for row in rows if _vault_open() or not row.is_private), None)


def _vault_open() -> bool:
    from tessellate.core import vault

    return vault.key() is not None


def shut(session: Session) -> str:
    """The refusal while something private cannot be read; empty when all of it can, or there is none. It is asked of
    the notebook alone, never of a person: what it changes, it changes for everybody."""
    if session.info.get("sealed_workspaces"):
        return SHUT
    return LOCKED if not _vault_open() and contact_people.any_marked(session) else ""


def is_sealed(session: Session, contact: Contact) -> bool:
    """Private in its own right, or by its space: its names never reach the entity table."""
    space = contact.workspace_id or session.info.get("workspace_id") or "default"
    return bool(contact.is_private) or space in database._private_space_ids(session)  # noqa: SLF001  # `entry/private_space` calls this file


# ---- the sealed row ----------------------------------------------------------------------------------------


def _rows(contact: Contact) -> list[dict]:
    try:
        rows = json.loads(contact.details or "[]")
    except (TypeError, ValueError):
        return []
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def plain_details(contact: Contact) -> list[dict]:
    """Its phone numbers and addresses, without the names kept beside them."""
    return [row for row in _rows(contact) if row.get("kind") != SEALED_KIND]


def sealed_names(contact: Contact) -> list[str]:
    """The names a private contact keeps in its own row; none while it is locked."""
    return [str(row.get("value")) for row in _rows(contact) if row.get("kind") == SEALED_KIND and row.get("value")]


def _write(contact: Contact, details: list[dict], names: list[str]) -> None:
    contact.details = json.dumps(details + [{"kind": SEALED_KIND, "label": "", "value": name} for name in names])


def _set_sealed(contact: Contact, names: list[str]) -> None:
    _write(contact, plain_details(contact), names)


def keep_beside(contact: Contact, details: list[dict]) -> None:
    """New contact details, with the names kept beside the old ones."""
    _write(contact, details, sealed_names(contact))


def _once(names: Iterable[str]) -> list[str]:
    """Each name once, as it was first written."""
    first: dict[str, str] = {}
    for name in names:
        first.setdefault(said.folded(name), name)
    return list(first.values())


def of_contact(session: Session, contact: Contact, entity: Entity | None = None) -> list[str]:
    """What a contact is also called; nothing while it cannot be read."""
    if not _vault_open() and is_sealed(session, contact):
        return []
    if entity is None and contact.entity_id is not None:
        entity = said.survivor(session, session.get(Entity, contact.entity_id))
    own = said.folded(contact.name)
    names = [*(said.names_of(entity) if entity is not None else []), *sealed_names(contact)]
    return _once(name for name in names if said.folded(name) != own)


def of_contacts(session: Session, contacts: list[Contact]) -> dict[int, list[str]]:
    """`of_contact` for a whole list: the people it points at are read once."""
    ids = {c.entity_id for c in contacts if c.entity_id is not None}
    people = {e.id: e for e in session.scalars(select(Entity).where(Entity.id.in_(ids)))} if ids else {}
    return {c.id: of_contact(session, c, said.survivor(session, people.get(c.entity_id))) for c in contacts}


def of_entity(session: Session, entity: Entity) -> list[str]:
    """A person's other names on their own page: the entity's, and their private contact's while it is open."""
    contact = contact_of(session, entity)
    names = [*said.names_of(entity)[1:], *(sealed_names(contact) if contact is not None and _vault_open() else [])]
    return _once(names)


def offered(session: Session, entity: Entity | None, known: list[str]) -> list[dict]:
    """The names the person's notes give them that they do not have yet. One the notes also list as somebody of their
    own is offered (taking it folds the two together); one that is another person's is not."""

    def taken(name: str) -> bool:
        other = _other_holder(session, name, entity)
        return other is not None and not _bare(session, other, name) or _other_contact(session, name, contact, entity) is not None

    contact = contact_of(session, entity) if entity is not None else None
    return said_names.offered(session, entity, known, taken)


# ---- is it somebody's --------------------------------------------------------------------------------------


def _clean(name: object) -> str:
    cleaned = said.clean(name)
    if len(cleaned) < said.NAME_MIN or not any(ch.isalpha() for ch in cleaned):
        raise Invalid("A name needs at least two letters.")
    return cleaned


def _notes_count(session: Session, entity: Entity) -> int:
    query = select(func.count(func.distinct(EntityMention.entry_id))).join(Entry, Entry.id == EntityMention.entry_id)
    return session.scalar(query.where(EntityMention.entity_id == entity.id, Entry.is_private.is_(False), Entry.is_deleted.is_(False))) or 0


def _bare(session: Session, entity: Entity, name: str) -> bool:
    """A name the notes gave and nobody has said more about: it can only be the same person or a stranger."""
    #: While shut a private contact's person looks like anybody's, so nobody is folded in.
    if shut(session) or entity.aliases or entity.kind not in (None, "person") or said.folded(entity.name) != said.folded(name):
        return False
    return contact_of(session, entity) is None and entity.id not in contact_people.hidden(session)


def _left_over(session: Session, entity: Entity) -> bool:
    """Made for a contact that is gone, and in no note: nobody can open it, so it holds no name."""
    if entity.model != "local" or contact_of(session, entity) is not None:
        return False
    return session.scalar(select(EntityMention.id).where(EntityMention.entity_id == entity.id).limit(1)) is None


def _other_holder(session: Session, name: str, entity: Entity | None) -> Entity | None:
    found = (e for e in said.holders(session, name) if entity is None or e.id != entity.id)
    return next((e for e in found if not _left_over(session, e)), None)


def _other_contact(session: Session, name: str, contact: Contact | None, entity: Entity | None) -> Contact | None:
    """Another contact of that name. A private one is read only while it can be."""
    want, open_now = said.folded(name), _vault_open()
    for other in session.scalars(select(Contact)):
        if contact is not None and other.id == contact.id or entity is not None and other.entity_id == entity.id:
            continue
        if is_sealed(session, other) and not open_now:
            continue
        if want in {said.folded(other.name), *(said.folded(n) for n in sealed_names(other))}:
            return other
    return None


def _refuse_taken(session: Session, name: str, whose: str, entity: Entity | None, contact: Contact | None) -> None:
    other = _other_holder(session, name, entity)
    if other is not None:
        notes = _notes_count(session, other)
        by = {"id": other.id, "name": other.name, "notes": notes}
        if _bare(session, other, name):
            raise Taken(f"{other.name} is already a name in your notes, in {notes} note{'' if notes == 1 else 's'}. Is {other.name} the same person as {whose}?", by, True)
        main = said.folded(other.name) == said.folded(name)
        raise Taken(f"{name} is already {'somebody else' if main else f'another name of {other.name}'}. Use it for {whose} too?", by, False)
    book = _other_contact(session, name, contact, entity)
    if book is not None:
        raise Taken(f"{name} is already {'another contact' if said.folded(book.name) == said.folded(name) else f'another name of {book.name}'}. Use it for {whose} too?", {"contact": book.id, "name": book.name}, False)


# ---- the entity's names ------------------------------------------------------------------------------------


def _saying(session: Session, entity: Entity, name: str, kept: list[str]) -> dict[int, tuple[EntityMention, bool]]:
    """`{note: (the mention, whether the app made it)}` for the notes it is mentioned in that say `name` and none of the names it keeps."""
    word = f"%{like_escape(said.like_word(name))}%"
    rows = session.execute(
        select(EntityMention, Entry)
        .join(Entry, EntityMention.entry_id == Entry.id)
        .where(EntityMention.entity_id == entity.id, Entry.content.ilike(word, escape=LIKE_ESCAPE))
    )
    return {
        entry.id: (mention, name_sources.is_ours(mention.found_by, entry))
        for mention, entry in rows if said.says(entry.content, name) and not said.says(entry.content, kept)
    }


def _tombstone(session: Session, entity: Entity, name: str) -> Entity | None:
    """The entity a merge emptied into this one, whose main name this was."""
    rows = session.scalars(select(Entity).where(Entity.merged_into == entity.id).order_by(Entity.id))
    return next((row for row in rows if said.folded(row.name) == said.folded(name)), None)


def _take(session: Session, entity: Entity, name: str, *, going: bool = False) -> dict:
    """Take an other name off, with the mentions only it had matched; one a merge brought is its own person again.
    `going`: the name leaves with its contact, so what the app matched by it goes and what a model found stays, under
    that name (a person of their own where no merge had left one)."""
    want = said.folded(name)
    kept = [n for n in said.names_of(entity) if said.folded(n) != want or n == entity.name]
    held = _saying(session, entity, name, kept)
    gone = _tombstone(session, entity, name)
    at, source = _strike(entity, name)
    moving = {i: mention.found_by for i, (mention, ours) in held.items() if not (going and ours)}
    for mention, _ in held.values():
        session.delete(mention)
    if going and gone is None and moving:
        gone = Entity(name=name, kind="person")
        session.add(gone)
    session.flush()
    if gone is not None:
        gone = _on_their_own(session, gone, moving, going)
    found = {str(i): mention for i, mention in moving.items()}
    return {"mentions": list(held), "found": found, "source": source, "gone": gone.id if gone is not None else None, "at": at}


def _strike(entity: Entity, name: str) -> tuple[int, dict]:
    """The name off the row alone; its place among the others and where it came from."""
    want, names = said.folded(name), list(entity.aliases or [])
    at = next((i for i, alias in enumerate(names) if said.folded(alias) == want), 0)
    source = name_sources.of(entity, name)
    entity.aliases = [alias for alias in names if said.folded(alias) != want] or None
    name_sources.put(entity, name, None)
    return at, source


def _on_their_own(session: Session, gone: Entity, moving: dict[int, str | None], going: bool) -> Entity | None:
    """The person a name taken off is again, with its mentions; none if it leaves with its contact and no note has it."""
    gone.merged_into = None
    mention_in(session, gone.id, moving)
    session.flush()
    if going and not names_let_go.mentioned(session, gone.id):
        _discard(session, gone)
        return None
    return gone


def _discard(session: Session, entity: Entity) -> None:
    """The row goes; a contact that still points at it keeps its number, to be given a person again."""
    for contact_id, person, *_ in contact_people.pointing(session):
        if person == entity.id:
            names_let_go.unlink(session, contact_id, person)
    session.flush()
    session.delete(entity)
    session.flush()


def _give(session: Session, entity: Entity, name: str, *, gone: Entity | None = None, source: dict | None = None, state: dict | None = None) -> None:
    """Add an other name, with where it came from; `state` is what `_take` said of it, to put it back as it was."""
    state = state or {}
    if gone is not None and gone.merged_into is None and gone.id != entity.id:
        merge_entities(session, entity, gone)
    aliases = [a for a in entity.aliases or [] if said.folded(a) != said.folded(name)]
    aliases.insert(len(aliases) if state.get("at") is None else state["at"], name)
    entity.aliases = aliases
    if source := source or state.get("source"):
        name_sources.put(entity, name, source)
    found = state.get("found") or {}
    mention_in(session, entity.id, {i: found.get(str(i)) for i in state.get("mentions") or []})
    session.flush()
    match_soon(session, entity)


def _keep_undo(session: Session, op: str, entity: Entity, name: str, state: dict) -> int:
    row = AuditLog(
        action=ACTION, entity_type="entity", entity_id=entity.id, actor="user",
        detail=f"{entity.name[:80]} is {'also' if op == 'add' else 'no longer'} called {name[:80]}",
        payload={"op": op, "name": name, **state},
    )
    session.add(row)
    session.flush()
    return row.id


def _own_entity(session: Session, contact: Contact) -> Entity:
    """The contact's person, made when it has none: another contact may hold the entity of its name, and an other
    name needs somebody to be the name of."""
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    if entity is None:
        entity = Entity(name=contact.name, kind="person", model="local", made_by=contact.id)
        session.add(entity)
        session.flush()
        contact.entity_id = contact.made_entity_id = entity.id
    return entity


def _result(names: list[str], undo_id: int | None, entity: Entity | None) -> dict:
    return {"also_called": names, "undo_id": undo_id, "entity_id": entity.id if entity is not None else None}


def _known(name: str, main: str, names: list[str]) -> bool:
    if said.folded(name) == said.folded(main):
        raise Invalid(f"{main} is their name already.")
    if len(names) >= MAX_NAMES:
        raise Invalid(f"A person keeps at most {MAX_NAMES} other names.")
    return any(said.folded(name) == said.folded(n) for n in names)


def asks(session: Session, name: str, *, entity: Entity | None = None, contact: Contact | None = None) -> str:
    """What `add` would ask before giving somebody this name; empty when it is free."""
    whose = contact.name if contact is not None else entity.name
    if entity is None and contact.entity_id is not None:
        entity = said.survivor(session, session.get(Entity, contact.entity_id))
    try:
        _refuse_taken(session, _clean(name), whose, entity, contact)
    except Taken as exc:
        return exc.detail["message"]
    return ""


def add(session: Session, name: str, *, entity: Entity | None = None, contact: Contact | None = None, anyway: bool = False) -> dict:
    """Give a person (their entity or their contact) an other name. `{also_called, undo_id, entity_id}`. The
    caller commits, which starts the match over the notes already written."""
    name = _clean(name)
    contact = contact or (contact_of(session, entity) if entity is not None else None)
    if contact is not None and is_sealed(session, contact):
        return _add_sealed(session, contact, name, anyway)
    _refuse_shut(session, entity)
    entity = entity or _own_entity(session, contact)
    if _known(name, contact.name if contact is not None else entity.name, said.names_of(entity)[1:]):
        return _result(said.names_of(entity)[1:], None, entity)
    if not anyway:
        _refuse_taken(session, name, entity.name, entity, contact)
    other = _other_holder(session, name, entity)
    gone = other if other is not None and _bare(session, other, name) else None
    _give(session, entity, name, gone=gone, source=_through(session, entity, contact))
    undo_id = _keep_undo(session, "add", entity, name, {})
    return _result(said.names_of(entity)[1:], undo_id, entity)


def _through(session: Session, entity: Entity, contact: Contact | None) -> dict | None:
    """Whom a name given now came with: the person's one contact. With two it is not known whose it is."""
    if contact is None or len(_pointing_at(session, entity)) != 1:
        return None
    return {"contact": contact.id}


def _refuse_shut(session: Session, *people: Entity | None) -> None:
    """A private contact is in no read while shut, so its person looks like nobody's, and a name given then would be
    written in the open beside the sealed ones. Saying so of that person alone would say they have one: it is said of
    everybody with no contact that can be read."""
    if (why := shut(session)) and any(person is not None and contact_of(session, person) is None for person in people):
        raise Conflict(why)


def _add_sealed(session: Session, contact: Contact, name: str, anyway: bool) -> dict:
    if not _vault_open():
        raise Conflict(LOCKED)
    entity = session.get(Entity, contact.entity_id) if contact.entity_id is not None else None
    names = of_contact(session, contact, entity)
    if not _known(name, contact.name, names):
        if not anyway:
            _refuse_taken(session, name, contact.name, entity, contact)
        _set_sealed(contact, [*sealed_names(contact), name])
        session.flush()
        names = [*names, name]
    return _result(names, None, None)


def _held(contact: Contact | None, entity: Entity, want: str) -> str:
    """The other name as the person has it. A contact renamed since keeps the notes' name for them as an other name:
    asked to go, it leaves the person with the contact's name."""
    if contact is not None and said.folded(entity.name) == want != said.folded(contact.name):
        entity.aliases, entity.name = [*(entity.aliases or []), entity.name], contact.name
    held = next((a for a in entity.aliases or [] if said.folded(a) == want), None)
    if held is None:
        raise NotFound(NOT_THEIRS)
    return held


def _remove_sealed(session: Session, contact: Contact, want: str) -> bool:
    if not _vault_open():
        raise Conflict(LOCKED)
    names = sealed_names(contact)
    kept = [n for n in names if said.folded(n) != want]
    _set_sealed(contact, kept)
    session.flush()
    return len(kept) < len(names)


def remove(session: Session, name: str, *, entity: Entity | None = None, contact: Contact | None = None) -> dict:
    """Take an other name back, and what only it had matched."""
    contact = contact or (contact_of(session, entity) if entity is not None else None)
    want = said.folded(name)
    if contact is not None and is_sealed(session, contact) and _remove_sealed(session, contact, want):
        return _result(of_contact(session, contact), None, None)
    if entity is None and contact is not None and contact.entity_id is not None:
        entity = said.survivor(session, session.get(Entity, contact.entity_id))
    if entity is None:
        raise NotFound(NOT_THEIRS)
    _refuse_shut(session, entity)
    held = _held(contact, entity, want)
    state = _take(session, entity, held)
    return _result(said.names_of(entity)[1:], _keep_undo(session, "remove", entity, held, state), entity)


def replace(session: Session, entity: Entity, names: list[str]) -> None:
    """The whole list at once (`PATCH /entities/{id}`): what is new is added and what is gone taken back. A new name
    of somebody whose contact is private goes to its sealed row; one kept there is only removed by `remove`."""
    contact = contact_of(session, entity)
    _refuse_shut(session, entity)
    sealed = contact is not None and is_sealed(session, contact)
    want = {said.folded(n): n for n in _once(said.clean(n) for n in names) if n and said.folded(n) != said.folded(entity.name)}
    for alias in list(entity.aliases or []):
        if said.folded(alias) not in want:
            _take(session, entity, alias)
    have = {said.folded(a) for a in entity.aliases or []}
    for key, name in want.items():
        if key in have:
            continue
        if sealed:
            _add_sealed(session, contact, name, anyway=True)
        else:
            _give(session, entity, name, source=_through(session, entity, contact))


def _logged(session: Session, undo_id: int, action: str) -> tuple[AuditLog | None, Entity | None]:
    """The change an Undo names and the person it is about. While shut a change that is gone (a sealed person's lines
    are) is refused in the words a person with no contact gets."""
    row = session.get(AuditLog, undo_id)
    row = row if row is not None and row.action == action else None
    entity = said.survivor(session, session.get(Entity, row.entity_id)) if row is not None and row.entity_id is not None else None
    if (why := shut(session)) and (entity is None or contact_of(session, entity) is None):
        raise Conflict(why)
    return row, entity


def refuse_shut_merge_undo(session: Session, undo_id: int) -> None:
    """A merge's Undo writes both names back (`ai/entities.undo_merge`)."""
    _logged(session, undo_id, MERGE_ACTION)


def undo(session: Session, undo_id: int) -> dict:
    """Put an added or removed name back as it was, mentions with it; run again it is a redo."""
    row, entity = _logged(session, undo_id, ACTION)
    if row is None or not isinstance(row.payload, dict):
        raise NotFound("That change could not be found.")
    if entity is None:
        raise NotFound("That name could not be found.")
    state = dict(row.payload)
    name, has = state["name"], any(said.folded(a) == said.folded(state["name"]) for a in entity.aliases or [])
    contact = contact_of(session, entity)
    if contact is not None and is_sealed(session, contact):
        raise Conflict("Their contact is private now, so this change can't be undone here.")
    if state["op"] == "add":
        if has:
            state.update(_take(session, entity, name))
        state["op"] = "remove"
    else:
        gone = session.get(Entity, state["gone"]) if state.get("gone") else None
        if gone is not None and said.folded(gone.name) != said.folded(name):
            gone = None  # let go since, and its number is another name's now
        if not has:
            _give(session, entity, name, gone=gone, state=state)
        state["op"] = "add"
    row.payload = state
    session.flush()
    return _result(said.names_of(entity)[1:], row.id, entity)


# ---- sealing ------------------------------------------------------------------------------------------------


def _pointing_at(session: Session, entity: Entity) -> list[tuple[int, bool]]:
    """`(contact id, whether it is open)` for every contact of this person, through merges."""
    chain = merged_into(session, [entity.id])
    return [(i, not sealed and not binned) for i, person, sealed, binned, _ in contact_people.pointing(session) if person in chain]


def forget_merge(session: Session, undo_id: int) -> None:
    """A join's merge, undone, leaves no line with the two names: either contact may be made private later, and the
    line is filed under the other's person."""
    session.execute(
        update(AuditLog).where(AuditLog.id == undo_id, AuditLog.action == MERGE_ACTION)
        .values(detail="two contacts, joined and parted", payload=None).execution_options(synchronize_session="fetch")
    )


def contact_ids(session: Session, entity: Entity) -> list[int]:
    """Every contact of this person: in any space, sealed or not, and in the bin."""
    return [i for i, _ in _pointing_at(session, entity)]


def used_by_others(session: Session, contact: Contact) -> bool:
    """Whether another contact is the record of this one's person."""
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    return entity is not None and any(i != contact.id for i in contact_ids(session, entity))


def _held_by_others(session: Session, contact: Contact, entity: Entity) -> list[int]:
    """The other open contacts of this person."""
    return [i for i, is_open in _pointing_at(session, entity) if is_open and i != contact.id]


def _forget_log(session: Session, ids: set[int], names: set[str] | None = None) -> None:
    """Take away the log's lines about these people (of `names`, when given): the log is not sealed, and a join undone
    since leaves its line on the other person. A line left in their place would say a private contact was there."""
    rows = session.scalars(select(AuditLog).where(AuditLog.action.in_((ACTION, MERGE_ACTION)), AuditLog.entity_type == "entity"))
    for row in rows:
        payload = row.payload if isinstance(row.payload, dict) else {}
        about = {row.entity_id} | {side.get("id") if isinstance(side, dict) else side for side in (payload.get("gone"), payload.get("keep"))}
        if not about & ids:
            continue
        words = f"{row.detail or ''} {json.dumps(payload, ensure_ascii=False)}".casefold()
        if names is None or any(name in words for name in names):
            session.delete(row)
    session.flush()


def heir(session: Session, contact: Contact) -> Contact | None:
    """The open contact of the same name that points at nobody, because this one had the person first."""
    want = said.folded(contact.name)
    other = next((i for i, name in contact_people.unlinked(session) if i != contact.id and said.folded(name) == want), None)
    if other is None:
        return None
    with database.impersonate_workspace(session, ""):
        return session.scalar(select(Contact).where(Contact.id == other))


def _clear_folded(session: Session, entity: Entity) -> None:
    """What merges left behind under this person: each row says a name."""
    chain = merged_into(session, [entity.id]).keys() - {entity.id}
    for contact_id, person, *_ in contact_people.pointing(session):
        if person in chain:
            session.execute(update(Contact.__table__).where(Contact.__table__.c.id == contact_id).values(entity_id=entity.id))
    if chain:
        session.expire_all()
        session.execute(delete(Entity).where(Entity.id.in_(chain)).execution_options(synchronize_session="fetch"))


def _only_theirs(contact: Contact, entity: Entity, names: list[str]) -> bool:
    """Whether the person is nothing but this contact's name: made by it and untouched since (its name, or the one it
    had before a rename, `names` then holding the new one; still a person). Anything else is somebody's work, or was
    there before: the row stays and only its name goes."""
    made = contact.id == entity.made_by or entity.id == contact.made_entity_id
    if not made or entity.model != "local" or entity.kind not in (None, "person"):
        return False
    return said.folded(contact.name) in {said.folded(entity.name), *(said.folded(name) for name in names)}


def _pass_to(session: Session, contact: Contact, entity: Entity, other: Contact) -> None:
    """The person is the other contact's now; this one keeps the number, to be given them back."""
    names_let_go.unlink(session, contact.id, entity.id)
    other.entity_id = other.made_entity_id = entity.id
    session.flush()
    match_soon(session, entity)


def _part_from(session: Session, contact: Contact, entity: Entity, others: list[int]) -> list[str]:
    """Take one of two contacts off the person they share: the names it brought, and nothing the others did."""
    with database.impersonate_workspace(session, ""):
        theirs = list(session.scalars(select(Contact.name).where(Contact.id.in_(others)).order_by(Contact.id)))
    chain, own = merged_into(session, [entity.id]), said.folded(contact.name)
    its_own = or_(Entity.id == contact.entity_id, Entity.made_by == contact.id)
    folded_in = session.scalars(select(Entity).where(Entity.id.in_(chain), its_own, Entity.id != entity.id))
    brought = {own} | name_sources.given_through(entity, [contact.id]) | {said.folded(row.name) for row in folded_in}
    brought -= {said.folded(name) for name in theirs} | name_sources.given_through(entity, others)
    if said.folded(entity.name) in brought:  # it was this one's person: it is called what the other calls them
        old, new = entity.name, theirs[0]
        entity.aliases = [old, *(a for a in entity.aliases or [] if said.folded(a) not in (said.folded(new), said.folded(old)))]
        entity.name, entity.made_by = new, others[0]
    names = [a for a in entity.aliases or [] if said.folded(a) in brought]
    alone = None
    for name in names:
        state = _take(session, entity, name, going=True)
        alone = state["gone"] if said.folded(name) == own else alone
    _forget_log(session, set(chain), brought)
    if own in brought:
        names_let_go.unlink(session, contact.id, entity.id)
        if alone is not None:  # a model still finds this name in the notes: it is known to be a private contact's
            contact.entity_id, contact.made_entity_id = alone, None
    return names


def _hand_back(session: Session, contact: Contact, entity: Entity) -> list[str]:
    """Every other name off a person no open contact has: one that came with another contact (binned, or sealed too)
    goes to that one's row, and the rest is `contact`'s."""
    kept: dict[int, list[str]] = {}
    others = {i for i, _ in _pointing_at(session, entity)} - {contact.id}
    names = []
    for name in list(entity.aliases or []):
        by = name_sources.of(entity, name).get("contact")
        _take(session, entity, name, going=True)
        kept.setdefault(by, []).append(name) if by in others else names.append(name)
    for other, rows in _any(session, kept):
        _set_sealed(other, _once([*sealed_names(other), *rows]))
    return names


def _any(session: Session, by_id: dict[int, list[str]]) -> list[tuple[Contact, list[str]]]:
    """Contacts in any space and in the bin."""
    from tessellate.entry.bin import including_binned

    if not by_id:
        return []
    with including_binned(session), database.impersonate_workspace(session, ""):
        return [(row, by_id[row.id]) for row in session.scalars(select(Contact).where(Contact.id.in_(by_id)))]


def _seal_person(session: Session, contact: Contact, entity: Entity) -> list[str]:
    """No open contact has this person. They pass to an unlinked one of the name; else the app's matches go, and with
    no note left that names them the row, or its name (`entry/name_sources.py`, 6). One given other names by hand
    stays while an open note says their main name, and goes with the last (`names_let_go`)."""
    chain, main = set(merged_into(session, [entity.id])), entity.name
    other = heir(session, contact) if said.folded(main) == said.folded(contact.name) else None
    aliases = list(entity.aliases or [])
    names = _hand_back(session, contact, entity)
    entity.names_from = None  # it says the name before a rename
    _clear_folded(session, entity)
    _forget_log(session, chain)
    if other is not None:
        _pass_to(session, contact, entity, other)
        return names
    given = any(said.folded(name) != said.folded(contact.name) for name in aliases)
    let_go_of_matches(session, entity, binned_only=given)
    if not names_let_go.mentioned(session, entity.id):
        if _only_theirs(contact, entity, aliases):
            _discard(session, entity)
        else:
            entity.name = ""
    return [main, *names]


def _seal_left(session: Session, contact: Contact) -> list[str]:
    """The people this contact made and was pointed away from since: they say its name with nobody to open them. One
    from before the makers were kept is known by the name, where no open contact has it."""
    unknown = Entity.made_by.is_(None) if heir(session, contact) is None else false()
    legacy = (unknown, Entity.model == "local", func.lower(Entity.name) == func.lower(contact.name))
    person = or_(Entity.kind.is_(None), Entity.kind == "person")
    names: list[str] = []
    for left in session.scalars(select(Entity).where(Entity.merged_into.is_(None), person, or_(Entity.made_by == contact.id, and_(*legacy)))).all():
        if _pointing_at(session, left):
            continue
        chain = set(merged_into(session, [left.id]))
        names += [left.name, *(left.aliases or [])]
        for name in list(left.aliases or []):
            _take(session, left, name, going=True)
        _clear_folded(session, left)
        _forget_log(session, chain)
        let_go_of_matches(session, left)
        if not names_let_go.mentioned(session, left.id):
            session.delete(left)
            session.flush()
    return names


def seal(session: Session, contact: Contact) -> None:
    """The contact is about to be sealed: the names it brought leave the entity table for its own row, and its person
    goes with them unless another contact or a note has them. Call it while the row is still readable."""
    session.flush()
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    names: list[str] = []
    if entity is not None:
        others = _held_by_others(session, contact, entity)
        names = _part_from(session, contact, entity, others) if others else _seal_person(session, contact, entity)
    names += _seal_left(session, contact)
    _keep_beside(session, contact, names)
    #: The name is one fewer's now: whoever else has it alone is matched by it.
    for name in _once([contact.name, *names]):
        if (other := said.holder(session, name)) is not None:
            match_soon(session, other)


def _keep_beside(session: Session, contact: Contact, names: list[str]) -> None:
    kept = [name for name in _once([*sealed_names(contact), *names]) if name and said.folded(name) != said.folded(contact.name)]
    if kept:
        _set_sealed(contact, kept)
    session.flush()


def hand_on(session: Session, contact: Contact) -> None:
    """The contact is going (to the bin, or for good): another of the same name that pointed at nobody has the person
    now. The names given through this one wait in its own row, and come back with it (`contacts.restore`)."""
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    if entity is None or is_sealed(session, contact) or said.folded(entity.name) != said.folded(contact.name):
        return
    if _held_by_others(session, contact, entity) or (other := heir(session, contact)) is None:
        return
    names = _hand_back(session, contact, entity)
    _pass_to(session, contact, entity, other)
    _keep_beside(session, contact, names)


def take_back(session: Session, contact: Contact) -> bool:
    """The person `hand_on` or sealing passed to another contact of the name is this one's again, if they still have them."""
    was = session.get(Entity, contact.made_entity_id) if contact.made_entity_id is not None else None
    if was is None or was.merged_into is not None or said.folded(was.name) != said.folded(contact.name):
        return False
    held = _held_by_others(session, contact, was)
    if len(held) != 1 or (was.made_by or min(contact.id, held[0])) != contact.id:
        return False
    with database.impersonate_workspace(session, ""):
        holder = session.scalar(select(Contact).where(Contact.id == held[0]))
    if holder.entity_id != was.id or said.folded(holder.name) != said.folded(contact.name):
        return False
    for name in list(was.aliases or []):  # one given to the other meanwhile is theirs, and so is the person
        if name_sources.of(was, name).get("contact") == holder.id:
            return False
    holder.entity_id = holder.made_entity_id = None
    contact.entity_id = contact.made_entity_id = was.id
    session.flush()
    return True


def name_again(session: Session, contact: Contact, entity: Entity) -> None:
    """The row sealing left without a name is its contact's person again, with whoever the notes called that meanwhile."""
    other = _other_holder(session, contact.name, entity)
    entity.name = contact.name
    session.flush()
    if other is not None and _bare(session, other, contact.name):
        merge_entities(session, entity, other)
        entity.aliases = [a for a in entity.aliases or [] if said.folded(a) != said.folded(contact.name)] or None


def drop(session: Session, entity: Entity, name: str) -> None:
    """Take a name off with what it matched, leaving what a model found under it."""
    _take(session, entity, name, going=True)


def unseal(session: Session, contact: Contact) -> None:
    """The contact is ordinary again: its names go back to its person, and the notes are matched again."""
    names = sealed_names(contact)
    if not names or is_sealed(session, contact):
        return
    contact.details = json.dumps(plain_details(contact))
    entity = _own_entity(session, contact)
    for name in names:
        if said.folded(name) not in {said.folded(n) for n in said.names_of(entity)}:
            other = _other_holder(session, name, entity)
            gone = other if other is not None and _bare(session, other, name) else None
            _give(session, entity, name, gone=gone, source=_through(session, entity, contact))


def refuse_sealed_merge(session: Session, *entities: Entity) -> None:
    """A merge writes a name as an other name in the open: not for somebody whose contact is private."""
    for entity in entities:
        contact = contact_of(session, entity)
        if contact is not None and is_sealed(session, contact):
            raise Conflict("Their contact is private, so its other names stay sealed. Make it ordinary to merge.")
        _refuse_shut(session, entity)


# ---- the match, once kept ----------------------------------------------------------------------------------------


def match_soon(session: Session, entity: Entity) -> None:
    """The notes already written are matched to this person once the save that asked is kept."""
    session.info.setdefault(_TO_MATCH, set()).add(entity.id)


@on_session("after_commit")
def _match_after_commit(session: Session) -> None:
    """The background match starts only once the name is kept, whoever's commit keeps it."""
    ids = session.info.pop(_TO_MATCH, None)
    if not ids:
        return
    from tessellate.core import jobs

    try:
        jobs.enqueue("names", match_all, sorted(ids), name="finding people in your notes")
    except Exception:  # noqa: BLE001 - the name is kept: a match that cannot start is not a failed request
        logger.warning("the notes were not matched to a name", exc_info=True)


@on_session("after_rollback")
def _forget_match(session: Session) -> None:
    session.info.pop(_TO_MATCH, None)
