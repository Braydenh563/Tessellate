"""The companion's lower body and tail in motion (split from behaviour.py, L624): `Trail`, the
per-activity amplitude table, `Flow` (the wisp and nebula strands' ambient sway), `TailLayer`,
and their tuning constants. Pure data and small pure functions, like `behaviour`, which
re-exports every name here (`behaviour.Flow`, `behaviour.FLOW_Q`, ...) for older callers."""

from __future__ import annotations

import functools
import math
import random
from typing import Any

from tessellate.core.overlay import wisps

# --- the lower body's own life: wisps and nebula streams (INBOX 1683 c) ---------------------------------
#: Strands across the figure's width. Each has its own octave periods, so no two move together and none
#: reads as a loop; `FLOW_PERIODS` are the three octaves' ranges in seconds (the shortest is over 4 s, the
#: wander below keeps it so) and `FLOW_WEIGHTS` how much each counts (the fastest leads).
FLOW_BANDS = 7
FLOW_PERIODS = ((9.0, 13.0), (5.6, 8.6), (4.4, 5.9))
FLOW_WEIGHTS = (0.4, 0.6, 1.0)
#: Largest ambient sway of a strand's tip and its rise and fall, px of the shipped frame. At the hem this is
#: 2.4 to 2.5 degrees off the torso over the lower body's length (INBOX 615 and 619: never more than 4); 2.2 px
#: (1.4 to 1.5 degrees) was 3 to 4 px peak to peak, too small to see on the desk (L-ui-modernisation-100, INBOX 1833).
FLOW_TIP = 3.5
FLOW_RISE = 1.75
#: Outer strands (the orbiting streams) sway more than the middle ones; a middle's lead over its tip.
FLOW_EDGE = 1.0
FLOW_MID = 0.35
#: Follow-through: each strand is a spring with its own stiffness, thrown by the body's acceleration and leaning
#: back with its speed (a stream trails what moves it), `FLOW_MAX` px at most a spring. What it adds to the view is capped
#: by angle (L-ui-modernisation-103: the 6 px clamp bent the streams to 7.2 to 7.7 degrees): a strand's steepest chord off
#: the waist, the larger of its tip and its first lead (`4 * mid - tip`, the warp's quadratic), stays under `FLOW_LEAN`
#: degrees at `FLOW_LEAN_DEG` degrees a px (the stand frame, feminine worst: measured at most 0.541 since the ribbon starts further out, L-ui-modernisation-200).
FLOW_STIFF = (34.0, 62.0)
FLOW_DAMP = 0.4
FLOW_KICK = 0.18
FLOW_STREAM = 0.012
FLOW_MAX = 6.0
FLOW_LEAN = 4.0
FLOW_LEAN_DEG = 0.55
#: Reduced motion: a slow drift only, this share of the sway at this multiple of the periods.
FLOW_CALM_AMP = 0.5
FLOW_CALM_SLOW = 2.6
FLOW_Q = 8.0
#: The hem rises and settles with the breath (INBOX 1683 a, 1696 w): px of the shipped frame at the tip, each strand a beat
#: after the last (`FLOW_BREATH_LAG` of a cycle across the width), the pose's reach scaling it (a sleeper's is half).
FLOW_BREATH = 1.5
FLOW_BREATH_LAG = 0.22
#: Arrangements by pose (INBOX 1683 B1, B3: "they dont even ahve different variations or change based on body
#: position"). The shipped frames carry one lower body per pose, so each strand also holds an arrangement of its
#: own, a new one every `FLOW_ARR_HOLD` seconds (its own length per strand) reached by an eased move over
#: `FLOW_ARR_EASE` seconds: its tip's lean and its rise, px of the shipped frame. Together with the sway the tip
#: stays under `FLOW_TIP * FLOW_ARR_SWAY + FLOW_ARR_TIP` (3.6 px; with a lower state's lean 3.6 to 3.8 degrees off the torso at the hem, under 4: INBOX 615 and 619).
FLOW_ARR_TIP = 1.0
#: With an arrangement the sway takes this share of its reach, so the two together stay inside the torso's 4 degrees.
FLOW_ARR_SWAY = 0.75
FLOW_ARR_RISE = 0.4
FLOW_ARR_HOLD = (5.0, 9.0)
FLOW_ARR_EASE = 2.4
#: What a pose does to the streams: [reach, speed] by the start of the frame's name (the first match). Asleep they
#: are small and slow, glad or thrown they are wide and quick; both move on the way to the next pose over
#: `FLOW_POSE_EASE` seconds, so a change of pose is never a step.
FLOW_POSE = (("sleep", 0.5, 0.6), ("sit", 0.8, 0.85), ("hang", 0.95, 1.1), ("dangle", 0.95, 1.1), ("kick", 1.0, 1.7), ("meditate", 0.5, 0.55), ("wave", 1.0, 1.3), ("walk", 1.0, 1.35), ("hop", 1.0, 1.6), ("fall", 1.0, 1.6), ("land", 1.0, 1.2), ("idle", 0.9, 0.95))
FLOW_POSE_EASE = 0.8
#: The lean each desk frame bakes into its lower body, degrees off the torso, + the hem to the right of the frame as
#: shipped (facing right): the app's first row of the frame's lower state, `0.4 * (skew - rot)` (atlas-life.js
#: `ATLAS_LOWER_STATES`, decision 7 of the UI modernisation plan), by the start of the frame's name, longest first;
#: and the most px a strand's tip leans toward it (its middle 0.7 of that), what is left of `FLOW_LEAN` on that family's
#: pictures with the largest rise, whole eighths (`FLOW_Q`) so the rounding never passes it, to 3.77 to 3.95 degrees
#: in all (tests/test_flow_baked_shear_l_ui_150.py; the tips refitted 2026-11-29 on the base's redrawn frames of
#: 2026-11-21 with `sprites.FLOW_LOOK_GAIN`, merge of #230). A clamp, not a
#: scale: the ordinary sway keeps its range and only a throw or a gust stops short (L-ui-modernisation-150: the two
#: added to 4.22 degrees).
FLOW_BAKED = (
    ("hang_sloth", -3.2, 0.875), ("back_float", -3.92, 0.0), ("meditate", 1.6, 2.375), ("tumble", 3.2, 0.875),
    ("dangle", -1.8, 2.5), ("sleep", -3.2, 0.75), ("stand", 1.8, 2.375), ("blink", 1.8, 2.375), ("look", 1.8, 2.375),
    ("idle", 1.8, 2.375), ("walk", 1.8, 2.375), ("hop", 1.8, 2.5), ("land", 1.8, 2.5), ("card", 1.8, 2.375),
    ("sit", -2.4, 1.5), ("held", -1.4, 3.375), ("fall", 3.2, 1.125), ("kick", -1.8, 2.375), ("hang", -1.4, 3.0),
    ("lean", 1.6, 3.0), ("wave", 1.8, 2.375),
)
#: A side with no baked lean: further than any strand reaches (the follow-through's cap and the posed worst).
FLOW_FREE = 16.0
#: A strand's middle may lean this share of its tip's limit.
FLOW_BAKED_MID = 0.7


