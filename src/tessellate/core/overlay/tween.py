"""The idle cycle's tween (L-ui-modernisation-368, "flowy not framey"): the rules the runner asks, kept pure.

The idle cycle is 24 shipped pictures at 6 a second; each step was a cut. A step now shows the half-way dissolve of
the two pictures (`sprites.mix`) first and the new picture half a step later: 12 pictures a second, the rest redraw
cap, each change half as large. The in-between wake builds nothing (`holds`), so the rest costs no more than before."""

from __future__ import annotations

import math
from typing import Any

#: In-betweens a step, spread over half the step: 6 steps a second draw 12 pictures.
STEPS = 1
#: Where the runner's picture key holds the streams' view and the tail's (`OverlayRunner._apply`), and the clip and the effect.
FLOW_AT, TAIL_AT, CLIP_AT, FX_AT = 8, 11, 3, 5


def tweens(before: tuple | None, after: tuple, prev: Any, frame: Any, reduced: bool) -> bool:
    """An idle step (`idle3` to `idle4`, any flow and tail) tweens. Not reduced, not clipped or under an effect, and only on
    the same canvas (`sprites.mix` cuts otherwise)."""
    if prev is None or before is None or reduced or before[0] == after[0]:
        return False
    if any(k[i] is not None for k in (before, after) for i in (CLIP_AT, FX_AT)):
        return False
    idle = before[0].startswith("idle") and after[0].startswith("idle")
    return idle and (prev.width, prev.height, prev.pad_x, prev.pad_y) == (frame.width, frame.height, frame.pad_x, frame.pad_y)


def holds(key: tuple, last: tuple | None) -> bool:
    """A tween's in-between wake finishes on its own picture: the newer streams and tail wait for the next idle step, so
    the wake builds nothing (a rebuild there cost 5 ms, as much as the step)."""
    if last is None or len(key) != len(last):
        return False
    return all(a == b for i, (a, b) in enumerate(zip(key, last)) if i not in (FLOW_AT, TAIL_AT))


def span(idle_fps: float) -> float:
    """Seconds a tween takes: half an idle step."""
    return 0.5 / idle_fps


def next_ms(t0: float, length: float, n: int, step: int, now: float, floor: int) -> int:
    """Ms to the tween's next picture (the next in-between, or its end), never sooner than `floor`."""
    nxt = t0 + (step + 1) * length / n if step + 1 < n else t0 + length
    return max(floor, int(math.ceil((nxt - now) * 1000)))
