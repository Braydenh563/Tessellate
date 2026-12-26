"""A note about a person is offered the people category, and a shopping list is Shopping whoever it is for
(L-general-6701, L-general-8514)."""

from __future__ import annotations

import pytest

from tessellate.ai import lexical_filing

PEOPLE = [
    "Priya's birthday is 3 February. Likes ceramics and anything with ginger.",
    "Dan likes strong coffee and old maps.",
    "Nell is allergic to peanuts and loves swimming",
    "Sam’s favourite film is Paddington, and they love a bakery breakfast.",
]
LISTS = [
    "Shopping: milk, eggs, bread, coffee for Mum and Dad",
    "Shopping list: birthday card for Mum, candles",
    "Groceries - oat milk, rice, something for Grandma",
]


def _offered(session, text: str):
    call = lexical_filing.filing_call(session, text)
    return call.proposal.name if call.proposal else None


@pytest.mark.parametrize("text", PEOPLE)
def test_a_note_about_a_person_is_offered_family_and_friends(session, text):
    assert _offered(session, text) == "Family & friends"


@pytest.mark.parametrize("text", LISTS)
def test_a_shopping_list_is_offered_shopping(session, text):
    assert _offered(session, text) == "Shopping"


def test_the_offer_says_what_the_note_reads_like(session):
    call = lexical_filing.filing_call(session, PEOPLE[0])
    assert call.proposal.why == "It reads like a note about a person (“Priya”), and none of your categories holds that."


@pytest.mark.parametrize("text", ["Python likes spaces over tabs for indentation", "Likes: ginger", "The boiler likes to lock out in frost"])
def test_a_thing_that_likes_is_no_person(session, text):
    assert _offered(session, text) != "Family & friends"
