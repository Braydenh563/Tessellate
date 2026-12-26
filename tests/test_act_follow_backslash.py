"""A follow-on said in full keeps a backslash in the note's name or words (they were read as a pattern's template)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import act_follow
from tessellate.core import deps
from tessellate.entry import manager

NOW = datetime(2026, 12, 26, 10, 0)


@pytest.mark.parametrize("name", [r"C:\Users", r"\1 rent"])
def test_it_is_the_note_with_a_backslash_in_its_name(app_state, name: str) -> None:
    act = {"intent": "pin", "about": name, "single": True}
    assert act_follow._by_name("delete it", act, NOW) == f"delete the {name} note"


def test_the_day_before_an_exam_with_a_backslash(app_state) -> None:
    with deps.get_db().session() as session:
        note = manager.create_entry(session, r"My C:\Users exam is on 29 December")
        session.commit()
        said = act_follow._day_before(session, "remind me the day before", [{"question": "x", "answer": ""}], note.id, NOW)
    assert said and r"my C:\Users exam" in said, said
