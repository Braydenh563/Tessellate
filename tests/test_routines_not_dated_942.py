"""L-chat-942: a routine is what usually happens, never that date's item; free or busy compares the asked part of the day."""

from __future__ import annotations

from tessellate.entry import manager
from tests._r5_1108 import driver


def _seed(session):
    for title, body in [
        ("Gym", "Decided to drop the Friday gym session. Monday legs, Wednesday push, Friday pull."),
        ("Uni", "Lectures Monday 1pm. Tutorial Thursday 2pm."),
        ("Work", "Bunnings roster most weeks: Saturday 9 to 5."),
    ]:
        manager.create_entry(session, f"# {title}\n\n{body}", category_name="Uncategorised")


def test_a_routine_is_said_under_usually(client, session, monkeypatch):
    ask = driver(client, session, monkeypatch)
    _seed(session)
    said = ask("what is on friday")["text"]
    assert said.startswith("Nothing is dated Friday 13 November."), said
    assert "Usually:" in said and "Friday pull" in said, said
    assert "dated item" not in said, said


def test_a_most_weeks_roster_is_never_a_dated_item(client, session, monkeypatch):
    ask = driver(client, session, monkeypatch)
    _seed(session)
    assert "Bunnings" not in ask("what's on 3 january")["text"]


def test_free_on_the_asked_part_of_the_day(client, session, monkeypatch):
    ask = driver(client, session, monkeypatch)
    _seed(session)
    said = ask("am I free on thursday night")["text"]
    assert said.startswith("Yes, nothing is dated on the night of Thursday 12 November"), said
    assert ask("am I free on thursday")["text"].startswith("No."), said
