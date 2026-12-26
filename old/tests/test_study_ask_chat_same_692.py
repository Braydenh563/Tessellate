"""L-chat-692: Ask and Chat answer the same study ask the same way (flashcards missed in both, the owner 2026-12-16)."""

from __future__ import annotations

import re

import pytest

from tests.test_chat_quiz_route_l283 import _seed

ASKS = [
    "Make flashcards from your notes", "make flashcards", "quiz", "quiz me", "quiz me on a mix of my notes",
    "quiz me on lecture 5", "test me on my uni notes", "make me a quiz", "flashcards", "revision cards",
    "study guide for lecture 5", "quiz me on everything", "flashcards from my notes",
]


def _said(client, question: str, **mode) -> str:
    import json

    out = []
    with client.stream("POST", "/chat/stream", json={"question": question, "history": [], **mode}) as response:
        for line in response.iter_lines():
            if line.strip() and (event := json.loads(line))["type"] == "answer":
                out.append(event["delta"])
    #: A deck is kept on the first ask only, and says so once: that line is the one difference allowed.
    return re.sub(r"\n\nSaved to your Library as [^\n]*", "", "".join(out))


@pytest.mark.parametrize("question", ASKS)
def test_ask_and_chat_answer_a_study_ask_alike(client, session, monkeypatch, question):
    _seed(session, monkeypatch)
    in_ask = _said(client, question, notes_only=True)
    in_chat = _said(client, question, use_tools=True)
    assert in_ask and in_ask == in_chat, (in_ask[:200], in_chat[:200])
    assert "holds no note about" not in in_ask, in_ask
