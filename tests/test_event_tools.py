"""`add_event` and `list_events` (TIMELINE_PLAN 12 rows 7 and 8), on the fixed clock `pin_clock` sets."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import tools
from tessellate.ai.tools.tool_table import TOOLS
from tessellate.core.database import Reminder
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def test_an_event_is_added_with_its_span_place_and_people(ai_client, session):
    made = tools.execute_tool(session, "add_event", {
        "text": "Lunch with Sam", "when": "2030-03-04T12:00", "end": "2030-03-04T13:30", "location": "Corner Cafe", "people": ["Sam", "sam", "Priya"],
    })
    row = session.get(Reminder, made["id"])
    assert (row.kind, row.location, json.loads(row.people)) == ("event", "Corner Cafe", ["Sam", "Priya"])
    assert row.end_at is not None and row.end_at > row.due_at
    assert made["people"] == ["Sam", "Priya"] and row.done is False


def test_a_time_alone_for_the_end_lands_on_the_start_day(ai_client, session):
    made = tools.execute_tool(session, "add_event", {"text": "Call", "when": "2030-03-04T10:00", "end": "11:30am"})
    row = session.get(Reminder, made["id"])
    assert (row.end_at.date(), row.end_at.hour, row.end_at.minute) == (row.due_at.date(), 11, 30)


def test_a_past_event_is_logged_done(ai_client, session):
    made = tools.execute_tool(session, "add_event", {"text": "Call with Ana", "when": "2020-01-02T10:00", "people": ["Ana"]})
    assert session.get(Reminder, made["id"]).done is True


def test_an_unreadable_start_or_an_end_before_it_is_refused(ai_client, session):
    assert "error" in tools.execute_tool(session, "add_event", {"text": "x", "when": "blorp"})
    early = tools.execute_tool(session, "add_event", {"text": "x", "when": "2030-03-04T12:00", "end": "2030-03-04T11:00"})
    assert "before the start" in early["error"]


def test_the_same_event_twice_is_one(ai_client, session):
    args = {"text": "Standup", "when": "2030-03-04T09:00"}
    first = tools.execute_tool(session, "add_event", args)
    again = tools.execute_tool(session, "add_event", args)
    assert again["id"] == first["id"] and again.get("existing")


def test_list_events_lists_events_only_and_filters_by_person(ai_client, session):
    tools.execute_tool(session, "set_reminder", {"text": "plain reminder", "due_at": "2030-03-01T09:00"})
    tools.execute_tool(session, "add_event", {"text": "With Sam", "when": "2030-03-04T09:00", "people": ["Sam"]})
    tools.execute_tool(session, "add_event", {"text": "With Ana", "when": "2030-03-05T09:00", "people": ["Ana"]})
    tools.execute_tool(session, "add_event", {"text": "Old", "when": "2020-01-01T09:00", "people": ["Sam"]})
    every = tools.execute_tool(session, "list_events", {})
    assert [e["text"] for e in every["events"]] == ["With Sam", "With Ana"]
    sams = tools.execute_tool(session, "list_events", {"person": "sam", "include_past": True})
    assert [e["text"] for e in sams["events"]] == ["Old", "With Sam"]


def test_the_two_tools_are_registered_with_short_descriptions():
    assert {"add_event", "list_events"} <= set(TOOLS)
    assert all(len(TOOLS[n].description) <= 80 for n in ("add_event", "list_events"))
