""" "What do I need to do?" names every open job once: reminders, tick boxes, what was promised, and what a note says is
still needed. It named only the first two, so "I promised Priya I'd send the budget" was never among them."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

NOTES = [
    "# House list\n\n- [ ] call the plumber\n- [x] buy stamps",
    "I promised Priya I'd send the budget on Friday.",
    "I need to call the vet about Biscuit's tablets.",
    "I want to learn the cello one day.",
    "You have to boil the beans first.",
]


@pytest.fixture
def left(client, session):
    def ask(question: str, *more: str) -> str:
        for body in (*NOTES, *more):
            manager.create_entry(session, body)
        session.commit()
        client.post("/reminders", json={"text": "pay the plumber", "due_at": "2099-01-04T09:00:00"})
        return _ask(client, question, history=[])["text"]

    return ask


@pytest.mark.parametrize("question", ["what do I need to do?", "what's still open?", "what's left to do?"])
def test_a_promise_and_a_need_are_among_what_is_left(left, question):
    said = left(question)
    for job in ("call the plumber", "pay the plumber", "**Priya**: send the budget", "Call the vet about Biscuit's tablets"):
        assert said.count(job) == 1, (job, said)
    assert "one reminder" in said.lower() and "one promise" in said and "one other thing you need to do" in said, said
    assert "stamps" not in said and "cello" not in said and "beans" not in said, said


def test_a_job_in_two_places_is_named_once(left):
    said = left("what do I need to do?", "I promised Lena I'd return the ladder.\n\n- [ ] return the ladder to Lena", "I need to pay the plumber.")
    assert said.count("ladder to Lena") == 1 and "**Lena**" not in said, said
    assert said.lower().count("pay the plumber") == 1, said


def test_what_a_later_note_says_is_done_is_not_left(left):
    said = left("what do I need to do?", "Called the vet, tablets are ready.", "Sent Priya the budget.")
    assert "vet" not in said and "budget" not in said, said


def test_what_was_ticked_in_chat_is_not_left(left, client):
    said = left("what do I need to do?")
    assert "vet" in said
    offered = _ask(client, "I called the vet", history=[])["text"]
    _ask(client, "yes", history=[{"question": "I called the vet", "answer": offered}])
    assert "vet" not in _ask(client, "what do I need to do?", history=[])["text"]


def test_only_a_promise_left_is_said_as_such(client, session):
    manager.create_entry(session, NOTES[1])
    session.commit()
    said = _ask(client, "what do I need to do?", history=[])["text"]
    assert said.startswith("One promise is still open.") and "checklist" not in said, said


@pytest.mark.parametrize(("question", "first"), [("what do I need to do?", "Tick off pay the plumber"), ("what did I promise Priya?", "Tick off send the budget")])
def test_the_next_step_under_a_list_of_jobs_is_to_do_one(left, client, question, first):
    left(question)

    def events(asked: str) -> list[dict]:
        with client.stream("POST", "/chat/stream", json={"question": asked, "use_tools": False}) as reply:
            return [json.loads(line) for line in reply.iter_lines() if line]

    asks = [a for e in events(question) if e["type"] == "offer" for a in [*e["offer"].get("asks", []), *(b for o in e["offer"].get("also", []) for b in o.get("asks", []))]]
    assert first in asks and not any("per week" in a for a in asks), asks
    assert any(e["type"] == "act" for e in events(first)), "the chip does what it says"


@pytest.mark.parametrize("question", ["what do I still have to do for Priya?", "anything outstanding with Priya?", "is there anything still open with Priya?"])
def test_what_is_open_with_one_person_is_every_job_of_theirs(left, question):
    """The first gave the whole list the job stood on, the other person's lines too."""
    said = left(question, "# Work list\n\n- [ ] Ask Priya about the venue\n- [ ] order toner")
    assert "You owe Priya two things" in said and "Ask about the venue" in said and "Send the budget" in said, said
    assert "toner" not in said, said


def test_what_a_thing_needs_is_not_read_as_a_persons(left):
    assert "You owe" not in left("what do I still have to do for the party?", "# Party\n\n- [ ] buy balloons")
