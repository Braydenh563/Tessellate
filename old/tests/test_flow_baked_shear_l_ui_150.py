"""Source text: the shear table is checked against atlas-life.js's own state rows, the one place the app's lower-box shear
is written down (the browser is not run here); the rest measures the shipped frames.

L-ui-modernisation-150: the lean a desk frame bakes into its lower body counts inside the follow-through's 4 degrees.

The shipped frames carry the app's first arrangement of their pose (decision 7, L-ui-modernisation-57): the lower box
sheared `0.4 * (skew - rot)` degrees off the torso (atlas-life.js `ATLAS_LOWER_STATES`, row 0). `behaviour.Flow` bends
the streams on top of that picture, so toward the baked side its lean takes only what is left of 4 degrees (INBOX 615
and 619: never more than 4 off the torso), measured on each shipped frame's own picture.
"""

from __future__ import annotations

import functools
import math
import re
from pathlib import Path

import pytest
from tessellate.core.overlay import behaviour as bh, sprites
from tests._js_scope import raw_whole

ROOT = Path(__file__).resolve().parents[1]
LIFE = raw_whole(ROOT / "frontend" / "js" / "atlas-life.js")
#: The lower state the app gives each frame family while the desk captures it (`atlasRigLower.spell` on the frame's pose
#: and classes, read from the rig's `lower.state` after each frame's takes, 2026-11-14): asleep a lie is a curl, a
#: meditation coils, the desk's wave is no act of the app's (idle), and held hangs from the grip (L-ui-modernisation-170).
STATE = {
    "stand": "idle", "blink": "idle", "look": "idle", "idle": "idle", "walk": "idle", "hop": "idle", "land": "idle",
    "card": "idle", "sit": "sit", "meditate": "coil", "sleep": "curl", "hang_sloth": "curl", "held": "hang",
    "fall": "startle", "tumble": "startle", "dangle": "dangle", "kick": "dangle", "hang": "hang", "lean": "lean",
    "back_float": "drift", "wave": "idle",
}
#: The row a family takes when it is not the first: the drift act's drawn variant (`data-variant` 2) names its own.
ROW = {"back_float": 2}
FRAMES = tuple(n for n in (*sprites.FRAME_NAMES, *sprites.EXTRA_FRAMES) if not n.startswith("spin"))


def _row(state: str, k: int = 0) -> list[float]:
    return _spec(state)[1][k]


def _spec(state: str) -> tuple[float, list[list[float]]]:
    """A lower state's shear gain (its `dress`, else 0.4) and rows."""
    m = re.search(rf"\b{state}: \{{ ms: \d+, ease: \"[^\"]+\",(?: dress: \[([^\]]+)\],)? v: \[(\[[^\]]+\](?:, \[[^\]]+\])*)\]", LIFE)
    assert m, state
    gain = float(m.group(1).split(",")[0]) if m.group(1) else 0.4
    return gain, [[float(x) for x in r.split(",")] for r in re.findall(r"\[([^\]]+)\]", m.group(2))]


#: Intent moved (merge of #230): the base gave the lean state the owner's L173 sweep (`dress: [1, 0.5]`, 15 degrees),
#: and the shipped `lean` frame was captured before it, on the row [3, 1.02, 0.96, 7, 14] at 0.4. The table holds
#: what the picture bakes; L-ui-modernisation-202 re-renders it, and the sweep then needs its own bound.
CAPTURED = {"lean": 0.4 * (7 - 3)}


def test_source_text_the_table_is_the_apps_first_row() -> None:
    """Source text: the shear is the app's own (`skewX((skew - rot) * way * shear)` on the lower boxes, `shear` the state's
    `dress` gain, else 0.4), row 0 of the frame's state (the drift act's own variant for back_float), so a retuned row
    in atlas-life.js has to move the table with it, sign included."""
    assert "go(el, `skewX(${atlasFix((skew - rot) * way * shear)}deg)" in LIFE
    assert "const [shear, stretch] = spec.dress || [0.4, 0.5];" in LIFE
    table = {r[0]: r[1] for r in bh.FLOW_BAKED}
    assert set(table) == set(STATE)
    for prefix, state in STATE.items():
        gain, rows = _spec(state)
        rot, _sx, _sy, skew, _tail = rows[ROW.get(prefix, 0)]
        want = CAPTURED.get(prefix, gain * (skew - rot))
        assert table[prefix] == pytest.approx(want, abs=0.01), prefix


def test_every_shipped_frame_has_a_row_and_the_longest_prefix_names_it() -> None:
    """`hang_sloth` lies, `hang_one` hangs, `idle7` and `stand` are idle; a frame with no row bakes nothing."""
    table = {r[0]: r[1] for r in bh.FLOW_BAKED}
    assert all(bh.flow_baked(n)[0] for n in FRAMES)
    assert bh.flow_baked("hang_sloth")[0] == table["hang_sloth"]
    assert bh.flow_baked("hang_one")[0] == table["hang"]
    assert bh.flow_baked("idle7") == bh.flow_baked("stand")
    assert bh.flow_baked("spin3") == (0.0, bh.FLOW_FREE)


