"""Source text: one test reads the catalogue's own JS rows, because the rule it keeps (no place opens something that writes) is about the rows' words, not behaviour.

The agent drives the screen through the catalogue only (L-chat-990): what it may reach, what the tool answers, and the audit row each step leaves.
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
    walk = result["client"].pop("walk")
    assert result["client"] == {"screen": [{"name": "Graph view", "tab": "graph"}, {"name": "Tasks in your notes", "reveal": "notes-tasks"}]}
    assert walk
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
    walk = screen_places.issue([{"name": "Graph view"}, {"name": "Tasks in your notes"}])
    said = client.post("/screen-acts/steps", json={"walk": walk, "steps": [{"name": "Graph view", "outcome": "shown"}, {"name": "Tasks in your notes", "outcome": "stopped"}]})
    assert said.status_code == 200 and said.json() == {"logged": 2}
    #: Each step of a walk is taken once; a walk never issued takes none.
    again = client.post("/screen-acts/steps", json={"walk": walk, "steps": [{"name": "Graph view", "outcome": "shown"}]})
    forged = client.post("/screen-acts/steps", json={"walk": "never", "steps": [{"name": "Graph view", "outcome": "shown"}]})
    assert again.status_code == forged.status_code == 422
    listed = client.get("/audit", params={"entity_type": "screen"})
    rows = listed.json() if isinstance(listed.json(), list) else listed.json().get("events", listed.json().get("rows", []))
    assert [(row["action"], row["actor"]) for row in rows] == [("ai_screen", "ai:find_on_screen")] * 2
    assert {row["detail"] for row in rows} == {"Showed Graph view", "Stopped before Tasks in your notes"}


def test_the_log_takes_only_catalogue_places_and_known_outcomes(client):
    made_up = client.post("/screen-acts/steps", json={"walk": "x", "steps": [{"name": "Anything I like", "outcome": "shown"}]})
    assert made_up.status_code == 422
    outcome = client.post("/screen-acts/steps", json={"walk": "x", "steps": [{"name": "Graph view", "outcome": "pressed"}]})
    assert outcome.status_code == 422
    long = client.post("/screen-acts/steps", json={"steps": [{"name": "Graph view", "outcome": "shown"}] * 7})
    assert long.status_code == 422


def test_no_place_opens_something_that_writes():
    """Review of L-chat-990: the tool is a read with no card, so a place's opener only moves and points."""
    import re
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "frontend/js/reveal-targets.js").read_text(encoding="utf-8")
    writes = re.compile(r"\b(?:create|new[A-Z]\w*|start\w*|record\w*|export\w*|openNew\w*|open(?:Todays|Voice|Meeting)\w*|\w*Create\w*)\(")
    for place in screen_places.places():
        if place.how != "reveal":
            continue
        row = re.search(rf'^\s*"?{re.escape(place.key)}"?: \{{(.*)$', text, flags=re.M)
        if row and "open:" in row.group(1):
            assert not writes.search(row.group(1)), f"{place.name} ({place.key}) opens something that writes: add it to screen_places.WRITES"
    for key in ("map-create", "chat-new", "doc-new", "todays-note", "workspace-new"):
        assert screen_places.WRITES >= {key}
        assert all(p.key != key for p in screen_places.places())
    assert screen_places.known("Mind maps") is None or screen_places.known("Mind maps").key != "map-create"


def test_the_sentence_that_names_the_tool_is_not_a_find_of_saved_views():
    """The first end-to-end run (L-chat-990): "show me where the graph view is on screen" was answered
    "No graph view is saved" by the kinds reader before any model, and the tool was the last of 27 schemas."""
    from datetime import datetime

    from tessellate.api import chat_extra

    said = "show me where the graph view is on screen"
    assert tools.keep_first_for(said)[0] == "find_on_screen"
    assert tools.keep_first_for("list my tags") is None
    assert chat_extra.kinds_events(None, said, datetime(2026, 12, 20)) is None
