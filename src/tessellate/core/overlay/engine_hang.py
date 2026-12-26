"""How the figure hangs from an edge, peeks over one and tucks away (L-world-class-914: moved whole from engine.py; `Engine` inherits it)."""

from __future__ import annotations

import math

from . import behaviour as bh
from . import travel as tv
from .engine_consts import (
    EMERGE_FOR,
    HANG_DRAG_IN,
    HANG_ENDS,
    HANG_GLANCE,
    HANG_HANDS,
    HANG_KICK,
    HANG_KICK_FOR,
    HANG_LEAP,
    HANG_PERIOD,
    HANG_SWING,
    PEEK_BEHIND,
    PEEK_HEAD,
    PEEK_OPEN,
    PEEK_PLAN,
    PEEK_SIDE,
    PEEK_TOP_PEER,
    PEEK_TOP_PLAN,
    PEEK_TOP_SHOWN,
    PEEK_TUCK,
    PERCH_MOVED,
    REACT_FOR,
    RISE_FOR,
    SCRABBLE_DRAG,
    SCRABBLE_HZ,
    SWING_BOOST,
    SWING_FOR,
    SWING_REACH,
    TUCK_FRESH,
    TUCK_PLAN,
    TUCK_REACH,
    Cover,
    Monitor,
    Perch,
    TuckSpot,
    stand_x,
)


