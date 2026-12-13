"""Composer audit 2026-12-12, lane A6 (L-chat-610 to 616): questions asked of
the shared 1212 notebook whose answers fronted a deadline, listed the wrong
note, glued a title or pasted a note behind a lead-in. Fixed clock."""

from __future__ import annotations

from datetime import datetime

from tessellate.entry import manager
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def _ask(client, session, monkeypatch, question: str, *extra: tuple[str, str]) -> str:
    pin_clock(monkeypatch, NOW)
    seed(session)
    for made, content in extra:
        entry = manager.create_entry(session, content, "People", tags=["work"])
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()
    return _chat(client, question)["text"]


def test_a_deadline_stays_where_the_note_put_it(client, session, monkeypatch):
    """L-chat-610: "by Friday" is when the slides are due, not when it was said."""
    said = _ask(client, session, monkeypatch, "what did I tell Priya", ("2026-11-17T10:00", "I told Priya I would send the slides by Friday."))
    #: Read aloud: "You told Priya you would send the slides by Friday 20 November."
    assert "You told Priya you would send the slides by Friday 20 November." in said, said

