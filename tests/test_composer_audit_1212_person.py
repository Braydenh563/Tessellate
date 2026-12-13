"""Composer audit 2026-12-12 row 5 (L-chat-474), in part: "Booked for 18
December at 10:30" says when the thing is, not that the writer booked it;
it was said back as "You booked for 18 December at 10:30"."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_digest_sentences import _second_person


@pytest.mark.parametrize("line", ["Booked for 18 December at 10:30", "Scheduled for Friday at 3pm", "Moved to Thursday", "Booked in for 3 March"])
def test_a_thing_set_for_a_day_is_not_the_writers_act(line):
    assert not _second_person(line).lower().startswith("you "), _second_person(line)


@pytest.mark.parametrize(("line", "said"), [("Booked flights to Lisbon", "you booked flights to Lisbon"), ("Baked banana bread", "you baked banana bread")])
def test_a_diary_line_is_still_the_writers(line, said):
    assert _second_person(line) == said


def test_answers_give_no_you_the_note_does_not(client, session, monkeypatch):
    """The row's chat repros: Dana's ask, a goal, book advice and a booking are never the writer's act."""
    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests.test_chat_quiz_route_l283 import NOW, _chat

    pin_clock(monkeypatch, NOW)
    for category, tag, body in (
        ("Work", "dana", "# 1:1 with Dana\n\nDana asked for a plan by 20 December. Dana said the launch slips to January."),
        ("Goals", "goals", "# Goals\n\n- Deadlift 120kg\n- Read 20 books\n- Save $5,000 for Japan"),
        ("Books", "books", "# Atomic Habits by James Clear\n\nFocus on systems, not goals. You fall to the level of your systems."),
        ("Health", "dentist", "Dentist said I need a filling. Booked for 18 November at 10:30. Costs $220."),
    ):
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()
    for question, wrong in (
        ("what did Dana ask for", "You asked"),
        ("read my goals", "You read 20"),
        ("what does atomic habits say", "You planned"),
        ("tell me about the dentist", "You booked"),
    ):
        said = _chat(client, question)["text"]
        assert wrong not in said, (question, said)
