"""L-chat-673, L-chat-674: "my top 3 most used documents" ranks documents and says what it ranked by; "the last board
I edited" is a whiteboard, with a newer mind map named beside it. Owner 2026-12-16 (INBOX 1920 d)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core.database import Document, Entry


def _ask(client, question: str) -> str:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer")


@pytest.fixture
def library(session):
    for n, title in enumerate(["old notes", "test-checklist", "budget", "meeting log"], start=1):
        session.add(Document(title=title, content="word " * 10, updated_at=datetime(2026, 12, n), created_at=datetime(2026, 11, n)))
    session.add(Entry(content="Roadmap board", is_board=True, updated_at=datetime(2026, 12, 5), created_at=datetime(2026, 11, 1)))
    session.add(Entry(content="Ideas map", is_board=True, board_settings=json.dumps({"type": "map"}), updated_at=datetime(2026, 12, 9), created_at=datetime(2026, 11, 2)))
    session.commit()


@pytest.mark.parametrize("question", ["give me my top 3 most used documents", "my 3 most used documents", "most used documents"])
def test_most_used_documents_are_ranked_and_the_basis_said(client, library, question):
    said = _ask(client, question)
    assert "No document matches" not in said and "I found" not in said, said
    assert "usage" in said.lower() and "last edited" in said.lower(), said
    if "3" in question:
        assert said.count("#/docs/") == 3, said
    assert said.index("meeting log") < said.index("budget") < said.index("test-checklist"), said


def test_the_last_board_edited_is_a_whiteboard_and_names_the_newer_map(client, library):
    said = _ask(client, "what was the last board I edited")
    assert "Roadmap board" in said and "Ideas map" in said, said
    assert said.index("Roadmap board") < said.index("Ideas map"), said
    assert "mind map" in said, said


def test_a_short_correction_redoes_the_last_answer_with_the_kind_named(client, library):
    """L-chat-675: "that's a map tho" after a board answer lists the mind map, not a search for the words."""
    with client.stream("POST", "/chat/stream", json={"question": "that's a map tho", "use_tools": False,
                                                       "history": [{"question": "what was the last board I edited", "answer": "x"}]}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    assert "Ideas map" in said and "mind map" in said, said
