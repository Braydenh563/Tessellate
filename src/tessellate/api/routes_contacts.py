"""Contacts (L-general-747): `GET /contacts`, create, change, delete, privacy, and each contact's interaction log
with the notes a line links. The shape is `repo/contacts.py`'s; nothing here needs the AI. The Library's Contacts
tab and the contact sheet (`contacts.js`) read and write these rows; the entity page opens a contact by
`GET /entities/{id}`'s `contact`."""

from __future__ import annotations

from datetime import datetime

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import paging
from tessellate.api.schemas import WikiRenameIn
from tessellate.core.deps import get_session
from tessellate.entry import manager_private, people
from tessellate.entry.people_names import NAME_MAX
from tessellate.repo import contact_join, contacts, other_names

#: One page of the contacts list; the app's own list reads further pages until `X-Total-Count` is met.
CONTACTS_PAGE_SIZE = 500

router = APIRouter(prefix="/contacts", tags=["contacts"])


class DetailIn(BaseModel):
    kind: str = Field(max_length=16)
    label: str = Field(default="", max_length=60)
    value: str = Field(max_length=500)


class FieldIn(BaseModel):
    label: str = Field(max_length=80)
    value: str = Field(default="", max_length=2000)


class ContactCreate(BaseModel):
    name: str = Field(max_length=200)
    description: str = Field(default="", max_length=20_000)
    details: list[DetailIn] = Field(default_factory=list, max_length=contacts.MAX_DETAILS)
    fields: list[FieldIn] = Field(default_factory=list, max_length=contacts.MAX_FIELDS)
    entity_id: int | None = None
    is_private: bool = False
    #: Set with the contact, as its Undo puts them back; one already somebody's is kept for both.
    also_called: list[str] = Field(default_factory=list, max_length=other_names.MAX_NAMES)


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=20_000)
    details: list[DetailIn] | None = Field(default=None, max_length=contacts.MAX_DETAILS)
    fields: list[FieldIn] | None = Field(default=None, max_length=contacts.MAX_FIELDS)
    entity_id: int | None = None


class PrivacyIn(BaseModel):
    private: bool


class OtherNameIn(BaseModel):
    name: str = Field(max_length=NAME_MAX)
    #: Asked and answered: keep it although it is somebody else's name already.
    anyway: bool = False


class NamedIn(BaseModel):
    name: str = Field(max_length=NAME_MAX)
    but: int | None = None


class JoinIn(BaseModel):
    other_id: int


class InteractionIn(BaseModel):
    at: datetime | None = None
    text: str = Field(max_length=10_000)
    note_ids: list[int] = Field(default_factory=list, max_length=contacts.MAX_NOTES_PER_INTERACTION)


class InteractionUpdate(BaseModel):
    at: datetime | None = None
    text: str | None = Field(default=None, max_length=10_000)
    note_ids: list[int] | None = Field(default=None, max_length=contacts.MAX_NOTES_PER_INTERACTION)


