"""Source text: a tree is framed by its measured names, not a fixed pad (L-graph-1800).

Measured in the app (53 notes, tree): the column's centre sat 36 px (5%) right of the free area's centre
at 1280x800 and 54 px (2.1%) at 2560x1440 with the old 200 px pad; after, 7 and 8 px left."""
from tests._app_js import frontend_text


def test_frametree_pads_by_the_widest_drawn_name():
    body = frontend_text("graph-layout.js").split("function frameTree(", 1)[1]
    assert "GraphCanvasKit.gcTreeNameWidth(gcTab)" in body
    assert "(width - 20 - over) / spanX" in body
    assert "(width - over) / 2 - (scale" in body


def test_only_a_plain_tree_measures_names():
    pane = frontend_text("graph-canvas-pane.js").split("function gcTreeNameWidth(", 1)[1][:700]
    assert "s.tree.map || s.tree.radial || s.tree.arc" in pane
    assert "gcLabelWidth(gcLabelText(n, at)" in pane
