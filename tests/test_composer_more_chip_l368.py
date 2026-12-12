"""L-chat-368: 'And N more' is a chip that lists the rest."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

Q = "what did I write about mossy in november"


def _seed(session, n=11):
    for i in range(n):
        entry = manager.create_entry(session, f"# Mossy care {i}\n\nMossy needs misting on day {i}.", category_name="Pets", tags=["mossy"])
        entry.created_at = dt.datetime(2026, 11, 1 + i, 9)
    session.commit()


def test_more_is_a_chip_and_the_chip_lists_the_rest(client, session):
    _seed(session)
    out = _ask(client, Q, use_tools=False, notes_only=True, answer_from="notes")
    #: Counts to twelve are words (deep audit 1212 composer row 22).
    assert "three more" in out["text"].lower(), out["text"]
    assert out["text"].count("\n- ") == 8, out["text"]
    chips = str(out)
    assert "show all" in chips.lower(), chips[-600:]
    full = _ask(client, f"{Q} (show all)", use_tools=False, notes_only=True, answer_from="notes")["text"]
    assert full.count("\n- ") == 11, full
    assert "more" not in full.split("\n\n", 1)[-1][-40:], full
