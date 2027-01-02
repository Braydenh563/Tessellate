"""L-timeline-10850: "+n more" on a calendar day opens that day, and Month to Week lands where something is.

"+6 more" switched the page to the Feed. A month stepped to kept the last month's day number, so Week opened on the
week of the 27th whatever January held. Runs the calendar's own functions over a small set of days.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests import _js_scope
from tests._app_js import JS_DIR

CAL = _js_scope.unwrapped((JS_DIR / "timeline-calendar.js").read_text(encoding="utf-8"))
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    match = re.search(rf"^( *)function {name}\(.*?^\1\}}", CAL, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


STUBS = """
const TIMELINE_CAL_SPANS = ["year", "month", "week", "day"], TIMELINE_CAL_SPAN_STORE = "s";
const TIMELINE_CAL_LONG = { format: (d) => d.toDateString() };
const said = [];
const prefs = { set() {} }, box = { dataset: {} };
const $ = () => box;
const timelineCal = { span: "month", focus: "2027-01-27", rows: [], stepped: false, unfolded: "" };
const timelineCalSpan = () => timelineCal.span;
const timelineCalVisit = () => {}; // the way back: test_timeline_places_11152.py
const paintTimelineCalendar = () => said.push("paint");
const timelineCalOpenDay = (key) => said.push("feed " + key);
const timelineVisibleRows = (rows) => rows;
const timelineCalDays = (rows) => new Map(rows.map((key) => [key, {}]));
const timelineBucketKey = (d, scale) => {
  const at = new Date(d);
  if (scale === "week") at.setDate(at.getDate() - ((at.getDay() + 6) % 7));
  return at.getFullYear() + "-" + String(at.getMonth() + 1).padStart(2, "0") + "-" + String(at.getDate()).padStart(2, "0");
};
const timelineDayShift = (key, n) => { const d = new Date(key + "T00:00:00"); d.setDate(d.getDate() + n); return timelineBucketKey(d, "day"); };
const smallButton = (label, title, press) => ({ label, title, press, classList: { add() {} } });
const RealDate = Date;
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : ["2026-12-27T12:00:00"])); } };
"""


def _run(body: str):
    names = ("timelineCalDate", "timelineCalRange", "timelineCalLand", "timelineCalSetSpan", "timelineCalPick", "timelineCalMove", "timelineCalMore")
    script = STUBS + "\n".join(_fn(name) for name in names) + f"\nprocess.stdout.write(JSON.stringify((() => {{ {body} }})()));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_more_opens_the_day_not_the_feed():
    assert _run('timelineCalMore("2026-12-29", 6, true, "month").press(); return [timelineCal.span, timelineCal.focus, said];') == ["day", "2026-12-29", ["paint"]]
    assert _run('timelineCal.span = "week"; timelineCalMore("2026-12-29", 6, true, "allday").press(); return [timelineCal.span, said];') == ["day", ["paint"]]


def test_more_on_the_day_itself_unfolds_in_place():
    assert _run('timelineCal.span = "day"; timelineCalMore("2026-12-29", 6, true, "allday").press(); return [timelineCal.unfolded, said];') == ["2026-12-29", ["paint"]]


STEP = 'timelineCal.focus = "2026-12-27"; timelineCal.rows = ["2026-12-30", "2027-01-05", "2027-01-19"];'


def test_a_month_stepped_to_opens_its_week_where_something_is():
    assert _run(STEP + ' timelineCalMove(1, "month"); timelineCalSetSpan("week"); return timelineCal.focus;') == "2027-01-05"
    #: Nothing in it: its first day, not the last month's number.
    assert _run(STEP + ' timelineCalMove(2, "month"); timelineCalSetSpan("week"); return timelineCal.focus;') == "2027-02-01"


def test_back_in_this_month_the_week_is_todays():
    assert _run('timelineCal.focus = "2026-11-03"; timelineCalMove(1, "month"); timelineCalSetSpan("week"); return timelineCal.focus;') == "2026-12-27"


def test_a_day_chosen_or_a_week_widened_and_back_is_kept():
    assert _run(STEP + ' timelineCalSetSpan("week"); return timelineCal.focus;') == "2026-12-27"
    assert _run(STEP + ' timelineCal.span = "week"; timelineCalMove(1, "week"); timelineCalSetSpan("month"); timelineCalSetSpan("week"); return timelineCal.focus;') == "2027-01-03"
