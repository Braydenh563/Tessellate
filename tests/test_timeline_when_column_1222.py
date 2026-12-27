"""Source text: the column widths are CSS values node cannot lay out; the row logic is run.

The feed's date column and what the dock says about it (owner's layout pass, 2026-12-22).

Measured at 1440 on a 99-item notebook: the date stood 1,200px from the title it dates, the count's bracket of kinds took
400px of the dock's one row, and a checklist's snippet read "[ ] Call the office". The row logic runs in node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/06-timeline-dialogs.css").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _node(script: str):
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _cut(source: str, head: str, tail: str) -> str:
    start = source.index(head)
    return source[start : source.index(tail, start) + len(tail)]


@needs_node
def test_a_week_prints_each_day_once_and_a_span_keeps_its_dates():
    source = frontend_text("timeline.js")
    mark = _cut(source, "timelineRowElement.markDays = ", "\n};\n")
    script = (
        "const timelineRowElement = {};\n"
        "const timelineBucketKey = (d) => d.toISOString().slice(0, 10);\n"
        + mark
        + """
const row = (day, until) => ({ when: new Date(`${day}T12:00:00Z`), until });
const rows = [row("2026-12-23"), row("2026-12-23"), row("2026-12-23", "2026-12-25"), row("2026-12-23"), row("2026-12-23"), row("2026-12-22"), row("2026-12-21")];
timelineRowElement.markDays(rows);
process.stdout.write(JSON.stringify(rows.map((r) => r.sameDay)));
"""
    )
    assert _node(script) == [False, True, False, False, True, False, False], "a span says a range, so the day is said again under it"


def test_the_date_stands_between_the_mark_and_the_title():
    source = frontend_text("timeline.js")
    assert "li.append(mark, timelineRowElement.when(row, density), main, meta);" in source
    # The title stops at a reading measure and the facts start there, 877px from it (the median at 1440) before.
    assert "grid-template-columns: auto 5rem minmax(0, 40rem) minmax(max-content, 1fr);" in CSS
    # A repeated date is unseen, never unsaid: the words stay in the page for a screen reader.
    assert re.search(r"\.timeline-row:not\(\[data-open\]\) > \.timeline-row-when\.is-repeat \{\s*opacity: 0;", CSS)


@needs_node
def test_a_preview_drops_a_tasks_box_and_keeps_its_words():
    preview = _cut(frontend_text("shell-reminders.js"), "function previewBlocks(text) {", "\n}\n")
    preview = _cut(frontend_text("shell-reminders.js"), "function stripBlockIds(text) {", "\n}\n") + preview
    script = preview + """
process.stdout.write(JSON.stringify([
  previewBlocks("Plan\\n- [ ] Call the office\\n  * [x] Book it"),
  previewBlocks("see [x] in the legend"),
]));
"""
    assert _node(script) == ["Plan\n- Call the office\n  * Book it", "see [x] in the legend"]


def test_the_table_leaves_out_a_space_column_that_repeats_one_name():
    assert '"timeline-one-space"' in frontend_text("timeline-scrubber.js")
    assert re.search(r"\.timeline-one-space \.timeline-col-space \{\s*display: none;", CSS)


@needs_node
def test_tab_lands_on_the_first_row_in_view():
    """The feed opens at today, below the days to come; the one Tab stop was the newest row, so Tab threw it to the top."""
    cut = _cut(frontend_text("timeline-rows.js"), "timelineRowElement.stopInView = () => {", "\n};\n")
    script = """
const timelineRowElement = {};
let applied = 0;
const applyTimelineRowTabOrder = () => { applied += 1; };
const rows = [["a", 0], ["b", 40], ["c", 90], ["d", 140]].map(([key, bottom]) => ({ dataset: { key }, getBoundingClientRect: () => ({ bottom }) }));
const pane = { clientHeight: 400, scrollTop: 90, contains: () => false, getBoundingClientRect: () => ({ top: 10 }), querySelectorAll: () => rows };
const $ = () => pane;
const document = { activeElement: null };
""" + cut + """
timelineRowElement.stopInView();
const seen = [timelineRowElement.stopKey];
pane.scrollTop = 0; timelineRowElement.stopInView(); seen.push(timelineRowElement.stopKey);
pane.contains = () => true; pane.scrollTop = 90; timelineRowElement.stopInView(); seen.push(timelineRowElement.stopKey);
process.stdout.write(JSON.stringify([seen, applied]));
"""
    assert _node(script) == [["c", None, None], 2]


@needs_node
def test_the_first_row_in_view_says_its_day():
    """L-timeline-3160: a day is printed on its first row only, so once that row scrolled off the list began undated."""
    cut = _cut(frontend_text("timeline-rows.js"), "timelineRowElement.leadDay = () => {", "\n};\n")
    script = """
const timelineRowElement = {};
let mode = "feed";
const timelineViewMode = () => mode;
const day = (key, top) => {
  const own = new Set();
  return { key, own, classList: { add: (c) => own.add(c), remove: (c) => own.delete(c) }, getBoundingClientRect: () => ({ top }) };
};
const days = [day("a", 0), day("b", 40), day("c", 60), day("d", 100)];
const pane = {
  clientHeight: 400, getBoundingClientRect: () => ({ top: 10 }), querySelectorAll: () => days,
  querySelector: (s) => (s === ".timeline-bucket-head" ? { offsetHeight: 36 } : days.find((d) => d.own.has("is-lead")) || null),
};
const $ = () => pane;
const lead = () => { timelineRowElement.leadDay(); return days.filter((d) => d.own.has("is-lead")).map((d) => d.key); };
""" + cut + """
const seen = [lead()];
days[2].getBoundingClientRect = () => ({ top: 20 });
seen.push(lead());
mode = "table"; days[3].getBoundingClientRect = () => ({ top: 0 });
seen.push(lead());
process.stdout.write(JSON.stringify(seen));
"""
    assert _node(script) == [["c"], ["d"], ["d"]]
    assert re.search(r"\.timeline-feed \.timeline-row > \.timeline-row-when\.is-lead \{\s*opacity: 1;", CSS)


def test_today_is_away_while_the_timeline_holds_nothing():
    """Source text: the paint reads a dozen elements and the loaded rows; the browser check is in the ledger row (L-timeline-3160)."""
    assert '$("timeline-jump-today").classList.toggle("hidden", nothingLoaded);' in frontend_text("timeline.js")


def test_a_months_weeks_share_the_pane():
    """Five fixed 9.5rem weeks were 839px in a 704px pane at 1440x900, the last a faded sliver."""
    assert "grid.dataset.weeks = " in frontend_text("timeline-calendar.js")
    lazy = (Path(__file__).resolve().parents[1] / "frontend/css/timeline-calendar-lazy.css").read_text(encoding="utf-8")
    for weeks in (5, 6):
        assert f'data-weeks="{weeks}"' in lazy and f"/ {weeks})" in lazy
