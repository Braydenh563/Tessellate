"""Source text: the lid's place is a rendered position, so the shared transform and pivot are pinned.

L-general-1003 ("the blink is still off to the right"): measured in the running
app (both looks, rest, tilt -6 to 10 degrees, lean either way, 36 natural blinks
with the pointer moving) the lid eye's pivot sat within 0.27 px of the head's
eye, x offset 0.0 at every tilt and lean. That holds only while the lids layer
wears the head's exact transform about the head's exact pivot (the layer is the
head's twin; a different origin shifts it 0.16 px per degree of tilt).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend/css/characters-lazy.css").read_text(encoding="utf-8")
GEO = (ROOT / "frontend/js/atlas-geo.js").read_text(encoding="utf-8")


def _transform(selector: str) -> str:
    line = next(ln for ln in CSS.splitlines() if ln.startswith(selector))
    return re.search(r"transform: (translate\(.*?\)\));", line).group(1)


def test_the_lids_layer_wears_the_heads_transform():
    # 2026-12-21: the transform sits on the inner `.atl-head`, inside `.atl-pose`, exactly as on the head
    # layer. On the layer root it composed head-then-pose, which differs from pose-then-head whenever an act
    # turns or leans the body (measured 1.6 to 6 px off the eye in leanedge, skyfloat, kneel, pushups).
    root = next(ln for ln in CSS.splitlines() if ln.startswith(".nm-atlas.atl-layer-lids {"))
    assert "transform: translate" not in root and "rotate(" not in root
    assert not re.search(r"\.atl-layer-lids \.atl-head \{ transform: none", CSS)
    assert _transform(".nm-atlas .atl-head {")


def test_the_lids_layer_turns_about_the_necks_pivot():
    neck = re.search(r"neck: \[(\d+), (\d+)\]", GEO)
    origin = re.search(r"\.nm-atlas\.atl-layer-lids \{ transform-origin: (\d+)px (\d+)px", CSS)
    assert neck.groups() == origin.groups()
