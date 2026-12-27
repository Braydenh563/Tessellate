"""Contacts (L-general-747): the contact book's rows, its interaction log and the notes an interaction links.
See `repo/__init__.py` for the rules every repository keeps.

**The stored form of a person entity.** A contact points at the person entity the notes name (`entity_id`), made
when no entity has the name yet, so extraction finding the name in a later note lands on the same entity and the
entity page opens the contact. A private contact, or one in a private space, never writes its name into the
entity table (nothing seals that table): it links an entity only when the notes already named one.

**Private notes rules.** A private or binned note lends nothing: it is left out of an interaction's linked notes and
of "Named in" (the same rule as `goal_notes` and the entity page), and a private contact's words are sealed with the
vault key, readable only while it is open. Contacts are not in the search index: a phone number or an address is
found by the Contacts tab's own filter, so no copy of it lives outside its sealed row (the general plan's
decision on contacts).

**Other names** ("Also called") are `repo/other_names.py`'s: on the person entity, or in the sealed row of a private
contact, where they are kept beside its details and never listed as one.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from datetime import datetime

from sqlalchemy import delete as sa_delete, or_
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    ContactRelation,
    Contact,
    ContactInteraction,
    ContactNote,
    Entity,
    EntityMention,
    Entry,
    Reminder,
    seal_row,
    unseal_row,
)
from tessellate.core import backup_tidy, birthday as dates, database
from tessellate.entry import people_names as said
from tessellate.entry import meetings, name_sources, names_let_go, private_space, properties
from tessellate.entry.manager_text import bare_line, join_blocks
from tessellate.entry.name_matching import let_go_of_matches
from tessellate.repo import Conflict, Invalid, NotFound, content, other_names
from tessellate.repo.other_names import LOCKED

#: The kinds of contact detail, each with the link it opens (the frontend's `CONTACT_DETAIL_KINDS`).
DETAIL_KINDS = ("phone", "email", "address", "link")
MAX_DETAILS = 30
MAX_FIELDS = 40
MAX_NOTES_PER_INTERACTION = 20
#: Rows on a contact's page: the newest interactions and events, and the notes naming them.
PAGE_INTERACTIONS = 200
PAGE_EVENTS = 20
PAGE_NAMED_IN = 30
#: Reminders read when looking for the events a contact is named in.
EVENT_SCAN = 2000
NOT_FOUND = "That contact could not be found."


def _now() -> datetime:
    """Read through the module so a pinned clock reaches a lazily loaded route."""
    return database.utcnow()


def _json_list(stored: str | None) -> list:
    try:
        value = json.loads(stored or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def _line(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def clean_details(raw: object) -> list[dict]:
    """`{kind, label, value}` rows: a known kind, a value, at most `MAX_DETAILS`."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise Invalid("Contact details must be a list.")
    rows = []
    for item in raw[: MAX_DETAILS + 1]:
        if not isinstance(item, dict):
            raise Invalid("Each contact detail needs a kind and a value.")
        kind = str(item.get("kind") or "").strip().lower()
        if kind not in DETAIL_KINDS:
            raise Invalid("A contact detail is a phone, an email, an address or a link.")
        value = str(item.get("value") or "").strip()[:500] if kind == "address" else _line(item.get("value"), 500)
        if value:
            rows.append({"kind": kind, "label": _line(item.get("label"), 60), "value": value})
    if len(rows) > MAX_DETAILS:
        raise Invalid(f"A contact keeps at most {MAX_DETAILS} details.")
    return rows


def clean_fields(raw: object) -> list[dict]:
    """`{label, value}` rows a person names themselves (a birthday, a company, how you met)."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise Invalid("Fields must be a list.")
    rows = []
    for item in raw[: MAX_FIELDS + 1]:
        if not isinstance(item, dict):
            raise Invalid("Each field needs a label and a value.")
        label, value = _line(item.get("label"), 80), str(item.get("value") or "").strip()[:2000]
        if label or value:
            if not label:
                raise Invalid("A field needs a label.")
            rows.append({"label": label, "value": value})
    if len(rows) > MAX_FIELDS:
        raise Invalid(f"A contact keeps at most {MAX_FIELDS} fields.")
    return rows


def _birthday(said_as: object) -> str:
    """A birthday as stored, "" to have none; words that are no date are refused."""
    text = str(said_as or "").strip()
    if text and not (found := dates.parse(text)):
        raise Invalid("A birthday is a day, such as 28 December.")
    return found if text else ""


def _clean_name(name: object) -> str:
    cleaned = _line(name, 200)
    if not cleaned:
        raise Invalid("A contact needs a name.")
    return cleaned


def _space_private(session: Session, workspace_id: str | None) -> bool:
    return private_space.is_private_space(session, workspace_id or session.info.get("workspace_id") or "default")


def _vault_open() -> bool:
    from tessellate.core import vault

    return vault.key() is not None


# ---- the entity a contact is the record of ------------------------------------------------------------------


def _match(session: Session, contact: Contact, entity: Entity) -> None:
    """The notes that say the contact's name become mentions of its person, model or none; never for a private one."""
    if not contact.is_private and not _space_private(session, contact.workspace_id):
        other_names.match_soon(session, entity)


