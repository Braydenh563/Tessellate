"""L-chat-303 and L-chat-304 in Chat: the composer reads a goal's term and a list's repeat, and the act sets them
(with Confirm and Undo), the same `edit_goals` steps the Goals tab's menu writes. The day is pinned."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, goal_acts
from tessellate.repo import goals
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 2, 10, 0)


@pytest.fixture
def board(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    goals.create(session, "Learn Greek", term="long")
    goals.create(session, "Pay tax", term="short")
    goals.create(session, "Tidy desk")
    goals.create(session, "Chores", kind="list", repeat="weekly", items=[{"text": "Bins"}, {"text": "Hoover"}])
    session.commit()
    return session


def _do(session, sentence: str) -> dict:
    planned = acts.preview(session, acts.parse(sentence, NOW))
    if "card" not in planned:
        return planned
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    return {**planned, "done": done}


@pytest.mark.parametrize("said", ["what are my long term goals", "show my long-term goals", "long term goals"])
def test_the_composer_lists_only_the_goals_of_that_term(client, board, said):
    text = _ask(client, said, use_tools=False)["text"]
    assert "Learn Greek" in text and "Pay tax" not in text and "Tidy desk" not in text, text


def test_a_term_with_no_goal_says_how_to_set_one(client, board):
    text = _ask(client, "what are my someday goals", use_tools=False)["text"]
    assert "No open goal is set to someday term" in text, text


def test_the_plain_goal_list_shows_each_term(client, board):
    text = _ask(client, "what are my goals", use_tools=False)["text"]
    assert "Learn Greek**: 0 steps" not in text and "long term" in text and "short term" in text, text


def test_the_composer_lists_the_repeating_lists(client, board):
    text = _ask(client, "what are my repeating lists", use_tools=False)["text"]
    assert "Chores" in text and "repeats weekly" in text and "0 of 2" in text, text
    assert "Learn Greek" not in text
    assert "No list repeats" in _ask(client, "show my daily lists", use_tools=False)["text"]


@pytest.mark.parametrize(("said", "parsed"), [
    ("make the Chores list repeat weekly", {"intent": "goal_set", "goal": "Chores", "field": "repeat", "value": "weekly"}),
    ("make my Chores list repeat every day", {"intent": "goal_set", "goal": "Chores", "field": "repeat", "value": "daily"}),
    ("stop the Chores list repeating", {"intent": "goal_set", "goal": "Chores", "field": "repeat", "value": ""}),
    ("make the Learn Greek goal long term", {"intent": "goal_set", "goal": "Learn Greek", "field": "term", "value": "long"}),
    ("set the Tidy desk goal to short-term", {"intent": "goal_set", "goal": "Tidy desk", "field": "term", "value": "short"}),
])
def test_the_reader_takes_the_repeat_and_the_term(said, parsed):
    assert goal_acts.read(said) == parsed, goal_acts.read(said)


def test_setting_a_term_waits_for_confirm_and_undo_puts_it_back(board):
    planned = acts.preview(board, acts.parse("make the Tidy desk goal long term", NOW))
    assert "card" in planned and goals.find_by_words(board, "Tidy desk").term == ""
    done = _do(board, "make the Tidy desk goal long term")["done"]
    assert goals.find_by_words(board, "Tidy desk").term == "long"
    acts.run(board, done["undo"])
    board.commit()
    assert goals.find_by_words(board, "Tidy desk").term == ""


def test_repeat_is_set_on_a_list_and_a_goal_is_told_it_cannot(board):
    done = _do(board, "make the Chores list repeat daily")["done"]
    assert goals.find_by_words(board, "Chores").repeat == "daily"
    acts.run(board, done["undo"])
    board.commit()
    assert goals.find_by_words(board, "Chores").repeat == "weekly"
    refused = _do(board, "make the Tidy desk list repeat weekly")
    assert "card" not in refused and "only a list repeats" in refused["line"], refused
    same = _do(board, "make the Chores list repeat weekly")
    assert "card" not in same and "already" in same["line"], same


@pytest.mark.parametrize(("said", "term"), [("make the Learn Spanish goal log term", "long"), ("set the Learn Spanish goal to shrt term", "short"), ("make the Learn Spanish goal someday", "someday")])
def test_a_slipped_term_word_still_sets_the_term(said, term):
    """"log" is a word the commands use, so the speller leaves it; the term reader takes it as "long"."""
    assert goal_acts._read_set(said) == {"intent": "goal_set", "goal": "Learn Spanish", "field": "term", "value": term}


def test_a_word_that_is_no_term_is_not_read_as_one():
    assert goal_acts._read_set("make the Harbor goal public") is None
