"""Source text: typing in the graph search at 2,000 notes (L-graph-97).

A broad term keeps most notes as hits; the label pass and the hidden screen-reader list must
not grow with the hit count. Measured in the app (2,000 notes, 1x, "note 1" at 60 ms a key):
long tasks 15 -> 4, sum 1,249 -> 245 ms."""
from tests._app_js import with_pieces

FRAME = with_pieces("graph-canvas-frame-more.js")
SEARCH = with_pieces("graph-search.js")
CANVAS = with_pieces("graph-canvas.js")


def test_label_items_are_cut_to_a_budget_before_the_per_note_pass():
    assert "GC_LABEL_ITEMS_MAX" in CANVAS
    # A list (Tree, Treemap) has a larger budget of its own: still a budget, set beside the other.
    assert "seatable = labelled.slice(0, list ? GC_LABEL_LIST_MAX : GC_LABEL_ITEMS_MAX)" in FRAME
    assert "const GC_LABEL_LIST_MAX = " in CANVAS
    assert "for (const node of seatable)" in FRAME
    assert "labelsWanted = labelled.length" in FRAME


def test_screen_reader_list_is_capped():
    assert "graphSearch.listMax = " in SEARCH
    assert "items.slice(0, graphSearch.listMax)" in SEARCH
