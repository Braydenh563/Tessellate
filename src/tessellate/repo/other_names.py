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
sealed names keep none (the log is not sealed), and are put back by the opposite call."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable

from sqlalchemy import delete, event, func, select, update
from sqlalchemy.orm import Session

from tessellate.ai.entities import MERGE_ACTION, merge_entities
from tessellate.core import database
from tessellate.core.database import LIKE_ESCAPE, Contact, Entity, EntityMention, Entry, like_escape
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import contact_people, names_let_go, said_names
from tessellate.entry import people_names as said
from tessellate.entry.name_matching import let_go_of_matches, match_all, mention
from tessellate.repo import Conflict, Invalid, NotFound

logger = logging.getLogger("tessellate.other_names")

#: The audit action an added or removed name is kept under, for its Undo.
ACTION = "other_name"
_TO_MATCH = "other_names_to_match"
SEALED_KIND = "also_called"
MAX_NAMES = 20
LOCKED = "Unlock the app first: the encryption key isn't loaded."
SHUT = "Open your private spaces first: this name belongs to one of their contacts."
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
    """The contact that records this person, through merges."""
    chain = list(merged_into(session, [entity.id]))
    return session.scalars(select(Contact).where(Contact.entity_id.in_(chain)).order_by(Contact.id)).first()


def _vault_open() -> bool:
    from tessellate.core import vault

    return vault.key() is not None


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
    if entity.aliases or entity.kind not in (None, "person") or said.folded(entity.name) != said.folded(name):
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


def _note_ids_saying(session: Session, entity: Entity, name: str, kept: list[str]) -> list[int]:
    """The notes it is mentioned in that say `name` and none of the names it keeps."""
    word = f"%{like_escape(said.clean(name).split()[0])}%"
    rows = session.execute(
        select(Entry.id, Entry.content)
        .join(EntityMention, EntityMention.entry_id == Entry.id)
        .where(EntityMention.entity_id == entity.id, Entry.content.ilike(word, escape=LIKE_ESCAPE))
    )
    return [entry_id for entry_id, content in rows if said.says(content, name) and not said.says(content, kept)]


def _tombstone(session: Session, entity: Entity, name: str) -> Entity | None:
    """The entity a merge emptied into this one, whose main name this was."""
    rows = session.scalars(select(Entity).where(Entity.merged_into == entity.id).order_by(Entity.id))
    return next((row for row in rows if said.folded(row.name) == said.folded(name)), None)


def _take(session: Session, entity: Entity, name: str) -> dict:
    """Take an other name off, with the mentions only it had matched; one a merge brought is its own person again."""
    want = said.folded(name)
    kept = [n for n in said.names_of(entity) if said.folded(n) != want or n == entity.name]
    ids = _note_ids_saying(session, entity, name, kept)
    gone = _tombstone(session, entity, name)
    at = next((i for i, alias in enumerate(entity.aliases or []) if said.folded(alias) == want), 0)
    entity.aliases = [a for a in entity.aliases or [] if said.folded(a) != want] or None
    if ids:
        session.execute(delete(EntityMention).where(EntityMention.entity_id == entity.id, EntityMention.entry_id.in_(ids)).execution_options(synchronize_session="fetch"))
    if gone is not None:
        gone.merged_into = None
        mention(session, gone.id, ids)
    session.flush()
    return {"mentions": ids, "gone": gone.id if gone is not None else None, "at": at}


def _give(session: Session, entity: Entity, name: str, *, gone: Entity | None = None, at: int | None = None, mentions: list[int] | None = None) -> None:
    if gone is not None and gone.merged_into is None and gone.id != entity.id:
        merge_entities(session, entity, gone)
    aliases = [a for a in entity.aliases or [] if said.folded(a) != said.folded(name)]
    aliases.insert(len(aliases) if at is None else at, name)
    entity.aliases = aliases
    mention(session, entity.id, mentions or [])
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
        entity = Entity(name=contact.name, kind="person", model="local")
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
    _refuse_shut(session, entity, contact)
    entity = entity or _own_entity(session, contact)
    if _known(name, contact.name if contact is not None else entity.name, said.names_of(entity)[1:]):
        return _result(said.names_of(entity)[1:], None, entity)
    if not anyway:
        _refuse_taken(session, name, entity.name, entity, contact)
    other = _other_holder(session, name, entity)
    gone = other if other is not None and _bare(session, other, name) else None
    _give(session, entity, name, gone=gone)
    undo_id = _keep_undo(session, "add", entity, name, {})
    return _result(said.names_of(entity)[1:], undo_id, entity)


def _refuse_shut(session: Session, entity: Entity | None, contact: Contact | None) -> None:
    """A locked space's contact is in no read here, so its person looks like nobody's: a name given now would be
    written in the open beside the sealed ones."""
    if entity is not None and contact is None and entity.id in contact_people.hidden(session):
        raise Conflict(SHUT)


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
    held = _held(contact, entity, want)
    state = _take(session, entity, held)
    return _result(said.names_of(entity)[1:], _keep_undo(session, "remove", entity, held, state), entity)


def replace(session: Session, entity: Entity, names: list[str]) -> None:
    """The whole list at once (`PATCH /entities/{id}`): what is new is added and what is gone taken back. A new name
    of somebody whose contact is private goes to its sealed row; one kept there is only removed by `remove`."""
    contact = contact_of(session, entity)
    if names:
        _refuse_shut(session, entity, contact)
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
            _give(session, entity, name)


