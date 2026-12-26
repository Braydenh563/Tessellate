"""L-chat-339: "how are X and Y connected" counts a note that mentions the other by name."""

from __future__ import annotations

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask


def test_a_mention_by_name_connects_two_notes(client, session):
    manager.create_entry(session, "# Priya\n\nPriya is my sister. She has a cat named Mossy.")
    manager.create_entry(session, "# Mossy\n\nAllergic to peanuts.")
    session.commit()
    said = _ask(client, "how are Priya and Mossy connected", use_tools=False, notes_only=True, answer_from="notes")["text"]
    assert "not connected" not in said, said
    assert "linked directly" in said or "connect in" in said, said


def test_unrelated_notes_stay_unconnected(client, session):
    manager.create_entry(session, "# Priya\n\nPriya is my sister.")
    manager.create_entry(session, "# Mossy\n\nAllergic to peanuts.")
    session.commit()
    said = _ask(client, "how are Priya and Mossy connected", use_tools=False, notes_only=True, answer_from="notes")["text"]
    assert "not connected" in said, said
