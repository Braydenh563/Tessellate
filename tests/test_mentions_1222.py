"""An @ mention is a link to a person (the owner, 2026-12-22: "all features in the app need to be better integrated
together"). Stored as `[[@Name]]`, so every reader of `[[links]]` already shows, exports and imports it; an older plain
"@Name" still counts where one person has the name. The contact's page, the entity page, the graph and Ask read it."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.api import chat_request, chat_service_scope
from tessellate.core import vault
from tessellate.core.database import Contact, Entity, EntityMention
from tessellate.entry import people
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 10, 30)
CASES = json.loads((Path(__file__).parent / "people_cases.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _directory():
    return people.Directory([people.Person(contact=p["contact"], entity=p["entity"], name=p["name"], names=tuple(p["names"]), detail=p["detail"]) for p in CASES["people"]])


@pytest.mark.parametrize(("name", "contact", "written"), CASES["written"])
def test_a_mention_is_written_as_a_link_with_the_name_in_it(name, contact, written):
    found = _directory()
    person = next(p for p in found.people if p.contact == contact)
    assert person.name == name and found.written(person) == written


@pytest.mark.parametrize(("text", "expected"), CASES["read"])
def test_what_a_text_mentions(text, expected):
    got = [[text[a:b], f"c{p.contact}" if p.contact else f"e{p.entity}"] for a, b, p in _directory().spans(text)]
    assert got == expected


def _contact(client, name="Ada Lovelace", **extra):
    made = client.post("/contacts", json={"name": name, **extra})
    assert made.status_code == 201, made.text
    return made.json()


def _note(client, text):
    made = client.post("/entries", json={"content": text})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _page(client, contact):
    return client.get(f"/contacts/{contact['id']}").json()


def _people(client):
    return client.get("/contacts/people").json()


def test_the_people_a_menu_offers_contacts_first_then_names_in_notes(client, session):
    note = _note(client, "Grace Hopper called")
    person = Entity(name="Grace Hopper", kind="person", aliases=["Amazing Grace"])
    place = Entity(name="Leeds", kind="place")
    session.add_all([person, place])
    session.flush()
    session.add_all([EntityMention(entity_id=person.id, entry_id=note), EntityMention(entity_id=place.id, entry_id=note)])
    session.commit()
    ada = _contact(client, details=[{"kind": "email", "value": "ada@example.com"}])
    rows = _people(client)["people"]
    assert [(r["name"], r["detail"]) for r in rows] == [("Ada Lovelace", "ada@example.com"), ("Grace Hopper", "1 note")]
    assert rows[0]["contact"] == ada["id"] and rows[1]["contact"] is None and rows[1]["names"] == ["Grace Hopper", "Amazing Grace"]


def test_a_new_contact_joins_the_person_the_notes_name(client, session):
    note = _note(client, "Grace Hopper called")
    person = Entity(name="Grace Hopper", kind="person")
    session.add(person)
    session.flush()
    session.add(EntityMention(entity_id=person.id, entry_id=note))
    session.commit()
    entity_id = person.id
    made = _contact(client, "grace hopper")
    assert made["entity_id"] == entity_id
    assert [(r["contact"], r["entity"]) for r in _people(client)["people"]] == [(made["id"], entity_id)]


def test_a_mention_in_a_note_reaches_the_contact_the_entity_and_leaves_with_the_text(client):
    ada = _contact(client)
    note = _note(client, "Lunch with [[@Ada Lovelace]] on engines")
    old = _note(client, "Ring @Ada Lovelace back")
    assert {n["id"] for n in _page(client, ada)["named_in"]} == {note, old}
    entity = client.get(f"/entities/{ada['entity_id']}").json()
    assert entity["notes"] == 2 and entity["contact"] == ada["id"]
    said = client.put(f"/entries/{note}", json={"content": "Lunch alone"})
    assert said.status_code == 200
    assert {n["id"] for n in _page(client, ada)["named_in"]} == {old}
    said = client.get(f"/entities/{ada['entity_id']}")
    assert said.json()["notes"] == 1


def test_a_mention_written_before_the_contact_counts_once_it_is_made(client):
    note = _note(client, "Lunch with @Ada Lovelace")
    ada = _contact(client)
    said = client.get(f"/entities/{ada['entity_id']}")
    assert said.json()["notes"] == 1
    assert [n["id"] for n in _page(client, ada)["named_in"]] == [note]


def test_a_full_name_in_plain_words_is_named_and_a_first_name_is_not(client):
    """The page said "No visible note names them" over a note that opened with the name: only marked mentions were read."""
    plain = _note(client, "Met Ada Lovelace's sister, and ada lovelace, at the harbour")
    _note(client, "Ada rang")
    _note(client, "Ada Lovelace-Byron is somebody else")
    ada = _contact(client)
    doc = client.post("/documents", json={"title": "Plan", "content": "Ada Lovelace has the keys."}).json()["id"]
    page = _page(client, ada)
    assert [n["id"] for n in page["named_in"]] == [plain]
    assert [(r["kind"], r["id"]) for r in page["mentioned_in"]] == [("document", doc)]
    client.put(f"/entries/{plain}", json={"content": "Met nobody"})
    assert _page(client, ada)["named_in"] == [], "it leaves with the words"


def test_a_name_two_contacts_share_is_neither_in_plain_words(client):
    _note(client, "Ada Lovelace rang")
    first, second = _contact(client), _contact(client)
    assert _page(client, first)["named_in"] == _page(client, second)["named_in"] == []


def test_the_contact_lists_documents_boards_and_reminders(client):
    ada = _contact(client)
    doc = client.post("/documents", json={"title": "Plan", "content": "Ask [[@Ada Lovelace]]"}).json()["id"]
    board = client.post("/whiteboard/boards", json={"name": "Wall", "type": "board"}).json()["id"]
    made = client.post("/whiteboard/objects", json={"board_id": board, "kind": "text", "x": 0, "y": 0, "data": {"content": "for [[@Ada Lovelace]]"}})
    assert made.status_code in (200, 201), made.text
    due = client.post("/reminders", json={"text": "Ring [[@Ada Lovelace]]", "due_at": "2026-12-23T09:00:00"})
    assert due.status_code in (200, 201), due.text
    rows = [(r["kind"], r["id"], r["title"]) for r in _page(client, ada)["mentioned_in"]]
    assert sorted(rows) == sorted([("document", doc, "Plan"), ("board", board, "Wall"), ("reminder", due.json()["id"], "Ring @Ada Lovelace")])


def test_a_private_note_is_never_listed(client, unlocked_vault):
    ada = _contact(client)
    note = _note(client, "[[@Ada Lovelace]] told me")
    said = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert said.status_code == 200
    assert _page(client, ada)["named_in"] == []


def test_a_renamed_contact_offers_to_rename_its_mentions_and_the_old_name_still_finds_it(client):
    ada = _contact(client)
    note = _note(client, "[[@Ada Lovelace]] and [[@Ada Lovelace|her]] and `[[@Ada Lovelace]]`")
    doc = client.post("/documents", json={"title": "Plan", "content": "[[@ada lovelace]]"}).json()["id"]
    said = client.patch(f"/contacts/{ada['id']}", json={"name": "Ada King"})
    assert said.status_code == 200
    assert {n["id"] for n in _page(client, ada)["named_in"]} == {note}, "the old name still means them"
    who = ada["id"]
    path = f"/contacts/{who}/wiki-rename"
    offer = client.post(path, json={"old": "@Ada Lovelace", "preview": True}).json()
    assert (offer["old"], offer["new"], offer["notes"], offer["documents"]) == ("@Ada Lovelace", "@Ada King", 1, 1)
    done = client.post(path, json={"old": "@Ada Lovelace"}).json()
    said = client.get(f"/entries/{note}")
    assert said.json()["content"] == "[[@Ada King]] and [[@Ada King|her]] and `[[@Ada Lovelace]]`"
    said = client.get(f"/documents/{doc}")
    assert said.json()["content"] == "[[@Ada King]]"
    undone = client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": done["documents"]}).json()
    assert undone == {"restored": 2}


def test_renaming_one_of_two_with_the_same_name_leaves_the_others_mentions(client):
    first, second = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    note = _note(client, f"[[@Sam Lee]] and [[@Sam Lee#{second['id']}|@Sam Lee]]")
    client.patch(f"/contacts/{second['id']}", json={"name": "Sam Leigh"})
    client.post(f"/contacts/{second['id']}/wiki-rename", json={"old": "@Sam Lee"})
    said = client.get(f"/entries/{note}")
    assert said.json()["content"] == f"[[@Sam Lee]] and [[@Sam Leigh#{second['id']}|@Sam Leigh]]"
    assert first["id"] != second["id"]


def test_deleting_a_contact_made_by_mistake_leaves_no_person_behind(client, session):
    made = _contact(client, "Typo Nme")
    client.delete(f"/contacts/{made['id']}?unmade=true")
    assert session.query(Entity).count() == 0


def test_a_locked_contact_is_never_in_the_list(client, session, unlocked_vault):
    made = _contact(client, "Secret Friend", is_private=True)
    note = _note(client, "Tea with [[@Secret Friend]]")
    opened = _people(client)
    assert opened["people"] == [] and opened["sealed"] == [{"contact": made["id"], "name": "Secret Friend"}]
    assert _page(client, made)["named_in"] == [] and _page(client, made)["mentioned_in"] == []
    said = client.post(f"/contacts/{made['id']}/wiki-rename", json={"old": "@Secret Friend"})
    assert said.status_code == 422
    vault.close()
    locked = _people(client)
    assert locked == {"people": [], "sealed": [], "unchecked": True} and note
    assert session.query(Contact).count() == 1


def test_a_contact_made_private_is_not_offered_as_somebody_the_notes_name(client, unlocked_vault):
    """The person entity outlives the sealing, so its name came back under "People in your notes"."""
    made = _contact(client, "Secret Friend")
    _note(client, "Tea with [[@Secret Friend]]")
    said = client.post(f"/contacts/{made['id']}/privacy", json={"private": True})
    assert said.status_code == 200
    assert _people(client)["people"] == []
    vault.close()
    assert _people(client) == {"people": [], "sealed": [], "unchecked": True}
    again = client.post("/contacts", json={"name": "Secret Friend"})
    assert again.status_code == 201 and "private" not in again.text.replace('"is_private":false', "")


def test_a_question_that_mentions_a_person_is_answered_with_no_model_too(client):
    """`/chat` said "That text has a character in it that can not be stored" whenever a contact was among the rows."""
    _contact(client)
    _note(client, "[[@Ada Lovelace]] thinks the budget is too small for the engine")
    for question in ("what did [[@Ada Lovelace]] say about the budget?", "what did Ada Lovelace say about the budget?"):
        answer = client.post("/chat", json={"question": question, "notes_only": True})
        assert answer.status_code == 200, answer.json()
        assert "budget is too small" in str(answer.json()["raw_results"])


def test_a_question_that_mentions_a_person_reads_their_notes(ai_client):
    _contact(ai_client)
    hers = _note(ai_client, "[[@Ada Lovelace]] thinks the budget is too small for the engine")
    second = _note(ai_client, "Tea with [[@Ada Lovelace]]")
    _note(ai_client, "The budget for the garden is fine")
    for question in ("what did [[@Ada Lovelace]] say about the budget?", "what did @Ada Lovelace say about the budget?"):
        answer = ai_client.post("/chat", json={"question": question, "notes_only": True}).json()
        assert "raw_results" in answer, answer
        assert [n["id"] for n in answer["raw_results"]] == [hers, second], question
        assert "[[" not in answer["ai_response"]


def test_a_mention_in_an_ask_to_do_something_is_read_as_the_name(client, session):
    _contact(client)
    _note(client, "Tea with [[@Ada Lovelace]]")
    body = chat_request.ChatRequest(question="remind me to ring [[@Ada Lovelace]] tomorrow at 9")
    chat_service_scope.apply(session, body)
    assert body.question == "remind me to ring Ada Lovelace tomorrow at 9" and not body.attached_notes_only
    assert body.raw_question == "remind me to ring [[@Ada Lovelace]] tomorrow at 9"
