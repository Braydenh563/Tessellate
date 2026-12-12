"""Composer audit 1212 row 27 (L-chat-496): "how much is my rent" matched a
note on the word "much". The quantifier asks; only the search's own match
drops it, so "how many times did I run" still reads as a count."""

from __future__ import annotations

from tessellate.entry import manager
from tessellate.search import search_manager


def _seed(session):
    rent = manager.create_entry(session, "Rent is $1,450 a month, paid on the 1st", category_name="Money")
    manager.create_entry(session, "Too much coffee this week, cutting back to one a day", category_name="Health")
    manager.create_entry(session, "Garden plan: tomatoes along the fence", category_name="Home")
    return rent


def test_how_much_does_not_match_a_note_on_much(session, fake_embeddings):
    rent = _seed(session)
    found, _mode = search_manager.retrieve(session, "how much is my rent", fake_embeddings)
    assert [e.id for e in found] == [rent.id], [e.content[:30] for e in found]


def test_much_said_as_the_subject_still_matches(session, fake_embeddings):
    _seed(session)
    found, _mode = search_manager.retrieve(session, "too much coffee", fake_embeddings)
    assert any("coffee" in e.content for e in found)
