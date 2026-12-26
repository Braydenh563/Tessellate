"""Quiz sources in Chat (L-chat-284, CHAT_PLAN decision 82).

A quiz comes from the source the person picks: a topic or note, a category,
a tag, or several notes named together; with none named, Chat asks with a
chip per kind of source. A quiz over several notes keeps its place across
turns as a one-note quiz does."""
from __future__ import annotations

import json

from tests.test_chat_quiz_route_l283 import _chat, _seed


def _ask(client, session, monkeypatch):
    _seed(session, monkeypatch)
    return lambda q, h=None: _chat(client, q, h)


def test_a_category_quiz_draws_from_every_note_in_it(client, session, monkeypatch):
    chat = _ask(client, session, monkeypatch)
    said = chat("quiz me on my Uni notes with 6 questions")["text"]
    assert "**Quiz on Uni notes** · question 1 of" in said, said[:300]
    assert "Lecture 5" in said and "Lecture 6" in said, said[:400]


def test_a_tag_quiz_draws_from_the_tagged_notes(client, session, monkeypatch):
    from tessellate.core.database import Entry

    chat = _ask(client, session, monkeypatch)
    for entry in session.query(Entry).all():
        if entry.content.startswith("# Lecture"):
            entry.tags = json.dumps(["exam"])
    session.commit()
    said = chat("quiz me on #exam")["text"]
    assert "**Quiz on exam notes** · question 1 of" in said, said[:300]


def test_two_notes_named_together_make_one_quiz(client, session, monkeypatch):
    chat = _ask(client, session, monkeypatch)
    said = chat("quiz me on lecture 5 and lecture 6")["text"]
    assert "**Quiz on Lecture 5: Operating systems and Lecture 6: Databases**" in said, said[:300]


def test_a_group_quiz_keeps_its_place(client, session, monkeypatch):
    chat = _ask(client, session, monkeypatch)
    first = chat("quiz me on my Uni notes with 3 questions")["text"]
    second = chat("skip", [{"question": "quiz me on my Uni notes with 3 questions", "answer": first}])["text"]
    assert "**Quiz on Uni notes** · question 2 of 3" in second, second[:300]


def test_the_bare_ask_offers_a_chip_per_kind_of_source(client, session, monkeypatch):
    from tessellate.core.database import Entry

    chat = _ask(client, session, monkeypatch)
    for entry in session.query(Entry).all():
        if entry.content.startswith("# Lecture"):
            entry.tags = json.dumps(["exam"])
    session.commit()
    events = chat("quiz me")
    chips = json.dumps(events.get("asks", [])) + json.dumps(events.get("chips", [])) + events["said"]
    assert "Quiz me on Lecture" in chips and "Quiz me on my Uni notes" in chips and "Quiz me on #exam" in chips, chips[:800]
