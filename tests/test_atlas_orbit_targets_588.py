"""Source text: the count of animated targets needs a browser (Playwright, not run in the suite), so this pins the shape that cuts them.

The enlarged Atlas keeps few animated targets (L-general-588).

Chrome restyles every running animation target on each main frame while the
viewer's frame loops run, so the number of targets is the cost. The planets of
one ring share a period and a linear turn, so one arm turns for the ring and
each planet sits in a static slot at its angle (the same angle at every
moment as an arm apiece).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATLAS = (ROOT / "frontend" / "js" / "atlas.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")


def _orbits() -> str:
    start = ATLAS.index("function atlasOrbits()")
    return ATLAS[start : ATLAS.index("\n}\n", start)]


def test_one_arm_per_ring_and_a_static_slot_per_planet():
    body = _orbits()
    assert body.count('arm.className = "atl-orbit-arm"') == 1
    assert body.index('arm.className = "atl-orbit-arm"') < body.index("for (const [deg, drawn, kind] of glints)"), "the arm is made once, before the planets"
    assert 'slot.className = "atl-orbit-slot"' in body
    assert "slot.style.rotate = `${deg}deg`" in body
    assert 'slot.style.setProperty("--atl-at"' in body
    assert "arm.style.rotate" not in body and "arm.style.setProperty" not in body, "the arm itself starts at 0"


def test_slot_has_the_arms_box_and_origin():
    assert re.search(r"\.atl-orbit-arm, \.atl-orbit-slot \{ position: absolute", CSS)
    assert ".atl-orbit, .atl-orbit-arm, .atl-orbit-slot { transform-origin: 0 0; }" in CSS
    assert "--atl-at: 0;" in CSS[CSS.index(".atl-orbit-arm {") :][:80]


def test_slot_is_never_animated():
    for m in re.finditer(r"[^\n]*atl-orbit-slot[^\n]*animation[^\n]*", CSS):
        assert "animation: none" in m.group(0), m.group(0)
