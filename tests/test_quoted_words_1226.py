"""A quoted phrase a note spells another way is named as that (the agent's jobs, 2026-12-26)."""

from __future__ import annotations

import pytest

from tessellate.ai import agent_turn, librarian, quoted_words

NOTE = "Snowdon trip: carry the new boots, start at Pen-y-Pass at 7am"


@pytest.mark.parametrize(("asked", "written"), [
    ("Search my notes for 'Pen y Pas' and tell me when I start", "Pen-y-Pass"),
    ("what does \"snowden trip\" say", "Snowdon trip"),
    ("find “new bots” for me", "new boots"),
])
def test_a_near_spelling_is_named(asked, written):
    assert quoted_words.hint(asked, NOTE).endswith(f"is written “{written}” here)")


@pytest.mark.parametrize("asked", [
    "search my notes for 'Pen-y-Pass'",
    "search my notes for \"new boots\"",
    "find “new boot” for me",
    "search my notes for 'Scafell Pike'",
    "it's what I don't know about the trip",
    "what's in Sam's note about Anna's trip",
    "find 'old boots'",
    "when do I start on Snowdon",
    "",
])
def test_nothing_is_said_of_the_same_words_or_of_others(asked):
    assert quoted_words.hint(asked, NOTE) == ""


def test_both_prompts_carry_it():
    note = {"id": 3, "content": NOTE, "category": "Misc", "match_info": {"type": "keyword", "terms": ["pen"]}}
    asked = "Search my notes for 'Pen y Pas' and tell me when I start"
    assert "is written “Pen-y-Pass” here" in librarian._note_line(1, note, [note], asked)
    assert "is written “Pen-y-Pass” here" in str(agent_turn.build_agent_messages(asked, [note]))
