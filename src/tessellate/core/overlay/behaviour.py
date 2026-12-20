"""The companion's mind and body language (INBOX 1670, row B): pure data and small pure functions.

No clock, no randomness of its own (the engine passes `now` and its seeded `rng`), no Win32.

**Mind.** Three needs rise with time (`rest`, `curiosity`, `play`), a mood follows them and the
last event, and the next thing it does is a weighted choice: an activity is likelier when it feeds
a high need, is vetoed for `NO_REPEAT` seconds after it was done, and costs less the closer the
mood is to it. Doing an activity lowers the needs it feeds.

**Body language.** There are only the shipped frames, so every activity is a base frame plus a
`Pose` over it: a squash and stretch (`sy`), a turn-about squeeze (`sx`), a lean (`lean`) and a
`drag` (how far the lower wisp and tail lag, from `Trail`). `sprites.SpriteSet.posed` draws a
pose by a mesh warp, cached by the quantised pose, so no new picture is needed.
"""

from __future__ import annotations

import math
import random
from typing import Any, NamedTuple

from tessellate.core.overlay import catalogue

#: Seconds an activity is not repeated after it was done.
NO_REPEAT = 180.0
#: Need rise per second at rest (they reach 1.0 in about this many seconds without relief).
NEED_FULL = {
    "rest": 1500.0, "curiosity": 700.0, "play": 1100.0,
    # B2: a wish for company (the person's attention), for comfort (a groom, a settle), for a bite, and for something new (boredom is `novelty` high).
    "social": 900.0, "comfort": 1300.0, "hunger": 2400.0, "novelty": 1800.0,
}
MOODS = ("happy", "curious", "sleepy", "startled", "proud", "bored")
#: How long an event keeps a mood in front (seconds).
MOOD_FOR = 25.0
#: The lively ones are chosen acts, rare (INBOX 1670): the first comes no sooner than
#: `FIDGET_FIRST` seconds in, then one at most every `FIDGET_GAP`, about two an hour at most.
FIDGETS = frozenset({"bounce", "wiggle", "sway", "float_loop", "little_dance", "wave_idle", "shake_off"})
FIDGET_FIRST = 600.0
FIDGET_GAP = 1800.0
#: How long a hang lasts by mood (INBOX 1670, 1696 b): one to five minutes. A tired one lets go sooner, a curious or bored one stays and looks about.
HANG_BY_MOOD = {
    "sleepy": (60.0, 120.0), "startled": (60.0, 90.0), "happy": (90.0, 240.0), "proud": (90.0, 180.0),
    "curious": (120.0, 300.0), "bored": (150.0, 300.0),
}


class Pose(NamedTuple):
    sx: float = 1.0
    sy: float = 1.0
    lean: float = 0.0
    drag: float = 0.0


NEUTRAL = Pose()
_N_SX, _N_SY, _N_LEAN, _N_DRAG = NEUTRAL


class SecondOrder:
    """A value that follows a target by second-order dynamics (research A2; t3ssel8r's "giving personality to
    procedural animations"): `f` is how quickly it responds (Hz), `zeta` the damping (below 1 it overshoots a little,
    1 and above it does not), `r` the initial response (0 starts from rest, below 0 it anticipates by stepping
    back first, above 1 it overshoots at once). The step is the semi-implicit one, made stable for any frame
    length by raising the inertia term when a frame is long."""

    def __init__(self, f: float, zeta: float, r: float, x0: float = 0.0) -> None:
        self.k1 = zeta / (math.pi * f)
        self.k2 = 1.0 / (2.0 * math.pi * f) ** 2
        self.k3 = r * zeta / (2.0 * math.pi * f)
        self.y, self.yd, self.xp = x0, 0.0, x0

    def step(self, dt: float, x: float) -> float:
        if dt <= 0.0:
            return self.y
        xd = (x - self.xp) / dt
        self.xp = x
        k2 = max(self.k2, dt * dt / 2.0 + dt * self.k1 / 2.0, dt * self.k1)  # stable for a long frame
        # velocity first, then position from the new velocity (symplectic Euler): the old velocity made the first step after a rest move nothing
        self.yd += dt * (x + self.k3 * xd - self.y - self.k1 * self.yd) / k2
        self.y += dt * self.yd
        return self.y
#: Pose steps: coarse enough to keep the warped-frame cache small, fine enough to be smooth.
Q_SCALE, Q_LEAN, Q_DRAG = 0.02, 0.02, 1.0


def quantise(sx: float, sy: float, lean: float, drag: float, q_sy: float = Q_SCALE) -> Pose | None:
    """`quantised` for the four numbers (a look-ahead runs it hundreds of thousands of times: no Pose in between)."""
    sx = round(round(sx / Q_SCALE) * Q_SCALE, 2)
    sy = round(round(sy / q_sy) * q_sy, 3)
    lean = round(round(lean / Q_LEAN) * Q_LEAN, 2)
    drag = float(round(drag / Q_DRAG) * Q_DRAG)
    if sx == _N_SX and sy == _N_SY and lean == _N_LEAN and drag == _N_DRAG:
        return None
    return Pose(sx, sy, lean, drag)


def cell(sx: float, sy: float, lean: float, drag: float, q_sy: float = Q_SCALE) -> tuple[int, int, int, int]:
    """The grid cell of a pose: the whole steps `quantise` multiplies back. Two poses are the same picture exactly when
    their cells are equal (the steps are far wider than the rounding after them), so a look-ahead compares cells."""
    return round(sx / Q_SCALE), round(sy / q_sy), round(lean / Q_LEAN), round(drag / Q_DRAG)


def quantised(p: Pose, q_sy: float = Q_SCALE) -> Pose | None:
    """The pose snapped to the cache grid (`q_sy` is the height's step), or None when it is the plain frame."""
    return quantise(p.sx, p.sy, p.lean, p.drag, q_sy)


