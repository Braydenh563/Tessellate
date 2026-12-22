"""Out for a while (`move.afield`, L-ui-modernisation-287): the app's house cat that goes out now and then, on the desk.

The app's rule (`NMB_MIND.move`, companion-menu.js): only with full motion, you away from the keys for three minutes and
fifteen since the last time; then on foot off the nearest side, away for 90 seconds to four minutes and a third (less the
livelier it is, `NMB_MIND.awayFor`), and back. The desk does the same with its edge walk (`_start_edge`'s slip off the
side) played out and back by one side: the warp's gap, unseen, is the time away, and it comes in where it left and walks home."""

from __future__ import annotations

import math

from . import travel as tv

#: Seconds of no input before it may go out, and between two times out (the app's `afieldIdle` and `afieldGap`).
AFIELD_IDLE = 180.0
AFIELD_GAP = 900.0
#: Seconds away (`NMB_MIND.awayFor`): a base, more the less energy it has, and a jitter.
AFIELD_BASE, AFIELD_TIRED, AFIELD_JITTER = 90.0, 150.0, 20.0


def afield_for(energy: float, jitter: float) -> float:
    """How long it stays out, as the app's `NMB_MIND.awayFor` (seconds, not ms)."""
    return AFIELD_BASE + (1.0 - max(0.0, min(1.0, energy))) * AFIELD_TIRED + jitter * AFIELD_JITTER


class AfieldMixin:
    #: Off in a test or by the person's choice; on by default, as in the app.
    afield_on = True
    last_afield = -math.inf
    afields = 0
    #: While out: when it comes back in (the warp's gap ends), else None.
    afield_until: float | None = None

    def _afield_ok(self, now: float, idle: float) -> bool:
        return (
            self.afield_on and self.roam and not self.reduced and self.presence and idle >= AFIELD_IDLE
            and now - self.last_afield >= AFIELD_GAP and self.perch is None and self.card is None and self.come is None
            and self.spell is None and self.follow_until <= now and self.home_x is not None
        )

    def _went_afield(self, now: float, idle: float) -> bool:
        """Off afield when the moment allows; whether it went."""
        if not self._afield_ok(now, idle):
            return False
        self._go_afield(now)
        return True

    def _go_afield(self, now: float) -> None:
        """On foot to the nearer side; `_afield_out` slips it off there."""
        self.last_afield, self.afields = now, self.afields + 1
        m = self.current_monitor()
        x = tv.edge_x(tv.nearest_edge(self.x, m.area, self.size[0]), m.area, self.size[0])
        if abs(x - self.x) > 6 * self._scale():
            self._go((x, self.ground_y(m)), "afieldout", now, plain=True)
        else:
            self.then = "afieldout"
            self._arrive(now)

    def _afield_out(self, now: float) -> None:
        """Off the side it walked to, unseen for `afield_for`, and back in by the same side (`back` on the warp)."""
        m = self.current_monitor()
        side = tv.nearest_edge(self.x, m.area, self.size[0])
        self._start_warp("edge", (tv.edge_x(side, m.area, self.size[0]), self.ground_y(m)), "afieldin", now)
        w = self.warp
        away = afield_for(1.0 - self.mind.needs["rest"], self.rng.random())
        w["w"] = w["w"]._replace(gap=away)
        w["back"] = True
        self.state_until = now + w["w"].total
        self.afield_until = now + w["w"].out + away

    def _afield_in(self, now: float) -> None:
        self.afield_until = None
        if self.home_x is not None:
            self._go_home(now, plain=True)  # on foot, as it went: a chosen leg could blink it home from the side
        else:
            self._enter("stand", now)

    def _afield_end(self, now: float) -> None:
        """Called back (a request from the menu): in by its side at once, standing."""
        w = self.warp
        self.afield_until, self.warp = None, None
        if w is not None:
            self.x, self.y = w["dst"]
        self.sink, self.peek_edge = 0.0, None
        self._enter("stand", now)
