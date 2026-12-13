"""Owner 2026-12-05: the name mark's "me" face showed three sets of brows.

Measured on a spiky, unimpressed face (`scratchpad` render, 260 px): over each eye sat the fringe's zigzag (teeth
down to y 19.5, 2 units over the brows), the brows, and a heavy lid: a flat box 10.8 wide from y - 6 (unshaded on
a shaded face) edged with an ink line 9.6 to 10 wide at 1.3 to 1.4, wider than the 7.2 brow. The narrow and evil
eyes (sly, evil, angry) had the same box and line. The lid is the eye's own top now, its edge in the skin's
outline at 1.0 and no wider than the eye, and the fringe's teeth stop at y 17.5.
"""

from __future__ import annotations

import json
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


def _style(name: str) -> str:
    start = SOURCE.index(f"\n    {name}: {{")
    return SOURCE[start : SOURCE.index("\n    },", start)]


def _path_points(d: str) -> list[tuple[float, float]]:
    """Points along an M/L/Q/C path, 20 per segment: the drawn outline, not just its corners."""
    tokens, out, cur, cmd, i = re.findall(r"[MLCQZ]|-?[\d.]+", d), [], (0.0, 0.0), "M", 0
    sizes = {"M": 2, "L": 2, "Q": 4, "C": 6}
    while i < len(tokens):
        if tokens[i] in "MLCQZ":
            cmd, i = tokens[i], i + 1
            if cmd == "Z":
                continue
        n = sizes[cmd]
        v = [float(t) for t in tokens[i : i + n]]
        i += n
        p = [cur] + [(v[k], v[k + 1]) for k in range(0, n, 2)]
        for s in range(21):
            u = s / 20
            if cmd in "ML":
                out.append(p[-1])
            elif cmd == "Q":
                out.append(tuple((1 - u) ** 2 * p[0][k] + 2 * (1 - u) * u * p[1][k] + u * u * p[2][k] for k in (0, 1)))
            else:
                out.append(tuple((1 - u) ** 3 * p[0][k] + 3 * (1 - u) ** 2 * u * p[1][k] + 3 * (1 - u) * u * u * p[2][k] + u**3 * p[3][k] for k in (0, 1)))
        cur = p[-1]
    return out


def _hair_table() -> dict[str, str]:
    """Every style in `NM_HAIR_STYLES`, name to its source text: read from the table, never a list kept here."""
    start = SOURCE.index("const NM_HAIR_STYLES = {")
    block = SOURCE[start : SOURCE.index("const NM_CHAR_INK", start)]
    return {m.group(1): m.group(2) for m in re.finditer(r"\n    (\w+): \{(.*?)\n    \},", block, re.S)}


def test_the_hair_table_is_read_whole() -> None:
    names = set(_hair_table())
    assert len(names) >= 20 and {"crop", "fringe", "messy", "undercut", "mohawk", "wavy", "bob"} <= names


def test_no_hair_style_draws_a_line_in_the_brow_band() -> None:
    """L-general-110: the curls' hairline sat flat at y 19 from x 16 to 48 (its shadow at 21, on the brows at
    21.5) and the inner row of curls reached 18.2 to 19.7 (outlined to 19.8 to 21.3): a second, curly brow.
    Over the brows (x 16 to 48; they span 18.4 to 45.6) a style's edge stops at 17.5, as the spiky fringe's teeth do.
    Every style in the table, not a list: measured before the fix, crop 19.1, sweep 20.1, curtains 19.8, messy 21.2,
    wavy 20.5, long 19.5, waves 20.7, bob 19.9, locs 19.1, undercut 19.4, mohawk 18.1, fringe 21.0."""
    for name, body in _hair_table().items():
        for key in ("front", "sides", "line", "tail"):
            d = re.search(r'\n      ' + key + r': "([^"]+)"', body)
            if d:
                low = max([y for x, y in _path_points(d.group(1)) if 16 <= x <= 48] or [0])
                assert low <= 17.5, (name, key, round(low, 2))
        strands = re.search(r"strands: \[([^\]]*)\]", body)
        for d in re.findall(r'"([^"]+)"', strands.group(1)) if strands else []:
            assert max([y for x, y in _path_points(d) if 16 <= x <= 48] or [0]) <= 17.5, (name, d)
        for key in ("curls", "bun"):
            rows = re.search(r"\n      " + key + r": (\[\[.*?\]\]|\[[^\]]*\]),", body)
            data = json.loads(rows.group(1)) if rows else []
            for cx, cy, r in data if data and isinstance(data[0], list) else ([data] if data else []):
                if 16 - r <= cx <= 48 + r:
                    assert cy + r <= 17.5, (name, key, cx, cy, r)
        for key in ("locs", "frontLocs"):  # [x, y0, y1]: a lock hangs from y0 to y1
            rows = re.search(r"\n      " + key + r": (\[\[.*?\]\]),", body)
            for x, y0, y1 in json.loads(rows.group(1)) if rows else []:
                assert not (16 <= x <= 48) or y1 <= 17.5, (name, key, x, y1)
