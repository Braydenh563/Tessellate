"""Source text: the frame rules run in node, but the resize wiring needs a browser's layout this suite does not run, so it is read as text; what was measured in the app is below.

Lane GR: graph-canvas lag (L-graph-88, 89, 90, L-general-543).

- L-graph-88: a label frame asked for its next frame as an outside request, so
  `gcRequestDraw` zeroed `selfFrames` every frame and the 300-frame bound never
  held; and a pointer event that did not move redrew the shown card's frame.
- L-graph-89 and L-general-543: the dock token and the canvas observer were
  ResizeObservers of their own, run after the shared resize phase's writes, so
  each read paid a layout (4x CPU, 1440 to 720 in 20 steps on 500 notes: 425
  and 105 ms forced). They are jobs in the one phase now; and a hover landing
  in a warm finishes the rest layer alone, not both layers' 16 bands.
- L-graph-90: a frame asked for before Graph was left drew on the hidden tab,
  and the warm kept painting bands there.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import canvas_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CANVAS = canvas_text()
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    found = re.search(rf"^function {name}\(.*?^\}}", CANVAS, re.S | re.M)
    assert found, name
    return found.group(0)


def _node(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    return json.loads(out)


@needs_node
def test_a_label_fade_that_never_lands_stops_at_the_bound():
    frame = re.search(r"^gcDrawLabels\.frame = function .*?^\};", CANVAS, re.S | re.M).group(0)
    script = "\n".join(
        [
            "const d3 = { zoomIdentity: { k: 1, x: 0, y: 0 } };",
            "const gcTokens = {};",
            "const gcSceneWarm = () => {};",
            "let asked = 0;",
            # The real request's first lines: an outside request starts the count again.
            "const gcRequestDraw = (s) => { if (!s.drawAsking) s.selfFrames = 0; asked += 1; };",
            "gcRequestDraw.selfCap = 300;",
            "const gcFadeStep = () => 0;",
            "const gcStill = () => false;",
            "const gcDrawLabels = () => true;",  # a fade that never lands
            frame,
            "const canvas = {};",
            "const s = { canvas, ctx: { canvas, setTransform() {}, save() {}, restore() {}, translate() {}, scale() {}, drawImage() {} },",
            "  dims: { w: 100, h: 80 }, dpr: 1, transform: { k: 1, x: 0, y: 0 }, timing: { frames: 0, lastFrame: 0 },",
            "  labelFrame: { base: {}, placed: [], k: 1, x: 0, y: 0, w: 100, h: 80, dpr: 1, tokens: gcTokens } };",
            "let frames = 0;",
            "while (frames < 1000 && gcDrawLabels.frame(s)) frames += 1;",
            "process.stdout.write(JSON.stringify({ frames, asked }));",
        ]
    )
    out = _node(script)
    assert out["frames"] < 300, out


def test_a_pointer_event_that_did_not_move_asks_no_card_frame():
    src = (JS / "graph-canvas-card.js").read_text(encoding="utf-8")
    move = src[src.index('box.addEventListener("pointermove"') :]
    move = move[: move.index("});")]
    assert "event.clientX === s._ptr[0] && event.clientY === s._ptr[1]" in move
    assert move.index("return;", move.index("s._ptr[1]")) < move.index("gcRequestDraw(s, true)")


@needs_node
def test_a_frame_asked_for_before_graph_was_left_does_not_draw():
    script = "\n".join(
        [
            "let frames = [];",
            "const requestAnimationFrame = (cb) => frames.push(cb);",
            "let hidden = false;",
            "const document = { getElementById: () => ({ classList: { contains: () => hidden } }) };",
            "let drawn = 0;",
            "const gcDraw = () => { drawn += 1; };",
            "const gcNoteDrawCost = () => {};",
            "const graphMinimapFrame = () => {};",
            "const gcTab = null;",
            _fn("gcTabHidden"),
            "const gcUnframed = () => false;",
            _fn("gcRequestDraw"),
            "const s = { size: 'full', ctx: {}, canvas: {} };",
            "gcRequestDraw(s);",
            "hidden = true;",  # the tab press lands before the frame
            "frames.splice(0).forEach((cb) => cb(0));",
            "hidden = false;",
            "gcRequestDraw(s);",
            "frames.splice(0).forEach((cb) => cb(0));",
            "process.stdout.write(JSON.stringify({ drawn, queued: s.drawQueued }));",
        ]
    )
    out = _node(script)
    assert out == {"drawn": 1, "queued": False}


def test_the_warm_stops_on_a_hidden_tab():
    current = _fn("gcWarmCurrent")
    assert "!gcTabHidden(s)" in current


@needs_node
def test_a_hover_in_a_warm_finishes_the_rest_layer_alone():
    script = "\n".join(
        [
            "const d3 = { zoomIdentity: { k: 1, x: 0, y: 0 } };",
            "const gcTokens = {};",
            "const gcTabHidden = () => false;",
            "const GC_SLICE_BANDS = 8;",
            "let bands = 0;",
            "function gcLayerBand(s, b, mode) { bands += 1; b.canvas = b.canvas || { mode }; return ++b.i >= GC_SLICE_BANDS; }",
            _fn("gcWarmCurrent"),
            _fn("gcWarmStep"),
            _fn("gcWarmFinish"),
            "const t = { k: 1, x: 0, y: 0 };",
            "const s = { transform: t, dims: { w: 10, h: 10 }, dpr: 1, scene: null };",
            "s.sceneWarm = { t, w: 10, h: 10, dpr: 1, tokens: gcTokens, scene: null, rest: null, mode: 'rest', b: { i: 3, canvas: null, pad: null } };",
            "const warm = s.sceneWarm;",
            "const got = gcWarmFinish(s, 'rest');",
            "const rest = bands;",
            "const keeps = s.sceneWarm === warm && gcWarmCurrent(s, warm);",
            "const dimBefore = Boolean(s.scene && s.scene.dim);",
            "const all = gcWarmFinish(s);",
            "process.stdout.write(JSON.stringify({ got, rest, keeps, dimBefore, all, dim: Boolean(s.scene.dim), total: bands }));",
        ]
    )
    out = _node(script)
    # Five rest bands were left; the dim layer is the warm's to paint later, in its own bands.
    assert out == {"got": True, "rest": 5, "keeps": True, "dimBefore": False, "all": True, "dim": True, "total": 13}


def test_the_graph_rides_the_one_resize_phase():
    minimap = (JS / "graph-minimap.js").read_text(encoding="utf-8")
    canvas = (JS / "graph-canvas.js").read_text(encoding="utf-8")
    assert "new ResizeObserver(" not in minimap
    assert "new ResizeObserver(" not in canvas
    dock = minimap[minimap.index("function initGraphDockHeightToken") : minimap.index("function graphRailOffset")]
    assert "observeSize(dock, " in dock
    # A token is written only when its value moved: an equal write still dirties the card's style.
    assert "!== card._dockH" in dock
    ensure = _fn("gcEnsureCanvas")
    assert "observeSize(box, s.sizeJob)" in ensure
    # The fit's boxes are read in the phase's read half, before the canvas is resized.
    assert "s.fitRead = gcFitRead(s" in ensure
    insets = _fn("gcFitInsets")
    assert "s.fitRead" in insets


def test_a_halo_is_card_coloured_after_a_leader_line() -> None:
    """Backgrounds off: `gcDrawLead` sets the muted stroke, so a halo colour set once before the loop
    turned every later name's outline grey (the owner, 2026-12-13: hard to read). Set per name, after the
    leaders and plates of its group (`gcDrawPlates`, L-graph-2702)."""
    src = (ROOT / "frontend" / "js" / "graph-canvas-overlays.js").read_text(encoding="utf-8")
    loop = src[src.index("for (const list of [leaving, draws])") :]
    loop = loop[: loop.index("ctx.globalAlpha = 1;")]
    halo = loop[loop.index("if (!plates) {") :]
    assert halo.index("ctx.strokeStyle = GC.s.gcTokens.card") < halo.index("say(text, x, y, true)")
    assert loop.index("gcDrawPlates(") < loop.index("ctx.strokeStyle = GC.s.gcTokens.card")
