"""A reminder's own words lose "before" and "until" with the time they led, and keep a verb's "on"."""

from datetime import datetime

import pytest

from tessellate.ai.recognise_reminders import parse_reminder_text, wake_me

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
        ("can you remind me to call Jo at 5", "Call Jo"),
        ("could you please remind me about the bins at 7pm", "The bins"),
        ("don't forget to email Sue friday", "Email Sue"),
        ("todo: water plants tomorrow", "Water plants"),
        ("Tomorrow: dentist 2pm!", "Dentist!"),
    ],
)
def test_the_words_kept(said, kept):
    assert parse_reminder_text(said, NOW)["text"] == kept


@pytest.mark.parametrize(
    "said, hour",
    [("wake up 6:30 tomorrow", 6), ("wake me at 6 tomorrow", 6), ("wake up at 7 on monday", 7), ("wake up 6:30pm friday", 18)],
)
def test_waking_is_the_morning_unless_said(said, hour):
    assert parse_reminder_text(wake_me(said), NOW)["due_at"].hour == hour
