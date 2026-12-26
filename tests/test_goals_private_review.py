"""Three gaps an independent review found in private goals (L-general-8440).

A goal can be private in its own right (its private space was deleted, "keep private"): its step's reminder
holds the step's words, so it is as private as the step is. A session with no request behind it (an MCP
client) sees no locked private goal. A new goal or step never says whether a hidden one has the id it asked for.
"""

# ruff: noqa: F811  (the signed_in fixture is imported)
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from sqlalchemy import select

from tessellate import mcp_server
from tessellate.core import deps, events, vault
from tessellate.core.database import Goal, Reminder
from tessellate.entry import private_once, sync_reminders
from tessellate.search import index
from tests.test_goals_sealed_8440 import (  # noqa: F401  (signed_in is a fixture)
    PASSWORD, STEP, TITLE, WORDS, _clean, _files_bytes, _goal, _in, _lock, _ok, _space, signed_in,
)

DUE = {"due_at": "2027-03-01T09:00:00Z"}


def _remind(client, goal: dict, space: str = "all") -> int:
    return _ok(client.post(f"/goals/{goal['id']}/items/{goal['items'][0]['id']}/remind", json=DUE, headers=_in(space)))["id"]


def _shut(client) -> None:
    _lock(client)
    vault.close()


def _own_private(client, **more) -> dict:
    return _ok(client.post("/goals", json={"title": TITLE, "items": [{"text": STEP}], "is_private": True, "space": "", **more}, headers=_in("all")))


def _no_words_when_locked(client) -> None:
    for path in ("/reminders", "/reminders/export.ics", "/search?q=Zanzibar", "/search?q=ledger", "/timeline", "/audit", "/activity/history"):
        answer = client.get(path, headers=_in("all"))
        assert answer.status_code == 200, f"{path}: {answer.status_code}"
        said = str(answer.json()["hits"]) if path.startswith("/search") else answer.text
        _clean(said, f"{path}: {said[:600]}")
    blob = _files_bytes()
    for word in WORDS:
        assert word.encode() not in blob, f"{word} is in the database file"


def _index_text() -> str:
    path = next(deps.get_config().data_dir.glob("*.db"))
    con = sqlite3.connect(path)
    try:
        return str(con.execute("SELECT title, body FROM search_rows").fetchall())
    finally:
        con.close()


def test_a_step_reminder_of_a_deleted_private_space_leaves_the_index(signed_in):
    space = _space(signed_in)
    goal = _goal(signed_in, space)
    _remind(signed_in, goal, space)
    _ok(signed_in.delete(f"/spaces/{space}?move_to=default"))
    _clean(_index_text(), "the search index")
    _shut(signed_in)
    _no_words_when_locked(signed_in)


def test_a_new_reminder_on_a_private_goals_step_is_sealed(signed_in):
    goal = _own_private(signed_in)
    _remind(signed_in, goal)
    _clean(_index_text(), "the search index")
    assert STEP in signed_in.get("/reminders", headers=_in("all")).text, "open, the person still reads it"
    _shut(signed_in)
    _no_words_when_locked(signed_in)


def test_a_step_reminder_made_before_is_sealed_at_the_next_unlock(signed_in):
    """A notebook from before the seal: the row is in plain words on a goal that is private."""
    goal = _ok(signed_in.post("/goals", json={"title": TITLE, "items": [{"text": STEP}]}, headers=_in("all")))
    _remind(signed_in, goal)
    session = deps.get_db().session()
    try:
        session.connection().exec_driver_sql("UPDATE goals SET is_private = 1 WHERE id = ?", (goal["id"],))
        session.connection().exec_driver_sql("DELETE FROM audit_log WHERE entity_type = 'step_reminders_sealed'")
        #: Such a goal is in no index; only its reminder was.
        index.forget(session, Goal, [goal["id"]])
        session.commit()
        with vault.acting_for(signed_in.headers["X-Auth-Token"]):
            private_once.run(session)
    finally:
        session.close()
    _clean(_index_text(), "the search index")
    session = deps.get_db().session()
    try:
        stored = session.connection().exec_driver_sql("SELECT text FROM reminders").scalar()
    finally:
        session.close()
    _clean(stored, "the reminder's row")


def test_no_lister_link_or_sync_names_a_private_goals_step(signed_in):
    """Vault open: what is said to a model, a followed calendar or another computer, as for a private note's reminder."""
    goal = _own_private(signed_in)
    rid = _remind(signed_in, goal)
    session = deps.get_db().session()
    try:
        from tessellate.ai import query_kinds
        from tessellate.ai.reminder_private import PRIVATE_REMINDER, reminder_texts
        from tessellate.api.routes_reminders import _keeps_to_itself

        rows = list(session.scalars(select(Reminder)))
        assert reminder_texts(session, rows) == {rid: PRIVATE_REMINDER}
        assert query_kinds._reminders(query_kinds.Book(session, datetime(2026, 12, 26, 12))) == []
        assert _keeps_to_itself(session, rows[0])
        assert sync_reminders.Reminders().owners(session, None)[rid] is None
    finally:
        session.close()
    assert _ok(signed_in.get(f"/reminders/{rid}", headers=_in("all")))["private"] is True


