"""A confirmed act that makes a thing says what to open (L-chat-376: "start a meeting" showed Done and opened nothing).

Rule: an act that creates a meeting, document or board opens it; a reminder, tag, pin or plain note stays
where it is (the Done line says it). Every page path that reports an act calls `chatOpenActTarget`."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(
    ("name", "result", "want"),
    [
        ("start_meeting", {"id": 7}, {"kind": "meeting", "id": 7}),
        ("create_document", {"id": 3, "title": "T"}, {"kind": "document", "id": 3}),
        ("create_mindmap", {"board_id": 9, "title": "B"}, {"kind": "map", "id": 9}),
    ],
)
def test_creating_acts_name_what_to_open(name, result, want):
    from tessellate.ai import open_acts

    assert open_acts.open_target(name, result) == want


def test_quiet_acts_open_nothing():
    from tessellate.ai import open_acts

    for name in ("set_reminder", "pin_note", "tag_note", "create_note"):
        assert open_acts.open_target(name, {"id": 1}) is None


def test_run_carries_open_for_a_document(session):
    from tessellate.ai import commands

    out = commands.run(session, [{"name": "create_document", "arguments": {"title": "Plan", "content": "Some text"}}])
    assert out["open"] == {"kind": "document", "id": out["open"]["id"]}


def test_every_page_path_calls_the_shared_opener():
    js = frontend_text("ask-compose.js")
    assert "chatOpenActTarget" in js
    done_calls = js.count("done(result.summary")
    assert done_calls >= 1 and js.count("chatOpenActTarget(result.open)") >= done_calls
    assert "chatOpenActTarget(event.open)" in js  # a typed yes
    other = frontend_text("reply-kit.js") + frontend_text("chat.js")
    assert "function chatOpenActTarget" in other
