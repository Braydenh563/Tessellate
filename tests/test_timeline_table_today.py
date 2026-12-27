"""Source text: the scroll itself needs a browser; only the row pick runs in node.

The phone Timeline is the table, and it opened on the far future with a
Today button that did nothing (audit b3): the scroll to Today only knew the
feed's sections. The real row pick is run in node, on a fixed clock."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

#: Lazy, so not in `app_js_text()`.
JS = "\n".join(frontend_text(f) for f in ("timeline-scrubber.js", "timeline-rows.js", "timeline.js"))
ROWS = ["2027-03-08T10:00", "2027-01-31T10:00", "2026-12-22T18:00", "2026-12-20T09:00", "2026-11-01T09:00"]


def _function(name: str) -> str:
    start = JS.index(f"function {name}(")
    start = JS.rfind("\n", 0, start) + 1
    indent = JS[start : JS.index("function", start)]
    return JS[start : JS.index(f"\n{indent}}}\n", start)] + f"\n{indent}}}\n"


def _pick(whens: list[str], direction: str):
    start = JS.index("timelineRowElement.todayRow = ")
    pick = JS[start : JS.index("\n};\n", start) + 4]
    script = "const timelineRowElement = {};\n" + pick + f"""
const rows = {json.dumps(whens)}.map((w) => ({{ key: w, when: new Date(w) }}));
const hit = timelineRowElement.todayRow(rows, {json.dumps(direction)}, new Date("2026-12-22T08:00"));
process.stdout.write(JSON.stringify(hit ? hit.key : null));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    ("whens", "direction", "expected"),
    [
        (ROWS, "desc", "2026-12-22T18:00"),  # later today is still today
        (ROWS[::-1], "asc", "2026-12-22T18:00"),
        (ROWS[:2], "desc", "2027-01-31T10:00"),  # only future loaded: the nearest
        (ROWS[3:], "desc", "2026-12-20T09:00"),
        ([], "desc", None),
    ],
)
def test_today_is_the_first_row_that_has_reached_today(whens, direction, expected):
    assert _pick(whens, direction) == expected


def test_the_table_is_scrolled_on_open_on_a_view_switch_and_by_the_button():
    assert 'timelineViewMode() === "table"' in _function("timelineScrollToToday")
    assert 'if (mode === "feed" || mode === "table") timelineScrollToToday();' in _function("onTimelineViewPress")
    #: A search's answer is read from its first row instead.
    assert 'if (!quiet && timelineViewMode() !== "calendar") timelineRenders.asked ? ($("timeline-scroll").scrollTop = 0) : timelineScrollToToday();' in JS
    button = JS[JS.index('$("timeline-jump-today")?.addEventListener') :][:900]
    assert 'timelineSort = { key: "when", dir: "desc" }' in button
