"""L-chat-948: app commands and generative asks are never quoted from notes (fixed clock, fake transport)."""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock


def _stream(client, question):
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                text += event.get("delta", "") if event.get("type") == "answer" else ""
    return text


@pytest.fixture
def seeded(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    return client


def test_lock_the_app_says_where_the_lock_is(seeded):
    said = _stream(seeded, "lock the app")
    assert "lock button" in said and "splits house bills" not in said


def test_the_lock_code_question_is_still_a_notes_question(seeded):
    assert "4821" in _stream(seeded, "what is the lock code on my bike")


def test_translate_thanks_is_a_translation_not_a_thank_you(seeded):
    said = _stream(seeded, "translate thank you to japanese")
    assert "needs a model" in said and "No problem" not in said


@pytest.mark.parametrize("ask", ["draft a text to karen saying I can't cover thursday", "write me a text for karen"])
def test_drafting_a_text_needs_a_model_and_quotes_no_note(seeded, ask):
    said = _stream(seeded, ask)
    assert "needs a model" in said and "roster" not in said


def test_a_text_message_question_is_still_read_from_the_notes(seeded):
    assert "roster" in _stream(seeded, "what did karen ask me to do")


def test_free_weekdays_are_dates_not_repeated_names():
    from datetime import date, timedelta

    from tessellate.ai import composer_plan

    days = [date(2026, 12, 21) + timedelta(days=n) for n in range(14)]
    said = composer_plan._busiest([], days, {d: 2 if d.day == 22 else 0 for d in days})
    free = said.split("Free weekdays:")[1].strip(" .")
    parts = [p.strip() for p in free.split(",")]
    assert len(set(parts)) == len(parts) and all(any(c.isdigit() for c in p) for p in parts), said


def test_with_a_model_running_a_study_plan_goes_to_the_model_not_the_agenda(ai_client, fake_ollama):
    said = _stream(ai_client, "write me a study plan for the mid sem")
    assert "Free weekdays" not in said and "The next two weeks" not in said
    assert fake_ollama.chat_calls or "Here's what I found" in said
