"""Owner 2026-12-05: the name mark's "me" face showed three sets of brows.

Measured on a spiky, unimpressed face (`scratchpad` render, 260 px): over each eye sat the fringe's zigzag (teeth
down to y 19.5, 2 units over the brows), the brows, and a heavy lid: a flat box 10.8 wide from y - 6 (unshaded on
a shaded face) edged with an ink line 9.6 to 10 wide at 1.3 to 1.4, wider than the 7.2 brow. The narrow and evil
eyes (sly, evil, angry) had the same box and line. The lid is the eye's own top now, its edge in the skin's
outline at 1.0 and no wider than the eye, and the fringe's teeth stop at y 17.5.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR

#: The face code is split over the avatars-*.js siblings (they share names through AvatarKit).
SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in sorted(JS_DIR.glob("avatars*.js")))


def _branch(cond: str) -> str:
    start = SOURCE.index(f"}} else if ({cond}) {{")
    return SOURCE[start : SOURCE.index("} else if", start + 10)]


def test_a_lid_is_the_eyes_top_not_a_box_over_it() -> None:
    for cond in ('s === "narrow" || s === "evil"', 's === "halflid"'):
        body = _branch(cond)
        assert "${y - 6}" not in body, cond  # the box reached 6 above the eye's middle, past its white
        assert " A4." in body, cond  # an arc on the white's own outline
        strokes = re.findall(r"stroke\(`([^`]*)`, eye, ([\d.]+)(?:, (nmLineFor\(base\)|[^)]*))?\)", body)
        assert strokes, cond
        for d, width, colour in strokes:
            assert float(width) <= 1.0 and colour == "nmLineFor(base)", (cond, width, colour)
            xs = [float(v) for v in re.findall(r"\$\{x [-+] ([\d.]+)\}", d)]
            assert max(xs) <= 4.6, (cond, xs)  # no wider than the eye's white (rx 4.4 to 4.6); the brow is 7.2


def test_the_spiky_fringe_stops_short_of_the_brows() -> None:
    front = re.search(r"spiky: \{\s*front: \"([^\"]+)\"", SOURCE).group(1)
    fringe = front[front.index("L56.5 31") :]
    points = [(float(x), float(y)) for x, y in re.findall(r"L(-?[\d.]+) (-?[\d.]+)", fringe)]
    teeth = [y for x, y in points if 12 <= x <= 52]
    assert max(teeth) <= 17.5  # was 19.5, 2 over the brows at about 21.3
