"""L-chat-760, L-chat-761: with a model up, the facts it is handed are the composed answer in full, and a reply
that only says nothing was found never stands over facts that hold something."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import fact_check
from tessellate.core.database import Entry, Reminder
from tests._clock import pin_clock
from tests.test_model_writes_facts_1027 import _prompt, _stream

NOW = datetime(2026, 12, 21, 9, 30)


def test_when_is_hands_the_model_the_reminder_and_the_note(ai_client, fake_ollama, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    session.add(Entry(content="Jess's birthday party is on Saturday 2 January at her place in Leederville."))
    session.add(Reminder(text="Buy a dessert for Jess's party", due_at=datetime(2027, 1, 1, 4, 0)))
    session.commit()
    fake_ollama.librarian_reply = "x"
    _stream(ai_client, "when is Jess's party?", False)
    prompt = _prompt(fake_ollama)
    assert "Friday 1 January 2027 at 4am" in prompt and "Saturday 2 January at her place in Leederville" in prompt, prompt


def test_a_miss_reply_does_not_stand_over_the_weeks_table(ai_client, fake_ollama, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    session.add(Entry(content="Rent is due on the first of each month"))
    session.add(Reminder(text="Call mum", due_at=datetime(2026, 12, 23, 9, 0)))
    session.commit()
    fake_ollama.librarian_reply = "I could not find anything in your notes about that."
    for use_tools in (False, True):
        _events, answer = _stream(ai_client, "what's due this week?", use_tools)
        assert "could not find" not in answer and "Call mum" in answer, answer


def test_a_miss_reply_stands_over_facts_that_say_nothing():
    miss = "I could not find anything in your notes about that."
    assert not fact_check._denies_facts(miss, "You have no reminders waiting.", "what is due?")  # noqa: SLF001
    assert fact_check._denies_facts(miss, "You have one reminder waiting.\n\n| a | b |", "what is due?")  # noqa: SLF001
