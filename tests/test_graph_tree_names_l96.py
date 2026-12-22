"""L-graph-96 (the owner, 2026-12-16: the tree "looks really messy with a bunch of lines at the top
and bottom at first"). Reproduced at 60 notes, 1440x900, tree as the opening layout: the tree is
taller than the map, so rows run under the toolbar and the legend; a well-linked note whose place
beside its dot was under one of them had its name set out on a leader into the open map, and the
names it took pushed the visible rows' names out on leaders too (11 leaders, names piled at both
edges). A tree's name has one place, beside its dot, which its row spacing is built round: one
that cannot sit there waits for the scroll that brings its row into view. The placement is run in
node; the wiring is source text. The last test here asserted that a web still led a landmark out; the
leaders are gone everywhere since 2026-12-22 (tests/test_graph_label_leaders.py).
"""
import json

from tests.test_graph_label_clarity import PLACE, _box, _run
from tests.test_graph_label_leaders import NEAR


def _place(item: dict) -> list:
    discs = [{"id": 1, "x": 0, "y": 0, "r": 5}, {"id": 2, "x": 0, "y": 40, "r": 5}]
    call = f"gcPlaceLabels({json.dumps([item])}, {json.dumps(discs)}, null, {json.dumps(NEAR)}, null, Infinity)"
    return _run(PLACE + f"console.log(JSON.stringify({call}))")


def test_a_tree_name_whose_place_is_taken_is_not_led_out() -> None:
    row = _box(1, 0, 15)
    row["landmark"] = True
    row["align"] = "left"
    assert _place(row) == []
