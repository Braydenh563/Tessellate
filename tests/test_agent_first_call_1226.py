"""An instruction about the notebook starts with a call on a small model, however it is worded (the agent's jobs, 2026-12-26).

A real 1.5B told "Make one new note with everything from my two shopping notes" wrote the note out as prose, and told
"Throw away both shopping notes" said it had. "Make a note" and "pin" were already held to a call; these were not.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.ai.agent_turn import _requires_a_call

PLAN = SimpleNamespace(permitted=None, offered=[{"function": {"name": n}} for n in ("create_note", "delete_note", "edit_note", "search_notes")])


@pytest.mark.parametrize("asked", [
    "Make one new note with everything from my two shopping notes",
    "make me a new note about the shed",
    "Throw away both shopping notes, I have been to the shops",
    "delete the notes about the shed",
    "Please bin my old gym note",
    "Combine my two trip notes into one",
    "merge the shopping notes",
    "Change the street in my dentist note to Queen Street",
    "Replace oats with rye in the bread note",
    "The invoice is paid. Archive that note",
    "I've been to the shops, so throw away the shopping notes",
])
def test_an_instruction_about_the_notebook_starts_with_a_call(asked):
    assert _requires_a_call(asked, PLAN)


@pytest.mark.parametrize("asked", [
    "Change this sentence to the past tense: I walk home",
    "Combine these two sentences: it rained. We left.",
    "Make a joke about cats",
    "Make this shorter: the meeting ran on",
    "Replace the word good with something stronger: a good day",
    "Teach me how to merge sort",
    "Should I delete my old notes?",
    "How do I archive a note",
    "What did I throw away in the shed note",
    "Tell me how to delete a note",
    "I made a note about the shed yesterday",
    "Don't delete the shopping note",
])
def test_words_and_questions_are_left_to_the_model(asked):
    assert not _requires_a_call(asked, PLAN)
