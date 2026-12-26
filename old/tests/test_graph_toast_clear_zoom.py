"""Source text: toastLift resets the toast box's bottom on every toast, so the graph's lift has to ride inside it.

L-graph-34 (deep audit 2026-12-06 graph #2): `toastLift` (status.js) ran
`box.style.removeProperty("bottom")` on each toast and undid the graph's
`initGraphToastClearance`, so every toast on the Graph tab sat on the zoom
buttons (1440: toast y 806 to 855 over Zoom in and Zoom out; 390: 3 of 4
buttons). The surface now registers its write on the box, and `toastLift`
runs it right after the reset, so one function places the box.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces

NODE = shutil.which("node")


def test_the_graph_registers_its_lift_with_toast_lift():
    js = with_pieces("graph.js")
    body = js[js.index("function initGraphToastClearance()") :]
    body = body[: body.index("\n}\n")]
    assert "box._keepClear = write" in body


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_toast_lift_runs_the_surface_write_after_its_reset():
    src = frontend_text("status.js")
    start = src.index("function toastLift(")
    body = src[start : src.index("\n}\n", start)] + "\n}"
    script = (
        "const $ = () => box; const innerWidth = 1440; const innerHeight = 900;"
        "const order = []; const box = { children: [{}], style: { removeProperty: () => order.push('reset'), setProperty() {} },"
        " _keepClear: () => order.push('graph') };"
        "const document = { querySelector: () => null };\n"
        + body
        + "\ntoastLift(); console.log(JSON.stringify(order));"
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["reset", "graph"]
