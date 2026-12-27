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
        #: Hub 24's review: words that only look like a day stay. "Call Sun 3pm" is kept whole: Sun is a name
        #: far more often than a verb is left with nothing to act on, and the day is still read.
        ("Call Sun 3pm", "Call Sun"),
        ("Get some sun 2pm", "Get some sun"),
        ("Protect from sun 2pm", "Protect from sun"),
        ("Lunch with Sun 1pm", "Lunch with Sun"),
        ("Where we sat 6pm", "Where we sat"),
        ("The couple to wed 3pm", "The couple to wed"),
        ("Visit Mr Sun 3pm", "Visit Mr Sun"),
        ("Book the SAT 9am", "Book the SAT"),
        ("Meet Wed 3pm planners", "Meet Wed planners"),
        #: A kept due day keeps the capital it had (only "end of", "next", "this" stay small).
        ("report due christmas", "Report due Christmas"),
        ("report due easter", "Report due Easter"),
        ("report due new year's eve", "Report due New year's eve"),
        ("report due good Friday", "Report due Good Friday"),
        ("report due mar 3", "Report due Mar 3"),
        ("report due end of month", "Report due end of month"),
        ("essay due next month", "Essay due next month"),
        ("essay due friday 5pm", "Essay due Friday"),
    ],
)
def test_the_words_left_are_the_thing_to_do(said, words):
    read = reminder_parser.read_by_rule(said, NOW)
    assert read and read["text"] == words, read
