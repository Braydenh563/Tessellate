"""Composer audit 2026-12-12 row 11 (L-chat-480): app-help and small-talk
routers took notebook questions, and note keywords took capability ones.
Each pair is one question and the router it belongs to."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests import _seed_composer_1212_routers as routers
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    return lambda q, h=None: _chat(client, q, h)["text"]


@pytest.fixture
def ask_guides(client, session, monkeypatch):
    pin_clock(monkeypatch, routers.NOW)
    routers.seed(session)
    return lambda q: _chat(client, q)["text"]


#: "are you a model" is the model-status ask since L-chat-797: still the app's own answer before any note, in its own words.
@pytest.mark.parametrize(("question", "marker"), [("help", "I answer from your notes"), ("are you a model", "composed from your notes"), ("what can you do without a model", "I answer from your notes")])
def test_a_capability_ask_is_answered_before_the_notes(ask, question, marker):
    said = ask(question)
    assert marker in said, said
    assert "service model" not in said.lower(), said


def test_a_question_naming_a_person_is_never_small_talk(ask):
    said = ask("does Maya like surprises")
    assert "What can I find for you" not in said, said
    assert "Maya" in said, said


def test_we_decided_is_a_notes_question_unless_the_chat_is_named(ask):
    said = ask("what did we decide about the database")
    assert "no earlier chat" not in said, said
    assert "Database choice" in said, said


def test_start_a_new_chat_is_the_chat_tool(ask):
    said = ask("start a new chat")
    #: Chat opens it (`place_acts`), where it used to say which key does.
    assert said == "Starting a new chat. This one stays in your chats.", said
    assert "deadlift" not in said.lower(), said


@pytest.mark.parametrize("question", ["you missed my main note", "you forgot the main one"])
def test_a_feedback_phrase_gets_the_feedback_reply(ask, question):
    said = ask(question)
    assert said.startswith("Sorry"), said
    assert "notes about missed" not in said, said


def test_a_reminders_ask_reads_the_reminders(ask):
    assert ask("what's my next reminder").startswith("You have no reminders waiting."), "reminders"


def test_a_date_ahead_is_worked_out(ask):
    assert ask("what's the date in 10 days").startswith("10 days from today is Tuesday 22 December 2026."), "date"


def test_a_how_to_a_guide_note_answers_is_the_note(ask_guides):
    said = ask_guides("how do I start a conversation")
    assert "ask an open question about something you both can see" in said, said
    assert "Listen for a detail and ask about it" in said, said
    assert "Ctrl/Cmd+Shift+A" not in said, said


def test_try_a_subject_the_notes_hold_is_the_notes(ask_guides):
    said = ask_guides("try physics")
    assert "Physics revision" in said, said
    assert "Graph tab" not in said, said


def test_a_how_to_no_note_answers_is_still_the_guide(ask):
    assert "Chat tab" in ask("how do I start a conversation")


def test_a_feeling_asked_recently_reads_this_weeks_notes(ask_guides):
    said = ask_guides("what made me happy recently")
    assert "walk by the river" in said, said
