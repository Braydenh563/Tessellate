"""Unsure lines offer something usable (L-chat-762, deep audit composer C-34): "anything interesting?" picks a note as
"surprise me" does, and a remark about the last answer ("that's a map tho") is acknowledged against it. Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("ask", ["anything interesting?", "show me something interesting", "tell me something interesting", "got anything interesting for me"])
def test_interesting_picks_a_note(client, session, monkeypatch, ask):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, ask)["text"]
    assert "picked at random" in said and "](#/notes/" in said, said


def test_a_remark_on_the_last_answer_is_acknowledged_against_it(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    first = _chat(client, "what do I know about the car comparison")["text"]
    said = _chat(client, "that's a table tho", [{"question": "what do I know about the car comparison", "answer": first}])["text"]
    assert "did not catch" not in said and "Not sure what you mean" not in said and "stumped" not in said, said
    assert "table" in said.lower(), said
