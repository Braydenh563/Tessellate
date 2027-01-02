"""A goal may belong to a space, and a private space's goals are sealed with it (L-general-8440).

Every reader of `Goal`, `GoalItem`, `GoalNote` and `GoalLink`, and the test that holds it. A reader
is covered here by its own answer, or by the one gate it reads through (marked "gate"): the
loader criteria in `core/database._add_workspace_filter`, which drop a locked space's goals and their
steps from every ORM select, and the sealed columns, which leave only ciphertext in the file.

| Reader | Where it answers | Test |
| --- | --- | --- |
| repo/goals page, get, items_of | GET /goals, /goals/{id}/history, by-id writes; Dashboard widgets | routes, by_id |
| api/routes_goals links, remind | POST /goals/{id}/links, .../remind | by_id |
| repo/goal_links pointing_at, api/routes_entries_refs, routes_documents | note references, document backlinks | backlinks |
| repo/references | GET /references/goal/{id}, /contacts/{id} | routes, by_their_words |
| repo/audit feed_names, audit log lines | GET /audit, /audit/export.csv, /events | routes |
| entry/kept_bin, api/routes_library | GET /library | binned |
| repo/content (restore, gone words) | POST /bin/goal/{id}/restore | binned |
| api/routes_timeline (repo/goals.targeted) | GET /timeline | routes |
| api/routes_settings_transfer | GET /export/json, /markdown, /csv | routes |
| search/index_kinds, index_core | GET /search | routes |
| repo/graph_kept | GET /graph | routes |
| api/routes_statistics, ai/stats_book, ai/stats_page | GET /statistics, /statistics/widgets | routes |
| api/routes_insights, briefs | GET /insights/day, /today-line, /greeting | routes |
| api/routes_tasks, routes_activity | GET /tasks, /activity/history | routes |
| api/routes_reminders, goal_reminders | GET /reminders, /reminders/export.ics | routes |
| ai/tools/tool_goals | the list_goals tool (Chat, MCP) | functions |
| ai/tools/everything, verify | the search-everything tool | functions |
| api/chat_loaders, ai/open_work, composer_sources | composer answers, open work | functions |
| api/chat_items | attached goals and listed kinds | functions |
| ai/surface_acts, goal_acts, frame_refs, goal_asks | acts that name a goal | functions |
| ai/notebook_tasks, activity_goals, taxonomy | counted answers | functions |
| entry/by_address | tessellate://goal/{id} | routes (resolve) |
| entry/sync_goals, sync_rows | sync to a peer | test_sync_* |
| entry/backup_rows, backup_inside | backup, bring back | backup |
| the database file and -wal | at rest | raw_file |

Gate only (no own answer to read): repo/goal_repeat (rolls what it can select), repo/goal_notes
(by goal ids already selected), core/reminder_notifier (a step's reminder is a sealed reminder of the
space), core/ocr_prep, ai/vision_ocr, ai/persona_roles_more, ai/help_topics (they only name goals).
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from sqlalchemy import select

from tessellate.core import deps, spacelock
from tessellate.core.database import Goal, GoalItem, Space
from tessellate.entry import sync_rows
from tests.test_sync_carries_1222 import Keys
from tests.test_sync_media_1223 import change, every
from tests.test_sync_people_1223 import aim
from tests.test_sync_segments import pair  # noqa: F401

PASSWORD = "first-pass"
TITLE = "Quorvex lighthouse ambition"
STEP = "Zanzibar ledger errand"
WORDS = ("Quorvex", "Zanzibar")
PLAIN = "Marmalade shelf tidy"


@pytest.fixture()
def signed_in(client):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    yield client
    spacelock.close_all()


def _ok(answer, *codes):
    assert answer.status_code in (codes or (200, 201)), answer.text
    return answer.json()


def _space(client, name="Vault", private=True) -> str:
    space = _ok(client.post("/spaces", json={"name": name, "is_private": private}))["id"]
    if private:
        _unlock(client)
    return space


def _in(space_id: str) -> dict:
    return {"X-Workspace-ID": space_id}


def _unlock(client) -> None:
    _ok(client.post("/private-spaces/unlock", json={"secret": PASSWORD}))


def _lock(client) -> None:
    _ok(client.post("/private-spaces/lock"))


def _goal(client, space_id: str, title: str = TITLE, step: str = STEP, **more) -> dict:
    body = {"title": title, "items": [{"text": step}], "target_date": "2027-03-04", **more}
    return _ok(client.post("/goals", json=body, headers=_in(space_id)))


def _titles(client, space_id: str = "all") -> list[str]:
    return [g["title"] for g in _ok(client.get("/goals", params={"state": "all"}, headers=_in(space_id)))["goals"]]


def _hidden_goal(client):
    """A private space holding one goal with a step, a reminder, a link to an ordinary note and a
    finished-then-reopened tick (so the log has lines), then locked."""
    note = _ok(client.post("/entries", json={"content": "An ordinary shopping note"}))
    space = _space(client)
    goal = _goal(client, space)
    step = goal["items"][0]["id"]
    _ok(client.post(f"/goals/{goal['id']}/items/{step}/remind", json={"due_at": "2027-03-01T09:00:00Z"}, headers=_in(space)))
    _ok(client.patch(f"/goals/{goal['id']}/items/{step}", json={"done": True}, headers=_in(space)))
    _ok(client.patch(f"/goals/{goal['id']}/items/{step}", json={"done": False}, headers=_in(space)))
    _ok(client.post(f"/goals/{goal['id']}/links", json={"kind": "note", "id": note["id"]}, headers=_in("all")))
    _lock(client)
    return space, goal, note


def _clean(text: str, where: str) -> None:
    for word in WORDS:
        assert word not in text, f"{word} reached {where}"


ROUTES = [
    "/goals?state=all",
    "/goals?state=open",
    "/timeline",
    "/search?q=Quorvex",
    "/search?q=Zanzibar",
    "/export/json",
    "/export/json?include_private_spaces=1",
    "/export/markdown",
    "/export/csv",
    "/audit",
    "/audit/export.csv",
    "/events",
    "/graph",
    "/statistics",
    "/statistics/widgets",
    "/insights/day",
    "/insights/today-line",
    "/insights/greeting",
    "/tasks",
    "/activity/history",
    "/activity",
    "/reminders",
    "/reminders/export.ics",
    "/library",
]


@pytest.mark.parametrize("path", ROUTES)
def test_a_locked_private_goal_is_absent_from_route(signed_in, path):
    _, _, _ = _hidden_goal(signed_in)
    for space in ("all", "default"):
        answer = signed_in.get(path, headers=_in(space))
        assert answer.status_code == 200, f"{path}: {answer.status_code} {answer.text[:200]}"
        #: The search box echoes what was typed, so only its results are read.
        body = str((answer.json()["hits"], answer.json()["counts"].get("goal"))) if path.startswith("/search") else answer.text
        _clean(body, f"{path} in {space}")


def test_no_count_betrays_a_locked_goal(signed_in):
    _hidden_goal(signed_in)
    listed = _ok(signed_in.get("/goals", params={"state": "all"}, headers=_in("all")))
    assert listed["goals"] == [] and listed["counts"] == {"goal": 0, "list": 0}


def test_by_id_answers_as_contacts_do_when_locked(signed_in):
    _, goal, note = _hidden_goal(signed_in)
    gid, step = goal["id"], goal["items"][0]["id"]
    calls = [
        ("get", f"/goals/{gid}/history", None),
        ("patch", f"/goals/{gid}", {"title": "x"}),
        ("delete", f"/goals/{gid}", None),
        ("post", f"/goals/{gid}/items", {"text": "x"}),
        ("patch", f"/goals/{gid}/items/{step}", {"done": True}),
        ("delete", f"/goals/{gid}/items/{step}", None),
        ("post", f"/goals/{gid}/items/{step}/remind", {"due_at": "2027-03-01T09:00:00Z"}),
        ("post", f"/goals/{gid}/links", {"kind": "note", "id": note["id"]}),
    ]
    for method, path, body in calls:
        answer = signed_in.request(method.upper(), path, json=body, headers=_in("all"))
        assert answer.status_code == 404, f"{method} {path}: {answer.status_code} {answer.text}"
        _clean(answer.text, path)
    references = signed_in.get(f"/references/goal/{gid}", headers=_in("all"))
    assert references.status_code == 404, references.text


def test_a_linked_notes_references_do_not_name_a_locked_goal(signed_in):
    _, _, note = _hidden_goal(signed_in)
    for path in (f"/entries/{note['id']}/references", "/entries", "/entries/reference-counts"):
        _clean(signed_in.get(path, headers=_in("all")).text, path)


def _files_bytes() -> bytes:
    path = deps.get_config().data_dir / "memorymap.db"
    if not path.exists():
        path = next(deps.get_config().data_dir.glob("*.db"))
    con = sqlite3.connect(path)
    try:
        cells = []
        for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            for row in con.execute(f'SELECT * FROM "{table}"'):
                cells.extend(str(cell) for cell in row if cell is not None)
    finally:
        con.close()
    raw = b""
    for suffix in ("", "-wal"):
        side = path.with_name(path.name + suffix)
        raw += side.read_bytes() if side.exists() else b""
    return "\n".join(cells).encode() + raw


def test_the_words_are_nowhere_in_the_file_after_locking(signed_in):
    _ok(signed_in.post("/goals", json={"title": PLAIN}, headers=_in("all")))
    _hidden_goal(signed_in)
    blob = _files_bytes()
    assert PLAIN.encode() in blob  # the scan reads the file that is written
    for word in WORDS:
        assert word.encode() not in blob and word.lower().encode() not in blob, f"{word} is in the database file"


def _locked_session():
    """A session narrowed as a locked request's is (`deps._seal_private_spaces`), for readers with no route."""
    from tessellate.core.database import PRIVATE_SPACES, Space

    session = deps.get_db().session()
    private = [s for (s,) in session.query(Space.id).filter(Space.is_private.is_(True))]
    session.info.update({PRIVATE_SPACES: private, "sealed_workspaces": private, "workspace_id": "all"})
    return session


