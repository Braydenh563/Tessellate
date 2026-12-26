"""Source text: where the pairs land needs a laid-out map in a browser (measured there); this holds the two rules.

L-whiteboard-9600: two topics' add and link buttons lay over each other, the
centre's over its left-hand branches' on a two-sided map, and a column of
picked topics' over one another.
"""

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def test_a_two_sided_maps_centre_hangs_its_buttons_under_itself():
    notes = frontend_text("whiteboard-map-notes.js")
    block = notes[notes.index("const under = ") :].split("if (downward)", 1)[0]
    assert 'd.parent_id == null ? ["tree-down", "org", "tree-both"]' in block
    assert "under.includes(wbMapLayout())" in block


def test_several_picked_topics_show_no_add_buttons():
    css = (ROOT / "css/library-lazy.css").read_text(encoding="utf-8")
    for rule in (
        ".wb-map-node.wb-selected:not(:hover):has(~ .wb-map-node.wb-selected) > .wb-map-actions,",
        ".wb-map-node.wb-selected ~ .wb-map-node.wb-selected:not(:hover) > .wb-map-actions {\n  visibility: hidden;",
    ):
        assert rule in css
