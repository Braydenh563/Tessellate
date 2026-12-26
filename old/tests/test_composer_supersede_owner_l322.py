"""L-chat-322 (composer audit 2026-12-06, #6): an older value is told only as the
same attribute of the same owner and the same value type."""

from __future__ import annotations

from datetime import date

from tessellate.ai import supersede

TODAY = date(2026, 12, 6)
TIMETABLE = {"content": "# University timetable semester 2\n\nI take four subjects.\n\n- COMP2511 lecture: Monday 10am, room K17", "created_at": "2026-10-27T09:00:00"}
LECTURE = {"content": "# COMP2511 lecture 5: design patterns\n\nDr Chen covered the observer pattern.", "created_at": "2026-11-02T09:00:00"}
MOSSY = {"content": "# Mossy the moss monster\n\nMossy is my moss monster. He was a gift from Priya on my birthday, 3 May.", "created_at": "2026-10-31T09:00:00"}
PRIYA = {"content": "# Priya\n\nPriya Raman is my friend. Her birthday is 14 February.", "created_at": "2026-11-04T09:00:00"}


def test_a_room_is_not_replaced_by_a_lecture_topic():
    assert supersede.current("what room is COMP2511 in", [TIMETABLE, LECTURE])[1] == []


def test_another_owner_birthday_is_no_older_value():
    assert supersede.older_dates("when is Priya's birthday", "14 February", [MOSSY, PRIYA], TODAY) == []


def test_the_same_owner_still_gets_the_older_date():
    old = {"content": "Priya's party is 5 May.", "created_at": "2026-10-01T09:00:00"}
    new = {"content": "Priya's party is 9 May.", "created_at": "2026-11-01T09:00:00"}
    found = supersede.older_dates("when is Priya's party", "9 May", [old, new], TODAY)
    assert [r.value for r in found] == ["5 May"]
