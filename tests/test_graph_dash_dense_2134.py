"""Source text: the raster cost and the busy line need a canvas; the numbers are in HISTORY. L-graph-2134: a bucket of too many dashes is stroked solid; a layout switch says it is working.

Profiled at 2,000 notes in Radial: one dashed filing stroke cost 270 ms in each of 17 scene
bands (4.6 s of a 5.4 s switch), because the raster expands every dash and a band's clip does not
shorten that. Measured in the app (scratchpad/ui-sweeps/graphlayoutswitch.js): see HISTORY.
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from tests._app_js import app_js_text
from tests._js_scope import canvas_text

JS = canvas_text()


def _fn(name: str) -> str:
    a = JS.index(f"function {name}(")
    return JS[a : JS.index("\n}\n", a) + 2]


def _plan(dash: str, on_screen: int) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = f"const GC_DASH_MAX = {JS.split('const GC_DASH_MAX = ')[1].split(';')[0]};\n{_fn('gcDashPlan')}\nconsole.log(JSON.stringify(gcDashPlan({dash}, {on_screen})));"
    out = subprocess.run([node, "-e", src], capture_output=True, text=True, timeout=30, check=True)
    import json

    return json.loads(out.stdout)


def test_a_short_dashed_bucket_keeps_its_dashes():
    assert _plan("[3, 3]", 6000) == {"dash": [3, 3], "cover": 1}


def test_a_long_dashed_bucket_goes_solid_at_the_dashs_own_coverage():
    assert _plan("[3, 3]", 600000) == {"dash": None, "cover": 0.5}
    assert _plan("[7, 4]", 600000)["cover"] == pytest.approx(7 / 11)


def test_a_line_that_is_not_dashed_is_untouched():
    assert _plan("null", 10**9) == {"dash": None, "cover": 1}


def test_the_edge_pass_uses_the_plan_for_both_strokes_and_measures_the_lines():
    draw = JS[JS.index("function gcDrawEdges(f) {") :]
    assert "const plan = gcDashPlan(style.dash, bucket.len * k);" in draw
    assert "alpha *= plan.cover;" in draw
    assert draw.count("!!plan.dash") == 2 and "!!style.dash" not in draw.split("const strokeBucket")[1].split("for (const bucket of simBuckets")[0]
    assert "bucket.len +=" in draw


def test_the_layout_switch_sets_the_busy_line_before_its_work_and_holds_it():
    nav = app_js_text()
    handler = nav[nav.index('$("graph-layout").addEventListener("change"') :]
    handler = handler[: handler.index("\n  });")]
    assert "await (window.renderGraphCanvas?.held || renderGraph)();" in handler
    render = canvas_text()
    # With the map's code since the busy line is the map's own region (test_spinner_recipe.py), not in the boot scripts.
    held = render[render.index("renderGraphCanvas.held = async () => {") :].split("\n};")[0]
    assert held.index('stats.setAttribute("aria-busy", "true")') < held.index("await renderGraph()") < held.index("finally")
    assert held.index("finally") < held.index("delete stats.dataset.layoutBusy") < held.index("gcStatsIdle(stats)")
    assert "!stats.dataset.layoutBusy" in render and "gcStatsIdle(stats)" in render
