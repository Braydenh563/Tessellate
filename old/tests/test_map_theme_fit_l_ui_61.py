"""Source text: a map's look fits a 900px window (L-ui-modernisation-61). It was a dialog 1002px tall in one column; it is
the Format panel's three groups now (MINDMAP_PLAN 12.6), and the panel scrolls inside itself beside the map."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_look_is_the_format_panels_own_groups_and_rows():
    js = (ROOT / "frontend/js/whiteboard-map-dialogs.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    assert 'block.className = "wb-fmt-group"' in js and 'row.className = "wb-fmt-row"' in js
    assert ".wb-map-theme-rows" not in css and ".wb-map-theme-group" not in css, "no second look for the same rows"


def test_the_panel_scrolls_inside_itself():
    css = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend/css").glob("*.css")))
    bodies = re.findall(r"\.wb-format-body \{([^}]*)\}", css)
    assert any("overflow-y: auto" in body or "overflow: auto" in body for body in bodies)