def _angle(look: str, frame: str, tip: float, mid: float, rise: float) -> float:
    """The hem's worst lean off the waist on `frame`'s own picture for one tip, middle and rise in px on every strand
    (the method of tests/test_flow_reach_l_ui_100.py)."""
    s = sprites.SpriteSet(look)
    base = s.frame(frame, 192, False)
    left, top, right, bottom = base.box
    scale = s.flow_scale(base.width)
    worst = tuple(v for _ in range(bh.FLOW_BANDS) for v in (round(tip * bh.FLOW_Q), round(mid * bh.FLOW_Q), round(rise * bh.FLOW_Q), 0, 10))
    rows = [round(i * base.height / sprites.POSE_STRIPS) for i in range(sprites.POSE_STRIPS)] + [base.height]
    edges = [0.0] + [float(round(left + (right - left) * j / bh.FLOW_BANDS)) for j in range(1, bh.FLOW_BANDS)] + [float(base.width)]
    field = sprites.flow_offsets(worst, edges, rows, (left, top, right, bottom), scale)
    waist = top + (bottom - top) * sprites.FLOW_WAIST
    hem = max(j for j, y in enumerate(rows) if y <= bottom)
    start = min(j for j, y in enumerate(rows) if y > waist)
    out = 0.0
    for col in range(len(edges)):
        for row in range(start, hem + 1):
            dx = field[row][col][0] - field[start - 1][col][0]
            out = max(out, math.degrees(math.atan2(abs(dx), rows[row] - rows[start - 1])))
    return out


@functools.cache
def _lean(frame: str, side: float, toward: bool) -> tuple[float, float, float]:
    """Every strand's largest tip and middle toward (or away from) the baked side over 60 s, the follow-through thrown
    to the end of its travel both ways, every lower state; and the largest rise: the posed worst, all at once."""
    sign = 1.0 if -side * bh.flow_baked(frame)[0] >= 0 else -1.0
    sign = sign if toward else -sign
    tip = mid = rise = 0.0
    for lower in ("", *bh.FLOW_LOWER):
        for push in (bh.FLOW_MAX, -bh.FLOW_MAX):
            f = bh.Flow(seed=7)
            for k in range(120):
                for row in f.pos:
                    row[0] = push
                v = f.view(k * 0.5, frame=frame, lower=lower, side=side)
                for i in range(bh.FLOW_BANDS):
                    tip = max(tip, sign * v[5 * i] / bh.FLOW_Q)
                    mid = max(mid, sign * v[5 * i + 1] / bh.FLOW_Q)
                    rise = max(rise, v[5 * i + 2] / bh.FLOW_Q)
    return tip, mid, rise


def _family(frame: str) -> str:
    """One frame per row of `FLOW_BAKED` and `FLOW_POSE` together: the streams are the same on all of them."""
    pose = next((k for k, *_ in bh.FLOW_POSE if frame.startswith(k)), "")
    return f"{bh.flow_baked(frame)}|{pose}"


@pytest.mark.parametrize("look", ["masculine", "feminine"])
def test_the_baked_lean_and_the_flow_stay_inside_four_degrees(look: str) -> None:
    """On every shipped frame, either way the figure faces: toward the frame's own lean the streams take what is left of
    4 degrees, and away from it they lean past the torso by less than 4 (the baked lean taken back first)."""
    first: dict[str, str] = {}
    bad = []
    for frame in FRAMES:
        rep = first.setdefault(_family(frame), frame)
        baked = abs(bh.flow_baked(frame)[0])
        for side in (1.0, -1.0):
            toward = _angle(look, frame, *_lean(rep, side, True))
            away = _angle(look, frame, *_lean(rep, side, False))
            if toward + baked >= bh.FLOW_LEAN or away - baked >= bh.FLOW_LEAN:
                bad.append((frame, side, round(toward, 2), round(away, 2), baked))
    assert not bad, bad


def test_no_frame_bakes_the_whole_four_degrees() -> None:
    """Source text: a frame that bakes the join's whole 4 leaves the streams no lean toward it at all (the flow's
    arrangements halve). L-ui-modernisation-170: `held` took the walk state's row (6 degrees); held up by a hand it hangs
    now (1.4). The curl's first row sheared 4.0; asleep it is 3.2 now (L-ui-modernisation-150)."""
    assert all(abs(b) < bh.FLOW_LEAN for _p, b, _l in bh.FLOW_BAKED), bh.FLOW_BAKED
    for frame in ("held", "sleep", "hang_sloth"):
        for side in (1.0, -1.0):
            tip, _mid, _rise = _lean(frame, side, True)
            assert tip > 0.0, (frame, side, tip)
