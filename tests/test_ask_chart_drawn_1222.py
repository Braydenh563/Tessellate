"""A chart sent with an Ask answer is drawn (chat hunt, 2026-12-22).

"What tags do I use?" sends one, and the handler threw: it named a variable that lives in another function.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_streamed_chart_reaches_the_box():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "ask-compose.js").read_text(encoding="utf-8")
    handler = re.search(r"onChart: (\(event\) => .*?\n        \}\)),\n", js, re.S).group(1)
    script = f"""const drawn = [], shown = [], host = {{ dataset: {{}}, classList: {{ remove: (name) => shown.push(name) }} }};
const $ = (id) => (id === "ask-chart" ? host : null), ensureModule = async () => true, drawAskChart = (box, chart) => drawn.push([box === host, chart]);
Promise.resolve(({handler})({{ chart: {{ by: "tag" }} }})).then(() => console.log(JSON.stringify([drawn, shown, host.dataset])));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    assert json.loads(done.stdout) == [[[True, {"by": "tag", "statsDoor": True}]], ["hidden"], {"streamed": "1"}]
