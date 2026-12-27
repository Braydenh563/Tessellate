"""Source text: the functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

The Timeline's places: the range named after a year, a day of the strip shown in the list, the editor's way out and
back, a phone's week, and the way back from a calendar day (L-timeline-11152 to L-timeline-11159, 2026-12-27).

Run in node over the functions as they ship; the running app was measured with a driver at 1366 and 390."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

TIMELINE, CALENDAR, BLOCKS = (frontend_text(name) for name in ("timeline.js", "timeline-calendar.js", "timeline-cal-blocks.js"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(source: str, name: str) -> str:
    return re.search(rf"^(?:async )?function {name}\(.*?^\}}", source, re.S | re.M).group(0)


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


@needs_node
def test_the_year_menu_names_the_range_in_use_and_returns_to_it():
    """270 items on load, a year, then Any year: 383, everything, and nothing on the page said so."""
    got = _node(
        """
class Option { constructor(textContent, value) { Object.assign(this, { textContent, value }); } }
const names = { 90: "Last 3 months", 365: "Last year", 0: "Everything", onthisday: "On this day", custom: "Custom range" };
const shell = { classList: { toggle() {} } };
const parts = {
  "timeline-year": { ...shell, options: [], closest: () => null, replaceChildren(...all) { this.options = all; } },
  "timeline-days": { value: "365", querySelector: (q) => ({ textContent: names[q.match(/"(\\w+)"/)[1]] }) },
  "timeline-start-date": { value: "" }, "timeline-end-date": { value: "" },
};
const $ = (id) => parts[id];
const timelineRecall = { before: "365", years: { 2025: 82, 2026: 275 } };
"""
        + _fn(TIMELINE, "syncTimelineYears")
        + """
const range = (value, start, end) => () => {
  $("timeline-days").value = value;
  if (start) { $("timeline-start-date").value = start; $("timeline-end-date").value = end; }
  syncTimelineYears(range);
};
const seen = [];
const pick = (value) => { const s = $("timeline-year"); if (value !== null) { s.value = value; s.onchange(); }
  seen.push([$("timeline-days").value, s.options.find((o) => o.value === s.value)?.textContent, s.options.map((o) => o.textContent).slice(0, 2)]); };
syncTimelineYears(range); pick(null); pick("2025"); pick(""); pick("0"); pick("2026"); pick("");
range("custom", "2026-03-01", "2026-03-09")(); pick(null);
console.log(JSON.stringify(seen));
"""
    )
    assert [(days, name) for days, name, _ in got] == [
        ("365", "Last year"),
        ("custom", "2025 (82)"),
        ("365", "Last year"),
        ("0", "Everything"),
        ("custom", "2026 (275)"),
        ("0", "Everything"),
        ("custom", "Custom range"),
    ]
    assert got[0][2] == ["Last year", "Everything"], "the whole notebook is one press away, by name"


OPEN_DAY = """
const prefs = { set() {} }, syncTimelineViewSeg = () => {}, paintTimeline = () => {}, timelineViewMode = () => "feed";
const timelineBucketKey = (d) => (typeof d === "string" ? d : "2026-12-27"), timelineDayShift = (key, n) => new Date(Date.parse(key) + n * 864e5).toISOString().slice(0, 10);
const TIMELINE_CAL_LONG = { format: (d) => d }, timelineCalDate = (key) => key;
const all = ["2026-12-27", "2026-12-23", "2026-12-21", "2026-11-02", "2025-04-30"];
let timelineRows = [], timelineById = new Map();
const load = (from, to, n) => { timelineRows = all.filter((d) => d >= from && d <= to).slice(0, n).map((when) => ({ when, key: when }));
  timelineById = new Map(timelineRows.map((r) => [r.key, r])); };
const rect = { getBoundingClientRect: () => ({ top: 0 }) };
const rows = () => timelineRows.map((r) => ({ ...rect, dataset: { key: r.key }, closest: () => ({ ...rect, querySelector: () => null }) }));
const parts = { "timeline-feed": { querySelectorAll: rows }, "timeline-days": { value: "365" },
  "timeline-start-date": {}, "timeline-end-date": {}, "timeline-custom-range": { classList: { remove() {} } } };
