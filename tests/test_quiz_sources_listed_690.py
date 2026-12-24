"""L-chat-690: a quiz or deck built from named notes lists them as its sources, not "nothing searched"."""

from __future__ import annotations

import json

import pytest

from tests.test_chat_quiz_route_l283 import _seed


def _events(client, question: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "history": [], "notes_only": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                out.setdefault(event["type"], event)
    return out


@pytest.mark.parametrize("question,notes", [
    ("quiz me on a mix of my notes", {1, 2}),
    ("quiz me on lecture 5", {1}),
    ("make flashcards from your notes", {1, 2}),
    ("make flashcards from lecture 5", {1}),
])
def test_the_set_names_the_notes_it_was_built_from(client, session, monkeypatch, question, notes):
    _seed(session, monkeypatch)
    events = _events(client, question)
    assert events["meta"]["search_mode"] == "named", events["meta"]["search_mode"]
    assert {row["note_id"] for row in events["grounding"]["sentences"]} == notes
