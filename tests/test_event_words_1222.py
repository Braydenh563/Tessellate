"""An event's words give a start and an end (L-general-4712), and only a doubt stops the sheet (L-general-4710)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import reading

NOW = datetime(2026, 12, 22, 10, 0)


def _read(text: str):
    return reading.read(text, now=NOW, context={"surface": "event"})


@pytest.mark.parametrize(("said", "title", "start", "end", "whole"), [
    ("Conference from 9am to 11am", "Conference", "2026-12-22 09:00", "2026-12-22 11:00", False),
    ("Conference 9-11am", "Conference", "2026-12-22 09:00", "2026-12-22 11:00", False),
    ("Conference from 9 to 11", "Conference", "2026-12-22 09:00", "2026-12-22 11:00", False),
    ("Meeting tomorrow 2pm till 4", "Meeting", "2026-12-23 14:00", "2026-12-23 16:00", False),
    ("Meeting 14:00-15:30", "Meeting", "2026-12-22 14:00", "2026-12-22 15:30", False),
    ("fair between 2 and 4 on saturday", "Fair", "2026-12-26 14:00", "2026-12-26 16:00", False),
    ("Party friday 10pm to 2am", "Party", "2026-12-25 22:00", "2026-12-26 02:00", False),
    ("Conference tomorrow at 3pm for 2 hours", "Conference", "2026-12-23 15:00", "2026-12-23 17:00", False),
    ("Offsite all day friday", "Offsite", "2026-12-25 00:00", "2026-12-25 23:59", True),
    ("Holiday 30 Dec to 2 Jan", "Holiday", "2026-12-30 00:00", "2027-01-02 23:59", True),
    ("Trip wed to sat", "Trip", "2026-12-23 00:00", "2026-12-26 23:59", True),
    ("Trip friday for 3 days", "Trip", "2026-12-25 00:00", "2026-12-27 23:59", True),
])
def test_a_start_and_an_end(said, title, start, end, whole):
    got = _read(said)
    slots = got.slots
    assert (slots["text"].lower(), str(slots["due_at"])[:16], str(slots["end_at"])[:16], slots["all_day"]) == (title.lower(), start, end, whole)
    assert got.question is None


def test_a_length_alone_waits_for_the_sheets_time():
    slots = _read("Call for half an hour").slots
    assert (slots["text"], slots["due_at"], slots["length"]) == ("Call", None, 30)


@pytest.mark.parametrize("said", ["Dentist", "Dentist friday", "Dentist at 3pm", "Read chapters 3 to 5"])
def test_words_with_no_doubt_ask_nothing(said):
    assert _read(said).question is None


def test_two_days_are_still_asked():
    assert _read("Lunch on friday or saturday at 3pm").question


def test_the_words_say_which_of_day_and_time_they_gave():
    assert [(s["day_said"], s["clock_said"]) for s in (_read(t).slots for t in ("Dentist friday", "Dentist at 3pm", "Dentist friday 3pm"))] == [
        (True, False), (False, True), (True, True)]


def test_every_span_is_where_its_words_are():
    for said in ("Conference from 9am to 11am on friday", "Trip friday for 3 days", "Offsite all day friday"):
        for span in _read(said).spans:
            assert said[span.start:span.end].strip() == span.text
