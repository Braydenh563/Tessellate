"""L-chat-498: spent, budgeted and planned are three kinds of money and the
answer says which; a budget line never answers "spend", sums are shown when
asked, and "how much more is that" is answered from the notes."""

from datetime import datetime

import pytest

from tessellate.entry import manager
from tests import _seed_1031c as seed

NOTES = [
    ("2026-11-01T10:00", "# Monthly budget\n\nIncome: $3,200 a month.\n\nRent: 1,520\nGroceries: 400\nTransport: 120\nFun: 200"),
    ("2026-11-20T10:00", "# Groceries\n\nSpent $84 on groceries at the market on Saturday."),
    ("2026-11-22T10:00", "# New flat\n\nRent goes up to $420 a week from January, $40 more than now."),
    ("2026-11-10T10:00", "# Japan trip\n\nFlights $1,240. Hotel $1,600. Rail pass $635."),
    ("2026-11-12T10:00", "# Laptop\n\nBought the laptop for $1,899."),
]


@pytest.fixture
def ask(client, session, monkeypatch):
    for made, content in NOTES:
        entry = manager.create_entry(session, content)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()
    go = seed.asker(client, monkeypatch)
    return lambda q, history=None: go(q, history=history)[0]


def test_spend_on_groceries_is_the_spending_and_the_budget_is_named_as_budgeted(ask):
    said = ask("how much did I spend on groceries")
    assert "You spent $84 on groceries" in said
    assert "$400" in said and "budgeted, not spent" in said
    assert not said.startswith("Groceries: 400")


def test_a_cost_is_summed(ask):
    said = ask("how much did the trip cost")
    assert "$3,475" in said
    assert "flights $1,240" in said and "rail pass $635" in said
    assert "Also" not in said


def test_spend_on_a_titled_subject_is_summed(ask):
    assert "You spent $3,475 on the trip" in ask("how much did I spend on the trip")


def test_left_after_rent_is_income_less_rent(ask):
    said = ask("how much money do I have left after rent")
    assert "$3,200" in said and "$1,520" in said and "$1,680" in said
    assert "budgeted" in said


def test_a_plan_to_spend_is_said_as_budgeted(ask):
    said = ask("how much do I plan to spend on fun")
    assert "$200" in said and "budgeted, not spent" in said


def test_my_rent_names_the_budget_and_the_planned_change(ask):
    said = ask("how much is my rent")
    assert "$1,520" in said and "budgeted" in said
    assert "$420 a week" in said and "planned" in said


def test_how_much_more_is_that_is_read_from_the_notes(ask):
    first = "how much is my rent"
    history = [{"question": first, "answer": ask(first)}]
    said = ask("how much more is that", history)
    assert "$40 more than now" in said
    assert "New flat" in said


def test_no_stray_article_before_a_note_name_in_a_sum(ask):
    said = ask("how much did I spend in total")
    assert "The laptop $" not in said and "the laptop $" not in said
    assert "$400" not in said and "1,520" not in said
