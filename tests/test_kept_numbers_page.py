"""Source text: which recipe a sheet is built from and which bundle carries it are read off the scripts; the axis runs in node.

Numbers you keep, the page side
(DESIGN.md, "A number followed over time")."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text, lazy_modules_source

ROOT = Path(__file__).resolve().parents[1]
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _axis(chart: dict) -> list:
    """[every tick, every tick as it is said] of the shipped `askChartAxis`."""
    source = (ROOT / "frontend" / "js" / "ask-chart.js").read_text(encoding="utf-8")
    body = source[source.index("  const ASK_CLOCK_STEPS"):source.index("  //: How wide a label is drawn, from")]
    script = ("const askChartTicks = (m) => [0, m]; const askChartTickLabel = String;\n" + body
              + f"\nconst a = askChartAxis({json.dumps(chart)}); console.log(JSON.stringify([a.ticks, a.ticks.map(a.said)]));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def _rows(*values) -> list[dict]:
    return [{"value": v[0], "value2": v[1]} if isinstance(v, tuple) else {"value": v} for v in values]


@node
@pytest.mark.parametrize(
    ("chart", "said"),
    [
        ({"floor": True, "rows": _rows(1.2, 0.9, 0.8, 0.7)}, ["0.6", "0.8", "1", "1.2"]),
        ({"floor": True, "rows": _rows((148, 92), (131, 80))}, ["75", "100", "125", "150"]),
        ({"floor": True, "tick": "clock", "rows": _rows(1990, 1880)}, ["31:00", "32:00", "33:00", "34:00"]),
        ({"floor": True, "tick": "clock", "rows": _rows(3500, 7300)}, ["30:00", "1:00:00", "1:30:00", "2:00:00", "2:30:00"]),
    ],
)
def test_the_axis_runs_round_the_readings(chart, said):
    ticks, words = _axis(chart)
    assert words == said
    values = [v for r in chart["rows"] for v in r.values()]
    assert ticks[0] <= min(values) and ticks[-1] >= max(values)


@node
@pytest.mark.parametrize("rows", [_rows(82, 82, 82), _rows(0, 0, 0), _rows(-3, -1.5, 2), _rows(0.001, 0.002, 0.004), _rows(12000, 15400, 15900)])
def test_a_flat_a_negative_and_a_tiny_series_still_have_an_axis(rows):
    ticks, words = _axis({"floor": True, "rows": rows})
    values = [r["value"] for r in rows]
    assert 2 <= len(ticks) <= 6 and ticks[0] <= min(values) and ticks[-1] >= max(values)
    assert ticks == sorted(set(ticks)) and len(set(words)) == len(words)


@node
def test_a_count_still_starts_from_nought():
    assert _axis({"rows": _rows(3, 9)})[0] == [0, 9]


def test_the_sheet_is_built_from_the_recipes():
    js = frontend_text("kept-numbers.js")
    for needed in ("openSheet({", "kebabMenu(", "sheetRow(", "drawAskChart(", "bare: true", '"sheet-row kept-reading"', "openNoteAtPassage(",
                   "announceSavedNote(", "defer_filing: true", "pushUndo(", 'toastAction(', '"aria-invalid"', "entity-section"):
        assert needed in js, needed
    assert ".style." not in js and "innerHTML" not in js
    css = (ROOT / "frontend" / "css" / "inbox-lazy.css").read_text(encoding="utf-8")
    block = css[css.index(".kept-add {"):css.index("/* The contact book")]
    assert not re.search(r"(?<!599\.98)(?<!\d)\d+px", block.replace("max-width: 599.98px", ""))
    assert "--error" not in js and "success" not in js  # what was written, never whether it is good


def test_it_is_lazy_and_every_way_in_opens_the_one_sheet():
    assert '"/js/kept-numbers.js"' in lazy_modules_source()
    assert '"/js/kept-numbers.js"' not in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert "openKeptNumbers()" in frontend_text("reveal-targets.js")
    assert frontend_text("app-features.js").count('reveal: "kept-numbers"') == 2
    assert "openKeptNumbers(n.key)" in frontend_text("connections.js")
    assert "openKeptNumbers(line.key)" in frontend_text("dash-day.js")
    assert "openKeptNumbers(chart.series)" in frontend_text("ask-chart.js")


def test_the_last_two_days_of_a_line_never_touch():
    """The last day is end-anchored: at 60 units "Dec 20Dec 22" ran together at 390 wide."""
    source = (ROOT / "frontend/js/ask-chart.js").read_text(encoding="utf-8")
    assert "cx - labelled >= 60 && xAt(rows.length - 1) - cx >= 80" in source
