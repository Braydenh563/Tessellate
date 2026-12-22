"""Audit a3: the wheel zoomed out to 5%, where a 40-note map is a 40 px knot
under a pile of labels. Zoom out now stops at half the fitted map."""

from tests._app_js import frontend_text
from tests.test_graph_label_clarity import _function, _run


def test_zoom_out_stops_at_half_the_fitted_map() -> None:
    script = _function(frontend_text("graph-render.js"), "graphZoomFloor") + """
const gcTab = { svg: "s", nodes: [1, 2, 3] };
let extent = [0.05, 5];
const zoom = { scaleExtent: (next) => (next ? ((extent = next), zoom) : extent) };
const out = [1, 0.4, 2.5, 0.06].map((k) => (graphZoomFloor("s", zoom, k), extent[0]));
graphZoomFloor("s", zoom, 1, 2); // a group's fit leaves it
console.log(JSON.stringify([...out, extent[0]]));
"""
    assert _run(script) == [0.5, 0.2, 1, 0.05, 0.05]


def test_every_whole_map_fit_sets_the_floor() -> None:
    assert "graphZoomFloor(svg, zoomBehavior, fit.k, nodes.length)" in frontend_text("graph-render.js")
    assert "graphZoomFloor(svg, zoomBehavior, scale)" in frontend_text("graph-layout.js")
    assert "graphZoomFloor(svg, zoomBehavior, a.scale)" in frontend_text("graph-canvas-pane.js")
    pointer = frontend_text("graph-canvas-pointer.js")
    assert "gcZoomLimits(event.transform.k, event.target.scaleExtent()[0])" in pointer
