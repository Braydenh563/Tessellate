"""L-general-8514 and 6701: a shopping list is offered "Shopping", never the subject of one item, and a note
about a person is offered "People", never what the person likes. No model."""

from __future__ import annotations

import pytest

from tessellate.ai import lexical_filing
from tessellate.entry import manager


def _proposed(session, text: str) -> str | None:
    proposal = lexical_filing.filing_call(session, text).proposal
    return proposal.name if proposal else None


@pytest.mark.parametrize("text", [
    "# Groceries\n- [ ] bread\n- [ ] card for dad's birthday",
    "To buy: flowers for anniversary, wine",
    "Shopping list: eggs, oat milk, coffee, dish soap, bin bags.",
    "Shopping list\n- milk\n- eggs\n- birthday card\n- present for Sam",
    "Shopping: milk, bread, card for mum, flowers",
])
def test_a_shopping_list_is_offered_shopping(session, text):
    assert _proposed(session, text) == "Shopping"


@pytest.mark.parametrize("text", [
    "Priya's birthday is 3 February. Likes ceramics and anything with ginger.",
    "# Sam\n\nSam's new address is 4 Elm Road.",
    "Priya likes ceramics and anything with ginger.",
    "Mum's phone number is in the drawer.",
])
def test_a_note_about_a_person_is_offered_people(session, text):
    assert _proposed(session, text) == "People"


@pytest.mark.parametrize("text", [
    "Shopping trip to town was fun",
    "Everyone likes a good roast dinner.",
    "Boiler's number is on the side of the case.",
])
def test_neither_is_read_into_other_notes(session, text):
    assert _proposed(session, text) not in ("Shopping", "People")


def test_a_kept_errands_category_takes_the_list_and_nothing_new_is_offered(session):
    manager.create_entry(session, "Post the parcel", category_name="Errands")
    session.commit()
    call = lexical_filing.filing_call(session, "Groceries: bread, a card for dad's birthday")
    assert call.category == "Errands" and call.proposal is None


def test_a_kept_people_category_takes_a_note_about_a_person(session):
    manager.create_entry(session, "Call Lee on Sunday", category_name="People")
    session.commit()
    assert lexical_filing.filing_call(session, "Priya's birthday is 3 February. Likes ceramics.").category == "People"
