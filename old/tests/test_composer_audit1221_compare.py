"""Compare answers: a compare of prices says the cheaper one (audit-1221, LEDGER L-chat-2230). Fixed clock."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = dt.datetime(2026, 10, 29, 10, 0, 0)
D = dt.datetime


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def build(notes):
        for text, when in notes:
            entry = manager.create_entry(session, text, "Personal")
            entry.created_at = entry.updated_at = when
        session.commit()

        def go(question: str, chat: bool = False) -> str:
            kw = {} if chat else {"notes_only": True, "answer_from": "notes"}
            return _ask(client, question, **kw)["text"]

        return go

    return build


MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])


@MODES
def test_2230_compare_prices_says_the_cheaper_one_separate_notes(notebook, chat):
    go = notebook([
        ("# Netflix\n\nNetflix costs $10.99 a month.", D(2026, 10, 20, 9)),
        ("# Spotify\n\nSpotify costs $11.99 a month.", D(2026, 10, 21, 9)),
    ])
    t = go("compare Netflix and Spotify", chat)
    assert "cheaper" in t.lower() and t.lower().index("netflix") < t.lower().index("cheaper")


@MODES
def test_2230_compare_prices_says_the_cheaper_one_one_note(notebook, chat):
    go = notebook([("# Subscriptions\n\nNetflix costs $10.99 a month.\nSpotify costs $11.99 a month.", D(2026, 10, 20, 9))])
    t = go("compare Netflix and Spotify", chat)
    assert "cheaper" in t.lower()
    assert t.lower().index("netflix") < t.lower().index("cheaper")


@MODES
def test_2230_compare_without_prices_stays_a_plain_compare(notebook, chat):
    go = notebook([
        ("# Lisbon\n\nLisbon has trams and good fish.", D(2026, 10, 20, 9)),
        ("# Porto\n\nPorto has bridges and port wine.", D(2026, 10, 21, 9)),
    ])
    t = go("compare Lisbon and Porto", chat)
    assert "cheaper" not in t.lower()
