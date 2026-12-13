"""Source text: the canvas handlers and the minimap fold are read from graph.js and graph-canvas.js, because a click on a drawn canvas cannot be driven without a browser (the sweeps do that). Trace: a second click on the start (or the end) takes it back, and the minimap folds and is fitted around."""

from __future__ import annotations

from tests._app_js import raw_with_pieces
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GRAPH = raw_with_pieces("graph.js")
CANVAS = raw_with_pieces("graph-canvas.js")
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")

SCRIPT = r"""
const src = process.argv[1];
const run = new Function(`
  let traceFromNode = null, traceToNode = null, graphTrace = null, graphTraceRoutes = [], graphTraceIndex = 0;
  const log = [];
  const renderTraceState = () => log.push("render"), drawTrace = () => {}, applyGraphHighlight = () => {};
  const showTraceMessage = (m) => log.push(m);
  const runTrace = () => log.push("run");
  ${src}
  const a = { id: 1 }, b = { id: "2" };
  const out = {};
  traceFromNode = a; pickTraceEnd({ id: 1 });
  out.startAfterReclick = traceFromNode;
  traceFromNode = a; traceToNode = b; pickTraceEnd({ id: 2 });
  out.endAfterReclick = traceToNode; out.startKept = traceFromNode && traceFromNode.id;
  traceFromNode = null; traceToNode = b; pickTraceEnd({ id: 9 });
  out.newStartWhenOnlyEndKept = traceFromNode && traceFromNode.id;
  return out;
`);
console.log(JSON.stringify(run()));
"""


def _slice() -> str:
    start = GRAPH.index("function pickTraceEnd(")
    end = GRAPH.index("function traceLabel(")
    return GRAPH[start:end]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_second_click_on_either_end_unpicks_it() -> None:
    out = json.loads(subprocess.run(["node", "-e", SCRIPT, _slice()], capture_output=True, text=True, check=True).stdout)
    assert out["startAfterReclick"] is None
    assert out["endAfterReclick"] is None and out["startKept"] == 1
    assert out["newStartWhenOnlyEndKept"] == 9


def test_every_chip_has_its_own_clear_button() -> None:
    body = GRAPH[GRAPH.index("const chip = (node, role, which)") :]
    body = body[: body.index("\n  };")]
    assert "att-chip-x" in body and "unpickTraceEnd(which)" in body


def test_the_fit_reserves_the_minimap_whether_it_is_open_folded_or_faded() -> None:
    block = CANVAS[CANVAS.index("const GC_FIT_OVERLAYS = [") :]
    assert '"#graph-minimap"' in block[: block.index("];")]
    assert "redundant" not in CANVAS[CANVAS.index("function gcFitInsets(") : CANVAS.index("function gcRefitForPanels")]


def test_the_minimap_folds_to_one_remembered_button() -> None:
    assert 'id="graph-minimap-toggle"' in HTML and 'aria-expanded="true"' in HTML
    fold = GRAPH[GRAPH.index("function wireMinimapFold(") :]
    fold = fold[: fold.index("\n}\n")]
    assert "GRAPH_MINIMAP_FOLD_KEY" in fold and "prefs.set" in fold and "aria-expanded" in fold


RENDER = raw_with_pieces("graph-render.js")

ESCAPE_SCRIPT = r"""
const src = process.argv[1];
const run = new Function(`
  let traceFromNode = null, traceToNode = null, traceModeActive = false;
  const log = [];
  const unpickTraceEnd = (w) => { log.push("unpick " + w); if (w === "from") traceFromNode = null; else traceToNode = null; };
  const announce = (m) => log.push(m);
  ${src}
  const out = {};
  out.idle = traceEscape();
  traceModeActive = true; out.noEnds = traceEscape();
  traceFromNode = { id: 1 }; out.startOnly = traceEscape(); out.startGone = traceFromNode === null;
  traceFromNode = { id: 1 }; traceToNode = { id: 2 }; out.both = traceEscape(); out.startKept = traceFromNode !== null;
  out.log = log;
  return out;
`);
console.log(JSON.stringify(run()));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_escape_takes_back_the_last_picked_end_while_tracing() -> None:
    """The start has no other way out from the keyboard (L-graph-25): Escape unpicks the end, then the start."""
    trace = raw_with_pieces("graph-trace.js")
    body = trace[trace.index("function traceEscape(") :]
    body = body[: body.index("\n}\n") + 3]
    out = json.loads(subprocess.run(["node", "-e", ESCAPE_SCRIPT, body], capture_output=True, text=True, check=True).stdout)
    assert out["idle"] is False and out["noEnds"] is False
    assert out["startOnly"] is True and out["startGone"] is True
    assert out["both"] is True and out["startKept"] is True
    assert out["log"][0] == "unpick from" and "unpick to" in out["log"]


def test_the_map_keys_pick_and_unpick_a_trace_end_like_a_click() -> None:
    enter = RENDER[RENDER.index('if (event.key === "Enter" || event.key === " ") {') :]
    enter = enter[: enter.index("openGraphPopup(")]
    assert "traceModeActive" in enter and "pickTraceEnd(current)" in enter
    first = RENDER.index("if (traceEscape()) {")
    assert first < RENDER.index("box.blur();", first)
