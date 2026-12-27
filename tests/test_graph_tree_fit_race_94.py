"""Source text: a tree-kind layout is not refitted by what the last layout left pending (L-graph-94).

Measured in the app (1280x800, 40 notes, force -> Tessellation, 14 to 12 runs each): the map ended at
k 1.23 or 0.83, cells cut under the toolbar and the minimap, in about 1 run in 4; a balance still
waiting from the force layout measured the old dots. After: 1 run in 14 ends off 0.74."""
from tests._app_js import frontend_text


def test_frametree_drops_a_pending_balance_first():
    layout = frontend_text("graph-layout.js")
    body = layout[layout.index("function frameTree(") :]
    assert body.index("gcTab.fitCheck = 0;") < body.index("gcFrameArc(") < body.index("gcFitInsets(")


def test_the_balance_measures_where_tree_dots_are_going():
    motion = frontend_text("graph-canvas-motion.js")
    assert "s.tree && node._toX !== undefined" in motion


def test_a_force_run_that_outlived_the_switch_does_not_refit_a_tree():
    worker = frontend_text("graph-canvas-worker.js")
    assert "!s.intro && !s.tree" in worker
    assert "if (s.tree) return;" in worker.split("function gcFitAtEnd(s) {", 1)[1][:200]
