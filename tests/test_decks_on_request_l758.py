"""L-chat-758: a deck is kept in the Library only on "save them"; study sets are not counted as documents; a
mixed deck is "your notes", not the first note's category; "N questions based on X" is a quiz; a subject's
flashcards pool its notes as the quiz does. Fixed clock."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

GOLF_1 = "# Golf round\n\nShot 92 off the white tees at Royal Park.\n\n**Handicap** is a measure of a golfer's ability.\n\n**Par** is the number of strokes a good player needs for a hole.\n"
GOLF_2 = "# Golf lesson\n\nLesson with Sam on 6 December at 5pm. Bought 12 new balls after it.\n\nA **draw** is a shot that curves gently left.\n\nA **birdie** is a hole finished one stroke under par.\n"
DB = "# Database design\n\nA **primary key** is a column that uniquely identifies each row.\n\nAn **inner join** keeps rows that match in both tables.\n"


def _seed(session, monkeypatch) -> None:
    pin_clock(monkeypatch, dt.datetime(2026, 12, 10, 10))
    manager.create_entry(session, GOLF_1, "Hobbies")
    manager.create_entry(session, GOLF_2, "Hobbies")
    manager.create_entry(session, DB, "Uni")
    session.commit()


def _run(client, *turns: str) -> list[str]:
    history: list[dict] = []
    said = []
    for question in turns:
        text = _chat(client, question, history)["text"]
        history.append({"question": question, "answer": text})
        said.append(text)
    return said


def test_a_deck_is_kept_only_when_asked_and_is_not_a_document(client, session, monkeypatch):
    _seed(session, monkeypatch)
    said = _run(client, "make flashcards from database design", "how many documents")
    assert "Saved to your Library" not in said[0] and "save them" in said[0], said[0]
    assert "no documents" in said[1].lower() or "0 documents" in said[1], said[1]
    said = _run(client, "make flashcards from database design", "save them", "how many documents")
    assert "Saved to your Library as “Flashcards: Database design”" in said[1], said[1]
    assert "no documents" in said[2].lower() or "0 documents" in said[2], said[2]


def test_a_mixed_deck_is_your_notes(client, session, monkeypatch):
    _seed(session, monkeypatch)
    text = _run(client, "make flashcards from your notes")[0]
    assert "Hobbies" not in text.split("\n")[0] and "your notes" in text.split("\n")[0], text


def test_questions_based_on_a_subject_are_a_quiz(client, session, monkeypatch):
    _seed(session, monkeypatch)
    text = _run(client, "give me 5 questions based on my golf notes")[0]
    assert "**Quiz on golf notes**" in text, text


def test_a_subjects_flashcards_pool_its_notes(client, session, monkeypatch):
    _seed(session, monkeypatch)
    text = _run(client, "make flashcards from my golf notes")[0]
    assert "your golf notes (2 of them)" in text or "2 of your golf notes" in text, text
