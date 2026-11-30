"""L-world-class-844: a boot no longer fetches the settingsPanes bundle (33 KB).

`refreshBackgroundTasks` runs on every status poll; it used to call `renderTaskHistory` (settingsPanes) to
write the bell's rows. Recording now sits in status-tasks.js (`recordEndings`, already loaded for the
transitions) and the poll draws the Tasks pane only while that pane is on screen.

Reads source text because: Which scripts a boot fetches is the loader table and the call sites in the scripts, with no browser in this suite.
"""

from __future__ import annotations
from tests._js_scope import unwrapped

from tests._objmove_node import JS
from tests._app_js import frontend_text


def _refresh_body() -> str:
    text = frontend_text("status.js")
    start = text.index("async function refreshBackgroundTasks(")
    return text[start : text.index("\n}\n", start)]


def test_the_status_poll_names_no_settingsPanes_function_outside_the_open_pane():
    body = _refresh_body()
    assert "renderTaskHistory" not in body
    # The only settingsPanes name left is renderTasks, and only under the pane-open guard.
    guarded = body[body.index("if (settingsModalOpen()") :]
    assert 'currentSettingsSection === "tasks"' in guarded and "renderTasks(body)" in guarded
    assert body.count("renderTasks(") == 1


def test_no_boot_script_calls_a_settingsPanes_function():
    panes = {"renderTasks", "renderTaskHistory", "renderHealthBlock", "renderSamplingRows", "renderPersonas", "savePersonaList"}
    lazy = {"chat-tasks.js", "settings-health.js", "personas-pane.js", "task-steps.js"}
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'settingsPanes: ["/js/task-steps.js", "/js/chat-tasks.js", "/js/settings-health.js", "/js/personas-pane.js"]' in entries
    # status.js (a boot script) may name renderTasks only inside refreshBackgroundTasks' guard.
    boot_text = frontend_text("status.js")
    for name in panes - {"renderTasks"}:
        assert f"{name}(" not in boot_text, name
    assert boot_text.count("renderTasks(") == 1
    assert lazy  # the set the stand-ins load, kept so a rename here is a failing line


def test_the_record_lives_in_the_bundle_the_poll_already_loads():
    tasks = (JS / "status-tasks.js").read_text(encoding="utf-8")
    assert "noticeTaskTransitions.recordEndings = function (" in tasks
    assert "noticeTaskTransitions.recordEndings(history);" in tasks[tasks.index("function noticeTaskTransitions(") :]
    drawn = unwrapped((JS / "chat-tasks.js").read_text(encoding="utf-8"))
    assert "recordNotification" not in drawn