def test_making_the_goal_ordinary_gives_its_step_reminder_back(signed_in):
    goal = _own_private(signed_in)
    _remind(signed_in, goal)
    _ok(signed_in.patch(f"/goals/{goal['id']}", json={"private": False}, headers=_in("all")))
    assert STEP in _index_text()
    _shut(signed_in)
    assert STEP in signed_in.get("/reminders", headers=_in("all")).text


# --- a session with no request behind it ------------------------------------------


def _mcp(name: str = "list_goals") -> str:
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}
    with events.acting_as(events.ACTOR_USER):
        answer = mcp_server.handle_as({"name": "probe", "writes": False, "scope": None}, message)
    return json.dumps(answer)


def _three_goals(client) -> None:
    space = _space(client)
    _goal(client, space)
    _own_private(client, title="Own " + TITLE)
    _ok(client.post("/goals", json={"title": "Marmalade shelf tidy"}, headers=_in("default")))


def _sees_only_the_ordinary_one(said: str) -> None:
    assert "Marmalade" in said
    _clean(said, "MCP list_goals")
    for tell in ("private goal", "private step", "2027-03-04"):
        assert tell not in said.lower(), f"{tell} tells of a hidden goal"
    listed = json.loads(json.loads(said)["result"]["content"][0]["text"])
    assert listed["counts"] == {"goal": 1, "list": 0}


def test_mcp_sees_no_private_goal_with_the_vault_shut(signed_in):
    _three_goals(signed_in)
    _shut(signed_in)
    _sees_only_the_ordinary_one(_mcp())


def test_mcp_sees_no_private_goal_with_the_vault_open(signed_in):
    """As a private note reads as missing to an outside agent whatever is unlocked (L-general-458)."""
    _three_goals(signed_in)
    assert vault.is_open()
    _sees_only_the_ordinary_one(_mcp())


def test_background_work_sees_no_private_goal_with_the_vault_shut(signed_in):
    from tessellate.core.database import GoalItem

    _three_goals(signed_in)
    _shut(signed_in)
    session = deps.get_db().session()
    try:
        assert [g.title for g in session.scalars(select(Goal))] == ["Marmalade shelf tidy"]
        assert list(session.scalars(select(GoalItem))) == []
    finally:
        session.close()


def test_sync_still_knows_the_goals_it_keeps_home(signed_in):
    """Sync must see the sealed rows, or the other computer is told nothing of one shut away."""
    from tessellate.entry import sync_goals, sync_rows

    _three_goals(signed_in)
    _shut(signed_in)
    session = deps.get_db().session()
    try:
        assert sync_rows.staying(session, sync_goals.Goals()) == 2
    finally:
        session.close()


# --- ids ---------------------------------------------------------------------------


def test_an_id_a_hidden_goal_holds_is_answered_like_a_free_one(signed_in):
    space = _space(signed_in)
    hidden = _goal(signed_in, space)
    step = hidden["items"][0]["id"]
    open_goal = _ok(signed_in.post("/goals", json={"title": "Marmalade"}, headers=_in("default")))
    _shut(signed_in)
    made = signed_in.post("/goals", json={"title": "probe", "id": hidden["id"]}, headers=_in("default"))
    assert made.status_code == 201, made.text
    assert made.json()["id"] != hidden["id"]
    with_step = signed_in.post("/goals", json={"title": "probe two", "items": [{"text": "x", "id": step}]}, headers=_in("default"))
    assert with_step.status_code == 201 and with_step.json()["items"][0]["id"] != step, with_step.text
    added = signed_in.post(f"/goals/{open_goal['id']}/items", json={"text": "x", "id": step}, headers=_in("default"))
    assert added.status_code == 201 and added.json()["items"][0]["id"] != step, added.text


def test_a_step_reminder_goes_where_its_goal_goes_and_never_alone(signed_in):
    """Moved by itself out of the private space, it left the step's words in an ordinary one."""
    space = _space(signed_in)
    goal = _goal(signed_in, space)
    rid = _remind(signed_in, goal, space)
    moved = _ok(signed_in.post("/spaces/default/move", json={"kind": "reminder", "ids": [rid]}, headers=_in(space)))
    assert (moved["moved"], moved["held"]) == (0, 1)
    _shut(signed_in)
    _no_words_when_locked(signed_in)


def test_a_step_reminder_of_a_goal_in_no_space_can_still_be_moved(signed_in):
    goal = _ok(signed_in.post("/goals", json={"title": "Plain aim", "items": [{"text": "Plain step"}], "space": ""}, headers=_in("all")))
    rid = _remind(signed_in, goal)
    space = _ok(signed_in.post("/spaces", json={"name": "Allotment"}))["id"]
    assert _ok(signed_in.post(f"/spaces/{space}/move", json={"kind": "reminder", "ids": [rid]}, headers=_in("all")))["moved"] == 1
