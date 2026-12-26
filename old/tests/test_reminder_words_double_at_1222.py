"""A place word said before the day ("golf at tomorrow 11am at the park") does not stay behind when the day is cut out."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai.recognise_reminders import parse_reminder_text

NOW = datetime(2026, 12, 22, 14, 0)


@pytest.mark.parametrize(
    ("said", "words", "due"),
    [
        ("I'm going to play golf at tomorrow 11am at the park", "I'm going to play golf at the park", "2026-12-23 11:00"),
        ("golf at 11am tomorrow at the park", "Golf at the park", "2026-12-23 11:00"),
        ("meet Sam on tomorrow at 3pm at the cafe", "Meet Sam at the cafe", "2026-12-23 15:00"),
        ("meeting on at friday 2pm in room 4", "Meeting in room 4", "2026-12-25 14:00"),
        ("lunch with Ana by at noon tomorrow at the pier", "Lunch with Ana at the pier", "2026-12-23 12:00"),
        #: The verb's own word stays.
        ("log on tomorrow at 9am at the library", "Log on at the library", "2026-12-23 09:00"),
        ("drop the car in on monday in town", "Drop the car in in town", "2026-12-28 09:00"),
        ("look at the report on friday", "Look at the report", "2026-12-25 09:00"),
    ],
)
def test_the_words_left_read_as_a_sentence(said, words, due):
    read = parse_reminder_text(said, NOW)
    assert read["text"] == words
    assert str(read["due_at"])[:16] == due
