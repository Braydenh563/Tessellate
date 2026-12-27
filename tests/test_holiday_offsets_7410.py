"""A day counted from a holiday is that day (L-chat-7410): "2 days before christmas" was read as before Christmas."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import recognise_windows
from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

TODAY = date(2026, 10, 14)


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


@pytest.mark.parametrize("said,day", [
    ("2 days before christmas", date(2026, 12, 23)), ("a week before christmas", date(2026, 12, 18)), ("10 days before halloween", date(2026, 10, 21)),
    ("three days after christmas", date(2026, 12, 28)), ("the day before christmas", date(2026, 12, 24)), ("the day after christmas", date(2026, 12, 26)),
    ("two weeks before last christmas", date(2025, 12, 11)), ("one day after next christmas", date(2026, 12, 26)), ("five days before new year", date(2026, 12, 27)),
    ("1 week after halloween", date(2026, 11, 7)),
])
def test_a_day_counted_from_a_holiday(said, day):
    assert recognise_windows.span(said, TODAY, "future") == (day, day, "day")


def test_the_holiday_alone_and_the_week_before_it_are_unchanged():
    assert recognise_windows.span("christmas", TODAY, "future")[0] == date(2026, 12, 25)
    first, last, _ = recognise_windows.span("the week before christmas", TODAY, "future")
    assert first < last


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
@pytest.mark.parametrize("asked,day", [
    ("2 days before christmas what is due", "23 Dec"), ("what is due 2 days before christmas", "23 Dec"), ("a week before christmas what is due", "18 Dec"),
    ("anything due the day after christmas", "26 Dec"),
])
def test_what_is_due_that_day_is_that_days_not_everything_up_to_the_holiday(client, book, box, asked, day):
    said = _ask(client, asked, **box)["text"]
    head = said.split("\n", 1)[0]
    assert day in head and "14 Oct" not in head, said
