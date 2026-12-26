"""A contact is joined to the notes that say its name, with no model: the notes written before it, the ones written after,
its reminder's brief and a note's Connections. Without one a person with no other name was a mention nowhere, so a
reminder to call them came with nothing (measured 2026-12-26: two notes named the contact, the brief had none)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests._clock import SUITE_NOW, pin_clock
from tests.test_other_names_1222 import _contact, _match_now, _note, _notes_of, _ok  # noqa: F401 - the fixture
from tessellate.core import passes
from tessellate.core.database import Contact, Entity, EntityMention


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _names(client, note):
    return [n["name"] for n in _ok(client.get(f"/entries/{note}/connections"))["names"]]


def test_a_contact_is_found_in_the_notes_before_it_and_after_it(client, session):
    before = _note(client, "Call Tom Bright about the worktop")
    other = _note(client, "The sky was bright today, Tom")
    tom = _contact(client, "Tom Bright")
    after = _note(client, "Tom Bright rang: £1,990 with the deposit")
    assert _notes_of(session, tom["entity_id"]) == {before, after}
    assert _names(client, before) == _names(client, after) == ["Tom Bright"] and _names(client, other) == []


def test_a_reminder_that_names_a_contact_brings_their_notes(client):
    note = _note(client, "Second quote\nTom Bright can start on the 5th")
    _contact(client, "Tom Bright")
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    reminder = _ok(client.post("/reminders", json={"text": "Call Tom Bright about the worktop", "due_at": due}), 201)
    brief = _ok(client.get(f"/reminders/{reminder['id']}/brief"))
    assert brief["names"] == ["Tom Bright"] and [n["id"] for n in brief["notes"]] == [note]


def test_the_list_says_which_reminders_your_notes_know_about(client, session):
    note = _note(client, "Tom Bright can start on the 5th")
    _note(client, "Tom Bright rang, and Priya Nair was there")
    binned = _note(client, "Tom Bright, wrong number")
    _ok(client.delete(f"/entries/{binned}"))
    for name in ("Tom Bright", "Priya Nair", "Leo Marsh"):
        _contact(client, name)
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()

    def remind(text, **extra):
        return _ok(client.post("/reminders", json={"text": text, "due_at": due, **extra}), 201)["id"]

    both, about, _leo, _none = remind("Tom Bright and Priya Nair at 10"), remind("Call Tom Bright", entry_id=note), remind("Leo Marsh"), remind("Milk")
    done = remind("Thank Tom Bright")
    _ok(client.post(f"/reminders/{done}/complete"))
    assert _ok(client.get("/reminders/briefs")) == {
        str(both): {"names": ["Tom Bright", "Priya Nair"], "notes": 2},
        str(about): {"names": ["Tom Bright"], "notes": 1},  # the note it is about is not counted
    }


def test_a_note_that_stops_naming_a_contact_lets_go(client, session):
    tom = _contact(client, "Tom Bright")
    note = _note(client, "Tom Bright rang")
    _ok(client.put(f"/entries/{note}", json={"content": "Somebody rang"}))
    assert _notes_of(session, tom["entity_id"]) == set()


def test_undoing_a_contact_made_by_mistake_leaves_no_person(client, session):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    assert _notes_of(session, tom["entity_id"]) == {note}
    _ok(client.delete(f"/contacts/{tom['id']}?unmade=true"))
    session.expire_all()
    assert session.query(Entity).count() == 0 and session.query(EntityMention).count() == 0


def test_a_contact_made_private_is_in_no_note(client, session, unlocked_vault):
    _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _ok(client.post(f"/contacts/{tom['id']}/privacy", json={"private": True}))
    _note(client, "Tom Bright rang again")
    session.expire_all()
    #: Its name is not left in the plain table, as before contacts were matched. One given other names by hand stays
    #: while an open note says them (`test_a_person_with_a_private_contact_is_not_merged_in_the_open`).
    assert session.query(EntityMention).count() == 0 and session.query(Entity).count() == 0


def test_housekeeping_joins_the_contacts_from_before(client, session):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    session.query(EntityMention).delete()
    session.commit()
    assert passes.join_contacts_to_notes() == 1
    assert _notes_of(session, tom["entity_id"]) == {note} and passes.join_contacts_to_notes() == 0
    session.get(Contact, tom["id"]).entity_id = None
    session.commit()
    assert passes.join_contacts_to_notes() == 0


# ---- the first name alone is asked about, never taken --------------------------------------------------------------


def _offers(client, contact):
    return [(o["name"], o["said"]) for o in _ok(client.get(f"/contacts/{contact['id']}"))["offered_names"]]


def test_the_first_name_your_notes_use_is_offered(client, session):
    note = _note(client, "Kitchen quote\nAsk Priya whether the sink position is final. Then sign.")
    priya = _contact(client, "Priya Nair")
    assert _offers(client, priya) == [("Priya", "Ask Priya whether the sink position is final")]
    assert _notes_of(session, priya["entity_id"]) == set()
    _ok(client.post(f"/contacts/{priya['id']}/names", json={"name": "Priya"}))
    assert _notes_of(session, priya["entity_id"]) == {note} and _offers(client, priya) == []


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Priya Nair", "Priya Shah rang about the hall"),  # another Priya, by her own surname
        ("Will Marsh", "Will call the bank on Monday"),  # the word, not the person
        ("Rose Marsh", "Plant the rose by the wall"),
        ("Priya Nair", "Priya Nair rang"),  # only ever the whole name
    ],
)
def test_a_first_name_that_may_be_something_else_is_not_offered(client, name, text):
    _note(client, text)
    assert _offers(client, _contact(client, name)) == []


def test_a_first_name_two_contacts_share_is_nobodys(client):
    _note(client, "Ask Priya about the sink")
    first, second = _contact(client, "Priya Nair"), _contact(client, "Priya Shah")
    assert _offers(client, first) == _offers(client, second) == []


def test_a_title_cut_from_a_long_sentence_says_so(client):
    long = "Tom Bright rang: he can do £1,990 if we pay the deposit this week. That changes things."
    _note(client, long)
    _note(client, "Second quote from Tom Bright\nHe can start on the 5th of January, and takes the old one away")
    _contact(client, "Tom Bright")
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    made = _ok(client.post("/reminders", json={"text": "Call Tom Bright", "due_at": due}), 201)
    titles = {n["title"] for n in _ok(client.get(f"/reminders/{made['id']}/brief"))["notes"]}
    assert "Second quote from Tom Bright" in titles
    [cut] = titles - {"Second quote from Tom Bright"}
    assert cut.endswith("…") and long.startswith(cut[:-1])