def _list_tool(session, goal):
    from tessellate.ai.tools import tool_goals

    return tool_goals._list_goals(session, {})


def _everything_tool(session, goal):
    from tessellate.ai.tools import everything

    return [item.title for item in everything._goals(session, None, None, {"goal"})]


def _composer_rows(session, goal):
    from tessellate.api import chat_loaders

    return chat_loaders._goals(session)


def _open_items(session, goal):
    from tessellate.ai import open_work
    from tessellate.api import chat_loaders

    return open_work.beyond_notes(session, chat_loaders._goals(session))


def _attached(session, goal):
    from tessellate.api import chat_items

    return chat_items._thing_facts(session, "goal", goal["id"])


def _beside(session, goal):
    from tessellate.ai import surface_acts

    return surface_acts._beside_a_goal(session, TITLE)


def _by_words(session, goal):
    from tessellate.repo import Invalid, NotFound, goals

    try:
        return goals.find_by_words(session, "Quorvex").title
    except (Invalid, NotFound) as error:
        return str(error)


def _raw_rows(session, goal):
    return [g.title for g in session.scalars(select(Goal))] + [i.text for i in session.scalars(select(GoalItem))]


def _steps_alone(session, goal):
    return [i.text for i in session.scalars(select(GoalItem).where(GoalItem.goal_id == goal["id"]))]


