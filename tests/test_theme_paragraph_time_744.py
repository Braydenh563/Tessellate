"""L-general-744 (INBOX 1339): a theme paragraph names title-less notes by a
quote of their own words, and a note from July that says "this week" must not
say it as if it were this week: it is named by its day. The clock is a
parameter (`today`), never the real one."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import composer_frame, composer_note_time
from tessellate.ai.composer_frame import Group

TODAY = dt.date(2026, 10, 21)


def _note(i: int, content: str, day: dt.date) -> dict:
    return {"id": i, "content": content, "created_at": f"{day.isoformat()}T09:00:00"}


NOTES = [
    _note(1, "your uni days this week are Tuesday and Thursday #university", dt.date(2026, 7, 17)),
    _note(2, "Cloud computing is the delivery of computing services #university", dt.date(2026, 7, 20)),
    _note(3, "Tomorrow I have three lectures for cloud #university", dt.date(2026, 7, 22)),
]


def test_relative_time_in_a_quoted_name_is_found():
    assert [composer_note_time.says_relative_time(n) for n in NOTES] == [True, False, True]
    assert not composer_note_time.says_relative_time(_note(4, "# Uni timetable\n\nMy uni days this week are Tuesday", TODAY))


def test_a_stale_name_is_said_by_its_day_in_the_theme_line():
    group = Group(ids=[1, 2, 3], name="university", joined_by="share #university", band="also")
    plain = composer_frame.group_line(group, NOTES, "uni")
    assert "this week" in plain and "Tomorrow" in plain  # the bug: the quote said as if now
    stale = frozenset(n["id"] for n in NOTES if composer_note_time.says_relative_time(n))
    fixed = composer_frame.group_line(group, NOTES, "uni", by_day=stale)
    assert "this week" not in fixed and "omorrow" not in fixed
    #: Moved from the base: two notes of one month are told apart by their first words, not by the day alone.
    assert "your note “your uni days…” of 17 July" in fixed and "your note “I have three…” of 22 July" in fixed
