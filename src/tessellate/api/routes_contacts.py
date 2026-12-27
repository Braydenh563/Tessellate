"""Contacts (L-general-747): `GET /contacts`, create, change, delete, privacy, and each contact's interaction log
with the notes a line links. The shape is `repo/contacts.py`'s; nothing here needs the AI. The Library's Contacts
tab and the contact sheet (`contacts.js`) read and write these rows; the entity page opens a contact by
`GET /entities/{id}`'s `contact`."""

from __future__ import annotations

from datetime import date, datetime

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import bounds, contact_between, contact_brief, library_offers, paging
from tessellate.api.downloads import attachment_headers
from tessellate.entry.schemas import WikiRenameIn
from tessellate.core import textdecode, vcard
from tessellate.core.deps import get_session
from tessellate.entry import manager_private, people, points_kept
from tessellate.entry.people_names import NAME_MAX
from tessellate.entry import kept_bin
from tessellate.repo import address_book, contact_join, contact_relations, contacts, other_names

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
    birthday: str = Field(default="", max_length=40)
    entity_id: int | None = None
    is_private: bool = False
    #: Set with the contact, as its Undo puts them back; one already somebody's is kept for both.
    also_called: list[str] = Field(default_factory=list, max_length=other_names.MAX_NAMES)


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=20_000)
    details: list[DetailIn] | None = Field(default=None, max_length=contacts.MAX_DETAILS)
    fields: list[FieldIn] | None = Field(default=None, max_length=contacts.MAX_FIELDS)
    birthday: str | None = Field(default=None, max_length=40)
    entity_id: int | None = None


class PointIn(BaseModel):
    text: str = Field(min_length=1, max_length=20_000, pattern=r"\S")
    #: The line of the note it stood on, for one put back.
    line: int | None = Field(default=None, ge=0)
    #: The note that went to the bin with it, its last point: it comes back rather than a new one.
    entry_id: int | None = None


class PointGoneIn(BaseModel):
    #: As the page shows it: a line written in the note itself can be longer than one typed here.
    text: str = Field(min_length=1, max_length=20_000)
    entry_id: int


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


class RelationIn(BaseModel):
    other_id: int
    kind: str = Field(max_length=12)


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
    q: bounds.SearchWords = Query(default=""),
    sort: Literal["az", "za", "recent", "connected", "mentioned"] = "az",
    limit: int = Query(default=CONTACTS_PAGE_SIZE, ge=1, le=CONTACTS_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """`{contacts, total}`: the contacts in the space by name (or `sort`), one page of them; `q` keeps those whose words hold it.
    Each row has its `company`, `tags` and `mentioned_at` (and `connections` when sorted by them).
    `X-Total-Count` is how many match, so a caller that wants all of them pages until it has them."""
    offset = paging.start(cursor, offset)
    rows = contact_between.listed(session, contacts.listing(session, q, "az" if sort in ("connected", "mentioned") else sort), sort)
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
        birthday=body.birthday,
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


@router.get("/offers")
def contact_offers(session: Session = Depends(get_session)) -> dict:
    """People the notes name often who are not contacts yet, a few."""
    return {"offers": people.offers(session, library_offers.kept_back())}


@router.post("/offers/not-now")
def contact_offer_not_now(body: library_offers.NotNow) -> dict:
    """"Not now": this person is not offered again; `undo` offers them again."""
    return library_offers.keep_back(body)


@router.get("/birthdays")
def list_birthdays(start: date, end: date, limit: int = Query(1000, ge=1, le=5000), session: Session = Depends(get_session)) -> dict:
    """The birthdays falling in a range of at most two years, for the calendar, the Dashboard and Reminders."""
    if end < start or (end - start).days > 800:
        raise HTTPException(status_code=422, detail="Pick a range of at most two years.")
    return {"birthdays": address_book.birthdays(session, start, end)[:limit]}


@router.get("/export.vcf")
def export_vcf(session: Session = Depends(get_session)) -> Response:
    """Every contact in this space as one vCard file; private ones are left out."""
    body = vcard.write(address_book.cards(session))
    return Response(body, media_type="text/vcard; charset=utf-8", headers=attachment_headers("tessellate-contacts.vcf"))


def _cards(file: UploadFile) -> tuple[list[dict], int]:
    raw = file.file.read(vcard.MAX_BYTES + 1)
    if len(raw) > vcard.MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"That contacts file is over {vcard.MAX_BYTES // (1024 * 1024)} MB. Export it without photos and try again.")
    text = textdecode.decode(raw)[0]
    if "BEGIN:VCARD" not in text.upper():
        raise HTTPException(status_code=422, detail="That is not a contacts (.vcf) file.")
    return vcard.read(text)


#: Plain `def`s, run in the threadpool, as the calendar import is.
@router.post("/vcf/preview")
def preview_vcf(file: UploadFile = File(...), session: Session = Depends(get_session)) -> dict:
    """What a file would do, with nothing written: who is new, and who is already here."""
    found, skipped = _cards(file)
    rows = address_book.preview(session, found)
    return {"rows": [{**row, "card": {k: row["card"][k] for k in ("name", "details", "birthday")}, "adds": sorted(row["adds"]), "links": len(row["links"])} for row in rows], "skipped": skipped}