def flow_baked(frame: str) -> tuple[float, float]:
    """The lean `frame` bakes into its lower body, degrees, and the most px a strand leans toward it (`FLOW_BAKED`):
    (0, `FLOW_FREE`) for a frame with none."""
    row = next((r for r in FLOW_BAKED if frame.startswith(r[0])), None)
    return (row[1], row[2]) if row else (0.0, FLOW_FREE)


#: What the figure is doing, over its frame (atlascat-1108 C4, the in-app `lower:*` states; INBOX 1696 z: "the lower body
#: doesnt change at all"): [reach, speed, tip lean px, rise px] by name, the engine's `_lower_state` picking it. A
#: state names the lower body's own sway and offset: it takes the place of the frame's `FLOW_POSE` row while it lasts, and
#: all four ease together over `FLOW_POSE_EASE`. The two offsets are small (the join with the torso allows 4 degrees,
#: INBOX 615 and 619): `glide` leans back from the way it goes (the engine signs it).
FLOW_LOWER = {
    "lie": (0.55, 0.55, 0.0, 0.5), "think": (0.7, 0.8, 0.5, 0.0), "sad": (0.45, 0.5, 0.0, -0.5),
    "startle": (1.0, 1.7, 0.0, 0.8), "lounge": (0.85, 0.7, 0.4, 0.2), "glide": (1.0, 1.4, 0.8, 0.3),
    # atlascat-1108 C5: a gust on a fast glide, tucked under cross-legged, a slow calm ripple, an excited flutter, spread
    # flat after a long sit, a playful kick of the hem, a spiral after a twirl, heavy when tired.
    "billow": (1.0, 1.9, 0.9, 0.9), "coil": (0.6, 0.7, 0.3, -0.3), "ripple_calm": (0.8, 0.5, 0.0, 0.2),
    "flutter": (0.9, 2.0, 0.0, 0.5), "pool": (0.5, 0.5, 0.6, -0.6), "hem_kick": (1.0, 1.8, 0.7, 0.8),
    "spiral": (1.0, 1.6, 0.8, 0.0), "heavy": (0.4, 0.4, 0.0, -0.8),
    # L173 (the owner's call): a float, hovering, trails a longer, narrower hem on a slow drift than a standing idle.
    "float": (0.9, 0.6, 0.3, 0.4),
}
#: A sit this long is a lounge (the lower body spreads and slackens).
LOUNGE_AFTER = 6.0
#: Acts that are the figure thinking.
THINK_ACTS = frozenset({"ponder", "puzzle", "tinker"})
#: What the lower body spells beyond the base states (`Engine._lower_spell`): acts that sit it cross-legged, acts of
#: a glad figure that kick the hem, acts that twirl (a spiral that unwinds `SPIRAL_FOR` s after), a sit this long
#: spread flat, a calm stand's ripple (`RIPPLE_EVERY` s cycle, the last `RIPPLE_FOR` s of its first `RIPPLE_AT`), an
#: excited reaction's flutter, and the speed that makes a glide a gust.
COIL_ACTS = frozenset({"invent_game", "groom", "snack"})
HEM_ACTS = frozenset({"little_dance", "bounce", "wiggle"})
TWIRL_ACTS = frozenset({"flip_twirl", "float_loop"})
SPIRAL_FOR = 2.5
POOL_AFTER = 40.0
RIPPLE_EVERY, RIPPLE_AT, RIPPLE_FOR = 40.0, 24.0, 8.0
FLUTTER_FOR = 4.0
BILLOW_SPEED = 1.2  # times the walking speed


