"""Source text: the tab, its lazy module and its help are wiring that a browser run only sees when shown.

Notes, Tasks (L-general-992): the sub-tab's wiring and its help.

The list itself is driven in the running app (CHANGELOG has the numbers);
these hold the parts a later edit can drop without a failing sweep: the tab
and its section, the lazy module, the popover and the Guide topic.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai import help_chat
from tests._app_js import app_js_text, frontend_text, index_html_text
from tests._guide import guide


def test_the_sub_tab_and_its_section_are_a_pair():
    html = index_html_text()
    assert re.search(r'<button role="tab" data-section="tasks"[^>]*aria-controls="tasks"', html, re.S)
    assert '<section class="card hidden" id="tasks" aria-labelledby="tasks-heading">' in html
    assert 'data-help-for="tasks-help-body"' in html and 'id="tasks-help-body"' in html


def test_the_view_is_lazy_and_shown_by_its_event():
    js = app_js_text()
    assert 'LAZY_MODULES.tasksView = ["/css/goals-lazy.css", "/js/capture-ask-late.js", "/js/row-select.js", "/js/list-kit.js", "/js/tasks-view.js"]' in js
    # one line for the three lazy sub-tabs: the module and the event are named from the sub-tab
    assert 'if (["goals", "tasks", "promises"].includes(name)) {' in js
    #: The event is kept, so its listener can hand back the read it began.
    assert "const show = new Event(`${name}:show`);" in js
    assert "ensureModule(`${name}View`).then((ok) => ok && document.dispatchEvent(show) && show.drawn)" in js
    assert '"notes-tasks": { tab: "notes", open: () => showNotesSection("tasks")' in js


def test_every_write_names_its_line_and_its_words():
    view = frontend_text("tasks-view.js")
    assert "{ line: task.line, text: task.text, done: box.checked }" in view
    assert "under_line: task.line, under_text: task.text" in view
    #: The words on screen are text nodes, never markup.
    assert "innerHTML" not in view


def test_the_guide_knows_the_tasks_tab():
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "note-tasks")
    for said in ("sub-task", "project", "#someday", "reminder", "Private"):
        assert said in topic["body"], said


def test_a_row_is_a_drawn_check_a_title_button_and_chips():
    view = frontend_text("tasks-view.js")
    css = Path("frontend/css/goals-lazy.css").read_text()
    #: The check is drawn beside the real box (the picker's recipe), never the platform control at the target floor.
    assert "listCheck(" in view and 'el("span", "task-check-box")' in frontend_text("list-kit.js")
    assert ".task-check-box {" in css and "width: var(--space-7);" in css
    #: The title is a button (arrow keys and Enter reach it); the kebab is always drawn, so a row shows that it has a menu.
    assert 'title.className = "task-title"' in view
    assert ".task-line > .task-check,\n.task-line > .task-actions,\n.task-line > .task-meta {" in css
    assert not re.search(r"\.task-actions[^{}]*\{[^}]*(?:opacity|visibility|display: none)", css)
    #: The details sheet, the Inbox, the new-task button and the keys.
    for said in ('name: "task-details"', "const INBOX = ", '$("tasks-new-task")', 'event.key === "x"', '"Delete"'):
        assert said in view, said
    #: The add row reads dates through the app's quick add and the priority mark from the words.
    assert 'quickAddAttach(field, "reminder"' in view and "quickAddSlots(field)" in view and "MARK" in view


def test_a_tick_and_a_delete_offer_their_undo_in_a_toast():
    view = frontend_text("tasks-view.js")
    assert 'toastAction(`${label}.`, "Undo"' in view and "settleUndoFromToast(action)" in view


def test_a_task_moves_by_its_grip_and_by_alt_arrows():
    """Source-pinned: the drag and Alt+arrow behaviour needs a real layout, which only the browser sweep has."""
    view = frontend_text("tasks-view.js")
    css = Path("frontend/css/goals-lazy.css").read_text()
    for said in ('"ph ph-dots-six-vertical"', '"/move"', "target_line", "setPointerCapture", "event.altKey"):
        assert said in view, said
    assert "touch-action: none;" in css and ".task-row.is-drop-after" in css
    assert "Alt+Up" in guide("note-tasks")
    #: The same move without a drag (WCAG 2.5.7), and the check keeps the row's left edge.
    assert "ph:arrow-down Move down" in view and "ph:arrow-up Move up" in view
    assert "line.append(label, title, taskGrip(" in view


def test_the_details_sheet_has_a_notes_field():
    view = frontend_text("tasks-view.js")
    assert 'document.createElement("textarea")' in view and '"/notes"' in view


def test_the_add_row_sets_a_priority_by_chip():
    """Source text: the chip is drawn by a browser. The select beside the field became one of the row's chips
    (2026-12-22); the details sheet keeps the select."""
    view = frontend_text("tasks-view.js")
    assert 'adds: ["date", "time", "priority"]' in view and "const level = prioritySelect();" in view
    assert "Priority chips" in next(t for t in help_chat.HELP_TOPICS if t["id"] == "note-tasks")["body"]


def test_an_open_select_list_does_not_close_the_add_row():
    #: The list is moved to the body on open, so focus leaves the row without the person leaving it.
    assert 'held?.closest(".select-menu, .date-pop")' in frontend_text("list-kit.js")
