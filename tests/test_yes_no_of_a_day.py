"""A yes or no question with a day is answered from the notes of that day (L-chat-9655).

"Did we move house in June" said nothing was found about "house in June" over a note of 20 June saying so.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock
from tests.test_composer_frame_1110 import _ask

NOW = datetime(2026, 12, 26, 12, 0)


@pytest.fixture(autouse=True)
def _day(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _notes(client, session, *notes):
    for day, text in notes:
        made = client.post("/entries", json={"content": text})
        session.query(Entry).filter(Entry.id == made.json()["id"]).update({"created_at": datetime.fromisoformat(day)}, synchronize_session=False)
        session.commit()


@pytest.mark.parametrize("day, note, question", (
    ("2026-06-20T12:00:00", "We moved house today.", "did we move house in June"),
    ("2026-12-25T12:00:00", "Walked the dog along the river.", "did I walk the dog yesterday"),
    ("2026-12-26T09:00:00", "Paid the plumber.", "did I pay the plumber today"),
    ("2026-11-03T09:00:00", "Booked the ferry.", "did we book the ferry in November"),
))
def test_the_note_of_that_day_answers(client, session, day, note, question):
    _notes(client, session, (day, note))
    assert _ask(client, question, [])["text"].startswith("Yes"), question


@pytest.mark.parametrize("question", ("did we move house in March", "did I walk the dog yesterday"))
def test_a_note_of_another_day_is_no_yes(client, session, question):
    _notes(client, session, ("2026-06-20T12:00:00", "We moved house today."), ("2026-12-01T12:00:00", "Walked the dog along the river."))
    assert not _ask(client, question, [])["text"].startswith("Yes")
