"""Composer audit 2026-12-12, L-chat-626 (the rest of L-chat-489): "what are
my runs" said one run, "You ran 5km in 27:40 along the river.", over two run
notes. "What are my <things>" asks for every one, so it is the overview, as
"my runs" already was. Fixed clock: Saturday 12 December 2026."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("question", ["what are my runs", "what were my runs?"])
def test_what_are_my_runs_says_both(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, question)["text"]
    #: Both runs, as the run reader's rows (L-chat-629): "28 October, 5km, 29:10" and "15 November, 5km, 27:40".
    assert "5km, 29:10" in said and "5km, 27:40" in said, said
    assert "Serverless" not in said, said
