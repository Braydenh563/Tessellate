"""Composer audit 2026-12-12, L-chat-625 (the rest of L-chat-480): "try
physics" said "**Newton's second law:** Momentum is conserved ...", the first
line's label moved onto the line after it, and a bare "new chat" was not the
Chat tool. A titled note's line label stays with its own line, and "new chat"
is asked as "start a new chat". Fixed clock: Saturday 12 December 2026."""

from __future__ import annotations

import pytest

from tessellate.ai import cite_marks
from tests import _seed_composer_1212 as base
from tests import _seed_composer_1212_routers as routers
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


def test_a_line_label_stays_with_its_line(client, session, monkeypatch):
    pin_clock(monkeypatch, routers.NOW)
    routers.seed(session)
    said = _chat(client, "try physics")["text"]
    #: Read aloud: "From your Physics revision note, Newton's second law: force equals mass times acceleration."
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert cite_marks.plain(said).startswith("From your Physics revision note, Newton's second law: force equals mass times acceleration."), said
    assert "Newton's second law:** Momentum" not in said and "Momentum is conserved in a closed system." in said, said


@pytest.mark.parametrize("question", ["new chat", "New chat.", "a new chat please"])
def test_a_bare_new_chat_is_the_chat_tool(client, session, monkeypatch, question):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    said = _chat(client, question)["text"]
    #: Chat opens it (`place_acts`), where it used to say which key does.
    assert said == "Starting a new chat. This one stays in your chats.", said
    assert "deadlift" not in said.lower() and "not something in your notes" not in said, said
