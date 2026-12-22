"""Tasks, goals and kept numbers: L-general-2907, 2908, 3253, 2950, 2951, 3133, 3252."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _function(source: str, head: str) -> str:
    """One function of a lazy module (read unwrapped), from its head to its closing brace."""
    return re.search(rf"^{re.escape(head)}.*?^\}}$", source, re.M | re.S)[0]


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout


# 2907. A repeat said with a day and no time is kept, not dropped with its words.
@needs_node
@pytest.mark.parametrize("recurring", ["weekly", "FREQ=WEEKLY;INTERVAL=2"])
def test_the_tasks_add_line_keeps_a_repeat_said_without_a_time(recurring):
    read = _function(frontend_text("tasks-view.js"), "async function readTask(field)")
    slots = {"title": "Water the fern", "date": None, "time": None, "recurring": recurring, "first": "2099-01-09", "ask": ""}
    out = _node(
        f"const MARK = /(?:^|\\s)!(high|low)\\b/i; const quickAddSlots = async () => ({json.dumps(slots)});\n{read}\n"
        "readTask({ value: 'Water the fern every friday', form: { querySelector: () => null } })"
        ".then((r) => console.log(JSON.stringify([r.text, r.recurring, r.due && r.due.getDate(), r.due && r.due.getHours()])));"
    )
    assert json.loads(out) == ["Water the fern", recurring, 9, 9]


# 2908. Undo on a notice takes the pressed button with it: the row it brought back takes the focus.
@needs_node
@pytest.mark.parametrize(("path", "part"), [("/tick", ".task-check input"), ("/delete", ".task-title")])
def test_undo_on_a_task_notice_focuses_the_row_it_brought_back(path, part):
    send = _function(frontend_text("tasks-view.js"), "async function send(")
    refocus = _function(frontend_text("list-kit.js"), "function listRefocus(")
    out = _node(
        "const body = {}; const asked = []; let after; const focused = [];\n"
        "const document = { body, activeElement: body };\n"
        "const $ = () => ({ querySelector: (s) => ({ focus: () => focused.push(s) }) });\n"
        "const apiJson = async () => ({ before: 'a', content: 'b', reminders: [] }); const loadTasks = async () => {};\n"
        "const pushEntriesPutUndo = async (label, notes, settle) => { after = settle; return {}; };\n"
        f"{refocus}\n{send}\n"
        f"send({{ entry_id: 4 }}, '{path}', {{ line: 2 }}, 'x').then(() => after('after')).then(() => asked.push(focused.length))"
        ".then(() => after('before')).then(() => console.log(JSON.stringify([asked, focused])));"
    )
    assert json.loads(out) == [[0], [f'[data-project="4"] [data-line="2"] {part}']]


# 3253. A deleted goal's Undo puts it back in its place, as it was, with its note links.
def _linked_goal(client, session):
    from tessellate.repo import goal_notes

    note = client.post("/entries", json={"content": "Shoe sizes", "category": "Ideas"}).json()["id"]
    old = client.post("/goals", json={"title": "Run", "items": [{"text": "shoes"}, {"text": "route"}]}).json()
    client.post("/goals", json={"title": "Read"})
    step = old["items"][0]["id"]
    client.patch(f"/goals/{old['id']}/items/{step}", json={"done": True})
    goal_notes.link(session, old["id"], note)
    goal_notes.link(session, old["id"], note, step)
    session.commit()
    client.patch(f"/goals/{old['id']}", json={"done": True})
    return old["id"]


def _whole(client, goal_id):
    goals = client.get("/goals?state=all").json()["goals"]
    goal = next(g for g in goals if g["id"] == goal_id)
    return [g["title"] for g in goals], goal


def test_undoing_a_deleted_goal_puts_it_back_as_it_was(client, session):
    goal_id = _linked_goal(client, session)
    before = _whole(client, goal_id)
    gone = client.delete(f"/goals/{goal_id}").json()
    back = client.post("/goals", json=gone)
    assert back.status_code == 201, back.text
    assert _whole(client, goal_id) == before


def test_the_chats_undo_of_a_deleted_goal_does_the_same(client, session):
    from tessellate.ai import tools

    goal_id = _linked_goal(client, session)
    before = _whole(client, goal_id)
    undo = tools.execute_tool(session, "edit_goals", {"action": "delete", "goal": "Run"})["undo"]
    tools.execute_tool(session, undo["tool"], undo["arguments"])
    assert _whole(client, goal_id) == before
