"""Composer audit-1221 findings (LEDGER L-chat-2228..2232). Fixed clock."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = dt.datetime(2026, 10, 29, 10, 0, 0)
D = dt.datetime


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def build(notes):
        for text, when in notes:
            entry = manager.create_entry(session, text, "Personal")
            entry.created_at = entry.updated_at = when
        session.commit()

        def go(question: str, chat: bool = False) -> str:
            kw = {} if chat else {"notes_only": True, "answer_from": "notes"}
            return _ask(client, question, **kw)["text"]

        return go

    return build


MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])


@MODES
def test_2228_when_trip_starts(notebook, chat):
    go = notebook([
        ("# Mexico trip\n\nFlights booked. The trip starts on 14 November 2026.", D(2026, 10, 20, 9)),
        ("# Spanish tutor\n\nLesson on Tuesdays before the Mexico trip starts to feel real.", D(2026, 10, 21, 9)),
    ])
    t = go("when does the Mexico trip start", chat)
    assert "14 November" in t and "tutor" not in t.lower()


@MODES
def test_2228_how_much_rent(notebook, chat):
    go = notebook([
        ("# Savings\n\nSaved 2,000 this year towards the car.", D(2026, 10, 20, 9)),
        ("# Flat\n\nRent is 950 a month, paid on the 1st.", D(2026, 10, 21, 9)),
    ])
    t = go("how much is rent", chat)
    assert "950" in t and t.index("950") < (t.index("2,000") if "2,000" in t else 10**6)


@MODES
def test_2228_meeting_time(notebook, chat):
    go = notebook([
        ("# Meeting with Sam\n\nMeet Sam on Friday at 3pm in the cafe.", D(2026, 10, 21, 9)),
    ])
    t = go("what time is the meeting with Sam", chat)
    assert "3pm" in t.replace(" ", "").lower() or "3 pm" in t.lower()
    assert "no time" not in t.lower()


@MODES
def test_2229_bare_amount_paid(notebook, chat):
    go = notebook([("Paid electricity 84.20 on Monday.", D(2026, 10, 21, 9))])
    t = go("what did I pay for electricity", chat)
    assert "84.20" in t and "no amounts" not in t


@MODES
def test_2229_subscriptions_total(notebook, chat):
    go = notebook([("Subscriptions\n- Netflix 10.99\n- Spotify 11.99\n- iCloud 2.99", D(2026, 10, 22, 9))])
    t = go("how much do I spend on subscriptions", chat)
    assert "25.97" in t and "no amounts" not in t and "could not tell" not in t


@MODES
@pytest.mark.parametrize("body", ["# Meeting with Sam\n\n- agreed agenda\n- 3pm, room 2", "# Meeting with Sam\n\nAgreed the agenda.\n\nWhen: 3pm in the library."])
def test_2400_meeting_time_beats_the_agenda_line(notebook, chat, body):
    go = notebook([(body, D(2026, 10, 21, 9)), ("# Lunch with Sam\n\nLunch at 1pm.", D(2026, 10, 22, 9))])
    t = go("what time is the meeting with Sam", chat)
    assert "3pm" in t and t.index("3pm") < (t.index("agreed") if "agreed" in t else 10**6) and "1pm" not in t
