"""The Adapt to me registry (L-world-class-2074): every learned source lists, edits, removes and resets in one place."""

from __future__ import annotations

import pytest

from tessellate.ai import adapt, learning, memory
from tessellate.core.database import Entry, UserPreference


@pytest.fixture()
def fresh_registry():
    from tessellate.ai import adapt_sources  # noqa: F401, PLC0415  # registers the built-in sources

    saved = dict(adapt.SOURCES)
    yield
    adapt.SOURCES.clear()
    adapt.SOURCES.update(saved)


def test_one_call_registers_a_source(session, fresh_registry):
    adapt.register("pace", "Suggestion pacing", why="You dismissed three.", list=lambda s: [{"id": "1", "text": "Slower"}])
    out = adapt.overview(session)
    got = next(s for s in out["sources"] if s["id"] == "pace")
    assert got["items"] == [{"id": "1", "text": "Slower", "why": "You dismissed three."}]
    assert not got["can_edit"] and not got["can_remove"] and not got["can_reset"]


def test_an_item_can_carry_its_own_why(session, fresh_registry):
    adapt.register("x", "X", why="default", list=lambda s: [{"id": "1", "text": "a", "why": "own"}])
    assert adapt.overview(session)["sources"][-1]["items"][0]["why"] == "own"


def test_edit_remove_reset_reach_the_source(session, fresh_registry):
    seen = []
    adapt.register(
        "x", "X", why="w", list=lambda s: [],
        edit=lambda s, i, t: seen.append(("edit", i, t)),
        remove=lambda s, i: seen.append(("remove", i)),
        reset=lambda s: seen.append(("reset",)) or 3,
    )
    adapt.edit(session, "x", "7", "new")
    adapt.remove(session, "x", "7")
    assert adapt.reset(session, "x") == (3, None)
    assert seen == [("edit", "7", "new"), ("remove", "7"), ("reset",)]


def test_a_source_without_an_edit_refuses_one(session, fresh_registry):
    adapt.register("x", "X", why="w", list=lambda s: [])
    with pytest.raises(adapt.Unsupported):
        adapt.edit(session, "x", "1", "t")
    with pytest.raises(adapt.Unknown):
        adapt.remove(session, "nope", "1")


def test_a_failing_source_does_not_hide_the_rest(session, fresh_registry):
    def boom(s):
        raise RuntimeError("x")

    adapt.register("bad", "Bad", why="w", list=boom)
    out = adapt.overview(session)
    assert next(s for s in out["sources"] if s["id"] == "bad")["items"] == []
    assert any(s["id"] == "memory" for s in out["sources"])


def test_built_in_sources_are_registered():
    from tessellate.ai import adapt_sources  # noqa: F401, PLC0415  # registers the built-in sources

    assert {"filing", "dismissals", "boosts", "memory", "style"} <= set(adapt.SOURCES)


def test_the_switch_defaults_on_and_turns_off(app_state):
    assert adapt.on() is True
    adapt.set_on(False)
    assert adapt.on() is False and adapt.ignoring() is True


def test_off_stops_learning_and_ignores_what_was_learned(session, fresh_registry):
    learning.record(session, kind="refile", subject={"entry_id": None}, from_value="a", to_value="b")
    session.commit()
    assert learning.corrections(session)
    adapt.set_on(False)
    assert learning.corrections(session) == []
    assert learning.boosts(session, "filing") == {}
    learning.record(session, kind="refile", subject={"entry_id": None}, from_value="c", to_value="d")
    session.commit()
    adapt.set_on(True)
    assert [c.from_value for c in learning.corrections(session)] == ["a"]


def test_off_ignores_the_memory_stream(session, fresh_registry):
    session.add(UserPreference(content="Always answer in British English", active=True, proposed=False, tier="core"))
    session.commit()
    assert "British" in memory.persona_with_memory(session, "P.")
    adapt.set_on(False)
    assert "British" not in memory.persona_with_memory(session, "P.")


