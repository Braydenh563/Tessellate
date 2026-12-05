"""Goals from Chat (L-chat-290, L-chat-282): make a goal, add a step, tick or
untick one, finish, reopen or delete a goal, each a card that waits for Confirm
with an Undo, with or without a model. The steps are the agent's `edit_goals`,
so the Goals tab and Chat write the same rows."""
from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, goal_acts
from tessellate.repo import goals

NOW = datetime(2026, 3, 10, 9, 0)
MAKE = "make a goal called Learn Spanish with steps vocab, verbs and numbers"


def _do(session, sentence: str) -> dict:
    planned = acts.preview(session, acts.parse(sentence, NOW))
    if "card" not in planned:
        return planned
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    return {**planned, "done": done}


def _goal(session):
    return goals.find_by_words(session, "Learn Spanish")


def _ticked(session) -> list[str]:
    return [i.text for i in goals.items_of(session, _goal(session).id) if i.done_at]


@pytest.mark.parametrize(("said", "parsed"), [
    (MAKE, {"intent": "make_goal", "name": "Learn Spanish", "steps": ["vocab", "verbs", "numbers"]}),
    ("please create a new goal named Run 5k", {"intent": "make_goal", "name": "Run 5k", "steps": []}),
    ("add verbs to the Learn Spanish goal", {"intent": "goal_step", "goal": "Learn Spanish", "step": "verbs"}),
    ("tick off vocab on my Learn Spanish goal", {"intent": "goal_tick", "goal": "Learn Spanish", "step": "vocab", "done": True}),
    ("untick vocab on the Learn Spanish goal", {"intent": "goal_tick", "goal": "Learn Spanish", "step": "vocab", "done": False}),
    ("mark vocab done on the Learn Spanish goal", {"intent": "goal_tick", "goal": "Learn Spanish", "step": "vocab", "done": True}),
    ("finish the Learn Spanish goal", {"intent": "goal_finish", "goal": "Learn Spanish", "done": True}),
    ("reopen the Learn Spanish goal", {"intent": "goal_finish", "goal": "Learn Spanish", "done": False}),
    ("mark the Learn Spanish goal as done", {"intent": "goal_finish", "goal": "Learn Spanish", "done": True}),
    ("delete my Learn Spanish goal", {"intent": "goal_delete", "goal": "Learn Spanish"}),
])
def test_the_reader_takes_the_goal_and_the_step(said, parsed):
    assert goal_acts.read(said) == parsed, goal_acts.read(said)


@pytest.mark.parametrize("said", ["add milk to my shopping list", "tick off milk", "delete the Dentist reminder", "what goals do I have", "finish my essay"])
def test_a_sentence_without_the_word_goal_is_not_ours(said):
    assert goal_acts.read(said) is None


def test_make_waits_for_confirm_then_makes_it_with_its_steps(session):
    planned = acts.preview(session, acts.parse(MAKE, NOW))
    assert "card" in planned and "Learn Spanish" in planned["line"], planned
    assert not goals.page(session)["goals"], "nothing is written before Confirm"
    assert _do(session, MAKE)["done"]["ok"]
    assert [i.text for i in goals.items_of(session, _goal(session).id)] == ["vocab", "verbs", "numbers"]


def test_add_tick_untick_and_undo(session):
    _do(session, MAKE)
    _do(session, "add grammar to the Learn Spanish goal")
    assert "grammar" in [i.text for i in goals.items_of(session, _goal(session).id)]
    done = _do(session, "tick off vocab on the Learn Spanish goal")["done"]
    assert _ticked(session) == ["vocab"]
    acts.run(session, done["undo"])
    session.commit()
    assert _ticked(session) == []
    _do(session, "tick vocab on the Learn Spanish goal")
    _do(session, "untick vocab on the Learn Spanish goal")
    assert _ticked(session) == []


def test_finish_reopen_and_delete(session):
    _do(session, MAKE)
    done = _do(session, "finish the Learn Spanish goal")["done"]
    assert _goal(session).done_at is not None
    acts.run(session, done["undo"])
    session.commit()
    assert _goal(session).done_at is None
    removed = _do(session, "delete the Learn Spanish goal")["done"]
    assert not goals.page(session, None, "all")["goals"]
    acts.run(session, removed["undo"])
    session.commit()
    assert [i.text for i in goals.items_of(session, _goal(session).id)] == ["vocab", "verbs", "numbers"]


def test_a_state_already_true_or_a_wrong_name_says_so_and_writes_nothing(session):
    _do(session, MAKE)
    again = _do(session, "reopen the Learn Spanish goal")
    assert "card" not in again and "open already" in again["line"], again
    ticked = _do(session, "untick vocab on the Learn Spanish goal")
    assert "card" not in ticked and "not ticked already" in ticked["line"], ticked
    no_step = _do(session, "tick off piano on the Learn Spanish goal")
    assert "card" not in no_step and "no step like" in no_step["line"], no_step
    no_goal = _do(session, "finish the Chess goal")
    assert "card" not in no_goal and "Chess" in no_goal["line"], no_goal


def test_the_guide_says_chat_makes_goals():
    """Reads the Guide topic's text because standing order 13 moves help with the feature."""
    from tessellate.ai import help_chat

    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "goals-lists")
    assert "make a goal called" in body and "tick" in body and "finish the" in body
