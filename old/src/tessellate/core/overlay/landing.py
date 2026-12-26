"""How a thrown companion comes to rest (INBOX 1683 k). The owner: it "often lands on its head and just stays at a 45
degree angle for a couple seconds before it instant resets". A body that meets the floor settles to a stable angle: on
its feet (0), or lying on its back or belly (a quarter turn); upside down is not stable, it topples. These are pure
policies (angle, rate and a roll of the dice in, a decision out) so the engine only moves the figure and the tests can
read every outcome with a fixed clock."""

from __future__ import annotations

import math
import random

TAU = 2 * math.pi
QUARTER = math.pi / 2
#: Within this much of upright (rad, about 40 degrees) a landing is on the feet; past it the body goes down.
FEET_WITHIN = 0.7
#: How far ahead (s) the turn it has carries it as it meets the floor: that lean, not the tilt alone, picks the side it
#: goes to, so a landing never has to turn back.
CARRY = 0.15
#: Rest on the floor before it gets up (s).
LIE_REST = (0.5, 1.0)
#: Every turn on the floor is one eased move this long (s), whatever it landed with: onto its feet, down onto its side, up again.
FEET_FOR = 0.5
TOPPLE_FOR = 0.42
GETUP_FOR = 0.6
#: A turn smaller than this (rad) takes its share of that time.
SMALL_TURN = 0.2
#: Caught in mid-air it hangs straight in the hand after this long (s).
CATCH_FOR = 0.3
#: Rising to a ceiling it would take hold of: it turns upright for the catch, this strongly, this far ahead (s), after this ramp (s).
REACH_W = 9.0
REACH_AHEAD = 0.5
REACH_RAMP = 0.08
#: The slowest a thrown floater sinks on its way down (px/s at 96 dpi: its pull and its drag are equal): the pull alone fades
#: with the height left, so it hung in the last 40 px for a second. This long before the floor (s) it turns upright.
FLOAT_SINK = 140.0
RIGHT_AHEAD = 1.0
#: Ground friction on a skid on its back or belly, and on a stumble onto the feet (per second).
SKID_K = 2.6
STUMBLE_K = 6.0
#: A wall hit is a smack above this speed (px/s at 96 dpi); a smack slides with this chance, passes through with this
#: chance when harder still, otherwise it bounces. The slide is capped at `WALL_SLIDE` px/s and bleeds gravity.
SMACK_SPEED = 750.0
SMACK_SLIDES = 0.7
THROUGH_SPEED = 2000.0
THROUGH_CHANCE = 0.3
WALL_SLIDE = 520.0
WALL_GRIP = 0.45
#: The scrabble while it slides (rad, Hz) and the flail of a long drop (rad, Hz), drawn on top of the true angle.
SCRABBLE = (0.1, 6.0)
FLAIL = (0.2, 3.0)
FLAIL_AFTER = 0.5
#: How hard a landing on the feet came down (E6): the speed it met the floor at (px/s at 96 dpi; v squared is twice g times
#: the drop, so about a 200 px drop at g 2200). Under it is soft (a shallow squash, no slide), over it a stumble (a deeper
#: squash, a lean and a shuffle on). Each touch: [squash share of `LAND_SQUASH`, hold share of LAND_FOR, forward lean share, floor friction].
SOFT_SPEED = 940.0
TOUCHES = {"soft": (0.45, 0.8, 0.0, STUMBLE_K), "stumble": (1.0, 1.0, 1.0, 3.2)}
LAND_SQUASH = 0.12
#: A wall touch presses the figure flat (E6): a bounce for this long (s), full strength at this wall speed (px/s at 96 dpi),
#: and a slide holds this share of the full squash (0.875 is a width of 0.86, on the 1/8 grid of the picture cache).
EDGE_FOR = 0.18
EDGE_SPEED = 700.0
EDGE_HOLD = 0.875
#: A stumble leans forward this much (rad) at the deepest, over the hold.
STUMBLE_LEAN = 0.09


def wrap(angle: float) -> float:
    """The angle's distance from the nearest upright, -pi to pi."""
    return angle - round(angle / TAU) * TAU


def decide(angle: float, omega: float, facing: int) -> tuple[str, float]:
    """(outcome, rest angle) for a body meeting the floor tilted `angle` and turning `omega`: ("feet", 0) near upright,
    otherwise the side it leans to ("belly" or "back", +-pi/2), the short way round. A belly is the front down: a
    clockwise quarter turn of a figure facing right, an anticlockwise one of a figure facing left."""
    lean = wrap(angle + omega * CARRY)
    if abs(lean) <= FEET_WITHIN:
        return "feet", 0.0
    side = 1.0 if lean > 0 else -1.0
    return ("belly" if (side > 0) == (facing > 0) else "back"), side * QUARTER


def toward(offset: float, rate: float, d: float) -> float:
    """The part of `rate` a body `offset` from where it settles keeps as it meets the floor: only the part that turns it
    there, and no more than `hermite` takes in `d` s without passing the goal. The floor stops the rest."""
    most = 3.0 * abs(offset) / d
    return -math.copysign(min(max(-math.copysign(1.0, offset) * rate, 0.0), most), offset)


def hermite(a0: float, w0: float, elapsed: float, d: float = FEET_FOR) -> tuple[float, float]:
    """(angle, rate) `elapsed` s into the eased move from `a0` off its goal and rate `w0` to it and still over `d` s: a cubic
    Hermite, so the rate is continuous at the start and the end and changes by little in between."""
    u = min(1.0, elapsed / d)
    angle = a0 * (2 * u**3 - 3 * u**2 + 1) + d * w0 * (u**3 - 2 * u**2 + u)
    rate = a0 * (6 * u**2 - 6 * u) / d + w0 * (3 * u**2 - 4 * u + 1)
    return angle, rate


def touch(speed: float, scale: float = 1.0) -> str:
    """How a landing on the feet comes down at `speed` (px/s, display `scale`): "soft" or "stumble"."""
    return "soft" if speed < SOFT_SPEED * scale else "stumble"


def rest_for(rng: random.Random) -> float:
    return rng.uniform(*LIE_REST)


def smack(speed: float, scale: float, rng: random.Random) -> str:
    """What a wall hit at `speed` does: "bounce", "slide" (stick, scrabble and slide down) or "through" (out of the
    edge and in at the far one)."""
    if speed < SMACK_SPEED * scale:
        return "bounce"
    if speed >= THROUGH_SPEED * scale and rng.random() < THROUGH_CHANCE:
        return "through"
    return "slide" if rng.random() < SMACK_SLIDES else "bounce"


def wobble(kind: str | None, t: float, ramp: float = 0.25) -> float:
    """The angle added on top of the true one: a scrabble against a wall or the flail of a long drop, eased in."""
    if kind is None:
        return 0.0
    amp, hz = SCRABBLE if kind == "scrabble" else FLAIL
    return amp * min(1.0, t / ramp) * math.sin(TAU * hz * t)
