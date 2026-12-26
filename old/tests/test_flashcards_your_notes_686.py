"""L-chat-686: "Make flashcards from your notes" (the app's own suggested wording) makes cards from the notebook's notes."""

from __future__ import annotations

import pytest

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_route_688 import _ask


@pytest.mark.parametrize("ask", ["Make flashcards from your notes", "make flashcards from my notes", "flashcards from my notes", "flashcards from all my notes"])
def test_flashcards_from_the_notes_make_cards(ai_client, session, monkeypatch, ask):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Gym routine\n\nThe split follows this structure: Pull, Push, Legs, Rest.\n\nGo to the gym 4-5 days a week.")
    manager.create_entry(session, "# Golf\n\nI play golf on Sundays at the club near the river.\n\nThe handicap is 18 this season.")
    session.commit()
    text = _ask(ai_client, ask, use_tools=False, answer_from="notes", notes_only=True)["text"]
    assert "**Q:**" in text and "**A:**" in text, text
    assert "about “your notes”" not in text and "Name a topic" not in text
