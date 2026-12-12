"""Source text: attribute names and roles are read by assistive tech, which a unit test cannot drive; the sweep measured them.

Shell audit rows: the reminder editor's fields have names (424) and a
focusable timeline row has a role (428)."""

from pathlib import Path

from tests._app_js import app_js_text

TIMELINE = Path(__file__).resolve().parents[1] / "frontend" / "js" / "timeline.js"


def test_reminder_edit_fields_are_named():
    js = app_js_text()
    assert 'textInput.setAttribute("aria-label", "Reminder text")' in js
    assert 'dueInput.setAttribute("aria-label", "Due")' in js


def test_a_focusable_timeline_row_is_a_button():
    js = TIMELINE.read_text(encoding="utf-8")
    start = js.index("function timelineRowElement(")
    body = js[start:start + 2500]
    assert 'li.tabIndex = -1;' in body
    assert 'li.setAttribute("role", "button");' in body
