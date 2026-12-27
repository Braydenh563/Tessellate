"""A superlative over a table in a note reads the column, not a sentence (L-chat-749, deep audit composer C-21):
"which car is the cheapest" over `| Car | Year | Price |` says the lowest price, not the first row. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.ai import cite_marks

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize(("ask", "lead"), [
    ("which car is the cheapest", "Corolla is the cheapest car in your Car comparison note, with price 7400."),
    ("what's the most expensive car", "Civic is the most expensive car in your Car comparison note, with price 9100."),
    ("which car is the newest", "Civic is the newest car in your Car comparison note, with year 2018."),
])
def test_the_column_the_word_names_is_ranked(client, session, monkeypatch, ask, lead):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, ask)["text"]
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert cite_marks.plain(said).startswith(lead), said
    assert "8200" not in said, said


def test_a_size_word_never_reads_the_price_column(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    assert "is the biggest car" not in _chat(client, "which car is the biggest")["text"]
