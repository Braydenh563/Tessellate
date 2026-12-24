"""INBOX 1319: the Statistics charts answer the pointer and the keyboard.

The pure parts of the Ask chart recipe (tooltip words, arrow-key stepping, the
drawn width) are run in node; the wiring is checked in the source, and the
measured side (hover, focus, click) is `scratchpad/ui-sweeps/stats1319.js`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.ai import stats_period
from tests import _js_scope

ROOT = Path(__file__).resolve().parent.parent
CHART = _js_scope.unwrapped((ROOT / "frontend" / "js" / "ask-chart.js").read_text(encoding="utf-8"))
#: statistics.js is one closure now (ranked row 37a); these tests slice or run its private functions, so they read it as it was before it was wrapped (`_js_scope.unwrapped`): same code, same assertions.
STATS = _js_scope.unwrapped((ROOT / "frontend" / "js" / "statistics.js").read_text(encoding="utf-8"))
CSS = (ROOT / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start) + 2]


def _node(prelude: str, expr: str):
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    done = subprocess.run(
        [node, "-e", f"{prelude}\nprocess.stdout.write(JSON.stringify({expr}));"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_tooltip_says_the_period_and_the_exact_value():
    prelude = _fn(CHART, "askChartTipText")
    got = _node(
        prelude,
        """[
          askChartTipText({by: "month"}, {label: "2026-03", value: 12}),
          askChartTipText({by: "month"}, {label: "2026-03", value: 1}),
          askChartTipText({by: "feature", unit: ["use", "uses"]}, {label: "Notes tab", value: 1234}),
          askChartTipText({by: "day"}, {label: "2026-10-05", value: 0}),
        ]""",
    )
    assert got[0].startswith("March 2026") and got[0].endswith(": 12 notes")
    assert got[1].endswith(": 1 note")
    assert got[2] == "Notes tab: 1,234 uses"
    assert "5 October 2026" in got[3] or "October 5, 2026" in got[3]
    assert got[3].endswith(": 0 notes")


def test_arrow_keys_walk_the_points_and_stop_at_the_ends():
    prelude = _fn(CHART, "askChartStep")
    got = _node(
        prelude,
        """[
          askChartStep(2, "ArrowRight", 5), askChartStep(2, "ArrowLeft", 5),
          askChartStep(4, "ArrowRight", 5), askChartStep(0, "ArrowLeft", 5),
          askChartStep(2, "Home", 5), askChartStep(2, "End", 5), askChartStep(2, "x", 5),
        ]""",
    )
    assert got == [3, 1, 4, 0, 0, 4, 2]


def test_the_drawn_width_follows_the_card_within_bounds():
    prelude = "const ASK_CHART_W = 640;" + _fn(CHART, "askChartWidth")
    assert _node(prelude, "[askChartWidth(0), askChartWidth(100), askChartWidth(1000), askChartWidth(5000)]") == [640, 320, 1000, 1400]


def test_the_chart_marks_are_focusable_and_act_on_click():
    svg = _fn(CHART, "askChartSvg")
    assert "tabindex" in svg and "ask-chart-pt" in svg and "ask-chart-hit" in svg
    wire = _fn(CHART, "askChartWire")
    # The redraw on resize moved to `askChartFollow`, which the wiring calls.
    assert "askChartFollow(host, chart" in wire and "ResizeObserver" in _fn(CHART, "askChartFollow")
    assert "onPick" in wire and "ask-chart-tip" in wire and "askChartStep" in wire
    assert "askChartWire(host, chart)" in _fn(CHART, "drawAskChart")
    assert "ArrowRight" in CHART
    # Every chart is wired now (the owner, 2026-11-12, could not read a value
    # off a Chat chart), so `drawAskChart` turns it on; the svg still reads it.
    assert "chart.interactive" in svg and "interactive: true" in _fn(CHART, "drawAskChart")


def test_the_statistics_page_opts_in_and_styles_the_tooltip():
    """`drawAskChart` makes every chart answer the pointer; the page's own say what a press opens."""
    chart = _fn(STATS, "statsChart")
    assert "onPick: picked" in chart and "const picked = (row) => open(row.opens || { ...chart.opens, from: row.label, to: row.label });" in chart
    assert ".stats-chart" in CSS
    # The marks' and tooltip's rules serve every chart, so they are in the boot sheet.
    boot = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    for selector in (".ask-chart-tip", ".ask-chart-pt:focus-visible"):
        assert selector in boot


def test_a_click_acts_and_the_card_closes_first():
    go = _fn(STATS, "statsGo")
    assert go.index("statsCard.close") < go.index("await go()")
    assert "switchTab" in _fn(STATS, "statsOpenFeature")


def test_every_count_is_a_button_that_asks_for_what_it_counted():
    """Intent moved (owner, 2026-12-22: "every figure and every bar opens exactly the things it counts"): a tile opened
    a tab, and the growth chart alone had a range. Each now carries `opens`, and one period is for the whole page. The
    counts themselves are held against their lists in test_stats_page_1222.py."""
    tile = _fn(STATS, "statsTile")
    assert '"button"' in tile and "statsGo(go)" in tile
    assert 'el("button", "stats-figure")' in _fn(STATS, "statsFigure") and "open(figure.opens)" in _fn(STATS, "statsFigure")
    assert "open(row.opens)" in _fn(STATS, "statsBars")
    assert "/statistics/items?" in _fn(STATS, "statsShowList")
    assert 'select.id = "stats-period"' in _fn(STATS, "statsPeriodBar")
    assert all(f'["{key}", ' in STATS for key in stats_period.KEYS)


def test_the_page_and_the_week_card_draw_one_headline():
    for drawn in ("statsPaint", "renderWeekWidget"):
        assert "statsFigures(data.headline" in _fn(STATS, drawn)
