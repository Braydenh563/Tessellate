"""How the figure takes a command, a trip, a nap and a card (L-world-class-914: moved whole from engine.py; `Engine` inherits it)."""

from __future__ import annotations

import math
from typing import Any
from . import travel as tv
from .engine_consts import (
    BIG_EVERY, CARD_FOR, CARD_STAND, COME_FOR, COME_GAP, COME_MOVED,
    COME_WAIT, DEST_RUN, FOLLOW_FOR, FOLLOW_GAP, HANG_TRIP_WEIGHT, LIVELY, LONG_WALK_GAP, LONG_WALK_WEIGHT, RESUMED_THENS, STROLL, TRIP_EVERY, WANDER_MIN,
)


class CommandsMixin:
    def _trip_ok(self, now: float) -> bool:
        return (
            self.roam and not self.reduced and not self.busy and self.perch is None and now >= self.trip_ready
            and self.card is None
        )

    def _stroll(self, now: float) -> None:
        """A short wander near home: a few steps either way, never across the screen."""
        m = self.current_monitor()
        k = self._scale()
        hx = self.home_x if self.home_x is not None else self.x
        off = self.rng.uniform(25, STROLL) * k * self.rng.choice((-1, 1))
        gx = min(max(hx + off, m.area[0]), m.area[2] - self.size[0])
        if tv.in_edge_zone(hx, m.area, self.size[0], k):  # a stroll from an edge spot stays by that edge
            side = tv.nearest_edge(hx, m.area, self.size[0])
            near, far_ = sorted((tv.edge_x(side, m.area, self.size[0], 6 * k), tv.edge_x(side, m.area, self.size[0], tv.EDGE_ZONE * k)))
            gx = min(max(gx, near), far_)
        if abs(gx - self.x) < 12 * k:
            self._start_act(self.mind.pick(self.rng, now, self.gait, self.hour), now)
            return
        self._go((gx, self.ground_y(m)), "stand", now)

    def _start_trip(self, now: float) -> None:
        """A rare, short, purposeful trip: to a window it is curious about, to greet the pointer
        after a long idle, to the clock corner, to follow the pointer a while, or to nap at an edge.
        Afterwards `_after_stand` brings it home."""
        self.trip_ready = now + self.rng.uniform(*TRIP_EVERY) * LIVELY[self.lively][0]
        self.trips += 1
        m = self.current_monitor()
        k = self._scale()
        if self.greet_pending and self.pointer is not None and now - self.greet_at < 240.0:
            self.greet_pending = False
            self._note_dest("floor")
            px = min(max(self.pointer[0] - self.size[0] / 2 - FOLLOW_GAP * k * (1 if self.pointer[0] > self.x else -1), m.area[0]), m.area[2] - self.size[0])
            self._go((px, self.ground_y(m)), "greet", now)
            return
        pick = self._trip_pick(now)
        self._note_dest({"window": "window", "hang": "hang"}.get(pick, "floor"))
        if pick == "window":
            self.climb_ready = 0.0
            self._climb(now)
        elif pick == "hang":
            self.big_ready = now + self.rng.uniform(*BIG_EVERY)
            self._hang(now)
        elif pick == "follow":
            self.follow_until = now + self.rng.uniform(*FOLLOW_FOR)
            self._follow(now) or self._enter("stand", now)
        elif pick == "longwalk":
            self._long_walk(now)
        elif pick == "clock":
            self._go((m.area[2] - self.size[0] - 6 * k, self.ground_y(m)), "clock", now)
        else:  # nap: the nearer outer edge
            left = self.x - m.area[0] < m.area[2] - self.size[0] - self.x
            self._go((m.area[0] + 4 * k if left else m.area[2] - self.size[0] - 4 * k, self.ground_y(m)), "nap", now)

    def _trip_table(self, now: float) -> list[tuple[str, str, float]]:
        """(destination kind, trip, weight) for each trip that can happen now."""
        table = [("floor", "clock", 2.0), ("floor", "nap", 2.0 if self.mind.needs["rest"] > 0.5 else 0.3)]
        if self.pointer is not None:
            table.append(("floor", "follow", 2.0))
        if self.roam_windows and self._candidates():
            table.append(("window", "window", 4.0))
        if self._long_walk_ok(now):
            table.append(("floor", "longwalk", LONG_WALK_WEIGHT))
        if now >= self.big_ready and self._hang_ok():  # a hang is a big act: minutes apart, whoever chose it
            table.append(("hang", "hang", HANG_TRIP_WEIGHT))
        return table

    def _long_walk_ok(self, now: float) -> bool:
        """A long walk is rare: a lively mood (happy or curious), some energy, and an hour since the last."""
        return (
            self.roam and not self.reduced and self.perch is None and now - self.last_long_walk >= LONG_WALK_GAP
            and not self.settled
            and self.mind.mood(now, self.hour) in ("happy", "curious") and self.mind.needs["rest"] < 0.55
        )

    def _long_walk(self, now: float) -> None:
        """Across most of the screen on foot (a floater glides), then a look about when it gets there."""
        self.last_long_walk, self.long_walks = now, self.long_walks + 1
        m = self.current_monitor()
        lo, hi = m.area[0], m.area[2] - self.size[0]
        far = [x for x in (lo + (hi - lo) * 0.08, lo + (hi - lo) * 0.92) if abs(x - self.x) >= (hi - lo) * 0.45]
        x = self.rng.choice(far) if far else (hi if self.x < (lo + hi) / 2 else lo)
        self._go((x, self.ground_y(m)), "longwalk", now, plain=True)

    def _trip_pick(self, now: float) -> str:
        table = self._trip_table(now)
        kept = [row for row in table if not self._dest_repeats(row[0])]
        table = kept or table  # the floor stays the fallback when nothing else is in reach
        roll = self.rng.random() * sum(w for _k, _n, w in table)
        for _kind, name, w in table:
            roll -= w
            if roll < 0:
                return name
        return table[-1][1]

    def _dest_repeats(self, kind: str) -> bool:
        """Whether `kind` was the last `DEST_RUN` destinations."""
        h = self.dest_hist
        return len(h) >= DEST_RUN and all(k == kind for k in h[-DEST_RUN:])

    def _note_dest(self, kind: str) -> None:
        self.dest_hist = (self.dest_hist + [kind])[-DEST_RUN:]

    def _arrive_trip(self, then: str, now: float) -> None:
        if then == "greet":
            self._enter("wave", now)
        elif then in ("clock", "longwalk"):
            options = [n for n in ("ponder", "look_around") if n not in self.mind.recent[-1:]]  # never the act it just did
            self._start_act(self.rng.choice(options), now)
        elif then == "settle":  # "Go somewhere else": the new spot is home now
            self._set_home()
        else:
            self._start_act("lie_down" if self.gait == "walk" else "curl_up", now)

    def _follow(self, now: float) -> bool:
        """Keep a polite distance from the pointer for a while, then lose interest. False when
        there is nothing to follow (the pointer is not on this screen)."""
        p = self.pointer
        m = self.current_monitor()
        if p is None or not (m.area[0] <= p[0] <= m.area[2]):
            self.follow_until = 0.0
            return False
        k = self._scale()
        side = -1 if p[0] > self.x + self.size[0] / 2 else 1
        gap = COME_GAP if now < self.follow_close_until else FOLLOW_GAP
        gx = min(max(p[0] - self.size[0] / 2 + side * gap * k, m.area[0]), m.area[2] - self.size[0])
        gx = tv.out_of_middle(gx, m.area, self.size[0])  # the goal it will be given, so "close enough" is judged on that
        if abs(gx - self.x) < 60 * k:  # close enough: keep it company, small things
            self._start_act(self.mind.pick(self.rng, now, self.gait, self.hour), now)
            return True
        self._go((gx, self.ground_y(m)), "follow", now)
        return True

    def command(self, name: str, now: float) -> bool:
        """A choice from the companion's menu, on the engine's own thread. True when it took
        effect; False when it cannot be done now (carried, no window to sit on, motion off), and it looks sad."""
        done = self._command(name, now)
        if not done:
            self.ex.fire("declined", now)
        return done

    def _command(self, name: str, now: float) -> bool:
        if name == "come" and self.come is not None:  # a second "Come here" ends the following
            self.come = None
            return True
        if name == "stay":
            return self._stay(now)
        if name == "roam":
            return self._roam(now)
        if not self._free_for_command(now):
            return False
        self.last_active = now
        if name != "nap":
            self.nap_req = False
        if name == "wave":
            self._enter("sit" if self.reduced else "wave", now)
        elif name == "nap":
            self._nap(now)
        elif name == "wake":
            self._wake_up(now)
        elif self.reduced:
            return False
        elif name == "come":
            return self._come(now)
        elif name == "wander":
            return self._wander(now)
        elif name == "trick":
            return self._do_trick(now)
        elif name == "ride":
            return self._go_riding(now)
        elif name == "perch":
            return self._sit_on_window(now)
        else:
            return False
        return True

    def _stay(self, now: float) -> bool:
        self.roam = False
        self.follow_until = 0.0
        self.come = None
        if self.state in ("walk", "drift", "crouch") and not self.reduced:
            self._enter("stand", now)
        return True

    def _roam(self, now: float) -> bool:
        self.roam = True
        self.last_active = now
        if self.state == "sit" and not self.reduced:
            self._enter("stand", now)
        return True

    def _free_for_command(self, now: float) -> bool:
        """Bring a peeking or hanging figure back to its feet; False in a state a request may not break."""
        if self.state in ("peek", "emerge") and not self.reduced:
            self._enter("stand", now)
            return True
        if self.state == "hang" and not self.reduced:
            self._let_go()
            return True
        if self.state == "warp" and self.afield_until is not None:  # out for a while: a request calls it back in
            self._afield_end(now)
            return True
        if self.state == "warp" and self.spell is not None and not self.reduced:  # a request ends the puff to a spell's spot: it is taken at once
            self.spell = None
            self._enter("stand", now)
            return True
        return self.state in self._FREE

    def _nap(self, now: float) -> None:
        if self.perch is not None and not self.reduced and self.gait == "walk":
            self.nap_after_land = True  # it never sleeps on a window: down first, then to sleep
            self._leave_perch(now, hop=False)
            return
        self.perch = None
        self.spell = None
        self.follow_until = self.follow_close_until = 0.0
        self.relocate_at = None
        if self.reduced:
            self._enter("sit", now)
            return
        spot = self._nap_spot()
        if spot is not None and self.gait == "walk":
            self._go(spot, "nap", now, plain=True)  # to a corner first, on foot
            return
        self._settle_to_sleep(now)

    def _nap_spot(self) -> tuple[float, float] | None:
        """Where a nap is taken: out of the middle third, by the nearer edge; None when it is there already."""
        m = self.current_monitor()
        x = tv.out_of_middle(self.x, m.area, self.size[0])
        if abs(x - self.x) < 12 * self._scale():
            return None
        return x, self.ground_y(m)

    def _settle_to_sleep(self, now: float) -> None:
        """A turn (to face the way it came, tail to the room) and a curl, then a nap with an end of its own."""
        if self.metrics:
            self._face(-self.facing, now)
        self.nap_req = True
        self._enter("sleep", now)

    def _wake_up(self, now: float) -> None:
        if not self.reduced:
            self._wake_for(now)
            if self.state == "stand":
                self._start_act("stretch", now)

    def _wake_for(self, now: float) -> None:
        if self.state in ("sleep", "sit"):
            self._enter("stand", now)

    def _come(self, now: float) -> bool:
        """"Come here" means follow me. The menu is opened on the figure, so it first waits for the pointer to
        leave (COME_MOVED px, or COME_WAIT s), then goes to it wherever it is. False without a pointer."""
        if self.pointer is None:
            return False
        self._wake_for(now)
        self.follow_until = self.follow_close_until = 0.0
        self.come = {"phase": "wait", "t0": now, "p0": self.pointer, "until": now + COME_FOR, "to": None}
        return True

    def _come_step(self, now: float) -> None:
        c, p, k = self.come, self.pointer, self._scale()
        assert c is not None
        if p is None or self.reduced or not self.roam or self.state in ("held", "pressed"):
            self.come = None
            return
        if c["phase"] == "wait":
            if now - c["t0"] >= COME_WAIT or math.hypot(p[0] - c["p0"][0], p[1] - c["p0"][1]) > COME_MOVED * k:
                c["phase"], c["until"] = "go", now + COME_FOR
            return
        self._come_move(c, p, now)

    def _come_move(self, c: dict, p: tuple[int, int], now: float) -> None:
        """Come here once the pointer has left the menu: go to it, arrive with a wave, keep company, then stop."""
        if self.state not in ("stand", "act") or self.busy:
            return
        if self.perch is not None:
            c["until"] = max(c["until"], now + 1.0)
            self.perch_until = max(self.perch_until, c["until"])
        want = self._come_target(p)
        if self._come_there(want, c["phase"] == "stay"):
            self._come_arrived(c, now)
            return
        if c["phase"] == "stay" and now >= c["until"]:
            self.come = None
            return
        c["phase"], c["to"] = "go", want
        self._come_head(want, now)

    def _come_arrived(self, c: dict, now: float) -> None:
        if c["phase"] == "go":  # arrived: a happy look, then company
            c["phase"], c["until"] = "stay", now + COME_FOR
            self.mind.feel("happy", now)
            self._enter("wave", now)
        elif now >= c["until"]:
            self.come = None

    def _come_head(self, want: tuple, now: float) -> None:
        if want[0] == "perch":
            self._climb(now, want[1])
        elif self.perch is not None:
            self._leave_perch(now, hop=True)
        else:
            self._go((want[1], self.ground_y(self.current_monitor())), "come", now, plain=True)

    def _come_target(self, p: tuple[int, int]) -> tuple:
        """A window top when the pointer is high over one it could stand on, else a spot on the ground by the pointer."""
        if self.roam_windows:
            h = self.size[1]
            over = [q for q in self._candidates() if q.left <= p[0] <= q.right and p[1] <= q.top + h]
            if over:
                return ("perch", max(over, key=lambda q: q.top))
        m = self.current_monitor()
        k = self._scale()
        side = -1 if p[0] > self.x + self.size[0] / 2 else 1
        gx = p[0] - self.size[0] / 2 + side * COME_GAP * k
        return ("ground", min(max(gx, m.area[0]), m.area[2] - self.size[0]))

    def _come_there(self, want: tuple, company: bool) -> bool:
        """At the goal; once there, company tolerates the pointer drifting (FOLLOW_GAP) before it re-targets."""
        if want[0] == "perch":
            return self.perch is not None and self.perch.key == want[1].key
        return self.perch is None and abs(want[1] - self.x) < (FOLLOW_GAP if company else 30) * self._scale()

    def _do_trick(self, now: float) -> bool:
        """Its own trick (`life`), asked for from the menu."""
        if self.life is None or self.life.trick is None:
            return False
        self.come = None
        self._wake_for(now)
        self._start_act("trick", now)
        return True

    def _go_riding(self, now: float) -> bool:
        """Off to another part of the screen on one of its own rides (`life`)."""
        if self.life is None or self.perch is not None or not self.life.ride_weight(True):
            return False
        self.ride_asked = True
        try:
            return self._wander(now)
        finally:
            self.ride_asked = False

    def _wander(self, now: float) -> bool:
        """Go to another part of the work area, far from here, and make it home."""
        self.come = None
        self._wake_for(now)
        if self.perch is not None:
            self._leave_perch(now, hop=True)
            return True
        m = self.current_monitor()
        k = self._scale()
        lo, hi = m.area[0], m.area[2] - self.size[0]
        far = [x for x in (lo + (hi - lo) * i / 10 for i in range(11)) if abs(x - self.x) >= WANDER_MIN * k]
        pool = far or [lo if self.x - lo > hi - self.x else hi]
        ground = self.ground_y(m)
        gx, _gy = self._clear_of_caret(tv.out_of_middle(self.rng.choice(pool), m.area, self.size[0]), ground)  # where _go aims
        if abs(gx - self.x) < 12 * k:
            return False
        # INBOX 1696: home from the moment it is chosen. Set on arrival, a step aside from the caret on the way (a puff to
        # the nearest edge) left the old home, and the next decision took it back there
        self.home_x = gx
        self._go((gx, ground), "settle", now)
        self.homed_at = now
        return True

    def carry(self) -> dict[str, Any]:
        """What a new engine takes up from this one when the runner restarts (frames drawn, a look or motion answer): the
        home, how long ago the menu chose it, and the goal of the menu's trip or a trip home still under way."""
        # read once each: this runs on the coordinator's thread while the overlay's own may finish a warp or a leg
        walking, pending, warp, plan, then = self.goal, self.pending, self.warp, self.edge_plan, self.then
        goal, then = (walking, then) if walking is not None else pending or (None, "")
        if self.state == "warp" and warp is not None:
            goal, then = warp["dst"], self.then
        if plan is not None:
            goal, then = plan
        live = goal is not None and then in RESUMED_THENS
        return {"home_x": self.home_x, "homed_for": self.now - self.homed_at, "goal": goal[0] if live else None, "then": then if live else ""}

    def take(self, carried: dict[str, Any] | None, now: float) -> None:
        """A restart's `carry`, on the new engine where the old one stood (INBOX 1696 i): the home is kept, so the middle
        third's relocation does not take it to the nearer edge (the one a trip set off from), and the menu's trip goes on."""
        if not carried:
            return
        m = self.current_monitor()
        lo, hi = m.area[0], m.area[2] - self.size[0]
        home = carried.get("home_x")
        if isinstance(home, (int, float)) and math.isfinite(home):
            self.home_x = min(max(float(home), lo), hi)
        homed = float(carried.get("homed_for", math.inf))
        self.homed_at = -math.inf if math.isnan(homed) else now - homed
        self.relocate_at = None
        self._maybe_relocate(now)
        goal = carried.get("goal")
        if not isinstance(goal, (int, float)) or not math.isfinite(goal) or self.reduced or not self.roam or self.state != "stand":
            return
        gx = min(max(float(goal), lo), hi)  # on this monitor, on its floor: a screen may have gone with the old runner
        if abs(gx - self.x) >= 12 * self._scale():
            self._go((gx, self.ground_y(m)), str(carried.get("then") or "home"), now)

    def perch_free(self) -> str:
        """Whether "Sit on a window" can be done now, for the menu: "on" (sitting on one), "none" (no top fits), "" (yes)."""
        return "on" if self.perch is not None else "" if self._candidates() else "none"

    def _sit_on_window(self, now: float) -> bool:
        """Climb to a window's top edge the last scan found. False when there is none to sit on."""
        if not (self.roam_windows and self.roam) or self.perch is not None or not self._candidates():
            return False
        self._wake_for(now)
        self.climb_ready = 0.0
        self._climb(now)
        return True

    def bring_card(self, token: Any, now: float) -> None:
        """A reminder fell due: fetch it. One at a time; the rest wait their turn."""
        self.card_queue.append(token)
        self.now = max(self.now, now)

    def _card_step(self, now: float) -> None:
        if self.card is None:
            if not self.card_queue or self.state not in CARD_STAND:
                return
            self.card, self.card_settled, self.card_until = self.card_queue.pop(0), False, math.inf
        if self.card_settled or self.state not in CARD_STAND[:-1]:
            return
        if self.state in ("walk", "drift") and self.trip and self.then == "card":
            return
        if self.perch is not None:
            self._leave_perch(now, hop=False)
            return
        self._go_card(now)

    def _go_card(self, now: float) -> None:
        """To the floor beside the pointer, on the pointer's own monitor."""
        if self.reduced or not self.roam or self.pointer is None:
            self._arrive_card(now)
            return
        px, py = self.pointer
        m = self.monitor_at(px, py)
        left, _top, right, _bottom = m.area
        w = self.size[0]
        if m is not self.current_monitor():  # no walkable way between: it comes in at the near side
            self.x = left if abs(self.x - left) < abs(self.x - (right - w)) else right - w
            self.y = self.ground_y(m)
        side = 1 if px < (left + right) / 2 else -1
        gx = min(max(px + side * w * 1.2 - w / 2, left), right - w)
        self._go((gx, self.ground_y(m)), "card", now)

    def _arrive_card(self, now: float) -> None:
        self.card_settled = True
        self.card_until = now + CARD_FOR
        self.goal = None
        self._enter("card", now)

    def _put_card_down(self, now: float) -> None:
        self.card, self.card_settled = None, False
        self._enter("stand", now)

    def _do_card(self, now: float, dt: float) -> None:
        if now >= self.state_until:
            self._put_card_down(now)
