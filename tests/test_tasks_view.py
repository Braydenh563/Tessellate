"""Source text: the tab, its lazy module and its help are wiring that a browser run only sees when shown.

Notes, Tasks (L-general-992): the sub-tab's wiring and its help.

The list itself is driven in the running app (CHANGELOG has the numbers);
these hold the parts a later edit can drop without a failing sweep: the tab
and its section, the lazy module, the popover and the Guide topic.
"""

from __future__ import annotations

import re

from tessellate.ai import help_chat
from tests._app_js import app_js_text, frontend_text, index_html_text


def test_the_sub_tab_and_its_section_are_a_pair():
    html = index_html_text()
    assert re.search(r'<button role="tab" data-section="tasks"[^>]*aria-controls="tasks"', html, re.S)
    assert '<section class="card hidden" id="tasks" aria-labelledby="tasks-heading">' in html
    assert 'data-help-for="tasks-help-body"' in html and 'id="tasks-help-body"' in html


def test_the_view_is_lazy_and_shown_by_its_event():
    js = app_js_text()
    assert 'tasksView: ["/css/goals-lazy.css", "/js/capture-ask-late.js", "/js/tasks-view.js"]' in js
    assert 'ensureModule("tasksView").then((ok) => ok && document.dispatchEvent(new Event("tasks:show")))' in js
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