def lower_moving(state: str, gait: str, speed: float, walk: float) -> str:
    """The lower body on the move: a slow hover (L173) has its own longer, narrower trail; a fast one, or a walk, glides."""
    if state == "drift" and gait == "float" and speed < BILLOW_SPEED * walk:
        return "float"
    return "glide" if state in ("walk", "drift") else ""


#: The tail as a layer (atlascat-1108 C1, INBOX 1696 w: "the tail is framed in that it isnt a smooth animation"): the idle
#: frames carry the tail's beat baked in at 6 a second, so the tail is drawn on its own, every display frame, over the body.
#: The poses are the in-app rig's (`ATLAS_TAIL_ACTS`): [curl rad root to tip (+ round and down), amp rad of the wave at the
#: tip, period s, k rad of phase root to tip]. A pose change eases over `TAIL_EASE` seconds, so no pose is ever a step.
#: Two more numbers on the end (the rig's `tip` and `env`): an extra bend over the last third (a hook, radians), and the
#: exponent of the wave's envelope along the tail (1.5 the whole tail; high, only the tip moves).
TAIL_POSES = {
    "sway": (0.15, 0.34, 3.9, 3.4, 0.0, 1.5), "curl": (-1.3, 0.19, 4.6, 2.4, 0.0, 1.5), "wrap": (1.1, 0.17, 4.9, 2.2, 0.0, 1.5),
    "wag": (-0.4, 0.46, 0.66, 2.4, 0.0, 1.5), "droop": (0.6, 0.11, 5.6, 1.8, 0.0, 1.5), "stiff": (-0.12, 0.08, 2.1, 2.0, 0.0, 1.5),
    # atlascat-1108 C2 and C3: a question-mark hook, the tip coiled (round a prop), a slow thump, a shiver, tucked in, a
    # figure of eight, a tip twitch (only the last fifth moves), level for balance, curled under the head.
    "hook": (-0.9, 0.1, 4.4, 2.0, 1.4, 1.5), "coil_hold": (1.3, 0.06, 6.0, 1.6, 1.2, 1.5), "thump": (0.3, 0.3, 1.4, 1.2, 0.0, 1.5),
    "shiver": (0.0, 0.08, 0.12, 5.0, 0.0, 1.5), "tuck": (1.6, 0.05, 6.0, 1.6, 0.4, 1.5), "loop8": (-0.2, 0.55, 2.2, 2.6, 0.0, 1.5),
    "tip_twitch": (0.25, 0.2, 0.9, 3.4, 0.0, 6.0), "balance": (0.0, 0.06, 2.6, 2.0, 0.0, 1.5), "pillow": (1.8, 0.05, 7.0, 1.6, 0.9, 1.5),
}
#: The poses a state picks from, by weight (the rig's `ATLAS_TAIL_BY_STATE`), and the mood's own (a glad one wags, a tired
#: or bored one lets it droop, a startled one holds it stiff).
#: A figure on a window's top balances (`perch`), one in a long sit coils its tip (`lounge`, the in-app `coil_hold`, with no
#: prop to hold yet).
TAIL_BY_STATE = {
    "stand": (("sway", 3.0), ("curl", 2.0), ("wrap", 1.4), ("tip_twitch", 1.0)), "sit": (("wrap", 2.0), ("sway", 1.0), ("curl", 1.0)),
    "perch": (("balance", 3.0), ("sway", 1.0)), "lounge": (("coil_hold", 2.0), ("wrap", 1.0)),
}
#: A name is a fixed pose; a list is a weighted pick. Impatient (bored) it thumps or lets it droop, curious it hooks it, sad
#: (the reaction's face) it tucks it in, playful (glad with the pointer near or a touch just now) it draws a figure of eight.
TAIL_BY_MOOD = {
    "happy": "wag", "proud": "wag", "sleepy": "droop", "bored": (("droop", 1.0), ("thump", 2.0)), "startled": "stiff",
    "curious": (("hook", 3.0), ("curl", 1.0)), "sad": (("tuck", 2.0), ("droop", 1.0)), "playful": (("loop8", 3.0), ("wag", 1.0)),
}
#: The body frames that carry the layered tail (the stand family and the sit; `sprites.TAIL_SOURCE` has the same names).
TAIL_FRAMES = ("stand", "idle", "blink", "look", "sit", "sitblink")
TAIL_HOLD = (3.0, 6.0)
TAIL_EASE = 0.9
TAIL_STEPS = 6  # control points along the tail, root excluded
TAIL_Q = 8.0  # steps a px of the shipped frame in a view
#: The tail's length in px of the shipped frame, and how much of a pose's own shape shows (a mesh shear, not a rig).
TAIL_LEN = 96.0
TAIL_REACH = 0.85


