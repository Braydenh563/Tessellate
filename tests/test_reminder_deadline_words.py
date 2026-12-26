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
        #: The till is a thing, and a clock's own "at" leaves the "before" ahead of it alone.
        ("clean the till friday", "Clean the till"),
        ("check the till at 5pm", "Check the till"),
        ("write up what I did before at 5pm", "Write up what I did before"),
        #: The date's own "on" goes; a verb's stays.
        ("sign up for yoga on 5 january", "Sign up for yoga"),
        ("sign the form on 3/1", "Sign the form"),
        ("put the bins out on 5 january", "Put the bins out"),
        ("log on tomorrow", "Log on"),
    ],
)
def test_the_words_kept(said, kept):
    assert parse_reminder_text(said, NOW)["text"] == kept


@pytest.mark.parametrize(
    "said, hour",
    [("wake up 6:30 tomorrow", 6), ("wake me at 6 tomorrow", 6), ("wake up at 7 on monday", 7), ("wake up 6:30pm friday", 18),
     ("wake me at 7:30 tonight", 19), ("wake up at 11:45 tonight", 23), ("wake me up at 6:30 in the evening", 18), ("wake me at 12:30 tomorrow", 12)],
)
def test_waking_is_the_morning_unless_said(said, hour):
    assert parse_reminder_text(wake_me(said), NOW)["due_at"].hour == hour
