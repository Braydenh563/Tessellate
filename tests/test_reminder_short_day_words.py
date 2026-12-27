"""A short weekday that is also an English word ("sat", "sun", "wed") beside a clock is the day, so it leaves the
reminder's words; and a title that keeps "due ..." does not put a capital on "end of month" (free roam Sonnet 15)."""

from datetime import datetime, timezone

import pytest

from tessellate.ai import reminder_parser

NOW = datetime(2026, 12, 27, 8, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ("Dinner 7pm sat", "Dinner"),
        ("Dinner sat 7pm", "Dinner"),
        ("Brunch 11am sun.", "Brunch"),
        ("Call mum 6pm on wed", "Call mum"),
        ("Buy a sun hat 3pm", "Buy a sun hat"),
        ("report due end of month", "Report due end of month"),
        ("essay due next month", "Essay due next month"),
        ("essay due friday 5pm", "Essay due Friday"),
    ],
)
def test_the_words_left_are_the_thing_to_do(said, words):
    read = reminder_parser.read_by_rule(said, NOW)
    assert read and read["text"] == words, read
