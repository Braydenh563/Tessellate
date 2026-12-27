"""L-chat-8503: what is open of one doing. "What's still to book?" answered with the Reading list ("book" read as a thing), "what's
left to book?" with a launch checklist, and "what do I still need to book?" with "There is no checklist for it, but Book the
train … has this to do". One reader answers every way of asking, from every place a job is kept. The notes are invented."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager

NOTES = (
    "Book the coast train, 60 days ahead.",
    "I need to book the vet for Biscuit.",
    "# House list\n\n- [ ] book the car service\n- [ ] call the plumber\n- [x] book the piano tuner",
    "# Packing list\n\n- [ ] sun hat\n- [x] sandals",
    "# Spice drawer\n\nLabel each jar. Buy small, label with the month.",
    "# Reading list\n\n- [ ] The Lighthouse Keeper\n- [ ] A book of tides",
)
WAYS = ("what's still to book?", "what's left to book?", "what do I still need to book?", "whats still left to book", "what do I have left to book?",
        "what haven't I booked yet?", "what else do I need to book?")


@pytest.fixture
def ask(client, session, monkeypatch):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for text in NOTES:
        manager.create_entry(session, text)
    session.commit()
    client.post("/reminders", json={"text": "book the dentist", "due_at": "2099-01-04T09:00:00"})

    def asked(question: str, history: tuple = ()) -> str:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": list(history)}) as reply:
            return "".join(e.get("delta", "") for e in map(json.loads, filter(None, reply.iter_lines())) if e["type"] == "answer")

    return asked


@pytest.mark.parametrize("question", WAYS)
def test_every_way_of_asking_lists_what_is_open_of_it_wherever_it_is_kept(ask, question):
    said = ask(question)
    assert said.startswith("Four things are still to book:"), said
    for job in ("Book the coast train", "Book the vet for Biscuit", "book the car service", "book the dentist"):
        assert job in said, said
    assert "tuner" not in said and "Keeper" not in said and "tides" not in said and "plumber" not in said, said


def test_the_list_kept_for_it_is_what_is_open(ask):
    said = ask("what do I still need to pack?")
    assert said.startswith("One thing is still to pack:") and "sun hat" in said and "sandals" not in said, said


def test_a_tip_in_a_note_is_nothing_to_buy(ask):
    assert ask("what's still to buy?") == "Nothing you have written down is still to buy."


def test_it_is_asked_of_the_notebook_after_a_note_that_has_none(ask):
    before = "what do I know about the spice drawer?"
    said = ask("what's still to book?", ({"question": before, "answer": ask(before)},))
    assert said.startswith("Four things are still to book:"), said


def test_it_is_the_same_question_after_a_note_with_open_things_of_its_own(ask, session):
    manager.create_entry(session, "# Coast trip\n\nFour days in May.\n\n- [ ] ask Omar about the flat\n- [ ] print the map")
    session.commit()
    before = "what do I know about the coast trip?"
    said = ask("what's still to book?", ({"question": before, "answer": ask(before)},))
    assert said.startswith("Four things are still to book:"), said


def test_one_done_since_is_not_listed(ask, session):
    manager.create_entry(session, "Booked the vet for Biscuit today.")
    session.commit()
    said = ask("what's still to book?")
    assert "vet" not in said and said.startswith("Three things"), said


@pytest.mark.parametrize("question", ["what still needs doing", "what else needs doing?", "what still needs to be done", "is there anything left to do", "do i still have stuff to do", "anything still need doing"])
def test_every_way_of_asking_for_all_that_is_open_lists_it(ask, question):
    said = ask(question)
    assert "book the dentist" in said.lower() and "call the plumber" in said.lower(), said


@pytest.mark.parametrize("question", ["have i booked the train tickets", "did I book the train tickets?"])
def test_a_tip_that_says_booked_is_no_record_of_a_booking(ask, session, question):
    manager.create_entry(session, "# Trains\n\nLisbon to Porto, 2h50. Tickets open 60 days ahead and are half price if booked early.")
    session.commit()
    said = ask(question)
    assert said.startswith("No note of yours says so"), said


@pytest.mark.parametrize("question", ["what do i still have to book?", "whats left to book"])
def test_nothing_is_left_to_book_once_the_reminder_for_it_is_ticked(client, session, monkeypatch, question):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for text in ("# A photo book of the trip\n\nTwenty pictures, one per page.", "# Harbor launch plan\n\nThree gates before then: beta feedback closed, the pricing page signed off."):
        manager.create_entry(session, text)
    session.commit()
    made = client.post("/reminders", json={"text": "Book the river ferry tickets", "due_at": "2099-01-04T09:00:00"}).json()
    client.post(f"/reminders/{made['id']}/complete", json={})
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as reply:
        said = "".join(e.get("delta", "") for e in map(json.loads, filter(None, reply.iter_lines())) if e["type"] == "answer")
    assert said == "Nothing you have written down is still to book.", said
