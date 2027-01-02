"""The Timeline's bar and a phone's calendar (TIMELINE_PLAN 13, decisions 33 and 34)."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

FRONTEND = JS_DIR.parent
HTML = (FRONTEND / "surfaces" / "timeline.html").read_text(encoding="utf-8")
TIMELINE = (JS_DIR / "timeline.js").read_text(encoding="utf-8")
BLOCKS = (JS_DIR / "timeline-cal-blocks.js").read_text(encoding="utf-8")
CALENDAR = (JS_DIR / "timeline-calendar.js").read_text(encoding="utf-8")
CAL_CSS = (FRONTEND / "css" / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(source: str, name: str) -> str:
    found = re.search(rf"^( *)(?:async )?function {name}\(.*?^\1\}}", source, re.S | re.M)
    assert found, name
    return found.group(0)


def test_add_is_the_bars_one_filled_button_and_today_is_quiet():
    dock = HTML[HTML.index('data-dock-name="timeline"') : HTML.index('id="timeline-intro"')]
    assert re.search(r'<button id="timeline-add" class="small"', dock), "filled: no ghost"
    assert re.search(r'<button id="timeline-jump-today" class="ghost small"', dock), "moving around is never filled"
    fabs = (JS_DIR / "phone-shell.js").read_text(encoding="utf-8")
    fabs = fabs[fabs.index("const FAB_IDS") :].split("];", 1)[0]
    assert '"timeline-add"' in fabs and "timeline-jump-today" not in fabs


@needs_node
@pytest.mark.parametrize(("mode", "day"), [("calendar", "2026-12-09"), ("feed", "2026-12-23")])
def test_add_takes_the_calendars_chosen_day_and_today_elsewhere(mode, day):
    script = f"""
let opened = null;
const timelineViewMode = () => "{mode}", timelineCal = {{ focus: "2026-12-09" }}, timelineBucketKey = () => "2026-12-23";
const lazyScript = async () => true, timelineCalAddOpen = (key, hour) => (opened = [key, hour]);
{_fn(CALENDAR, "timelineCalAdd")}
timelineCalAdd().then(() => console.log(JSON.stringify(opened)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [day, None]


@needs_node
def test_a_phones_list_is_the_picked_day_and_what_follows_and_every_day_has_its_dot():
    script = f"""
const DAY = (key, title, extra = {{}}) => ({{ when: new Date(key + "T10:00:00"), title, ...extra }});
const all = [DAY("2026-12-24", "c"), DAY("2026-12-05", "a"), DAY("2026-12-24", "b")];
const days = new Map([["2026-12-26", {{ rows: [DAY("2026-12-26", "trip", {{ also: true, event: true }}), DAY("2026-12-26", "named", {{ also: true }})] }}]]);
let fed, dots;
const timelineCal = {{ focus: "2026-12-23" }}, pane = {{ scrollTop: 90 }}, $ = () => pane, window = {{}};
const timelineBucketKey = (when) => `${{when.getFullYear()}}-${{String(when.getMonth() + 1).padStart(2, "0")}}-${{String(when.getDate()).padStart(2, "0")}}`;
const phoneMonth = (picked, counts) => (dots = [...counts]), paintTimelineFeed = (rows, picked) => (fed = [rows.map((r) => r.title), picked]);
{_fn(BLOCKS, "agenda")}
agenda({{ append() {{}} }}, all, days, true);
const stayed = pane.scrollTop;
agenda({{ append() {{}} }}, all, days, false);
console.log(JSON.stringify([fed, dots, stayed, pane.scrollTop]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    fed, dots, stayed, moved = json.loads(out.stdout)
    # A day a note only names is listed and dotted as the desktop month draws it (L-timeline-13104).
    assert fed == [["c", "b", "trip", "named"], "2026-12-23"]
    assert dict(dots) == {"2026-12-05": 1, "2026-12-24": 2, "2026-12-26": 2}
    assert (stayed, moved) == (90, 0), "a press on a day leaves the page where it is; another month starts at its top"


def test_the_picked_day_is_drawn_though_it_is_empty_and_read_by_the_day():
    body = _fn(TIMELINE, "paintTimelineFeed")
    assert 'const scale = picked ? "day" : timelineResolvedScale();' in body
    assert "b.rows.length || b.key === picked" in body


def test_a_calendar_row_is_in_ink():
    """A month of accent words said "this one" of every row (DESIGN.md: the accent means one thing)."""
    rule = CAL_CSS[CAL_CSS.index(".timeline-cal-cell .ghost.small.timeline-cal-item,") :].split("}", 1)[0]
    assert "color: var(--ink);" in rule


def test_todays_action_leaves_room_for_its_ring() -> None:
    """L-general-4812: at 32px in a 37px head it stood 0.58px from the scroll's edge, which cut its focus ring."""
    css = (FRONTEND / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    rule = css.split(".timeline-bucket-head > .timeline-today-action {")[1].split("}")[0]
    assert "height: var(--target-min)" in rule


def test_the_day_view_says_its_date_once() -> None:
    """The date heads the pane; "Wed 23" under it said the same day again. A week still names its columns."""
    grid = _fn(BLOCKS, "weekGrid")
    assert re.search(r'if \(span !== "day"\) \{[^}]*weekHead', grid, re.S)
    assert grid.count("weekHead(") == 1


def test_the_add_sheets_title_stays_true_when_its_day_changes() -> None:
    """It read "Add to Wednesday, December 23, 2..." on a phone, and kept that day after the Day field moved."""
    adder = (JS_DIR / "timeline-cal-add.js").read_text(encoding="utf-8")
    assert 'label: "Add to the calendar"' in adder
    assert "flex-basis: 5.5rem" in CAL_CSS.split(".timeline-cal-adder .prop-row > .prop-key {")[1].split("}")[0]


def test_a_narrow_calendar_keeps_the_names():
    """Three side by side in a week left a title 6 to 27px of its 107, and a month cell at 1024 cut it for the hour."""
    assert "const LANES = { week: 2, day: 8 };" in BLOCKS
    assert re.search(r"\.timeline-cal-block\.is-short \{[^}]*flex-flow: row wrap;[^}]*gap: var\(--cal-hour\)", CAL_CSS)
    assert re.search(r"\.is-beside > \.timeline-cal-blockname > \.ph \{\s*display: none", CAL_CSS)
    assert re.search(r"\.timeline-cal-monthcell \.timeline-cal-start \{\s*display: none", CAL_CSS)
