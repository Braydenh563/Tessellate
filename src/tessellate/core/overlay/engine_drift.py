"""Float (`drift`): steer to a point with a limited turn rate, slowing in; moved whole out of engine.py for its line cap."""

from __future__ import annotations

import math

from .engine_consts import FLOAT_BAND, FLOAT_LEG, FLOAT_SPEED, FLOAT_TURN, REACHED, Monitor


class DriftMixin:
    def _do_drift(self, now: float, dt: float) -> None:
        """Float: steer toward a point with a limited turn rate (so the path curves),
        slowing in as it gets there; wandering picks a new point each time."""
        m = self.current_monitor()
        left, top, right, _b = m.area
        scale = self._scale()
        if self.goal is None:
            rest = self.ground_y(m)
            self.goal = (self._leg_x(left, right), self.rng.uniform(max(top, rest - FLOAT_BAND * self.size[1]), rest))
            wandering = True
        else:
            wandering = not self.trip
        gx, gy = self.goal
        dx, dy = gx - self.x, gy - self.y
        dist = math.hypot(dx, dy)
        if dist <= REACHED * scale:
            self.x, self.y = gx, gy
            if wandering and now < self.state_until:
                self.goal = None
            else:
                self._arrive(now)
            return
        want = math.atan2(dy, dx)
        if dist < 30 * scale:
            self.heading = want
        else:
            diff = (want - self.heading + math.pi) % (2 * math.pi) - math.pi
            self.heading += max(-FLOAT_TURN * dt, min(FLOAT_TURN * dt, diff))
        if self._turning(now):
            self.walk_started, self.pace_last = now, 0.0  # the pace eases in from when it moves, not from when it was told
            return
        pace = self._brake(now, dt) if self._yields(now, math.cos(self.heading) * 90 * scale) else self._pace(now, dist)
        if pace <= 0.0:
            return
        self._drift_move(m, min(dist, FLOAT_SPEED * scale * pace * dt))  # never past the goal: it stepped over and back (L-ui-140)
        if abs(math.cos(self.heading)) > 0.5:
            self._face(1 if math.cos(self.heading) > 0 else -1, now)
        if wandering and now >= self.state_until:
            self.goal = None
            self._enter("stand", now)

    def _drift_move(self, m: Monitor, step: float) -> None:
        """Move `step` px along the heading, inside the work area and (a wander) the hover band."""
        left, top, right, _b = m.area
        self.x = min(max(self.x + math.cos(self.heading) * step, left), right - self.size[0])
        high = top - (self._lift() if self.then == "hang" and self.trip else 0.0)
        if not self.trip:  # a wander turns wide, so the band is held by the clamp too, not only by the goal
            high = max(high, self.ground_y(m) - FLOAT_BAND * self.size[1])
        self.y = min(max(self.y + math.sin(self.heading) * step, high), self.floor_y(m))

    def _leg_x(self, left: float, right: float) -> float:
        """The far end of a drift leg: a good way across the work area (FLOAT_LEG of its
        width), toward the side with more room, never a short shuffle."""
        span = right - left - self.size[0]
        room_l, room_r = self.x - left, right - self.size[0] - self.x
        go_right = self.rng.random() < room_r / max(1.0, room_l + room_r)
        room = room_r if go_right else room_l
        want = self.rng.uniform(*FLOAT_LEG) * span
        if room < FLOAT_LEG[0] * span:  # not enough that way: the other
            go_right, room = not go_right, room_l if go_right else room_r
        step = min(want, room)
        return self.x + step if go_right else self.x - step
