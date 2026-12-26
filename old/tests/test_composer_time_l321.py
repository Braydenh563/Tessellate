"""L-chat-321 (composer audit 2026-12-06 #5): a bare weekday in the present tense is recurring and is never given a date."""

import re

import pytest

from tessellate.ai import recognise


@pytest.mark.parametrize("text", ["Tutorials are on Friday in room 4.", "Monday: push", "- Wednesday: pull-ups", "Gym on Monday and Friday"])
def test_a_bare_present_weekday_is_a_habit(text):
    assert recognise.recurring_schedule(text)


@pytest.mark.parametrize("text", ["The exam is on Friday.", "Physio booked for Thursday."])
def test_a_single_dated_weekday_is_not(text):
    assert not recognise.recurring_schedule(text)


def test_a_recurring_weekday_in_an_old_note_is_never_pinned_to_a_date(client, session, monkeypatch):
    from datetime import datetime

    from tessellate.entry import manager
    from tests import _seed_1031c as c

    e = manager.create_entry(session, "Tutorials are on Friday in room 4.", category_name="Study", tags=[])
    e.created_at = e.updated_at = datetime(2026, 10, 22, 8, 0)
    session.commit()
    said = c.asker(client, monkeypatch, chat=True)("when are tutorials")[0]
    assert "Friday in room 4" in said
    assert "Friday 23 October" not in said
    assert "Friday 30 October" not in said


GYM = [
    ("2026-10-19T07:00", "Went to the gym this morning, legs day."),
    ("2026-10-24T09:00", "Skipped gym, knee hurts after the run yesterday. Physio booked for Thursday."),
]


@pytest.fixture
def gym(client, session, monkeypatch):
    from datetime import datetime

    from tessellate.entry import manager
    from tests import _seed_1031c as c

    for made, content in GYM:
        e = manager.create_entry(session, content, category_name="Health", tags=[])
        e.created_at = e.updated_at = datetime.fromisoformat(made)
    session.commit()
    return c.asker(client, monkeypatch, chat=True)


def test_this_morning_is_the_day_the_note_was_written_and_a_skip_is_no_visit(gym):
    said = gym("when did I last go to the gym")[0]
    assert "19 October" in said
    assert "skipped" not in said.lower()
    assert gym("how many times did I go to the gym")[0].count("19 October") == 1


def test_a_time_word_inside_a_clause_dates_that_clause_only(gym):
    said = gym("what happened with my knee")[0]
    #: Within the fortnight the weekday is said too (the owner, 2026-12-13): "a week ago, on Friday 23 October".
    assert re.search(r"after the run[^.]{0,32}23 October", said), said
    assert "23 October, you skipped" not in said


def test_booked_for_a_weekday_keeps_for(gym):
    assert "booked for Thursday 29 October" in gym("when is physio")[0]
