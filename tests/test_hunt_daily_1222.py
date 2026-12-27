"""Regressions from the daily-use bug hunt of 2026-12-22 (Tasks, Goals, Reminders, toasts).

The server halves are in test_task_lines.py and test_goal_undo_l307.py; these run or pin the browser's.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")
TASKS = frontend_text("tasks-view.js")
GOALS = frontend_text("goals-view.js")


def _fn(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_tick_s_undo_waits_for_the_undo_kit_and_puts_the_reminder_back():
    """The first tick of a session threw `action.undo is not a function`: the lazy kit answers a promise."""
    send = _fn(TASKS, "async function send(", "\n}\n")
    script = """
    const calls = []; let press;
    const tasksView = { chain: Promise.resolve() };
    const loadTasks = async () => calls.push("load"); const refreshEntries = async () => {};
    const toast = () => {}; const toastAction = (m, l, fn) => { press = fn; }; const pushUndo = () => {};
    const renderRemindersWidget = () => {}; const undoLastAction = () => {}; const undoStack = []; const listRefocus = () => {}; const $ = () => null;
    const settleUndoFromToast = async (a) => a.undo();
    const apiJson = async (path, o) => { calls.push(path + " " + (o?.body || "")); return { before: "b", content: "c", reminders: [{ id: 7, before: { done: false }, after: { done: true } }] }; };
    const pushEntriesPutUndo = async (label, changes, after) => ({ undo: () => after("before") });
    %s
    (async () => {
      await send({ entry_id: 3 }, "/tick", { line: 1 }, "Finished a task", true);
      await press();
      console.log(JSON.stringify(calls));
    })();
    """ % send
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    calls = json.loads(out.stdout)
    assert '/reminders/7 {"done":false,"restore":true}' in calls


def test_the_add_line_keeps_what_was_typed():
    kit = frontend_text("list-kit.js")
    assert "drafts" in kit and "keepDraft" in kit
    assert "key: `task-${project.entry_id}`" in TASKS and "field.keepDraft(typed)" in TASKS
    assert "key: `goal-${goal.id}`" in GOALS and "keepDraft(" in GOALS


def test_n_is_a_new_task_only_while_tasks_is_on_screen():
    #: `checkVisibility`, not `offsetParent`: a page waiting laid out has boxes and is not on screen (L-general-13000).
    assert '!$("tasks").checkVisibility()' in TASKS


def test_a_task_changes_project_whole_and_today_is_never_a_time_gone_by():
    assert '"/move"' in TASKS
    assert "when < Date.now()" in _fn(TASKS, "function dueOf(", "\n}\n")


def test_a_new_goal_dialog_closes_only_once_the_goal_is_kept():
    body = GOALS[GOALS.index("function newGoalDialog(") :]
    assert body.index('await send("", "POST"') < body.index('showKind("goal"')
    assert "if (!made) return;\n      dialog.close();" in body


def test_a_removed_step_and_a_finished_goal_come_back_as_they_were():
    remove = _fn(GOALS, "async function removeItem(", "\n}\n")
    assert "offerUndo(" in remove and "id: gone.id" in remove
    #: The goal comes out of the bin as the row it was, `done_at` with it (L-general-3330, test_bin_kept_things_1222).
    assert "/bin/goal/${goal.id}/restore" in _fn(GOALS, "async function removeGoal(", "\n  }\n")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_question_with_no_timer_still_steps_aside_for_a_rows_button():
    """The count of older notices was such a card and dimmed the new Undo; it is a button on the newest card now
    (`tests/test_toast_reach_1222.py`), so a card with no timer is always a question."""
    body = _fn(frontend_text("status.js"), "function toastYield(", "\n}\n")
    script = """
    const rect = (l, t, w, h) => ({ left: l, top: t, right: l + w, bottom: t + h, width: w, height: h });
    let on = false; const name = "toast";
    const el = { className: name, classList: { contains: (c) => name.split(" ").includes(c) }, getBoundingClientRect: () => rect(900, 700, 200, 40) };
    const box = { children: [el], contains: () => false, classList: { remove: () => { on = false; }, toggle: (c, v) => { on = v; } } };
    const $ = (id) => (id === "toast-box" ? box : null);
    const document = { body: {}, activeElement: null, querySelectorAll: () => [] }; const innerWidth = 1200, innerHeight = 800;
    const button = { checkVisibility: () => true, getBoundingClientRect: () => rect(950, 710, 30, 20) };
    const area = { role: null, matches: () => false, querySelectorAll: () => [button] };
    const target = { closest: (s) => (s.startsWith("form") ? area : null), getBoundingClientRect: () => rect(10, 10, 20, 20) };
    %s
    toastYield(target); console.log(on);
    """ % body
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "true"


@pytest.mark.parametrize("script", ["doc-view.js", "settings-panes.js"])
def test_a_cancelled_drag_lets_go(script):
    """A pointer the browser takes back (touch scroll, a system gesture) sends pointercancel and no pointerup:
    the page-width drag kept following the pointer, and the chat box counted every later size change as chosen."""
    text = frontend_text(script)
    assert re.search(r'addEventListener\("pointercancel", (up|release)\)', text)


def test_a_press_on_the_page_edge_alone_sets_no_width():
    """A press and release without a move saved the width of the moment, which then stopped following the window."""
    text = frontend_text("doc-view.js")
    assert "if (width) docViewSave({ measure: width });" in text
