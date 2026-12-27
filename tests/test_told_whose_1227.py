"""A job is ticked or taken off only by words about that job: the same owner and the same thing (L-chat-7963, a review).

Each sentence is told to Chat with no model, and the notes and reminders are compared before and after a yes."""

from __future__ import annotations

import json

import pytest

from tessellate.core.database import Entry, Reminder
from tessellate.entry import manager

JOBS = ["buy milk", "fix the gate", "ring the bank", "call mum", "water the plants", "pay the plumber", "buy paint", "renew the bus pass",
        "take my dentist appointment", "go to the gym", "collect the parcel", "meeting with Priya", "call mum about the party", "buy oat cream"]


@pytest.fixture
def chat(client, session, monkeypatch):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    manager.create_entry(session, "# Todo\n\n" + "\n".join(f"- [ ] {j}" for j in JOBS))
    session.commit()

    def turn(question):
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as sent:
            events = [json.loads(line) for line in sent.iter_lines() if line]
        return "".join(e.get("delta", "") for e in events if e["type"] == "answer")

    def state():
        session.expire_all()
        return ([(e.id, e.content, e.deleted_at is None) for e in session.query(Entry).order_by(Entry.id)],
                [(r.text, r.done, r.due_at) for r in session.query(Reminder).order_by(Reminder.id)])

    turn.state = state
    return turn


def _leaves_the_list(chat, said, *never):
    """Said, then a yes: the answer offers none of `never`, and no job is ticked or taken off."""
    before = chat.state()
    answer = chat(said)
    assert chat.state() == before, answer
    for offer in ("Mark it done?", "Take it off your list?", "Mark both done?", "Which one is off?", *never):
        assert offer not in answer, answer
    chat("yes")
    lines = [line for _, content, live in chat.state()[0] if live for line in content.splitlines() if line.startswith("- [")]
    assert [line for line in lines if line.startswith("- [ ] ")][: len(JOBS)] == [f"- [ ] {j}" for j in JOBS], (answer, lines)


@pytest.mark.parametrize("said", [
    "Beth's dentist appointment is off", "his dentist appointment is cancelled", "their dentist appointment is off", "the kids' dentist appointment is off",
    "her dentist appointment is off", "Tom's meeting with Priya is off", "Jo's gym membership is cancelled", "not doing Sam's gym session",
    "the dentist appointment for Beth is off",
])
def test_another_persons_thing_is_not_called_off(chat, said):
    _leaves_the_list(chat, said)


@pytest.mark.parametrize("said", [
    "I bought almond milk", "I fixed the gate hinge", "I rang the food bank", "I called mum's doctor", "I watered Sam's plants", "I watered her plants",
    "I bought a painting for the hallway", "Tom's plumber is paid", "I renewed Jo's bus pass", "I posted a parcel", "I bought a car", "bought coconut milk", "I paid the plumber for Dad", "bought milk for Nina",
])
def test_a_narrower_thing_does_not_tick_the_plain_one(chat, said):
    _leaves_the_list(chat, said)


@pytest.mark.parametrize(("said", "job"), [("I bought cream", "buy oat cream"), ("bought the cream", "buy oat cream")])
def test_less_than_the_job_says_is_named_and_not_ticked(chat, said, job):
    before = chat.state()
    answer = chat(said)
    assert chat.state() == before and job in answer and "Mark it done?" not in answer, answer


@pytest.mark.parametrize("said", [
    "did the plumber cancel", "did the bank call back", "did the plumber reply", "did the dentist confirm yet", "did my mum ring", "did the gym email back",
    "did the plumber cancel?",
])
def test_whether_somebody_did_is_a_question(chat, said):
    _leaves_the_list(chat, said)


@pytest.mark.parametrize(("said", "job"), [
    ("I bought milk", "buy milk"), ("bought milk at the shop this morning", "buy milk"), ("I fixed the gate", "fix the gate"), ("I called mum", "call mum"),
    ("watered the plants yesterday", "water the plants"), ("I paid the plumber £80", "pay the plumber"), ("did the washing, paid the plumber", "pay the plumber"),
])
def test_the_thing_itself_is_still_offered(chat, said, job):
    answer = chat(said)
    assert job in answer and "done?" in answer, answer


def test_news_of_a_thing_is_not_added_to_the_list_it_is_on(chat):
    assert "Add it" not in chat("the bus was cancelled")


def test_every_way_of_asking_when_gets_the_times_as_chips():
    from tessellate.ai import composer_chips, composer_replies

    for lines in composer_replies.ASK_WHEN.values():
        for line in lines:
            assert composer_chips.asks_time(line.format(said="call the plumber")), line
