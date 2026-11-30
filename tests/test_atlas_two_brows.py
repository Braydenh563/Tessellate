"""Source text: the brow count is made by one drawing loop in a classic script, and the rendered count is measured in the running app, not in pytest.

Atlas draws exactly two brows (the owner counted three).

Measured in the running app: one face layer holds two `.atl-brow-line` paths in every mood and ease, both
looks, so a third stroke is not a brow. This pins that count at its source: the geometry lists two, and one
loop makes the drawn lines.
"""

from __future__ import annotations

import re
from pathlib import Path

ATLAS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "atlas.js").read_text(encoding="utf-8")


def test_the_geometry_lists_two_brows():
    row = re.search(r"^\s*brows: (\[\[.*\]\]),", ATLAS, re.M)
    assert row and row.group(1).count("[") == 3, "ATLAS_GEO.brows is one outer list of two [x, y, side] rows"


def test_one_loop_draws_the_brow_lines():
    assert len(re.findall(r'class: `atl-stroke atl-brow-line', ATLAS)) == 1
    assert len(re.findall(r"for \(const \[x, y, side\] of ATLAS_GEO\.brows\)", ATLAS)) == 1