@router.post("/vcf/import")
def import_vcf(file: UploadFile = File(...), skip: str = Form(default="", max_length=20_000), session: Session = Depends(get_session)) -> dict:
    """Add the new people and fill what a known one lacks; `skip` is the preview's row numbers left out.
    Answers what Undo needs: the ids made, what each changed contact held, and the links made between them."""
    found, skipped = _cards(file)
    left_out = {int(n) for n in skip.split(",") if n.strip().isdigit()}
    made: list[int] = []
    changed: list[dict] = []
    taken: list[tuple[int, dict]] = []
    for number, row in enumerate(address_book.preview(session, found)):
        if number in left_out or row["status"] in ("same", "repeat"):
            continue
        card = {k: v for k, v in row["card"].items() if k != "related"}
        if row["status"] == "new":
            #: No `people.adopt` each: the one match this commit starts reads the notes' `@` mentions for all of them.
            contact = contacts.create(session, **card)
            made.append(contact.id)
            taken.append((contact.id, row))
            continue
        taken.append((row["contact_id"], row))
        if row["adds"]:
            held = address_book.before(session, row["contact_id"], row["adds"])
            contacts.update(session, contacts.get(session, row["contact_id"]), row["adds"])
            changed.append({"id": row["contact_id"], "before": held, "after": row["adds"]})
    linked = address_book.link_up(session, taken)
    session.commit()
    return {"added": made, "changed": changed, "linked": linked, "skipped": skipped}


@router.post("/named")
def contacts_named(body: NamedIn, session: Session = Depends(get_session)) -> dict:
    """The contacts that go by a name already (`but` left out), so the form can say so before a second one is kept.
    Reads only; the name is in the body, never the address (see `add_name`)."""
    return {"contacts": contact_join.named(session, body.name, body.but)}


@router.post("/{contact_id}/join")
def join_contact(contact_id: int, body: JoinIn, session: Session = Depends(get_session)) -> dict:
    """Bring another contact into this one. `joined` is what `/part` needs to undo it."""
    keep = contacts.get(session, contact_id)
    other = contacts.get(session, body.other_id)
    points = points_kept.of(session, other)
    joined = contact_join.join(session, keep, other)
    points_kept.joined(session, points, keep)
    session.commit()
    return {**people.page(session, keep), "joined": joined.model_dump(mode="json")}


@router.post("/{contact_id}/part")
def part_contact(contact_id: int, body: contact_join.Joined, session: Session = Depends(get_session)) -> dict:
    keep = contacts.get(session, contact_id)
    points_kept.parted(session, keep, contact_join.part(session, keep, body))
    session.commit()
    return people.page(session, keep)


@router.post("/{contact_id}/relations", status_code=201)
def add_relation(contact_id: int, body: RelationIn, session: Session = Depends(get_session)) -> dict:
    """Link two contacts: `other_id` is this one's `kind` (`repo/contact_relations.py`)."""
    contact = contacts.get(session, contact_id)
    made = contact_relations.link(session, contact, contacts.get(session, body.other_id), body.kind)
    session.commit()
    return {**contact_between.between(session, people.page(session, contact)), "relation_id": made.id}


@router.delete("/{contact_id}/relations/{relation_id}")
def remove_relation(contact_id: int, relation_id: int, session: Session = Depends(get_session)) -> dict:
    contact = contacts.get(session, contact_id)
    contact_relations.unlink(session, contact, relation_id)
    session.commit()
    return contact_between.between(session, people.page(session, contact))


@router.get("/{contact_id}")
def get_contact(contact_id: int, session: Session = Depends(get_session)) -> dict:
    """The whole record: details, fields, the log with each line's notes, the notes naming it, its events, and what is
    between you (`contact_between`): the promises open with them and who they are named with. `brief` is what to know
    before you meet (`contact_brief`)."""
    return contact_brief.brief(session, contact_between.between(session, people.page(session, contacts.get(session, contact_id))))


@router.post("/{contact_id}/raise", status_code=201)
def add_point(contact_id: int, body: PointIn, session: Session = Depends(get_session)) -> dict:
    """A point of your own to bring up with them, a line of the note "To raise with <name>"."""
    return contact_brief.add_point(session, contacts.get(session, contact_id), body.text, body.line, body.entry_id)


@router.delete("/{contact_id}/raise")
def drop_point(contact_id: int, body: PointGoneIn, session: Session = Depends(get_session)) -> dict:
    return contact_brief.drop_point(session, contacts.get(session, contact_id), body.entry_id, body.text)


@router.patch("/{contact_id}")
def update_contact(contact_id: int, body: ContactUpdate, session: Session = Depends(get_session)) -> dict:
    changes = body.model_dump(exclude_unset=True)
    for key in ("details", "fields", "birthday"):
        if changes.get(key) is None:
            changes.pop(key, None)
    contact = contacts.get(session, contact_id)
    old = contact.name
    contacts.update(session, contact, changes)
    points_kept.renamed(session, contact, old)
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
    contact = contacts.get(session, contact_id)
    points = points_kept.of(session, contact)
    contacts.set_private(session, contact, body.private)
    if body.private:
        points_kept.shut(session, points)
    else:
        points_kept.opened(session, contact)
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
    """To the recycle bin with its log; the person entity and the notes stay. `unmade` (Undo of making one) is for good,
    with the person it made where no note names them."""
    contacts.delete(session, contacts.get(session, contact_id), unmade=unmade)
    session.commit()
    return {"deleted": contact_id}


@router.delete("/{contact_id}/purge")
def purge_contact(contact_id: int, session: Session = Depends(get_session)) -> dict:
    """For good; only one in the bin."""
    return kept_bin.purge_by_id(session, "contact", contact_id)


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
