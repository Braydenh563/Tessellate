"""The Dashboard is arranged in one mode, and its lists say what they are about (owner, 2026-12-22).

Until then Quick access had its own editing mode, a widget could be moved only inside Edit layout, a removed one
stood there as a ghost card (35 on a new notebook), and Customise held the tiles' rows a second time.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces, date_words_js
from tests._css_paths import css_text

DASH = with_pieces("dashboard.js")
EDIT = frontend_text("dash-edit.js")
WIDGETS = frontend_text("dashboard-widgets.js")
CARDS = frontend_text("dashboard-cards.js")
ACTIVITY = frontend_text("dashboard-activity.js")
#: Its body sits indented inside one closure.
FOCUS = re.sub(r"(?m)^  ", "", frontend_text("dashboard-focus.js"))
CSS = css_text()


def _function(source: str, name: str) -> str:
    start = re.search(rf"^(?:async )?function {name}\(", source, re.M).start()
    return source[start : source.index("\n}\n", start) + 3]


def _node(script: str) -> object:
    if not shutil.which("node"):
        pytest.skip("needs node")
    env = {"TZ": "UTC", "PATH": __import__("os").environ["PATH"]}
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, env=env)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_the_tiles_and_the_widgets_are_edited_in_one_mode():
    for name in ("dashboard.js", "app-features.js", "quick-access.js", "reveal-targets.js"):
        assert "quickEditing" not in frontend_text(name), name
    assert "if (dashEditMode) return quickAccessEdit();" in _function(DASH, "renderQuickLinks")
    assert "launch-done" not in frontend_text("quick-access.js"), "the mode has one Done, on its bar"


def test_escape_ends_the_mode_only_when_nothing_is_open_over_it():
    escape = EDIT[EDIT.index('event.key !== "Escape"') :]
    for first in (".action-menu", ".modal-overlay", "sheet-host", "dialog[open]"):
        assert first in escape[: escape.index('$("dash-edit").click()')], first


def test_a_removed_widget_leaves_the_page_and_undo_brings_it_back():
    assert "dash-hidden" not in EDIT + CSS, "a removed widget is a ghost card again"
    remove = EDIT[EDIT.index("async function remove(") : EDIT.index("function moves(")]
    assert "toastAction(" in remove and '"Undo"' in remove


def test_a_widget_is_moved_or_removed_from_a_right_click_and_from_a_hold():
    assert re.search(r'\$\("dash-grid"\)\.addEventListener\("contextmenu"', WIDGETS)
    assert 'wireLongPress($("dash-grid")' in WIDGETS
    menu = EDIT[EDIT.index("renderDashboard.menu = ") :]
    assert "moves(name)" in menu and "ph:x Remove" in menu and "openMenuAtPoint(" in menu


def test_the_bar_of_the_mode_stays_in_view():
    bar = re.search(r"\.dash-editbar\s*\{([^}]*)\}", CSS).group(1)
    assert "position: sticky" in bar


def test_every_widget_is_on_a_named_shelf_of_the_list():
    """17 of 39 stood under "Everything else"."""
    names = set(re.findall(r'^\s+"?([a-z-]+)"?: \{ title', DASH, re.M))
    assert len(names) >= 39, sorted(names)
    table = WIDGETS[WIDGETS.index("const DASH_WIDGET_GROUPS = {") :]
    placed = set(re.findall(r'"?([a-z-]+)"?: "[a-z]+"', table[: table.index("\n};")]))
    assert not names - placed, sorted(names - placed)


def test_an_emptied_dashboard_offers_the_list():
    assert '"No widgets on your dashboard."' in WIDGETS
    assert re.search(r"#dash-grid > \.empty-state\s*\{[^}]*grid-column: 1 / -1", CSS)


def test_a_widget_grows_with_its_list_before_it_scrolls():
    """Six bodies were cut at 320px, a list's last row in half."""
    assert not re.search(r"\.dash-body\s*\{[^}]*max-height: 320px", CSS)


def test_a_cloud_says_how_often_by_size_alone():
    cloud = _function(FOCUS, "renderTagCloudWidget")
    assert "opacity" not in cloud, "a rare tag was too pale to read"


def test_activity_says_one_thing_once():
    fold = _function(ACTIVITY, "dashActivityFold")
    base = {"entity_type": "entry", "entity_id": 7, "action": "updated", "actor": "user"}
    items = [{**base, "id": 1}, {**base, "id": 2, "actor": "ai"}, {**base, "id": 3, "snapshot": 4}, {**base, "id": 4}]
    lines = _node(f"{fold}\nconsole.log(JSON.stringify(dashActivityFold({json.dumps(items)})))")
    assert [(line["id"], line["times"]) for line in lines] == [(4, 5), (2, 1), (1, 1)]