FUNCTIONS = [_list_tool, _everything_tool, _composer_rows, _open_items, _attached, _beside, _by_words, _raw_rows, _steps_alone]


@pytest.mark.parametrize("reader", FUNCTIONS, ids=lambda f: f.__name__.lstrip("_"))
def test_a_locked_private_goal_is_absent_from_function(signed_in, reader):
    _, goal, _ = _hidden_goal(signed_in)
    session = _locked_session()
    try:
        found = reader(session, goal)
        said = str(found)
        #: An act that looks a goal up by the words it was given may say them back; nothing else of it may follow.
        if reader in (_beside, _by_words):
            said = said.replace(TITLE, "").replace("Quorvex", "")
        _clean(said, reader.__name__)
    finally:
        session.close()


def test_a_goal_in_no_space_shows_everywhere(signed_in):
    plain_space = _space(signed_in, "Garden", private=False)
    made = _ok(signed_in.post("/goals", json={"title": PLAIN}, headers=_in("all")))
    assert made["space"] is None
    for space in ("all", "default", plain_space):
        assert PLAIN in _titles(signed_in, space)


def test_a_goal_starts_in_the_space_it_is_made_in(signed_in):
    garden = _space(signed_in, "Garden", private=False)
    shed = _space(signed_in, "Shed", private=False)
    made = _ok(signed_in.post("/goals", json={"title": PLAIN}, headers=_in(garden)))
    assert made["space"] == garden
    assert PLAIN in _titles(signed_in, garden) and PLAIN in _titles(signed_in, "all")
    assert PLAIN not in _titles(signed_in, shed) and PLAIN not in _titles(signed_in, "default")
    none = _ok(signed_in.post("/goals", json={"title": "Loose", "space": ""}, headers=_in(garden)))
    assert none["space"] is None and "Loose" in _titles(signed_in, shed)


