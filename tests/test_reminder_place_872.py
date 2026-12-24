"""A place named without a cue is read from free text (L-chat-872): "at Main Street Clinic", "in Leeds".

Only a capitalised name after "at" or "in" counts, never a time, a day, a month or a holiday, and
an explicit "location:" always wins. The title keeps its words when nothing is cut.
"""

from __future__ import annotations

import pytest

from tessellate.ai import reminder_detail


@pytest.mark.parametrize(("said", "title", "place"), [
    ("call the dentist at Main Street Clinic", "call the dentist", "Main Street Clinic"),
    ("meet Sam in Leeds tomorrow", "meet Sam tomorrow", "Leeds"),
    ("pick up the parcel at Sam's", "pick up the parcel", "Sam's"),
])
def test_a_capitalised_place_after_at_or_in_is_the_location(said, title, place):
    text, found = reminder_detail.split(said)
    assert found.get("location") == place and text == title


@pytest.mark.parametrize("said", [
    "call mum at 9am", "pay rent in March", "see Sam at Christmas", "dinner at the pub", "buy milk at 5",
    "lunch in Friday", "review the plan at Monday standup",
])
def test_a_time_a_day_a_month_or_lowercase_words_are_not_a_place(said):
    assert "location" not in reminder_detail.split(said)[1]


def test_an_explicit_location_wins_over_a_guess():
    _, found = reminder_detail.split("dentist at Oak Clinic; location: Main street")
    assert found["location"] == "Main street"


def test_people_and_place_are_both_read():
    _, found = reminder_detail.split("lunch with Ana and Tom at Cafe Nero")
    assert found == {"people": ["Ana", "Tom"], "location": "Cafe Nero"}
