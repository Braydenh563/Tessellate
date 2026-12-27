"""Only what is asserted changes anything, and only the thing that moved leaves a week."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import moved_line, moved_on, promises, study
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock
from tests.test_moved_on import _notes
from tests.test_moved_readers_1227 import _days, ask


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


DAY = "Pottery show on 29 December"
NEW = "Pottery show moved to 3 January"


@pytest.mark.parametrize(
    "said",
    [
        "I would love to go back to the pottery show on 29 December",
        "Pottery show is not back on for 29 December",
        "Pottery show on 29 December is off after all",
        "Pottery show on 29 December sounded fun after all",
        "The pottery show would have been on 29 December as originally planned",
        "Pottery show: the old date 29 December is scrapped",
        "The glazier got back to me on 29 December about the pottery show",
        "Pottery show isn't on again for 29 December",
    ],
)
def test_nothing_is_taken_back(said):
    assert (1, 2, 3) in _days(DAY, NEW, said)


@pytest.mark.parametrize(
    "said",
    [
        "Pilates with Ines is not called off",
        "Pilates with Ines will not be cancelled",
        "Pilates with Ines hasn't been cancelled",
        'Bo wrote "pilates with Ines is cancelled" for a laugh, it is not',
        "Pilates with Ines is cancelled unless the hall is warm",
        "Pilates with Ines is cancelled if it snows",
        "No pilates with Ines was cancelled",
    ],
)
def test_nothing_is_called_off(said):
    held = [*moved_on.read(_one(said))]
    assert not [f for f in held if f.kind == moved_on.OFF]


def _one(content):
    return _notes((1, content))[0]


@pytest.mark.parametrize("back", ["Band night is back on after all", "Band night is on again"])
def test_a_call_off_is_lifted_without_a_date(back):
    held = ("Band night on 29 December", "Band night is called off")
    assert _changes(*held)
    assert _changes(*held, back) == []


def _changes(*said):
    return moved_on.changes(_notes(*((10 - n, content) for n, content in enumerate(said))))


def _post(client, *notes):
    for note in notes:
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201


@pytest.mark.parametrize(
    ("notes", "kept", "gone"),
    [
        (("Dentist on 29 December and recycling on 29 December", "Dentist moved to 31 December"), "ecycling", "- Dentist on 29"),
        (("29 December: dentist, then collect the parcel", "Dentist moved to 31 December"), "ollect the parcel", "- 29 December: dentist"),
        (("Barber at 9 and Ines brunch on 30 December", "Ines brunch on 30 December is cancelled"), "arber", "Nothing is planned"),
        (("30 December: swim gala\n30 December: return library book", "Swim gala moved to 5 January"), "eturn library book", "- 30 December: swim"),
    ],
)
def test_only_what_moved_leaves_the_week(client, monkeypatch, notes, kept, gone):
    pin_clock(monkeypatch, datetime(2026, 12, 27, 9, tzinfo=SUITE_NOW.tzinfo))
    _post(client, *notes)
    said = ask(client, "What is on this week?")
    assert kept in said and gone not in said


@pytest.mark.parametrize(
    ("said", "done"),
    [
        ("Bo sent the kayak back to the hire shop", False),
        ("Bo took the kayak back to Ines", False),
        ("Bo hasn't brought the kayak back", False),
        ("Bo might bring the kayak back", False),
        ("Bo brought the kayak back to me", True),
        ("Got the kayak back from Bo", True),
    ],
)
def test_a_thing_is_back_only_when_it_came_to_me(session, said, done):
    for content in ("I need to get my kayak back from Bo", said):
        session.add(Entry(content=content, created_at=SUITE_NOW))
        session.commit()
    assert any("kayak" in p.what for p in promises.Ledger(session).of("open")) is not done


def test_a_part_with_another_day_leaves_with_what_moved():
    line = "Train to York on 31 December, back 4 January"
    assert moved_line.still(line, [(line, frozenset(study.content_stems("train York")), "")]) is None


def test_the_words_that_call_off_are_not_the_thing():
    assert _changes("Sack race on 30 December", "The sack race fell through")
