"""A bare hour is read as a person means it, and the other half of the day is one press (L-general-6351's branch)."""

from datetime import datetime

import pytest

from tessellate.ai import reading, recognise_reminders
from tessellate.entry import timewords

NOW = datetime(2026, 10, 21, 10, 0)  # a Wednesday


@pytest.mark.parametrize("said, hour", [
    ("halloween party at 7", 19),
    ("dinner with Sam friday at 7", 19),
    ("concert on saturday at 8", 20),
    ("every friday at 7 pub quiz", 19),
    ("call mum tomorrow at 7", 19),
    ("wake up at 6", 6),
    ("breakfast friday at 9", 9),
    ("meeting friday at 9", 9),
    ("dentist on halloween at 9", 9),
    ("dentist friday at 3", 15),
    ("halloween party at 7am", 7),
    ("halloween party at 7 am", 7),
    ("run at 6 am", 6),
    ("standup at 7 pm", 19),
    ("meeting tomorrow by 8 p.m.", 20),
    ("dinner friday at 07:30", 7),
    ("email the band about the gig monday at 9", 9),
])
def test_the_half_is_what_the_words_are_about(said, hour):
    assert recognise_reminders.parse_reminder_text(said, NOW)["due_at"].hour == hour


def test_two_things_in_one_note_do_not_read_each_others_hour():
    found = timewords.find("Halloween party on 31 October at 7\nDentist on 30 October at 9", NOW)
    assert [f.time.hour for f in found] == [19, 9]


@pytest.mark.parametrize("surface", ["reminder", "event"])
@pytest.mark.parametrize("said, flipped", [
    ("halloween party at 7", "halloween party at 7 am"),
    ("meeting friday 9", "meeting friday 9 pm"),
    ("breakfast at 8 with 9 people", "breakfast at 8 pm with 9 people"),
    ("dinner friday at 7:30 with Sam", "dinner friday at 7:30 am with Sam"),
])
def test_the_other_half_is_one_press_and_reads_back(surface, said, flipped):
    context = {"surface": surface, "locale": "en-NZ"}
    first = reading.read(said, now=NOW, context=context).slots
    half = first["half"]
    assert f"{said[:half['at']]} {half['add']}{said[half['at']:]}" == flipped
    second = reading.read(flipped, now=NOW, context=context).slots
    assert abs(second["due_at"].hour - first["due_at"].hour) == 12 and "half" not in second


@pytest.mark.parametrize("said", ["party at 7pm", "party tonight at 8", "dentist friday at 3", "train friday at 07:15", "lunch friday at 12"])
def test_nothing_is_offered_where_the_half_was_said_or_is_plain(said):
    assert "half" not in reading.read(said, now=NOW, context={"surface": "reminder", "locale": "en-NZ"}).slots
