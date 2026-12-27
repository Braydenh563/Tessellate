"""Source text: the fit is canvas maths over a laid-out graph, measured in the browser; the source pins the densest-window call. L-graph-52: on a phone a crowded map is framed on its densest window, and says so.

Measured on 500 notes at 390x844 touch: the whole-map fit stopped at k 0.29 (median dot 2.5 px, all
500 notes in view); the densest-window fit gives k 0.78, median dot 3.9 px, 310 in view."""

from pathlib import Path

from tests._app_js import frontend_text

JS = Path("frontend/js/graph-render.js").read_text()
MOTION = Path("frontend/js/graph-canvas-motion.js").read_text()


def test_the_crowd_fit_is_coarse_pointer_only_and_whole_map_only():
    block = JS[JS.index("const crowd = "):JS.index("if (part) fit =")]
    assert "(pointer: coarse)" in block
    assert "const all = tab && nodes.length === gcTab.nodes.length;" in JS and "crowd = all" in block
    assert "GRAPH_PART_MIN" in block


def test_it_says_it_shows_part_of_the_map():
    #: One place says it, for the force map and a tree alike (`gcSayPart`), and takes it down when a fit shows all.
    pane = frontend_text("graph-canvas-pane.js").split("function gcSayPart(", 1)[1].split("\n  }\n", 1)[0]
    assert 'toast("Showing part of the map.' in pane and "dismissToast(said)" in pane
    assert "gcSayPart(Boolean(part))" in JS and "gcSayPart(tall && !radial && !whole)" in frontend_text("graph-layout.js")


def test_the_label_balance_does_not_undo_a_part_fit():
    block = MOTION[MOTION.index("function gcBalanceFit"):]
    assert "s.fitPart" in block.split("const t = s.transform")[0]