def _name_settled(session: Session, contact: Contact, name: str) -> None:
    """A contact pointing at nobody has come to `name`, or gone from it."""
    if contact.entity_id is None and not other_names.is_sealed(session, contact):
        _settle(session, name)


def _settle(session: Session, name: str) -> None:
    """Who has the name is matched by it only while they alone do."""
    session.flush()
    entity = said.holder(session, name)
    if entity is not None:
        let_go_of_matches(session, entity, unsaid_only=True)
        other_names.match_soon(session, entity)


def _leave_own(session: Session, contact: Contact) -> None:
    """The contact is to be the record of somebody else, or of nobody: the person it made goes if nothing else uses it."""
    made = session.get(Entity, contact.made_entity_id) if contact.made_entity_id is not None else None
    others = other_names.used_by_others(session, contact)
    contact.entity_id, was = None, contact.entity_id
    contact.made_entity_id = None
    session.flush()
    if made is None or made.id != was or others:  # somebody else's too: their mentions are not this contact's to take
        return
    if (heir := other_names.heir(session, contact)) is not None:
        link_by_name(session, heir)
        return
    let_go_of_matches(session, made)
    names_let_go.let_go(session, [made.id])


def _link_to(session: Session, contact: Contact, entity_id: int) -> None:
    """Point the contact at the entity asked for."""
    entity = said.survivor(session, session.get(Entity, entity_id))
    if entity is None:
        raise NotFound("That name could not be found.")
    held = for_entity_ids(session, [entity.id])
    if held and held.get(entity.id) not in (None, contact.id):
        raise Conflict("That name already has a contact.")
    if contact.entity_id == entity.id:
        contact.made_entity_id = None
    else:
        _leave_own(session, contact)
    contact.entity_id = entity.id
    if entity.kind is None:
        entity.kind = "person"
    _match(session, contact, entity)


def _relink(session: Session, contact: Contact, entity_id: int | None) -> None:
    """Point the contact at the entity asked for, or at nobody."""
    if entity_id is not None:
        _link_to(session, contact, int(entity_id))
        return
    _leave_own(session, contact)


def link_by_name(session: Session, contact: Contact) -> None:
    """Point the contact at its person: the one the notes call it, else a new person entity, unless the
    contact is private (a private name is never copied out of its sealed row)."""
    entity = said.holder(session, contact.name)
    if entity is not None and entity.id not in for_entity_ids(session, [entity.id]):
        contact.entity_id = entity.id
        _match(session, contact, entity)
        return
    if entity is None and not contact.is_private and not _space_private(session, contact.workspace_id):
        made = Entity(name=contact.name, kind="person", model="local", made_by=contact.id)
        session.add(made)
        session.flush()
        contact.entity_id = contact.made_entity_id = made.id
        _match(session, contact, made)
        return
    _name_settled(session, contact, contact.name)


def relink_own_entity(session: Session, contact: Contact) -> None:
    """Readable again: the person sealing took back is linked (or made) once more, and the notes are matched to them."""
    if other_names.is_sealed(session, contact):
        return
    if contact.entity_id is None and contact.made_entity_id is not None:
        if other_names.take_back(session, contact):
            _settle(session, contact.name)
            return
        contact.made_entity_id = None
        link_by_name(session, contact)
    elif contact.entity_id is not None:
        entity = said.survivor(session, session.get(Entity, contact.entity_id))
        if entity is not None:
            if not entity.name:
                other_names.name_again(session, contact, entity)
            _match(session, contact, entity)
    else:
        _name_settled(session, contact, contact.name)


private_space.RELINK_CONTACT = relink_own_entity


