"""A summary keeps the shape asked (L-chat-750, deep audit composer C-22): "in 3 bullet points" is three bullets,
not a paragraph per note. Fixed clock."""

from __future__ import annotations

import re

import pytest

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize(("ask", "count"), [
    ("summarise my work notes in 3 bullet points", 3),
    ("summarise my work notes in two bullet points", 2),
    ("summarize my work notes in 4 bullets", 4),
])
def test_the_bullet_count_asked_is_the_bullets_said(client, session, monkeypatch, ask, count):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, ask)["text"]
    bullets = re.findall(r"^- .+$", said, re.M)
    assert len(bullets) == count, said
    assert "notes match" not in said, said
    assert said.count("](#/notes/") >= 2, said



def test_everything_about_a_category_summarises_the_category(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "give me a summary of everything about money")["text"]
    assert said.startswith("3 notes match"), said
    assert all(name in said for name in ("Budget", "Tax", "Car comparison")), said
