"""A unit code may widen a unit question, never rewrite the person's words (hub review of w-chat25back)."""

import pytest

from tests import _ask_set

from tessellate.ai import glossary
from tessellate.api import chat_service
from tessellate.api.chat_request import ChatRequest
from tessellate.entry import manager

UNITS = {word: [code] for word, code in (("history", "HIST1001"), ("law", "LAWS1001"), ("english", "ENGL1001"),
                                          ("business", "BUSS1000"), ("management", "MGMT1001"), ("finance", "FINC2011"),
                                          ("math", "MATH1002"), ("accounting", "ACC2100"))}


@pytest.mark.parametrize("ask", [
    "show my chat history", "what did I write about family history", "tell me about the history of Rome",
    "what is the law of averages", "my english is rusty", "my business plan", "time management tips",
    "did the math on the fence",
])
def test_an_ordinary_word_is_not_a_unit(ask):
    assert glossary.as_unit_code(ask, {w: c[0] for w, c in UNITS.items()}) == ask
    assert glossary.expand_units(ask, UNITS) == ask
    assert glossary.units_asked(ask, UNITS) == ""


@pytest.mark.parametrize(("ask", "code"), [
    ("when is my history exam", "HIST1001"), ("what do I need to study for law", "LAWS1001"),
    ("how many accounting notes do I have", "ACC2100"), ("list my accounting stuff", "ACC2100"),
    ("everything about accounting", "ACC2100"), ("what is due for finance?", "FINC2011"),
])
def test_a_unit_question_widens(ask, code):
    assert code in glossary.expand_units(ask, UNITS)


@pytest.mark.parametrize("ask", ["show my chat history", "when is my history exam"])
def test_the_words_saved_and_given_to_the_model_are_the_persons(client, session, ask):
    manager.create_entry(session, "HIST1001 final exam is on 18 June.")
    session.commit()
    assert chat_service._asked(ChatRequest(question=ask), session, None)[0] == ask


@pytest.mark.parametrize("ask", [
    "accounting", "summarise accounting", "how is accounting going", "what's in accounting", "give me an overview of accounting",
    "accounting midterm", "quiz me on accounting", "test me on accounting", "make flashcards for my accounting exam",
    "quiz me on my accounting notes", "any management tips for my accounting exam",
])
def test_every_way_of_asking_about_a_unit_widens(ask):
    assert "ACC2100" in glossary.expand_units(ask, UNITS)


def test_a_quiz_by_subject_name_uses_the_code_notes(client, session):
    manager.create_entry(session, "ACC2100 notes\nAccruals record revenue when earned. Depreciation spreads the cost of an asset over its life. "
                                  "A ledger is the book of accounts. Liquidity is how fast an asset turns to cash.")
    session.commit()
    for ask in ("quiz me on accounting", "make flashcards for my accounting exam"):
        assert "did not find" not in _ask_set._ask(client, ask, [])["text"], ask
