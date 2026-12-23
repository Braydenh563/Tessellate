"""A day or a month in the search box is a word as well as a date (audit 2026-12-22)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 12, 0)  # a Tuesday
NOTES = (
    "Thursday demo notes\n\nWe showed the board.",
    "Mum's birthday is on 3 January.",
    "Dentist invoice. Due in March.",
    "Ran the half marathon in October, a windy race.",
    "Bread: a sourdough loaf.",
)


@pytest.fixture()
def notebook(client, monkeypatch):
    #: One clock for the app and the rows' own stamps: the window "Tuesday" is that day's notes.
    pin_clock(monkeypatch, NOW.replace(tzinfo=timezone.utc))
    for text in NOTES:
        saved = client.post("/entries", json={"content": text})
        assert saved.status_code in (200, 201)
    return client


def _snippets(client, q: str) -> list[str]:
    return [f"{hit['title']} {hit['snippet']}" for hit in client.get("/search", params={"q": q, "hybrid": False}).json()["hits"]]


@pytest.mark.parametrize(
    ("q", "says"),
    [
        ("Thursday demo notes", "Thursday demo"),
        ("3 january", "3 January"),
        ("january", "3 January"),
        ('"january"', "3 January"),
        ("March", "Due in March"),
        ("race in october", "windy race"),
    ],
)
def test_a_note_that_says_the_date_is_found_by_it(notebook, q, says):
    found = _snippets(notebook, q)
    assert found and says in found[0], found


def test_the_notes_that_say_the_day_come_before_the_ones_written_then(notebook):
    notebook.post("/entries", json={"content": "Bins go out on Tuesday."})
    found = _snippets(notebook, "Tuesday")
    assert "Bins go out" in found[0]
    assert len(found) > 1


@pytest.mark.parametrize("q", ["what did I write in March", "notes from last week", "bread since october"])
def test_a_question_about_the_writing_stays_a_window(notebook, q):
    assert not any("Due in March" in text or "windy race" in text for text in _snippets(notebook, q))


def test_a_month_of_an_earlier_year_is_not_this_one_and_one_to_come_is(notebook):
    """"harbor in March" listed the note dated "12 March 2025" beside this March's; the trip planned for next
    January is what "january" is typed to find."""
    for text in ("Flight on 12 March 2025, seat 4A.", "Lisbon trip, January 2027."):
        notebook.post("/entries", json={"content": text})
    march = _snippets(notebook, "March")
    assert "Due in March" in march[0] and not any("Flight on" in text for text in march)
    assert any("Lisbon trip" in text for text in _snippets(notebook, "january"))
