"""Composer audit 2026-12-12 row 10 (L-chat-479): follow-ons lost the
subject. Each chain is the audit's, on the shared 12-12 notebook."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def chain(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)

    def run(*questions: str) -> list[str]:
        history: list[dict] = []
        for q in questions:
            events = _chat(client, q, history)
            frame = (events.get("frame") or [{}])[-1].get("frame")
            history.append({"question": q, "answer": events["text"], **({"frame": frame} if frame else {})})
        return [t["answer"] for t in history]

    return run


def test_shorter_and_longer_restyle_the_week_not_notes_that_say_week(chain):
    week, shorter, longer = chain("summarise my week", "shorter", "longer")
    assert "Voice memo" not in shorter + longer, (shorter, longer)
    assert shorter != longer, shorter
    assert len(shorter) < len(week), shorter
    assert "Standup notes" in longer, longer


def test_as_bullet_points_never_bullets_the_header(chain):
    said = chain("what do I know about cloud computing", "as bullet points")[-1]
    #: The answer opens on what it is, with no count over it (L-chat-8503), so its first line may be a point; a header never is.
    first, *rest = said.splitlines()
    assert "notes" not in first or not first.startswith("- "), said
    assert rest and all(line.startswith("- ") for line in rest), said


def test_a_reply_with_no_frame_keeps_the_note_before(chain):
    said = chain("what did we decide about the database", "are you sure", "when did I write that")[-1]
    assert "Which note do you mean" not in said, said
    #: "that" is the note the first answer led with. L-chat-635 made that answer lead with the latest decision
    #: (Postgres, 25 November) instead of the reversed first one (MongoDB, 1 October), so the date moved with it.
    assert "25 November" in said, said


def test_a_short_turn_after_an_answer_is_never_the_world(chain):
    said = chain("what is on my reading list", "which came first")[-1]
    assert "general knowledge" not in said, said


def test_a_world_question_with_no_answer_before_is_still_the_world(chain):
    #: Answered since 2026-12-26 from the built-in reference; that it is the world's and not the notes' is still said.
    assert "General knowledge, not from your notes" in chain("what is the capital of France")[-1]
