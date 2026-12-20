"""L-chat-702: a quiz or deck's settings stay adjustable after the result.

The finish of a quiz and every deck carry a row of chips (10 more, Harder, Short answers only, Shuffle); each chip is a
phrase the same turn reads when typed ("harder", "only golf", "10 more", "no true or false") and rebuilds the quiz or
deck with the change. The settings ride in the dialogue, so a rebuilt quiz keeps asking from the same deck."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import composer_study_settings
from tessellate.ai.study import Card
from tessellate.ai.composer_study_settings import Settings
from tests._study_asks import seed, turn

ROW = ["10 more", "Harder", "Short answers only", "Shuffle"]


def _questions(text: str) -> list[str]:
    return re.findall(r"\*\*Q:\*\* (.+)", text)


@pytest.mark.parametrize("said,changes", [
    ("harder", {"level": "hard"}), ("make it easier", {"level": "easy"}), ("10 more", {"count": 10, "more": 1}),
    ("only golf", {"topic": "golf"}), ("no true or false", {}), ("short answers only", {"only": "short"}),
    ("no fill the gap", {"only": "short"}), ("shuffle", {"order": "shuffle"}), ("harder, only golf", {"level": "hard", "topic": "golf"}),
    ("multiple choice", {"fake": "multiple choice"}),
])
def test_setting_phrases_are_read(said, changes):
    assert composer_study_settings.parse(said) == changes


@pytest.mark.parametrize("said", ["24", "what is the nucleus", "only the nucleus holds the DNA in a cell", "tell me about golf", ""])
def test_an_answer_or_a_question_is_not_a_setting(said):
    assert composer_study_settings.parse(said) is None


def test_a_deck_carries_the_settings_row_and_each_chip_is_a_setting(client, session, monkeypatch):
    seed(session, monkeypatch)
    got = turn(client, "make flashcards from cells", [])
    assert got["asks"][-4:] == ROW, got["asks"]
    assert all(composer_study_settings.parse(chip) is not None for chip in ROW)


def test_a_quiz_finish_carries_the_row(client, session, monkeypatch):
    seed(session, monkeypatch)
    history: list[dict] = []
    turn(client, "quiz me on cells", history)
    assert turn(client, "stop", history)["asks"][-4:] == ROW


def test_a_kind_filter_keeps_that_kind_and_leaves_the_deck_alone_when_it_would_empty_it():
    cards = [Card("a", "1", "gap"), Card("b", "2", "gap"), Card("c", "3", "define"), Card("d", "4", "define"), Card("e", "5", "term")]
    assert [c.q for c in composer_study_settings.apply(cards, Settings(only="short"))] == ["c", "d", "e"]
    assert [c.q for c in composer_study_settings.apply(cards, Settings(only="gap"))] == ["a", "b"]
    assert [c.q for c in composer_study_settings.apply(cards, Settings(level="hard"))] == ["c", "d", "e"]
    assert composer_study_settings.apply(cards[1:4], Settings(only="gap")) == cards[1:4]
    assert "too few fill the gap" in composer_study_settings.lead(cards[1:4], Settings(only="gap"))


def test_asking_for_a_kind_the_notes_lack_says_so_and_still_makes_the_deck(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "make flashcards from my notes", history)
    got = turn(client, "short answers only", history)
    assert got["text"].startswith("Your notes hold too few short answer questions") and _questions(got["text"]), got["text"]


def test_only_golf_rebuilds_the_deck_from_the_golf_note(client, session, monkeypatch):
    seed(session, monkeypatch)
    history: list[dict] = []
    assert "Cells" in turn(client, "make flashcards from cells", history)["text"]
    golf = turn(client, "only golf", history)
    assert "Golf" in golf["text"] and "handicap" in golf["text"] and "Cells" not in golf["text"], golf["text"]


def test_ten_more_is_a_new_round_of_that_length(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "quiz me on my notes with 6 questions", history)
    stopped = turn(client, "stop", history)
    assert "10 more" in stopped["asks"]
    more = turn(client, "10 more", history)
    assert "question 1 of 10 · round 2" in more["text"], more["text"]


def test_a_quiz_rebuilt_with_a_setting_keeps_its_deck_turn_after_turn(client, session, monkeypatch):
    seed(session, monkeypatch)
    history: list[dict] = []
    turn(client, "quiz me on cells", history)
    turn(client, "stop", history)
    rebuilt = turn(client, "shuffle", history)
    assert "round 2" in rebuilt["text"], rebuilt["text"]
    asked = rebuilt["text"].split("round 2", 1)[1].split("\n\n")[1]
    skipped = turn(client, "skip", history)
    assert "question 2 of" in skipped["text"] and asked not in skipped["text"].split("question 2 of", 1)[1], skipped["text"]


def test_a_kind_the_notes_cannot_make_is_said_and_the_quiz_still_runs(client, session, monkeypatch):
    seed(session, monkeypatch)
    history: list[dict] = []
    turn(client, "quiz me on cells", history)
    turn(client, "stop", history)
    got = turn(client, "multiple choice", history)
    assert "not multiple choice" in got["text"] and "question 1 of" in got["text"], got["text"]
    ok = turn(client, "no true or false", history)
    assert "not true or false" not in ok["text"] and "question 1 of" in ok["text"], ok["text"]


def test_a_setting_said_with_no_quiz_before_it_is_not_read_as_one(client, session, monkeypatch):
    seed(session, monkeypatch)
    assert "round" not in turn(client, "harder", [])["text"]


def test_a_model_running_rebuilds_the_deck_too(ai_client, session, monkeypatch):
    seed(session, monkeypatch)
    history: list[dict] = []
    turn(ai_client, "make flashcards from cells", history)
    again = turn(ai_client, "shuffle", history)
    assert _questions(again["text"]), again["text"]
