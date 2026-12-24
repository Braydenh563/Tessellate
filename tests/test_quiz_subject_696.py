"""L-chat-696, 697: a quiz on a subject pools that subject's notes, says so when it holds fewer questions than asked, never pads."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_route_688 import _ask


def test_a_subject_quiz_pools_its_notes_and_says_it_is_short(ai_client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Golf round\n\nPlayed 18 holes at Royal Park on Saturday. Shot 92 off the white tees. The greens were fast.")
    manager.create_entry(session, "# Golf lesson\n\nThe pro said to keep my head down. Lesson with Sam on 6 December at 5pm. Bought 12 new balls after it.")
    manager.create_entry(session, "# IT subjects\n\nI'm taking one Information Technology (IT) subject this term. Networks runs on Mondays.")
    session.commit()
    text = _ask(ai_client, "quiz me on my golf notes with 9 questions", use_tools=False, answer_from="notes", notes_only=True)["text"]
    assert "Golf round" in text and "Golf lesson" in text and "IT subjects" not in text, text
    assert "hold" in text and "not 9" in text, text
