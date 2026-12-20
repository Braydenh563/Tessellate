"""L-chat-704: flashcards made from the corpus run end to end with no model.

Offer chips plus a "yes" are covered by tests/test_pickup_walk_l700.py, the slot question and its chip answer by
tests/test_study_slots_l701.py, a settings change rebuilding the quiz by tests/test_study_settings_l702.py. This
adds what they do not: a deck from the corpus, the "Study flashcards from" chip, and the run (flip, got it, again)."""

from __future__ import annotations

import re

from tests._study_asks import seed, turn


def test_the_corpus_makes_a_deck_and_the_chip_runs_it(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    made = turn(client, "make flashcards from my notes", history)
    assert re.search(r"\d+ flashcards", made["text"]) and "**Q:**" in made["text"]
    chip = next(a for a in made["asks"] if a.startswith("Study flashcards from"))
    first = turn(client, chip, history)
    assert "card 1 of" in first["text"] and "**Flashcards from" in first["text"]
    assert first["asks"][:1] == ["Flip"]
    flipped = turn(client, "Flip", history)
    assert "flipped" in flipped["text"] and flipped["asks"][:2] == ["Got it", "Again"]
    second = turn(client, "Got it", history)
    assert "card 2 of" in second["text"] and "flipped" not in second["text"]


def test_again_moves_on_and_is_counted(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "study flashcards from my notes", history)
    turn(client, "flip", history)
    again = turn(client, "again", history)
    assert "card 2 of" in again["text"] and "again 1" in again["text"] and again["asks"][:1] == ["Flip"]
