"""Source text: the CSS boxes and focus moves are measured in a browser; this pins the rules and calls that give them.

L-general-2903: the hub review's Tasks, Promises and notification findings."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]




def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _blocks(css: str, selector: str) -> str:
    return "\n".join(m[1] for m in re.finditer(re.escape(selector) + r"\s*\{([^}]*)\}", css))


# 1. The add row asks only for what it keeps, and the words have room.
def test_the_add_row_offers_no_chip_for_what_it_does_not_read():
    """Source text: the chips are drawn by a browser after a server reading. The add row keeps a priority now that the
    select beside it is gone, so it offers that chip too."""
    assert 'adds: ["date", "time", "priority"]' in _read("frontend/js/tasks-view.js")
    assert 'state.opts.adds || ["date", "time", "recurring", "priority"]' in _read("frontend/js/quickadd-edit.js")


def test_the_add_rows_priority_wraps_below_a_narrow_field():
    """Source text: a wrapped flex line needs a layout engine."""
    css = _read("frontend/css/goals-lazy.css")
    assert "flex-wrap: wrap" in _blocks(css, "\n.list-add-form")
    assert "flex: 1 1 12rem" in _blocks(css, "\n.list-add-form > input")


# 2. A project is named by its words, not by its first line's marks.
def test_a_note_that_opens_on_a_box_names_its_project_in_words(client):
    made = client.post("/entries", json={"content": "- [ ] **Buy** milk\n- [ ] Ring the bank", "category": "Ideas"})
    assert made.status_code < 300, made.text
    assert [p["title"] for p in client.get("/note-tasks").json()["projects"]] == ["Buy milk"]


def test_an_empty_box_is_no_name():
    from tessellate.entry.manager_text import display_title

    assert display_title("- [ ]\nShopping") == "Shopping"
    assert display_title("* [x] Done thing") == "Done thing"


# 4. Undo puts the focus back on the row it brought back.
def test_undoing_a_promise_focuses_its_box_again():
    """Source text: focus after a toast press needs a live document."""
    js = _read("frontend/js/promises-view.js")
    assert "send(back).then(() => load()).then(back_to)" in js


# 5. The notification panel's buttons are targets both ways.
def test_a_notifications_buttons_are_the_touch_target_both_ways():
    """Source text: target sizes need a layout engine."""
    css = _read("frontend/css/06-timeline-dialogs.css")
    for name in (".notif-read-toggle", ".notif-dismiss"):
        assert "min-width: var(--target-min)" in _blocks(css, "\n#notif-panel .notif-row " + name), name
    cta = _blocks(css, "\n#notif-panel .notif-row .notif-cta")
    assert "min-height: var(--target-min)" in cta
    #: The target's own room: a negative margin laid it over the row below and cut its ring (`gaps.js`).
    assert "margin-block: calc(" not in cta and ".notif-foot:has(> .notif-cta) {\n  margin-block-start: var(--space-1);" in css
