"""What the Bookmarks and Contacts pages show beside their lists (owner, 2026-12-22: "still feel a little barren").

A bookmark says when it was last opened and which notes, documents and chats name it; a short list has under it what
could be added from the notebook itself (addresses in notes, people named often), each with Not now, remembered.
Nothing here goes online, and nothing comes from a private or a binned note."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.api import routes_bookmarks
from tessellate.core import deps
from tessellate.core.database import Bookmark, Entity, EntityMention
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 9, 0)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("nothing here may go online")

    monkeypatch.setattr(routes_bookmarks, "_fetch", refuse)


def _note(client, text, **extra):
    made = client.post("/entries", json={"content": text, **extra})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _link(client, url, **extra):
    return client.post("/bookmarks", json={"url": url, **extra}).json()


def _named_in(client, mark):
    return client.get(f"/bookmarks/{mark}/named-in").json()["items"]


def _person(session, name, notes):
    row = Entity(name=name, kind="person")
    session.add(row)
    session.flush()
    session.add_all([EntityMention(entity_id=row.id, entry_id=n) for n in notes])
    session.commit()
    return row.id


# ---- last opened ------------------------------------------------------------------------------------------------


def test_opening_a_bookmark_says_when_and_reads_it(client):
    made = _link(client, "https://example.org/a")
    assert made["opened_at"] is None
    out = client.post(f"/bookmarks/{made['id']}/opened").json()
    assert out["opened_at"].startswith("2026-12-22T09:00") and out["is_read"] is True
    #: Put back on the reading list, it is unread and still says when it was opened.
    again = client.put(f"/bookmarks/{made['id']}", json={"is_read": False}).json()
    assert again["is_read"] is False and again["opened_at"] == out["opened_at"]


def test_opening_is_not_an_edit(client, session):
    from tessellate.core.database_models_more import AuditLog

    made = _link(client, "https://example.org/a")
    before = session.query(AuditLog).count()
    client.post(f"/bookmarks/{made['id']}/opened")
    session.expire_all()
    assert session.query(AuditLog).count() == before
    missing = client.post("/bookmarks/999/opened")
    assert missing.status_code == 404


# ---- what names it ----------------------------------------------------------------------------------------------


def test_it_lists_the_notes_documents_and_chats_that_name_it(client):
    made = _link(client, "https://www.example.org/guide/")
    said = _note(client, "# Setting up\nSee http://example.org/guide, it is good.")
    _note(client, "Another page: https://example.org/guide-two and https://example.org/guide/more")
    _note(client, "Another site: https://my-example.org/guide")
    held = _note(client, "Kept with a reference")
    client.post(f"/entries/{held}/bookmarks", json={"bookmark_id": made["id"]})
    doc = client.post("/documents", json={"title": "Plan", "content": "Read [this](https://example.org/guide)."}).json()["id"]
    chat = client.post("/conversations", json={"question": "is https://example.org/guide any good", "answer": "Yes."}).json()
    named = _named_in(client, made["id"])
    assert {(row["kind"], row["id"]) for row in named} == {("note", said), ("note", held), ("document", doc), ("chat", chat["id"])}
    assert next(row for row in named if row["id"] == said and row["kind"] == "note")["title"] == "Setting up"


def test_a_site_alone_is_not_every_page_on_it(client):
    made = _link(client, "https://example.org")
    _note(client, "One page of it: https://example.org/some/page")
    whole = _note(client, "The site is https://example.org.")
    named = _named_in(client, made["id"])
    assert [row["id"] for row in named] == [whole]


def test_a_private_or_binned_note_never_names_it(client, session):
    from tessellate.core.database import Entry

    made = _link(client, "https://example.org/x")
    shut, gone = _note(client, "https://example.org/x is where it is"), _note(client, "https://example.org/x again")
    client.post(f"/entries/{shut}/bookmarks", json={"bookmark_id": made["id"]})
    session.get(Entry, shut).is_private = True
    session.commit()
    client.delete(f"/entries/{gone}")
    named = _named_in(client, made["id"])
    assert named == []


# ---- addresses the notes hold that are not saved yet --------------------------------------------------------------


def _offered(client, page="bookmarks"):
    return client.get({"bookmarks": "/bookmarks/offers", "contacts": "/contacts/offers"}[page]).json()["offers"]


def test_it_offers_the_addresses_in_notes_that_are_not_bookmarks(client):
    _link(client, "https://www.kept.example/page/")
    _note(client, "Already saved: http://kept.example/page")
    one = _note(client, "# Bread\nA [slow loaf](https://bread.example/slow) to try.")
    _note(client, "Again https://bread.example/slow/ (see https://en.example/wiki/Loaf_(bread)).")
    _note(client, "![photo](https://pics.example/cat.png) and http://localhost:8000/x")
    offers = _offered(client)
    assert [row["url"] for row in offers] == ["https://bread.example/slow", "https://en.example/wiki/Loaf_(bread)"]
    assert offers[0]["title"] == "slow loaf" and offers[0]["notes"] == 2
    #: The newest note that holds it, so it opens where the address was last written.
    assert offers[0]["note"]["id"] != one and offers[0]["note"]["title"].startswith("Again")
    assert offers[1]["title"] == ""


def test_not_now_is_remembered_and_can_be_taken_back(client):
    _note(client, "Try https://bread.example/slow")
    offer = _offered(client)[0]
    kept_back = client.post("/bookmarks/offers/not-now", json={"key": offer["key"]}).json()
    assert kept_back == {"kept_back": True}
    assert _offered(client) == []
    #: Kept as a mark of the address, never its words, in a file that is not sealed.
    assert "bread" not in str(deps.get_config().get_preference("library_not_now", []))
    client.post("/bookmarks/offers/not-now", json={"key": offer["key"], "undo": True})
    assert [row["key"] for row in _offered(client)] == [offer["key"]]


def test_no_address_comes_from_a_private_note(client, session):
    from tessellate.core.database import Entry

    shut = _note(client, "https://secret.example/plan")
    session.get(Entry, shut).is_private = True
    session.commit()
    assert _offered(client) == []


def test_a_saved_offer_is_offered_no_more(client):
    _note(client, "Try https://bread.example/slow")
    _link(client, _offered(client)[0]["url"])
    assert _offered(client) == []


# ---- people the notes name often who are not contacts yet ---------------------------------------------------------


def test_it_offers_the_people_named_often_who_are_not_contacts(client, session):
    notes = [_note(client, f"Lunch number {n}") for n in range(4)]
    often = _person(session, "Priya Raman", notes)
    _person(session, "Marco Bellini", notes[:2])
    kept = _person(session, "Dana Whitfield", notes)
    client.post("/contacts", json={"name": "Dana Whitfield", "entity_id": kept})
    assert _offered(client, "contacts") == [{"key": f"person:{often}", "entity_id": often, "name": "Priya Raman", "notes": 4}]
    client.post("/contacts/offers/not-now", json={"key": f"person:{often}"})
    assert _offered(client, "contacts") == []


def test_a_kept_mark_is_one_of_ours(client):
    refused = client.post("/contacts/offers/not-now", json={"key": "../../etc"})
    assert refused.status_code == 422


def test_the_column_is_added_to_an_old_table():
    column = Bookmark.__table__.c.opened_at
    assert column.nullable and column.default is None


# ---- what a contact's page says is between you --------------------------------------------------------------------


def _contact(client, name, **extra):
    return client.post("/contacts", json={"name": name, **extra}).json()["id"]


def test_a_contact_page_says_what_is_open_who_is_named_with_them_and_when(client, session):
    """What the page beside the list leads with. The promises are the Promises page's own, read from the notes."""
    first = _note(client, "Lunch with Priya Raman and Marco Bellini.")
    last = _note(client, "I promised Priya Raman I'd send the lease.")
    priya = _person(session, "Priya Raman", [first, last])
    marco = _person(session, "Marco Bellini", [first])
    page = client.get(f"/contacts/{_contact(client, 'Priya Raman', entity_id=priya)}").json()
    assert [(row["side"], row["entry_id"]) for row in page["promises"]] == [("mine", last)]
    assert "lease" in page["promises"][0]["what"].lower() and "I promised Priya" in page["promises"][0]["quote"]
    assert [(row["id"], row["name"], row["notes"]) for row in page["named_with"]] == [(marco, "Marco Bellini", 1)]


def test_a_contact_nobody_wrote_about_says_nothing_made_up(client):
    page = client.get(f"/contacts/{_contact(client, 'Ada Quill')}").json()
    assert page["promises"] == [] and page["named_with"] == []


def test_a_private_note_adds_nothing_to_a_contact_page(client, session):
    from tessellate.core.database import Entry

    shut = _note(client, "I promised Priya Raman I'd send the lease. Marco Bellini knows.")
    priya = _person(session, "Priya Raman", [shut])
    _person(session, "Marco Bellini", [shut])
    contact = _contact(client, "Priya Raman", entity_id=priya)
    session.get(Entry, shut).is_private = True
    session.commit()
    page = client.get(f"/contacts/{contact}").json()
    assert page["promises"] == [] and page["named_with"] == []
