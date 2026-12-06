"""A quiz question carries no Sources line (L-chat-306).

With a note attached, every turn's meta event carried that note as a result,
so one question ("Explain Joins in your own words") grew a "Sources: 1 note ·
attached" line no other question had. A quiz turn is the app's own question,
not an answer drawn from a note: its meta lists no results."""
from __future__ import annotations

import pytest

from tests.test_chat_quiz_flow_l301 import _turn
from tests.test_chat_quiz_route_l283 import _seed


@pytest.fixture(params=["model", "none"])
def client_for(request):
    if request.param == "model":
        fake = request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        fake.calls(("count_notes", {}))
        return request.getfixturevalue("ai_client")
    return request.getfixturevalue("client")


def test_a_quiz_turn_with_a_note_attached_lists_no_sources(client_for, session, monkeypatch):
    _seed(session, monkeypatch)
    history: list = []
    question = "Quiz me on lecture 6"
    for step in range(5):
        events = _turn(client_for, question, history, note_ids=[2])
        said = "".join(e.get("delta", "") for e in events.get("answer", []))
        assert "Quiz" in said or "you got" in said or "question" in said, said
        assert [m.get("raw_results") for m in events["meta"]] == [[]], (step, events["meta"])
        history.append({"question": question, "answer": said})
        question = "It keeps rows that match in both tables" if step % 2 == 0 else "idk"