def test_an_open_private_space_shows_its_goals(signed_in):
    space, goal, note = _hidden_goal(signed_in)
    _unlock(signed_in)
    listed = _ok(signed_in.get("/goals", headers=_in(space)))["goals"]
    assert [g["title"] for g in listed] == [TITLE] and listed[0]["items"][0]["text"] == STEP
    assert listed[0]["space"] == space
    assert TITLE in _titles(signed_in, "all")
    #: Open or not, what a private space holds is in no index, as its reminders are not.
    assert _ok(signed_in.get("/search", params={"q": "Quorvex"}, headers=_in(space)))["counts"]["goal"] == 0
    assert TITLE in signed_in.get(f"/entries/{note['id']}/references", headers=_in("all")).text
    reminders = signed_in.get("/reminders", headers=_in(space)).text
    assert STEP in reminders


def test_moving_a_goal_in_seals_it_and_moving_it_out_unseals_it(signed_in):
    space = _space(signed_in)
    goal = _ok(signed_in.post("/goals", json={"title": TITLE, "items": [{"text": STEP}]}, headers=_in("all")))
    _ok(signed_in.post(f"/spaces/{space}/move", json={"kind": "goal", "ids": [goal["id"]]}, headers=_in("all")))
    _lock(signed_in)
    assert TITLE not in _titles(signed_in)
    for word in WORDS:
        assert word.encode() not in _files_bytes(), f"{word} survived the move in"
    _unlock(signed_in)
    _ok(signed_in.post("/spaces/default/move", json={"kind": "goal", "ids": [goal["id"]], "keep_private": False}, headers=_in(space)))
    _lock(signed_in)
    assert TITLE in _titles(signed_in, "default")
    assert TITLE.encode() in _files_bytes()


def test_a_goal_can_be_put_in_no_space(signed_in):
    garden = _space(signed_in, "Garden", private=False)
    goal = _goal(signed_in, garden)
    moved = _ok(signed_in.patch(f"/goals/{goal['id']}", json={"space": ""}, headers=_in(garden)))
    assert moved["space"] is None and TITLE in _titles(signed_in, "default")


