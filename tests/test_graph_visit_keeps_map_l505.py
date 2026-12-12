"""Source text: the wiring (tab show, `renderGraph`, the stored key) has no browser here; the decision and the keep run in node.

L-general-505: a warm visit to the Graph tab keeps a settled map instead of laying it out again.

Measured at 4x CPU on 202 notes: every visit refetched `/graph?slim=1`, rebuilt every node and restarted the
worker, whose first tick framed the map at k 0.596 before it glided back to 0.630 (a camera hop), and the canvas
composed 9 times in the second after the tab showed. When the read comes back byte-identical, the controls are
as they were and the layout is at rest, the visit now only re-reads the size and tokens, frames the map if the
reader had zoomed, and draws once. These tests pin the decision (`gcVisitHolds`), the keep (`gcKeepVisit`) and
the wiring, with no clock.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import canvas_text

ROOT = Path(__file__).resolve().parent.parent
CANVAS = canvas_text()


def _fn(name: str) -> str:
    found = re.search(rf"^function {name}\(.*?^\}}", CANVAS, re.S | re.M)
    assert found, name
    return found.group(0)


def _run(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return run.stdout.strip()


def _holds(**over: object) -> str:
    state = {"visitKey": "'k'", "settledSig": "'a'", "layoutSig": "'a'", "layoutRunning": "false", "tree": "null", "nodes": "[{}]"}
    state.update({k: str(v) for k, v in over.items()})
    obj = ", ".join(f"{k}: {v}" for k, v in state.items())
    return _run(
        "const graphGroups = () => [];\n" + _fn("gcVisitHolds") + f"\nconsole.log(gcVisitHolds({{ {obj} }}, 'k'));"
    )


def test_a_settled_map_with_the_same_read_is_held() -> None:
    assert _holds() == "true"


@pytest.mark.parametrize(
    "over",
    [
        {"visitKey": "'other'"},
        {"settledSig": "null"},
        {"settledSig": "'b'"},
        {"layoutRunning": "true"},
        {"tree": "{}"},
        {"nodes": "[]"},
    ],
)
def test_any_change_or_unrest_lays_the_map_out_as_before(over: dict) -> None:
    assert _holds(**over) == "false"


def test_a_saved_search_group_always_renders_in_full() -> None:
    script = (
        "const graphGroups = () => [{}];\n"
        + _fn("gcVisitHolds")
        + "\nconsole.log(gcVisitHolds({ visitKey: 'k', settledSig: 'a', layoutSig: 'a', layoutRunning: false, tree: null, nodes: [{}] }, 'k'));"
    )
    assert _run(script) == "false"


def _keep(reframe: str, zoomed: str, resized: str = "false") -> list[str]:
    script = (
        "const log = [];\n"
        "const gcReadTokens = () => log.push('tokens'); const gcResize = () => { log.push('resize'); return " + resized + "; };\n"
        "const gcSetAutoFitDone = (s, v) => log.push('autofit ' + v); const gcRequestDraw = () => log.push('draw');\n"
        "const fitGraphToView = () => log.push('fit');\n"
        + _fn("gcKeepVisit")
        + f"\ngcKeepVisit({{ userZoomed: {zoomed}, svg: {{}}, zoom: {{}}, nodes: [{{}}], dims: {{ w: 1, h: 1 }} }}, {reframe});"
        + "\nconsole.log(log.join(','));"
    )
    return _run(script).split(",")


def test_the_keep_draws_only_when_the_box_or_the_camera_moved() -> None:
    assert _keep("true", "false") == ["tokens", "resize", "autofit true"]
    assert _keep("true", "true") == ["tokens", "resize", "autofit true", "fit", "draw"]
    assert _keep("false", "false", "true") == ["tokens", "resize", "draw"]
    assert _keep("false", "true") == ["tokens", "resize"]


def test_only_the_tab_show_asks_for_the_keep_and_the_key_is_stored_when_a_render_finishes() -> None:
    nav = (ROOT / "frontend/js/navigation-tabs.js").read_text(encoding="utf-8")
    assert "drawing = renderGraph({ visit: true });" in nav
    render = (ROOT / "frontend/js/graph-render.js").read_text(encoding="utf-8")
    assert "async function renderGraph(opts)" in render and "renderGraphCanvas(undefined, opts)" in render
    body = CANVAS[CANVAS.index("async function renderGraphCanvas("):]
    assert "if (opts.visit && gcVisitHolds(s, visitKey)) return gcKeepVisit(s, reframe);" in body
    assert body.index("s.visitKey = null;") < body.index("s.visitKey = visitKey;")
