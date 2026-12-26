"""A misspelt general question is read by the same speller as the rest, and gets the answer the right spelling gets (L-chat-8402)."""

from __future__ import annotations

import pytest

from tessellate.ai import spelling
from tests.test_composer_route_688 import _ask

PAIRS = (
    ("captial of frnace", "capital of france"),
    ("population of germnay", "population of germany"),
    ("why is the sky bleu", "why is the sky blue"),
    ("wich is bigger mars or venuss", "which is bigger mars or venus"),
    ("difference betwen a virus and bactria", "difference between a virus and bacteria"),
    ("how big is jupitr", "how big is jupiter"),
    ("wat is photosinthesis", "what is photosynthesis"),
    ("who wrote romeo and juleit", "who wrote romeo and juliet"),
    ("whats 15 precent of 80", "whats 15 percent of 80"),
)


@pytest.mark.parametrize(("typed", "right"), PAIRS)
def test_a_misspelt_general_question_gets_the_answer_of_the_right_spelling(client, typed, right):
    client.post("/entries", json={"content": "Bread that works\nProve overnight."})
    want = _ask(client, right)["text"].strip()
    got = _ask(client, typed)["text"].strip()
    assert want.split("\n")[0] in got, got
    assert "Two ways on" not in got


def test_a_word_of_the_notebook_comes_before_the_reference(client):
    client.post("/entries", json={"content": "Frnace trip\nThe ferry to Frnace is booked for May."})
    assert "Paris" not in _ask(client, "when is the frnace trip")["text"]


def test_a_word_nothing_is_near_is_said_as_typed(client):
    text = _ask(client, "what is a mirabal")["text"]
    assert "mirabal" in text and "Taking" not in text


def test_a_word_in_s_has_no_second_s():
    assert not spelling.is_word("venuss")
    assert spelling.is_word("glasses") and spelling.is_word("grass")


@pytest.mark.parametrize("ask", ["give me a joke", "I want a funny joke", "tell me a joke"])
def test_a_joke_asked_for_any_way_is_told(client, ask):
    assert "needs a model" not in _ask(client, ask)["text"]


@pytest.mark.parametrize(("ask", "said"), [("how big is jupiter", "139,820 km** across, about 11 times as wide as Earth"), ("how big is the moon", "about 27% as wide as Earth"), ("what is the size of the sun", "1,392,700 km")])
def test_how_big_a_planet_is(client, ask, said):
    assert said in _ask(client, ask)["text"]
