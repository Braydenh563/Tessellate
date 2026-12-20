"""L-chat-943: the asks the notes hold the data for are answered, not quoted: a price against a budget, two scores of one
measure, and who owes whom as a typed relation."""

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._ask_set import _ask
from tests._clock import pin_clock


@pytest.fixture
def notes(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 19, 9, 0))
    for cat, body in (
        ("Money", "# Car options\n\nCorolla 15,200 at the dealer in Box Hill. Mazda 3 is 17,900."),
        ("Money", "# Budget\n\nBudget is 15000 at most for the car."),
        ("Sport", "# Golf\n\nGolf score 97 on 5 December.\n\nGolf score 93 on 17 December."),
        ("Money", "# Loans\n\nLent Tom 50 dollars, he will pay me back Friday. I owe Mia 20 for lunch."),
    ):
        manager.create_entry(session, body, cat)
    session.commit()
    return client


def test_can_i_afford_a_price_against_the_budget(notes):
    text = _ask(notes, "can I afford the corolla", [])["text"]
    assert text.startswith("No. Corolla is 15,200, 200 over your budget of 15,000"), text


def test_a_trend_names_both_scores_and_the_difference(notes):
    text = _ask(notes, "is my golf getting better", [])["text"]
    assert "97" in text and "93" in text and "4 lower" in text, text


def test_who_owes_me_money_is_the_typed_relation(notes):
    text = _ask(notes, "who owes me money", [])["text"]
    assert "Tom owes you 50 dollars" in text and "You owe Mia 20" in text, text
    assert "Corolla" not in text