def for_entity_ids(session: Session, entity_ids: list[int]) -> dict[int, int]:
    """`{entity id: contact id}` for each entity a contact records, through merges (a contact made for
    "Sam" still opens from "Sam Lee" after the two were merged)."""
    if not entity_ids:
        return {}
    chain = other_names.merged_into(session, entity_ids)
    readable = select(Contact.entity_id, Contact.id).where(Contact.entity_id.in_(list(chain)))
    if not _vault_open():  # a row with no name: whose it is shows nowhere, and it holds no person from another
        readable = readable.where(Contact.is_private.is_(False))
    return {chain[entity_id]: contact_id for entity_id, contact_id in session.execute(readable).all()}


# ---- reads -----------------------------------------------------------------------------------------------------


def find(session: Session, contact_id: int) -> Contact | None:
    contact = session.get(Contact, contact_id)
    #: One already read in this session is answered from memory, past the bin's filter.
    return contact if contact is not None and contact.deleted_at is None else None


def get(session: Session, contact_id: int) -> Contact:
    contact = find(session, contact_id)
    if contact is None:
        raise NotFound(content.said_gone(session, "contact", contact_id, NOT_FOUND))
    return contact


def known_fields(session: Session, contact_id: int) -> list[dict]:
    """The lines written about one contact ("Allergy", "Nuts"); none for a locked one."""
    contact = session.get(Contact, contact_id)
    return [] if contact is None or _sealed_unreadable(contact) else _json_list(contact.fields)


def _sealed_unreadable(contact: Contact) -> bool:
    """A private contact while the key is not loaded: its name reads as the placeholder."""
    return bool(contact.is_private) and not _vault_open()


def row(contact: Contact, counts: dict | None = None, also_called: list[str] | None = None) -> dict:
    """A contact as a list shows it: name and other names, its first lines, the first detail, the log's size and last day."""
    count, last = (counts or {}).get(contact.id, (0, None))
    details = other_names.plain_details(contact)
    return {
        "id": contact.id,
        "name": contact.name,
        "also_called": also_called or [],
        "entity_id": None if _sealed_unreadable(contact) else contact.entity_id,
        "description": _line(contact.description, 160),
        "first_detail": details[0] if details else None,
        "interactions": count,
        "last_at": last.isoformat() if last else None,
        "is_private": bool(contact.is_private),
        "locked": _sealed_unreadable(contact),
        "updated_at": contact.updated_at.isoformat() if contact.updated_at else None,
    }


def _log_counts(session: Session, ids: list[int]) -> dict[int, tuple[int, datetime | None]]:
    if not ids:
        return {}
    rows = session.execute(
        select(ContactInteraction.contact_id, func.count(ContactInteraction.id), func.max(ContactInteraction.at))
        .where(ContactInteraction.contact_id.in_(ids))
        .group_by(ContactInteraction.contact_id)
    ).all()
    return {contact_id: (count, last) for contact_id, count, last in rows}


def kept_lists(contact: Contact) -> tuple[list[dict], list[dict]]:
    """A contact's details and fields, for reading many at once without a page of each."""
    return _json_list(contact.details), _json_list(contact.fields)


def everyone(session: Session) -> list[tuple[Contact, Entity | None]]:
    """Every contact in the space with the entity it records (the one it was merged into)."""
    contacts = list(session.scalars(select(Contact)))
    #: Held while the chains are walked, so each is read from the session and not by a query of its own.
    entities = {e.id: e for e in session.scalars(select(Entity).where(Entity.id.in_(select(Contact.entity_id))))}
    return [(c, None if _sealed_unreadable(c) else said.survivor(session, entities.get(c.entity_id))) for c in contacts]


#: What people write between the digits of a phone number, on one line.
_DIGIT_GAPS = re.compile(r"(?<=\d)[ ().\-]+(?=\d)")
#: A search that is a number and nothing else (`_holds` asks for three digits of it).
_NUMBER = re.compile(r"\+?[\d ().\-]+")


def _holds(needle: str) -> Callable[[str], bool]:
    """Whether a contact's words hold `needle`. A number is also matched on its digits alone, so 0499888777 finds
    "0499 888 777" and the other way about."""
    digits = re.sub(r"[ ().\-]", "", needle)
    number = len(digits) > 2 and _NUMBER.fullmatch(needle)
    return lambda hay: needle in hay or bool(number and digits in _DIGIT_GAPS.sub("", hay))


