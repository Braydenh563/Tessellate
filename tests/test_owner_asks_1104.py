"""L-chat-1104: the owner's own asks and every starter chip, graded (`tests/_owner_asks.py`).

One run, model off, at a fixed clock, over the 46-note notebook. The floor is what was measured when
the corpus landed: it only goes up, and a slice that raises the share raises it in the same commit.
"""

from __future__ import annotations

import pytest

from tests import _owner_asks
from tests._clock import pin_clock

#: Measured 2026-12-21 when the corpus landed: 20 of 31 (28 owner asks, 3 starter chips); 21 with
#: L-chat-738's ordinal over the items an answer said.
FLOOR = 21

#: Each ask measured wrong when the corpus landed, with the LEDGER row that fixes it (L-chat-1105). A
#: fix removes its line here and raises FLOOR in the same commit; strict, so a fix cannot go unnoticed.
MISSES = {
    "who is Tom?": "L-chat-1893",
    "and the pay?": "L-chat-1893",
    "hey! whatcha doing??": "L-chat-1893",
    "what's my best golf score": "L-chat-1894",
    "do I need to follow up on anything?": "L-chat-1894",
    "what do I need to study for accounting": "L-chat-1894",
    "i need to figure out what to study this week, what exams are coming up?": "L-chat-1894",
    "actually never mind": "L-chat-1894",
    "which is newest?": "L-chat-1894",
}


def test_the_corpus_holds_every_quoted_owner_ask_over_46_notes():
    assert len(_owner_asks.NOTES) == 46
    assert len(_owner_asks.asks()) == len(_owner_asks.ASKS) >= 28


def test_the_owner_asks_and_starters_stay_at_or_above_the_floor_and_prints(client, session, monkeypatch):
    pin_clock(monkeypatch, _owner_asks.NOW)
    rows = _owner_asks.run(client, session)
    print("\n" + _owner_asks.report(rows))
    assert sum(row["kind"] == "starter" for row in rows) >= 3, "every starter chip is asked"
    assert sum(row["right"] for row in rows) >= FLOOR, _owner_asks.report(rows)
    wrong = {row["ask"] for row in rows if not row["right"] and row["kind"] != "starter"}
    assert wrong <= set(MISSES), f"an ask that was right went wrong: {sorted(wrong - set(MISSES))}"


@pytest.mark.parametrize("ask", sorted(MISSES))
def test_each_owner_ask_measured_wrong_is_answered(ask, client, session, monkeypatch, request):
    request.applymarker(pytest.mark.xfail(strict=True, reason=f"{MISSES[ask]}: measured wrong when the corpus landed"))
    pin_clock(monkeypatch, _owner_asks.NOW)
    row, text = _owner_asks.ask_one(client, session, ask)
    assert _owner_asks.right(row, text), text


def test_the_router_fallback_says_what_it_can_answer(client, session):
    """L-chat-1105 (from L-chat-678): a message nothing placed is asked back, never matched to a note by a
    word, and offers "What can you do?", whose answer says what can be asked. The line stays a short
    question (test_unplaced_1490 caps it at 120), so the list sits one tap away, not in it."""
    from tessellate.core import deps
    from tests import _ask_set

    deps.get_config().set_preference("web_search_enabled", False)
    got = _ask_set._ask(client, "yeet?", [])
    assert "“yeet”" in got["text"] and "](#/notes/" not in got["text"], got["text"]
    said = _ask_set._ask(client, "What can you do?", [])["text"]
    assert "**Ask:**" in said, said


@pytest.mark.xfail(strict=True, reason="L-chat-1892: measured as the not-found line when the corpus landed")
def test_the_most_common_topics_starter_is_answered(client, session, monkeypatch):
    from tessellate.entry import manager
    from tests import _ask_set

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    assert _owner_asks.starter_right(_ask_set._ask(client, "What are my most common topics?", [])["text"])
