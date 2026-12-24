"""L-chat-703: "flashcards from my notes" and "make flashcards on golf" make cards on the graded ask corpus, model off and model on.

The owner's Chat sent the ask with a model running; the app's own deck reply is kept in that case only when it
reads as a study answer, and one of the three category-deck openers ("N cards across ...") did not, so the
model answered "Here's what I found" instead. Each reply is pinned word for word at the corpus's fixed clock. Since L-chat-758 a deck is kept only on
"save them" and a mixed deck is "your notes", not the first note's category ("Uncategorised")."""

from __future__ import annotations

import pytest

from tessellate.entry import manager
from tests import _ask_set
from tests._clock import pin_clock

GOLF = (
    "I made 3 flashcards from [**Golf**](#/notes/13). The first 3:\n\n"
    "**Q:** Fill the gap: My handicap is ____.\n**A:** 24\n\n"
    "**Q:** Fill the gap: Played Northbridge on ____ and shot 98.\n**A:** 12 December\n\n"
    "**Q:** Fill the gap: Lesson with Sam on ____ at 4pm.\n**A:** 22 December\n\n"
    "Say “save them” to keep the deck in your Library, or save them as a note.\n\nSave these as a note"
)
ALL_DECK = (
    "Here are 12 flashcards from your notes, a few from every note. The first 4:\n"
    '\n'
    '**Q:** Fill the gap: Quiz ____ is on 24 March.\n'
    '**A:** 3\n'
    '\n'
    '**Q:** Fill the gap: Goal is ____.\n'
    '**A:** 25 minutes\n'
    '\n'
    '**Q:** Fill the gap: Summer internship at Macquarie starts on ____.\n'
    '**A:** 4 January\n'
    '\n'
    '**Q:** Fill the gap: Going with ____.\n'
    '**A:** Tom\n'
    '\n'
    'From: [**STAT1070**](#/notes/34); [**Running**](#/notes/33); [**Internship**](#/notes/31); [**Concert**](#/notes/30).\n'
    '\n'
    'Say “save them” to keep the deck in your Library, or save them as a note.\n'
    '\n'
    'Save these as a note'
)
ALL_NOTES = [
    "flashcards from my notes", "make flashcards from my notes", "Make flashcards from your notes", "flashcards from all my notes",
    "flashcards from my notes please", "make me flashcards from my notes", "can you make flashcards from my notes",
]


def _seed(session, monkeypatch) -> None:
    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()


def _said(client, ask: str, **mode) -> str:
    return _ask_set._ask(client, ask, [])["text"]


@pytest.mark.parametrize("ask", ["make flashcards on golf", "flashcards on golf"])
def test_golf_flashcards_are_the_golf_note_with_a_model_running(ai_client, session, monkeypatch, ask):
    _seed(session, monkeypatch)
    assert _said(ai_client, ask) == GOLF


@pytest.mark.parametrize("ask", ["make flashcards on golf", "flashcards on golf"])
def test_golf_flashcards_are_the_golf_note_with_no_model(client, session, monkeypatch, ask):
    _seed(session, monkeypatch)
    assert _said(client, ask) == GOLF


@pytest.mark.parametrize("ask", ALL_NOTES)
def test_flashcards_from_my_notes_make_cards_with_a_model_running(ai_client, session, monkeypatch, ask):
    _seed(session, monkeypatch)
    text = _said(ai_client, ask)
    assert "**Q:**" in text and "**A:**" in text and "Here's what I found" not in text, text
    #: A deck is kept only on "save them" (L-chat-758; it saved itself before), so the reply offers the save.
    assert "Saved to your Library" not in text and "Say “save them”" in text, text



def test_flashcards_from_my_notes_reply_is_pinned_word_for_word(ai_client, session, monkeypatch):
    _seed(session, monkeypatch)
    assert _said(ai_client, "flashcards from my notes") == ALL_DECK


def test_flashcards_from_my_notes_reply_is_the_same_with_no_model(client, session, monkeypatch):
    _seed(session, monkeypatch)
    assert _said(client, "flashcards from my notes") == ALL_DECK
