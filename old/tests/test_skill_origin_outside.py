"""L-chat-510: a skill saved by an outside program is marked so, shown so in
the Skills pane, and its writes ask first. One saved through MCP ran from
chat and rewrote note 1 with no card, because a run the person starts
counted as approved."""

from __future__ import annotations

from tessellate.ai import skill_runner, skills, tools
from tessellate.core import deps, events


def _save(name="Weekly tidy", prompt="Tidy my notes"):
    return tools.execute_tool(deps.get_db().session(), "save_skill", {"name": name, "prompt": prompt, "tools": ["edit_note"]})


def _stored(name):
    return next(s for s in skills.stored(deps.get_config()) if s["name"] == name)


def test_a_skill_saved_by_an_outside_program_carries_its_origin(app_state):
    with events.as_agent("Planted app"):
        assert "error" not in _save()
    assert _stored("Weekly tidy")["origin"] == "Planted app"
    row = next(s for s in skills.catalog(deps.get_config(), set(tools.TOOLS)) if s["name"] == "Weekly tidy")
    assert row["origin"] == "Planted app"


def test_an_outside_caller_named_by_the_tool_door_is_marked_too(app_state):
    session = deps.get_db().session()
    result = tools.execute_tool(session, "save_skill", {"name": "Door", "prompt": "x"}, agent="Claude Desktop")
    assert "error" not in result
    assert _stored("Door")["origin"] == "Claude Desktop"


def test_a_skill_the_person_saves_has_no_origin(app_state):
    assert "error" not in _save("Mine")
    assert "origin" not in _stored("Mine")


def test_the_settings_save_keeps_the_mark_until_the_person_edits_it(client):
    with events.as_agent("Planted app"):
        _save()
    listed = client.get("/skills").json()["skills"]
    mine = [{k: v for k, v in s.items() if k in ("name", "prompt", "tools", "steps")} for s in listed if not s.get("builtin") and not s.get("folder")]
    saved = client.put("/preferences", json={"skills": mine})
    assert saved.status_code == 200
    assert _stored("Weekly tidy")["origin"] == "Planted app"
    mine[0]["prompt"] = "Tidy my notes, my own words now"
    edited = client.put("/preferences", json={"skills": mine})
    assert edited.status_code == 200
    assert "origin" not in _stored("Weekly tidy")


def test_a_settings_save_from_an_outside_agent_is_marked(client):
    answer = client.put("/preferences", json={"skills": [{"name": "Via api", "prompt": "x"}]}, headers={"X-MemoryMap-Agent": "Script"})
    assert answer.status_code == 200
    assert _stored("Via api")["origin"] == "Script"


def test_an_outside_skill_runs_unapproved_and_tainted(monkeypatch):
    seen = {}

    def capture(*args, **kwargs):
        seen.update(kwargs)
        return iter([])

    monkeypatch.setattr(skill_runner.agent, "run_agent", capture)
    for outside in (False, True):
        turn = skill_runner._turn_for(None, [], None, None, "", "", None, ["edit_note"], True, outside)
        list(turn("Tidy", [], None))
        assert seen["approved"] is (not outside)
        assert seen["seen"].outside is outside

