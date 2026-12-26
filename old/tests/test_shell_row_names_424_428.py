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


def test_a_timeline_row_is_a_list_item_holding_one_open_button():
    """428 made the focusable `li` a button; axe then read a list with no
    items and buttons nested in a button (L-ui-modernisation-498). The intent
    stands (the focus stop has a role): the stop is now the title button."""
    js = TIMELINE.read_text(encoding="utf-8")
    start = js.index("function timelineRowElement(")
    body = js[start:js.index("\nfunction focusTimelineRow(")]
    assert 'li.setAttribute("role"' not in body
    assert "li.tabIndex" not in body
    assert 'li.setAttribute("aria-expanded"' not in body
    assert 'const title = document.createElement("button");' in body
    assert 'title.className = "timeline-row-title timeline-row-open";' in body
    assert 'title.setAttribute("aria-expanded", "false");' in body
    assert "title.tabIndex = -1;" in body


def test_the_row_stop_is_the_open_button_everywhere():
    js = "".join((TIMELINE.parent / name).read_text(encoding="utf-8")
                 for name in ("timeline.js", "timeline-scrubber.js", "timeline-detail.js"))
    assert "function timelineRowStop(row)" in js
    # Nothing focuses or marks the `li` itself any more.
    for stale in ("row.tabIndex = 0;\n  row.focus();", 'el.setAttribute("aria-expanded", "true");\n  if (el.tagName === "TR")',
                  'li.getAttribute("aria-expanded") === "true"'):
        assert stale not in js
    css = (TIMELINE.parents[1] / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    assert '.timeline-feed .timeline-row[aria-expanded="true"]' not in css
    assert ".timeline-feed .timeline-row[data-open]" in css