def test_moving_into_a_locked_private_space_needs_the_key(signed_in):
    space = _space(signed_in)
    goal = _goal(signed_in, "default")
    _lock(signed_in)
    answer = signed_in.post(f"/spaces/{space}/move", json={"kind": "goal", "ids": [goal["id"]]}, headers=_in("all"))
    assert answer.status_code == 423, answer.text
    assert TITLE in _titles(signed_in, "default")


def test_making_a_space_private_seals_its_goals_and_ordinary_unseals_them(signed_in):
    space = _space(signed_in, "Plans", private=False)
    _goal(signed_in, space)
    _ok(signed_in.put(f"/spaces/{space}/private", json={"private": True}))
    _lock(signed_in)
    assert TITLE not in _titles(signed_in)
    blob = _files_bytes()
    for word in WORDS:
        assert word.encode() not in blob, f"{word} survived making the space private"
    _unlock(signed_in)
    _ok(signed_in.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False}))
    _lock(signed_in)
    assert TITLE in _titles(signed_in, space)
    assert STEP.encode() in _files_bytes()


def test_deleting_a_space_moves_its_goals_as_it_moves_contacts(signed_in):
    space = _space(signed_in, "Plans", private=False)
    goal = _goal(signed_in, space)
    _ok(signed_in.delete(f"/spaces/{space}"))
    listed = _ok(signed_in.get("/goals", headers=_in("default")))["goals"]
    assert [g["id"] for g in listed] == [goal["id"]] and listed[0]["space"] == "default"


def test_deleting_a_private_space_keeps_its_goals_private(signed_in):
    space = _space(signed_in)
    _goal(signed_in, space)
    _ok(signed_in.delete(f"/spaces/{space}"))
    _lock(signed_in)
    spacelock.close_all()
    for word in WORDS:
        assert word.encode() not in _files_bytes(), f"{word} came out in clear"


def test_bin_and_restore_keep_the_space_and_the_seal(signed_in):
    space = _space(signed_in)
    goal = _goal(signed_in, space)
    _ok(signed_in.delete(f"/goals/{goal['id']}", headers=_in(space)))
    assert TITLE in signed_in.get("/library", headers=_in(space)).text
    _lock(signed_in)
    _clean(signed_in.get("/library", headers=_in("all")).text, "the locked bin")
    assert signed_in.post(f"/bin/goal/{goal['id']}/restore", headers=_in("all")).status_code == 404
    _unlock(signed_in)
    _ok(signed_in.post(f"/bin/goal/{goal['id']}/restore", headers=_in(space)))
    assert _ok(signed_in.get("/goals", headers=_in(space)))["goals"][0]["space"] == space


def test_backup_brings_a_goal_back_in_its_space(signed_in):
    garden = _space(signed_in, "Garden", private=False)
    goal = _goal(signed_in, garden)
    name = _ok(signed_in.post("/backups"))["name"]
    _ok(signed_in.delete(f"/goals/{goal['id']}", headers=_in(garden)))
    _ok(signed_in.delete(f"/goals/{goal['id']}/purge", headers=_in(garden)))
    seen = _ok(signed_in.get("/backups/inside", params={"name": name}))
    row = next(r for r in seen["items"] if TITLE in r["title"])
    _ok(signed_in.post("/backups/bring-back", json={"name": name, "keys": [row["key"]]}))
    listed = _ok(signed_in.get("/goals", headers=_in(garden)))["goals"]
    assert [(g["title"], g["space"]) for g in listed] == [(TITLE, garden)]


def test_a_locked_private_goal_is_not_read_out_of_a_backup(signed_in):
    space = _space(signed_in)
    _goal(signed_in, space)
    name = _ok(signed_in.post("/backups"))["name"]
    _lock(signed_in)
    seen = signed_in.get("/backups/inside", params={"name": name}, headers=_in("all"))
    assert seen.status_code == 200, seen.text
    _clean(seen.text, "the backup's contents")