class HangMixin:
    def _hang_drag(self, now: float) -> float:
        """The hem of a hanger: the pendulum eased in from the hem it started with, a kick when patted or startled on the
        edge (INBOX 1721 a: a swing that dies away) and the shake of a scrabble."""
        t = now - self.hang_started
        amp = bh.smooth(t / 1.5) * (0.65 + 0.35 * math.sin(2 * math.pi * t / 41.0 + self.hang_phase))
        if self.swing_to is not None:  # winding up to let go toward a window: the swing grows
            amp *= 1.0 + SWING_BOOST * bh.smooth((now - self.swing_at) / SWING_FOR)
        drag = HANG_SWING * amp * math.sin(2 * math.pi * t / HANG_PERIOD + self.hang_phase)
        blend = bh.smooth(t / HANG_DRAG_IN)  # a hem left swinging by the leap or climb is not dropped to the pendulum in one pose ease
        drag = self.hang_drag0 * (1.0 - blend) + drag * blend
        since = now - self.hang_kick_at
        if 0.0 <= since < HANG_KICK_FOR:
            drag += HANG_KICK * (1.0 - since / HANG_KICK_FOR) ** 2 * math.sin(2 * math.pi * since / (HANG_PERIOD / 3))
        if now < self.scrabble_until:  # the hands slipped and it is clawing back: the hem shakes
            drag += SCRABBLE_DRAG * math.sin(2 * math.pi * SCRABBLE_HZ * (now - self.scrabble_t0))
        return drag

    def _do_leap(self, now: float, dt: float) -> None:
        t = min(1.0, (now - self.phase_started) / max(1e-6, self.state_until - self.phase_started))
        self.y = self.phase_from[1] + (self.phase_to[1] - self.phase_from[1]) * t - math.sin(t * math.pi) * 24 * self._scale()
        if now >= self.state_until:
            p = self._target_here()
            if p is None:
                self.target = None
                self._start_fall(0.0)
            else:
                self._stand_on(p, now)

    def _hang(self, now: float) -> None:
        """Take hold of an edge: the work area's top, or (a window option on) a title bar, a maximised window's
        bar or a floating window's bottom edge, half the time when there is one."""
        m = self.current_monitor()
        left, top, right, _b = m.area
        lift, w, k = self._lift(), self.size[0], self._scale()
        x, hold, y = self.rng.uniform(left, right - w), None, top - lift  # the work area's top is always an edge
        spots = self._hang_spots(m)
        if spots and self.rng.random() < 0.5:
            hold, lo, hi = spots[self.rng.randrange(len(spots))]
            x, y = self.rng.uniform(lo, hi) - w / 2, self._grip(hold) - lift
        if self.gait != "float":
            if hold is None:
                self._rise((self.x, y), "hang", now)
            elif abs(x - self.x) > HANG_LEAP * k:  # too far to leap: walk under it first
                self.hang_plan = (hold, x)
                self._go((x, self.floor_y(m)), "hangleap", now, plain=True)
            else:
                self.hang_on = hold
                self._rise((x, y), "hang", now)
            return
        self._go((x, y), "hang", now)
        self.hang_on = hold

    def _leap_to_hang(self, now: float) -> None:
        """A walker is under the edge it came for: leap up and take hold, unless the window went on the way."""
        plan, self.hang_plan = self.hang_plan, None
        held = self._hold_of(plan[0]) if plan is not None else None
        if held is None:
            self._enter("stand", now)
            return
        self.hang_on = held
        self._rise((self.x, self._grip(held) - self._lift()), "hang", now)

    def _hang_ok(self) -> bool:
        """A hang trip needs an edge to take: the work area's top is always one (INBOX 1696 k), the windows' edges
        only with the windows option."""
        m = self.current_monitor()
        return self.roam and not self.reduced and (bool(self._hang_spots(m)) or self._open_side(m, "top"))

    def _hang_spots(self, m: Monitor) -> list[tuple[Perch, float, float]]:
        """The edges a hang may take hold of on this monitor, each with the range of x (the hands' centre) that
        puts the hands over it: title bars of the windows, maximised windows' bars, floating windows' bottoms."""
        if not (self.roam_windows and self.roam):
            return []
        left, top, right, _b = m.area
        w = self.size[0]
        found = []
        for p in self.windows + self.hangs:
            lo, hi = max(left + w / 2, p.left + HANG_HANDS * w), min(right - w / 2, p.right - HANG_HANDS * w)
            edge = self._grip(p)
            # A bar sits on the work area's top, so its frame rises above it like the screen-top hang (`_hang`).
            if hi - lo < 0.2 * w or p.top < top or (edge - self._lift() < top and p.kind != "bar") or edge > self.floor_y(m) - self._lift():
                continue
            found.append((p, lo, hi))
        return found

    def _peek_edges(self, m: Monitor, now: float) -> list[tuple[str, float]]:
        """The edges a peek may be taken from and how much each is wanted: behind a shown bar (the taskbar on whichever
        edge it is anchored, a docked sidebar) or out of a screen edge with no bar, the top too (hands over it). The
        play area's edge is the bar's inner edge, so one rule serves both. The mood bends the weights: a sleepy or
        startled one tucks behind a bar, a curious one peers out of an open edge, a happy or bored one plays at the top."""
        mood = self.mind.mood(now, self.hour)
        out = []
        for edge in ("bottom", "left", "right", "top"):
            if edge != "bottom" and not self._open_side(m, edge):
                continue  # another monitor adjoins: a figure walking there is not at an edge
            if edge == "top" and not (self.roam_windows and self.roam):
                continue  # a climb to the ceiling is a window-level trip, like a hang
            out.append((edge, self._edge_weight(edge, m.bar(edge) is not None, mood)))
        if self._tuck_spots(m):
            out.append(("tuck", PEEK_TUCK * (2.0 if mood in ("sleepy", "startled") else 1.0)))
        return out

    @staticmethod
    def _edge_weight(edge: str, behind: bool, mood: str) -> float:
        w = PEEK_BEHIND if behind else PEEK_OPEN[edge]
        if behind and mood in ("sleepy", "startled"):
            return w * 2.0
        if not behind and mood == "curious":
            return w * 1.5
        if edge == "top" and mood in ("happy", "bored"):
            return w * 2.0
        return w

    def _peek(self, now: float, edge: str | None = None) -> None:
        m = self.current_monitor()
        if edge is None:
            table = self._peek_edges(m, now)
            roll = self.rng.random() * sum(w for _e, w in table)
            edge = table[-1][0]
            for e, w in table:
                roll -= w
                if roll < 0:
                    edge = e
                    break
        if edge == "tuck":
            spot = self.rng.choice(self._tuck_spots(m))
            self.tuck_goal = spot.cover.key
            self._go((spot.x, spot.y), f"tuck_{spot.edge}", now)
        elif edge == "bottom":
            self._go((self.x, self.floor_y(m)), "peek_bottom", now)
        elif edge == "top":
            x = min(max(self.x, m.area[0]), m.area[2] - self.size[0])
            self._rise((x, m.area[1] - self._lift()), "peek_top", now)
        else:
            gx = m.area[0] if edge == "left" else m.area[2] - self.size[0]
            self._go((gx, self.y if self.gait == "float" else self.floor_y(m)), f"peek_{edge}", now)

    def _arrive_climb(self, then: str, now: float) -> None:
        """The steps of getting onto a window top: up its side, over its edge, a leap, the stand."""
        p = self._target_here()
        if p is None:  # the window went while it was on the way
            self.target = None
            if then == "climbtop":
                self._start_fall(0.0)
            else:
                self._enter("stand", now)
        elif then == "climbside":
            self.legs.append(("climb", self.x, self.x, now))
            self._rise((self.x, p.top - self.size[1]), "climbtop", now)
        elif then == "climbtop":
            inner = min(max(self.x + (self.size[0] * 0.6 if self.x < p.left else -self.size[0] * 0.6), p.left), p.right - self.size[0])
            self._rise((inner, p.top - self.size[1]), "perch", now)
        elif then == "climb":
            self.target = p
            self.legs.append(("jump", self.x, self.x, now))
            self._enter("leap", now)
        else:
            self._stand_on(p, now)  # stays for PERCH_FOR (45 to 120 s): long enough to be seen (it was 8 to 20, then 20 to 50)
            self._enter("stand", now)
            self.state_until = self.perch_until

    def _arrive_peek(self, edge: str, now: float) -> None:
        self.peek_edge = edge
        self.sink_max = PEEK_HEAD if edge == "bottom" else PEEK_SIDE
        if edge == "top":
            self.sink_max = min(0.8, max(0.1, 1.0 - self.hang_top - PEEK_TOP_SHOWN))
            self.y = self.current_monitor().area[1] - self._lift()  # the hands are over the edge
        if edge == "left":
            self.facing = 1
        elif edge == "right":
            self.facing = -1
        self._enter("peek", now)

    def _tuck_spots(self, m: Monitor) -> list[TuckSpot]:
        """Where a figure may hide behind the side of a window: the window's frame reaches the figure's whole height
        (the clip is a rectangle, so a window that stops short would show the feet), is at least as wide as the
        figure, has room on the screen for it beside the edge, and nothing above it covers that edge. Never the window
        with the text caret in it (the person is working there), and only from a recent scan (INBOX 1683 k)."""
        if not (self.roam_windows and self.roam) or self.reduced or self.now - self.covers_at > TUCK_FRESH or not self.covers:
            return []
        w, h = self.size
        k = self._scale()
        keep = tv.padded(self.caret, tv.CARET_MARGIN * k) if self.caret is not None else None
        found: list[TuckSpot] = []
        for c in self.covers:
            y = self.floor_y(m) if self.gait != "float" else min(max(self.y, c.rect[1]), c.rect[3] - h)
            if not self._tuck_blocked(c.rect, y, k, keep):
                found.extend(self._tuck_sides(c, m, y))
        return found

    def _tuck_blocked(self, rect: tuple[float, float, float, float], y: float, k: float, keep) -> bool:
        """The window cannot hide the figure: too narrow, not reaching its whole height, or where the person types."""
        w, h = self.size
        left, top, right, bottom = rect
        return right - left < w or top > y or bottom < y + h - TUCK_REACH * k or (keep is not None and tv.overlaps(rect, keep))

    def _tuck_sides(self, c: Cover, m: Monitor, y: float) -> list[TuckSpot]:
        """The sides of one window with room on the screen and nothing above the edge."""
        w, h = self.size
        left, _top, right, _bottom = c.rect
        found: list[TuckSpot] = []
        for edge, x, wall in (("right", left - w, left), ("left", right, right)):
            if x < m.area[0] or x + w > m.area[2]:
                continue
            zone = (wall - w, y, wall + w, y + h)
            if not any(tv.overlaps(zone, a) for a in c.above):
                found.append(TuckSpot(c, edge, x, y))
        return found

    def _arrive_tuck(self, edge: str, now: float) -> None:
        """At the foot of the window's side: tuck if it is still there, where it was and still a place, else stand."""
        key, self.tuck_goal = self.tuck_goal, None
        spot = next((s for s in self._tuck_spots(self.current_monitor()) if s.cover.key == key and s.edge == edge), None)
        if spot is None or abs(spot.x - self.x) > 4 * self._scale():
            self._enter("stand", now)
            return
        self.tuck = spot.cover
        self._arrive_peek(edge, now)

    def _check_tuck(self, now: float) -> None:
        """Hidden behind a window: come out when it is gone (closed or minimised), has moved, has another window over
        its edge, or the person starts typing in it. Read with every scan, and when the caret moves."""
        cover = self.tuck
        if cover is None or self.state != "peek":
            return
        cur = next((c for c in self.covers if c.key == cover.key), None)
        k = self._scale()
        why = ""
        if cur is None:
            why = "gone"
        elif any(abs(a - b) > PERCH_MOVED * k for a, b in zip(cur.rect, cover.rect)):
            why = "moved"
        else:
            wall = cur.rect[0] if self.peek_edge == "right" else cur.rect[2]
            zone = (wall - self.size[0], self.y, wall + self.size[0], self.y + self.size[1])
            if any(tv.overlaps(zone, a) for a in cur.above):
                why = "covered"
            elif self.caret is not None and tv.overlaps(cur.rect, tv.padded(self.caret, tv.CARET_MARGIN * k)):
                why = "typed in"
        if why:
            self.notes.append(f"tuck ended: the window it was behind is {why}")
            self.tuck = None
            self._enter("emerge", now)

    def _rise_drawn(self, now: float) -> float:
        """Where a rise draws the window's top at `now`: the path is of what is drawn."""
        t = min(1.0, (now - self.phase_started) / RISE_FOR)
        t = t * t * (3 - 2 * t)
        return self.phase_from[1] + (self.phase_to[1] - self.phase_from[1]) * t

    def _do_rise(self, now: float, dt: float) -> None:
        t = min(1.0, (now - self.phase_started) / RISE_FOR)
        t = t * t * (3 - 2 * t)
        self.x = self.phase_from[0] + (self.phase_to[0] - self.phase_from[0]) * t
        self.y = self._rise_drawn(now) - self._dy(self._frame(now))
        if now >= self.state_until:
            self._arrive(now)

    def _do_hang(self, now: float, dt: float) -> None:
        """Hanging is alive: the picture swings from the grip (`_target_pose`), and now and then it glances
        round (a turn). It lets go by its own choice: climbs up onto the window's edge, or drops."""
        if self.pulling is not None:
            if now >= self.scrabble_until:
                self._pull_up(now)
            return
        if now >= self.hang_glance_at and now < self.state_until - 3.0:
            self._face(-self.facing, now)
            self.hang_glance_at = now + self.rng.uniform(*HANG_GLANCE)
        self._let_one_go(now)
        if now >= self.state_until:
            if self.swing_to is not None:
                self._release_swing(now)
            elif self.releasing:
                self.releasing = False
                self._let_go()
            else:
                self._end_hang(now)

    def _end_hang(self, now: float) -> None:
        """The rest is up: pull up onto the edge it holds, swing and drop to a window top, or (a window's edge only) let
        go after a startled beat. A hang from the screen top never falls on a roll or a timer: after its full rest, with nothing to pull
        onto or drop to, it makes a calm drop to its feet (INBOX 1683 h; owner 2026-11-10)."""
        held = self._hold_of(self.hang_on) if self.hang_on is not None else None
        w, h = self.size
        table: dict[str, float] = {"react": HANG_ENDS["react"]} if self.hang_on is not None else {}
        if held is not None and held.kind == "top" and held.top - h >= self.current_monitor().area[1]:
            table["pull"] = HANG_ENDS["pull"]
        drop = self._drop_target()
        if drop is not None:
            table["swing"] = HANG_ENDS["swing"]
        if not table:  # the screen top, nothing to pull onto or drop to: a chosen, calm drop to its feet, never a fall (owner 2026-11-10)
            self.legs.append(("hang_calm", self.x, self.x, now))
            self.hang_on = None
            self._rise((self.x, self.ground_y()), "calm", now)
            return
        roll = self.rng.random() * sum(table.values())
        pick = next(iter(table))
        for name, wt in table.items():
            roll -= wt
            if roll < 0:
                pick = name
                break
        self.legs.append(("hang_" + pick, self.x, self.x, now))
        if pick == "pull" and held is not None:
            x = stand_x(held, self.x, w)
            self.target = held
            self.legs.append(("climb", self.x, x, now))
            self._rise((x, held.top - h), "perch", now)
        elif pick == "swing" and drop is not None:
            self.swing_to, self.swing_at = drop, now
            self.state_until = now + SWING_FOR
        else:
            self.releasing = True  # a startled beat (a glance, the mood) and then it lets go
            self.mind.feel("startled", now)
            self._face(-self.facing, now)
            self.state_until = now + REACT_FOR

    def _drop_target(self) -> Perch | None:
        """A window top below the hands that a swing from here can reach (the nearest by sideways distance)."""
        k, (w, h) = self._scale(), self.size
        hands = self.y + self._lift()
        best, best_dx = None, SWING_REACH * k
        for p in self._candidates():
            if p.top - h < hands + 40 * k:  # not clearly below
                continue
            if self.hang_on is not None and p.key == self.hang_on.key:
                continue
            x = stand_x(p, self.x, w)
            if abs(x - self.x) <= best_dx:
                best, best_dx = p, abs(x - self.x)
        return best

    def _release_swing(self, now: float) -> None:
        """At the top of the swing: let go and drop onto the window top chosen when it began (if it is still
        there and still below); else the plain letting go with its startled beat."""
        p = next((q for q in self.windows if self.swing_to is not None and q.key == self.swing_to.key), None)
        self.swing_to = None
        if p is None or p.top - self.size[1] < self.y + self._lift():
            self.releasing = False
            self._let_go()
            return
        x = stand_x(p, self.x, self.size[0])
        self.target, self.hang_on = p, None
        self.legs.append(("drop", self.x, x, now))
        self._rise((x, p.top - self.size[1]), "perch", now)

    def _let_go(self) -> None:
        """Off the ceiling: a walker falls, a floater drifts down to its hover height."""
        self._start_fall(0.0)
        # the pose it drops in is taller than the hang: keep all of it on the screen
        m = self.current_monitor()
        if self._open_side(m, "top"):
            self.y = max(self.y, self._ride_limits("fly" if self.state == "fly" else self.state)[2])

    def _peek_depth(self, t: float) -> float:
        plan = TUCK_PLAN if self.tuck else PEEK_PLAN
        for (t0, d0), (t1, d1) in zip(plan, plan[1:]):
            if t <= t1:
                return d0 + (d1 - d0) * (t - t0) / (t1 - t0)
        return plan[-1][1]

    def _top_peek(self, t: float) -> None:
        """The top peek's pose at `t`: pulled up out of sight hanging, turned over there, lowered upside-down to peer."""
        d = PEEK_TOP_PLAN[-1][1]
        for (t0, d0), (t1, d1) in zip(PEEK_TOP_PLAN, PEEK_TOP_PLAN[1:]):
            if t <= t1:
                d = d0 + (d1 - d0) * bh.smooth((t - t0) / (t1 - t0))
                break
        self.peek_flip = d > 1.0
        self.sink = min(d, 1.0)
        self.peek_show = max(0.0, d - 1.0) * PEEK_TOP_PEER

    def _do_peek(self, now: float, dt: float) -> None:
        t = now - self.peek_started
        if self.peek_edge == "top":
            self._top_peek(t)
            if now >= self.state_until:
                self._arrive_hang(now, self.current_monitor())  # back down on its hands, not standing in the air
            return
        depth = self._peek_depth(t)
        if depth <= 1.0:
            self.sink = depth * self.sink_max
        else:  # ducked: from the head showing to all of it gone
            self.sink = self.sink_max + (1.0 - self.sink_max) * (depth - 1.0)
        if self.peek_edge == "bottom" and not self.peek_turned and t >= 1.8:
            self.peek_turned = True
            self.facing = -self.facing
        if now >= self.state_until:
            if self.peek_edge == "top":
                self._arrive_hang(now, self.current_monitor())  # back down on its hands, not standing in the air
            else:
                self._enter("stand", now)

    def _do_emerge(self, now: float, dt: float) -> None:
        t = min(1.0, (now - self.phase_started) / EMERGE_FOR)
        self.sink = self.phase_from[0] * (1.0 - t)
        if now >= self.state_until:
            if self.peek_edge == "top":
                self._arrive_hang(now, self.current_monitor())
                return
            self.peek_edge = None
            self.sink = 0.0
            self._enter("wave" if not self.reduced else "sit", now)