def listing(session: Session, query: str = "", sort: str = "az") -> list[dict]:
    """Every contact in the space, by name ("za" reversed, "recent": last logged first, never logged last); `query` keeps those whose name, description, details or fields
    hold it (read after decryption, so a private contact is found while the app is unlocked)."""
    contacts = list(session.scalars(select(Contact)))
    counts = _log_counts(session, [c.id for c in contacts])
    names = other_names.of_contacts(session, contacts)
    needle = query.strip().casefold()
    holds = _holds(needle)
    rows = []
    for contact in contacts:
        also = names.get(contact.id, [])
        if needle:
            hay = "\n".join((contact.name or "", *also, contact.description or "", contact.details or "", contact.fields or "")).casefold()
            if not holds(hay):
                continue
        rows.append(row(contact, counts, also))
    rows.sort(key=lambda r: (r["name"] or "").casefold(), reverse=sort == "za")
    if sort == "recent":
        rows.sort(key=lambda r: r["last_at"] or "", reverse=True)
    return rows


def _visible_notes(session: Session, ids: set[int]) -> dict[int, Entry]:
    """The notes of `ids` a list may name: not private, not in the bin (the private notes rule)."""
    if not ids:
        return {}
    rows = session.scalars(select(Entry).where(Entry.id.in_(ids), Entry.is_private.is_(False), Entry.is_deleted.is_(False)))
    return {entry.id: entry for entry in rows}


def visible_notes(session: Session, ids: set[int]) -> list[Entry]:
    return sorted(_visible_notes(session, ids).values(), key=lambda e: e.created_at, reverse=True)


def title_of(entry: Entry) -> str:
    """The name every row of a contact's page gives a note."""
    from tessellate.ai.study import note_title  # the one name reader, outside the composer boundary

    return note_title(entry.content or "", size=80)


#: As much of a note as three lines of the page hold (L-general-6554), and how much of it leads up to the name.
PASSAGE_CHARS, PASSAGE_LEAD = 220, 80


def _passage(entry: Entry, names: set[str]) -> str:
    """The words around the first place the note names them; "" when its title already says all of it."""
    #: Without the property block, and past the title line: the row's link already says it.
    raw = properties.strip(entry.content or "").lstrip()
    #: Only a window round the name is cleaned of marks: whole long notes, thirty of them, took 80ms.
    #: The name as a word: "Al" is not found in "Also".
    named = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, names)) or '(?!)'})(?!\w)", re.I)
    hit = named.search(raw)
    first = hit.start() if hit else 0
    opens = max(0, first - 2 * PASSAGE_CHARS)
    closes = first + 3 * PASSAGE_CHARS
    #: A heading is the note's scaffolding, unless it is the line that names them.
    words = join_blocks(raw[opens:closes], lambda line: "" if line.startswith("#") and not named.search(line) else bare_line(line))
    if not opens:
        words = words.removeprefix(title_of(entry)).lstrip(" .:·")
    hit = named.search(words)
    start = max(0, (hit.start() if hit else 0) - PASSAGE_LEAD)
    cut = words[start : start + PASSAGE_CHARS]
    more = closes < len(raw) or start + PASSAGE_CHARS < len(words)
    return ("…" if start or opens else "") + cut.strip() + ("…" if more else "")


def _interactions(session: Session, contact: Contact) -> list[dict]:
    log = list(
        session.scalars(
            select(ContactInteraction)
            .where(ContactInteraction.contact_id == contact.id)
            .order_by(ContactInteraction.at.desc(), ContactInteraction.id.desc())
            .limit(PAGE_INTERACTIONS)
        )
    )
    links: dict[int, list[int]] = {}
    if log:
        for interaction_id, entry_id in session.execute(
            select(ContactNote.interaction_id, ContactNote.entry_id)
            .where(ContactNote.interaction_id.in_([i.id for i in log]))
            .order_by(ContactNote.id)
        ):
            links.setdefault(interaction_id, []).append(entry_id)
    notes = _visible_notes(session, {e for ids in links.values() for e in ids})
    return [
        {
            "id": item.id,
            "at": item.at.isoformat(),
            "text": item.text,
            "notes": [{"id": n, "title": title_of(notes[n])} for n in links.get(item.id, []) if n in notes],
        }
        for item in log
    ]


def note_ids_naming(session: Session, entity_id: int) -> list[int]:
    """The notes that name an entity, or one merged into it."""
    chain = list(other_names.merged_into(session, [entity_id]))
    return list(session.scalars(select(EntityMention.entry_id).where(EntityMention.entity_id.in_(chain))))