def tail_bend(s: float, p: tuple[float, ...], ph: float, ph2: float) -> float:
    """The angle the tail has turned through at `s` (0 root, 1 tip): the rig's `atlasTailBend` without its third ripple."""
    curl, amp, _period, k, tip, env = p
    e = s ** env
    hook = tip * max(0.0, (s - 0.62) / 0.38) ** 2
    return hook + curl * s * s + amp * e * math.sin(ph - k * s) + max(0.13, 0.35 * amp) * e * math.sin(ph2 - 1.7 * k * s + 0.7)


def tail_points(p: tuple[float, ...], ph: float, ph2: float, wave: bool = True) -> list[tuple[float, float]]:
    """The tail's axis, `TAIL_STEPS` points from the root (in tail lengths, x along the way it points, y down): the bend
    integrated along it."""
    x = y = 0.0
    out = []
    for i in range(1, TAIL_STEPS + 1):
        t = (i - 0.5) / TAIL_STEPS
        a = tail_bend(t, p, ph, ph2) if wave else p[0] * t * t
        x, y = x + math.cos(a) / TAIL_STEPS, y + math.sin(a) / TAIL_STEPS
        out.append((x, y))
    return out


class TailLayer:
    """The tail's own motion at the display rate: a pose picked by the state and mood (its own seeded stream, so the
    engine's other choices never shift), eased into from the last over `TAIL_EASE` seconds, a wave whose phase runs on
    with the eased period. `view` is what the picture needs: where each control point sits against the rest shape, in
    `TAIL_Q` steps of a px, so the sprite cache can key on it."""

    def __init__(self, seed: int = 1696) -> None:
        self.rng = random.Random(seed)
        self.name = "sway"
        self.p = list(TAIL_POSES["sway"])
        self.ph = self.rng.random() * math.tau
        self.ph2 = self.rng.random() * math.tau
        self.until = 0.0
        self.seen: float | None = None
        #: The shape the shipped frames carry (a plain curl of the sway's, no wave): the layer moves the tail from it.
        self.rest = tail_points((TAIL_POSES["sway"][0], 0.0, 1.0, 1.0, 0.0, 1.5), 0.0, 0.0, wave=False)

    def choose(self, state: str, mood: str, now: float) -> None:
        """Pick the next pose when the hold is over: the mood's if it has one, else a weighted pick of the state's."""
        if now < self.until:
            return
        self.until = now + self.rng.uniform(*TAIL_HOLD)
        if mood == "startled":  # a start holds it stiff, then it shivers, and so on while the mood lasts
            self.name = "shiver" if self.name == "stiff" else "stiff"
        elif mood == "sleepy" and state in ("sit", "lounge"):
            self.name = "pillow"  # drowsy and settled: curled under the head
        elif mood in TAIL_BY_MOOD and not (state in ("perch", "lounge") and mood in ("bored", "curious", "happy", "proud")):
            pick = TAIL_BY_MOOD[mood]
            self.name = pick if isinstance(pick, str) else self._weighted(pick)
        else:
            self.name = self._weighted(TAIL_BY_STATE.get(state, TAIL_BY_STATE["stand"]))

    def _weighted(self, table: tuple[tuple[str, float], ...]) -> str:
        names, weights = zip(*table)
        return self.rng.choices(names, weights)[0]

    def view(self, now: float, calm: bool = False) -> tuple[int, ...]:
        dt = 0.0 if self.seen is None else min(0.25, max(0.0, now - self.seen))
        self.seen = now
        goal = TAIL_POSES[self.name]
        k = 1.0 - math.exp(-dt / TAIL_EASE)
        for i in range(6):
            self.p[i] += (goal[i] - self.p[i]) * k
        slow = FLOW_CALM_SLOW if calm else 1.0
        period = max(0.1, self.p[2]) * slow
        self.ph = (self.ph + math.tau * dt / period) % math.tau
        self.ph2 = (self.ph2 + math.tau * dt / (period * 0.62)) % math.tau
        pose = tuple(self.p)
        pts = tail_points(pose, self.ph, self.ph2)
        amp = FLOW_CALM_AMP if calm else 1.0
        out: list[int] = []
        for (x, y), (rx, ry) in zip(pts, self.rest):
            out += [round((x - rx) * TAIL_LEN * TAIL_REACH * amp * TAIL_Q), round((y - ry) * TAIL_LEN * TAIL_REACH * amp * TAIL_Q)]
        return tuple(out)


