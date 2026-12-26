"""Source text: part of this reads the shipped script, whose effect needs a browser this suite does not run; what was measured in the app is below.

L-graph-37: frame time at 2,000 notes under 4x CPU (scratchpad/ui-sweeps/graphframebudget.js).

Measured before: the graph tab did not open (its bundle asked the /js/-only bundle route for d3
and got a 400); with that fixed, hover max 250 to 307 ms (both scene layers painted whole at the
first hover, and every edge walked for the hover's lines), zoom max 450 to 517 ms (the rest layer
repainted whole at each 2x of a wheel zoom). After: hover max 67 to 83, zoom max 117 to 150.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text
from tests._js_scope import canvas_text

JS = canvas_text()
ROOT = Path(__file__).resolve().parent.parent


def _between(text: str, start: str, end: str) -> str:
    a = text.index(start)
    return text[a : text.index(end, a)]


def _node(src: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", src], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_a_vendored_library_never_goes_into_the_bundle_and_runs_first():
    app = app_js_text()
    #: The loader moved to lazy-entries.js as lazyBundleRuns (a vendor file splits a run, L-general-156); the claim is the same.
    start = app.index("function lazyBundleRuns(files) {")
    region = app[start : app.index("\n}\n", app.index("function lazyFiles(", start)) + 3]
    #: Two requests are preloaded before any tag goes in (a bundle runs whole or not at all), so the page stand-in
    #: answers each preload and the calls are read after it; the split and the order are what is checked.
    out = _node(
        "const calls = []; const lazyFileLoads = new Map(); const lazyAssetStamp = () => '';\n"
        "const lazyScript = (f) => (calls.push(f), Promise.resolve(true));\n"
        "const document = { createElement: () => ({ remove() {} }), head: { appendChild: (el) => setImmediate(el.onload) } };\n"
        + region
        + "\nlazyFiles.warm = new Map();  // the Library's warm fetches a script waits on (L-whiteboard-145); none here\n"
        "Promise.all(lazyFiles(['/vendor/d3/d3.min.js', '/js/a.js', '/js/b.js', '/js/c.js', '/js/d.js'])).then(() => console.log(JSON.stringify(calls)));"
    )
    assert out[0] == "/vendor/d3/d3.min.js"
    assert out[1].startswith("/bundle.js?f=a.js,b.js,c.js,d.js&h=")
    assert not [c for c in out if c.startswith("/bundle.js") and "vendor" in c]


def test_a_big_map_is_never_repainted_whole_inside_a_camera_move():
    composed = _between(JS, "function gcDrawComposed(s) {", "const hovering")
    assert 'const big = s.size === "full" && s.nodes.length >= GC_SLICE_NODES' in composed
    assert "if (still && big)" in composed
    assert "still || (!near && !big)" in composed


def test_the_scene_layers_are_warmed_in_bands_once_the_map_rests():
    warm = _between(JS, "function gcLayerBand(", "function gcDrawComposed(s) {")
    assert "GC_SLICE_BANDS" in warm and "setTimeout(next, s.lightHold ? 4 : 32)" in warm
    # a frame painted whole, or a camera move, drops the warm
    assert "s.scene = s.sceneWarm = null" in JS
    for guard in ("t.k === w.t.k", "t.x === w.t.x", "t.y === w.t.y", "gcTokens === w.tokens", "!s.restBuild"):
        assert guard in warm, guard
    # started when a whole frame comes to rest, by the composed draw when it stops moving, and behind a settled map's plain picture
    assert JS.count("gcSceneWarm(s);") == 4
    assert "gcSceneWarm(s);" in _between(JS, "} else if (!moving) {", "return true;")
    # a hover that lands mid-way finishes the bands left before painting a layer whole
    # (the rest layer only where the frame needs no dimmed copy, L-graph-89)
    composed = _between(JS, "function gcDrawComposed(s) {", "s.warmDim = false;")
    assert 'if (!scene && gcWarmFinish(s, "rest")) scene = s.scene;' in composed
    assert '(gcWarmFinish(s) && scene.dim) || gcPaintLayer(s, "dim", scene.spare)' in composed


def test_the_hover_strokes_only_the_lines_of_the_notes_it_lights_in_map_order():
    fn = _between(JS, "function gcOverEdges(s) {", "function gcDrawEdges(f) {")
    fn += "\nconst gcAllLines = (s) => s.edges;"
    out = _node(
        fn
        + "\nconst n = (id) => ({ id });\n"
        "const edges = [{ source: n('a'), target: n('b') }, { source: n('c'), target: n('d') }, { source: 'e', target: 'a' }, { source: n('b'), target: n('c') }];\n"
        "const s = { edges, overCentres: new Map([['a', 1], ['c', 0.5]]), edgeIndex: null };\n"
        "const first = gcOverEdges(s).map((e) => edges.indexOf(e));\n"
        "edges.push({ source: n('a'), target: n('z') });\n"
        "console.log(JSON.stringify({ first, grown: gcOverEdges(s).map((e) => edges.indexOf(e)) }));"
    )
    assert out == {"first": [0, 1, 2, 3], "grown": [0, 1, 2, 3, 4]}
    s2 = _node(
        fn
        + "\nconst edges = [{ source: {id:'a'}, target: {id:'b'} }, { source: {id:'c'}, target: {id:'d'} }];\n"
        "console.log(JSON.stringify(gcOverEdges({ edges, overCentres: new Map([['d', 1]]), edgeIndex: null }).map((e) => edges.indexOf(e))));"
    )
    assert s2 == [1]
    assert "if (over && !s.searchOver) return gcOverEdges(s);" in JS  # `gcEdgeList`, which `gcDrawEdges` walks
    assert "for (const edge of gcEdgeList(f)) {" in JS


def test_a_layer_at_its_own_scale_is_placed_by_an_offset_not_a_source_rectangle():
    #: Measured at 4x CPU on 2,000 notes (1422x801 canvas, 1848x1041 layers): copy 11.5 ms with a
    #: source rectangle, 4.5 ms with `drawImage(layer, -sx, -sy)`; blended at alpha 21.4 against 10.8.
    body = _between(JS, "function gcComposeBase", "//: The hover grows a dot")
    assert "if (r === 1) ctx.drawImage(layer.canvas, -sx, -sy);" in body
    assert "ctx.drawImage(layer.canvas, sx, sy, W / r, H / r, 0, 0, W, H);" in body


def test_a_big_maps_scaled_layer_is_sampled_by_nearest_neighbour_until_it_is_rebuilt():
    #: 11.3 ms of raster against 23.5 for the bilinear copy (4x CPU, 2,000 notes, a 1.05 scale).
    body = _between(JS, "function gcComposeBase", "//: The hover grows a dot")
    assert 'ctx.imageSmoothingEnabled = !(s.size === "full" && s.nodes.length >= GC_NEAREST_NODES);' in body
    assert "ctx.imageSmoothingEnabled = true;" in body
    assert "const GC_NEAREST_NODES = 1000;" in JS


def test_the_over_frame_asks_the_lit_set_before_the_view_tests():
    body = _between(JS, "function gcCollectNodes", "node._lit = over")
    assert body.index("s.overLit.get(node.id)") < body.index("Number.isFinite(node.x)") < body.index("inView(node)")


def test_a_fade_the_frames_cannot_play_is_landed_on_a_big_map():
    #: Hover p95 50 ms at 4x CPU on 2,000 notes: four 45 ms frames of two full-canvas blends each.
    body = _between(JS, "function gcFadeStep", "// --- the draw")
    assert "dt >= 45 && (s.nodes ? s.nodes.length : 0) >= 1000" in body


def test_the_line_hit_grid_is_built_when_the_map_rests_not_by_the_first_pointer_move():
    body = _between(JS, "function gcSceneWarm", "const scene = s.scene || null;")
    assert "s.edgeGridAsked !== s.edges" in body and "gcEdgeGrid(s), 250" in body
    assert "gcEdgeAtWorld, gcEdgeGrid," in (ROOT / "frontend/js/graph-canvas-pointer.js").read_text()


def test_a_big_maps_hover_is_painted_on_its_own_small_layer():
    #: The full-canvas commit and raster were 15 to 28 ms of each hover frame at 4x CPU on 2,000 notes:
    #: the hover goes to a canvas the size of its lit notes' box, and the map's canvas is drawn only when
    #: what it shows (scene, layers, camera, dim, size) has changed.
    body = _between(JS, "function gcDrawComposed", "s.composed = true;")
    assert "const kept = layered && s.baseKeep && key.every((v, i) => v === s.baseKeep[i]);" in body
    assert "if (!kept) gcComposeBase(s, scene, t, layered ? 0 : shown);" in body
    assert "if (!layered || !gcHoverLayerPaint(s, t, scene, shown)) gcDraw(s);" in body
    #: Each ease frame repainted the layer, a 12 to 33 ms commit a frame at 4x (8 with it hidden): a big
    #: map's highlight lands at once, fades in by opacity, and the same highlight is not drawn again.
    assert "if (layered) s.hoverEase = 1;" in body and "layered ? 1 : step" in body
    assert "s.paintFade = layered ? 1 : step;" in body
    paint = _between(JS, "function gcHoverLayerPaint", "function gcComposeBase")
    assert "const box = gcHoverBox(s, t);" in paint and "s.ctx = ctx;" in paint and "s.ctx = main;" in paint
    assert 'gcOverCanvas(s, "hoverLayer", "graph-hover-layer")' in paint
    assert "el.style.opacity = String(s.hoveredId != null ? shown : 1);" in paint
    assert "if (!el.hidden && !s.overBusy && el._key && key.every((v, i) => v === el._key[i])) return true;" in paint
    over = _between(JS, "function gcOverCanvas", "function gcDimLayer")
    assert 'position: "absolute", left: "0", top: "0", pointerEvents: "none"' in over
    #: A dim fade was two full-canvas blends a frame (10.8 ms of raster at 4x): now an opacity.
    dim = _between(JS, "function gcDimLayer", "function gcHoverBox")
    assert "el.style.opacity = String(shown);" in dim and "gcComposeBase(s, scene, t, 1, el.getContext(\"2d\"));" in dim
    #: Every frame not composed (whole, light, a label fade) draws the map's canvas: the layer goes.
    draw = _between(JS, "function gcDraw(s = gcTab)", "s.strokeMoving")
    assert "if (!s.paintMode) gcHoverLayerHide(s);" in draw
    assert "return gcHoverLayerHide(s), gcDrawLight(s);" in draw


def test_pointer_moves_are_read_once_a_frame_and_an_unchanged_hover_draws_nothing():
    #: The steady hover frame at 4x CPU on 2,000 notes ran the hit tests for every move the pointer
    #: reported (up to four a frame): the last move is kept and read once, in the shared frame helper.
    src = (ROOT / "frontend/js/graph-canvas-pointer.js").read_text()
    wire = _between(src, "  function gcWirePointer(s) {", "  //: The pointer's last move")
    hover = _between(src, "  function gcPointerHover(s) {", "  //: A click and a double click")
    assert "requestAnimationFrame" not in wire + hover
    out = _node(
        """
        const frames = []; const afterFrames = (fn, n) => { if (n !== 1) throw 0; frames.push(fn); };
        let draws = 0, hits = 0; const gcRequestDraw = () => { draws++; };
        const node = { id: 7 };
        const gcWorldPoint = (e) => [e.x, 0];
        const gcNodeAtWorld = (x) => { hits++; return x < 100 ? node : null; };
        const gcEdgeAtWorld = () => null, gcPlateAtWorld = () => null, gcPlateTitle = () => "";
        const gcCat = { at: () => null }, gcTess = { titleAt: () => "" }, GC = { gcTooltip: () => "" };
        const gcSetHovered = (s, id) => { s.hoveredId = id; }, gcHoverChanged = () => {};
        const listeners = {};
        const s = { size: "full", hoveredId: null, canvas: { title: "", classList: { toggle() {}, remove() {} },
          addEventListener: (k, fn) => { listeners[k] = fn; } } };
        """
        + wire
        + hover
        + """
        gcWirePointer(s);
        for (const x of [1, 2, 3, 4]) listeners.pointermove({ x });
        const queued = frames.length; frames.shift()();
        const first = { hits, draws, id: s.hoveredId };
        for (const x of [5, 6]) listeners.pointermove({ x });
        frames.shift()();
        const same = { hits, draws };
        listeners.pointermove({ x: 500 }); listeners.pointerleave();
        const stale = frames.length; frames.shift()();
        console.log(JSON.stringify({ queued, first, same, stale, after: { hits, id: s.hoveredId } }));
        """
    )
    assert out["queued"] == 1
    assert out["first"] == {"hits": 1, "draws": 1, "id": 7}
    assert out["same"] == {"hits": 2, "draws": 1}
    assert out["stale"] == 1 and out["after"] == {"hits": 2, "id": None}
