"""L-general-112: a mood swap mid-loop snapped the large view's figure (delighted to laughing 10.67px, confused to sad 7.18px).

Cause (measured, probe on the viewer's figure box at the hop's peak, -2.77px): `apply` writes a box's mood with its
first layer's, in a slice, and the corner companion's layers come first in the document, so the viewer's box was
written in a later slice, after `nameMarkBuddyBlend` had read it. The hand-over saw no change, eased nothing, and the
box's -2.8px (x3.4 in the large view) went to 0 in one frame. After: the box moves -2.77 to -2.74 over the first
100 ms and on to the giggle's pose smoothly (atlas669-clicks.js acts-float-m: see CHANGELOG for the counts).
"""

from __future__ import annotations

from tests._app_js import JS_DIR

SOURCE = (JS_DIR / "atlas.js").read_text(encoding="utf-8")


def _apply_body() -> str:
    start = SOURCE.index("  const apply = () => {")
    return SOURCE[start : SOURCE.index("  //: **A mood's move hands back, never snaps**", start)]


def test_every_box_takes_the_mood_in_the_first_slice() -> None:
    body = _apply_body()
    first = body.index("if (!at) for (const box of boxes)")
    assert 'box.dataset.atlasMood !== next) box.dataset.atlasMood = next' in body[first : first + 140]
    # Before the first slice's layers are written, so the hand-over's read after `change()` sees the new loop.
    assert first < body.index("for (const svg of slices[at]) one(svg)")


def test_the_hand_over_reads_the_same_boxes_the_first_slice_writes() -> None:
    # `boxes` is what `nameMarkBuddyBlend` is given; a box it reads must be one `apply` writes at once.
    assert "nameMarkBuddyBlend(boxes, latest, 700)" in SOURCE
