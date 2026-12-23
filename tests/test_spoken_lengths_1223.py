"""L-general-3760, L-general-3271: lengths in number words are read whole, and
"tonight at 1" is the small hours."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import recognise

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)  # a Tuesday


@pytest.mark.parametrize(("said", "minutes"), [
    ("in twenty five minutes", 25),
    ("in twenty-five minutes", 25),
    ("in fifty-five minutes", 55),
    ("in seventeen minutes", 17),
    ("in one hundred and twenty minutes", 120),
    ("twenty five minutes from now", 25),
    ("in a quarter of an hour", 15),
    ("in three quarters of an hour", 45),
])
def test_a_spoken_offset_is_read_whole(said, minutes):
    assert recognise.resolve(said, NOW) == NOW + timedelta(minutes=minutes)


@pytest.mark.parametrize(("said", "span"), [
    ("twenty five days", timedelta(days=25)),
    ("a quarter of an hour", timedelta(minutes=15)),
    ("three quarters of an hour", timedelta(minutes=45)),
])
def test_a_spoken_length_is_read_whole(said, span):
    found = [s for s in recognise.recognise(said, now=NOW) if s.kind == "duration"]
    assert [(s.text, s.value) for s in found] == [(said, span)]


@pytest.mark.parametrize(("said", "day", "hour"), [
    ("tonight at 1", 23, 1),
    ("at 1 tonight", 23, 1),
    ("tonight at 1am", 23, 1),
    ("tonight at 12", 23, 0),
    ("friday night at 1", 26, 1),
    ("tonight at 9", 22, 21),
    ("tonight at 1pm", 22, 13),
])
def test_the_small_hours_of_tonight(said, day, hour):
    at = recognise.resolve(said, NOW)
    assert (at.day, at.hour) == (day, hour), at
    spans = [s for s in recognise.recognise(said, now=NOW) if s.kind == "datetime"]
    assert [(s.value.day, s.value.hour) for s in spans] == [(day, hour)], spans


def test_said_after_midnight_it_is_still_this_night():
    at = recognise.resolve("tonight at 1", NOW.replace(hour=0, minute=30))
    assert (at.day, at.hour) == (22, 1)
