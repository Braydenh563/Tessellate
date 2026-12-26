"""A symbol is named without a model (the owner, 2026-12-25, sent "∋ - what is this symbol?")."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_symbol
from tessellate.ai.composer_study import Ctx
from tests.test_composer_conversations_1729 import _ask as ask_chat


def _said(question: str) -> str | None:
    ctx = Ctx.__new__(Ctx)
    ctx.question = question
    reply = composer_symbol.answer(ctx)
    return reply and reply.text


@pytest.mark.parametrize(("question", "name"), [
    ("∋ - what is this symbol?", "contains as member"), ("what is ∋", "contains as member"), ("what does ¶ mean?", "pilcrow sign"),
    ("what is the & symbol called", "ampersand"), ("what does ! mean", "exclamation mark"), ("what's this emoji: 🎉", "party popper"),
    ("- what is this symbol", "hyphen-minus"), ("π what is this letter", "greek small letter pi"),
])
def test_it_is_named(question, name):
    assert f"“{name}”" in _said(question)


@pytest.mark.parametrize("question", ["what is a", "what is x", "what is C++", "what is 7", "what is é", "- what is this", "* what is it", "> what does that mean",
                                      "what is the plan", "what is it", "∋", "? what"])
def test_a_plain_question_is_left_to_the_notes(question):
    assert _said(question) is None


def test_chat_answers_it(client):
    said = ask_chat(client, "∋ - what is this symbol?", history=[])["text"]
    assert "contains as member" in said and "mathematical symbol" in said
