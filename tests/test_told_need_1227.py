"""A thing still to do, told to Chat with no model ("i need to buy milk n eggs"): a yes sets the reminder it offers, and the
words are not searched for. Found by a tester: the yes was answered "Okay. Anything you want to look up?"."""

from __future__ import annotations

import json

import pytest

from tessellate.core.database import Entry, Reminder
from tessellate.entry import manager


@pytest.fixture()
def say(client, session, monkeypatch):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    manager.create_entry(session, "# Weeknight dinners\n\nBuy small, label with the month. Miso salmon, egg fried rice with two eggs and a splash of milk.")
    session.commit()
    past: list[dict] = []

    def ask(question: str) -> str:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": past}) as reply:
            answer = "".join(e.get("delta", "") for e in map(json.loads, filter(None, reply.iter_lines())) if e["type"] == "answer")
        past.append({"question": question, "answer": answer})
        return answer

    return ask


@pytest.mark.parametrize(("told", "asked", "kept"), [
    ("i need to buy milk n eggs and book a haircut", "buy milk n eggs and book a haircut tomorrow at 9", "buy milk n eggs and book a haircut"),
    ("I need to buy milk and eggs", "buy milk and eggs tomorrow at 9", "buy milk and eggs"),
    ("I still have to renew my passport", "renew your passport tomorrow at 9", "renew my passport"),
    ("I need to call the plumber tomorrow", "call the plumber tomorrow", "call the plumber"),
])
def test_a_yes_sets_the_reminder_a_told_job_is_offered(say, session, told, asked, kept):
    assert say(told) == f"That sounds like something to do.\n\nShall I remind you to {asked}?"
    assert session.query(Reminder).count() == 0
    said = say("yes")
    assert [r.text.lower() for r in session.query(Reminder)] == [kept], said


def test_a_no_sets_nothing(say, session):
    say("I need to buy milk")
    say("no")
    assert session.query(Reminder).count() == 0


@pytest.mark.parametrize("told", ["I need to book the ferry tickets", "i have to book the ferry"])
def test_a_job_on_the_list_is_said_to_be_there(say, client, told):
    client.post("/reminders", json={"text": "Book the ferry tickets", "due_at": "2099-01-04T09:00:00"})
    said = say(told)
    assert "Book the ferry tickets" in said and said.endswith("is on your list already."), said


@pytest.mark.parametrize(("told", "opens"), [
    ("i told lena id send her the holiday pics by friday", "That is a promise to Lena, due "),
    ("I promised Sam I'd bring the cake", "That is a promise to Sam."),
])
def test_a_promise_told_to_chat_is_offered_to_be_kept(say, session, told, opens):
    said = say(told)
    assert said.startswith(opens) and said.endswith("Save it as a note?"), said
    say("yes")
    session.expire_all()
    assert session.query(Entry).filter(Entry.content == told).count() == 1
    again = say(told)
    assert again.endswith("is on your list already."), again
