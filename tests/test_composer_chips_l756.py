"""A chip is offered only when pressing it answers (L-chat-756, deep audit composer C-28): "Which is higher?" needs two
figures in the answer, a reminder chip needs a name and not a mood sentence, and no chip names "note about X"."""

from __future__ import annotations

from tessellate.ai import composer_chips

TODAY = "2026-12-20"
BUDGET = {"id": 1, "content": "# Budget A\n\nRent: 220\nFood: 90"}
BUDGET_B = {"id": 2, "content": "# Budget B\n\nRent: 250\nFood: 80"}
FRAME = {"note_ids": [1, 2], "dates": [], "ask": "budgets"}


def test_which_is_higher_needs_two_figures_in_the_answer():
    assert "Which is higher?" not in composer_chips.frame_chips(FRAME, [BUDGET, BUDGET_B], "Two budgets are in your notes.", TODAY)
    said = "- Budget A: $220 a week\n- Budget B: $250 a week"
    assert "Which is higher?" in composer_chips.frame_chips(FRAME, [BUDGET, BUDGET_B], said, TODAY)


def test_a_mood_sentence_is_no_name_to_remind_about():
    note = {"id": 3, "content": "# Felt good today\n\nWent for a run."}
    chips = composer_chips.frame_chips({"note_ids": [3], "dates": ["2026-12-25"], "ask": "x"}, [note], "Written on 25 December.", TODAY)
    assert not [c for c in chips if c.startswith("Remind me about")], chips


def test_a_named_event_is_still_offered_a_reminder():
    note = {"id": 4, "content": "# Jess's party\n\nSaturday 2 January at the beach."}
    chips = composer_chips.frame_chips({"note_ids": [4], "dates": ["2027-01-02"], "ask": "x"}, [note], "Jess's party is on 2 January.", TODAY)
    assert "Remind me about Jess's party the day before" in chips, chips