def _frac(x: float) -> float:
    return x - math.floor(x)



@functools.lru_cache(maxsize=65536)
def _arr_pick(seed: int, i: int, k: int) -> tuple[float, float]:
    """One strand's arrangement for hold number `k`: a pure function of its arguments, so seeding a generator
    for it on every frame (354,000 seeds in a simulated hour) is a cost the cache removes."""
    rng = random.Random(seed * 1000003 + i * 7919 + k)
    return rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0)


class Flow:
    """The wisps and the nebula streams move all the time. Each of `FLOW_BANDS` strands carries three octaves of
    sine at its own periods and phases (so nothing lines up or repeats within a minute) with a slow wander of
    its phase, the sway of its middle a beat behind its tip (a wave runs down it), a rise and fall a quarter
    turn behind the sway (the tip goes round an ellipse, never at rest in both at once), and a sparkle that
    travels down it. On top sits the follow-through: a spring per strand thrown by the body's acceleration,
    leaning back with its speed (it streams behind a start and when the figure floats up, and drifts on after a
    stop). `view` is the picture's whole input as small integers (`FLOW_Q` steps a px), so the sprite cache can
    key on it and a still view costs no redraw."""

    def __init__(self, seed: int = 1683) -> None:
        rng = random.Random(seed)
        self.t0 = rng.random() * 500.0
        self.bands = []
        for i in range(FLOW_BANDS):
            octaves = []
            for k, (lo, hi) in enumerate(FLOW_PERIODS):
                octaves.append((lo + (hi - lo) * _frac(i * (0.618 + 0.137 * k) + 0.23 * k + rng.random() * 0.2), rng.random() * math.tau))
            self.bands.append(octaves)
        self.wander = [37.0 + 5.3 * i for i in range(FLOW_BANDS)]
        self.glint_periods = [4.6 + 0.8 * ((i * 2) % FLOW_BANDS) for i in range(FLOW_BANDS)]
        self.pos = [[0.0, 0.0] for _ in range(FLOW_BANDS)]
        self.vel = [[0.0, 0.0] for _ in range(FLOW_BANDS)]
        self.stiff = [FLOW_STIFF[0] + (FLOW_STIFF[1] - FLOW_STIFF[0]) * _frac(i * 0.754 + 0.31) for i in range(FLOW_BANDS)]
        #: Each strand's (stiffness, damping, share of the throw), the same three numbers every wake: once, here.
        self.springs = [
            (k, 2.0 * FLOW_DAMP * math.sqrt(k), 0.7 + 0.6 * _frac(i * 0.43 + 0.1)) for i, k in enumerate(self.stiff)
        ]
        self.last_v = (0.0, 0.0)
        self.seed = seed
        self.hold = [FLOW_ARR_HOLD[0] + (FLOW_ARR_HOLD[1] - FLOW_ARR_HOLD[0]) * _frac(i * 0.618 + 0.29) for i in range(FLOW_BANDS)]
        # The pose's reach and speed, eased; `skew` is the time the speed has added, so a change of speed is no jump.
        self.k_reach, self.k_speed, self.skew, self.seen = 1.0, 1.0, 0.0, None
        self.k_tip, self.k_rise = 0.0, 0.0  # the lower state's offsets, eased (`FLOW_LOWER`)
        self.k_lim = [FLOW_FREE, FLOW_FREE]  # the most px a tip leans right and left on screen, eased (`FLOW_BAKED`)

    def reach(self, i: int) -> float:
        """How far strand `i` sways: the outer ones (the streams) most."""
        edge = abs(i - (FLOW_BANDS - 1) / 2) / ((FLOW_BANDS - 1) / 2)
        return FLOW_TIP * (0.75 + (FLOW_EDGE * 0.25) * edge)

    def _octaves(self, i: int, t: float, calm: bool, wave: Any) -> float:
        slow = FLOW_CALM_SLOW if calm else 1.0
        total = 0.0
        for k, (period, phase) in enumerate(self.bands[i]):
            wander = 0.15 * math.sin(math.tau * t / (self.wander[i] * slow) + phase * 3.0)
            total += FLOW_WEIGHTS[k] * wave(math.tau * t / (period * slow) + phase + wander)
        return total / sum(FLOW_WEIGHTS) * (FLOW_CALM_AMP if calm else 1.0)

    def sway(self, i: int, t: float, calm: bool = False) -> float:
        """Strand `i`'s ambient sway at `t`, px (-FLOW_TIP..FLOW_TIP): three octaves, each a phase that wanders."""
        return self.reach(i) * self._octaves(i, t, calm, math.sin)

    def rise(self, i: int, t: float, calm: bool = False) -> float:
        """Its rise and fall: the same octaves a quarter turn on."""
        return FLOW_RISE * self._octaves(i, t, calm, math.cos)

    def step(self, dt: float, vx: float, vy: float) -> None:
        """Advance the follow-through by `dt` seconds with the body at (`vx`, `vy`) px/s of the shipped frame."""
        if dt <= 0:
            return
        ax, ay = (vx - self.last_v[0]) / dt, (vy - self.last_v[1]) / dt
        self.last_v = (vx, vy)
        #: A flow with nothing pushing it and every spring below 1e-200 is at rest: the damped springs fall
        #: to denormals and stall there (1.5e-323 after 6,000 s), never to 0.0, and no picture can tell 1e-200
        #: from zero (`view` rounds to 1/`FLOW_Q` px). Snapped to zero and left alone, a settled wake is free
        #: (70k wakes: 1 s to 0.1 s) and every output is the same.
        if not (vx or vy or ax or ay) and max(map(abs, (x for row in (*self.pos, *self.vel) for x in row))) < 1e-200:
            for row in (*self.pos, *self.vel):
                row[0] = row[1] = 0.0
            return
        n = max(1, int(math.ceil(dt / 0.02)))
        h = dt / n
        hi, lo = FLOW_MAX, -FLOW_MAX
        steps = range(n)
        for i, (k, c, gain) in enumerate(self.springs):
            for axis, v, a in ((0, vx, ax), (1, vy, ay)):
                rest = -v * FLOW_STREAM * gain
                kick = a * FLOW_KICK * gain  # the same every pass
                p, q = self.pos[i][axis], self.vel[i][axis]
                for _ in steps:
                    q += (k * (rest - p) - c * q - kick) * h
                    p += q * h
                    p = hi if p > hi else lo if p < lo else p
                self.pos[i][axis], self.vel[i][axis] = p, q

    def arrangement(self, i: int, t: float) -> tuple[float, float]:
        """Strand `i`'s arrangement at `t` (each -1..1): the one it holds, eased into the next over the last
        `FLOW_ARR_EASE` seconds of its hold. A pure function of `t`, so it is the same however often it is read."""
        n, u = divmod(t / self.hold[i], 1.0)
        span = FLOW_ARR_EASE / self.hold[i]
        e = min(1.0, max(0.0, (u - (1.0 - span)) / span))
        e = e * e * (3.0 - 2.0 * e)

        a, b = _arr_pick(self.seed, i, int(n)), _arr_pick(self.seed, i, int(n) + 1)
        return a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e

    def pose(self, frame: str, now: float, lower: str = "", side: float = 1.0) -> None:
        """Ease the reach and speed toward the frame's pose and advance the clock by the speed (`FLOW_POSE`); a
        `lower` state (`FLOW_LOWER`) takes its place, with its two offsets (the tip's lean signed by `side`)."""
        reach, speed = next(((r, s) for key, r, s in FLOW_POSE if frame.startswith(key)), (1.0, 1.0))
        tip, rise = 0.0, 0.0
        if lower in FLOW_LOWER:
            reach, speed, tip, rise = FLOW_LOWER[lower]
            tip *= side
        #: The frame's own lean on screen (mirrored facing left, `side` = -facing) limits the side it leans to; the first
        #: read takes it at once, after that it eases with the rest.
        baked, lim = flow_baked(frame)
        want = (lim if -side * baked > 0 else FLOW_FREE, lim if -side * baked < 0 else FLOW_FREE)
        k = 1.0 if self.seen is None else 1.0 - math.exp(-min(0.25, max(0.0, now - self.seen)) / FLOW_POSE_EASE)
        self.k_lim = [a + (b - a) * k for a, b in zip(self.k_lim, want)]
        dt = 0.0 if self.seen is None else min(0.25, max(0.0, now - self.seen))
        self.seen = now
        k = 1.0 - math.exp(-dt / FLOW_POSE_EASE)
        self.k_reach += (reach - self.k_reach) * k
        self.k_speed += (speed - self.k_speed) * k
        self.k_tip += (tip - self.k_tip) * k
        self.k_rise += (rise - self.k_rise) * k
        self.skew += (self.k_speed - 1.0) * dt

    @staticmethod
    def breath_drop(i: int, breath: float | None, reach: float, calm: bool) -> float:
        """Strand `i`'s rise with the breath, px (none without a phase): `FLOW_BREATH` scaled by the pose's reach."""
        if breath is None:
            return 0.0
        return FLOW_BREATH * reach * (FLOW_CALM_AMP if calm else 1.0) * wisps.lift(breath, FLOW_BREATH_LAG * i / (FLOW_BANDS - 1))

    @staticmethod
    def _lean_share(tip: float, lead: float, fx: float) -> float:
        """The share of the follow-through `fx` a strand takes (0..1) so its steepest chord (`tip`, `lead`; `fx` moves
        both by itself) stays under `FLOW_LEAN` degrees, or under the pose's own when that is larger: a fast move
        still lags, never bending the streams past the posed worst."""
        cap = max(FLOW_LEAN / FLOW_LEAN_DEG, abs(tip), abs(lead))
        share = 1.0
        for g in (tip, lead):
            if abs(g + fx) > cap:
                share = min(share, (math.copysign(cap, fx) - g) / fx)
        return max(0.0, share)

    @classmethod
    def _baked_clamp(cls, tip: float, mid: float, fx: float, hi: float, lo: float) -> tuple[float, float]:
        """A strand's tip and middle with the follow-through `fx` folded in, inside what the frame's own lean leaves
        (`hi` right, `lo` left, px; L-ui-modernisation-150)."""
        tip, mid = min(hi, max(lo, tip)), min(FLOW_BAKED_MID * hi, max(FLOW_BAKED_MID * lo, mid))
        fx *= cls._lean_share(tip, 4 * mid - tip, fx)
        room = min(hi - tip, 2 * (FLOW_BAKED_MID * hi - mid)) if fx > 0 else max(lo - tip, 2 * (FLOW_BAKED_MID * lo - mid))
        fx = min(fx, max(0.0, room)) if fx > 0 else max(fx, min(0.0, room))
        return tip + fx, mid + fx * 0.5

    def settled(self) -> bool:
        return all(abs(p[0]) < 0.3 and abs(p[1]) < 0.3 and abs(v[0]) < 2.0 and abs(v[1]) < 2.0 for p, v in zip(self.pos, self.vel))

    def view(self, t: float, calm: bool = False, frame: str = "", lower: str = "", side: float = 1.0, breath: float | None = None) -> tuple[int, ...]:
        """Per strand `(tip dx, middle dx, tip dy, sparkle sin, sparkle cos)` in `FLOW_Q` steps (the sparkle in
        tenths), the follow-through folded in: what the warp needs and nothing else. With a `frame` the pose's
        reach, speed and the strand's arrangement apply (`pose`, `arrangement`); without one, the bare flow. `breath` is
        the body's breath phase (`wisps.phase`), under which the hem lifts and settles; None, none."""
        if frame:
            self.pose(frame, t, lower, side)
        t = t + self.t0 + (self.skew if frame else 0.0)
        reach = self.k_reach if frame else 1.0
        #: What the frame's own lean leaves of 4 degrees on each side (`pose`, L-ui-modernisation-150), px.
        hi, lo = (self.k_lim[0], -self.k_lim[1]) if frame else (FLOW_FREE, -FLOW_FREE)
        out: list[int] = []
        for i in range(FLOW_BANDS):
            fx, fy = self.pos[i]
            ax, ay = self.arrangement(i, t) if frame else (0.0, 0.0)
            ax, ay = ax * reach * FLOW_ARR_TIP * (FLOW_CALM_AMP if calm else 1.0) + (self.k_tip if frame else 0.0), ay * reach * FLOW_ARR_RISE * (FLOW_CALM_AMP if calm else 1.0) + (self.k_rise if frame else 0.0)
            tip = self.sway(i, t, calm) * reach * (FLOW_ARR_SWAY if frame else 1.0) + ax
            mid = self.sway(i, t - 0.9, calm) * reach * (FLOW_ARR_SWAY if frame else 1.0) * (1 - FLOW_MID) + ax * 0.6
            tip, mid = self._baked_clamp(tip, mid, fx, hi, lo)
            drop = self.rise(i, t, calm) * reach + ay + fy
            drop += self.breath_drop(i, breath if frame else None, reach, calm)
            w = math.tau * t / (self.glint_periods[i] * (FLOW_CALM_SLOW if calm else 1.0)) + i * 1.3
            out += [round(tip * FLOW_Q), round(mid * FLOW_Q), round(drop * FLOW_Q), round(math.sin(w) * 10), round(math.cos(w) * 10)]
        return tuple(out)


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
