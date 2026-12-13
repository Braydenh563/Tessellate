"""Source text: the Arc layout opens no smaller than the mind map's readable
zoom (L770, owner decided 2026-11-12). Measured at 1024x768 with 52 notes:
framed whole it opened at 0.26; with the floor, 0.45, the baseline at y 490 of
a 661px canvas and the line centred (-167 to 1164).

Lane AF (2026-12-13): the floor is a screen step, not a zoom (a fixed 0.45 lifted a readable fit at
Spread 100 past the canvas); the step was 26px (0.45 of `ARC_FIT.step`), 22px since L-graph-87.
The fit is `arcFrame`; `tests/test_graph_arc_fit_af.py` measures it."""

from tests._app_js import raw_with_pieces
import re

SRC = raw_with_pieces("graph.js")


def _frame_tree():
    start = SRC.index("function arcFrame(")
    return SRC[start : SRC.index("\n}\n", start)]


def test_an_arc_has_the_mind_maps_floor():
    body = _frame_tree()
    assert "const floor = Math.min(1, (vertical ? ARC_FIT.minBeside : ARC_FIT.minStep) / step);" in body
    assert re.search(r"const ARC_FIT = \{ minStep: 22,", SRC)  # L-graph-87: was 26 (0.45 x step 58)
    assert "const scale = Math.max(lowest, Math.min(1, fit));" in body  # never magnified


def test_an_arc_too_long_for_the_view_is_centred():
    #: Intent moved 2026-12-13 (L-graph-85): centred on its densest stretch, which for an evenly spaced
    #: line is its middle (`tests/test_arc_fit_whole_1213.py` runs the helper).
    body = _frame_tree()
    assert ": (lo + hi) / 2;" in body
    assert "const alongT = room / 2 - scale * dense;" in body
