"""L-chat-732: a goal's step is said with a colon or as a bare "mark X as done"."""
from __future__ import annotations

from datetime import datetime

from tessellate.ai import acts, goal_acts
from tessellate.repo import goals

NOW = datetime(2026, 3, 10, 9, 0)


def _plan(session, sentence: str) -> dict:
    return acts.preview(session, acts.parse(sentence, NOW))


def test_add_a_step_to_the_goal_with_a_colon():
    assert goal_acts.read("add a step to the golf goal: practise putting") == {"intent": "goal_step", "goal": "golf", "step": "practise putting"}
    assert goal_acts.read("add an item to my Learn Spanish goal: verbs") == {"intent": "goal_step", "goal": "Learn Spanish", "step": "verbs"}


def test_a_bare_mark_done_ticks_the_one_goal_step(session):
    goals.create(session, "Golf", items=[{"text": "fix the driver slice"}, {"text": "practise putting"}])
    session.commit()
    planned = _plan(session, "mark fix the driver slice as done")
    assert "card" in planned and "fix the driver slice" in planned["line"] and "Golf" in planned["line"], planned


def test_an_unknown_name_keeps_the_task_line(session):
    goals.create(session, "Golf", items=[{"text": "practise putting"}])
    session.commit()
    assert "card" not in _plan(session, "mark wax the car as done")


def test_new_document_called_makes_an_empty_titled_document(session):
    planned = _plan(session, "new document called Report draft")
    assert "card" in planned and "Report draft" in planned["line"], planned
    step = planned["card"]["steps"][0]
    assert step["arguments"] == {"title": "Report draft", "content": "\n", "blank": True}
    done = acts.run(session, planned["card"]["steps"])
    assert done["ok"], done



def test_a_fact_change_by_name_is_told_how_to_say_it():
    from tessellate.ai import composer

    # "change my handicap to 22" is an act now (fact_edit, L-chat-945): the line is for what no act reads.
    assert composer._unfinished_act("change my handicap to 22", NOW, []) is None  # noqa: SLF001
    line = composer._unfinished_act("change my title to Foo", NOW, [])  # noqa: SLF001
    assert line and "title" in line["text"] and "like this:" in line["text"], line
    assert composer._unfinished_act("change Bluegum-5G to 6G in the wifi note", NOW, []) is None  # noqa: SLF001