def _named_in(session: Session, contact: Contact, also: Iterable[int]) -> list[dict]:
    """The notes that name its person, newest first (the entity's mentions and `also`, visible notes only)."""
    ids = {*also, *(note_ids_naming(session, contact.entity_id) if contact.entity_id is not None else [])}
    notes = visible_notes(session, ids)
    names = _names(session, contact)
    return [
        {"id": n.id, "title": title_of(n), "at": n.created_at.isoformat() if n.created_at else None, "held": held_at(n), "passage": _passage(n, names)}
        for n in notes[:PAGE_NAMED_IN]
    ]


def held_at(entry: Entry) -> str:
    """The day (and time, where it has one) a meeting's note is about, on the person's own clock, as ISO; "" for any
    other note, whose day is when it was written."""
    text = entry.content or ""
    said_as = meetings.meeting_date(text).strip() if meetings.is_meeting(text) else ""
    try:
        when = datetime.fromisoformat(said_as)
    except ValueError:
        return ""
    return said_as if len(said_as) <= 10 else when.replace(tzinfo=None).isoformat(timespec="minutes")


def _names(session: Session, contact: Contact) -> set[str]:
    """The contact's name and its person's other names, folded: what an event's people are matched on."""
    return {said.folded(name) for name in (contact.name, *other_names.of_contact(session, contact))}


def _event(r: Reminder) -> dict:
    return {
        "id": r.id,
        "text": r.text,
        "kind": r.kind,
        "due_at": r.due_at.isoformat(),
        "end_at": r.end_at.isoformat() if r.end_at else None,
        "location": r.location or "",
        "done": bool(r.done),
    }


def people_events(session: Session) -> list[tuple[Reminder, set[str]]]:
    """Reminders and events with people named on them, newest first, each with those names folded; one on a
    private or binned note is left out, as a page leaves the note out."""
    rows = session.scalars(select(Reminder).where(Reminder.people != "[]").order_by(Reminder.due_at.desc()).limit(EVENT_SCAN))
    named = [(r, {said.folded(str(p)) for p in _json_list(r.people)}) for r in rows]
    shown = _visible_notes(session, {r.entry_id for r, _ in named if r.entry_id is not None})
    return [(r, who) for r, who in named if r.entry_id is None or r.entry_id in shown]


def events_with(session: Session, contact: Contact) -> list[Reminder]:
    """The events whose people include the contact's name (TIMELINE_PLAN, L-timeline-23), newest first."""
    if _sealed_unreadable(contact):
        return []
    names = _names(session, contact)
    return [r for r, who in people_events(session) if who & names]


def mentions(session: Session, found: list[tuple[Contact, Entity | None]]) -> dict[int, dict[int, datetime]]:
    """`{contact id: {note id: when written}}`: the visible notes that name each contact's person, merges included."""
    by_root = {entity.id: contact.id for contact, entity in found if entity is not None}
    if not by_root:
        return {}
    chain = other_names.merged_into(session, list(by_root))
    rows = session.execute(
        select(EntityMention.entity_id, Entry.id, Entry.created_at)
        .join(Entry, Entry.id == EntityMention.entry_id)
        .where(EntityMention.entity_id.in_(list(chain)), Entry.is_private.is_(False), Entry.is_deleted.is_(False))
    )
    out: dict[int, dict[int, datetime]] = {}
    for entity_id, entry_id, at in rows:
        out.setdefault(by_root[chain[entity_id]], {})[entry_id] = at
    return out


def page(session: Session, contact: Contact, also: Iterable[int] = ()) -> dict:
    """A contact's whole record: its details and fields, its log with each line's notes, the notes that name its
    person (and `also`, those whose text mentions it) and the events it is in."""
    out = row(contact, _log_counts(session, [contact.id]), other_names.of_contact(session, contact))
    locked = out["locked"]
    out.update(
        {
            "description": "" if locked else contact.description or "",
            "details": [] if locked else other_names.plain_details(contact),
            "fields": [] if locked else _json_list(contact.fields),
            "birthday": "" if locked else dates.of(contact.birthday, _json_list(contact.fields)),
            "log": [] if locked else _interactions(session, contact),
            "named_in": [] if locked else _named_in(session, contact, also),
            "events": [_event(r) for r in events_with(session, contact)[:PAGE_EVENTS]],
            "entity_name": None,
            "offered_names": [],
            "created_at": contact.created_at.isoformat() if contact.created_at else None,
        }
    )
    if contact.entity_id is not None and not locked:
        entity = session.get(Entity, contact.entity_id)
        out["entity_name"] = entity.name if entity is not None else None
        out["offered_names"] = [] if locked else other_names.offered(session, said.survivor(session, entity), out["also_called"])
    return out


