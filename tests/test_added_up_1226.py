"""A total asked for is worked out by the app beside the note (the agent's jobs, 2026-12-26)."""

from __future__ import annotations

import pytest

from tessellate.ai import agent_turn, composer_added, librarian

BUDGET = "Trip budget: 120 pounds for petrol, 80 pounds for food"
ASKED = "How much is my trip budget in total?"


@pytest.mark.parametrize(("content", "said"), [
    (BUDGET, "200 pounds"),
    ("Rent £500, food £80.50", "£580.50"),
    ("Flights $1,200 and a hotel $300", "$1,500"),
])
def test_a_plain_list_of_amounts_is_added(content, said):
    assert composer_added.hint(ASKED, content) == f" (its amounts add up to {said})"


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
    assert composer_added.hint(asked, content) == ""


def test_both_prompts_carry_it():
    note = {"id": 5, "content": BUDGET, "category": "Misc"}
    assert "add up to 200 pounds" in librarian._note_line(1, note, [note], ASKED)
    assert "add up to 200 pounds" in str(agent_turn.build_agent_messages(ASKED, [note]))


@pytest.mark.parametrize("asked", [ASKED, "what is my trip budget in total", "total trip budget", "add up my trip budget"])
@pytest.mark.parametrize(("content", "said"), [
    (BUDGET, "200 pounds"),
    ("Trip budget: 120 pounds for petrol and 80 pounds for food", "200 pounds"),
    ("Trip budget: £120 for petrol, £80 for food, £35 parking", "£235"),
])
def test_the_app_says_the_whole_sum_and_never_one_amount_of_it(asked, content, said):
    """The app handed a real 1.5B "Food £80." as its worked answer, and it said the budget was £80 (five runs of five)."""
    from datetime import date

    from tessellate.ai import composer_digest

    notes = [{"id": 1, "content": content, "created_at": "2026-12-20"}, {"id": 2, "content": "Trip up Snowdon: start 7am", "created_at": "2026-12-20"}]
    assert composer_digest.answer(asked, notes, today=date(2026, 12, 26))["text"].startswith(f"Your trip budget adds up to {said}: ")
    assert composer_digest.exact(asked, notes, today=date(2026, 12, 26))["text"].startswith(f"Your trip budget adds up to {said}")


@pytest.mark.parametrize("content", ["Trip budget: £200, of which £80 is food", "Trip budget: £300. Spent £120 so far"])
def test_part_of_a_budget_is_not_its_total(content):
    from datetime import date

    from tessellate.ai import composer_digest

    notes = [{"id": 1, "content": content, "created_at": "2026-12-20"}]
    said = (composer_digest.answer("add up my trip budget", notes, today=date(2026, 12, 26)) or {}).get("text", "")
    assert not said or content.partition(": ")[2][:4] in said
