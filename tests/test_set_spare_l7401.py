"""What an exception keeps out of a set act (L-chat-7401, hub B's review of 2026-12-27: each sentence here once drew a
card over notes the person had asked to keep). A part nobody can read plans nothing. Clock: 23 December 2026, 10:00."""

from __future__ import annotations

import pytest

from tests._chat_acts import ask
from tests.test_table_sets_l7401 import NOTES, _fixed_now, ids, reached  # noqa: F401  # fixtures

OPEN = {k for k, v in NOTES.items() if not v[4].get("is_private") and not v[4].get("archived_at")}


@pytest.mark.parametrize(("sentence", "kept", "words"), [
    ("delete all notes except house or work", {"boiler", "work", "hiring"}, "“Hiring plan”"),
    ("delete all notes except the house or work ones", {"boiler", "work", "hiring"}, "“Boiler”"),
    ("delete all notes except travel", {"trip", "pack"}, "“Packing”"),
    ("delete all notes except travel, work", {"trip", "pack", "work", "hiring"}, "“Packing”"),
    ("delete all notes except the pinned ones and the work ones", {"gym", "work", "hiring"}, "the pinned notes"),
    ("delete all but the last", {"bees"}, "the last (“A thought about bees"),
    ("delete all but the first", {"hiring"}, "the first (“Hiring plan”)"),
    ("delete everything but the last 3", {"gym", "trip", "bees"}, "the last 3"),
    ("delete all notes except the first and last", {"hiring", "bees"}, "the first"),
    ("delete all but the last two and the pinned ones", {"gym", "trip", "bees"}, "the pinned notes"),
    ("delete all notes that arent about travel", {"trip", "pack"}, "“Packing”"),
    ("delete all notes, but keep the boiler and wifi ones", {"boiler", "wifi"}, "“Wifi”"),
    ("delete all notes, not the boiler one", {"boiler"}, "“Boiler”"),
    ("delete all notes except those tagged travel", {"trip", "pack"}, "the notes tagged travel"),
    ("delete all notes except budget meeting and hiring plan", {"work", "hiring"}, "“Budget meeting”"),
])
def test_an_exception_spares_all_it_could_mean(client, ids, sentence, kept, words):  # noqa: F811
    line, card = ask(client, sentence)
    assert card, line
    assert reached(card, ids) == OPEN - kept, card["label"]
    assert words in card["label"] and f"{len(OPEN - kept)} notes" in card["label"]


@pytest.mark.parametrize("sentence", [
    "delete all my notes but 3", "delete all but one", "delete all notes except the important ones", "delete all notes except the last ones",
    "archive everything except boiler, wifi and zorgblat", "delete my last notes", "delete my recent notes", "archive all my notes but only the travel ones",
])
def test_words_not_fully_read_ask_and_plan_nothing(client, ids, sentence):  # noqa: F811
    line, card = ask(client, sentence)
    assert not card and line


@pytest.mark.parametrize(("sentence", "want"), [
    ("delete my notes from 12 january", {"pack"}),
    ("delete my notes from january 12", {"pack"}),
    ("delete my notes from 12 january to 20 january", {"pack", "wifi"}),
    ("delete my notes since 12 january", OPEN - {"hiring"}),
    ("delete my notes from 12 january onwards", OPEN - {"hiring"}),
])
def test_from_a_day_is_that_day(client, ids, sentence, want):  # noqa: F811
    line, card = ask(client, sentence)
    assert card and reached(card, ids) == want, line


def test_one_note_left_still_says_what_was_kept(client, ids):  # noqa: F811
    _, card = ask(client, "delete my notes tagged work but not urgent")
    assert reached(card, ids) == {"work"} and "leaving out “Hiring plan”" in card["label"]
