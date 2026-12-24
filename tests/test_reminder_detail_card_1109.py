"""L-chat-1109: the reminder Confirm card says the detail it picked up; 'with Name' reads a person only."""
from __future__ import annotations

from datetime import datetime

from tessellate.ai import commands, reminder_detail

NOW = datetime(2026, 12, 21, 9, 0)


def test_with_a_tool_is_not_a_person():
    text, found = reminder_detail.split("fix the bug with Docker tomorrow")
    assert "people" not in found and "Docker" in text


def test_with_a_person_still_is():
    _, found = reminder_detail.split("call the dentist with Sam and Priya")
    assert found["people"] == ["Sam", "Priya"]


def test_says_names_each_field():
    said = reminder_detail.says({"people": ["Sam"], "location": "Main street clinic", "importance": "important"})
    assert said == "with Sam, at Main street clinic, marked important"
    assert reminder_detail.says({}) == ""


def test_the_confirm_label_carries_it(session):
    said = "remind me to call the dentist tomorrow 9am with Sam; location: Main street clinic"
    plan = commands.plan(session, commands.read_typed(said, NOW))
    assert "with Sam" in plan["line"] and "Main street clinic" in plan["line"], plan
