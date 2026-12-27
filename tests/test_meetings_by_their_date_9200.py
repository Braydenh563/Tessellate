"""Meetings are asked for and counted by their own date, not by when the note was written (L-chat-9200)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import parity_reads, stats_ask
from tests.test_meetings_ask_1226 import _notebook  # noqa: F401

SYNC28 = "[Harbour sync](#/notes/3), Monday 28 December at 14:00"


@pytest.mark.parametrize("asked", ["when is my next meeting on Monday", "when is my next meeting next week"])
def test_the_next_one_in_a_named_time(session, asked):
    assert parity_reads.answer(session, asked).startswith(f"Your next meeting is {SYNC28}")


def test_a_named_day_with_none_says_so_and_gives_the_next(session):
    said = parity_reads.answer(session, "when is my next meeting tomorrow")
    assert said == f"No meeting is written for tomorrow. The next one is {SYNC28}, with Priya Shah and Tomas."


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("how many meetings did I have this month", "You had 2 meetings this month so far"),
        ("how many meetings do I have next week", "You have 1 meeting next week"),
        ("how many meetings this month", "You have 3 meetings this month"),
        ("how many meetings have I had", "You have had 2 meetings"),
        ("how many meetings with Priya this month", "You have 3 meetings with Priya Shah this month"),
        ("how many meetings did I have last week", "You had 1 meeting last week"),
        ("how many meetings did I have yesterday", "No meeting is written for yesterday."),
    ],
)
def test_they_are_counted_by_their_date(session, asked, said):
    assert parity_reads.answer(session, asked).startswith(said), parity_reads.answer(session, asked)


def test_the_count_lists_what_it_counted(session):
    said = parity_reads.answer(session, "how many meetings did I have this month")
    assert said.splitlines()[-2:] == ["- [Budget](#/notes/2), Thursday 17 December at 09:00", "- [Harbour sync](#/notes/1), Thursday 10 December at 14:00"]


@pytest.mark.parametrize("asked", ["what meetings did I have last week", "which meetings did I have last week"])
def test_the_ones_held_in_a_named_time(session, asked):
    assert parity_reads.answer(session, asked).splitlines()[-1] == "- [Budget](#/notes/2), Thursday 17 December at 09:00"


@pytest.mark.parametrize("asked", ["how many meetings are in my notes about boats", "how many meetings do I have about the barge"])
def test_what_is_about_something_is_left_to_the_notes(session, asked):
    assert parity_reads.answer(session, asked) is None


@pytest.mark.parametrize("asked", ["how many meetings did I have this month", "how many meetings have I had"])
def test_chat_and_the_ask_box_give_the_same_count(client, session, asked):
    assert "You h" in client.post("/chat", json={"question": asked}).json()["ai_response"]
    assert "meeting" in client.post("/chat", json={"question": asked}).json()["ai_response"].split("\n")[2]
    boxed = stats_ask.ask(asked, session, datetime(2026, 12, 24, 10, 30), {})
    assert boxed.text.startswith("You h") and "2 meetings" in boxed.text
