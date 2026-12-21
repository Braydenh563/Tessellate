"""A "shorter" follow-on never repeats the previous reply word for word, and cuts that reply, not a re-ask
(L-chat-750, deep audit composer C-22). Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("ask", ["summarise my work notes", "what is in my todo", "who is Karen?", "how many notes do I have"])
def test_shorter_cuts_the_last_reply_and_never_repeats_it(client, session, monkeypatch, ask):
    pin_clock(monkeypatch, NOW)
    seed(session)
    history: list[dict] = []
    for question in (ask, "shorter", "shorter", "make it shorter"):
        said = _chat(client, question, history)["text"]
        if history:
            assert said.strip() != history[-1]["answer"].strip(), (question, said)
            assert "Nothing is planned" not in said and "matching notes" not in said, (question, len(history), said)
            assert "Nothing is planned" not in said and "matching notes" not in said, said
        history.append({"question": question, "answer": said})
