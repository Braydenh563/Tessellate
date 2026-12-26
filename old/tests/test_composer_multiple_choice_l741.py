"""A function word does not decide the route (L-chat-741, deep audit composer C-13): "multiple choice" is a kind of
question, not the decisions reader's "choice". Fixed clock."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_decisions
from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def test_multiple_choice_is_not_a_decision_word():
    assert composer_decisions.read("how many multiple choice questions", date(2026, 12, 20)) is None
    assert composer_decisions.read("how many choices did I make", date(2026, 12, 20)) is not None


def test_how_many_multiple_choice_questions_reads_the_note(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "how many multiple choice questions")["text"]
    assert said.startswith("The exam has 40 multiple choice questions"), said
    assert "no decisions" not in said, said
