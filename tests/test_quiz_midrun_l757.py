"""L-chat-757: a gap blanks a fact, never a last word; marking reads the answer's key terms; a quiz keeps
its turn until "stop" (its score, the next card, a save, multiple choice, and an aside). Fixed clock."""

from __future__ import annotations

import datetime as dt
import re

from tessellate.ai import study
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

DB = ("# Database design\n\n**Normalisation** is the process of organising tables: First, second and third normal form. "
      "A table is in 3NF when every column depends only on the key.\n\nA **primary key** is a column that uniquely identifies each row.\n\n"
      "## Joins\n\nAn inner join keeps rows that match in both tables.\n")
DIARY = "# Gym diary\n\nWent to the gym today. Felt good today.\n\nThe quiz is before the lecture on Friday.\n"


def _seed(session, monkeypatch) -> None:
    pin_clock(monkeypatch, dt.datetime(2026, 10, 21, 10))
    manager.create_entry(session, DB, "Uni")
    manager.create_entry(session, DIARY, "Health")
    session.commit()


def _run(client, *turns: str) -> list[str]:
    history: list[dict] = []
    said = []
    for question in turns:
        text = _chat(client, question, history)["text"]
        history.append({"question": question, "answer": text})
        said.append(text)
    return said


def test_a_gap_is_a_date_number_or_name_never_a_last_word():
    gaps = {c.q: c.a for c in study.cards(DIARY, facts=True)}
    assert "today" not in gaps.values() and "quiz" not in gaps.values(), gaps


def test_a_reply_naming_one_clause_of_a_long_answer_is_not_missed():
    card = study.Card("What does Normalisation mean?", "First, second and third normal form. A table is in 3NF when every column depends only on the key.", "define")
    assert study.grade("third normal form", card) in ("right", "close")
    assert study.grade("first second and third normal forms", card) == "right"
    assert study.grade("a table", card) == "wrong"


def test_how_did_i_do_after_an_aside_is_the_quiz_score(client, session, monkeypatch):
    _seed(session, monkeypatch)
    said = _run(client, "quiz me on database design", "skip", "what is on friday?", "how did I do?")
    assert "So far you have 0 of 1" in said[-1] and "**Quiz on Database design** · question 2 of" in said[-1], said[-1]


def test_the_next_card_and_a_save_stay_in_the_quiz(client, session, monkeypatch):
    _seed(session, monkeypatch)
    said = _run(client, "quiz me on database design", "show me the next card", "save them")
    assert "question 2 of" in said[1], said[1]
    assert "question 2 of" in said[2] and "Saved to your Library as “Quiz: Database design”" in said[2], said[2]


def test_multiple_choice_lists_answers_of_its_sort_and_takes_a_number(client, session, monkeypatch):
    _seed(session, monkeypatch)
    history: list[dict] = []
    for question in ("quiz me on database design", "make it multiple choice"):
        text = _chat(client, question, history)["text"]
        history.append({"question": question, "answer": text})
    options = re.findall(r"^(\d)\. (.+)$", text, re.M)
    assert "Pick one" in text and len(options) >= 2, text
    asked = re.search(r"question 1 of \d+\n\n(.+)", text).group(1)
    card = next(c for c in study.cards(DB, facts=True) if c.q == asked)
    number = next(n for n, words in options if words == card.a)
    graded = _chat(client, number, history)["text"]
    assert "score 1 of 1" in graded, graded
