"""Source text: the refit runs in the browser after a worker settle, which no unit test drives; L-graph-46: a Shape change frames the map again once it settles."""
from pathlib import Path

GRAPH_JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph.js"


def test_shape_change_clears_the_fit_unless_the_camera_was_moved():
    js = GRAPH_JS.read_text(encoding="utf-8")
    start = js.index('shape.addEventListener("change"')
    body = js[start : start + 700]
    assert "graphAutoFitDone = false" in body
    assert "userZoomed" in body
    assert body.index("graphAutoFitDone = false") < body.index("renderGraph()")
