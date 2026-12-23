"""Tasks, goals and kept numbers: L-general-2907, 2908, 3253, 2950, 2951, 3133, 3252."""

from __future__ import annotations

from datetime import date, timedelta
import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock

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
    view = frontend_text("tasks-view.js")
    read = _function(view, "function dueOf(slots)") + "\n" + _function(view, "async function readTask(field)")
    slots = {"title": "Water the fern", "date": None, "time": None, "recurring": recurring, "first": "2099-01-09", "ask": ""}
    out = _node(
        f"const MARK = /(?:^|\\s)!(high|low)\\b/i; const presetDate = {{ time: () => '09:00' }}; const quickAddSlots = async () => ({json.dumps(slots)});\n{read}\n"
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
        "const renderRemindersWidget = () => {}; const body = {}; const asked = []; let after; const focused = [];\n"
        "const document = { body, activeElement: body };\n"
        "const $ = () => ({ querySelector: (s) => ({ focus: () => focused.push(s) }) });\n"
        "const apiJson = async () => ({ before: 'a', content: 'b', reminders: [] }); const loadTasks = async () => {}; const refreshEntries = async () => {};\n"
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


# --- L-general-2950: figures under a line that names them ------------------


def _kept(content: str) -> list[tuple]:
    from tessellate.ai import kept_numbers

    return [(" ".join(f.tokens), f.values[0], f.back, f.words)
            for f in kept_numbers.readings_in(content, date(2026, 8, 1))]


@pytest.mark.parametrize("content", [
    "Weight\nMon 82.4\nTue 82.1",
    "## Weight:\n\n- Mon: 82.4\n- Tue - 82.1 kg",
])
def test_dated_figures_under_a_name_are_read_as_that_name(content):
    got = _kept(content)
    assert [g[:3] for g in got] == [("weight", 82.4, 5), ("weight", 82.1, 4)]
    # The words stay the line as written: a click finds them in the note.
    assert all(words in content and "Weight" not in words for *_, words in got)


@pytest.mark.parametrize("content", [
    "Weight\n82.4",                       # no day: a number on its own line
    "Shopping\nMon 3 from the shop",      # words after the figure
    "Weight\nAsked about it today.\nMon 82.4",  # the list under the name ended
    "Weight\n- [ ] weigh in\nMon 82.4",
    "I did not sleep well again\nMon 3",  # a sentence names nothing
    "What now?\nMon 3",
    "Monday\nTue 3",                      # a day is not a name
    "```\nWeight\n```\nMon 82.4",
])
def test_a_figure_the_line_above_does_not_name_is_left(content):
    assert _kept(content) == []


@pytest.mark.parametrize("content, back", [("Weight 12 July - 82.4", 20), ("Weight Yesterday - 82.4", 1)])
def test_a_dash_between_the_day_and_the_figure_keeps_the_day(content, back):
    assert [g[2] for g in _kept(content)] == [back]


# --- L-general-2951, L-general-3133: a jump or an editor stays on screen ----


@needs_node
def test_the_scroll_waits_until_the_row_stops_moving():
    wait = _function(frontend_text("capture-ask-more.js"), "function whenRowStill(")
    assert _node(wait + """
    const tops = [10, 40, 40, 90, 90, 90, 90, 90, 90, 90];
    let frame = 0;
    const noteRowFor = () => ({ offsetTop: tops[Math.min(frame, tops.length - 1)] });
    const requestAnimationFrame = (fn) => setTimeout(() => { frame++; fn(); }, 0);
    whenRowStill(1, (card) => console.log(card.offsetTop, frame >= 8));
    """).strip() == "90 true"


@needs_node
def test_a_fold_above_the_window_leaves_the_row_being_read_where_it_was():
    hold = _function(frontend_text("row-window.js"), "function rowWindowHold(")
    assert _node(hold + """
    let top = 74, scrolled = 0;
    const li = { getBoundingClientRect: () => ({ top, bottom: top + 500 }) };
    const root = { scrollBy: (x, y) => { scrolled += y; } };
    const held = rowWindowHold(root, new Set([li]), { top: 60, bottom: 800 });
    top = -2113;  // the run above shrank
    held();
    console.log(scrolled);
    """).strip() == "-2187"


# --- L-general-3252: Done on a system notification ticks the task -----------


def _note_with_reminder(client, private=False):
    note = client.post("/entries", json={"content": "Errands\n- [ ] call Sam about the roof", "is_private": private}).json()
    due = (SUITE_NOW + timedelta(days=1)).isoformat()
    reminder = client.post("/reminders", json={"text": "call Sam about the roof", "due_at": due, "entry_id": note["id"]}).json()
    return note, reminder


def test_done_on_a_notification_ticks_the_task_and_says_no_words(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    note, reminder = _note_with_reminder(client)
    token = client.post(f"/reminders/{reminder['id']}/notification-token").json()["token"]
    done = client.post(f"/reminders/{reminder['id']}/notification-act", json={"token": token, "action": "done"})
    assert done.json() == {"ok": True, "action": "done", "entry_id": note["id"]}  # the note's id, none of its words (L-general-3400)
    assert "- [x] call Sam about the roof" in client.get(f"/entries/{note['id']}").json()["content"]


def test_the_chats_done_ticks_the_task_too(client, session, monkeypatch):
    from tessellate.ai import tools

    pin_clock(monkeypatch, SUITE_NOW)

    note, reminder = _note_with_reminder(client)
    tools.execute_tool(session, "complete_reminder", {"reminder_id": reminder["id"]})
    assert "- [x] call Sam about the roof" in client.get(f"/entries/{note['id']}").json()["content"]
    tools.execute_tool(session, "complete_reminder", {"reminder_id": reminder["id"], "done": False})
    assert "- [ ] call Sam about the roof" in client.get(f"/entries/{note['id']}").json()["content"]
