"""A room (L-general-8505): everything about one name on its page, with no model. Dates are set by hand."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from tessellate.core.database import Bookmark, Document, Entry, Goal, Recording, Reminder, WhiteboardObject
from tests._clock import pin_clock
from tests.test_char_entity_page import _entity, _note

DAY = datetime(2026, 9, 3, 10, tzinfo=timezone.utc)


def _titles(page, part):
    return [row["title"] for row in page["parts"][part]["items"]]


@pytest.fixture
def library(client, session):
    """A seed library said in every kind of thing, and one of each that only looks like it."""
    note = _note(session, "Seed library kick-off with Priya Raman. How many drawers do we need?", DAY)
    unread = _note(session, "Ask Tomas about the seed library cabinet", DAY + timedelta(days=1))
    _note(session, "Seeds for the garden, and a library card", DAY)
    board = Entry(content="Launch wall", ai_confidence=0, is_board=True)
    named = Entry(content="Seed library drawers", ai_confidence=0, is_board=True)
    session.add_all([board, named])
    session.flush()
    session.add_all([
        WhiteboardObject(board_id=board.id, kind="text", data=json.dumps({"text": "Seed library opens in April"})),
        Document(title="Seed library grant", content="Money asked for"),
        Document(title="Shopping", content="Eggs"),
        Reminder(text="Post the seed library form", due_at=DAY + timedelta(days=30)),
        Recording(title="Kick-off", state="saved", entry_id=note.id),
        Recording(title="Walk", state="saved", segments=json.dumps([{"start": 0, "end": 9, "text": "the seed library needs labels", "speaker": ""}])),
        Recording(title="Birds", state="saved", segments=json.dumps([{"start": 0, "end": 9, "text": "a blackbird", "speaker": ""}])),
        Goal(title="Open the seed library"),
        Goal(title="Learn to sew"),
        Bookmark(url="https://example.org/a", title="How a seed library works"),
        Bookmark(url="https://example.org/b", title="Bread"),
    ])
    session.commit()
    return {"note": note.id, "unread": unread.id}


def test_a_name_typed_by_hand_gathers_every_kind_with_no_model(client, session, library):
    made = client.post("/entities", json={"name": "seed library", "kind": "project"}).json()
    page = client.get(f"/entities/{made['id']}").json()
    assert {m["id"] for m in page["mentions"]} == {library["note"], library["unread"]}
    assert _titles(page, "documents") == ["Seed library grant"]
    assert set(_titles(page, "boards")) == {"Launch wall", "Seed library drawers"}
    assert _titles(page, "reminders") == ["Post the seed library form"]
    assert set(_titles(page, "recordings")) == {"Kick-off", "Walk"}
    assert _titles(page, "goals") == ["Open the seed library"] and _titles(page, "bookmarks") == ["How a seed library works"]
    #: The list says the same number the page does.
    body = client.get("/entities").json()
    assert [(e["name"], e["notes"]) for e in body] == [("seed library", 2)]


def test_the_same_name_opens_the_same_room_and_a_name_nothing_says_makes_none(client, library):
    first = client.post("/entities", json={"name": "Seed library"}).json()
    body = client.post("/entities", json={"name": "SEED  LIBRARY"}).json()
    assert body["id"] == first["id"]
    missing = client.post("/entities", json={"name": "Moon base"})
    assert missing.status_code == 404 and "Moon base" in missing.json()["detail"]
    body = client.get("/entities").json()
    assert len(body) == 1


def test_a_note_written_later_is_on_the_page_although_nothing_read_it(client, session):
    old = _note(session, "Kiln upgrade plan", DAY)
    kiln = _entity(session, "Kiln upgrade", old, kind="project")
    new = client.post("/entries", json={"content": "The kiln upgrade needs a new fuse"}).json()
    body = client.get(f"/entities/{kiln}").json()
    assert {m["id"] for m in body["mentions"]} == {old.id, new["id"]}


@pytest.mark.parametrize("hide", ["is_private", "is_deleted", "is_draft"])
def test_nothing_hidden_is_in_a_room(client, session, library, hide):
    made = client.post("/entities", json={"name": "Seed library"}).json()
    note = session.get(Entry, library["unread"])
    setattr(note, hide, True)
    session.add(Reminder(text="Call them", entry_id=note.id, due_at=DAY))
    session.add(Recording(title="Seed library secret", state="saved", entry_id=note.id))
    session.add(Document(title="Seed library accounts", content="x"))
    session.flush()
    #: As an older build left one: private, its words not sealed.
    session.execute(update(Document).where(Document.title == "Seed library accounts").values(is_private=True))
    if hide != "is_draft":
        for board in session.query(Entry).filter(Entry.is_board.is_(True)):
            setattr(board, hide, True)
    session.commit()
    page = client.get(f"/entities/{made['id']}").json()
    said = json.dumps(page)
    if hide != "is_draft":
        assert "Tomas" not in said and "secret" not in said and "Call them" not in said
        assert page["parts"]["boards"]["items"] == []
    assert "accounts" not in said


def test_promises_and_questions_are_its_own(client, session):
    _note(session, "I told Lena I'd send her the seed library photos.", DAY)
    _note(session, "I told Tom I'd bring the ladder.", DAY)
    session.commit()
    made = client.post("/entities", json={"name": "seed library", "kind": "project"}).json()
    page = client.get(f"/entities/{made['id']}").json()
    assert [p["person"]["name"] for p in page["parts"]["promises"]["items"]] == ["Lena"]


def test_a_persons_page_has_what_is_between_you(client, session):
    note = _note(session, "I told Lena Hart I'd send her the photos.", DAY)
    lena = _entity(session, "Lena Hart", note, kind="person")
    _note(session, "I told Tom I'd bring the ladder.", DAY)
    session.commit()
    page = client.get(f"/entities/{lena}").json()
    assert [p["person"]["name"] for p in page["parts"]["promises"]["items"]] == ["Lena Hart"]


def test_what_is_new_is_counted_from_the_last_look(client, session, monkeypatch):
    pin_clock(monkeypatch, DAY)
    note = _note(session, "Kiln upgrade plan", DAY - timedelta(days=9))
    kiln = _entity(session, "Kiln upgrade", note, kind="project")
    first = client.get(f"/entities/{kiln}?look=true").json()
    assert first["since"] is None and first["new"] == []

    pin_clock(monkeypatch, DAY + timedelta(days=2))
    _note(session, "Kiln upgrade: fuse bought", DAY + timedelta(days=1))
    session.add(Document(title="Kiln upgrade costs", content="", created_at=DAY + timedelta(days=1), updated_at=DAY + timedelta(days=1)))
    session.commit()
    page = client.get(f"/entities/{kiln}?look=true").json()
    assert {(r["kind"], r["what"]) for r in page["new"]} == {("note", "added"), ("document", "added")}
    #: The page drawn again while it is worked in still marks them; the next day it does not.
    pin_clock(monkeypatch, DAY + timedelta(days=2, minutes=5))
    body = client.get(f"/entities/{kiln}?look=true").json()
    assert len(body["new"]) == 2
    pin_clock(monkeypatch, DAY + timedelta(days=3))
    body = client.get(f"/entities/{kiln}").json()
    assert body["new"] == []


def test_a_name_only_a_private_note_says_is_still_nobodys(client, session):
    note = _note(session, "Moon base plans", DAY, private=True)
    base = _entity(session, "Moon base", note, kind="project")
    answered = client.get(f"/entities/{base}")
    assert answered.status_code == 404
    answered = client.post("/entities", json={"name": "Moon base"})
    assert answered.status_code == 404


def test_a_name_typed_as_a_persons_has_the_notes_that_say_it_today(client, session):
    """Nothing had named Priya, so nothing knew who she was, and her page was a 404 while four notes said her name."""
    _note(session, "Priya will lend the cabinet.", DAY)
    session.commit()
    made = client.post("/entities", json={"name": "Priya", "kind": "person"}).json()
    assert made["notes"] == 1
    body = client.get(f"/entities/{made['id']}").json()
    assert [m["title"] for m in body["mentions"]] == ["Priya will lend the cabinet"]


def test_a_task_with_a_day_is_one_open_item(client, session):
    note = _note(session, "Seed library\n\n- [ ] Order the envelopes", DAY)
    session.add(Reminder(entry_id=note.id, text="Order the envelopes", due_at=DAY))
    session.commit()
    made = client.post("/entities", json={"name": "seed library"}).json()
    items = client.get(f"/entities/{made['id']}").json()["open_items"]
    assert [(i["kind"], i["text"], i["line"], i["due_at"][:10]) for i in items] == [("task", "Order the envelopes", 2, DAY.date().isoformat())]


def test_making_a_page_can_be_taken_back_until_it_is_worked_on(client, session):
    _note(session, "The seed library opens in May", DAY)
    session.commit()
    made = client.post("/entities", json={"name": "seed library"}).json()
    again = client.post("/entities", json={"name": "Seed library"}).json()
    assert made["made"] and not again["made"]
    first = made["id"]
    client.get(f"/entities/{first}?look=true")
    gone = client.post(f"/entities/{first}/unmake")
    listed = client.get("/entities").json()
    assert gone.status_code == 204 and listed == []
    #: The next page has the number again, and none of the first one's looks.
    back = client.post("/entities", json={"name": "seed library"}).json()
    page = client.get(f"/entities/{back['id']}").json()
    assert page["since"] is None and page["notes"] == 1
    second = back["id"]
    client.patch(f"/entities/{second}", json={"kind": "project"})
    kept = client.post(f"/entities/{second}/unmake")
    assert kept.status_code == 409
