"""L-chat-420: the brevity and filler words of a question are taken off
before its subject is read, and honoured on the answer.

"Just give me the count of notes about bread" answered with quotes and no
count; "list my notes about bread in one line" searched for "bread in one
line"; "keep it short" took words from earlier turns; "when did I last write
something about bread" said "about something about bread". The reader is
`ai/answer_brevity.py`, applied in `api/chat_service.stream_lines`.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import answer_brevity as brevity
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 10, 0)


@pytest.mark.parametrize(("asked", "read", "shapes"), [
    ("just give me the count of notes about bread", "how many notes about bread", {"count"}),
    ("how many notes about bread, just the number", "how many notes about bread", {"count"}),
    ("list my notes about bread in one line", "list my notes about bread", {"line"}),
    ("notes about bread, keep it short", "notes about bread", {"short"}),
    ("keep it short: what are my notes about bread?", "what are my notes about bread", {"short"}),
    ("When did I last write something about bread", "When did I last write about bread", set()),
    ("just list my notes about bread", "list my notes about bread", set()),
])
def test_the_brevity_words_come_off_before_the_subject(asked, read, shapes):
    assert brevity.read(asked) == (read, frozenset(shapes))


@pytest.mark.parametrize("asked", ["what is a short story", "write a short note about bread", "find the line manager note", "how many lines in the poem note",
                                   "briefly, when is the dentist", "Project Atlas in a sentence", "what is the total of my budget", "number of notes in Recipes",
                                   "have I written anything about meditation", "just tell me when the dentist is", "only the one line", "tl;dr my gym notes"])
def test_words_that_are_the_subject_stay(asked):
    assert brevity.read(asked) == (asked, frozenset())


def test_keep_it_short_alone_asks_the_turn_before_again():
    history = [{"question": "what did I write about the harbor launch", "answer": "A long answer."}]
    assert brevity.read("keep it short", history) == ("what did I write about the harbor launch", frozenset({"short"}))
    assert brevity.read("keep it short") == ("keep it short", frozenset())


def test_each_shape_cut_from_an_answer():
    answer = "I found three notes about “bread”.\n\n- [Bread machine](#/notes/3): The timer is broken.\n- [Rye bread](#/notes/2): Rye needs a longer proof.\n\nMore loosely related to bread."
    assert brevity.shape_text(answer, frozenset({"line"})) == "I found three notes about “bread”: [Bread machine](#/notes/3) and [Rye bread](#/notes/2)."
    assert brevity.shape_text("Here is what I found. You have three notes about bread.\n\nYou wrote x.", frozenset({"count"})) == "You have three notes about bread."
    assert brevity.shape_text("You have two notes.\n\nYou wrote x.\n\nYou wrote y.", frozenset({"short"})) == "You have two notes."


def test_the_stream_says_the_cut_answer_once_before_the_next_event():
    lines = [json.dumps(e) + "\n" for e in (
        {"type": "status"}, {"type": "answer", "delta": "You have two notes."}, {"type": "answer", "delta": "\n\nYou wrote x."},
        {"type": "panel", "items": []}, {"type": "answer", "delta": "More."}, {"type": "done"})]
    out = [json.loads(line) for line in brevity.shaped(lines, frozenset({"short"}))]
    assert out == [{"type": "status"}, {"type": "answer", "delta": "You have two notes."}, {"type": "panel", "items": []}, {"type": "done"}]


def _bread(session):
    for body in ("# Sourdough bread\n\nFeed the starter at night.", "# Rye bread notes\n\nRye needs a longer proof.", "# Bread machine\n\nThe machine's timer is broken."):
        manager.create_entry(session, body)
    session.commit()


def _said(client, text, **body):
    payload = {"question": text, "history": [], "use_tools": False, **body}
    with client.stream("POST", "/chat/stream", json=payload) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer").strip()


@pytest.mark.parametrize("notes_only", [False, True])
def test_the_four_reported_questions(client, session, monkeypatch, notes_only):
    pin_clock(monkeypatch, NOW)
    _bread(session)
    assert _said(client, "just give me the count of notes about bread", notes_only=notes_only) == "You have 3 notes about bread."  # a figure off the tables is a figure (L-chat-3660)
    listed = _said(client, "list my notes about bread in one line", notes_only=notes_only)
    assert "\n" not in listed and "in one line" not in listed and "Rye bread notes" in listed and "Bread machine" in listed
    assert _said(client, "When did I last write something about bread", notes_only=notes_only).startswith("You last wrote about bread on ")
    history = [{"question": "what did I write about bread", "answer": "You have three notes about bread.\n\nYou wrote x."}]
    #: The turn before asked again, its lead alone (the composer varies its opening after a turn).
    #: Short is what the three notes say, not how many there are (L-chat-8503).
    short = _said(client, "keep it short", history=history, notes_only=notes_only)
    assert "\n" not in short and len(short.split()) <= 25 and "Rye needs a longer proof" in short, short
