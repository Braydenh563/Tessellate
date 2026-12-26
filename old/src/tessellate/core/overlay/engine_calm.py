"""Activity, the menu's choice, and the rest of Calm (the default, the owner, 2026-12-22) and Still (L-general-3388)."""

from __future__ import annotations

from .engine_consts import FLOW_REST_MS, FLOW_REST_SLEEP_MS, FLOW_SLEEP_MS, FLOW_TICK_MS, LIVELY

#: The two that rest: nothing of their own but, Calm, a small act in place every `CALM_ACT` seconds.
SETTLED = ("calm", "still")
CALM_ACT = (180.0, 420.0)


class CalmMixin:
    @property
    def settled(self) -> bool:
        """Activity is Calm or Still."""
        return self.lively in SETTLED

    def set_lively(self, name: str) -> None:
        """The menu's Activity: Calm, Lively, Still or a kept Usual; anything else is Usual."""
        self.lively = name if name in LIVELY else "usual"

    def _still_here(self, now: float) -> bool:
        """At rest in Calm or Still with nothing going on: a plain stand, sit or sleep, no blink under way, no pointer near."""
        return self.settled and self.state in ("stand", "sit", "sleep") and not self.flash and not self.turn_to and not self._tail_fast(now)

    def _streams_ms(self, now: float) -> int:
        """The streams' own pace: slower asleep, and slower again at rest in Calm or Still (L-general-5401)."""
        asleep = self.state == "sleep"
        if self._still_here(now):
            return FLOW_REST_SLEEP_MS if asleep else FLOW_REST_MS
        return FLOW_SLEEP_MS if asleep else FLOW_TICK_MS

    def _spells_follow(self) -> bool:
        """One thing follows another: it is about, may roam and move, and is not at rest."""
        return self.presence and self.roam and not self.reduced and not self.settled

    def _rests(self, now: float) -> bool:
        """Calm or Still: it stays where it is until it is asked, touched or keeps company; a figure away from its
        spot goes home first. Calm does a small thing in place now and then; Still nothing."""
        if not self.settled or self.follow_until > now or self.come is not None or (self._away() and self.perch is None and not self.busy):
            return False
        self.state_until = now + self.rng.uniform(*CALM_ACT)
        if self.lively == "calm" and not self.busy:
            self._start_act(self.mind.pick(self.rng, now, self.gait, self.hour), now)
        return True