# ---- writes ----------------------------------------------------------------------------------------------------


def _refuse_locked(contact: Contact) -> None:
    if (contact.is_private or _space_private_cached(contact)) and not _vault_open():
        raise Conflict(LOCKED)


def _space_private_cached(contact: Contact) -> bool:
    from sqlalchemy.orm import object_session

    session = object_session(contact)
    return bool(session) and _space_private(session, contact.workspace_id)


def added_alone(session: Session, contact: Contact) -> bool:
    """Whether no other contact here was added in that very moment, as two of one import can be on a coarse clock."""
    twin = select(Contact.id).where(Contact.created_at == contact.created_at, Contact.id != contact.id)
    return session.scalar(twin.limit(1)) is None


def create(
    session: Session,
    *,
    name: str,
    description: str = "",
    details: list | None = None,
    fields: list | None = None,
    birthday: str = "",
    entity_id: int | None = None,
    is_private: bool = False,
) -> Contact:
    contact = Contact(
        name=_clean_name(name),
        description=str(description or "").strip()[:20_000],
        details=json.dumps(clean_details(details)),
        fields=json.dumps(clean_fields(fields)),
        birthday=_birthday(birthday),
        is_private=bool(is_private),
    )
    if (contact.is_private or _space_private(session, None)) and not _vault_open():
        raise Conflict(LOCKED)
    session.add(contact)
    session.flush()
    if entity_id is None:
        link_by_name(session, contact)
    else:
        _link_to(session, contact, entity_id)
    session.flush()
    _log(session, "created", contact)
    return contact


def put_back(session: Session, contact: Contact) -> Contact:
    """A contact out of a backup, made again: linked to the person the notes name now, as a new one is."""
    session.add(contact)
    session.flush()
    link_by_name(session, contact)
    session.flush()
    _log(session, "restored", contact)
    return contact


def _write_sent(contact: Contact, changes: dict) -> None:
    """The contact's own words and birthday, each only when it was sent."""
    if "name" in changes:
        contact.name = _clean_name(changes["name"])
    if "description" in changes:
        contact.description = str(changes["description"] or "").strip()[:20_000]
    if "details" in changes:
        other_names.keep_beside(contact, clean_details(changes["details"]))
    if "fields" in changes:
        contact.fields = json.dumps(clean_fields(changes["fields"]))
    if "birthday" in changes:
        contact.birthday = _birthday(changes["birthday"])


def update(session: Session, contact: Contact, changes: dict) -> Contact:
    """Change the fields sent (name, description, details, fields, birthday, entity_id); others stay."""
    _refuse_locked(contact)
    _write_sent(contact, changes)
    if "entity_id" in changes:
        _relink(session, contact, changes["entity_id"])
    contact.updated_at = _now()
    session.flush()
    _log(session, "edited", contact)
    return contact


def keep_names(session: Session, contact: Contact, old: str) -> None:
    """After a rename the notes' person answers to both names (never written for a private contact)."""
    if _rename_undone(session, contact, old):
        return
    #: One that pointed at nobody had a name somebody else has: that stays theirs alone.
    theirs = contact.entity_id is None and said.holder(session, old) is not None
    if contact.entity_id is None:
        _name_settled(session, contact, old)
        link_by_name(session, contact)
    entity = session.get(Entity, contact.entity_id) if contact.entity_id is not None else None
    if entity is not None:
        _keep_both(session, contact, entity, old, theirs)
        session.flush()


def _keep_both(session: Session, contact: Contact, entity: Entity, old: str, theirs: bool) -> None:
    renamed = {"contact": contact.id, "was": said.folded(old)}
    if theirs and entity.made_by == contact.id:  # made for the new name: they go with it
        name_sources.put(entity, contact.name, renamed)
    held = {entity.name.casefold(), *(str(a).casefold() for a in entity.aliases or [])}
    #: The new name stays another person's where the notes already gave it to one.
    new = [name for name in (old, contact.name) if name.casefold() not in held and ((name == old and not theirs) or said.holder(session, name) is None)]
    if new:
        entity.aliases = [*(entity.aliases or []), *new]
        for name in new:
            name_sources.put(entity, name, renamed if name == contact.name else {"contact": contact.id})
        _match(session, contact, entity)