def undo(session: Session, undo_id: int) -> dict:
    """Put an added or removed name back as it was, mentions with it; run again it is a redo."""
    row = session.get(AuditLog, undo_id)
    if row is None or row.action != ACTION or not isinstance(row.payload, dict):
        raise NotFound("That change could not be found.")
    entity = said.survivor(session, session.get(Entity, row.entity_id))
    if entity is None:
        raise NotFound("That name could not be found.")
    state = dict(row.payload)
    name, has = state["name"], any(said.folded(a) == said.folded(state["name"]) for a in entity.aliases or [])
    contact = contact_of(session, entity)
    if contact is not None and is_sealed(session, contact):
        raise Conflict("Their contact is private now, so this change can't be undone here.")
    _refuse_shut(session, entity, contact)
    if state["op"] == "add":
        if has:
            state.update(_take(session, entity, name))
        state["op"] = "remove"
    else:
        gone = session.get(Entity, state["gone"]) if state.get("gone") else None
        if gone is not None and said.folded(gone.name) != said.folded(name):
            gone = None  # let go since, and its number is another name's now
        if not has:
            _give(session, entity, name, gone=gone, at=state.get("at"), mentions=state.get("mentions"))
        state["op"] = "add"
    row.payload = state
    session.flush()
    return _result(said.names_of(entity)[1:], row.id, entity)


# ---- sealing ------------------------------------------------------------------------------------------------


def _forget_log(session: Session, entity_id: int) -> None:
    """The log's lines that say an other name of theirs: the log is not sealed."""
    session.execute(
        update(AuditLog)
        .where(AuditLog.action.in_((ACTION, MERGE_ACTION)), AuditLog.entity_type == "entity", AuditLog.entity_id == entity_id)
        .values(detail=names_let_go.SEALED_LINE, payload=None)
        .execution_options(synchronize_session="fetch")
    )


def _only_theirs(session: Session, contact: Contact, entity: Entity, names: list[str]) -> bool:
    """Whether the person is nothing but this contact's name, so sealing may take it from the plain table: made by
    this contact, untouched since (its name, or the one it had before a rename, `names` then holding the new one; still
    a person, nothing merged either way) and held by no other contact in any space. Anything else is somebody's work,
    or was there before: it stays."""
    if contact.made_entity_id != entity.id or entity.model != "local" or entity.kind not in (None, "person"):
        return False
    if said.folded(contact.name) not in {said.folded(entity.name), *(said.folded(name) for name in names)}:
        return False
    if merged_into(session, [entity.id]).keys() - {entity.id}:
        return False
    return all(person != entity.id or i == contact.id or binned for i, person, _, binned, _ in contact_people.pointing(session))


def _drop_person(session: Session, contact: Contact, entity: Entity, names: list[str]) -> None:
    """Take the sealed contact's own person out of the plain table, with the mentions only its name had matched. One
    given other names by hand stays while an open note says their main name, and goes with the last (`names_let_go`)."""
    person, main = entity.id, entity.name
    given = any(said.folded(name) != said.folded(contact.name) for name in names)
    let_go_of_matches(session, entity, contact, binned_only=given)
    if session.scalar(select(EntityMention.id).where(EntityMention.entity_id == person).limit(1)) is not None:
        return
    if said.folded(main) != said.folded(contact.name):  # renamed since: the old name is in this row alone
        _set_sealed(contact, _once([main, *sealed_names(contact)]))
    for other, held, *_ in contact_people.pointing(session):
        if held == person:
            names_let_go.unlink(session, other, person)
    session.flush()
    session.delete(entity)
    session.flush()


def seal(session: Session, contact: Contact) -> None:
    """The contact is about to be sealed: its other names leave the entity for its own row, and a person only it
    made goes, with the notes matched to them. Call it while the row is still readable."""
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    if entity is None:
        return
    names = list(entity.aliases or [])
    for name in names:
        _take(session, entity, name)
    if names:
        _set_sealed(contact, _once([*sealed_names(contact), *names]))
    _forget_log(session, entity.id)
    session.flush()
    if _only_theirs(session, contact, entity, names):
        _drop_person(session, contact, entity, names)
    session.flush()


def unseal(session: Session, contact: Contact) -> None:
    """The contact is ordinary again: its names go back to its person, and the notes are matched again."""
    names = sealed_names(contact)
    if not names or is_sealed(session, contact):
        return
    contact.details = json.dumps(plain_details(contact))
    entity = _own_entity(session, contact)
    for name in names:
        if said.folded(name) != said.folded(entity.name):
            other = _other_holder(session, name, entity)
            _give(session, entity, name, gone=other if other is not None and _bare(session, other, name) else None)


def refuse_sealed_merge(session: Session, *entities: Entity) -> None:
    """A merge writes a name as an other name in the open: not for somebody whose contact is private."""
    for entity in entities:
        contact = contact_of(session, entity)
        if contact is not None and is_sealed(session, contact):
            raise Conflict("Their contact is private, so its other names stay sealed. Make it ordinary to merge.")
        _refuse_shut(session, entity, contact)


# ---- the match, once kept ----------------------------------------------------------------------------------------


def match_soon(session: Session, entity: Entity) -> None:
    """The notes already written are matched to this person once the save that asked is kept."""
    session.info.setdefault(_TO_MATCH, set()).add(entity.id)


@event.listens_for(Session, "after_commit")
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


@event.listens_for(Session, "after_rollback")
def _forget_match(session: Session) -> None:
    session.info.pop(_TO_MATCH, None)