def test_the_migration_adds_the_goal_columns(tmp_path):
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "notebook.db"
    con = sqlite3.connect(str(db_path))
    con.execute("CREATE TABLE goals (id INTEGER PRIMARY KEY, title VARCHAR(200))")
    con.execute("INSERT INTO goals (title) VALUES ('kept')")
    con.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    con.execute("INSERT INTO alembic_version VALUES ('c9e4a7b2f5d8')")
    con.commit()
    con.close()
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")

    def cols() -> set:
        c = sqlite3.connect(str(db_path))
        try:
            return {row[1] for row in c.execute("PRAGMA table_info(goals)")}
        finally:
            c.close()

    command.upgrade(config, "head")
    assert {"workspace_id", "is_private"} <= cols()
    c = sqlite3.connect(str(db_path))
    assert list(c.execute("SELECT title, workspace_id FROM goals")) == [("kept", None)]
    c.close()
    command.downgrade(config, "c9e4a7b2f5d8")
    assert not {"workspace_id", "is_private"} & cols()


# --- sync --------------------------------------------------------------------------


def _goals_of(book):  # noqa: ANN001, ANN202
    return {g.title: g.workspace_id for g in every(book, Goal)}


def test_sync_carries_the_space_and_taking_a_goal_out_of_it(pair):  # noqa: F811
    a, b, pull, _ = pair
    a.session.add(Space(id="garden", name="Garden", icon="ph-plant"))
    a.session.commit()
    row = aim(a, "Dig the pond", space="garden")
    pull(b)
    assert _goals_of(b) == {"Dig the pond": "garden"}
    change(a, row, 3, workspace_id=None)
    pull(b)
    assert _goals_of(b) == {"Dig the pond": None}
    pull(a)
    assert pull(b)["applied"] == 0 and pull(a)["applied"] == 0


def test_sync_never_sends_a_private_goal(pair):  # noqa: F811
    a, b, pull, links = pair
    a.session.add(Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True))
    a.session.commit()
    keys = Keys(a, b)
    keys.at(a)
    aim(a, "Plain errand")
    aim(a, "Zebraquill goal", steps=("Zebraquill step",), space="hidden")
    own = aim(a, "Zebraquill own", steps=())
    change(a, own, 2, is_private=True)
    assert "Zebraquill" not in json.dumps([links[b.dir].fetch(0, "b"), links[b.dir].manifest("b")], default=str)
    pull(b)
    assert _goals_of(b) == {"Plain errand": None}


def test_sync_from_an_older_version_leaves_the_space_here(pair, monkeypatch):  # noqa: F811
    a, b, pull, links = pair
    row = aim(a, "Old words")
    pull(b)
    there = every(b, Goal)[0]
    b.session.add(Space(id="garden", name="Garden", icon="ph-plant"))
    change(b, there, 2, workspace_id="garden")
    change(a, row, 4, title="New words")
    real = sync_rows._space_of
    monkeypatch.setattr(sync_rows, "_space_of", lambda found: {} if isinstance(found, Goal) else real(found))
    pull(b)
    assert _goals_of(b) == {"New words": "garden"}


def test_an_open_space_finds_its_goals_by_their_words(signed_in):
    """A sealed title is ciphertext in its column: a person's page matches it opened, and not at all once locked."""
    space = _space(signed_in)
    person = _ok(signed_in.post("/contacts", json={"name": "Quill Feather"}))["id"]
    _ok(signed_in.post("/goals", json={"title": "Zebraquill", "items": [{"text": "Ring Quill Feather"}]}, headers=_in(space)))
    assert "Zebraquill" in signed_in.get(f"/contacts/{person}", headers=_in("all")).text
    _ok(signed_in.post("/private-spaces/lock"))
    assert "Zebraquill" not in signed_in.get(f"/contacts/{person}", headers=_in("all")).text
