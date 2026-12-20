"""L-chat-949: a message that ends in a question clause is a question, answered from that clause; "never mind" closes
the slot and says Okay."""

import datetime as dt

from tessellate.ai import composer_long
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

LEAD_IN = "i need to figure out what to study this week, what exams are coming up?"


def test_a_first_person_lead_in_before_a_question_clause_is_a_question():
    reading = composer_long.read(LEAD_IN)
    assert not reading.statement
    assert reading.question.lower().startswith("what exams are coming up")


def test_a_story_with_a_hedged_question_mark_stays_a_statement():
    assert composer_long.read("I was thinking about the launch, maybe January?").question.startswith("I was")


def test_the_lead_in_ask_is_answered_not_offered_as_a_journal_entry(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 19, 9, 0))
    manager.create_entry(session, "# Exams\n\nStats exam on 12 January at 9am in Hall 2.", "Uni")
    session.commit()
    said = _chat(client, LEAD_IN)["text"]
    assert "journal entry" not in said and "12 January" in said, said


def test_never_mind_with_nothing_open_says_okay(client):
    assert _chat(client, "actually never mind")["text"].strip() == "Okay."
    assert _chat(client, "forget it")["text"].strip() == "Okay."
