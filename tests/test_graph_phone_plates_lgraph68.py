"""Source text: the phone overview's landmark names sit on plates (L-graph-68).

The owner's call (2026-12-12, standing order 3): at L-graph-52's phone fit no
90x16 px place is free of a dot, so under "names never over dots" a phone named
nothing at 500 or 2,000 notes. On a coarse narrow screen at the overview the
landmarks (the hubs the desktop names, at most twelve) take a place clear of
other names even over dots, on their plates; every other name keeps the rule.
Since 2026-12-22 ("my graph looks really busy again") only while fewer than half the names asked for
found a clean place: 42 notes stood 8 names on dots with clean room for nine.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANVAS = (ROOT / "frontend/js/graph-canvas.js").read_text(encoding="utf-8")
MORE = (ROOT / "frontend/js/graph-canvas-frame-more.js").read_text(encoding="utf-8")


def _body(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n  }\n", start)]


def test_label_items_mark_phone_landmarks_plated():
    items = _body(MORE, "gcLabelItems")
    phone = _body(MORE, "gcPhoneMap")
    assert "(pointer: coarse)" in phone and "s.dims.w <" in phone and "gcPhoneMap(s)" in items
    assert re.search(r"plated: \w+ && landmarkIds\.has\(node\.id\)", items)
    # Only at the overview, below the name zoom, on a narrow canvas.
    assert "k <= f.labelZoom" in items


def test_place_labels_seats_a_plated_landmark_over_dots_but_not_over_names():
    place = _body(CANVAS, "gcPlaceLabels")
    assert "box.plated" in place
    m = re.search(r"box\.plated.{0,300}?fewestDots\(spots\.filter\(\(spot\) => !clashes\(spot\)\)\)", place, re.S)
    assert m, "a plated landmark asks only that no other name or blocked box is under it"
    assert "again && box.plated" in place, "only after every name has been offered a clean place"
    assert "at.cand + at.plated >= candCap / 2" in place, "and only up to half the names asked for (at most twelve)"
    overlays = (ROOT / "frontend/js/graph-canvas-overlays.js").read_text(encoding="utf-8")
    assert "!plates && !gcKeepsPlate(s, node, spot)" in overlays, "the plate is drawn even with label backgrounds off"
