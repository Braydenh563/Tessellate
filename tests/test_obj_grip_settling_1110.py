"""Source text: a forced layout is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1110: the drag grip's rest timer read the card's boxes (`show`) on a page Settings had just closed, so the timer paid the
page's restyle (141ms at 4x on the Graph). It waits out `uiSettlingUntil` and looks again when the window ends.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAG = (ROOT / "frontend" / "js" / "obj-drag.js").read_text(encoding="utf-8")


def test_the_grip_looks_after_the_window_of_an_arriving_page_not_inside_it():
    start = DRAG.index("setTimeout(function grip() {")
    grip = DRAG[start : DRAG.index("OBJ_GRIP_REST_MS));", start)]
    assert "uiSettlingUntil" in grip
    assert "rested = setTimeout(grip, arriving + 16)" in grip
    assert grip.index("uiSettlingUntil") < grip.index("showNext()")
    # The scroll rule stays: a scroll 200ms ago still holds the grip back.
    assert "performance.now() - scrolledAt >= 200 && showNext()" in grip
