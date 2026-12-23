"""Answers with no leaked marks, a list called a list, and the one amount asked for (L-general-4735, 4736)."""

import pytest

from tessellate.ai import composer_frame, composer_measures

PIZZA = "Pizza dough: 500 g flour, 325 g water, 10 g salt, 7 g yeast"
PANCAKES = "# Pancakes\n\n- 200 g flour\n- 3 eggs\n- 300 ml milk\n- 1 tbsp sugar"


def _ask(client, question):
    said = client.post("/chat", json={"question": question})
    assert said.status_code == 200, said.text
    return said.json()["ai_response"]


def _note(client, content):
    kept = client.post("/entries", json={"content": content})
    assert kept.status_code in (200, 201)


@pytest.mark.parametrize(("raw", "said"), [
    ("Meet about [[Garden]] today #house", "Meet about Garden today"),
    ("Before the frost [[Garden|the garden]] #house #garden", "Before the frost the garden"),
    ("Fix the #house roof", "Fix the house roof"),
    ("#house #garden", "#house #garden"),
    ("See issue #3", "See issue #3"),
    ("", ""),
])
def test_a_notes_words_lose_their_marks(raw, said):
    assert composer_frame.plain_marks(raw) == said


@pytest.mark.parametrize("question", ["what did I write today?", "summarise my notes about the garden"])
def test_a_list_of_notes_shows_no_link_brackets_and_no_hashtags(client, question):
    _note(client, "# Garden\n\nThe garden needs a new gate.")
    _note(client, "Met the fence man about [[Garden]] on 22 December 2026, he wants £450 #house")
    _note(client, "Paint the shed green before the frost [[Garden|the garden]] #house #garden")
    said = _ask(client, question)
    assert "about Garden…" in said and "frost the garden" in said, said
    assert "[[" not in said and "#house" not in said, said


@pytest.mark.parametrize(("question", "words"), [
    ("add butter to the groceries list", "to the list “Groceries”"),
    ("tick off eggs", "on the list “Groceries”"),
])
def test_a_list_is_called_a_list(client, question, words):
    made = client.post("/goals", json={"title": "Groceries", "kind": "list"}).json()
    client.post(f"/goals/{made['id']}/items", json={"text": "eggs"})
    said = _ask(client, question)
    assert words in said and "goal" not in said, said


@pytest.mark.parametrize(("question", "amount", "other"), [
    ("How much flour do I need for the pizza?", "**500 g** of flour", "water"),
    ("How much yeast goes in the pizza dough?", "**7 g** of yeast", "salt"),
    ("how many eggs do I need for the pancakes?", "**3** eggs", "milk"),
    ("How much milk is in the pancakes?", "**300 ml** of milk", "sugar"),
])
def test_one_amount_of_a_list_is_answered_with_that_amount(client, question, amount, other):
    _note(client, PIZZA)
    _note(client, PANCAKES)
    said = _ask(client, question)
    assert amount in said and other not in said, said


def test_an_amount_two_notes_give_is_told_for_each(client):
    _note(client, PIZZA)
    _note(client, PANCAKES)
    said = _ask(client, "How much flour?")
    assert "**500 g** of flour" in said and "**200 g** of flour" in said


@pytest.mark.parametrize(("line", "found"), [
    (PIZZA, [("flour", "500 g"), ("water", "325 g"), ("salt", "10 g"), ("yeast", "7 g")]),
    ("Shop: flour 500g; 2 cans of tomatoes", [("flour", "500 g"), ("tomatoes", "2 cans")]),
    ("Rent 650", []),
    ("Met Sam on 3 May, then 2 calls", []),
])
def test_the_amounts_a_note_lists(line, found):
    assert composer_measures.amounts(line) == found


def test_a_lift_is_not_an_ingredient(client):
    """"how much can I squat" names no thing on a list: the reader of the person's own figures answers it."""
    from tessellate.ai import composer_measures

    assert composer_measures._ASKED.match("how much can I squat") is None  # noqa: SLF001
    assert composer_measures._ASKED.match("how much did I deadlift") is None  # noqa: SLF001
    assert composer_measures._ASKED.match("how much flour do I need")["thing"] == "flour"  # noqa: SLF001
