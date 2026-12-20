"""L-chat-1101: a near miss counts half a point, in the header and in the score line together (L-chat-689)."""
from __future__ import annotations

import re

from tessellate.ai import study
from tests import test_chat_quiz_route_l283 as route
from tests.test_chat_quiz_retry_l286 import ANSWERS, _asked
from tessellate.ai.composer_decks import _HEADER

chat = route.chat  #: the fixture, model or none
CARDS = {c.q: c for c in [*study.cards(route.LECTURE), *study.cards(route.DATABASES)]}


def _near(question: str) -> str:
    """An answer graded close, never right: part of a list, the first words of a sentence."""
    card = CARDS[question]
    words = ANSWERS[question].split()
    for said in [*card.items, *(" ".join(words[:k]) for k in range(1, len(words)))]:
        if study.grade(said, card) == "close":
            return said
    raise AssertionError(question)


def _take(chat, kinds):
    """Answers each question as "right", "near" or "skip"; returns the history and the last answer."""
    history, question = [], "quiz me on lecture 5 with 3 questions"
    said = chat(question, history)["text"]
    for kind in kinds:
        history.append({"question": question, "answer": said})
        asked = _asked(said)
        question = {"right": ANSWERS[asked], "skip": "skip"}.get(kind) or _near(asked)
        said = chat(question, history)["text"]
    return history, said


def test_a_near_miss_is_half_a_point_in_the_header(chat):
    _, said = _take(chat, ["near"])
    head = _HEADER.search(said)
    assert head and head.group("score") == "0.5" and head.group("done") == "1", said
    assert "Half a point" in said, said


def test_the_score_line_adds_the_halves(chat):
    _, said = _take(chat, ["right", "near", "near"])
    assert "you got 2 of 3 (67 percent)" in said, said
    _, said = _take(chat, ["right", "near", "skip"])
    assert "you got 1.5 of 3 (50 percent)" in said, said


def test_a_right_answer_is_still_one_and_a_skip_none(chat):
    _, said = _take(chat, ["right", "skip", "skip"])
    assert "you got 1 of 3" in said and not re.search(r"\.\d of", said), said


def test_the_half_point_survives_the_next_header(chat):
    _, said = _take(chat, ["near", "right"])
    head = _HEADER.search(said)
    assert head.group("score") == "1.5" and head.group("done") == "2", said
