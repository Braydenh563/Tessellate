"""Source text: the call order inside graph.js `fit` (a minimap paint queued before the camera moves) is not observable from a unit run, so this reads the function body. A fit repaints the minimap, so its viewport rectangle is not measured against stale note positions."""
from pathlib import Path

GRAPH = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph.js"


def test_fit_queues_a_minimap_paint_before_it_moves_the_camera():
    from tests._app_js import raw_with_pieces

    text = raw_with_pieces("graph.js")  # fitGraphToView is in graph-render.js now
    body = text.split("function fitGraphToView(", 1)[1].split("\n}\n", 1)[0]
    assert "graphMinimapQueuePaint();" in body
    assert body.index("graphMinimapQueuePaint();") < body.index("frameTree(")
