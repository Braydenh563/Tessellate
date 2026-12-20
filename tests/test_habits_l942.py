"""L-chat-942: a weekday word in a note is a habit, shown under "Usually", never a dated agenda item; "am I free on
thursday night" compares the part of the day with the times of the items."""

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._ask_set import _ask
from tests._clock import pin_clock

SUNDAY = dt.datetime(2026, 12, 20, 10, 0)


@pytest.fixture
def notes(client, session, monkeypatch):
    pin_clock(monkeypatch, SUNDAY)
    for cat, body in (
        ("Health", "# Gym\n\nMonday legs, Wednesday push, Friday pull. Most weeks I train three times."),
        ("Uni", "# Timetable\n\nLectures Monday 1pm. Tutorial Thursday 2pm at room B12."),
        ("Work", "# Roster\n\nEvery Monday I close the shop."),
        ("Uni", "# Meeting\n\nTeam meeting on 22 December at 3pm."),
    ):
        manager.create_entry(session, body, cat)
    session.commit()
    return client


def test_tomorrow_lists_habits_under_usually_not_as_dated_items(notes):
    text = _ask(notes, "do I have anything on tomorrow", [])["text"]
    assert text.startswith("Nothing is dated tomorrow")
    assert "**Usually**" in text and "close the shop" in text
    assert "dated item" not in text


def test_free_on_thursday_night_is_not_blocked_by_a_two_pm_item(notes):
    assert _ask(notes, "am I free on thursday night", [])["text"].startswith("Yes")


def test_a_dated_item_still_blocks_its_day(notes):
    assert _ask(notes, "am I free on 22 december", [])["text"].startswith("No")
