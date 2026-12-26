"""A weekday said with its date is one day (free roam, 2026-12-26).

"Flying out Friday 8 January" was read as two: next Friday, 1 January, and the 8th. An edited note offered to remind on
the first, a week early, and nothing said why.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import offers, recognise

NOW = datetime(2026, 12, 26, 22, 0)
EIGHTH = date(2027, 1, 8)


def _days(text: str) -> list[tuple[str, date]]:
    return [(s.text, s.value.date() if isinstance(s.value, datetime) else s.value) for s in recognise.recognise(text, now=NOW) if not s.rank and s.kind in ("date", "datetime")]


@pytest.mark.parametrize("said", [
    "Friday 8 January", "Friday, 8 January", "Fri 8 Jan at 7pm", "Friday the 8th of January", "Friday January 8", "Friday 8 January 2027", "Friday 8/1", "Friday 8th",
])
def test_a_weekday_and_its_date_are_one_day(said):
    assert _days(said) == [(said, EIGHTH)]


def test_two_days_stay_two():
    assert [day for _, day in _days("Friday and 8 January")] == [date(2027, 1, 1), EIGHTH]
    assert [day for _, day in _days("Friday")] == [date(2027, 1, 1)]


def test_a_number_that_is_never_that_weekday_leaves_the_weekday():
    assert [day for _, day in _days("Friday 32nd")] == [date(2027, 1, 1)]


def test_the_offers_on_a_note_name_only_the_days_it_names(session):
    made = [o["value"]["due_at"][:10] for o in offers.offers(session, "Booked the trip: flying out Friday 8 January, back Monday 11 January.", now=NOW) if o["kind"] == "reminder"]
    assert made == ["2027-01-08", "2027-01-11"]
