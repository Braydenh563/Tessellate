"""Open work is one reader over notes, documents and goal steps (L-chat-745, deep audit composer C-17): "what is open"
lists and counts the same items, and starts with a capital. Fixed clock."""

from __future__ import annotations

import re

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed, seed_open_work
from tests.test_chat_quiz_route_l283 import _chat


def _seeded(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    seed_open_work(session)


def test_open_tasks_list_document_checklists_and_goal_steps(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "show my open tasks")["text"]
    assert said[0].isupper(), said
    for item in ("Book car service", "Check login", "Check export", "Run 10 km", "Buy shoes"):
        assert item in said, said
    assert "Check search" not in said, said
    assert "](#/docs/" in said and "](#/notes/" in said, said


def test_the_count_and_the_list_agree(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    listed = _chat(client, "show my open tasks")["text"]
    shown = len(re.findall(r"^- .+\(\[.+\]\(#/.+\)\)$", listed, re.M))
    counted = _chat(client, "how many open tasks do I have")["text"]
    assert str(shown) in counted or {5: "five", 6: "six"}.get(shown, "") in counted, (shown, counted, listed)
    assert shown == 6, listed  # 2 note checkboxes + 2 document + 2 goal steps