def _rename_undone(session: Session, contact: Contact, old: str) -> bool:
    """A contact has back the name it had before `old`: what only that rename brought goes again, matches and all."""
    entity = said.survivor(session, session.get(Entity, contact.entity_id)) if contact.entity_id is not None else None
    if entity is None or name_sources.of(entity, old) != {"contact": contact.id, "was": said.folded(contact.name)}:
        return False
    if any(said.folded(alias) == said.folded(old) for alias in entity.aliases or []):
        other_names.drop(session, entity, old)
        _match(session, contact, entity)
    elif entity.aliases or said.folded(entity.name) != said.folded(old):
        return False  # they have been given names of their own since
    else:
        _leave_own(session, contact)
        link_by_name(session, contact)
    session.flush()
    return True


def set_private(session: Session, contact: Contact, private: bool) -> Contact:
    """Seal its words (and its log's) with the vault key, or write them back plain. Needs the key either way;
    a contact in a private space stays sealed with the space."""
    if not _vault_open():
        raise Conflict(LOCKED)
    if not private and _space_private(session, contact.workspace_id):

        raise Conflict(private_space.MOVE_OUT_TO_SHARE)
    if bool(contact.is_private) == bool(private):
        return contact
    if private:
        backup_tidy.owe_scrub(session.connection())
    if private and not _space_private(session, contact.workspace_id):
        other_names.seal(session, contact)
    contact.is_private = bool(private)
    log = list(session.scalars(select(ContactInteraction).where(ContactInteraction.contact_id == contact.id)))
    for item in (contact, *log):
        if private:
            seal_row(item, every_column=True)
        else:
            unseal_row(item)
    if not private:
        relink_own_entity(session, contact)
        other_names.unseal(session, contact)
    contact.updated_at = _now()
    session.flush()
    _log(session, "edited", contact, "private" if private else "ordinary")
    return contact


def delete(session: Session, contact: Contact, unmade: bool = False) -> None:
    """To the recycle bin with its log and its links. `unmade` (the Undo of making one) leaves nothing, in the bin either."""
    if unmade:
        remove(session, contact, unmade=True)
        return
    contact.deleted_at = _now()
    _log(session, "deleted", contact)
    session.flush()
    other_names.hand_on(session, contact)
    _name_settled(session, contact, contact.name)


def restore(session: Session, contact: Contact) -> None:
    """Out of the bin, on the person it was the record of, unless another contact has been made for them since."""
    if contact.entity_id is not None:
        entity = said.survivor(session, session.get(Entity, contact.entity_id))
        if entity is None or for_entity_ids(session, [entity.id]).get(entity.id) not in (None, contact.id):
            contact.entity_id = contact.made_entity_id = None
    contact.deleted_at = None
    _log(session, "restored", contact)
    session.flush()
    relink_own_entity(session, contact)  # what went from its person while it was in the bin
    other_names.unseal(session, contact)


content.CONTACTS.own_restore = restore


def purge(session: Session, contact: Contact) -> None:
    """For good; only one in the bin. The person entity and the notes stay."""
    if contact.deleted_at is None:
        raise Conflict("Only a contact in the bin can be deleted for good.")
    remove(session, contact, "purged")


def remove(session: Session, contact: Contact, action: str = "deleted", unmade: bool = False) -> None:
    """For good, with its log: what a purge, a join and the Undo of making one do."""
    ids = list(session.scalars(select(ContactInteraction.id).where(ContactInteraction.contact_id == contact.id)))
    if ids:
        session.execute(sa_delete(ContactNote).where(ContactNote.interaction_id.in_(ids)))
        session.execute(sa_delete(ContactInteraction).where(ContactInteraction.id.in_(ids)))
    session.execute(sa_delete(ContactRelation).where(or_(ContactRelation.contact_id == contact.id, ContactRelation.other_id == contact.id)))
    _log(session, action, contact)
    other_names.hand_on(session, contact)
    entity = session.get(Entity, contact.entity_id) if contact.entity_id is not None else None
    if unmade and entity is not None and contact.made_entity_id == entity.id and not other_names.used_by_others(session, contact):
        let_go_of_matches(session, entity)
    name, plain = contact.name, not other_names.is_sealed(session, contact)
    session.delete(contact)
    session.flush()
    if plain:
        _settle(session, name)
    if entity is not None and _nobodys(session, entity, unmade):
        session.delete(entity)
        session.flush()