const $ = (id) => parts[id];
const timelineRenders = { n: 1 }, timelineRecall = { before: "" }, timelineMonth = { endFor: (key) => `strip for ${key}` };
let landed = null, timelineStripEnd = null;
const timelineLandOn = (row) => (landed = row.dataset.key);
let at = null, said = "", read = 0;
const timelineFocusFirstIn = (row) => (at = row.dataset.key), toast = (words) => (said = words);
const timelineReadAll = async (more) => { while (more() && timelineRows.length < 4) { read += 1; load("2026-01-01", "2026-12-31", timelineRows.length + 1); } };
const renderTimeline = async () => { timelineRenders.n += 1; load($("timeline-start-date").value, $("timeline-end-date").value, 99); };
"""


@needs_node
def test_a_day_pressed_in_the_strip_is_shown_in_the_list():
    """Wed 23 opened a blank page on Notes. Now: the day; a day not read yet is read up to; an empty one says so and stands
    at the day before; one outside the range brings its year."""
    script = (
        OPEN_DAY
        + _fn(CALENDAR, "timelineCalOpenDay")
        + """
(async () => {
  const out = [];
  const go = async (key) => { at = landed = null; said = ""; read = 0; await timelineCalOpenDay(key); out.push([at === landed && at, said, read, $("timeline-days").value]); };
  load("2026-01-01", "2026-12-31", 2);
  await go("2026-12-23"); await go("2026-12-22"); await go("2026-11-02"); await go("2025-05-01");
  out.push([$("timeline-start-date").value, timelineRecall.before, timelineRenders.placed === timelineRenders.n, timelineStripEnd]);
  console.log(JSON.stringify(out));
})();
"""
    )
    got = _node(script)
    assert got[0] == ["2026-12-23", "", 0, "365"]
    assert got[1][0] == "2026-12-21" and got[1][1].startswith("Nothing on 2026-12-22.")
    assert got[2][0] == "2026-11-02" and got[2][2] >= 1
    assert got[3][0] == "2025-04-30" and got[3][3] == "custom"
    assert got[4] == ["2025-01-01", "365", True, "strip for 2025-05-01"], "the late scroll to today, and the new range's strip, must not undo it"


def test_a_strip_day_moves_the_list_and_its_page_is_a_button_of_its_own():
    strip = _fn(TIMELINE, "renderTimelineDayStrip")
    show = _fn(TIMELINE, "timelineShowDay")
    assert "timelineShowDay(key)" in strip and "openDayPage" not in strip
    assert "timelineDayPicked(key)" in show and 'timelineCalendarCall("timelineCalendarOn", key, { feed: true })' in show
    picked = _fn(TIMELINE, "timelineDayPicked")
    assert "openDayPage(of)" in picked and '"aria-pressed"' in picked
    assert "timelineRenders.placed !== render" in _fn(TIMELINE, "timelineUnmoved")


def test_a_day_picked_in_the_month_moves_the_list_too():
    """L-timeline-13250: the popover's day changed the strip and its title, and the list stayed on today."""
    jump = _fn(TIMELINE, "timelineJumpToDay")
    assert "renderTimelineDayStrip()" in jump and "timelineShowDay(key)" in jump
    assert "timelineMonth.focus" not in jump, "the list takes the focus, as a press in the strip does"
    land = _fn(frontend_text("timeline-scrubber.js"), "timelineLandOn")
    assert "head?.offsetHeight" in land, "the month's heading sticks to the top and covered the row that was found"


def test_open_in_editor_opens_the_form_where_it_can_take_the_caret():
    """It went to the card in the list; and a form drawn while Notes was hidden left the caret on the page."""
    assert "() => openNoteEditor(shown)" in frontend_text("timeline-detail.js")
    editor = _fn(frontend_text("notes-lazy.js"), "openNoteEditor")
    assert editor.index('switchTab("notes")') < editor.index("setEditingNote(id)")


def test_a_phone_has_a_week_of_seven_days():
    assert 'timelineCal.span === "week" ? "weeklist" : "agenda"' in _fn(CALENDAR, "timelineCalSpan")
    assert 'span === "week" || span === "weeklist"' in _fn(CALENDAR, "timelineCalRange")
    assert "Array.from({ length: 7 }" in _fn(BLOCKS, "weekList")
    assert "week ? week.map(" in _fn(TIMELINE, "paintTimelineFeed")
    #: Paper has no phone: the week prints as a week.
    assert '.replace("weeklist", "week")' in CALENDAR.split("paintTimelineCalendar.paper =", 1)[1][:200]


