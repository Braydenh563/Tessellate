"""The agent drives the screen through the catalogue only (L-chat-990).

What it may reach, what the tool answers, and the audit row each step leaves.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.ai import screen_places, tools
from tessellate.core.database import AuditLog


def test_the_places_are_the_catalogue_rows_that_go_somewhere():
    found = screen_places.places()
    assert len(found) > 100
    assert {p.how for p in found} == {"tab", "reveal"}
    graph = screen_places.known("graph view")
    assert graph is not None and graph.step() == {"name": "Graph view", "tab": "graph"}
    #: A row that runs code is not a place: the agent points, it never presses.
    assert screen_places.known("Live captions") is None
    assert screen_places.known("Zoom the whole app") is None


def test_words_resolve_to_one_place_or_to_none():
    assert screen_places.resolve("Graph view").key == "graph"
    assert screen_places.resolve("  tasks in your notes ").key == "notes-tasks"
    with pytest.raises(LookupError):
        screen_places.resolve("#lock-password")
    with pytest.raises(LookupError):
        screen_places.resolve("")


def test_the_tool_answers_with_steps_for_the_page_and_writes_nothing(session):
    before = session.scalar(select(AuditLog.id).order_by(AuditLog.id.desc()).limit(1)) or 0
    result = tools.execute_tool(session, "find_on_screen", {"places": ["Graph view", "Tasks in your notes"]})
    assert result["client"] == {"screen": [{"name": "Graph view", "tab": "graph"}, {"name": "Tasks in your notes", "reveal": "notes-tasks"}]}
    assert result["shown"] == ["Graph view", "Tasks in your notes"]
    rows = session.scalars(select(AuditLog).where(AuditLog.id > before)).all()
    assert [row.action for row in rows] == ["ai_tool"]


def test_the_tool_refuses_a_place_it_does_not_know_and_too_many(session):
    unknown = tools.execute_tool(session, "find_on_screen", {"places": ["document.querySelector('#lock-submit').click()"]})
    assert "No place in the app" in unknown["error"] and "client" not in unknown
    many = tools.execute_tool(session, "find_on_screen", {"places": ["Graph view"] * 7})
    assert "at most 6" in many["error"]
    none = tools.execute_tool(session, "find_on_screen", {"places": []})
    assert "error" in none


def test_it_is_a_read_offered_by_cue_and_kept_from_outside_clients(app_state):
    from tessellate import mcp_server

    spec = tools.TOOLS["find_on_screen"]
    assert spec.skill_only and not spec.destructive
    assert "find_on_screen" not in tools.WRITE_TOOLS
    assert "find_on_screen" in mcp_server.CHAT_ONLY
    assert "find_on_screen" not in {s.name for s in mcp_server.offered_tools()}


def test_each_step_the_page_reports_is_one_audit_row(client, session):
    said = client.post("/screen-acts/steps", json={"steps": [{"name": "Graph view", "outcome": "shown"}, {"name": "Tasks in your notes", "outcome": "stopped"}]})
    assert said.status_code == 200 and said.json() == {"logged": 2}
    listed = client.get("/audit", params={"entity_type": "screen"})
    rows = listed.json() if isinstance(listed.json(), list) else listed.json().get("events", listed.json().get("rows", []))
    assert [(row["action"], row["actor"]) for row in rows] == [("ai_screen", "ai:find_on_screen")] * 2
    assert {row["detail"] for row in rows} == {"Showed Graph view", "Stopped before Tasks in your notes"}


def test_the_log_takes_only_catalogue_places_and_known_outcomes(client):
    made_up = client.post("/screen-acts/steps", json={"steps": [{"name": "Anything I like", "outcome": "shown"}]})
    assert made_up.status_code == 422
    outcome = client.post("/screen-acts/steps", json={"steps": [{"name": "Graph view", "outcome": "pressed"}]})
    assert outcome.status_code == 422
    long = client.post("/screen-acts/steps", json={"steps": [{"name": "Graph view", "outcome": "shown"}] * 7})
    assert long.status_code == 422