def _nobodys(session: Session, entity: Entity, unmade: bool) -> bool:
    """Whether the person goes with the contact removed: a sealed one's, with no name in the row and nobody to give it
    back. Undone, also one it made that no note names, so a contact made by mistake leaves nothing."""
    if not entity.name:
        return not other_names.contact_ids(session, entity)
    if not unmade or entity.model != "local" or note_ids_naming(session, entity.id) or other_names.contact_ids(session, entity):
        return False
    return len(other_names.merged_into(session, [entity.id])) == 1


def _clean_note_ids(session: Session, raw: object) -> list[int]:
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(isinstance(i, int) for i in raw):
        raise Invalid("Linked notes are a list of note ids.")
    ids = list(dict.fromkeys(raw))[: MAX_NOTES_PER_INTERACTION + 1]
    if len(ids) > MAX_NOTES_PER_INTERACTION:
        raise Invalid(f"An interaction links at most {MAX_NOTES_PER_INTERACTION} notes.")
    found = set(session.scalars(select(Entry.id).where(Entry.id.in_(ids), Entry.is_deleted.is_(False)))) if ids else set()
    if set(ids) - found:
        raise NotFound("That note could not be found.")
    return ids


def _interaction(session: Session, contact: Contact, interaction_id: int) -> ContactInteraction:
    item = session.get(ContactInteraction, interaction_id)
    if item is None or item.contact_id != contact.id:
        raise NotFound("That interaction could not be found.")
    return item


def _set_notes(session: Session, item: ContactInteraction, note_ids: list[int]) -> None:
    session.execute(sa_delete(ContactNote).where(ContactNote.interaction_id == item.id))
    for entry_id in note_ids:
        session.add(ContactNote(interaction_id=item.id, entry_id=entry_id))


def _text(raw: object) -> str:
    text = str(raw or "").strip()[:10_000]
    if not text:
        raise Invalid("Say what happened.")
    return text


def add_interaction(session: Session, contact: Contact, *, at: datetime | None, text: str, note_ids: list | None = None) -> ContactInteraction:
    _refuse_locked(contact)
    ids = _clean_note_ids(session, note_ids)
    item = ContactInteraction(contact_id=contact.id, at=at or _now(), text=_text(text))
    session.add(item)
    session.flush()
    _set_notes(session, item, ids)
    contact.updated_at = _now()
    session.flush()
    return item


def update_interaction(session: Session, contact: Contact, interaction_id: int, changes: dict) -> ContactInteraction:
    _refuse_locked(contact)
    item = _interaction(session, contact, interaction_id)
    if "text" in changes:
        item.text = _text(changes["text"])
    if changes.get("at") is not None:
        item.at = changes["at"]
    if "note_ids" in changes:
        _set_notes(session, item, _clean_note_ids(session, changes["note_ids"]))
    contact.updated_at = _now()
    session.flush()
    return item


def remove_interaction(session: Session, contact: Contact, interaction_id: int) -> None:
    item = _interaction(session, contact, interaction_id)
    session.execute(sa_delete(ContactNote).where(ContactNote.interaction_id == item.id))
    session.delete(item)
    contact.updated_at = _now()
    session.flush()


def link_note(session: Session, contact: Contact, interaction_id: int, entry_id: int) -> bool:
    """Add one note to an interaction; False when it was there already."""
    _refuse_locked(contact)
    item = _interaction(session, contact, interaction_id)
    _clean_note_ids(session, [entry_id])
    have = list(session.scalars(select(ContactNote.entry_id).where(ContactNote.interaction_id == item.id)))
    if entry_id in have:
        return False
    if len(have) >= MAX_NOTES_PER_INTERACTION:
        raise Invalid(f"An interaction links at most {MAX_NOTES_PER_INTERACTION} notes.")
    session.add(ContactNote(interaction_id=item.id, entry_id=entry_id))
    session.flush()
    return True


def unlink_note(session: Session, contact: Contact, interaction_id: int, entry_id: int) -> bool:
    item = _interaction(session, contact, interaction_id)
    gone = session.execute(
        sa_delete(ContactNote).where(ContactNote.interaction_id == item.id, ContactNote.entry_id == entry_id)
    ).rowcount
    if gone:
        contact.updated_at = _now()
    session.flush()
    return bool(gone)


def _log(session: Session, action: str, contact: Contact, detail: str | None = None) -> None:
    """The activity log names the contact by id only: its name may be sealed, and the log is not."""
    from tessellate.entry.manager import log_action

    log_action(session, action, "contact", contact.id, detail)


def count(session: Session) -> int:
    return session.scalar(select(func.count(Contact.id))) or 0