def smooth(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


def smoother(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def sine_ease(u: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * min(max(u, 0.0), 1.0))


#: The easings a play can draw (research V3): the same keyframes, a slightly different feel each time.
EASES = (smooth, smoother, sine_ease)
VARY_AMP = VARY_DUR = (0.85, 1.15)


class Variation(NamedTuple):
    """One play of an act: how big (factor), how long (factor) and which easing."""

    amp: float = 1.0
    dur: float = 1.0
    ease: Any = smooth


def vary(rng: random.Random) -> Variation:
    """A seeded per-play variation: amplitude 0.85 to 1.15, duration plus or minus 15%, one of `EASES`."""
    return Variation(rng.uniform(*VARY_AMP), rng.uniform(*VARY_DUR), rng.choice(EASES))


def scaled(p: Pose, amp: float) -> Pose:
    """`p` with its distance from neutral multiplied by `amp`."""
    return Pose(1.0 + (p.sx - 1.0) * amp, 1.0 + (p.sy - 1.0) * amp, p.lean * amp, p.drag)


Keys = tuple[tuple[float, float, float, float], ...]  # (u, sx, sy, lean)


def sample3(keys: Keys, u: float, ease: Any = smooth) -> tuple[float, float, float]:
    """`sample` as the bare (sx, sy, lean): the act look-ahead reads it thirty times a wake."""
    if not keys:
        return 1.0, 1.0, 0.0
    first = keys[0]
    if u <= first[0]:
        return first[1], first[2], first[3]
    a = first
    for b in keys[1:]:
        if u <= b[0]:
            k = ease((u - a[0]) / max(1e-6, b[0] - a[0]))
            return a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k, a[3] + (b[3] - a[3]) * k
        a = b
    last = keys[-1]
    return last[1], last[2], last[3]


def sample(keys: Keys, u: float, ease: Any = smooth) -> Pose:
    """The pose at `u` (0 to 1 through the activity), eased between keyframes."""
    if not keys:
        return NEUTRAL
    return Pose(*sample3(keys, u, ease))


class Activity(NamedTuple):
    #: The base frame, or a timeline of (u, frame) switches.
    frame: str | tuple[tuple[float, str], ...]
    seconds: tuple[float, float]
    keys: Keys
    #: Need -> how much it lowers (negative) or raises when it is done.
    feeds: tuple[tuple[str, float], ...]
    #: "any", "walk" (a ground companion) or "float" (Atlas).
    gait: str = "any"
    #: Mood that makes it likelier, and one that rules it out.
    likes: str = ""
    #: Times (u) at which it turns to face the other way.
    turns: tuple[float, ...] = ()
    #: Only on a perch or only on the floor; "" for either.
    where: str = ""


def _k(*rows: tuple[float, float, float, float]) -> Keys:
    return rows


#: At least twenty things to do in place (INBOX 1670): each a base frame, a pose over it, and what it feeds.
ACTIVITIES: dict[str, Activity] = {
    "breathe": Activity("stand", (4.0, 6.0), _k((0, 1, 1, 0), (0.5, 1, 1.018, 0), (1, 1, 1, 0)), (("rest", -0.05),)),
    "shift_weight": Activity("stand", (2.0, 3.0), _k((0, 1, 1, 0), (0.4, 1, 0.99, 0.05), (0.8, 1, 0.99, -0.04), (1, 1, 1, 0)), ()),
    "look_around": Activity(((0, "look"),), (2.5, 4.0), _k((0, 1, 1, 0), (0.3, 0.97, 1, 0.03), (0.7, 0.97, 1, -0.03), (1, 1, 1, 0)), (("curiosity", -0.15),), turns=(0.5,), likes="curious"),
    "slow_blink": Activity(((0, "stand"), (0.35, "blink"), (0.6, "stand")), (1.2, 1.6), _k((0, 1, 1, 0), (0.5, 1, 0.99, 0), (1, 1, 1, 0)), ()),
    "stretch": Activity("stand", (2.2, 3.0), _k((0, 1, 1, 0), (0.25, 1.03, 0.94, 0), (0.6, 0.97, 1.09, 0), (0.85, 1, 1.02, 0), (1, 1, 1, 0)), (("rest", -0.25),), likes="sleepy"),
    "yawn": Activity(((0, "stand"), (0.3, "blink"), (0.75, "stand")), (2.0, 2.6), _k((0, 1, 1, 0), (0.3, 0.98, 1.06, 0), (0.7, 0.98, 1.06, 0), (1, 1, 1, 0)), (("rest", -0.1),), likes="sleepy"),
    "glance_pointer": Activity("look", (1.4, 2.4), _k((0, 1, 1, 0), (0.3, 0.98, 1.01, 0.04), (0.8, 0.98, 1.01, 0.04), (1, 1, 1, 0)), (("curiosity", -0.1),), likes="curious"),
    "little_dance": Activity("wave", (3.0, 4.2), _k((0, 1, 1, 0), (0.15, 1, 0.94, 0.06), (0.3, 1, 1.05, -0.07), (0.45, 1, 0.94, 0.07), (0.6, 1, 1.05, -0.07), (0.75, 1, 0.94, 0.05), (0.9, 1, 1.03, 0), (1, 1, 1, 0)), (("play", -0.5),), likes="happy"),
    "sway": Activity("stand", (4.0, 6.0), _k((0, 1, 1, 0), (0.25, 1, 1.01, 0.05), (0.75, 1, 1.01, -0.05), (1, 1, 1, 0)), (("play", -0.1),), likes="happy"),
    "ponder": Activity("look", (3.0, 5.0), _k((0, 1, 1, 0), (0.3, 0.98, 0.99, -0.05), (0.8, 0.98, 0.99, -0.05), (1, 1, 1, 0)), (("curiosity", -0.1),), likes="curious"),
    "nod": Activity("stand", (1.0, 1.4), _k((0, 1, 1, 0), (0.3, 1.01, 0.95, 0.02), (0.6, 1, 1, 0), (0.8, 1.01, 0.97, 0.02), (1, 1, 1, 0)), ()),
    "shrug": Activity("stand", (1.2, 1.6), _k((0, 1, 1, 0), (0.3, 1.03, 0.95, 0), (0.6, 1.03, 0.95, 0), (1, 1, 1, 0)), ()),
    "wiggle": Activity("stand", (1.0, 1.6), _k((0, 1, 1, 0), (0.15, 1, 1, 0.07), (0.3, 1, 1, -0.07), (0.45, 1, 1, 0.06), (0.6, 1, 1, -0.05), (0.8, 1, 1, 0.02), (1, 1, 1, 0)), (("play", -0.15),), likes="happy"),
    "bounce": Activity("hop", (1.2, 1.6), _k((0, 1, 1, 0), (0.2, 1.04, 0.86, 0), (0.45, 0.96, 1.12, 0), (0.7, 1.03, 0.9, 0), (1, 1, 1, 0)), (("play", -0.3),), likes="happy"),
    "scan_horizon": Activity("look", (4.0, 6.0), _k((0, 1, 1, 0), (0.2, 0.97, 1.02, 0.04), (0.5, 0.97, 1.02, 0.04), (0.55, 0.97, 1.02, -0.04), (0.9, 0.97, 1.02, -0.04), (1, 1, 1, 0)), (("curiosity", -0.2),), turns=(0.5,), likes="curious"),
    "sit_down": Activity("sit", (8.0, 18.0), _k((0, 1, 1, 0), (0.05, 1, 0.97, 0), (0.12, 1, 1, 0), (1, 1, 1, 0)), (("rest", -0.5),), likes="sleepy"),
    "doze": Activity(((0, "sit"), (0.2, "sleep")), (10.0, 24.0), _k((0, 1, 1, 0), (0.2, 1, 0.98, 0.02), (1, 1, 0.98, 0.02)), (("rest", -0.8),), likes="sleepy"),
    "curl_up": Activity("sleep", (12.0, 30.0), _k((0, 1, 1, 0), (0.1, 1, 0.98, 0), (1, 1, 0.98, 0)), (("rest", -1.0),), likes="sleepy"),
    "pose_proud": Activity("stand", (2.0, 3.0), _k((0, 1, 1, 0), (0.25, 0.99, 1.06, 0), (0.8, 0.99, 1.06, 0), (1, 1, 1, 0)), (), likes="proud"),
    "peek_down": Activity("look", (2.0, 3.0), _k((0, 1, 1, 0), (0.3, 1, 0.97, 0.06), (0.8, 1, 0.97, 0.06), (1, 1, 1, 0)), (("curiosity", -0.1),)),
    "shake_off": Activity("stand", (0.8, 1.1), _k((0, 1, 1, 0), (0.12, 1, 1, 0.08), (0.24, 1, 1, -0.08), (0.36, 1, 1, 0.07), (0.48, 1, 1, -0.07), (0.6, 1, 1, 0.05), (0.75, 1, 1, -0.03), (1, 1, 1, 0)), (), likes="startled"),
    "wave_idle": Activity("wave", (1.6, 2.4), _k((0, 1, 1, 0), (0.2, 1, 1.02, 0.02), (0.8, 1, 1.02, 0.02), (1, 1, 1, 0)), (("play", -0.1),), likes="happy"),
    "crouch_watch": Activity("land", (2.0, 3.5), _k((0, 1, 1, 0), (0.25, 1.03, 0.9, 0), (0.85, 1.03, 0.9, 0), (1, 1, 1, 0)), (("curiosity", -0.15),), gait="walk", likes="curious"),
    "float_loop": Activity("hop", (2.2, 3.0), _k((0, 1, 1, 0), (0.3, 0.98, 1.05, 0.05), (0.7, 0.98, 1.05, -0.05), (1, 1, 1, 0)), (("play", -0.3),), gait="float", likes="happy"),
    "lie_down": Activity("sleep", (10.0, 22.0), _k((0, 1, 1, 0), (0.15, 1.04, 0.9, 0), (1, 1.04, 0.9, 0)), (("rest", -0.8),), gait="walk", likes="sleepy"),
    "tail_flick": Activity("stand", (0.9, 1.3), _k((0, 1, 1, 0), (0.2, 1, 1, 0.06), (0.4, 1, 1, -0.02), (1, 1, 1, 0)), ()),
}
_PACE = _k((0, 1, 1, 0), (0.2, 1, 1, 0.05), (0.45, 1, 1, -0.05), (0.7, 1, 1, 0.05), (1, 1, 1, 0))
#: B2/B1 (INBOX 1683 l): more things to do in place, each feeding one of the new needs.
ACTIVITIES.update({
    "groom": Activity("sit", (4.0, 7.0), _k((0, 1, 1, 0), (0.15, 1, 0.97, 0.05), (0.35, 1, 0.97, -0.05), (0.55, 1, 0.97, 0.05), (0.8, 1, 0.98, 0), (1, 1, 1, 0)), (("comfort", -0.45),), likes="sleepy"),
    "scratch": Activity("stand", (1.6, 2.6), _k((0, 1, 1, 0), (0.15, 1.01, 0.97, 0.06), (0.3, 1, 1, -0.02), (0.45, 1.01, 0.97, 0.06), (0.6, 1, 1, -0.02), (1, 1, 1, 0)), (("comfort", -0.2),)),
    "snack": Activity("sit", (6.0, 10.0), _k((0, 1, 1, 0), (0.15, 1, 0.98, 0.03), (0.4, 1, 1, 0.01), (0.65, 1, 0.98, 0.03), (1, 1, 1, 0)), (("hunger", -0.7), ("rest", -0.05)), likes="happy"),
    "peer_at_cursor": Activity("look", (2.0, 3.2), _k((0, 1, 1, 0), (0.25, 0.97, 1.03, 0.05), (0.8, 0.97, 1.03, 0.05), (1, 1, 1, 0)), (("social", -0.25), ("curiosity", -0.1)), likes="curious"),
    "pace": Activity("stand", (3.0, 5.0), _PACE, (("novelty", -0.25), ("play", -0.05))),
    "invent_game": Activity("hop", (2.4, 3.6), _k((0, 1, 1, 0), (0.15, 1.04, 0.88, 0), (0.35, 0.96, 1.1, 0.04), (0.55, 1.03, 0.9, 0), (0.75, 0.97, 1.08, -0.04), (1, 1, 1, 0)), (("novelty", -0.4), ("play", -0.3)), likes="happy"),
    "tinker": Activity("look", (3.0, 5.0), _k((0, 1, 1, 0), (0.2, 0.98, 0.99, -0.04), (0.5, 0.98, 0.99, 0.04), (0.8, 0.98, 0.99, -0.03), (1, 1, 1, 0)), (("novelty", -0.35), ("curiosity", -0.1)), likes="curious"),
    "dust_off": Activity("stand", (1.0, 1.5), _k((0, 1, 1, 0), (0.15, 1, 1, 0.06), (0.3, 1, 1, -0.06), (0.5, 1, 1, 0.04), (1, 1, 1, 0)), (("comfort", -0.2),)),
})
#: INBOX 1710: eleven of the in-app companion's own acts, each a pose over a frame the desk already
#: has; lengths and weights come from the shared catalogue (`_from_catalogue`). The long sitting
#: ones (up to 80 s) are `YIELD_TO_SIT`: at ten minutes idle the engine ends them.
ACTIVITIES.update({
    "sigh": Activity("stand", (1.7, 2.8), _k((0, 1, 1, 0), (0.3, 1.01, 1.05, 0), (0.55, 1.01, 1.05, 0), (0.85, 1, 0.95, 0.01), (1, 1, 1, 0)), (("rest", -0.05),)),
    "head_tilt": Activity("look", (1.0, 2.0), _k((0, 1, 1, 0), (0.3, 1, 1, 0.09), (0.75, 1, 1, 0.09), (1, 1, 1, 0)), (("curiosity", -0.1),), likes="curious"),
    "juggle": Activity("wave", (5.4, 8.0), _k((0, 1, 1, 0), (0.1, 1, 1.03, 0.02), (0.25, 1, 0.97, -0.02), (0.4, 1, 1.03, 0.02), (0.55, 1, 0.97, -0.02), (0.7, 1, 1.03, 0.02), (0.85, 1, 0.98, -0.01), (1, 1, 1, 0)), (("play", -0.4),), likes="happy"),
    "toss_stars": Activity("wave", (4.4, 6.0), _k((0, 1, 1, 0), (0.15, 1, 1.05, 0.04), (0.3, 1, 0.96, -0.03), (0.5, 1, 1.05, 0.04), (0.7, 1, 0.96, -0.03), (0.9, 1, 1.02, 0), (1, 1, 1, 0)), (("play", -0.3),), likes="happy"),
    "ear_twitch": Activity("stand", (0.4, 0.8), _k((0, 1, 1, 0), (0.3, 1, 1.01, 0.03), (0.6, 1, 1, -0.02), (1, 1, 1, 0)), ()),
    "facepalm": Activity("stand", (2.6, 3.0), _k((0, 1, 1, 0), (0.25, 1, 0.96, 0.05), (0.75, 1, 0.96, 0.05), (1, 1, 1, 0)), (), likes="bored"),
    "hands_on_hips": Activity("stand", (10.0, 16.0), _k((0, 1, 1, 0), (0.08, 1.02, 1.02, 0), (0.3, 1.02, 1.03, 0.02), (0.6, 1.02, 1.03, -0.02), (0.92, 1.02, 1.02, 0), (1, 1, 1, 0)), (("curiosity", -0.05),)),
    "clasp_hands": Activity("stand", (10.0, 16.0), _k((0, 1, 1, 0), (0.08, 0.99, 1.01, 0), (0.35, 0.99, 1.02, 0.015), (0.65, 0.99, 1.02, -0.015), (0.92, 0.99, 1.01, 0), (1, 1, 1, 0)), (("comfort", -0.05),)),
    "lean_tilt": Activity("stand", (4.0, 6.0), _k((0, 1, 1, 0), (0.2, 1, 1, -0.07), (0.45, 1, 1, -0.07), (0.65, 1, 1, 0.07), (0.85, 1, 1, 0.07), (1, 1, 1, 0)), ()),
    "sniff": Activity("look", (2.0, 2.8), _k((0, 1, 1, 0), (0.15, 0.99, 1.03, 0.03), (0.3, 1, 1, 0), (0.45, 0.99, 1.03, 0.03), (0.6, 1, 1, 0), (0.8, 1, 1.02, 0.02), (1, 1, 1, 0)), (("curiosity", -0.15),)),
    "cast_sparkle": Activity("wave", (1.4, 2.4), _k((0, 1, 1, 0), (0.3, 1, 1.04, 0.03), (0.55, 1, 1.04, -0.03), (0.8, 1, 1.01, 0), (1, 1, 1, 0)), (("play", -0.15),), likes="happy"),
    #: INBOX 1710, 1711, L-general-743: small things with no prop, also the app's (the catalogue's `act.sneeze`, `hiccup`, `self_hug`, `foot_tap`, `shudder`, `rub_eyes`, `nod_off`).
    "sneeze": Activity("stand", (1.0, 1.6), _k((0, 1, 1, 0), (0.4, 0.99, 1.06, -0.05), (0.55, 1.02, 0.93, 0.07), (0.8, 1, 1, 0.01), (1, 1, 1, 0)), ()),
    "hiccup": Activity("stand", (2.0, 4.0), _k((0, 1, 1, 0), (0.12, 1, 1.04, 0), (0.22, 1, 1, 0), (0.45, 1, 1.04, 0), (0.55, 1, 1, 0), (0.75, 1, 1.04, 0), (0.85, 1, 1, 0), (1, 1, 1, 0)), ()),
    "self_hug": Activity("stand", (3.0, 6.0), _k((0, 1, 1, 0), (0.12, 0.98, 0.99, 0.02), (0.4, 0.98, 0.99, -0.04), (0.7, 0.98, 0.99, 0.04), (0.9, 0.98, 0.99, 0), (1, 1, 1, 0)), (("comfort", -0.35),), likes="sleepy"),
    "foot_tap": Activity("stand", (2.0, 4.0), _k((0, 1, 1, 0), (0.1, 1, 0.98, 0.02), (0.2, 1, 1, 0), (0.35, 1, 0.98, 0.02), (0.45, 1, 1, 0), (0.6, 1, 0.98, 0.02), (0.7, 1, 1, 0), (0.85, 1, 0.98, 0.02), (1, 1, 1, 0)), (("novelty", -0.1),), likes="bored"),
    "shudder": Activity("stand", (1.4, 2.4), _k((0, 1, 1, 0), (0.1, 0.99, 0.98, 0.03), (0.2, 0.99, 0.98, -0.03), (0.3, 0.99, 0.98, 0.03), (0.4, 0.99, 0.98, -0.03), (0.5, 0.99, 0.98, 0.025), (0.6, 0.99, 0.99, -0.02), (0.75, 1, 0.99, 0.01), (0.9, 1, 1.01, 0), (1, 1, 1, 0)), (), likes="sleepy"),
    "rub_eyes": Activity("stand", (1.6, 2.6), _k((0, 1, 1, 0), (0.15, 1, 0.99, 0.02), (0.3, 1, 0.99, -0.025), (0.45, 1, 0.99, 0.025), (0.6, 1, 0.99, -0.025), (0.75, 1, 0.99, 0.01), (0.9, 1, 1.01, 0), (1, 1, 1, 0)), (("rest", -0.05),), likes="sleepy"),
    "nod_off": Activity("stand", (3.0, 5.0), _k((0, 1, 1, 0), (0.25, 1, 0.99, 0.03), (0.5, 1, 0.96, 0.08), (0.62, 1, 0.96, 0.08), (0.68, 1, 1.04, -0.05), (0.8, 1, 1.01, 0.01), (1, 1, 1, 0)), (("rest", -0.1),), likes="sleepy"),
    #: INBOX 1710, 1711: the long sitting acts (the catalogue's `act.meditate`, `lounge`, `rest_head`) and four more small ones.
    "meditate": Activity("meditate", (12.0, 80.0), _k((0, 1, 1, 0), (0.06, 1, 1.03, 0), (0.2, 1, 0.98, 0), (0.35, 1, 1.03, 0), (0.5, 1, 0.98, 0), (0.65, 1, 1.03, 0), (0.8, 1, 0.98, 0), (0.94, 1, 1.02, 0), (1, 1, 1, 0)), (("rest", -0.3), ("comfort", -0.2)), likes="sleepy"),
    "lounge": Activity("sit", (14.0, 60.0), _k((0, 1, 1, 0), (0.1, 1.02, 0.96, 0.03), (0.5, 1.02, 0.95, -0.03), (0.9, 1.02, 0.96, 0.02), (1, 1, 1, 0)), (("rest", -0.35), ("comfort", -0.3)), likes="sleepy"),
    "rest_head": Activity("sit", (11.0, 40.0), _k((0, 1, 1, 0), (0.1, 1, 0.98, -0.04), (0.45, 1, 0.98, -0.04), (0.55, 1, 0.98, 0.04), (0.9, 1, 0.98, 0.04), (1, 1, 1, 0)), (("rest", -0.3),)),
    "star_catch": Activity("wave", (3.0, 6.0), _k((0, 1, 1, 0), (0.15, 1, 1.04, 0.03), (0.3, 1, 0.97, -0.03), (0.45, 1, 1.05, 0.04), (0.6, 1, 0.97, -0.02), (0.8, 1, 1.03, 0.02), (1, 1, 1, 0)), (("play", -0.25), ("curiosity", -0.1)), likes="curious"),
    "count_stars": Activity("look", (4.0, 8.0), _k((0, 1, 1, 0), (0.12, 1, 1.02, 0.02), (0.3, 1, 1, -0.02), (0.45, 1, 1.02, 0.02), (0.6, 1, 1, -0.02), (0.8, 1, 1.02, 0.01), (1, 1, 1, 0)), (("curiosity", -0.15),), likes="curious"),
    #: L-ui-modernisation-41: a floater on its back in the air (the app's third drift, `pos.back_float`); only for a floating look. Its picture is `sprites.EXTRA_FRAMES`'s.
    "back_float": Activity("back_float", (8.0, 30.0), _k((0, 1, 1, 0), (0.15, 1, 1.01, 0.02), (0.5, 1, 1.02, -0.02), (0.85, 1, 1.01, 0.02), (1, 1, 1, 0)), (("rest", -0.2), ("curiosity", -0.15)), gait="float", likes="curious"),
    "card_nap": Activity("sleep", (6.0, 14.0), _k((0, 1, 1, 0), (0.1, 1, 0.97, 0.02), (0.5, 1, 1, 0.02), (1, 1, 0.97, 0.02)), (("rest", -0.4),), likes="sleepy"),
    "wave_pointer": Activity("wave", (1.5, 2.4), _k((0, 1, 1, 0), (0.2, 1, 1.02, 0.03), (0.8, 1, 1.02, 0.03), (1, 1, 1, 0)), (("social", -0.3),), likes="happy"),
})
for _n, _extra in {"wave_idle": (("social", -0.3),), "little_dance": (("social", -0.1), ("novelty", -0.1)), "glance_pointer": (("social", -0.1),),
                   "look_around": (("novelty", -0.1),), "stretch": (("comfort", -0.2),), "sit_down": (("comfort", -0.25),)}.items():
    ACTIVITIES[_n] = ACTIVITIES[_n]._replace(feeds=ACTIVITIES[_n].feeds + _extra)
#: W31 E2 (INBOX 1710): legs over an edge and the let-go hand. `dangle` and `kick_legs` are `where="perch"`
#: (a window's top only); `hang_one_hand` is `where="hang"`, so the table never picks it: the engine
#: plays it inside a hang (`Engine._let_one_go`). Lengths and weights come from the catalogue.
ACTIVITIES.update({
    "dangle": Activity("dangle", (6.0, 40.0), _k((0, 1, 1, 0), (0.12, 1, 1.01, 0.02), (0.5, 1, 1.01, -0.02), (0.88, 1, 1.01, 0.02), (1, 1, 1, 0)), (("comfort", -0.2), ("play", -0.05)), where="perch"),
    "kick_legs": Activity(
        ((0.0, "kick0"), (0.17, "kick1"), (0.33, "kick0"), (0.5, "kick1"), (0.67, "kick0"), (0.83, "kick1")), (1.6, 3.0),
        _k((0, 1, 1, 0), (0.2, 1, 1.02, 0.02), (0.5, 1, 1.02, -0.02), (0.8, 1, 1.02, 0.02), (1, 1, 1, 0)), (("play", -0.25),), likes="happy", where="perch",
    ),
    "hang_one_hand": Activity("hang_one", (4.2, 8.0), _k((0, 1, 1, 0), (1, 1, 1, 0)), (("play", -0.1),), likes="proud", where="hang"),
    #: L-ui-modernisation-10: the app's sleeping hang and its flip by the feet, played inside a hang as the one-handed hold is.
    "sloth": Activity("hang_sloth", (9.0, 20.0), _k((0, 1, 1, 0), (1, 1, 1, 0)), (("rest", -0.1),), likes="sleepy", where="hang"),
    "hang_by_feet": Activity("hang_feet", (7.0, 12.0), _k((0, 1, 1, 0), (1, 1, 1, 0)), (("play", -0.15),), likes="happy", where="hang"),
})
YIELD_TO_SIT = frozenset({"meditate", "lounge", "rest_head"})
#: The ones that only make sense in place: all of them (a trip is a different table).
IDLE_NAMES = tuple(ACTIVITIES)
#: How much likelier a perch-only act is on a window's top than its catalogue weight says (it is the only place it can happen).
PERCH_ACT_BOOST = 5.0
#: L177: on a window top, peering down over its edge and corner is what a visitor does first: `peek_down` is this much likelier there.
PERCH_PEER_BOOST = 4.0
#: Base chance of each, before need, mood and repeat shape it. Quiet things are common.
BASE_WEIGHT = {
    "breathe": 9, "shift_weight": 8, "look_around": 8, "slow_blink": 8, "tail_flick": 7, "nod": 3, "shrug": 3,
    "stretch": 4, "yawn": 3, "glance_pointer": 5, "ponder": 4, "sway": 4, "wiggle": 3, "bounce": 2,
    "scan_horizon": 3, "little_dance": 2, "wave_idle": 2, "sit_down": 4, "doze": 2, "curl_up": 1, "pose_proud": 2,
    "peek_down": 3, "shake_off": 1, "crouch_watch": 3, "float_loop": 3, "lie_down": 2, "back_float": 1,
    "groom": 3, "scratch": 3, "snack": 3, "peer_at_cursor": 3, "pace": 2, "invent_game": 2, "tinker": 3, "dust_off": 2,
}


#: The acts `_from_catalogue` set from the table (props and extras register more later, with lengths of their own).
CATALOGUED: set[str] = set()
#: Acts that register later (the props', `props.register`) and still take the catalogue's mood, energy and day weights (E5 c, INBOX 1692 d).
FACTORED: set[str] = set()


def _from_catalogue() -> None:
    """A3 (atlascat-1108): an act built on both sides takes its length and weight from the shared catalogue
    (`frontend/companion-catalogue.json`); an entry that covers several desk acts splits its weight among them.
    A missing file changes nothing."""
    names: dict[str, list[tuple[str, tuple[float, float], float]]] = {}
    for name, e in catalogue.by_desk_name().items():
        if name not in ACTIVITIES or e.get("app", {}).get("s") != "built":
            continue
        try:  # an entry without its numbers is skipped: a bad file leaves the built-ins
            span = (float(e["seconds"][0]), float(e["seconds"][1]))
            w = float(e["w"])
            e["energy"][2]
            e["id"]
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        names.setdefault(e["id"], []).append((name, span, w))
    for group in names.values():
        for name, span, w in group:
            # never shorter than the built-in minimum: a shorter play redraws faster than the 12 a second cap
            lo = max(span[0], ACTIVITIES[name].seconds[0])
            ACTIVITIES[name] = ACTIVITIES[name]._replace(seconds=(lo, max(lo, span[1])))
            BASE_WEIGHT[name] = w / len(group)
            CATALOGUED.add(name)


def phase_of(hour: int) -> str:
    """The part of the day (`phases` of the catalogue), "" without a catalogue."""
    for name, (a, b) in catalogue.load().get("phases", {}).items():
        if (a <= hour % 24 < b) if a < b else (hour % 24 >= a or hour % 24 < b):
            return name
    return ""


def catalogue_factor(name: str, mood: str, hour: int) -> float:
    """A5: what the catalogue's mood, energy and day weights make of an act now (1 for an act it does not list, and for the props' own). Energy
    is the part of the day's, none when sleepy and one more when happy or startled."""
    e = catalogue.by_desk_name().get(name) if name in CATALOGUED or name in FACTORED else None
    if e is None:
        return 1.0
    try:
        phase = phase_of(hour)
        energy = catalogue.load().get("energy_by_phase", {}).get(phase, 1)
        energy = 0 if mood == "sleepy" else min(2, energy + 1) if mood in ("happy", "startled") else energy
        return float(e.get("mood", {}).get(mood, 1.0) * e["energy"][energy] * e.get("day", {}).get(phase, 1.0))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return 1.0


def shift_every(name: str) -> tuple[float, float] | None:
    """How often the catalogue's pose-shifting beat of the act `name` falls (seconds), if it has one."""
    try:
        for b in catalogue.by_desk_name().get(name, {}).get("beats", []):
            if b.get("shifts"):
                return float(b["every"][0]), float(b["every"][1])
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None  # a malformed catalogue entry is no beat: the act keeps its built-in pose shifts
    return None


#: A4: a sit or a sleep that is not an act shifts by the beats of the catalogue entry it plays (a read's seat shift, a
#: nap's turn over), so neither holds one pose past 90 s.
STATE_BEATS = {"sit": "read_book", "sleep": "doze"}
_from_catalogue()


def mood_of(needs: dict[str, float], event: str, event_age: float, hour: int) -> str:
    """The mood: an event of the last `MOOD_FOR` seconds wins; else the strongest need."""
    if event and event_age < MOOD_FOR:
        return event
    if needs["rest"] > 0.65 or hour >= 23 or hour < 6:
        return "sleepy"
    if needs.get("novelty", 0.0) > 0.85:
        return "bored"
    if needs["curiosity"] > 0.6:
        return "curious"
    if needs["play"] > 0.6:
        return "happy"
    if needs["rest"] < 0.1 and needs["curiosity"] < 0.15 and needs["play"] < 0.15:
        return "bored"
    return "proud" if needs["play"] < 0.1 else "happy"


MICRO = ("breathe", "shift_weight", "slow_blink", "tail_flick")
#: Acts that ask for the person (they win when someone is here) and acts that are quiet (they win when they are away).
ATTENTION = frozenset({"wave_idle", "glance_pointer", "peer_at_cursor", "little_dance"})
QUIET = frozenset({"sit_down", "doze", "curl_up", "lie_down", "groom", "daydream", "stargaze"})
CHAIN_CHANCE = 0.45
#: Idle escalates with the seconds the person has been away (research B9, Agent idle levels 1 to 3): a look about,
#: then stretches and props, then a nap last. Each group is lifted in its own tier and held back before it.
IDLE_TIERS = (60.0, 180.0, 360.0)
TIER_LOOK = frozenset({"look_around", "scan_horizon", "peek_down", "ponder", "slow_blink"})
TIER_PROPS = frozenset({"stretch", "yawn", "groom", "scratch", "snack", "tinker", "invent_game", "dust_off", "pace"})
TIER_NAP = frozenset({"sit_down", "doze", "curl_up", "lie_down"})
#: (group, its tier, how far it is held back before that tier): a look about is never held, a nap most of all.
TIER_GROUPS = ((TIER_LOOK, 1, 1.0), (TIER_PROPS, 2, 0.75), (TIER_NAP, 3, 0.5))
TIER_LIFT = 2.0


def idle_tier(idle: float) -> int:
    """0 while they are about, then 1, 2, 3 as the time away passes each of `IDLE_TIERS`."""
    return sum(idle > t for t in IDLE_TIERS)


def tier_factor(name: str, idle: float) -> float:
    """What the idle tier does to an act's weight: lifted in its own tier, held back before it, plain after."""
    tier = idle_tier(idle)
    for group, level, hold in TIER_GROUPS:
        if name in group:
            return TIER_LIFT if tier == level else hold if tier < level else 1.0
    return 1.0


class Chain(NamedTuple):
    """A short run of acts that belong together (B4): started by its first act, with a mood that allows it."""

    steps: tuple[str, ...]
    moods: tuple[str, ...] = ()


CHAINS = (
    Chain(("stretch", "yawn", "sit_down")),
    Chain(("look_around", "ponder", "puzzle")),
    Chain(("tiptoe", "crouch_watch", "bounce"), ("curious", "happy")),
    Chain(("hum", "sway", "little_dance"), ("happy", "proud")),
    Chain(("sip_tea", "write_journal"), ("curious", "proud")),
    Chain(("scratch", "groom", "dust_off"), ()),
    Chain(("tinker", "invent_game"), ("bored", "curious", "happy")),
    # INBOX 1711: the small acts lead somewhere too (a sneeze shakes off into a groom, a tap of the foot looks for something to do, a hug winds down).
    Chain(("sneeze", "groom"), ()),
    Chain(("foot_tap", "look_around", "ponder"), ("bored", "curious")),
    Chain(("self_hug", "yawn", "sit_down"), ()),
    # INBOX 1710, 1711: a firefly leads to counting the stars, a wave to a look round, a rest to a stretch, a lounge to a nap on a card, a pace to a sigh, a sparkle to a toss of stars.
    Chain(("star_catch", "count_stars"), ("curious", "happy")),
    Chain(("wave_pointer", "look_around"), ()),
    Chain(("rest_head", "stretch", "yawn"), ()),
    Chain(("lounge", "card_nap"), ("sleepy",)),
    Chain(("dangle", "kick_legs"), ("happy",)),
    Chain(("pace", "sigh"), ()),
    Chain(("cast_sparkle", "toss_stars"), ("happy",)),
)


def curve(x: float, kind: str = "smooth") -> float:
    """A response curve from 0..1 to 0..1 (IAUS): slow-then-fast, fast-then-slow or an S."""
    x = min(max(x, 0.0), 1.0)
    return {"quad": x * x, "root": math.sqrt(x), "smooth": smooth(x)}[kind]


def utility(considerations: list[float]) -> float:
    """The product of the considerations (each 0..1) with the IAUS compensation, so many of them do not
    drag a good act to nothing: c' = c + (1 - c) * (1 - 1/n) * c."""
    n = max(1, len(considerations))
    mod = 1.0 - 1.0 / n
    out = 1.0
    for c in considerations:
        out *= c + (1.0 - c) * mod * c
    return out


def _perch_boost(name: str, act: Activity, where: str) -> float:
    """How much likelier an act is on a window top than its catalogue weight says: a perch-only one, and the peer down over the edge."""
    if act.where == "perch":
        return PERCH_ACT_BOOST
    return PERCH_PEER_BOOST if where == "perch" and name == "peek_down" else 1.0


class Mind:
    """Needs, mood and what it did lately."""

    def __init__(self, now: float = 0.0) -> None:
        self.needs = {"rest": 0.1, "curiosity": 0.2, "play": 0.2, "social": 0.2, "comfort": 0.15, "hunger": 0.1, "novelty": 0.2}
        self.event = ""
        self.event_at = -1e9
        self.done: dict[str, float] = {}
        self.at = now
        self.fidget_ready = now + FIDGET_FIRST
        #: The last few acts (no back-to-back repeat), seconds since the person last did anything and whether the
        #: pointer is near: the engine sets the last two before it asks for the next act.
        self.recent: list[str] = []
        self.idle = 0.0
        self.near = False
        #: The steps still to come of a running chain, and how many chains ran to the end.
        self.chain: list[str] = []
        self.chains_done = 0
        #: A4: when the running act next shifts its pose (a long act turns over or shifts its seat), and every how long.
        self.shift_at = math.inf
        self.shift_every: tuple[float, float] | None = None
        self.shifts = 0

    def tick(self, now: float, hour: int = 12) -> None:
        dt = min(max(now - self.at, 0.0), 30.0)
        self.at = now
        night = 2.0 if (hour >= 23 or hour < 6) else 1.0
        for k, full in NEED_FULL.items():
            self.needs[k] = min(1.0, self.needs.get(k, 0.2) + dt / full * (night if k == "rest" else 1.0))

    def mood(self, now: float, hour: int = 12) -> str:
        return mood_of(self.needs, self.event, now - self.event_at, hour)

    def feel(self, event: str, now: float) -> None:
        self.event, self.event_at = event, now

    def start_beats(self, name: str, now: float, rng: random.Random) -> None:
        """A4 (atlascat-1108): the act's catalogue beats that shift the pose are timed from its start, so a long act
        never holds one pose past its budget; an act with none draws nothing."""
        self.shift_every = shift_every(name)
        self.shift_at = now + rng.uniform(*self.shift_every) if self.shift_every else math.inf

    def shift_due(self, now: float, rng: random.Random) -> bool:
        """True once each time a pose shift falls due, and the next one is timed from it."""
        if self.shift_every is None or now < self.shift_at:
            return False
        self.shift_at = now + rng.uniform(*self.shift_every)
        self.shifts += 1
        return True

    def did(self, name: str, now: float) -> None:
        self.done[name] = now
        self.recent = [*self.recent[-5:], name]
        if name in FIDGETS:
            self.fidget_ready = now + FIDGET_GAP
        for need, delta in ACTIVITIES[name].feeds if name in ACTIVITIES else ():
            self.needs[need] = min(1.0, max(0.0, self.needs.get(need, 0.2) + delta))

    def weights(self, now: float, gait: str, hour: int = 12, where: str = "") -> list[tuple[str, float]]:
        mood = self.mood(now, hour)
        tired = mood == "sleepy" or self.needs["rest"] > 0.6
        out = []
        for name, act in ACTIVITIES.items():
            if act.gait not in ("any", gait) or (act.where and act.where != where):
                continue
            #: The act between two spells is on its feet: a seated one after a seated spell put the walker's sit frame over
            #: 40% of a seeded while (L-ui-modernisation-99: 0.47 at seed 3 once #230's acts merged).
            if where == "gap" and act.frame == "sit":
                continue
            if name in FIDGETS and (now < self.fidget_ready or tired):
                continue  # a fidget is a rare, chosen act; a tired one does not
            if self.recent and name == self.recent[-1]:
                continue  # never the same act twice running, quiet ones included
            if now - self.done.get(name, -1e9) < NO_REPEAT and name not in MICRO:
                continue  # quiet micro things may recur (not back to back); the rest wait their turn
            #: on a window top the perch-only acts (legs over its edge) are the point of being there: a visit is short
            out.append((name, self._weight(name, act, mood, hour, now) * _perch_boost(name, act, where)))
        return out

    def _when(self, name: str, hour: int) -> float:
        """How well the hour and the rest suit the act: a quiet one at night or when tired, the rest by day."""
        night = hour >= 23 or hour < 6
        if name in QUIET or name in TIER_NAP:
            return 1.0 if night or self.needs["rest"] >= 0.3 else 0.25
        return 0.55 if night else 1.0

    def _seen(self, name: str, act: Activity) -> float:
        """What the person is doing suits the act: those that ask for company when they are here, quiet when away."""
        if name in ATTENTION or any(n == "social" for n, _d in act.feeds):
            return 0.25 + 0.55 * curve(1.0 - self.idle / 120.0, "root") + (0.2 if self.near else 0.0)
        return 0.4 + 0.6 * curve(self.idle / 180.0, "quad") if name in QUIET else 0.8

    def _weight(self, name: str, act: Activity, mood: str, hour: int, now: float = 0.0) -> float:
        """Base weight times the utility of its considerations (research B1): how much it is wanted (a need,
        on a curve), how well the mood and hour suit it, what the person is doing, and how lately it was done."""
        fed = [self.needs.get(n, 0.2) for n, d in act.feeds if d < 0]
        want = 0.2 + 0.8 * curve(max(fed), "quad") if fed else 0.5
        fits = 1.0 if act.likes == mood else (0.6 if not act.likes else 0.4)
        ago = now - self.done.get(name, -1e9)
        fresh = 0.5 + 0.5 * curve(ago / 30.0) if name in MICRO else 0.3 + 0.7 * curve(ago / (NO_REPEAT * 2.0))
        w = float(BASE_WEIGHT.get(name, 2)) * 4.0 * utility([want, fits, self._when(name, hour), self._seen(name, act), fresh])
        w *= tier_factor(name, self.idle) * catalogue_factor(name, mood, hour)
        if name in FIDGETS and (mood in ("proud", "bored") or self.needs["play"] < 0.15):
            w *= 0.4  # content, it has less to burn off
        return w

    def pick(self, rng: random.Random, now: float, gait: str, hour: int = 12, where: str = "") -> str:
        table = self.weights(now, gait, hour, where)
        nxt = self._next_in_chain(now, gait, where)
        if nxt:
            return nxt
        roll = rng.random() * sum(w for _n, w in table)
        for name, w in table:
            roll -= w
            if roll < 0:
                self._begin_chain(name, rng, now, hour)
                return name
        return "breathe"

    def _next_in_chain(self, now: float, gait: str, where: str) -> str:
        """The next step of a running chain, if it can still be done here; a step that cannot ends the chain."""
        if not self.chain:
            return ""
        step = self.chain[0]
        act = ACTIVITIES.get(step)
        if act is None or act.gait not in ("any", gait) or (act.where and act.where != where) or step == (self.recent[-1] if self.recent else ""):
            self.chain = []
            return ""
        if step not in MICRO and now - self.done.get(step, -1e9) < NO_REPEAT:
            self.chain = []  # a step done lately waits its turn like any act: the chain ends rather than repeat it
            return ""
        self.chain.pop(0)
        if not self.chain:
            self.chains_done += 1
        return step

    def _begin_chain(self, name: str, rng: random.Random, now: float, hour: int) -> None:
        for c in CHAINS:
            if c.steps[0] == name and all(s in ACTIVITIES for s in c.steps) and (not c.moods or self.mood(now, hour) in c.moods):
                if rng.random() < CHAIN_CHANCE:
                    self.chain = list(c.steps[1:])
                return


def activity_frame(act: Activity, u: float) -> str:
    if isinstance(act.frame, str):
        return act.frame
    frame = act.frame[0][1]
    for at, name in act.frame:
        if u >= at:
            frame = name
    return frame


# --- tail and lower wisp physics ---------------------------------------------------------


class Trail:
    """A spring chain that lags the body: the tail, the lower wisp, the nebula trail. Each
    link is pulled toward the one before it and thrown by the body's acceleration, so it
    streams behind a start, overshoots a stop and swings round a turn. `tip` is the last link's
    offset in px, opposite to the way the body speeds up; the sprite warp reads it."""

    LINKS = 3
    STIFF = 90.0
    DAMP = 9.0
    KICK = 0.8
    MAX = 26.0
    #: The vertical chain (a landing or a hop throws the tail down, then up): softer, so a hop is no whip.
    LIFT_KICK = 0.04
    LIFT_MAX = 12.0

    def __init__(self) -> None:
        self.pos = [0.0] * self.LINKS
        self.vel = [0.0] * self.LINKS
        self.last_v = 0.0
        self.lift_pos = [0.0] * self.LINKS
        self.lift_vel = [0.0] * self.LINKS
        self.last_vy = 0.0

    @property
    def tip(self) -> float:
        return self.pos[-1]

    @property
    def lift(self) -> float:
        """The tip's vertical offset in px (y grows down): positive hangs below the root, as after a landing's stop."""
        return self.lift_pos[-1]

    def settled(self) -> bool:
        return abs(self.pos[-1]) < 0.6 and abs(self.vel[-1]) < 4.0 and abs(self.lift_pos[-1]) < 0.6 and abs(self.lift_vel[-1]) < 4.0

    def step(self, dt: float, body_vx: float, body_vy: float = 0.0) -> None:
        """Advance by `dt` seconds with the body moving at (`body_vx`, `body_vy`) px/s (before this step)."""
        if dt <= 0:
            return
        accel = (body_vx - self.last_v) / dt
        lift_accel = (body_vy - self.last_vy) / dt
        self.last_v, self.last_vy = body_vx, body_vy
        n = max(1, int(math.ceil(dt / 0.02)))
        h = dt / n
        for pos, vel, a, top in ((self.pos, self.vel, accel * self.KICK, self.MAX), (self.lift_pos, self.lift_vel, lift_accel * self.LIFT_KICK, self.LIFT_MAX)):
            self._chain(pos, vel, a, top, h, n)

    def _chain(self, pos: list[float], vel: list[float], kick: float, top: float, h: float, n: int) -> None:
        stiff, damp = self.STIFF, self.DAMP
        kicks = [kick * (1 + i) for i in range(self.LINKS)]  # the same product every pass: once per link
        links, low = range(self.LINKS), -top
        for _ in range(n):
            prev = 0.0
            for i in links:
                pi, vi = pos[i], vel[i]  # read once: the same arithmetic in the same order, so the same floats
                v = vi + (stiff * (prev - pi) - damp * vi - kicks[i]) * h
                vel[i] = v
                p = pi + v * h
                prev = pos[i] = top if p > top else low if p < low else p

    def reset(self) -> None:
        self.pos, self.vel, self.last_v = [0.0] * self.LINKS, [0.0] * self.LINKS, 0.0
        self.lift_pos, self.lift_vel, self.last_vy = [0.0] * self.LINKS, [0.0] * self.LINKS, 0.0


def _amplitude(keys: Keys) -> float:
    return max(max(abs(k[1] - 1), abs(k[2] - 1), abs(k[3]) * 0.8) for k in keys)


#: How much each activity moves the body (the engine redraws a calm one less often).
AMPLITUDE = {name: _amplitude(a.keys) for name, a in ACTIVITIES.items()}


def __getattr__(name: str) -> Any:
    """The lower body and tail live in `behaviour_flow`; the old names still resolve here."""
    from tessellate.core.overlay import behaviour_flow

    try:
        return getattr(behaviour_flow, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
