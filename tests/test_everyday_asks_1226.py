"""Plain questions a person puts to their own notes, asked one after another across a small notebook, and the answers that
were wrong: a dinner guest's allergy left out, rent of a flat only viewed added to what was spent, a comparison with one
price in it, the older of two runs on one day, and "remind me what the hotel is called" taken for a thing done."""

from __future__ import annotations

import pytest

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

NOTES = [
    "# Flat hunting\n\nViewed 14 Elm Road on Saturday. Rent is £1,150 a month, second floor, no lift.",
    "# Flat on Mill Lane\n\nViewed the Mill Lane flat. £980 a month, ground floor, small garden.",
    "Boiler serviced on 3 November by Aqua Heat, cost £85. Next one due in a year.",
    "Paid the electricity bill, £64.20.",
    "# Lisbon trip\n\nFlying out 14 March. Staying at Casa Azul in Alfama.",
    "Oren is allergic to nuts. His partner is Ines.",
    "Ines is lactose intolerant.",
    "# Pasta recipe\n\nFry garlic and chilli in olive oil, add tomatoes, simmer 20 minutes, toss with spaghetti.",
    "# Satay noodles\n\nFry the noodles, stir in peanut butter and lime, simmer, serve hot.",
    "# Dal recipe\n\nFry onions, add lentils and coconut milk, simmer, season.",
    "# Mac and cheese recipe\n\nBoil macaroni, stir in cheddar, bake 20 minutes.",
    "Pavel is no longer vegetarian.",
    "Ran 5k in 31 minutes, knee fine.",
    "Ran 5k in 29:40, new best.",
]


@pytest.fixture
def ask(client, session):
    for body in NOTES:
        manager.create_entry(session, body)
    session.commit()
    return lambda question: _ask(client, question, history=[])["text"]


@pytest.mark.parametrize(("question", "leads", "holds"), [
    ("can Oren eat the pasta?", "allergic to nuts", "names nothing of the kind"),
    ("can Oren eat the satay noodles?", "allergic to nuts", "peanut"),
    ("can Ines have the mac and cheese?", "lactose intolerant", "cheddar"),
    ("can Ines eat the dal?", "lactose intolerant", "names nothing of the kind"),
])
def test_what_a_guest_cannot_eat_leads_the_answer(ask, question, leads, holds):
    said = ask(question)
    assert leads in said.split("\n")[0], said
    assert holds in said, said


def test_a_diet_given_up_is_not_told_as_held(ask):
    assert "“Pavel is vegetarian" not in ask("can Pavel eat the pasta?")


def test_what_to_cook_is_the_recipes_there_are(ask):
    said = ask("what should I cook tonight?")
    for dish in ("Pasta recipe", "Satay noodles", "Dal recipe", "Mac and cheese recipe"):
        assert dish in said, said
    assert "Lisbon" not in said


def test_spending_is_what_was_paid_and_not_a_rent_looked_at(ask):
    said = ask("how much have I spent?")
    assert "£149.20" in said and "980" not in said and "1,150" not in said, said


def test_two_flats_are_compared_by_the_price_both_give(ask):
    said = ask("compare the two flats")
    assert "£980 a month against £1,150 a month" in said and "Mill Lane is the cheaper" in said, said


def test_the_last_of_two_on_one_day_is_the_one_written_last(ask):
    said = ask("when did I last run?")
    assert "29:40" in said and "31 minutes" not in said, said


def test_remind_me_what_is_asked_and_not_a_thing_done(ask):
    said = ask("remind me what the Lisbon hotel is called")
    assert "Casa Azul" in said and "No open job" not in said, said
