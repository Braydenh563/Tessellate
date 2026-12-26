"""A note's figure worked on by what the question adds: nights, a reading of one's own, a month's needs (L-chat-8402)."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import ask_worked

NOTES = [
    (1, "# Heating\n\nHad it serviced in March. Pressure should sit at 1.5 bar."),
    (2, "# Porto trip\n\nFlying 3 June. Hotel is Casa Azul, £120 a night."),
    (3, "# Budget\n\nRent £900, food £250, transport £80 a month. Trying to save £150."),
]


def words(text):
    return tuple(w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in {"the", "is", "a", "to", "in", "on", "for", "my", "s", "whats", "be"})


@pytest.fixture(autouse=True)
def _notes(monkeypatch):
    rows = [(i, c, words(c.split("\n")[0]), [s.strip() for s in re.split(r"(?<=\.) ", c.split("\n\n")[1])]) for i, c in NOTES]
    monkeypatch.setattr(ask_worked.ask_claim, "notes", lambda _s, _w: rows)


def said(q):
    got = ask_worked.said(None, q, datetime.datetime(2026, 12, 26), words)
    return got and (got[0], got[1])


@pytest.mark.parametrize("ask,lead,note", [
    ("how much is the hotel in porto for 4 nights", "£480: 4 nights at £120 a night.", 2),
    ("whats the pressure supposed to be on the heating, mines showing 0.75 is that bad", "1.5 bar. Yours at 0.75 is half of that, so yes, it's too low", 1),
    ("whats the heating pressure meant to be, mine shows 1.5", "1.5 bar. Yours at 1.5 is right where it should be.", 1),
    ("after rent food and transport and saving what i want, how much do i need coming in a month", "£1,380 a month: rent £900, food £250, transport £80 and savings £150.", 3),
    ("how much do i need a month for rent and food", "£1,150 a month: rent £900 and food £250.", 3),
])
def test_the_figure_is_worked_and_the_note_quoted(ask, lead, note):
    text, at = said(ask)
    assert text.startswith(lead) and at == note and "](#/notes/" in text


@pytest.mark.parametrize("ask", [
    "how much is the hotel in porto", "how much is the car for 4 days", "how much is the hotel in porto for 3 people",
    "what should the pressure be", "how much did i spend this month", "what am i doing for 2 weeks",
])
def test_what_no_note_prices_goes_on_to_the_other_readers(ask):
    assert said(ask) is None
