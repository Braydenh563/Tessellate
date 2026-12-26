"""A reminder's own words lose "before" and "until" with the time they led, and keep a verb's "on"."""

from datetime import datetime

import pytest

from tessellate.ai.recognise_reminders import parse_reminder_text

NOW = datetime(2026, 12, 26, 14, 30)


@pytest.mark.parametrize(
    "said, kept",
    [
        ("finish slides before friday", "Finish slides"),
        ("before 5pm send report", "Send report"),
        ("keep the oven on until 5pm", "Keep the oven on"),
        ("pay the bill no later than monday", "Pay the bill"),
        ("turn the oven on tomorrow", "Turn the oven on"),
        ("switch the heating on at 6pm", "Switch the heating on"),
        ("call dad (friday)", "Call dad"),
        ("call mum on friday", "Call mum"),
    ],
)
def test_the_words_kept(said, kept):
    assert parse_reminder_text(said, NOW)["text"] == kept
