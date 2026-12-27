"""A total asked for is worked out by the app beside the note (the agent's jobs, 2026-12-26)."""

from __future__ import annotations

import pytest

from tessellate.ai import added_up, agent_turn, librarian

BUDGET = "Trip budget: 120 pounds for petrol, 80 pounds for food"
ASKED = "How much is my trip budget in total?"


@pytest.mark.parametrize(("content", "said"), [
    (BUDGET, "200 pounds"),
    ("Rent £500, food £80.50", "£580.50"),
    ("Flights $1,200 and a hotel $300", "$1,500"),
])
def test_a_plain_list_of_amounts_is_added(content, said):
    assert added_up.hint(ASKED, content) == f" (its amounts add up to {said})"


@pytest.mark.parametrize(("asked", "content"), [
    ("What is my trip budget?", BUDGET),
    (ASKED, "Total £200: £120 petrol and £80 food"),
    (ASKED, "Paid $20 of the $100 bill"),
    (ASKED, "Down from $150 to $68"),
    (ASKED, "Petrol £120, hotel $80"),
    (ASKED, "Petrol 120 pounds"),
    (ASKED, "Start at 7am, 12 km, 3 friends"),
])
def test_anything_else_is_left_to_the_note(asked, content):
    assert added_up.hint(asked, content) == ""


def test_both_prompts_carry_it():
    note = {"id": 5, "content": BUDGET, "category": "Misc"}
    assert "add up to 200 pounds" in librarian._note_line(1, note, [note], ASKED)
    assert "add up to 200 pounds" in str(agent_turn.build_agent_messages(ASKED, [note]))
