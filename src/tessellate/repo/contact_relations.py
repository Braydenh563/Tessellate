"""Links between two contacts, set by hand (L-general-6352): the one door for reading and changing them.

A row says "`other_id` is `contact_id`'s `kind`". Read from the other end it is the kind's opposite, so one row
serves both pages. Both ends are read through `contacts.find`, so a binned contact or one in another space is not
there; a private one is named only on a private contact's own page, while it is unlocked."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import Contact, ContactRelation
from tessellate.entry.bin import including_binned
from tessellate.repo import Conflict, Invalid, NotFound, contacts, other_names

#: kind -> (its word, the kind the other end reads, how the pair is said).
KINDS: dict[str, tuple[str, str, str]] = {
    "partner": ("Partner", "partner", "Partners"),
    "parent": ("Parent", "child", "Parent and child"),
    "child": ("Child", "parent", "Parent and child"),
    "sibling": ("Sibling", "sibling", "Siblings"),
    "relative": ("Relative", "relative", "Relatives"),
    "friend": ("Friend", "friend", "Friends"),
    "colleague": ("Colleague", "colleague", "Colleagues"),
    "manager": ("Manager", "report", "Manager and report"),
    "report": ("Report", "manager", "Manager and report"),
}


def kinds() -> list[dict]:
    return [{"kind": kind, "label": words[0]} for kind, words in KINDS.items()]


def of(session: Session, contact_id: int) -> list[ContactRelation]:
    ends = or_(ContactRelation.contact_id == contact_id, ContactRelation.other_id == contact_id)
    return list(session.scalars(select(ContactRelation).where(ends).order_by(ContactRelation.id)))


def read_from(row: ContactRelation, contact_id: int) -> tuple[int, str]:
    """(the other end, what it is to `contact_id`)."""
    if row.contact_id == contact_id:
        return row.other_id, row.kind
    return row.contact_id, KINDS[row.kind][1]


def listing(session: Session, contact: Contact) -> list[dict]:
    """A contact's page's rows, by name."""
    if other_names.is_sealed(session, contact) and contacts._sealed_unreadable(contact):  # noqa: SLF001
        return []
    out = []
    for row in of(session, contact.id):
        other_id, kind = read_from(row, contact.id)
        other = contacts.find(session, other_id)
        if other is None or (other.is_private and (not contact.is_private or contacts._sealed_unreadable(other))):  # noqa: SLF001
            continue
        out.append({"relation_id": row.id, "id": other.id, "name": other.name, "kind": kind, "label": KINDS[kind][0]})
    return sorted(out, key=lambda r: (r["name"].casefold(), r["id"]))


def open_pairs(session: Session, ids: set[int]) -> list[tuple[int, int, str]]:
    """(one, the other, how the pair is said) for each link between two of these contacts: the Graph's lines."""
    rows = session.scalars(select(ContactRelation).order_by(ContactRelation.id))
    return [(r.contact_id, r.other_id, KINDS[r.kind][2]) for r in rows if r.contact_id in ids and r.other_id in ids]


def between(session: Session, one: int, other: int) -> ContactRelation | None:
    """The link these two have, whichever way round it is kept."""
    forward = (ContactRelation.contact_id == one) & (ContactRelation.other_id == other)
    back = (ContactRelation.contact_id == other) & (ContactRelation.other_id == one)
    pair = or_(forward, back)
    return session.scalars(select(ContactRelation).where(pair)).first()


def link(session: Session, contact: Contact, other: Contact, kind: str) -> ContactRelation:
    if kind not in KINDS:
        raise Invalid("That is not a kind of link between two contacts.")
    if contact.id == other.id:
        raise Invalid("A contact can't be linked to itself.")
    if between(session, contact.id, other.id) is not None:
        raise Conflict("These two are already linked. Take that link off first.")
    row = ContactRelation(contact_id=contact.id, other_id=other.id, kind=kind)
    session.add(row)
    session.flush()
    contacts._log(session, "linked", contact)  # noqa: SLF001  # by id only, as every contact change is
    return row


def unlink(session: Session, contact: Contact, relation_id: int) -> None:
    row = session.get(ContactRelation, relation_id)
    if row is None or contact.id not in (row.contact_id, row.other_id):
        raise NotFound("That link is already gone.")
    session.delete(row)
    session.flush()
    contacts._log(session, "unlinked", contact)  # noqa: SLF001


def move(session: Session, old: int, new: int) -> list[list]:
    """A join's: `old`'s links become `new`'s, but one that would double or point at itself is dropped. What was
    there comes back as `[id, contact_id, other_id, kind]`, for the Undo."""
    was = []
    for row in of(session, old):
        was.append([row.id, row.contact_id, row.other_id, row.kind])
        other = read_from(row, old)[0]
        if other == new or between(session, new, other) is not None:
            session.delete(row)
        elif row.contact_id == old:
            row.contact_id = new
        else:
            row.other_id = new
        session.flush()
    return was


def put_back(session: Session, was: list[list], old: int, new: int) -> None:
    """A join's Undo: `old`'s links as `move` found them. A row is written only where `move` removed it (its id is
    gone) or it is still as `move` left it; anything else under that id is somebody's newer link and stays."""
    for relation_id, contact_id, other_id, kind in was:
        #: One in the bin is still there to be linked to: `contacts.find` would leave its link on the wrong contact.
        with including_binned(session):
            gone = session.get(Contact, contact_id) is None or session.get(Contact, other_id) is None
        if kind not in KINDS or gone:
            continue
        row = session.get(ContactRelation, relation_id)
        if row is None:
            if between(session, contact_id, other_id) is None:
                session.add(ContactRelation(id=relation_id, contact_id=contact_id, other_id=other_id, kind=kind))
        elif (row.contact_id, row.other_id, row.kind) == (new if contact_id == old else contact_id, new if other_id == old else other_id, kind):
            row.contact_id, row.other_id = contact_id, other_id
        session.flush()
