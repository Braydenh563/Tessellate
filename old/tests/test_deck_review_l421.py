"""L-chat-421: "review my flashcards" runs the one saved deck in place, a card at a time; with several decks it
asks which, as tap chips; with none it says so. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.entry import study_sets
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

KYOTO = "# Kyoto ideas\n\nFushimi Inari at sunrise. Tea ceremony in Gion."


def _deck(session, name):
    study_sets.keep(session, [{"type": "study", "study": {"kind": "deck", "name": name, "retake": f"Study flashcards from {name}", "cards": [("q", "a")]}}])


@pytest.fixture
def notes(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, KYOTO, "Travel", tags=["japan"])
    session.commit()


def test_one_saved_deck_runs_in_place(client, session, notes):
    _deck(session, "Kyoto ideas")
    said = _chat(client, "review my flashcards")["text"]
    assert "card 1 of" in said and "Reopen" not in said, said


def test_several_saved_decks_are_asked_about_with_chips(client, session, notes):
    _deck(session, "Kyoto ideas")
    _deck(session, "Harbor plan")
    reply = _chat(client, "review my flashcards")
    assert "Which one" in reply["text"], reply
    chips = [a for e in reply.get("offer", []) for a in e["offer"].get("asks", [])]
    assert {"Study flashcards from Kyoto ideas", "Study flashcards from Harbor plan"} <= set(chips), reply["said"]


def test_no_saved_deck_says_so(client, session, notes):
    assert "no saved flashcards" in _chat(client, "review my flashcards")["text"]
