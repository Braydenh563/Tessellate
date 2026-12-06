"""L-chat-321 (composer audit 2026-12-06 #5): a bare weekday in the present tense is recurring and is never given a date."""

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
