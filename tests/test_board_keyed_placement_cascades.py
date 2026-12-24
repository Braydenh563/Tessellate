"""Source text: placement needs a laid-out board; the rule is the call and its loop bound.

L-whiteboard-1582: keyed placements find a free slot instead of stacking on the view centre."""
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend/js"


def test_free_centre_steps_off_an_occupied_point():
    src = (JS / "whiteboard-place.js").read_text()
    block = src[src.index("function wbViewCentre(free)") :][:900]
    assert "wbSelectableItems()" in block and "WB_GRID_SPACING" in block and "step < 10" in block


def test_every_keyed_placement_uses_it():
    assert "byKey(...wbViewCentre(true))" in (JS / "whiteboard-menus.js").read_text()
    assert "const [x, y] = wbViewCentre(true);\n      place(x, y);" in (JS / "whiteboard-textedit.js").read_text()
    assert "wbViewCentre(true);\n    const box" in (JS / "whiteboard-caps.js").read_text()