def test_filing_items_say_why_and_edit_changes_the_destination(session, fresh_registry):
    learning.record(session, kind="refile", subject={"entry_id": None}, from_value="Ideas", to_value="Projects")
    session.commit()
    items = next(s for s in adapt.overview(session)["sources"] if s["id"] == "filing")["items"]
    assert items and "Ideas" in items[0]["text"] and "Projects" in items[0]["text"] and items[0]["why"]
    adapt.remove(session, "filing", items[0]["id"])
    session.commit()
    assert next(s for s in adapt.overview(session)["sources"] if s["id"] == "filing")["items"] == []


def test_dismissals_remove_puts_the_suggestion_back(session, fresh_registry):
    learning.record(session, kind="dismiss_link", subject={"a": 1, "b": 2})
    session.commit()
    items = next(s for s in adapt.overview(session)["sources"] if s["id"] == "dismissals")["items"]
    assert len(items) == 1
    adapt.remove(session, "dismissals", items[0]["id"])
    assert learning.live_dismissals(session) == []


def test_memory_edit_and_remove_and_style_split(session, fresh_registry):
    session.add_all([
        UserPreference(content="My dentist is Dr Lee", active=True, proposed=False, tier="recall"),
        UserPreference(content="Give detailed answers.", active=True, proposed=False, tier="core"),
    ])
    session.commit()
    src = {s["id"]: s for s in adapt.overview(session)["sources"]}
    assert [i["text"] for i in src["memory"]["items"]] == ["My dentist is Dr Lee"]
    assert [i["text"] for i in src["style"]["items"]] == ["Give detailed answers."]
    adapt.edit(session, "memory", src["memory"]["items"][0]["id"], "My dentist is Dr Park")
    adapt.remove(session, "style", src["style"]["items"][0]["id"])
    session.commit()
    texts = [r.content for r in session.query(UserPreference)]
    assert texts == ["My dentist is Dr Park"]


def test_private_notes_never_appear(session, unlocked_vault):
    private = Entry(content="secret", is_private=True)
    session.add(private)
    session.flush()
    learning.record(session, kind="refile", subject={"entry_id": private.id}, from_value="A", to_value="B")
    session.commit()
    assert next(s for s in adapt.overview(session)["sources"] if s["id"] == "filing")["items"] == []


def test_the_route_lists_edits_removes_resets_and_switches(client):
    body = client.get("/adapt").json()
    assert body["on"] is True and {s["id"] for s in body["sources"]} >= {"memory", "filing"}
    r = client.post("/memory", json={"content": "I like tea"})
    pid = r.json()["id"]
    edited = client.patch(f"/adapt/memory/{pid}", json={"text": "I like coffee"})
    assert edited.status_code == 200
    reset = client.post("/adapt/memory/reset")
    assert reset.json()["changed"] >= 1
    missing = client.delete("/adapt/nope/1")
    assert missing.status_code == 404
    switched = client.put("/adapt/switch", json={"on": False})
    assert switched.json()["on"] is False
    overview = client.get("/adapt")
    assert overview.json()["on"] is False


def test_remove_and_reset_can_be_undone(session, fresh_registry):
    session.add(UserPreference(content="My dentist is Dr Lee", active=True, proposed=False, tier="recall"))
    session.commit()
    pid = str(session.query(UserPreference).one().id)
    token = adapt.remove(session, "memory", pid)
    session.commit()
    assert session.query(UserPreference).count() == 0
    adapt.undo(session, token)
    session.commit()
    assert session.query(UserPreference).one().content == "My dentist is Dr Lee"
    changed, token = adapt.reset(session, "memory")
    session.commit()
    assert changed == 1 and session.query(UserPreference).count() == 0
    adapt.undo(session, token)
    session.commit()
    assert session.query(UserPreference).count() == 1
    with pytest.raises(adapt.Unknown):
        adapt.undo(session, token)


def test_an_edit_can_be_undone(session, fresh_registry):
    session.add(UserPreference(content="old words", active=True, proposed=False, tier="recall"))
    session.commit()
    pid = str(session.query(UserPreference).one().id)
    token = adapt.edit(session, "memory", pid, "new words")
    session.commit()
    adapt.undo(session, token)
    session.commit()
    assert session.query(UserPreference).one().content == "old words"


def test_the_undo_route_refuses_an_unknown_token(client):
    gone = client.post("/adapt/undo/nothing")
    assert gone.status_code == 404
