"""The week and month feeds hold the current bucket and the one ahead (L-timeline-16).

Owner, 2026-12-05 and again after L-timeline-14: "I still cant scroll above
today's date". On the week and month scales an empty current week was not drawn
(only the day scale drew today and the days ahead), so a notebook with nothing
written this week started at last week's header: no today row to land on, nothing
above it. Measured before in a browser at Australia/Sydney, today Sun 6 Dec,
newest note 28 Nov: week feed first header "Week of Nov 23", month "November
2026". The day maths is on local dates, so the zone does not move the keys.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

TL = frontend_text("timeline.js")


def _fn(name: str) -> str:
    match = re.search(rf"^(?:async )?function {name}\(.*?^\}}", TL, re.S | re.M)
    assert match, f"{name} is gone from timeline.js"
    return match.group(0)


def _ahead(buckets: list[dict], today: str, scale: str) -> list[list]:
    script = "\n".join(_fn(n) for n in ("timelineBucketKey", "timelineDayShift", "timelineAheadBuckets"))
    script += (
        f"\nprocess.stdout.write(JSON.stringify(timelineAheadBuckets({json.dumps(buckets)}, "
        f"{json.dumps(today)}, {json.dumps(scale)}).map((b) => [b.key, b.rows.length])));"
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_week_scale_draws_this_week_and_next_when_empty():
    got = _ahead([{"key": "2026-11-23", "rows": [1]}], "2026-12-06", "week")
    assert got == [["2026-12-07", 0], ["2026-11-30", 0], ["2026-11-23", 1]]


def test_month_scale_draws_this_month_and_next_when_empty():
    got = _ahead([{"key": "2026-11-01", "rows": [1]}], "2026-12-06", "month")
    assert got == [["2027-01-01", 0], ["2026-12-01", 0], ["2026-11-01", 1]]


def test_a_week_with_rows_is_not_drawn_twice():
    got = _ahead([{"key": "2026-12-07", "rows": [1, 2]}], "2026-12-06", "week")
    assert got == [["2026-12-07", 2], ["2026-11-30", 0]]


def test_the_feed_asks_for_the_ahead_buckets_on_every_scale():
    paint = _fn("paintTimelineFeed")
    assert "timelineAheadBuckets(buckets, todayKey, scale)" in paint
    assert 'showsToday = scale === "day"' not in paint


def test_month_ahead_after_february_is_march():
    got = _ahead([], "2027-02-10", "month")
    assert got == [["2027-03-01", 0], ["2027-02-01", 0]]
