"""A bare "what's next?" is the agenda, not a lookup of the word "next" (L-chat-741, deep audit composer C-13, and its
function-word class). With a dated list just shown it still moves along that list. Fixed clock."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def test_whats_next_is_the_agenda_not_an_unplaced_word(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    for ask in ("what's next?", "so what's up next"):
        said = _chat(client, ask)["text"]
        assert "did not catch" not in said, said
        assert any(w in said for w in ("Next up", "is clear", "Nothing is planned")), said
