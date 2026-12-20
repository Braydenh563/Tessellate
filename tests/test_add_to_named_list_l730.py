"""L-chat-730: "add X to the Y list" goes to the list or goal named Y, never to a note that only has the word.

`_resolve_one` resolved notes only, so the list Groceries lost to a note "Budget" whose body said "Groceries".
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts
from tessellate.entry import manager
from tessellate.repo import goals

NOW = datetime(2026, 3, 10, 9, 0)


def _seed(session):
    manager.create_entry(session, "# Budget\n\nGroceries 90 dollars a week\nRent 800")
    goals.create(session, "Groceries", kind="list")
    session.commit()


def _plan(session, said):
    return acts.preview(session, acts.parse(said, NOW))


@pytest.mark.parametrize("said", ["add milk to the groceries list", "add milk to my Groceries list"])
def test_a_named_list_beats_a_note_that_holds_the_word(session, said):
    _seed(session)
    planned = _plan(session, said)
    step = planned["card"]["steps"][0]
    assert step["name"] == "edit_goals", planned
    assert step["arguments"]["item"].lower() == "milk" and step["arguments"]["action"] == "add"
    assert "Budget" not in planned["card"]["label"]


def test_a_named_goal_takes_the_add_too(session):
    _seed(session)
    goals.create(session, "Learn Spanish", kind="goal")
    session.commit()
    step = _plan(session, "add verbs to the Learn Spanish goal")["card"]["steps"][0]
    assert step["name"] == "edit_goals"


def test_a_note_with_that_title_still_takes_the_add(session):
    manager.create_entry(session, "# Packing list\n\n- [ ] shoes")
    session.commit()
    planned = _plan(session, "add socks to the packing list")
    assert planned["card"]["steps"][0]["name"] == "edit_note", planned


def test_a_body_word_alone_is_never_enough_for_a_write(session):
    manager.create_entry(session, "# Budget\n\nGroceries 90 dollars a week")
    session.commit()
    planned = _plan(session, "add milk to the groceries list")
    assert "Budget" not in str(planned.get("card", {}).get("label", ""))
    assert not any(s["name"] == "edit_note" for s in planned.get("card", {}).get("steps", []))