@pytest.mark.parametrize(
    ("due", "said"),
    [
        ("2026-06-10T16:00:00Z", "Today, 4:00 PM"),
        ("2026-06-11T09:30:00Z", "Tomorrow, 9:30 AM"),
        ("2026-06-09T09:30:00Z", "Yesterday, 9:30 AM"),
        ("2026-06-13T09:30:00Z", "Saturday, 9:30 AM"),
        ("2026-06-30T09:30:00Z", "in full"),
        ("", ""),
    ],
)
def test_a_reminder_near_now_is_said_by_its_day(due, said):
    words = _function(WIDGETS, "dashDueWords").replace("(undefined,", '("en-US",')
    stubs = 'const parseServerTime = (t) => (t ? new Date(t) : null), clockOptions = () => ({}), reminderDueText = () => "in full";' + date_words_js("en-US")
    got = _node(f'{stubs}{words}\nconsole.log(JSON.stringify(dashDueWords("{due}", new Date("2026-06-10T12:00:00Z"))))')
    assert got.replace("\u202f", " ") == said


def test_the_feed_names_what_it_is_about_and_never_a_private_one(client, session):
    from tessellate.core.database import Document

    open_id = client.post("/documents", json={"title": "Harbor plan", "content": "Berths"}).json()["id"]
    shut_id = client.post("/documents", json={"title": "Sealed plan", "content": "Quiet"}).json()["id"]
    session.get(Document, shut_id).is_private = True
    session.commit()
    client.post("/reminders", json={"text": "Call the harbor", "due_at": "2030-01-01T09:00:00Z"})
    items = client.get("/events", params={"tail": 50}).json()["items"]
    names = {(item["entity_type"], item["entity_id"]): item["name"] for item in items}
    assert names["document", open_id] == "Harbor plan"
    assert names["document", shut_id] == ""
    assert "Call the harbor" in names.values()


def test_the_focus_has_somewhere_to_go_after_a_widget_menu_and_after_the_list():
    """Escape from the right-click menu left the focus on its 1 by 0 px anchor, and the list, closed after a change,
    on the page: the button that opened it had been drawn anew."""
    edit, page = EDIT, frontend_text("dashboard.js")
    assert "card.contains(held) ? held : renderDashboard.firstControl(card)" in edit
    more = page[page.index("async function renderDashMore") : page.index("async function openFeatures")]
    assert "kebabMenu.rows(menu, items)" in more and "!refill(custom, dashCustomiseItems())" in more


def test_each_control_of_the_list_names_its_widget_and_goes_where_it_says():
    """35 buttons were all named "Add this widget to the dashboard", and Move down sent a card sideways."""
    row = WIDGETS[WIDGETS.index("function dashWidgetRow") : WIDGETS.index("const DASH_WIDGET_GROUPS")]
    assert "`Add ${named}` : `Remove ${named}`" in row
    assert '"Move up"' not in row and "moveDashWidget" not in WIDGETS
    assert "gridTemplateColumns" in row  # Wide is offered only where there are two columns


def test_a_filter_with_no_match_names_it_and_clears():
    assert "No widgets match “${filterText.trim()}”." in WIDGETS and '"Clear the filter"' in WIDGETS


def test_the_list_offers_reset_with_every_widget_off_and_stays_still_while_filtering():
    assert "if (!list.length && !shown) return;" in WIDGETS and "!onDashboard.length || onDashboard.some(" in WIDGETS
    rule = CSS[CSS.index(".dash-widgets-list {") :][:300]
    assert re.search(r"\n  height: min\(28rem, 60vh\);", rule), "a shorter list moved the centred dialog under the typing"
    assert "They appear once you have a note." in WIDGETS


def test_an_all_day_event_is_said_as_all_day_not_midnight():
    #: L-timeline-3166: "Today, 12:00 AM".
    words = _function(WIDGETS, "dashDueWords").replace("(undefined,", '("en-US",')
    stubs = (
        'const parseServerTime = (t) => (t ? new Date(t) : null), clockOptions = () => ({}), reminderDueText = () => "in full";'
        'reminderDueText.whole = (a, b) => b - a > 0 && !a.getUTCHours(); reminderDueText.span = () => "span";'
    )
    got = _node(
        f'{stubs}{words}\nconst now = new Date("2026-06-10T12:00:00Z"); console.log(JSON.stringify('
        '[dashDueWords("2026-06-10T00:00:00Z", now, "2026-06-10T23:59:00Z"), dashDueWords("2026-06-30T00:00:00Z", now, "2026-06-30T23:59:00Z")]))'
    )
    assert got == ["Today, all day", "span"]