@needs_node
def test_back_from_a_calendar_day_returns_to_the_month_it_was_pressed_in():
    got = _node(
        """
const stack = [];
const recordTabVisit = (tab, section, title, how) => { if (how?.refine) stack[stack.length - 1] = section; else if (stack.at(-1) !== section) stack.push(section); };
const TIMELINE_CAL_SPANS = ["year", "month", "week", "day"], TIMELINE_CAL_SPAN_STORE = "", TIMELINE_CAL_SHORT = { format: (d) => d }, timelineCalDate = (key) => key;
const prefs = { set() {} }, syncTimelineViewSeg = () => {}, paintTimeline = () => {}, paintTimelineCalendar = () => {}, $ = () => ({ dataset: {} });
const timelineCal = { span: "month", focus: "2026-12-22", stepped: false }, openHistoryEntry = {};
"""
        + _fn(CALENDAR, "timelineCalVisit")
        + re.search(r"^openHistoryEntry\.timeline = .*?^\};", CALENDAR, re.S | re.M).group(0)
        + _fn(CALENDAR, "timelineCalSetSpan")
        + """
stack.push("view:calendar");
timelineCalSetSpan("day");
stack.pop();
openHistoryEntry.timeline(stack.at(-1));
console.log(JSON.stringify([stack, timelineCal.span, timelineCal.focus]));
"""
    )
    assert got == [["cal:month:2026-12-22"], "month", "2026-12-22"]


def test_a_reminder_added_out_of_sight_is_brought_into_view_in_every_view():
    refresh = _fn(BLOCKS, "refresh")
    assert 'renderTimeline().then(() => shown($("timeline-calendar")))' in refresh, "the feed never looked"
    assert 'block: "center"' in _fn(BLOCKS, "shown"), "nearest stood it under the day's own heading"
    assert "focus: day" in _fn(BLOCKS, "reveal")


def test_a_full_day_and_a_day_with_one_thing_draw_different_dots():
    assert 'day.dataset.dots = n < 5 ? "2" : "3"' in _fn(BLOCKS, "phoneMonth")
    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
    assert '[data-dots="2"]::after' in css and '[data-dots="3"]::after' in css


@needs_node
def test_the_kinds_button_says_how_many_and_a_phones_funnel_shows_it():
    """Four names took the search box from 450 to 186px, and at 390 a filter in use looked like none."""
    kinds = re.search(r"^const TIMELINE_KINDS = .*?^\];", TIMELINE, re.S | re.M).group(0)
    got = _node(
        """
const thingIcon = { glyph: (kind) => kind };
const parts = { "timeline-kinds-label": { dataset: {} }, "timeline-kinds-btn": { classList: { toggle: (name, on) => (parts.on = on) } } };
const $ = (id) => parts[id];
"""
        + kinds
        + _fn(TIMELINE, "syncTimelineKindsLabel")
        + """
const keys = TIMELINE_KINDS.map((kind) => kind.key);
console.log(JSON.stringify([keys, keys.filter((k) => k !== "photo"), keys.slice(1)].map((on) => {
  syncTimelineKindsLabel(on);
  return [parts["timeline-kinds-label"].textContent, parts.on];
})));
"""
    )
    assert got == [["Kinds", False], ["Kinds", False], ["5 of 6 kinds", True]]
    assert "in the kinds shown" in _fn(TIMELINE, "timelineBucketSection")


@needs_node
def test_a_row_opened_at_the_foot_comes_into_sight():
    got = _node(
        """
let moved = [];
const reducedMotionWanted = () => true, innerHeight = 844;
const at = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom }) });
const parts = { "timeline-scroll": { ...at(386, 1200), scrollBy: (by) => moved.push(by) }, "tab-bar": at(787, 844),
  "timeline-feed": { querySelector: () => ({ offsetHeight: 40 }) } };
const $ = (id) => parts[id];
"""
        + _fn(TIMELINE, "timelineRowInView")
        + """
for (const [top, bottom] of [[400, 600], [700, 900], [450, 1400]]) timelineRowInView({ tagName: "LI", ...at(top, bottom) });
console.log(JSON.stringify(moved.map((m) => m.top)));
"""
    )
    assert got == [121, 24], "under the tab bar comes up; a detail taller than the window stops with its title under the head"


def test_tab_passes_the_gaps_and_escape_inside_a_note_closes_it():
    assert re.search(r"start\.tabIndex = -1;.*?marker\.append\(line, start\)", TIMELINE, re.S)
    inside = _fn(frontend_text("timeline-scrubber.js"), "timelineRowInsideKey")
    assert "closeTimelineRow(row)" in inside and "timelineRowStop(row).focus()" in inside


def test_the_range_chip_takes_its_words_out_of_the_box():
    """Its x left "last week" in the box, looked for as words, over "No notes match"."""
    press = frontend_text("timeline-scrubber.js").split('$("timeline-when-clear").addEventListener("click"', 1)[1].split("});", 1)[0]
    assert '$("timeline-search").value = timelineRenders.asked?.words' in press and "literal" not in press
