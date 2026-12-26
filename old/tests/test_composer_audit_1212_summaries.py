"""Composer audit 2026-12-12 row 16 (L-chat-485), in part: "what did I write
about most this month" ignored "this month", and "what are the main themes in
my notes" was read as the word "themes" ("I found no mention of themes").
Both are the notebook's subjects by its tags, the first over the month asked.
Read aloud in each assertion. Fixed clock."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def test_most_written_about_keeps_its_month(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what did I write about most this month")["text"]
    #: Read aloud: "This month, by your tags, you write most about meetings (3 notes), ..."
    assert said.startswith("This month, by your tags, you write most about meetings (3 notes)"), said
    assert "social" not in said and "cloud" not in said, said


def test_main_themes_are_the_subjects(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what are the main themes in my notes")["text"]
    #: Read aloud: "By your tags, you write most about social (5 notes), cloud (4 notes), ..."
    assert said.startswith("By your tags, you write most about social (5 notes)"), said
    assert "themes" not in said, said
