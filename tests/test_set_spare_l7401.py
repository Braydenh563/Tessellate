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


def test_an_exception_that_matches_no_note_asks(client, ids):  # noqa: F811
    #: 2026-12-27: it once went on with "(none of these)". An exception that keeps nothing may be a slip, so it asks.
    for sentence, word in (("delete my notes from january but not the pinned ones", "pinned"), ("delete my notes from january but not the ones tagged zorgblat", "zorgblat")):
        line, card = ask(client, sentence)
        assert not card and word in line, line


@pytest.mark.parametrize(("sentence", "want", "words"), [
    ("delete my work notes keep the newest one", {"hiring"}, "leaving out the newest one"),
    ("delete my work notes and keep the hiring one", {"work"}, "leaving out “Hiring plan”"),
    ("pin my work notes, keep the newest one", {"hiring"}, "leaving out"),
    ("delete the ones not about lisbon", OPEN - {"trip"}, "not about lisbon"),
    ("delete my travel notes if theyre not about lisbon", None, ""),
    ("delete all notes bar travel", OPEN - {"trip", "pack"}, "leaving out"),
    ("delete my work notes except the top one", {"hiring"}, "the newest one"),
    ("delete the top 2 work notes", {"work", "hiring"}, "2 newest"),
    ("delete my notes from 16 december to now", {"gym", "trip", "bees"}, "since 16 December"),
    ("delete my notes from 16 december to today", {"gym", "trip", "bees"}, "since 16 December"),
    ("move my travel notes to home, not lisbon", None, ""),
])
def test_the_part_to_keep_is_never_the_part_taken(client, ids, sentence, want, words):  # noqa: F811
    """A fresh reviewer's sentences: each once took the notes named to be kept, or the longest for "the top one"."""
    line, card = ask(client, sentence)
    if want is None:
        assert not card and "nothing to" in line, line
        return
    assert card and reached(card, ids) == want, line
    assert words in card["label"], card["label"]


@pytest.mark.parametrize(("then", "want"), [
    ("delete the ones not about hiring", {"work"}), ("delete those not from december", {"hiring"}), ("pin those not tagged urgent", {"work"}),
    ("delete them, keep the newest one", {"hiring"}), ("bin those, except the top one", {"hiring"}), ("delete the ones not tagged work", None),
])
def test_after_a_list_the_ones_not_x_are_the_list_without_x(client, ids, then, want):  # noqa: F811
    line, card = ask(client, then, [{"question": "which notes are tagged work", "answer": "Two."}])
    assert (reached(card, ids) if card else None) == want, line


@pytest.mark.parametrize(("sentence", "want"), [
    ("delete notes since november but before 10 december", {"boiler", "work"}),
    ("delete notes after october but before december", {"boiler"}),
    ("move my work notes to Home save the newest", {"hiring"}),
    ("move my work notes to Home, skip hiring plan", {"work"}),
    ("move my work notes to Home - not hiring", {"work"}),
    ("move my work notes to Home without the newest", {"hiring"}),
    ("tag my work notes as old unless theyre from december", {"hiring"}),
    ("tag my work notes as old if theyre not from december", {"hiring"}),
    ("tag my work notes as old minus the newest", {"hiring"}),
    ("tag my work notes as old save hiring plan", {"work"}),
    ("delete all but the newest work note", {"hiring"}),
    ("delete all but the oldest 1 work notes", {"work"}),
    ("move my work notes to Home, hiring stays", None),
    ("delete my work notes except the second newest", None),
    ("delete all but the second newest", None),
])
def test_what_trails_a_place_a_tag_or_a_second_date_is_read_or_asked(client, ids, sentence, want):  # noqa: F811
    line, card = ask(client, sentence)
    assert (reached(card, ids) if card else None) == want, line
    assert not card or "unless" not in card["label"] and "new category" not in card["label"], card["label"]


def test_the_ones_after_an_answer_with_no_set_asks(client, ids):  # noqa: F811
    line, card = ask(client, "tag the ones that arent about work as done", [{"question": "what is the wifi called", "answer": "Bluegum-5G."}])
    assert not card, line


def test_the_third_oldest_is_named_so(client, ids):  # noqa: F811
    _, card = ask(client, "delete my third oldest note")
    assert reached(card, ids) == {"wifi"} and "the third oldest one" in card["label"]


def test_two_nots_both_count(client, ids):  # noqa: F811
    _, card = ask(client, "delete notes that arent from december and arent tagged work")
    assert reached(card, ids) == {"blank", "blank2", "boiler", "pack", "wifi"}
