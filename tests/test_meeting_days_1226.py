"""A meeting's own date in the agenda: a row by its title and time, never its raw "Date: 2026-..." line, and a note that
opens with a property block is named by its heading."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_frame, composer_plan
from tessellate.ai.composer_study import Ctx

NOW = datetime(2026, 12, 24, 10, 30)  # a Thursday


def _meeting(note_id: int, title: str, when: str) -> dict:
    content = f"---\ntype: Meeting\ndate: {when}\nattendees: [Priya]\n---\n# {title}\n\n## Agenda\n\n1. Budget\n"
    return {"id": note_id, "content": content, "created_at": datetime(2026, 12, 1, 9), "tags": ["meeting"]}


NOTES = [_meeting(1, "Harbour sync", "2026-12-25 14:00"), _meeting(2, "Boat plans", "2026-12-30"), _meeting(3, "Budget", "2027-01-08 09:30")]
OWN = {"id": 7, "text": "Harbour sync", "due_at": datetime(2026, 12, 25, 14), "done": False, "entry_id": 1}
FERRY = {"id": 8, "text": "Book the ferry", "due_at": datetime(2026, 12, 25, 17), "done": False, "entry_id": None}


def _ask(question: str, reminders=(), notes=NOTES) -> str:
    reply = composer_plan.answer(Ctx(question=question, notes=list(notes), now=NOW, reminders=list(reminders), goals=[]))
    return reply.text if reply else ""


def test_a_note_with_a_property_block_is_named_by_its_heading():
    assert composer_frame.name_of(NOTES[0]) == composer_frame.link_text(NOTES[0]) == "Harbour sync"
    bare = {"id": 9, "content": "---\ntype: Recipe\n---\nBoil the rice for ten minutes"}
    assert composer_frame.name_of(bare) == "Boil the rice for ten minutes"


def test_a_meeting_is_a_row_by_its_title_and_time_in_the_days_order():
    said = _ask("what is on tomorrow", [FERRY])
    assert "- [Harbour sync](#/notes/1) (meeting, 2pm)\n- Book the ferry (reminder, 5pm)" in said
    assert "Date:" not in said


def test_a_meeting_and_its_own_reminder_are_one_row():
    said = _ask("what is on tomorrow", [OWN])
    assert said.count("Harbour sync") == 1
    assert "- [Harbour sync](#/notes/1) (meeting, 2pm)" in said


@pytest.mark.parametrize("asked", ["what meetings do I have this week", "any meetings this week?", "do I have any meetings this week", "my meetings this week"])
def test_the_meetings_of_a_week_are_that_weeks(asked):
    said = _ask(asked, [FERRY])
    assert "Harbour sync" in said and "Boat plans" not in said and "Budget" not in said


@pytest.mark.parametrize("asked", ["what meetings do I have", "what meetings are coming up", "show me my meeting schedule"])
def test_every_meeting_ahead(asked):
    said = _ask(asked, [FERRY])
    assert said.startswith("3 meetings ahead in your notes:")
    assert "Book the ferry" not in said


def test_a_day_with_no_meeting_says_so():
    assert _ask("do I have any meetings today") == (
        "No meeting is written for today. The next, Friday 25 December:\n\n- [Harbour sync](#/notes/1) (meeting, 2pm)"
    )
    #: Asked of the day itself, what comes after it is no meeting on it.
    assert not _ask("are we meeting today").startswith("Yes")
