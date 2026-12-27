"""Composer audit 2026-12-12 row 17 (L-chat-486): "read me the chickpea
curry recipe" gave eight items with the steps under the wrong label and two
steps dropped; "read the standup notes" gave an overview of three notes;
"what was decided" and "what does Lena need to do" each dropped a line.

"read" and "show me" a named note now return its own structure in order
(headings, every item, numbered steps), capped by length and not by an item
count; a section asked for ("what was decided") is that section whole; a
person's actions are every line that names them. Read aloud in each
assertion. Fixed clock."""

from __future__ import annotations

from tessellate.ai import cite_marks
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def _ask(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return _chat(client, question)["text"]


def test_a_recipe_is_read_whole_with_its_sections(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "read me the chickpea curry recipe")
    #: Read aloud: "Chickpea curry, as you wrote it:" then Ingredients with six items, Steps with four.
    assert said.startswith("**Chickpea curry**, as you wrote it:"), said
    ingredients, steps = said.index("**Ingredients**"), said.index("**Steps**")
    assert ingredients < said.index("- 1 onion") < said.index("- A handful of spinach") < steps, said
    for step in ("1. Fry the onion and garlic.", "2. Add the curry paste and cook for a minute.", "3.", "4."):
        assert step in said[steps:], (step, said)


def test_goals_are_read_whole(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "read my goals")
    for goal in ("Deadlift 120kg", "Read 20 books", "Save $5,000 for Japan", "Run a half marathon"):
        assert f"- {goal}" in said, (goal, said)


def test_a_note_named_by_its_first_line_is_read_not_summarised(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "read the standup notes")
    #: Read aloud: "Standup notes, as you wrote it: Raj is blocked on the API keys. Dana wants the Q4 report draft by Wednesday."
    assert said.startswith("**Standup notes**, as you wrote it:"), said
    assert "Raj is blocked on the API keys. Dana wants the Q4 report draft by Wednesday." in said, said
    assert "three notes" not in said and "AWS" not in said, said


def test_a_section_asked_for_is_said_whole(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what was decided in the project sync")
    #: Read aloud: "Two decisions in your Project sync note: Launch moves to 15 January. Export moves to January."
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert cite_marks.plain(said).startswith("Two decisions in your Project sync note:"), said
    assert "- Launch moves to 15 January" in said and "- Export moves to January" in said, said
    assert "Lena" not in said, said


def test_a_persons_actions_are_every_line_naming_them(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what does Lena need to do")
    #: Read aloud: "Lena needs to update the roadmap and email the beta testers."
    assert said.startswith("Lena needs to update the roadmap and email the beta testers."), said
    assert "Sam" not in said, said
