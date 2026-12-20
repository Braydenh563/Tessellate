"""L-chat-735: a reminder is said as a reminder and its due date is never a writing date. Each answer is read aloud in the
assertion. Fixed clock (Sunday 20 December 2026)."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


def _said(client, session, monkeypatch, question: str) -> str:
    pin_clock(monkeypatch, NOW)
    seed(session)
    return turns(client, question)[0]["text"]


def test_a_person_only_a_reminder_names_is_a_reminder():
    from datetime import date

    from tessellate.ai import composer_item_words as words
    from tessellate.ai.composer_digest_sentences import _day

    class View:
        kind, due = "reminder", date(2026, 12, 22)

    today = date(2026, 12, 20)
    #: Read aloud: "Priya comes up once, due 22 December: Call Priya about the venue."
    assert words.who_once(View, "Priya", "Call Priya about the venue", today, _day) == "Priya comes up once, due 22 December: Call Priya about the venue."
    #: Read aloud: "It's the only reminder that names Priya."
    assert words.as_kind("It's the only note that names Priya.", View) == "It's the only reminder that names Priya."
    assert words.as_kind("It's the only note that names Priya.", type("N", (), {"kind": "note"})) == "It's the only note that names Priya."


def test_a_due_date_does_not_feed_first_and_last_mentioned(client, session, monkeypatch):
    said = _said(client, session, monkeypatch, "who is Sam?")
    #: Read aloud: "... First mentioned 22 November, last 6 December." (the reminder is due 1 January 2027)
    assert "First mentioned 22 November, last 6 December" in said, said
    assert "2027" not in said, said


def test_latest_on_a_reminder_says_due_not_written(client, session, monkeypatch):
    said = _said(client, session, monkeypatch, "what is the latest on the assignment")
    #: Read aloud: "Submit database assignment 2, due 23 December."
    assert said.startswith("Submit database assignment 2, due 23 December."), said
    assert "written" not in said and "one note" not in said, said
