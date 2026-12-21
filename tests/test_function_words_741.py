"""A function word no longer decides the route (L-chat-741)."""

from datetime import date

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock

from tessellate.ai import composer_decisions, composer_shift


def test_multiple_choice_is_not_a_decision():
    assert not composer_decisions.KIND.search("how many multiple choice questions")
    assert composer_decisions.KIND.search("what choices did I make")


def test_how_about_the_week_before_moves_the_window():
    assert composer_shift.follow("how about the week before", "what's on this week", {}, date(2026, 12, 19)) == "what's on from 7 December to 13 December?"


def test_an_empty_shifted_week_says_that_week(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    first = _ask_set._ask(client, "what's on this week", [])["text"]
    said = _ask_set._ask(client, "how about the week before", [{"question": "what's on this week", "answer": first}])["text"]
    assert "7 December to 13 December" in said
    assert "Mid sem" not in said
