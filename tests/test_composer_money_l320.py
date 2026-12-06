"""L-chat-320 (composer audit 2026-12-06 #4): a money sum adds only amounts whose own clause names the asked item."""

from datetime import datetime

import pytest

from tests import _seed_1031c as c

NOTES = [
    ("2026-11-05T10:00", "Money", "# Dumpling night\n\nSpent $32 on dumplings. The new wok is costing me $25."),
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
