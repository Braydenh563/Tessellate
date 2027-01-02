"""L483: a second render started while the first is in flight paints once.

A `timeline-days` change arriving after the tab's own render (the on-this-day
row, a typed range, the calendar's custom range) started a second
`renderTimeline` while the first was still waiting on `/timeline`. Both
painted, and when the older answer landed last it painted the old range over
the new one (once in nine runs at 5,000 notes). The older answer is dropped.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, day_words_js

HARNESS = r"""
const timelineRenders = { n: 0, pagingFor: 0, total: null };
let timelineDensity = {}, timelineNextCursor = null, timelineRows = [], timelineById = new Map(), timelineOpenKey = null, timelineFilter = null;
const pending = [];
const pageArrives = { over: () => null }; // the tab is on screen already
const clockOptions = () => ({});
__DAY_WORDS__
const apiJson = (url) => new Promise((resolve) => pending.push({ url, resolve }));
const loadMapBoardIndex = async () => {};
let range = "30";
const timelineQuery = () => "/timeline?days=" + range;
const TIMELINE_FIRST = 100;
const $ = () => ({ closest: () => true });
const showSkeletons = () => {}, clearSkeletons = () => {}, surfaceFailed = () => {}, surfaceRecovered = () => {};
const timelineRow = (row) => ({ ...row, when: new Date(row.at) });
const fillTimelineBandOptions = () => {}, renderTimelineKinds = () => {};
const painted = [];
const paintTimeline = () => painted.push(timelineRows.map((r) => r.key).join(","));
const timelineViewMode = () => "table";
const requestAnimationFrame = () => {};
const timelineRecall = { hold: () => {}, show: () => {} };  // the on-this-day row, outside this test
const timelineBodyEmpty = () => {};  // toggles a class on the feed body, no DOM here
const timelineBucketKey = (d) => d.toISOString().slice(0, 10), timelinePlace = () => null, timelineReadAll = () => {};
const timelineOpenOnNewest = () => {};
const timelineScrollToToday = () => {};  // the scroll after a paint, table or feed
%s
(async () => {
  const first = renderTimeline();
  range = "365";
  const second = renderTimeline();
  await new Promise((r) => setTimeout(r));
  pending[1].resolve({ rows: [{ key: "new", at: "2026-01-02" }] });
  await second;
  pending[0].resolve({ rows: [{ key: "old", at: "2026-01-01" }] });
  await first;
  process.stdout.write(JSON.stringify({ painted, rows: timelineRows.map((r) => r.key) }));
})();
"""
HARNESS = HARNESS.replace("__DAY_WORDS__", day_words_js())


def _render(source: str) -> str:
    """`renderTimeline` with the placeholder it shows while it waits."""
    found = [re.search(rf"^(async )?function {name}\(.*?^\}}", source, re.S | re.M) for name in ("timelineViewWaiting", "renderTimeline")]
    found.append(re.search(r"^timelineRenders\.dropFilter = .*?^\};", source, re.S | re.M))  # the step of the load that keeps or drops the filter
    assert all(found), "renderTimeline or its placeholder is gone from the timeline script"
    return "\n".join(m.group(0) for m in found)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_older_render_landing_last_is_dropped():
    source = frontend_text("timeline.js")
    func = _render(source)
    done = subprocess.run(["node", "-e", HARNESS % func], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    out = json.loads(done.stdout)
    assert out["painted"] == ["new"], "the superseded render painted too"
    assert out["rows"] == ["new"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_failed_first_load_still_draws_the_month_and_the_week():
    """The strip was drawn only after rows landed, so a first load that failed left the month's name and its days blank."""
    source = frontend_text("timeline.js")
    render = _render(source)
    label = re.search(r"^function timelineDayLabel\(.*?^\}", source, re.S | re.M).group(0)
    stage = HARNESS[: HARNESS.index("%s")].replace("surfaceFailed = () => {}", "surfaceFailed = () => said.push('failed')")
    script = (
        "const said = []; const renderTimelineDayStrip = () => said.push('strip');\n" + stage + render + "\n" + label
        + """
(async () => {
  const run = renderTimeline();
  await new Promise((r) => setTimeout(r));
  pending[0].resolve(null);
  await run;
  const days = [true, false, null].map((has) => timelineDayLabel("2026-01-02", has)).map((d) => d.label.slice(d.long.length));
  process.stdout.write(JSON.stringify({ said, days }));
})();"""
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    out = json.loads(done.stdout)
    assert out["said"] == ["failed", "strip"]
    assert out["days"] == [", has a page", ", no page yet", ""], "a day nothing is known of must not say it has no page"