@router.get("")
def list_contacts(
    response: Response,
    q: str = Query(default="", max_length=200),
    sort: Literal["az", "za", "recent"] = "az",
    limit: int = Query(default=CONTACTS_PAGE_SIZE, ge=1, le=CONTACTS_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """`{contacts, total}`: the contacts in the space by name (or `sort`), one page of them; `q` keeps those whose words hold it.
    `X-Total-Count` is how many match, so a caller that wants all of them pages until it has them."""
    offset = paging.start(cursor, offset)
    rows = contacts.listing(session, q, sort)
    response.headers["X-Total-Count"] = str(len(rows))
    paging.finish(response, offset, limit, len(rows))
    return {"contacts": rows[offset : offset + limit], "total": contacts.count(session)}


@router.post("", status_code=201)
def create_contact(body: ContactCreate, session: Session = Depends(get_session)) -> dict:
    contact = contacts.create(
        session,
        name=body.name,
        description=body.description,
        details=[d.model_dump() for d in body.details],
        fields=[f.model_dump() for f in body.fields],
        entity_id=body.entity_id,
        is_private=body.is_private,
    )
    people.adopt(session, contact)
    for name in body.also_called:
        other_names.add(session, name, contact=contact, anyway=True)
    session.commit()
    return people.page(session, contact)


@router.get("/people")
def list_people(limit: int = Query(2000, ge=1, le=10000), session: Session = Depends(get_session)) -> dict:
    """Who an `@` can mean: contacts, then the people the notes name; private contacts only by name, only while open."""
    return people.listing(session, limit)


@router.post("/named")
def contacts_named(body: NamedIn, session: Session = Depends(get_session)) -> dict:
    """The contacts that go by a name already (`but` left out), so the form can say so before a second one is kept.
    Reads only; the name is in the body, never the address (see `add_name`)."""
    return {"contacts": contact_join.named(session, body.name, body.but)}


@router.post("/{contact_id}/join")
def join_contact(contact_id: int, body: JoinIn, session: Session = Depends(get_session)) -> dict:
    """Bring another contact into this one. `joined` is what `/part` needs to undo it."""
    keep = contacts.get(session, contact_id)
    joined = contact_join.join(session, keep, contacts.get(session, body.other_id))
    session.commit()
    return {**people.page(session, keep), "joined": joined.model_dump(mode="json")}


@router.post("/{contact_id}/part")
def part_contact(contact_id: int, body: contact_join.Joined, session: Session = Depends(get_session)) -> dict:
    keep = contacts.get(session, contact_id)
    contact_join.part(session, keep, body)
    session.commit()
    return people.page(session, keep)


@router.get("/{contact_id}")
def get_contact(contact_id: int, session: Session = Depends(get_session)) -> dict:
    """The whole record: details, fields, the log with each line's notes, the notes naming it, its events."""
    return people.page(session, contacts.get(session, contact_id))


@router.patch("/{contact_id}")
def update_contact(contact_id: int, body: ContactUpdate, session: Session = Depends(get_session)) -> dict:
    changes = body.model_dump(exclude_unset=True)
    for key in ("details", "fields"):
        if changes.get(key) is None:
            changes.pop(key, None)
    contact = contacts.get(session, contact_id)
    old = contact.name
    contacts.update(session, contact, changes)
    renamed = people.renamed(session, contact, old)
    session.commit()
    return {**people.page(session, contact), "renamed_from": renamed}


@router.post("/{contact_id}/wiki-rename")
def contact_wiki_rename(contact_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    """Rewrite the `[[@old name]]` links that meant this contact as its name now; `preview` counts them instead.
    Undone by `POST /entries/wiki/undo`, as a renamed note's links are."""
    contact = contacts.get(session, contact_id)
    if body.preview:
        return people.offer(session, contact, body.old) or {"old": body.old, "new": f"@{contact.name}", "notes": 0, "documents": 0}
    done = people.rewrite(session, contact, body.old)
    if done is None:
        raise HTTPException(status_code=422, detail="A private contact's name is never written into other notes.")
    return done


@router.post("/{contact_id}/privacy")
def set_privacy(contact_id: int, body: PrivacyIn, session: Session = Depends(get_session)) -> dict:
    contact = contacts.set_private(session, contacts.get(session, contact_id), body.private)
    session.commit()
    if body.private:
        manager_private.scrub_private_leftovers(session)  # no plain name left in the file or its log
    return people.page(session, contact)


@router.post("/{contact_id}/names")
def add_name(contact_id: int, body: OtherNameIn, session: Session = Depends(get_session)) -> dict:
    """"Also called": 409 with `taken_by` when the name is somebody else's, until `anyway`. The name is in the body,
    never the address: a private contact's would be in a log."""
    contact = contacts.get(session, contact_id)
    done = other_names.add(session, body.name, contact=contact, anyway=body.anyway)
    session.commit()
    return {**contacts.page(session, contact), "undo_id": done["undo_id"]}


@router.post("/{contact_id}/names/remove")
def remove_name(contact_id: int, body: OtherNameIn, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    done = other_names.remove(session, body.name, contact=contact)
    session.commit()
    return {**contacts.page(session, contact), "undo_id": done["undo_id"]}


@router.delete("/{contact_id}")
def delete_contact(contact_id: int, unmade: bool = False, session: Session = Depends(get_session)) -> dict:
    """Deletes the contact and its log; the person entity and the notes stay. `unmade` (Undo of making one) takes the
    person it made too, where no note names them."""
    contacts.delete(session, contacts.get(session, contact_id), unmade=unmade)
    session.commit()
    return {"deleted": contact_id}


@router.post("/{contact_id}/interactions", status_code=201)
def add_interaction(contact_id: int, body: InteractionIn, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    contacts.add_interaction(session, contact, at=body.at, text=body.text, note_ids=body.note_ids)
    session.commit()
    return people.page(session, contact)


@router.patch("/{contact_id}/interactions/{interaction_id}")
def update_interaction(contact_id: int, interaction_id: int, body: InteractionUpdate, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("text") is None:
        changes.pop("text", None)
    if changes.get("note_ids") is None:
        changes.pop("note_ids", None)
    contacts.update_interaction(session, contact, interaction_id, changes)
    session.commit()
    return people.page(session, contact)


@router.delete("/{contact_id}/interactions/{interaction_id}")
def remove_interaction(contact_id: int, interaction_id: int, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    contacts.remove_interaction(session, contact, interaction_id)
    session.commit()
    return people.page(session, contact)


@router.post("/{contact_id}/interactions/{interaction_id}/notes/{entry_id}")
def link_note(contact_id: int, interaction_id: int, entry_id: int, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    contacts.link_note(session, contact, interaction_id, entry_id)
    session.commit()
    return people.page(session, contact)


@router.delete("/{contact_id}/interactions/{interaction_id}/notes/{entry_id}")
def unlink_note(contact_id: int, interaction_id: int, entry_id: int, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    contacts.unlink_note(session, contact, interaction_id, entry_id)
    session.commit()
    return people.page(session, contact)
