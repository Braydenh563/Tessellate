"""The Timeline read as one page (owner, 2026-12-27): a view press answered at once, one height for the two heads, one
place each name is said.

The press runs the real handler in node over a hand-turned frame and task queue. The rest is what only a browser
renders, so those pin the rules' text beside the number measured in the running app.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

CSS = JS_DIR.parent / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


PRESS = """
const said = [], tasks = [];
let mode = "feed";
const prefs = { set: (_, v) => (mode = v) };
const timelineViewMode = () => mode;
const syncTimelineViewSeg = () => said.push("seg " + mode);
const recordTabVisit = () => {};
const paintTimeline = () => said.push("paint " + mode);
const timelineScrollToToday = () => said.push("today " + mode);
const requestAnimationFrame = (fn) => tasks.push(fn);
const setTimeout = (fn) => tasks.push(fn);
const press = (view) => onTimelineViewPress({ target: { closest: () => ({ dataset: { timelineView: view } }) } });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_pressed_segment_shows_before_the_view_is_built_and_the_last_press_wins():
    """2,000 notes at 4x CPU: 264 to 656 ms from the press to the next frame, 72 to 96 after."""
    found = re.search(r"^( *)function onTimelineViewPress\(.*?^\1\}", _js("timeline-scrubber.js"), re.S | re.M)
    assert found
    script = (
        PRESS + found.group(0) + """
press("table"); const first = said.slice();
press("calendar"); press("table");
while (tasks.length) tasks.shift()();
console.log(JSON.stringify([first, said.filter((s) => !s.startsWith("seg"))]));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20).stdout
    first, painted = json.loads(out)
    assert first == ["seg table"], "the press draws its segment and nothing else"
    assert "paint calendar" not in painted and painted[-2:] == ["paint table", "today table"]


def test_slash_stays_on_the_timeline_and_its_label_says_so():
    """It left the page for the Notes tab's box, though the Timeline has one of its own."""
    assert 'if (tab === "timeline") return $("timeline-search").focus();' in _js("shortcut-run.js")
    label = re.search(r'search: \{ keys: "/", label: "([^"]+)"', frontend_text("settings-wiring.js"))
    assert label and "Timeline" in label.group(1)


def test_the_calendars_head_is_the_day_strips_height_and_the_month_uses_the_room():
    """1366x768: controls 32 px against the strip's 28, and the month ended 32 px above the pane's end (now 8)."""
    css = _css("timeline-calendar-lazy.css")
    head = re.search(r"(?m)^\.timeline-cal-head \{([^}]*)\}", css)
    assert head and "--control-h: max(var(--control-h-dense), var(--target-min))" in head.group(1)
    assert css.count("(100dvh - 15.75rem)") == 2


def test_the_names_at_rest_are_quiet_in_both_heads():
    """"Any year" and the calendar's month were filled at rest, as a pressed control is."""
    strip = _css("06-timeline-dialogs.css")
    assert re.search(r'daystrip-head \.select-shell > \.select-opener:not\(:hover, \[aria-expanded="true"\]\) \{\s*background: none;', strip)
    assert re.search(r'timeline-cal-titlebtn:not\(:hover, :focus-visible, \[aria-expanded="true"\]\) \{\s*background: none;', _css("timeline-calendar-lazy.css"))


def test_the_title_head_stands_over_the_titles():
    """Measured 26 px apart at 1366 and 1920, now 0: the titles stand past a column of marks."""
    rule = re.search(r'\.timeline-sort\[data-sort="title"\] \{([^}]*)\}', _css("06-timeline-dialogs.css"))
    assert rule and "calc(var(--space-3) + var(--timeline-mark) + var(--space-3))" in rule.group(1)


def test_the_day_beside_the_feed_says_a_name_once():
    """The item's line, the run's strip and the note's first line each said it; the buttons hung 13 px left of the words."""
    assert ".page-aside-item" in _js("timeline-detail.js").split("function dropSaidTitle", 1)[1][:400]
    css = _css("page-aside-lazy.css")
    assert re.search(r"#timeline-aside :is\(\.note-again-name, \.timeline-row-mark:empty\) \{\s*display: none;", css)
    assert re.search(r"#timeline-aside \.timeline-row-actions \{\s*margin: var\(--space-3\) 0;", css)


def test_the_drag_grip_ends_before_a_table_rows_date():
    """1920: the grip was 62 to 86 and the date began at 82."""
    grip = _js("obj-drag.js").split("function show(next)", 1)[1][:1200]
    assert 'next.matches(".timeline-trow")' in grip and "cell ? 8 - grip.offsetWidth : 2" in grip


def test_a_phones_month_counts_itself_and_opens_on_the_picked_day():
    """390: "30 of 270" over a month of 84, and "To fit in", open, put the day's own rows under the fold."""
    draw = _js("timeline-calendar.js").split("function timelineCalDraw(", 1)[1][:3000]
    assert draw.index("timelineBlocks.agenda(") < draw.index("timelineCountLine.write(")
    fit = _js("timeline-cal-fit.js")
    assert "unfold: false" in fit and 'summary.className = "fold-summary"' in fit


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_scripted_move_stands_still_where_less_motion_is_asked_for():
    """The view's pressed ground slid 71 px in 240 ms with the system asking for reduced motion, on every such strip."""
    boot = _js("theme-boot.js")
    fns = "".join(re.search(rf"^function {name}\(.*?^\}}", boot, re.S | re.M).group(0) + "\n" for name in ("reducedMotionWanted", "uiTiming"))
    script = (
        'const document = { documentElement: { dataset: { motion: "reduced" } } };\n'
        + fns
        + """uiTiming.scale = { fast: 120, base: 180, slow: 240, exit: 120, out: "o", in: "i" };
const still = uiTiming("slow").duration;
document.documentElement.dataset.motion = "full";
console.log(JSON.stringify([still, uiTiming("slow").duration]));"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20).stdout
    assert json.loads(out) == [0, 240]
