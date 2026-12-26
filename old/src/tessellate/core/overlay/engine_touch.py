"""How the figure meets a surface (E6): a landing on the feet comes down soft or in a stumble, and a wall it touches
presses it flat for a moment (audit-1028 K24 layering: its own mixin, so `engine_flight.py` does not grow).

`TouchMixin` holds the drawn body's box while it is thrown (`_body_box`, `_pose_floor`: where it meets the floor), the one
eased turn a body makes on the floor (`_turn_to`, `_turn_step`), the touch of a landing (`_touch_down`, the squash
`_touch_pose` draws) and the wall squash (`_edge_touch`, `_edge_squash`)."""

from __future__ import annotations

import math

from . import landing as ld
from .engine_consts import CARRY_STAGES, LAND_FOR, SPIN_STEPS, Monitor

#: As good as there (rad): under it the snap to the held pose is under a degree (review of 1683).
UPRIGHT = 0.012


class TouchMixin:
    #: How the last landing on the feet came down: `(touch, at, hold seconds, direction)` or None; the turn under way on
    #: the floor or in the hand `(goal, offset from it, rate, how long, seconds in)` or None; the last wall touch
    #: `(at, side, strength 0..1)`. Class defaults: the engine's `__init__` is not the place.
    touched: tuple[str, float, float, int] | None = None
    turning: tuple[float, float, float, float, float] | None = None
    edge: tuple[float, int, float] | None = None

    def _body_box(self) -> tuple[float, ...]:
        """The drawn box of a thrown figure as it is turned now, from the engine's x and y: between the two nearest of the
        turned pictures' boxes. The floor and the walls are met by this, not by the tallest picture of the tumble."""
        if self.laid:
            return self._ride_box("held")
        at = (self.angle + self.wob) / (ld.TAU / SPIN_STEPS)
        k = math.floor(at)
        near, after = (self._ride_box(f"spin{(k + i) % SPIN_STEPS}") for i in (0, 1))
        return tuple(a + (b - a) * (at - k) for a, b in zip(near, after, strict=True))

    def _pose_floor(self, m: Monitor) -> float:
        """The engine's y with the lowest drawn point of the body on the line it rests on."""
        return self.ground_y(m) + self.size[1] - self._body_box()[3]

    def _turn_to(self, goal: float, secs: float) -> None:
        """One eased move from the angle and rate now to `goal` and still, the short way round (`landing.hermite`). It only
        ever closes on the goal: the part of the turn the other way ends at the touch (`landing.toward`)."""
        off = ld.wrap(self.angle - goal)
        rate, self.omega, self.kick = self.omega + self.kick, 0.0, 0.0
        if abs(off) < UPRIGHT:  # there already: down at once, no wait for a turn
            return
        secs *= min(1.0, abs(off) / ld.SMALL_TURN)
        self.turning = (self.angle - off, off, ld.toward(off, rate, secs), secs, 0.0)

    def _turn_step(self, dt: float) -> None:
        """A tick of that move. On the floor the body turns about the point it stands on, not about its middle: the middle
        goes the way it turns by its height over that point."""
        goal, off, rate, secs, s = self.turning
        s, was = s + dt, self.angle
        left, self.omega = ld.hermite(off, rate, s, secs)
        self.angle = goal + left
        self.turning = (goal, off, rate, secs, s) if s < secs else None
        if self.grounded:
            self.x += (self.angle - was) * (self._body_box()[3] - self._dy("held") - self.size[1] / 2)

    def _tilted(self) -> bool:
        """Turned over in the hand: caught mid-tumble and not upright yet, or carried by its feet."""
        return self.state in ("held", "pressed") and abs(ld.wrap(self.angle)) >= UPRIGHT

    def _catch(self) -> None:
        """Taken hold of: a body caught mid-tumble keeps the angle it is drawn at and turns upright in the hand
        (`_carry_tick`), where it used to jump upright in one draw. Every other press starts upright."""
        flying = self.state == "fly" and not self.laid
        self.angle, self.wob, self.turning = (ld.wrap(self.angle + self.wob) if flying else 0.0), 0.0, None
        if not flying:
            self.omega = self.kick = 0.0
            return
        self.grounded, self.wall, self.edge = False, 0, None
        if self.wrapping is not None:  # half out of a side: whole again in the hand
            self.wrapping, self.peek_edge, self.sink = None, None, 0.0
        self._turn_to(0.0, ld.CATCH_FOR)
        self._keep_on_screen()

    def _carry_tick(self, now: float, dt: float) -> None:
        """In the hand: a caught tumble turns upright, inside the screen. A carry that goes on: after `CARRY_STAGES[0]` s
        it kicks its legs, then crosses its arms, then sighs (INBOX 1696 kk). Everything resets with the drop."""
        if self.turning is not None and self.state in ("held", "pressed"):
            self._turn_step(dt)
            self._keep_on_screen()
        if self.state != "held" or self.carry_since is None:
            self.carry_since, self.carry_stage = None, ""
            return
        held = now - self.carry_since
        self.carry_stage = next((n for at, n in reversed(CARRY_STAGES) if held >= at), "")

    def _touch_down(self, now: float) -> None:
        """A landing on the feet comes down soft or in a stumble by the speed it meets the floor at (`landing.touch`)."""
        kind = ld.touch(abs(self.vy), self._scale())
        direction = (1 if self.vx >= 0 else -1) if abs(self.vx) > 1.0 else (1 if self.facing >= 0 else -1)
        self.touched = (kind, now, LAND_FOR * ld.TOUCHES[kind][1], direction)

    def _floor_friction(self) -> float:
        """The floor's grip on a body sliding in: a lying one skids, a standing one by its touch."""
        if self.lie_goal is not None:
            return ld.SKID_K
        return ld.TOUCHES[self.touched[0]][3] if self.touched else ld.STUMBLE_K

    def _settle(self, now: float) -> None:
        """On its feet on the floor: a floater's settle is a small squash (`_ground_pose`), then the stand; a walker lands."""
        self.settled_now = True
        if self.gait == "float":
            self.squash_at = now
        self._enter("stand" if self.gait == "float" else "land", now)

    def _touch_hold(self, now: float) -> None:
        """The hold of the landing's touch, from the moment it settles."""
        if self.touched and self.state == "land":
            self.state_until = now + self.touched[2]
            self.touched = (self.touched[0], now, self.touched[2], self.touched[3])

    def _fall_touch(self, now: float, speed: float) -> None:
        """A step off a ledge touches down too."""
        kind = ld.touch(speed, self._scale())
        hold = LAND_FOR * ld.TOUCHES[kind][1]
        self.state_until, self.touched = now + hold, (kind, now, hold, self.facing)

    def _touch_pose(self, now: float) -> tuple[float, float, float]:
        """The squash and forward lean of the landing: how hard it came down sets the depth, the length and a stumble's lean."""
        t = self.touched
        k, span = (ld.TOUCHES[t[0]], t[2]) if t and 0.0 <= now - t[1] <= t[2] + 0.1 else (None, LAND_FOR)
        sin = math.sin(min(1.0, 1.0 - max(0.0, self.state_until - now) / span) * math.pi)
        depth = ld.LAND_SQUASH * (k[0] if k else 1.0) * sin
        return 1.0 + 0.5 * depth, 1.0 - depth, (t[3] * ld.STUMBLE_LEAN * k[2] * sin if k and k[2] else 0.0)

    def _edge_touch(self, side: int, speed: float, now: float) -> None:
        """A wall touched at `speed` (px/s): how hard sets how flat it is pressed (`_edge_squash`)."""
        self.edge = (now, side, min(1.0, speed / (ld.EDGE_SPEED * self._scale())))

    def _edge_squash(self, now: float) -> tuple[float, int] | None:
        """`(amount 0..1 on a 1/8 grid, side)` the figure is pressed against a wall, or None: a bounce squeezes for
        `EDGE_FOR` and lets go; a slide holds `EDGE_HOLD` (eased in) while it is stuck. The runner draws it."""
        if self.edge is None:
            return None
        at, side, strength = self.edge
        u = (now - at) / ld.EDGE_FOR
        if self.wall:
            amount = ld.EDGE_HOLD * min(1.0, max(u, 0.0) / 0.5) if u < 0.5 else ld.EDGE_HOLD
        elif 0.0 <= u < 1.0:
            amount = strength * math.sin(math.pi * u)
        else:
            return None
        amount = round(amount * 8) / 8.0
        return (amount, side) if amount else None
