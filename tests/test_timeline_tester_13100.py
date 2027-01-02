"""Six things a blind tester met on the Timeline (L-timeline-13100 to 13105).

The sums run in node over the real functions. Source text: the sticky head, the button's kept width and the phone
button's place are CSS only a browser draws; the numbers beside each were measured in the running app.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime

import pytest

from tests import _js_scope
from tests._app_js import JS_DIR
from tests._clock import pin_clock

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
CSS = JS_DIR.parent / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def _fn(file: str, name: str) -> str:
    source = _js_scope.unwrapped((JS_DIR / file).read_text(encoding="utf-8"))
    found = re.search(rf"^( *)(?:async )?function {name}\(.*?^\1\}}", source, re.S | re.M)
    assert found, name
    return found.group(0)


def _run(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20).stdout
    return json.loads(out)


RANGE = """
const fields = { "timeline-days": "custom", "timeline-start-date": "2025-01-01", "timeline-end-date": "2025-12-31" };
const $ = (id) => ({ value: fields[id] });
const timelineBucketKey = (d) => d.toISOString().slice(0, 10);
const timelineRenders = {};
let timelineStripEnd = null;
const window = { timelineCal: { focus: "2026-12-27" } };
let timelineRows = [{ when: new Date("2025-11-26T10:00:00Z") }];
"""


@node
def test_a_past_year_opens_on_its_newest_day_and_leaving_it_comes_back_to_today():
    script = RANGE + "".join(
        _fn("timeline.js", n) for n in ("timelineRangeDays", "timelineRangeHoldsToday", "timelineOpenOnNewest")
    ) + """
timelineOpenOnNewest();
const past = [timelineRangeHoldsToday(), timelineStripEnd, window.timelineCal.focus];
fields["timeline-days"] = "365";
timelineOpenOnNewest();
console.log(JSON.stringify([past, timelineRangeHoldsToday(), timelineStripEnd]));
"""
    past, back, strip = _run(script)
    assert past == [False, "2025-11-26", "2025-11-26"]
    assert back is True and strip is None


def test_a_year_typed_alone_is_that_year(monkeypatch):
    """Typing 2025 said "No notes match" while march 2025 found five."""
    from tessellate.api import timeline_when

    pin_clock(monkeypatch, datetime(2026, 12, 27, 12, 0))
    said = timeline_when.said(" 2025 ", 0, "en-GB")
    assert (said["since"], said["until"], said["words"]) == ("2025-01-01", "2025-12-31", "")
    assert timeline_when.said("room 2025", 0, "en-GB")["when"] == ""


def test_the_kinds_button_keeps_the_width_of_its_longest_words():
    """The switch beside it moved 46px at the first kind switched off."""
    assert 'label.dataset.widest = `${TIMELINE_KINDS.length} of ${TIMELINE_KINDS.length} kinds`' in _fn("timeline.js", "syncTimelineKindsLabel")
    rule = re.search(r"#timeline-kinds-label::after \{([^}]*)\}", _css("06-timeline-dialogs.css"))
    assert rule and "content: attr(data-widest)" in rule.group(1) and "height: 0" in rule.group(1)


def test_the_calendars_head_stays_while_today_scrolls():
    """Year at 1366: Today scrolled 104px and took the span strip and the year's title off the pane."""
    head = re.search(r"(?m)^\.timeline-cal-head \{([^}]*)\}", _css("timeline-calendar-lazy.css"))
    assert head and "position: sticky" in head.group(1)


@node
def test_a_day_pressed_in_a_phones_year_is_the_day_the_finger_landed_on():
    """Cells are 22 by 18px, so the month is the target: March 18 opened March on the 1st."""
    script = """
const cell = (day, x) => ({ dataset: { day }, getBoundingClientRect: () => ({ x, y: 100, width: 22, height: 18 }) });
const cells = [cell("2026-03-17", 0), cell("2026-03-18", 24), cell("2026-03-19", 48)];
const grid = { getBoundingClientRect: () => ({ top: 90, bottom: 130 }), querySelectorAll: () => cells.slice() };
const target = { closest: () => ({ querySelector: () => grid }) };
""" + _fn("timeline-cal-year.js", "pressedDay") + """
console.log(JSON.stringify([pressedDay({ target, clientX: 33, clientY: 108 }), pressedDay({ target, clientX: 33, clientY: 40 }) ?? null]));
"""
    assert _run(script) == ["2026-03-18", None]


@node
def test_a_phones_month_counts_a_day_a_note_only_names_and_says_where_an_empty_ones_items_went():
    script = """
let dots, listed, line = { textContent: "Nothing for this day yet." };
const timelineCal = { focus: "2026-12-10", keep: 0 };
const timelineBucketKey = (d) => d.toISOString().slice(0, 10);
const window = {};
const box = { append: () => {} };
const phoneMonth = (_, counts) => (dots = [...counts.keys()]);
const paintTimelineFeed = (rows) => (listed = rows.length);
const $ = () => ({ querySelector: () => line });
const nounCount = (n, w) => `${n} ${w}s`;
""" + _fn("timeline-cal-blocks.js", "agenda") + """
const day = (key, also) => ({ when: new Date(key + "T12:00:00Z"), also });
const days = new Map([["2026-12-02", { rows: [day("2026-12-02", true)] }]]);
agenda(box, [day("2026-12-05"), day("2026-12-05")], days, true);
console.log(JSON.stringify([dots, listed, line.textContent]));
"""
    dots, listed, said = _run(script)
    assert dots == ["2026-12-02", "2026-12-05"] and listed == 0
    assert said == "Nothing for this day yet. 3 items earlier this month."


@node
def test_a_search_that_cannot_reach_the_app_says_so_and_does_not_filter_as_if_it_had():
    script = """
const said = [];
const box = { value: "march 2025" };
const nodes = {};
const $ = (id) => (id === "timeline-search" ? box : (nodes[id] ||= { replaceChildren: () => {}, classList: { add: () => {} }, querySelector: () => ({}), set textContent(v) {} }));
const timelineRenders = {};
const window = {};
const navigator = { language: "en-GB" };
const apiJson = async () => { throw new TypeError("Failed to fetch"); };
const syncTimelineWhenChip = () => {};
const surfaceFailed = (_, what) => said.push("failed " + what);
const surfaceRecovered = () => {};
const timelineBodyEmpty = () => {};
const paintTimeline = () => said.push("painted");
""" + "".join(_fn("timeline-scrubber.js", n) for n in ("timelineWhenSaid", "timelineSearch", "timelineSearchAway")) + """
timelineSearch().then(() => console.log(JSON.stringify(said)));
"""
    assert _run(script) == ["failed your search"]


def test_the_months_arrow_keys_reach_as_far_as_its_mouse():
    """With days ahead the keys stopped at today, though the days after it could be pressed."""
    keys = _fn("timeline.js", "timelineMonthKeys")
    assert "if (target > timelineMonth.last()) target = timelineMonth.last();" in keys and "target > today" not in keys


def test_a_phones_day_page_button_comes_after_the_days():
    """Pressing a day pushed the strip down 48px from under the finger."""
    css = _css("06-timeline-dialogs.css")
    assert re.search(r"\.timeline-day-page \{\s*order: 2;", css)
    assert re.search(r"\.timeline-daystrip-head \{\s*display: contents;", css)


def test_today_leaves_a_range_that_has_no_today():
    wiring = (JS_DIR / "timeline-scrubber.js").read_text(encoding="utf-8")
    assert "if (!timelineRangeHoldsToday() && !timelineRenders.asked) return timelineLeavePast();" in wiring
