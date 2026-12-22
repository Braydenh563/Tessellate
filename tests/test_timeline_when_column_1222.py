"""The feed's date column and what the dock says about it (owner's layout pass, 2026-12-22).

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
const rows = [row("2026-12-23"), row("2026-12-23"), row("2026-12-23", "2026-12-25"), row("2026-12-22"), row("2026-12-21")];
timelineRowElement.markDays(rows);
process.stdout.write(JSON.stringify(rows.map((r) => r.sameDay)));
"""
    )
    assert _node(script) == [False, True, False, False, False]


def test_the_date_stands_between_the_mark_and_the_title():
    source = frontend_text("timeline.js")
    assert "li.append(mark, timelineRowElement.when(row, density), main, meta);" in source
    row = re.search(r"\n\.timeline-feed \.timeline-row \{([^}]*)\}", CSS).group(1)
    assert "grid-template-columns: auto var(--timeline-when) minmax(0, 1fr) auto" in row
    # A repeated date is unseen, never unsaid: the words stay in the page for a screen reader.
    assert re.search(r"\.timeline-row:not\(\[data-open\]\) > \.timeline-row-when\.is-repeat \{\s*opacity: 0;", CSS)


@needs_node
def test_a_preview_drops_a_tasks_box_and_keeps_its_words():
    preview = _cut(frontend_text("shell-reminders.js"), "function previewBlocks(text) {", "\n}\n")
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
