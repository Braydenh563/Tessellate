"""Source text: the leftover layer is a DOM fact measured by a sweep (4 buttons to 0); this pins the call that removes it.

L-whiteboard-135: opening a whiteboard after a mind map takes the map's
mid-line `+` layer down with its lines, so no invisible button stays tabbable."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_board_that_is_not_a_map_drops_the_plus_layer_with_the_lines():
    js = frontend_text("whiteboard-map-edges.js")
    branch = js[js.index("function wbRenderMapEdges(") :]
    branch = branch[branch.index('zoomGroup.querySelector(".wb-map-edges")') :]
    not_map = branch[branch.index("if (!wbIsMap()) {") :][: branch[branch.index("if (!wbIsMap()) {") :].index("}")]
    assert "group?.remove();" in not_map and "wbRenderMapEdgePluses([], null);" in not_map
    pluses = frontend_text("whiteboard-map-link.js")
    body = pluses[pluses.index("function wbRenderMapEdgePluses(") :][:400]
    assert body.index("if (!wbIsMap()) {") < body.index("layer?.remove();") < body.index("if (!layer) {")
