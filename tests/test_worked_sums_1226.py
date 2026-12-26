"""A sum said by a model claims no note (L-chat-7736): "What is 15% of 240?" was answered "Both the notes and the data
directly state this" with no note read, and "the square root of 144" met the board's help by its words."""

from __future__ import annotations

import pytest

from tessellate.core.database import Entry
from tests.test_chat_quiz_route_l283 import _chat

SUMS = [("What is 15% of 240?", "36"), ("what is 12 * 9", "108"), ("5 miles in km", "8.05"), ("what is the square root of 144", "12")]


def _handed(fake) -> str:
    return "\n".join(str(m.get("content")) for m in (fake.tool_rounds + fake.chat_calls)[-1])


@pytest.mark.parametrize(("question", "result"), SUMS)
def test_a_sum_is_handed_over_as_the_apps_own_work(ai_client, fake_ollama, session, question, result):
    session.add(Entry(content="Paid 240 pounds for the sofa deposit"))
    session.commit()
    _chat(ai_client, question, [])
    handed = _handed(fake_ollama)
    assert result in handed and "none was read" in handed, handed[-600:]
    assert "user's own records" not in handed and "say what the notes" not in handed


@pytest.mark.parametrize(
    ("said", "kept"),
    [("15% of 240 is 36.", True), ("15% of 240 is 36. Both the notes and the data directly state this.", False), ("Your notes say it is 36.", False)],
)
def test_a_reply_that_says_a_note_holds_the_sum_is_not_shown(ai_client, fake_ollama, monkeypatch, said, kept):
    from tessellate.api import chat_service_offline

    monkeypatch.setattr(chat_service_offline, "_held_reply", lambda req, messages: {"prose": said, "thinking": [], "stats": None})
    shown = _chat(ai_client, "What is 15% of 240?", [])["text"]
    assert "36" in shown and (said in shown) is kept, shown


def test_a_count_of_notes_may_still_name_them(ai_client, fake_ollama, session):
    session.add(Entry(content="Paid 240 pounds for the sofa deposit"))
    session.commit()
    _chat(ai_client, "how many notes do I have", [])
    assert "none was read" not in _handed(fake_ollama)
