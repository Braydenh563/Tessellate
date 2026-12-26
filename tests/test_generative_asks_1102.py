"""Audit 1028 E24: a generative ask (an essay, a timetable, a poem, an email,
"explain it simply") is answered with a line that says a model writes it, never
with note quotes. One list of generative verbs and things; many phrasings."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer, intent, utilities

NOW = datetime(2026, 11, 2, 9, 0)

GENERATIVE = [
    "write me an essay intro on WW1",
    "write an essay about the Krebs cycle",
    "Can you write me a poem about sourdough?",
    "please draft an email to the landlord",
    "draft a message to Sara",
    "give me a study plan for next week",
    "give me a revision timetable",
    "make a timetable for revision",
    "make me a revision schedule",
    "create a meal plan for the week",
    "come up with a story about a dragon",
    "compose a song about exams",
    "generate a cover letter",
    "help me write a speech for the wedding",
    "I need a paragraph about photosynthesis",
    "explain the Krebs cycle simply",
    "explain recursion like I'm five",
    "explain entropy in simple terms",
    "write a short story",
    "put together a workout plan",
]
NOT_GENERATIVE = [
    "write down milk",
    "create a note called Shopping with milk, eggs and bread",
    "make a note about my essay",
    "write a note about the dentist",
    "make a reminder for Friday",
    "create a checklist for the trip",
    "make a shopping list",
    "give me my schedule",
    "what did I write about my essay",
    "plan my week",
    "explain",
    "what is on my timetable",
    "remind me to write the essay on Friday",
    "give me an outline of the databases lecture",
    "outline lecture 5",
    "give me a summary of my notes on WW1",
]


@pytest.mark.parametrize("ask", GENERATIVE)
def test_a_generative_ask_says_it_needs_a_model(ask):
    assert utilities.kind_of(ask) == "generate", ask
    assert intent._classify(ask) == intent.UTILITY
    said = composer.compose(ask, [], today=NOW.date(), now=NOW)
    assert said and said["shape"] == "utility"
    assert "needs a model" in said["text"] and "Settings" in said["text"]
    assert "\u2014" not in said["text"] and "!" not in said["text"]


@pytest.mark.parametrize("ask", GENERATIVE[:4])
def test_it_is_not_answered_from_notes_even_when_a_note_matches(ask):
    notes = [{"id": 1, "content": "Sourdough: feed the starter, then bake at 230.", "created_at": "2026-10-01"}]
    said = composer.compose(ask, notes, today=NOW.date(), now=NOW)
    assert "needs a model" in said["text"] and "starter" not in said["text"]


@pytest.mark.parametrize("ask", NOT_GENERATIVE)
def test_a_note_command_or_a_notes_question_is_not_generative(ask):
    assert utilities.kind_of(ask) != "generate", ask


#: The reply was "that needs a model" until the app could write these itself (L-chat-8402). What the test holds is the
#: same: the ask is not answered with the notes that share its words. Each piece is now looked at for what makes it one.
@pytest.mark.parametrize(
    ("ask", "holds"),
    [
        ("write me an essay intro on WW1", r"(?is)first world war|\bww1\b"),
        ("make a timetable for revision", r"(?is)(?:monday|day 1|week 1).*(?:tuesday|day 2|week 2)"),
        ("write me a poem about the alliances", r"(?s)(?:[^\n]+\n){3}[^\n]+"),
    ],
)
def test_through_the_route_with_no_model_the_piece_is_written_and_no_note_is_quoted(client, session, ask, holds):
    import json
    import re

    from tessellate.entry import manager

    manager.create_entry(session, "# WW1 revision\n\nCauses of the war, the alliances, the timetable of battles.")
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": ask, "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    assert re.search(holds, said) and len(said.split()) > 25, said
    assert "needs a model" not in said and "timetable of battles" not in said and "Causes of the war, the" not in said, said


def test_with_a_model_running_a_generative_ask_goes_to_chat(monkeypatch):
    from tessellate.api import chat_service

    class _Running:
        def is_running(self):
            return True

    monkeypatch.setattr(chat_service.deps, "get_ollama", lambda: _Running())
    assert chat_service._worked_out("write me an essay intro on WW1") == (intent.SMALLTALK, None)
