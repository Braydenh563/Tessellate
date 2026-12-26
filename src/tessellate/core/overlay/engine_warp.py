"""How the figure warps, rides a window and relocates (L-world-class-914: moved whole from engine.py; `Engine` inherits it)."""

from __future__ import annotations

import math
from . import behaviour as bh
from . import extras
from . import travel as tv
from .engine_consts import (
    DASH_OVER, HOME_INSET, PLAIN_THENS, RELOCATE_AFTER, RUN_MIN, SPELL_ROOM, STEP_UNDER, WARP_MIN,
)


class WarpMixin:
    def _go(self, goal: tuple[float, float], then: str, now: float, plain: bool = False) -> None:
        """Travel to a point, then `then`. By distance: close range a step, the middle a walk, far a
        run or (a floater) a swoop that crouches first; each eased in and out, and it turns before
        it goes the other way."""
        self.then = then
        if not plain:
            m = self.current_monitor()
            gx = goal[0] if then == "card" or then.startswith("tuck_") else tv.out_of_middle(goal[0], m.area, self.size[0])
            goal = self._clear_of_caret(gx, goal[1])
        dist = abs(goal[0] - self.x) if self.gait == "walk" else math.hypot(goal[0] - self.x, goal[1] - self.y)
        if self.gait == "walk" and dist < 1.0:
            self._arrive(now)
            return
        mode = ""
        if not plain and dist > 12 * self._scale():
            mode = self._leg_mode(goal, then)
            mode = self._short_of_warp(mode, dist)
            if mode == "here":
                self._arrive(now)
                return
            if mode == "edge":  # walks off one edge, comes in from the other (a warp only for the slip itself)
                self.modes.append(mode)
                self._start_edge(goal, then, now)
                return
            if mode in tv.WARPS:
                self._start_warp(mode, goal, then, now)
                return
            self.modes.append(mode)
        far = dist / self._scale()
        self.mode = self._leg_pace(far, plain)
        self.pending = (goal, then)
        if self._winds_up(mode):
            self._enter("crouch", now)  # a crouch before a long run or a chain of hops
            self.pending = (goal, then)
            self._face(1 if goal[0] >= self.x else -1, now)  # the turn rides the crouch, so the walk does not set off with a stale facing and stand turning
            return
        self._begin_go(now)

    def _winds_up(self, mode: str) -> bool:
        """Whether the leg starts with a crouch: a run, or a chain of hops (`hop_next`, taken by `_begin_go`)."""
        self.hop_next = mode == "jump" and not self.reduced
        return (self.mode == "dash" or self.hop_next) and not self.reduced and self.gait == "walk"

    def _leg_pace(self, far: float, plain: bool) -> str:
        """step, walk or dash for a leg `far` logical px long; a chosen leg takes its pace from its mode (INBOX 1683 u)."""
        if far < STEP_UNDER:
            return "step"
        if plain or self.reduced or self.plain_legs:
            return "dash" if far >= DASH_OVER else "walk"
        return "dash" if self.modes and self.modes[-1] in ("run", "swoop") else "walk"

    def _begin_go(self, now: float) -> None:
        assert self.pending is not None
        goal, then = self.pending
        self.pending = None
        self.then = then
        if self.gait == "walk":
            self._enter("walk", now)
            self.hopping, self.hop_origin, self.hop_next = self.hop_next, self.travel, False
            self.goal = goal
            self._face(1 if goal[0] >= self.x else -1, now)
        else:
            self.goal = goal
            self._enter("drift", now)
            self.heading = math.atan2(goal[1] - self.y, goal[0] - self.x)
            if math.hypot(goal[0] - self.x, goal[1] - self.y) > 80 * self._scale():  # a glide sails in an arc
                self.heading += self.rng.choice((-0.8, 0.8))
            if abs(math.cos(self.heading)) > 0.3:
                self._face(1 if math.cos(self.heading) > 0 else -1, now)
        self.trip = True
        self.state_until = math.inf
        self.legs.append(("walk" if self.gait == "walk" else "glide", self.x, goal[0], now))

    def _leg_mode(self, goal: tuple[float, float], then: str) -> str:
        """How to get to `goal`: a leg longer than a third of the work area, or through its middle third,
        is never walked; a portal, a puff or a walk off one edge and in from the other. Short ones near
        an edge are walked (glided), with the odd portal or puff for variety."""
        if self.reduced:
            return "fade"
        if self.plain_legs:
            return "walk"
        if then == "hang" and self.gait == "float":
            # INBOX 1696 b: a glide up drew the idle frames (the stand picture sliding up) and waited under a busy
            # pointer part way; the way up to a hang is a blink or a cloud ride, never the one just used
            return "cloud" if self.modes[-1:] == ["blink"] else "blink" if self.modes[-1:] == ["cloud"] else self.rng.choice(("blink", "cloud"))
        m = self.current_monitor()
        area, w = m.area, self.size[0]
        long_leg = tv.far(self.x, goal[0], area) or tv.crosses_middle(self.x, goal[0], area, w)
        flat = abs(goal[1] - self.ground_y(m)) < 8 * self._scale() and abs(self.y - self.ground_y(m)) < 8 * self._scale()
        opposite = (self.x + w / 2 - (area[0] + area[2]) / 2) * (goal[0] + w / 2 - (area[0] + area[2]) / 2) < 0
        # INBOX 1696: a floater's glide or swoop draws the idle frames, so a menu wander that drifted read as the stand
        # picture sliding across the taskbar; it is a seen move (a blink, a ride, a portal), as between two spells
        seen = then == "settle" and self.gait == "float"
        mode = tv.pick_mode(
            self.rng, gait=self.gait, long_leg=long_leg or seen, mood=self.mind.mood(self.now, self.hour),
            recent=self.modes[-3:], edge_ok=flat and opposite and self.perch is None,
            run_ok=abs(goal[0] - self.x) >= RUN_MIN * self._scale(), between=then == "spell" or seen,
            ride=self._ride_weight(goal, long_leg or seen), hops=self._hops(),
        )
        return mode

    def _hops(self) -> bool:
        """Whether its walk is a hop (a rabbit, a frog: `life`)."""
        return self.life is not None and self.life.step == "hop"

    def _ride_weight(self, goal: tuple[float, float], long_leg: bool) -> float:
        """How likely one of its own rides is for this leg, and which it would be (`ride_next`); none without a `Life`."""
        self.ride_next = ""
        if self.life is None or self.perch is not None:
            return 0.0
        level = abs(goal[1] - self.y) < 24 * self._scale()
        self.ride_next = self.life.ride_for(self.ride_rng, level, self.ride_last)
        if self.ride_asked and self.ride_next:
            return math.inf
        return self.life.ride_weight(long_leg) if self.ride_next else 0.0

    def _short_of_warp(self, mode: str, dist: float) -> str:
        """A vanish needs somewhere else to go (INBOX 1721 c: "vanishes and reappears in the same spot"): a leg under
        `WARP_MIN` figure widths is walked or glided instead, or for a floater between two spells ("here") is not made at
        all (a glide between spells is never seen, INBOX 1696: it is there already)."""
        if mode not in tv.WARPS or dist >= WARP_MIN * self.size[0]:
            return mode
        if self.gait == "float":
            return "here" if self.then in ("spell", "settle") else "glide"
        return "walk"

    def enter_scene(self, now: float) -> str:
        """The first show (app start, the first minimise): it arrives, never a plain pop (INBOX 1718 a). A portal or a
        puff plays only its way in; an edge slips in from the screen edge nearest its home; a walker may instead drop in
        from the top and land. Returns the entrance chosen ('' when it stays put: reduced motion, or not standing)."""
        if self.reduced or self.state != "stand" or not self.roam:
            return ""
        # A drop needs an open top: with a screen above, it would come in on that one and land there.
        drop = 2.0 if self.gait != "float" and self._open_side(self.current_monitor(), "top") else 0.0
        pick = self.rng.choices(["portal", "puff", "edge", "drop"], [4.0, 2.0, 3.0, drop])[0]
        if pick == "drop":
            self.y = self.current_monitor().area[1] - self.size[1]
            self._start_fall(0.0)
            return pick
        self._start_warp(pick, (self.x, self.y), "stand", now)
        wp = self.warp["w"]
        self.warp["t0"] = now - (wp.out + wp.gap)  # the way out was skipped: the ring opens, the cloud thins, the edge lets it in
        self.state_until -= wp.out + wp.gap  # and the state ends with the way in, not half a second after it is fully seen
        self.legs.clear()
        return pick

    def _start_warp(self, mode: str, dest: tuple[float, float], then: str, now: float) -> None:
        """Vanish here and appear at `dest`, then do `then`. A portal opens a ring of nebula beside it,
        it steps in and the ring closes; a puff is a cloud; a fade is only the picture (reduced motion);
        an edge walk slips off the near edge of the screen and comes in from the far one."""
        src = (self.x, self.y)
        wp = tv.warp_for(mode, self.rng, math.hypot(dest[0] - self.x, dest[1] - self.y) / self._scale())
        side = tv.nearest_edge(self.x, self.current_monitor().area, self.size[0])
        if mode in tv.RIDES and abs(dest[0] - self.x) > 4 * self._scale():
            self._face(1 if dest[0] > self.x else -1, now)  # it sets off facing the way it goes
        self._enter("warp", now)
        self.then = then
        self.legs.append((mode, src[0], dest[0], now))
        if mode != "edge":
            self.modes.append(mode)
        self.warp = {
            "kind": mode, "t0": now, "w": wp, "src": src, "dst": dest, "moved": False, "side": side,
            "face": self.facing,
        }
        if mode == "ride":
            self.ride_last = self.warp["ride"] = self.ride_next
            if self.life is not None and self.life.ride(self.ride_next)["quick"]:
                wp = self.warp["w"] = tv.Warp(wp.out * tv.QUICK, wp.gap, wp.back * tv.QUICK)
        self.state_until = now + wp.total
        if mode == "edge":
            self.peek_edge = "left" if side < 0 else "right"
            self.facing = side

    def _warp_view(self, now: float) -> tuple[tuple[str, float, int] | None, float, float]:
        """(fx, alpha, squeeze) of the warp at `now`: its effect, how much of the picture shows, and how
        far it has stepped into the ring."""
        w = self.warp
        if w is None:
            return None, 1.0, 0.0
        wp, kind = w["w"], w["kind"]
        t = now - w["t0"]
        if t < wp.out:
            phase, u = "out", t / wp.out
        elif t < wp.out + wp.gap:
            phase, u = "gap", 1.0
        else:
            phase, u = "in", min(1.0, (t - wp.out - wp.gap) / wp.back)
        if phase == "gap":
            return None, 0.0, 1.0
        v = u if phase == "out" else 1.0 - u  # the way back is the way out, backwards
        if kind in tv.RIDES:  # carried the whole time: the cloud or bubble grows round it, holds, and thins at the end
            ut = min(1.0, t / wp.total)
            edge = bh.smooth(min(ut, 1.0 - ut) / 0.14)
            shimmer = 0.0625 * (int(t * 3.0) % 2) if edge >= 1.0 else 0.0  # a step a third of a second keeps the picture alive
            return (f"ride:{w['ride']}" if kind == "ride" else kind, edge - shimmer, self.facing), 1.0, 0.0
        if kind == "blink":
            alpha = 1.0 - bh.smooth((v - 0.3) / 0.4)
            return ("blink", math.sin(math.pi * v) ** 0.7, 0), alpha, 0.0
        if kind == "portal":
            ring = bh.smooth(v / 0.35) * (1.0 - bh.smooth((v - 0.8) / 0.2))
            alpha = 1.0 - bh.smooth((v - 0.35) / 0.5)
            squeeze = bh.smooth((v - 0.2) / 0.6)
            fx = ("portal", ring, w["face"] if phase == "out" else self.facing)
        elif kind == "puff":
            alpha = 1.0 - bh.smooth(v / 0.6)
            squeeze = 0.0
            fx = ("puff", math.sin(math.pi * min(1.0, u)), 0)
        elif kind == "fade":
            alpha, squeeze, fx = 1.0 - bh.smooth(v), 0.0, None
        else:
            alpha, squeeze, fx = 1.0, 0.0, None
        return fx, alpha, squeeze

    def _do_warp(self, now: float, dt: float) -> None:
        w = self.warp
        if w is None:
            self._enter("stand", now)
            return
        wp, kind = w["w"], w["kind"]
        t = now - w["t0"]
        if kind in tv.RIDES:
            self._ride(w, t / wp.total)
            w["moved"] = True
        elif not w["moved"] and t >= wp.out:
            w["moved"] = True
            self.x, self.y = w["dst"]
            if kind == "edge":
                far = not w.get("back")  # in from the far edge; back from out by the side it left (`engine_afield`)
                self.peek_edge = ("right" if w["side"] < 0 else "left") if far else ("left" if w["side"] < 0 else "right")
                self.facing = -w["side"]
        if kind == "edge":
            self.sink = bh.smooth(t / wp.out) if t < wp.out else 1.0 if t < wp.out + wp.gap else 1.0 - bh.smooth((t - wp.out - wp.gap) / wp.back)
        if t >= wp.total:
            self._finish_warp(now)

    def _ride(self, w: dict, u: float) -> None:
        """Where a cloud or a bubble has carried it by `u` (0 to 1) of the ride: eased along the line, a cloud with
        a slow bob, a bubble up and over in an arc that comes back down at the end."""
        e = bh.smooth(min(1.0, max(0.0, u)))
        (sx, sy), (dx, dy) = w["src"], w["dst"]
        k = self._scale()
        self.x = sx + (dx - sx) * e
        base = sy + (dy - sy) * e
        if w["kind"] == "ride":
            self._own_ride(w["ride"], base, dx - sx, e, u)
        elif w["kind"] == "bubble":
            lift = min(150.0 * k, 40.0 * k + abs(dx - sx) * 0.12)
            self.y = base - lift * math.sin(math.pi * e)
        else:
            self.y = base - 6.0 * k * math.sin(math.pi * e) - 2.5 * k * math.sin(u * 14.0) * math.sin(math.pi * e)

    def _own_ride(self, name: str, base: float, dx: float, e: float, u: float) -> None:
        """The height of its own ride: along the ground, in hops (a pogo stick), or up and over on the air, rocking a little."""
        k = self._scale()
        on = self.life.ride(name)["on"] if self.life is not None else "air"
        if on == "ground":
            self.y = base
        elif on == "hops":
            self.y = base - 34.0 * k * abs(math.sin(math.pi * e * max(3, round(abs(dx) / (110.0 * k)))))
        else:
            up = min(120.0 * k, 26.0 * k + abs(dx) * 0.1)
            self.y = base - up * math.sin(math.pi * e) - 3.0 * k * math.sin(u * 16.0) * math.sin(math.pi * e)

    def _finish_warp(self, now: float) -> None:
        w = self.warp
        if w is None:
            return
        self.x, self.y = w["dst"]
        self.sink, self.peek_edge, self.warp = 0.0, None, None
        self.goal = None
        self._arrive(now)

    def _start_edge(self, dest: tuple[float, float], then: str, now: float) -> None:
        """Walk to the near edge, slip off it, come in from the far edge already walking."""
        m = self.current_monitor()
        side = tv.nearest_edge(self.x, m.area, self.size[0])
        y = self.ground_y(m)
        self.edge_plan = (dest, then)
        exit_x = tv.edge_x(side, m.area, self.size[0])
        if abs(exit_x - self.x) > 6 * self._scale():
            self._go((exit_x, y), "edgeexit", now, plain=True)
        else:
            self.then = "edgeexit"
            self._arrive(now)

    def _arrive_edge(self, now: float, exiting: bool) -> None:
        plan = self.edge_plan
        if plan is None:
            self._enter("stand", now)
            return
        m = self.current_monitor()
        if exiting:
            side = tv.nearest_edge(self.x, m.area, self.size[0])
            self._start_warp("edge", (tv.edge_x(-side, m.area, self.size[0]), self.ground_y(m)), "edgein", now)
        else:
            self.edge_plan = None
            self._go(plan[0], plan[1], now, plain=True)

    def _maybe_relocate(self, now: float) -> None:
        if self.roam and not self.reduced and self.home_x is not None and self.perch is None:
            m = self.current_monitor()
            if tv.in_middle(self.home_x, m.area, self.size[0]) and self.relocate_at is None:
                self.relocate_at = now + RELOCATE_AFTER
                if self.state == "stand":
                    self.state_until = min(self.state_until, self.relocate_at)

    def _relocate(self, now: float) -> None:
        m = self.current_monitor()
        self.relocate_at = None
        if self.home_x is not None and tv.in_middle(self.home_x, m.area, self.size[0]):
            side = tv.nearest_edge(self.home_x, m.area, self.size[0])
            self.home_x = tv.edge_x(side, m.area, self.size[0], HOME_INSET * self._scale())
        if self._away():
            self._go_home(now)

    def _keep_off_caret(self, now: float) -> None:
        """Over the foreground window's text box (padded): step aside on the taskbar line (`_step_aside`), in a blink,
        a portal or a puff (a fade when reduced), inside a second."""
        if now < self.evade_ready or self.caret is None or self.nap_until or self.caret == self.evade_blocked:
            return
        k = self._scale()
        frame = self._frame(now)
        x, y, _clip = self._display(frame)
        boxes = [self._box(frame, False), self._box(frame, True)]  # both facings: a turn to leave (L173's trails) stays clear
        if frame.startswith("idle"):  # it sways 9 px through the stand's reach and sets off from the stand (L-ui-modernisation-152)
            boxes += [self._box("stand", False), self._box("stand", True)]
        left, top, right, bottom = (f(b[i] for b in boxes) for i, f in enumerate((min, min, max, max)))
        room = SPELL_ROOM * self.size[1] if self.state == "act" and extras.props.spec_of(self.act) is not None else 0.0
        keep = tv.padded(self.caret, tv.CARET_MARGIN * k + room)
        if not tv.overlaps((x + left, y + top, x + right, y + bottom), keep):
            return
        self.evade_ready = now + 1.0
        self._step_aside(keep, now)

    def _trip_ahead(self) -> tuple[tuple[float, float] | None, str]:
        """The goal of the trip under way and what it is for (a walk or drift, or the crouch before a run)."""
        if self.goal is not None:
            return self.goal, self.then
        return self.pending if self.pending else (None, "")

    def _step_aside(self, keep: tv.Rect, now: float) -> None:
        """Out of the caret's padded box `keep`, in a seen move. INBOX 1696 i: halfway along a trip the nearest edge is
        the one it set off from, so a caret by the taskbar line (a terminal's last line) sent it back where it came
        from. On a trip it goes to the goal itself when that is clear, finishing the trip, else to the edge on the
        goal's side; standing, to the nearest edge."""
        k, m = self._scale(), self.current_monitor()
        ground = self.ground_y(m) if self.perch is None else m.area[3] - self.size[1]
        goal, then = self._trip_ahead()
        if goal is not None and self.perch is None and then in PLAIN_THENS and self._clear_at(goal[0], ground, keep):
            self.target = self.pending = None
            self._start_warp("fade" if self.reduced else tv.caret_move(self.rng, self.modes), (goal[0], ground), then, now)
            return
        toward = goal[0] if goal is not None else self.x
        for side in sorted((-1, 1), key=lambda sd: abs(tv.edge_x(sd, m.area, self.size[0]) - toward)):
            tx = tv.edge_x(side, m.area, self.size[0], 4 * k)
            if self._clear_at(tx, ground, keep):
                self.perch = self.target = self.pending = None
                self._start_warp("fade" if self.reduced else tv.caret_move(self.rng, self.modes), (tx, ground), "evade", now)
                return
        # Nowhere clear: dropped until the caret moves, not retried each second (owner 2026-12-05, in-place warps).
        self.evade_blocked = self.caret

    def _clear_at(self, x: float, y: float, keep: tv.Rect) -> bool:
        """Whether a step aside to (x, y) ends clear of `keep` and somewhere else. The reach is the stand's and the
        whole idle cycle's in both facings, what `_keep_off_caret` reads there: the stand box alone (4 px narrower
        than an idle frame at 96 dpi) called the corner it stood in clear and warped it there once a second (owner
        2026-12-05). A spot under `WARP_MIN` figure widths away is where it is already, never a far move."""
        if math.hypot(x - self.x, y - self.y) < WARP_MIN * self.size[0]:
            return False
        names = ("stand", *(f"idle{i}" for i in range(self.idle_frames)))
        for flip in (False, True):
            dx = self._flip_dx("stand", flip)
            for n in names:
                left, top, right, bottom = self._box(n, flip)
                if tv.overlaps((x + left + dx, y + top + self._dy(n), x + right + dx, y + bottom + self._dy(n)), keep):
                    return False
        return True
