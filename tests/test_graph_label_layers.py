"""Source text: the canvas needs a browser to paint layers; graphlabels.js measures it, this pins the guard.

L-general-170: the layered paint ran the label seating once per layer; the dim layer places no
names and used to reset `labelBoxes` and `labelsWanted`, so a map read 0 drawn of 0 wanted.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_dim_layer_does_not_clear_the_scenes_label_boxes() -> None:
    seat = (ROOT / "frontend/js/graph-canvas-frame-more.js").read_text()
    body = seat[seat.index("function gcSeatLabels(") :][:1500]
    assert re.search(r'if \(s\.paintMode !== "dim"\) \{\s*book\.labelsWanted = 0;', body)
    assert body.index('s.paintMode !== "dim"') < body.index("book.labelBoxes = []")
