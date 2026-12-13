"""L-chat-320 (composer audit 2026-12-06 #4): a money sum adds only amounts whose own clause names the asked item."""

from datetime import datetime

import pytest

from tests import _seed_1031c as c

NOTES = [
    ("2026-11-05T10:00", "Money", "# Dumpling night\n\nSpent $32 on dumplings and $12 on bubble tea. The new wok is costing me $25."),
    ("2026-11-07T10:00", "Money", "# Groceries budget\n\nSpent $60 on groceries at the market."),
    ("2026-11-06T10:00", "Money", "# Rent\n\nPaid rent: rent $280 and textbooks second hand $45.\n\nRent is $300 a week and I earn $420 a week."),
]


@pytest.fixture
def chat(client, session, monkeypatch):
    from tessellate.entry import manager

    for made, cat, content in NOTES:
        e = manager.create_entry(session, content, category_name=cat, tags=[])
        e.created_at = e.updated_at = datetime.fromisoformat(made)
    session.commit()
    return c.asker(client, monkeypatch, chat=True)


def test_an_unnamed_amount_in_the_sentence_is_not_added(chat):
    said = chat("how much did I spend on dumplings")[0]
    assert "$32" in said
    assert "$57" not in said
    assert "costing me" not in said


def test_income_is_never_listed_as_a_regular_amount_spent(chat):
    said = chat("how much did I spend on rent")[0]
    assert "$420" not in said


def test_a_rate_is_never_added_to_what_was_paid(chat):
    said = chat("how much did I spend on rent")[0]
    assert "spent $280 on rent" in said or "paid $280" in said
    assert "$580" not in said
    assert "rent rent" not in said


def test_a_sum_of_two_items_adds_only_their_amounts(chat):
    said = chat("how much did I spend on rent and groceries")[0]
    assert "$340" in said
    assert "$45" not in said


def test_which_is_higher_compares_the_two_items(chat):
    asked = "how much did I spend on rent and groceries"
    history = [{"question": asked, "answer": chat(asked)[0]}]
    said = chat("Which is higher?", history=history)[0]
    assert "$280" in said and "$60" in said
    assert "You mentioned" not in said


def test_the_same_amount_in_a_document_and_a_note_is_said_once(client, session, monkeypatch):
    from tessellate.entry import manager

    e = manager.create_entry(session, "# Bike repair\n\nPaid $90 for the bike repair.", category_name="Money", tags=[])
    e.created_at = e.updated_at = datetime(2026, 10, 20, 9, 0)
    session.commit()
    assert client.post("/documents", json={"title": "Bike repair receipt", "content": "Paid $90 for the bike repair."}).status_code < 300
    said = c.asker(client, monkeypatch, chat=True)("how much did I spend on the bike repair")[0]
    assert "$90" in said
    assert "$180" not in said
