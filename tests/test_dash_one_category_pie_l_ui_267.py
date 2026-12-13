"""Source text: the dashboard keeps one widget for notes per category
(L-ui-modernisation-267; replaces L-ui-modernisation-68's own donut test).

Two widgets drew the same pie after a merge: Category mix (on the chart
recipe, `drawAskChart` kind "pie", category colours, a slice opens its notes)
and an opt-in "Notes by category" donut. Category mix stays; a saved layout
that showed the donut shows Category mix instead, so nobody's dashboard loses
its pie.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def test_one_category_pie_widget():
    source = frontend_text("dashboard.js")
    assert 'mix: { title: "ph:chart-pie Category mix"' in source
    assert "pie: {" not in source and '"pie"' not in source.split("const DASH_OPT_IN")[1].split("\n")[0]
    assert "renderCategoriesWidget.pie" not in frontend_text("dashboard-activity.js")
    assert "pie:" not in frontend_text("dashboard-widgets.js").split("mix:")[1].split("\n")[0]


def _function(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    depth, i = 0, src.index("{", start)
    while True:
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        i += 1
        if depth == 0:
            return src[start:i]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    ("saved", "mix_shown"),
    [
        ({"order": ["mix", "pie"], "hidden": ["mix"]}, True),
        ({"order": ["mix", "pie"], "hidden": ["mix", "pie"]}, False),
        ({"order": ["pie", "mix"], "hidden": []}, True),
    ],
)
def test_a_saved_donut_becomes_category_mix(saved, mix_shown):
    fn = _function(frontend_text("dashboard.js"), "dashLayout")
    script = (
        "const DASH_WIDGETS = {mix: {}, categories: {}};\nconst DASH_DEFAULT_SHOWN = [];\nconst DASH_DEFAULT_WIDE = [];\n"
        "const DASH_OPT_IN = [];\n"
        f"let prefsCache = {{dashboard_layout: {json.dumps(saved)}}};\n{fn}\n"
        "process.stdout.write(JSON.stringify(dashLayout()));"
    )
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out["order"].count("mix") == 1 and "pie" not in out["order"]
    assert "pie" not in out["hidden"]
    assert ("mix" not in out["hidden"]) is mix_shown
